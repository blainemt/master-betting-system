# Round 502 preregistration — Scout #349 log-opinion-pool weights (cal_p vs Kalshi mid), Dec 17, 2026 PT near-tip increment (exposed)

Written 2026-12-18, before opening outcome directions by sport for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (last frozen audit: 0 eligible snapshots in 0 games, 0 timed asks; the queue bars repeating that source scan). CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable this round; CURRENT 15 is BLOCKED for full-window completion; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks for this date: the December 17 printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/2026-12-17_REFRESH.md` (written by round 497) and is not repeated. The frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks and its source scan is not repeated. The November 29 holdout adds **0 qualifying held-out OOS comparisons**. The round 450 CBB M_all capture already took its first sealed look in round 497 (44 prospective comparisons); it is not re-scored and its other passes are not opened.
- Round 499 timed out with no files or findings (`freebuff.log` = `timeout`); there was no partial work to finish. Rounds 500 and 501 are complete.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #349** (`scout-2026-12-11-349`, in `research/scout/FINDINGS.md` #349; script `research/web_scout/scout349_log_pool_weight.py`). It is logged OPEN, was computed on forward-tracker legs Dec 3–13 (n=9,603 near-tip), and is not yet in `IDEA_QUEUE.md`. This round scores it on the fresh Dec 17, 2026 PT near-tip forward-tracker increment, which no prior round scored: 0 overlap with the scored ticker-sides in rounds 494, 496, 498 and 500. The chalk_capture archive scored in round 501 and the CBB shadow archive scored in round 498 are not used.

## Hypothesis and strongest counterargument

Scout #349 (after Pitcan, arXiv 2608.11505) fit a log-opinion pool `p = sigmoid(w*logit(cal_p) + (1-w)*logit(mid))` on near-tip forward-tracker legs (last quote within 3 hours of tip). In its walk-forward sample the Kalshi mid absorbed `cal_p` in CBB and NHL: high-band log loss cal 0.3820 vs mid 0.3666 vs pool 0.3687; by sport CBB cal 0.3758 vs mid 0.3463, NHL 0.4240 vs 0.4212, NBA 0.3773 vs mid 0.3745 vs pool 0.3781. On legs with own probability >=0.80, hit-minus-p was -0.0076 by cal, +0.0055 by mid, +0.0026 by pool. Its stated rule (test only): near tip, rate CBB/NHL legs on the mid for the 80% floor; NBA keeps a small cal weight (~0.3). This round asks whether, on a fresh settled near-tip increment, `cal_p` has higher Brier than the Kalshi mid in CBB+NHL (supporting "mid absorbs cal_p") and whether it is lower in NBA (supporting keeping a cal weight in NBA).

The strongest counterargument is that this is an exposed, same-family continuation on already-settled outcomes, not held-out OOS. Scout #349 explored many pool-weight fits by sport and band on Dec 3–13 forward-tracker legs, and rounds 494/496/498/500 already examined overlapping near-tip forward-tracker legs (same leg construction, different dates and questions); the scout's own note says it overlaps #285–287 and #337. The Dec 17 PT increment is a single night: only 26 games (NBA only 3 games, 313 sides; CBB+NHL 23 games, 357 sides), so game-clustered intervals are wide and the NBA arm has just 3 clusters. The Kalshi mid is not an ask and is not a fill; recorded quotes are not verified. A positive or negative result would not justify a rule or production change.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API): append-only `research/forward_tracker/log.jsonl` and `research/forward_tracker/results.jsonl`, plus the exclusion lists of scored ticker-sides in `research/model_continuous/round_494/scout233_result.json`, `round_496/scout243_tip_buckets_result.json`, `round_498/cbb_shadow_mid_cal_result.json`, and `round_500/scout243_tip_time_dec16_result.json`.

1. Settled tickers: rows in `results.jsonl` with `status` in `{finalized, settled}` and `result` in `{yes, no}`; `void` and unparseable rows are excluded. One settlement row per ticker.
2. Log candidates: rows with non-null `ask`, `bid`, `cal_p`, `tip`, `logged_at`; side in `{yes, no}`; parseable timezone-aware timestamps; `0 < ask < 1`, `ask > bid > 0`, `0 <= cal_p <= 1`.
3. Compute `lead = (tip - logged_at)` in hours and keep `0 < lead <= 3`.
4. Keep the row with the smallest positive `lead` (closest to tip); exact ties keep the earliest log appearance. Keep rows whose `tip` converts to US/Pacific date **2026-12-17** (settlement may be Dec 17 or Dec 18 PT).
5. Exclude every `(ticker, side)` scored in rounds 494, 496, 498 and 500.
6. One row per `(ticker, side)`. Cluster by `game_id` if present else `event`; rows without a cluster are dropped.

**Metadata-only preflight (no outcome direction opened by sport):** 670 eligible near-tip sides in 26 games: NBA 313 sides / 3 games, NCAAB 232 / 15, NHL 125 / 8. CBB+NHL = 357 sides / 23 games. High-band counts: mid >= 0.80 = 438 sides; cal_p >= 0.80 = 456 sides. Overlap with scored ticker-sides in rounds 494/496/498/500 = 0.

## Fixed contrasts and metrics

Outcome `y = 1` if the settled result equals the quoted side, else `0`. `mid = (ask + bid) / 2`. `cal = cal_p`. Brier loss `B(p) = (p - y)^2` (lower is better).

- **Primary look (registered):** CBB+NHL (`ncaab` and `nhl`) mean `B(cal) - B(mid)` over all eligible sides in those sports. Positive means `cal_p` is worse than the mid (supports Scout #349's "mid absorbs cal_p" for CBB/NHL).
- **Secondary look (registered):** NBA mean `B(cal) - B(mid)` over all eligible NBA sides. Negative means `cal_p` is better than the mid (supports keeping a cal weight in NBA).

Uncertainty: 2,000-draw percentile bootstrap resampling whole `game_id` clusters (seed `502349`). Each draw resamples the clusters with replacement and computes the legs-weighted mean of `B(cal) - B(mid)` within the arm; report the 95% interval and legs/game counts.

Descriptive only (not additional registered looks): per-sport and per-market counts, hits, mean `cal_p`, mean `mid`, mean `ask`, hit-minus-cal/mid/ask, Brier and log loss for cal, mid and ask (log loss with `p` clipped to `[0.001, 0.999]`), and the same summary on the `cal_p >= 0.80` and `mid >= 0.80` subsets. No pool-weight refit, no threshold search, no model edit.

## Look registration and decision rules

- New sample ID: `scout349_log_pool_dec17_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before opening outcome directions; if capacity is insufficient, do not score. Register both looks with `look_ledger.register_look` after computing them; Holm adjustment is over these two looks only.
- Report as **exposed_n = eligible sides**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. Do not change any live blend, floor, or model. If the CBB+NHL arm shows `cal_p` worse than mid with a game-clustered interval excluding zero, say so as an exposed same-direction replication that still needs a frozen prospective test; otherwise record the non-replication.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not run the forward tracker grader or write outside this round folder, queue status lines, the look ledger, and backlog append.
