# Round 501 preregistration — Scout #255 Kalshi ask-cent clustering on settled chalk_capture legs (exposed)

Written 2026-12-17 ~18:25 PST, before opening outcome directions by ask-cent class for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (last frozen audit: 0 eligible snapshots in 0 games, 0 timed asks; the queue bars repeating that source scan). CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable this round; CURRENT 15 is BLOCKED for full-window completion; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks for this date: the December 17 printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/2026-12-17_REFRESH.md` (written by round 497) and is not repeated. The frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks and its source scan is not repeated. The November 29 holdout remains BLOCKED; this round adds **0 qualifying held-out OOS comparisons**. The round 450 CBB M_all capture already took its first sealed look in round 497 (44 prospective comparisons); it is not re-scored and its other passes are not opened.
- Round 499 timed out with no files or findings (`freebuff.log` = `timeout`); there was no partial work to finish.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #255** (`scout-2026-12-09-255`, in `research/scout/FINDINGS.md`, script `research/web_scout/scout255_round_ask.py`). It is logged OPEN, was computed on the forward tracker (6,023 settled legs, Dec 4–9), and is not yet in `IDEA_QUEUE.md`. This round scores it on a separate, unused real-Kalshi archive: `research/strategy_lab/chalk_capture/data/` (snapshots Dec 2–17, 2026 PT; 44,675 settled tickers as of the December 17 fetch). No prior `model_continuous` round has scored a cohort from this archive; round 497 used 22 tickers in its settled file only as a cross-check for its round 450 look. The forward tracker and CBB shadow cohorts scored in rounds 494/496/498/500 are not used.

## Hypothesis and strongest counterargument

Scout #255's exploratory forward-tracker diagnostic found that among near-tip objectively priced legs with ask 0.70–0.97, asks ending one cent above a round five-cent level (cents 1 or 6, e.g. 0.91, 0.96) hit +1.2 pp over the ask (n=1,268, game-clustered SE 0.9), positive in both time halves (+1.0 through Dec 6, +1.5 after), while round asks (0/5) hit −0.4 pp and other cents ran −0.9 to −1.1 pp. The claim is that a leg quoted one cent above a round level is cheap relative to the round level below it. This round asks whether that ask-cent class has a higher ask-side hit-minus-ask than all other ask-cent classes on settled real-Kalshi 0.88–0.995 asks from the chalk_capture archive.

The strongest counterargument is that this is a small price-microstructure effect found by exploring four cent classes (about 1.5 SE) on already-settled data, and it is being re-tested as an exposed diagnostic on another already-settled archive (Dec 2–16 games, all outcomes known before this preregistration). The chalk_capture universe is also selected differently from Scout #255's: asks are restricted to 0.88–0.995 (no 0.70–0.87 legs), the snapshot is the one nearest 5 hours before Kalshi occurrence (about 2 hours before start, not the last quote within 3 hours of tip), spread is capped at 5¢ to drop wide/dead quotes, and most legs are props and CBB/CBB ladder rungs rather than the forward tracker's mix. A positive or negative result would not justify a rule or production change. Row outcomes are correlated within events (all rungs of a ladder and both sides of a market), so game/event clustering matters; wide-spread dead-book asks and one-sided thin quotes could distort hit rates if not excluded. Recorded asks are not verified fills, and no fee-adjusted return is claimed.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API): `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` and `settled.jsonl`.

1. Settled tickers: rows in `settled.jsonl` with `result` in `{yes, no}`. `scalar` and unparseable rows are excluded. One settlement row per ticker (first appearance kept if duplicated; conflicts fail the run).
2. Snapshot rows: `side` in `{yes, no}`; finite `ask`, `bid`, and `spread` (or `ask - bid`) with `0 < bid < ask < 1`; ask in the capture range `[0.88, 0.995]`; spread `ask - bid <= 0.05 + 1e-9`; finite `hours_to_occ` with `0 < hours_to_occ <= 16`.
3. Per `(ticker, side)`, keep the snapshot row with `abs(hours_to_occ - 5.0)` smallest. Ties keep the earliest `fetch_ts`, then the first file/line in sorted order.
4. One row per `(ticker, side)`. Cluster by `event` (required nonempty; rows without an event are dropped).
5. Define `ask_cents = round(ask * 100)`, `tagged = (ask_cents % 5 == 1)` (cents ending in 1 or 6, one cent above a round five-cent level). `rest` is all other cents. Descriptive four-class split: round `mod 5 == 0`; one below round `mod 5 == 4`; one above round `mod 5 == 1`; other `mod 5 in {2, 3}`.

**Metadata-only preflight (no outcome directions opened by ask-cent class):** 31,414 eligible legs in 2,610 events; by cent mod 5: 4,541 (0), 4,708 (1), 4,825 (2), 8,173 (3), 9,167 (4). By sport/market: NBA props 9,045; NHL props 6,815; CBB totals 5,269; CBB spreads 4,500; NBA spreads 1,664; NBA totals 1,496; NHL totals 616; CBB game moneylines 541; remaining NFL/NHL/NBA game/spread/total rows smaller. Occurrence range 2026-12-02T19:00Z to 2026-12-17T06:30Z.

## Fixed contrast and metrics

Outcome `y = 1` if the settled result equals the quoted side, else `0`. For each row the ask-side residual is `r = y - ask` (positive means the ask understated the hit rate, i.e. the leg was cheap). Paired ask loss: Brier `(ask - y)^2` and log loss `-[y log p_a + (1-y) log(1-p_a)]` with `p_a` clipped to `[0.001, 0.999]`.

- Primary look: `mean(y - ask | tagged) - mean(y - ask | rest)`.
- Secondary look: `mean((ask - y)^2 | tagged) - mean((ask - y)^2 | rest)` (negative means tagged ask is better calibrated).

Uncertainty: 2,000-draw percentile bootstrap resampling whole `event` clusters (seed `501255`). Each draw resamples the event clusters with replacement, computes the legs-weighted mean within tagged and within rest, and takes the difference; draws missing either arm are redrawn. Report the 95% interval and legs/event counts. Because clusters span multiple rungs, the event-clustered interval is the primary uncertainty statement.

Descriptive only: per-class and per-sport/market counts, hit rate, mean ask, hit-minus-ask, Brier and log loss, and no threshold searches or model refits. The `chalk_capture` archive has no model probability, so this is a market-calibration test, not a model-vs-ask test.

## Look registration and decision rules

- New sample ID: `scout255_ask_cent_chalk_dec2_17_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before opening outcomes; if capacity is insufficient, do not score. Register both looks with `look_ledger.register_look` after computing them; Holm adjustment is over these two looks only.
- Report as **exposed_n = eligible legs**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. Do not add a cent-based rule, do not change floors, and do not alter any model. If the point estimate replicates Scout #255's direction with a game-clustered interval excluding zero, say it is an exposed same-sign replication on a separate archive that still needs a prospective frozen test; if it does not, record the non-replication.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not run the forward tracker grader or write outside this round folder, queue status lines, the look ledger, and backlog append.
