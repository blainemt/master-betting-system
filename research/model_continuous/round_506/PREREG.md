# Round 506 preregistration — Scout #380 Kalshi NFL alt-total rungs, Dec 3–17, 2026 PT settled chalk_capture legs (exposed)

Written 2026-12-21, after metadata-only preflight (counts and matches only) and before opening outcome directions for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (frozen audit at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks: the December 18 printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (round 503); the frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks; the November 29 holdout adds 0 qualifying held-out OOS; the round 450 CBB capture is not reopened and not scored.
- Rounds 502–505 are complete; round 506 had no partial work.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #380** (`scout-2026-12-16-380`, in `research/scout/FINDINGS.md` #380; snapshot file `research/web_scout/scout380_kalshi_nfl_total_rungs_snapshot.txt`). It tests the price side of #376/#379 on Kalshi KXNFLTOTAL and is not yet scored in `IDEA_QUEUE.md` or by any prior `model_continuous` round.

New settled data note: round 505 scored Scout #395 on NBA SPREAD/TOTAL chalk legs; it did not touch NFL. The chalk_capture snapshot archive (`research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz`, 16 files Dec 2–17) contains **29 NFL games / 362 settled KXNFLTOTAL ticker-sides** after the frozen selection below, all with settled results in `settled.jsonl`. `research/forward_tracker/results.jsonl` still ends at Dec 19 02:04 PT and adds no scoreable near-tip cohort after round 505's exclusions.

## Hypothesis and strongest counterargument

Scout #380 (single Dec 16 snapshot, 16 games, exploratory): Kalshi KXNFLTOTAL ladders look symmetric, so low-total deep under legs are rich — ≤41 median under legs were −0.025 at mid / −0.047 at ask+fee — while high-total deep overs are closest to fair. Rule: block NFL alt-unders (cushion >= 7) when the Kalshi median total <= 41 unless empirical p >= ask + fee. Its stated test/kill: grade logged rung asks over 40+ games; kill the block if low-total deep unders hit >= ask + fee. This round scores that rule on settled real-Kalshi NFL total legs in the chalk_capture band (ask 0.88–0.995).

Registered contrasts:
- **Look 1 (primary, Scout's kill criterion):** for low-total (Kalshi median <= 41) deep under legs (cushion = |strike − median| >= 7), mean of `y − ask − fee`. Scout predicts **negative** (block justified: hit rate below ask + fee); kill the block if **>= 0**.
- **Look 2 (secondary, the claimed asymmetry at the chalk band):** for all deep legs (cushion >= 7, any median), mean `(y − mid)` of deep under legs minus mean `(y − mid)` of deep over legs. Scout #376/#379/#380 predict **negative** (deep unders beat the mid by less than deep overs).

The strongest counterargument is that this is an exposed diagnostic on already-opened outcomes, not held-out OOS. The legs settled Dec 3–17, 2026, before this preregistration, and the same chalk_capture ticker-sides were already scored for Scout #255's ask-cent question in round 501 (overlap count is reported; the full 362-leg overlap is checked against `round_501/scout255_ask_cent_result.json` rows). Scout #380's point estimates come from one exploratory snapshot in the 0.70–0.93 mid band; chalk_capture only records ask 0.88–0.995, so the lower 0.70–0.88 part of Scout's band is not covered and the covered slice is higher-confidence legs where the edge, if any, is smaller. Only **29 games** are available, below Scout's 40+ game test bar, and the blocked slice has only **36 legs**, so intervals will be wide. Kalshi median is derived from the chalk-band ladder mids, not from the full open ladder; recorded asks and mids are not fills.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API):
- `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` (16 snapshots, Dec 2–17, 2026 PT) and `settled.jsonl` (2015: skip the truncated final line if JSON fails; first appearance kept, conflicting duplicates fail).
- Overlap check against `research/model_continuous/round_501/scout255_ask_cent_result.json` rows.

Selection:
1. Snapshot rows: `sport = NFL`, `mtype = TOTAL`; settled ticker; side in `{yes, no}`; `0 < bid < ask < 1`; ask in `[0.88, 0.995]`; `spread <= 0.05`; `0 < hours_to_occ <= 16`; keep the row nearest to 5.0 hours before occurrence per `(ticker, side)` (tie: earliest `fetch_ts`, then sorted file/line); one row per `(ticker, side)`.
2. Cluster by event key = middle token of the ticker (`KXNFLTOTAL-26DEC06BUFNE-...` -> `26DEC06BUFNE`).
3. Per event, build `p_over` points from the selected rows: yes leg `p_over = mid`, no leg `p_over = 1 − mid`, where `mid = (ask + bid)/2`. Kalshi median `M`: take `a` = lowest-strike point with `p_over >= 0.5` and `b` = highest-strike point with `p_over <= 0.5`; if `p_a == p_b` then `M = a.strike`, else `M = a.strike + (p_a − 0.5) / (p_a − p_b) * (b.strike − a.strike)`. Exclude events with no bracket around 0.5.
4. `low = (M <= 41)`; `deep = (|strike − M| >= 7)`; `under = (side == 'no')`, `over = (side == 'yes')`; `y = 1` if settled result equals the quoted side else 0; `fee = 0.07 * ask * (1 − ask)`.

**Metadata-only preflight (no outcome direction opened):** 349 eligible settled NFL TOTAL chalk legs in 29 events (29 games), Dec 3–17, 2026 PT; all 29 events have a Kalshi median. Deep under legs 129 (low-total 27, others 102); deep over legs 140 (low-total 24, others 116); non-deep under 42; non-deep over 38. All 29 events have median totals; 0 unsettled legs.

**Pre-write correction (metadata only, before any outcome direction was opened):** an earlier quick count in this file said 362 legs (deep under 137, low-total 36; deep over 139, low-total 19) because that quick count did not apply the `spread <= 0.05` and `0 < bid < ask < 1` filters. `preflight_look_capacity.py` applies the frozen selection above and reports 349 legs / 27 low-total deep unders (see `look_preflight.json`). The frozen selection rule is unchanged; the outcome scorer uses it, and the corrected counts are 349 / 27 below. The reference to a 36-leg blocked slice is corrected to **27 legs**.

## Metrics and uncertainty

- Portfolio-level bootstrap: 2,000-draw percentile bootstrap resampling whole event clusters, seed `506380` for look 1 and `506381` for look 2.
- Look 1 effect = mean `y − ask − fee` over the blocked slice; 95% CI.
- Look 2 effect = mean `(y − mid)` over deep under legs minus mean `(y − mid)` over deep over legs (independent event resampling in each arm); 95% CI.
- Holm adjustment over these two looks only; p values reconstructed from the bootstrap endpoints the same way as round 505 (`se = distance to null endpoint / 1.959963984540054`; `p = erfc(|effect| / se / sqrt(2))`).
- Descriptive only (not additional registered looks): hit rate, mean ask, mean mid, hit−mid, hit−ask, hit−ask−fee, Brier ask/mid, log loss (clipped to `[0.001, 0.999]`) for: all legs; by low-total and side; deep-under low-total vs deep-under other; low-total over; the four (low, side, deep) cells; each date; each event.

## Look registration and decision rules

- New sample ID: `scout380_nfl_kalshi_total_dec2_17_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before opening outcome directions; register both looks with `look_ledger.register_look` after computing them.
- Report as **exposed_n = eligible legs in the matched cohort**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. If look 1 is >= 0, the scout's low-total deep-under block fails its stated kill criterion on this cohort; if look 1 < 0 with 95% CI below zero, that is an exposed diagnostic in Scout's direction only, still below the 40+ game test bar and mostly overlapping round 501 outcomes. Do not adopt a block or routing rule.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not write outside this round folder, queue status lines, the look ledger, and backlog append.
