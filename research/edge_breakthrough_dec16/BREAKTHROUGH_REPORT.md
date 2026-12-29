# Edge Breakthrough Push — Dec 16–17 2026 (EDGE-BRK-DEC16)

**Verdict: none of the 5 avenues has a real, verified, positive-EV Kalshi edge.** No strategy that can actually be executed has a lower 95% CI above 0 after exact fees, or after fills taken from real trade prints.
The maker cells that looked hugely positive (+60% to +116% ROI, CI above 0) were tested against **real Kalshi public trade prints** and fell apart because of adverse selection. Details are in Mission 1.
No prototype module was written, because nothing passed the gate.

Harness: frozen_evaluator/1.0.0 was run on 46 variants, all logged to experiment_log.jsonl (study EDGE-BRK-DEC16, family edge_breakthrough_dec16). blind_recompute.py was run on the top candidate in each avenue (see top_candidates_blind.json).
Note that PROMOTE_OK means only that the numbers **reproduce**. It does not mean the edge is positive.
CIs are game/event cluster bootstrap 95%. Fees use exact cent-rounded Kalshi fees: taker 0.07·P(1-P), maker 0 (standard) and 0.0175 (maker-fee series). Both maker schedules were tested.

## Data reality (read first)
- **There are no historical Kalshi order books on disk for full seasons.** The 2023-24 to 2025-26 legs (fs_parlay_legs) are priced from sportsbook consensus: the vigged book price plus a devig "fair". So any full-season "maker" test is a proxy (resting at the book's devig fair). It is not a Kalshi fill.
- Real Kalshi bid/ask data on disk: 63,807 period-market pre-tip snapshots (NBA 1Q-4Q/1H/2H, NHL 1P-3P; winner/spread/total/team-total, Nov 6–Dec 15, 260 NBA + ~285 NHL games, settled results). Also NCAAB ncaab_legs (YES and NO asks, so bids are known; NOV + FWD splits) and fs_parlay_forward_legs (real asks only, no bids).
- odds_hist.db ends Oct 21 2026 (NHL) / Apr 2026 (NBA) and does not overlap the forward Kalshi prop data (0 matched NHL legs). **Mission 2's sharp-book-vs-Kalshi test is impossible on current disk data** (Odds API access lost Dec 8).
- No order-book depth or size is captured anywhere (snapshots hold only best bid/ask; candles hold no depth). **OFI cannot be tested.** Avellaneda-Stoikov-style shading was tested as quoting 1¢ and 2¢ behind the bid (see Mission 1).

## Mission 0 — queue re-prioritized (queue_lock.py)
FBQ-034=1, XRES-006=2, XRES-007=3, XRES-008=4, FBQ-031=5, FBQ-033=6, FBQ-032=7. Other queued items that had priority ≤7 were each moved down by 7.

## Mission 1 — Maker (0% fee) vs Taker
**1a. Real Kalshi period books, assuming 100% fills at the bid** (m12_periods_cells.csv):
- Pooled taker: -9.4% ROI [-10.2, -7.5], n=121,276 leg-sides.
- Pooled maker at bid with 100% fill: +13.1%. 23 cells had lower CI > 0, for example NBA period SPREAD YES ≤10¢: +115.7% [+78.2, +157.8], n=3,747. NBA TOTAL NO ≥90¢: +3.5%.
- Under a 50% "winners don't fill" stress, every cell's CI crosses 0 or goes negative.

**1b. Decisive test with REAL public trade prints** (m1_fill_audit_*, 952 tickers stratified over 8 cells, 954 read-only calls).
Setup: a resting order is posted at the pre-tip snapshot bid. It counts as filled only if a later print trades at or through that price on the opposite taker side.
- Fill rate before tip: **0%** in every cell. The snapshot sits at tip in most cases, so there is no queue time left before tip.
- Orders left resting into the game fill 44–92% of the time, **almost all in-game**, and the fill-conditioned hit rate collapses:

| cell | uncond. hit | fill-cond. hit | fill price | maker ROI (real fills) [95% CI] |
|---|---|---|---|---|
| NBA TOTAL NO ≥90¢ | 84.8% | **67.9%** | 88.8¢ | **-23.9%** [-39.8, -10.9] |
| NBA SPREAD YES 10–20¢ | 12.9% | **3.3%** | 10.9¢ | **-68.8%** [-100, -31.7] |
| NBA TOTAL NO ≤10¢ | 9.3% | 0.9% | 4.8¢ | -81.3% [-100, -41.8] |
| NBA SPREAD NO ≥90¢ | 92.1% | 84.6% | 90.4¢ | -6.3% [-17.1, +2.6] |
| NHL SPREAD YES 10–20¢ | 18.0% | 7.9% | 11.6¢ | -27.2% [-69.6, +20.3] |
| NBA TOTAL YES 40–60¢ | 45.7% | 41.1% | 47.1¢ | -11.4% [-31.0, +9.6] |
| NBA SPREAD YES ≤10¢ | 8.7% | 5.1% | 4.8¢ | -11.1% [-82.6, +88.9] |
| **NBA WINNER YES ≤10¢ (top)** | 6.8% | 4.6% | 3.0¢ | **+21.9%** [-69.4, +131.1], n=108, p=0.35 |

- A-S shading (quoting 1–2¢ behind) does **not** fix this. NBA SPREAD NO ≥90¢ goes -7.7% → -8.7% → -9.3% using the "through" fill rule.
- **Conclusion: the maker "edge" in 1a is just the bid-ask spread, and it disappears once real fills are used.** Real adverse selection is worse than the 50% stress in most cells.

**1c. Full seasons (book proxy)** (m4_results.csv):
- Structural NO/Under hits 52.3% against a Shin fair of 50.75% (+1.5 pp, consistent in both seasons).
  - Taker: -6.7% [-7.9, -5.6] in 2024-25 and -6.5% [-7.8, -5.3] in 2025-26.
  - Maker at Shin fair, 100% fill: +2.9% [+1.6, +4.1] and +3.2% [+1.7, +4.5].
  - With 25% adverse selection: -11%.
  - The 1.5 pp edge is smaller than the adverse selection measured in 1b.
- **NCAAB real books** (m1b_ncaab_maker_taker.csv): maker NO on totals ≥90¢ shows lower CI > 0 at 100% fill in both NOV (+2.6%, lo +0.6%) and FWD (+4.0%, lo +1.8%). Every taker cell is negative. Given 1b, this most likely suffers the same in-game adverse selection. Testing it needs NCAAB trade prints (not pulled).
- Exp231 veto plus structural NO plus blend did not produce any positive full-season taker cell.

## Mission 2 — Period markets and sharp-vs-Kalshi
- Sharp-book vs Kalshi: **not testable.** There is no overlapping book data for the Kalshi books on disk (0 matches).
- Period-market favorite-longshot bias exists, but not in a form you can exploit as a taker:
  - Longshot YES ≤10¢ hits below the ask: NBA period SPREAD 7.7% vs 8.3¢, WINNER 5.5% vs 6.3¢. Hit rates fall between bid and ask.
  - Taker NO on ≥90¢ favorites loses 2.2–3.9%.
  - Period markets are **not** more mispriced than full-game markets (compare Mission 5).
- Best period taker cell: NHL period WINNER YES 40–60¢, +6.5% [-4.8, +17.8], n=358, 194 games, BH q=0.67. Not significant. Edge is about 2.6¢ per contract after fees.

## Mission 3 — Breeden-Litzenberger ladders (real bids/asks)
- 7,763 period ladders checked (totals/spreads/team totals). **There were 0 monotonicity or negative-bin arbitrage pairs** (no bid at a higher strike above the ask at a lower strike).
- Prop ladders (forward asks): 0 cross-side arbitrages. 41 of 2,305 adjacent same-side asks are out of order, but none can be traded.
- Leave-one-strike-out smooth ladder fair (fitted at the same timestamp, so no lookahead) has Brier 0.16165, compared with 0.16158 for the mid. **It adds no information.**
  - Taker on the gap: -13.6% [-27.9, +3.0], n=1,836.
  - Maker at gap > 4¢, 100% fill: +60.3% [+46.2, +77.0]. This is a spread artifact, refuted by 1b.

## Mission 4 — Shin devig, log-odds blend, KL ranking
- **Devig method barely matters:**
  - Shin vs multiplicative Brier differs by about 0.00005 in NBA. Shin and additive are the best there.
  - In NFL, multiplicative is marginally better.
  - Shin does not unlock anything (m4_devig_compare.csv).
- **Walk-forward blend:** fitted weights are model ≈0.01–0.13 and market ≈0.85–1.27. The market dominates, and the stat model adds almost nothing.
  - Blend edge > 0, taker: -6.7% (2024-25) and -9.7% (2025-26).
- **KL vs cents ranking:** top-10% by KL gives -13.5% and top-10% by cents gives -11.5% (n=91 each). There is no difference between the two, and both lose.
- **Dec real-ask forward check (zero refit):**
  - NBA model-edge > 0: +2.46% [-4.7, +9.7], n=312, p=0.25.
  - NHL: +2.0% [-3.0, +7.0].
  - NCAAB: every variant is negative. KL top-10 gives -12.1%.

## Mission 5 — Public settled-market scan
- 6,798 markets, 173 calls, 150 s, read-only and unauthenticated.
- The first sports pull used a reference time that turned out to be in-game: occurrence_datetime is the **expected game end**. That pull was discarded (kept as kalshi_settled_scan_v1_contaminated_sports_ref.json) and redone at occurrence −4h (pre-tip).
- Sports pre-tip: NO beats YES in the 20–80¢ range (NO +1.3 to +5.1 pp over the ask, YES -2 to -6 pp). This matches Becker. Best taker cell is NO 40–50¢ at +6.1% [-5.8, +17.5], n=529. It **fails BH** (q=1.0).
- Weather (KXHIGH*, 7 cities, about 17 days, ref 18h before close): NO 50–60¢ shows +22.8% [+3.7, +42.5] but n=48. It is one of about 40 cells, BH q=0.49, and blind_recompute was BLOCKED because n<50. **This is a lead to replicate, not a pass.**

## Friction-to-zero, top candidate per avenue (¢ per contract after fees)
- M1 real-fill NBA WINNER YES ≤10¢: 1.65¢. CI spans -69% to +131%, so this is noise.
- M2 NHL period winner YES 40–60¢: 2.59¢, which is 5.8 pp of a 45¢ price.
- M4 NBA forward edge>0: 1.58¢ (2.1 pp of a 74¢ ask).
- M5 sports NO 40–50¢: 2.87¢.
- M5 weather NO 50–60¢: 13.1¢ (n=48).
- One extra cent of slippage, or one more tick of spread, removes most of these.

## Quote-by-quote audits (no lookahead)
- **M1 biggest real-fill winner:** KXNBA4Q-26DEC05MEMPOR-TIE. YES bid 3¢ taken from the snapshot at 2026-12-05 17:00:00 PT (= tip). Filled by a 2¢ print at 20:57:09 PT, during the game. Settled YES.
  - The fill comes after the quote, and the quote is before the result. No lookahead.
  - It shows the fill happens in-game, which is exactly where the adverse selection lives.
- **M2 biggest winner:** KXNHL3P-26DEC01BUFEDM-EDM, ask 41¢ / bid 40¢, quote 2026-12-01 15:00:00 PT, which is at or before puck drop. Settled at 17:00 PT. Clean.

## #1 concrete path to real profit
The data we have now shows the market's prices beat our models, both as a taker and as a naive maker. The cheapest real lever left is **pre-tip passive quoting with cancel-at-tip**, and it is currently **untestable because we have no early quotes or depth**. To test it:
1. Add a read-only capture of Kalshi best-5 depth for period markets and prop ladders every 5 minutes from T-6h until tip. This uses the public API with no auth. It needs a recorder owner's approval, because recorders were not touched here.
2. Pull public trade prints for the same tickers.
3. Re-run m1_fill_audit using fills before tip only, plus OFI and time-to-tip shading. The gate is a lower CI > 0 on fill-conditioned ROI.

Secondary steps:
- Replicate the weather NO 50–60¢ lead over 60+ days (cheap: about 30 API calls).
- Restore a free sharp-line feed so Mission 2 can run.

Files: m*_*.py, preds_*.csv (46), eval/*.json, frozen_eval_table.csv, top_candidates_blind.json, m1_fill_audit_cells.csv, kalshi_settled_scan.json.
