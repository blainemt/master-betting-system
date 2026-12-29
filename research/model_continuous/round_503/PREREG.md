# Round 503 preregistration — Scout #357 early-vs-late Kalshi mid timing check, Dec 14+, 2026 PT settled increment (exposed)

Written 2026-12-18 ~07:15 PT, before opening outcome directions for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (frozen audit stays at 0 eligible snapshots in 0 games and 0 timed asks; the queue bars repeating that source scan). CURRENT 4/8/13/14/15/16/19 and P1/P3–P5/P6 are BLOCKED, locked, DONE, or not scoreable this round. P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Round 499 timed out with no files or findings (`round_499/freebuff.log` = `timeout`); there was no partial work to finish. Rounds 500, 501 and 502 are complete.
- Assigned checks for this date: the December 18 printed Model % reliability refresh did not yet exist; this round writes `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md`, reproducing the verified 5,020-side November 29 table with 0 newly scored sides. The frozen live-clock paper test remains WAITING (`live_clock_2026-11-29/output.json`: `status=blocked_no_eligible_join`, n=0) and its source scan is not repeated. The November 29 holdout adds **0 qualifying held-out OOS comparisons**. The round 450 CBB M_all capture already took its first sealed look in round 497 (44 prospective comparisons) and is not re-scored. Round 450's sealed file is not opened.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #357** (`scout-2026-12-15-357`, in `research/scout/FINDINGS.md` and `research/scout/hypotheses.jsonl`; script `research/web_scout/scout357_early_vs_late_mid.py`). It is not in `IDEA_QUEUE.md` and no prior `model_continuous` round has scored it. Its own stated holdout is **legs tipping on/after 2026-12-14 PT**, re-run weekly, with 3,000+ new legs needed to keep the early-entry-is-free reading.

## Hypothesis and strongest counterargument

Scout #357 found on Dec 3–13 forward-tracker legs that Kalshi mids barely move between 4–8 hours before tip and within 1 hour of tip: Brier of the early mid and the late mid were both 0.1280 on 7,891 paired legs, mean |drift| 1.2¢, and 95% of `mid >= 0.80` floor legs drifted under 3¢. Its reading: early placement (standing order #4) costs no probability information, only the wider early ask spread (~0.5 pp per leg). This round tests that reading on the scout's own post-Dec 14 holdout: does the late mid beat the early mid on Brier, and does late drift carry information about the outcome (NBA slope of `y - early_mid` on `late_mid - early_mid`)?

The strongest counterargument is decisive for interpretation: **this is an exposed diagnostic, not held-out OOS.** Every game in the cohort settled before this preregistration. Scout #357 was written Dec 15 after the Dec 14 date, and the eligible cohort has no Dec 14–15 legs because no linked early/late quote pairs exist on those dates; it is December 16–17 PT only. Furthermore 1,504 of 1,684 holdout ticker-sides were already scored as exposed near-tip rows in rounds 496/500/502 (different questions, same outcomes seen), and the remaining 180 clean ticker-sides are all one date (Dec 16) with only 1 floor leg. The early mid is not an ask and neither mid is a verified fill; the sample is far below Scout #357's own 3,000-new-leg bar, so neither its keep nor kill threshold can be hit this round. No direction or production change follows from any sign here.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API): `research/forward_tracker/log.jsonl` and `research/forward_tracker/results.jsonl`.

1. Settled tickers: rows in `results.jsonl` with `status` in `{finalized, settled}` and `result` in `{yes, no}`; `void`/unparseable rows and conflicting tickers are excluded.
2. Candidate quote rows in `log.jsonl`: `src == "live"`, ticker settled, non-null `ask` and `bid`, parseable timezone-aware `tip` and `logged_at`, `ask > bid > 0` and `ask - bid <= 0.06` (same ≤6¢ book filter as Scout #357), `0 <= lead <= 8` hours with `lead = (tip - logged_at)`.
3. Pair by `leg` (= `ticker:side`): early quote = the row with `4 <= lead <= 8` and the **largest** lead; late quote = the row with `lead <= 1` and the **smallest** lead. Require both to exist for the same leg and the same ticker/side.
4. Keep legs whose early quote `tip` converts to a US/Pacific date on or after **2026-12-14**.
5. Record overlap with scored ticker-sides `(ticker, side)` in `round_494/scout233_result.json`, `round_496/scout243_tip_buckets_result.json`, `round_498/cbb_shadow_mid_cal_result.json`, `round_500/scout243_tip_time_dec16_result.json`, `round_502/scout349_log_pool_dec17_result.json`. The overlap is reported, not removed, because this is an exposed diagnostic of a different contrast (early vs late mid on the same leg). The non-overlapping subset is reported as a descriptive subcheck only.

**Metadata-only preflight (no outcome direction opened):** 9,575 paired legs all dates; **1,684 holdout legs in 84 games** on PT dates 2026-12-16 (1,317) and 2026-12-17 (367); sports NBA 1,005, NCAAB 592, NHL 87; `early_mid >= 0.80` floor legs in the holdout. Overlap with prior scored ticker-sides = 1,504; non-overlapping remainder = 180 legs / 26 games (all Dec 16; NBA 150, NCAAB 23, NHL 7; floor legs = 1).

## Fixed contrasts and metrics

Outcome `y = 1` if the settled result equals the leg side, else `0`. Early mid `e = (ask_early + bid_early)/2`; late mid `l = (ask_late + bid_late)/2`; drift `d = l - e`.

- **Primary look (registered):** `D = Brier(early) - Brier(late) = mean[(e-y)^2 - (l-y)^2]` over all 1,684 holdout legs. Positive means the late mid beats the early mid; Scout #357's keep rule uses `|D| <= 0.001` on 3,000+ legs and kill `D >= 0.002`.
- **Secondary look (registered):** NBA-only OLS slope of `(y - e)` on `d` over the 1,005 NBA holdout legs (Scout #357's slope check; 1 = late mid fully right; kill rule slope >= 0.9).

Uncertainty: 2,000-draw percentile bootstrap resampling whole game clusters (`game_id` else `event`), seed `503357`; report 95% intervals, leg/game counts. Holm adjustment over these two looks only.

Descriptive only (not additional registered looks): per-sport Brier early/late, mean |drift|, slope; floor subset (`early_mid >= 0.80`): n, hit rate, mean early/late mid, mean hit−early-ask and hit−late-ask with game-clustered SE, drift buckets (<= −3¢, flat, >= +3¢); the 180 non-overlapping legs with the primary contrast and a game-clustered interval.

## Look registration and decision rules

- New sample ID: `scout357_early_vs_late_dec14_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before opening outcomes; if capacity is insufficient, do not score. Register both looks after computing them with `look_ledger.register_look`.
- Report as **exposed_n = 1,684**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. Because n < 3,000 new legs, neither keep nor kill threshold is adopted; record the observed D, slope and non-overlap subcheck for a future multi-date frozen check.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not run the forward tracker grader or write outside this round folder, queue status lines, the reliability refresh file, the look ledger, and backlog append.
