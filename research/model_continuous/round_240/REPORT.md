The strongest counterargument is that no live observation was scored, so this round does not show that the clock-aware model improves predictions or beats Kalshi. **Verdict: WAITING for scoreable timed data; do not promote. Confidence: high in the bounded field inventory and zero new scores, unknown in the model's live market advantage.**

The [round preregistration](PREREG.md) was committed as `fc95e298c` before the candidate contents were examined. Under the unchanged [clock-paper protocol](../live_clock_2026-11-29/PREREG.md), this round has **0 newly scored live snapshots, 0 games and 0 synchronized live-ask comparisons**. Clock-minus-ignore and clock-minus-ask Brier and log-loss differences are unavailable. There are **0 newly scored exposed real-Kalshi comparisons and 0 new held-out OOS comparisons**. No November 29 live-ticket settlement was opened.

The [inventory](inventory.json) and [script](inventory.py) examine five saved sources without grading outcomes:

| Source | Saved row occurrences | What was found |
|---|---:|---|
| [October 30 live candidates](../../live_snipe/oct30/k250/cands_live.json) | 53 | All 53 contain period, clock and current player-stat text; 13 are YES and 40 are NO. No named snapshot observation time or stored pregame distribution appears among the row fields. |
| [October 30 big500 legs](../../live_snipe/oct30/big500/legs_live.json) | 14 | No named clock, current-stat, observation-time or pregame-distribution field. |
| [October 30 big200 legs](../../live_snipe/oct30/big200/legs_live.json) | 14 | No named clock, current-stat, observation-time or pregame-distribution field. |
| [November 10 chosen legs](../../live_snipe/nov10_more/chosen_B100live.json) | 10 | No named clock, current-stat, observation-time or pregame-distribution field. |
| [November 21 market snapshot](../../live_snipe/nov21_t9/live_markets.json) | 500 | Market data without a player state or a saved pregame distribution; market update fields do not establish the separate snapshot or quote observation time. |

These are row occurrences, not independent comparisons; files can overlap. The October 30 [generator](../../live_snipe/oct30/k250/live.py) fetched player state and market data separately and records no per-observation timestamps in its output. Its saved `p` blends its live model with the market midpoint, and its `live_model` uses a different remaining-rate method. Neither is the frozen clock protocol's independently reconstructed probability. The saved clock text and price therefore do not establish a synchronized eligible comparison. This is a bounded inspection, not proof that an eligible companion or another source cannot exist. A separate assertion pass verified all five source hashes and counts, the 53 clock and stat strings, and their side counts.

The December 1 [printed reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already existed. CURRENT 4 and 5 remain blocked; CURRENT 6 remains OPEN / WAITING because its grade file still hashes to `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1`. A limited filename search in `data/`, `scripts/` and `research/codex_manager/` found no identifiable unioned historical-tier ledger, so CURRENT 9 remains OPEN / WAITING. CURRENT 10's prospective-only capture cannot be scored in this round and is excluded by the round instructions. The queue's stop rule forbids another round that only rescores already-exposed cohorts; no such diagnostic was rerun.

Next, score an authenticated pre-end player snapshot with a prior-only pregame distribution and final outcome; a market comparison also requires a synchronized native YES ask. **0 models or policies were promoted.** No bets, orders, RFQs, spending, Firecrawl use, live database writes or production changes occurred.

VERDICT_SUMMARY: WAITING for scoreable clock data with 0 newly scored exposed real-Kalshi comparisons, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
