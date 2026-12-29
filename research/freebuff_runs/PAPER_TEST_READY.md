# PAPER_TEST_READY — Top-10 ranked candidate summary for Blaine

Generated: 2026-12-28T06:37:00Z UTC  
Scope: master audit of all captured betting/modeling ideas; holdout strictly `max_date <= 2026-12-26`; real Kalshi pregame asks (period studies) or existing F3 real-ask panels; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; `translated_main_fair` never used for ROI; no bets or trading APIs called.

## Bottom line

**0 candidates are PAPER_TEST_READY. No live or paper promotion is recommended from this audit.** No captured idea has a certified forward out-of-sample t-stat >= 3.0 with real-fee positive EV after multiplicity, realistic fills, and replication. The 10 rows below are the closest near-misses, ranked by credibility of forward evidence. They are a **forward-shadow watchlist**, not approved tests.

The three newly tested period-market ideas (MA-01, MA-02, MA-03; 49 ET dates, 79,340 real Kalshi period snapshots) all returned **NO EDGE** with 0 BH-certified winners (63 + 101 + 9 formal variants).

## Top 10 closest candidates (ranked; NONE approved)

| Rank | Candidate | Sport | Forward real-ask evidence (<= 2026-12-26) | Red-team failure / why not ready | Status |
|---:|---|---|---|---|---|
| 1 | FBQ-WIN85 / W2-D27: NBA KXNBAREB YES line 3.5-4.5, ask 85-90c (4+ rebounds) | NBA | F3 Dec-2026 real asks: n=96, 70 games, 17 dates; mean ask 0.884; hit 95.8%; exact-fee ROI +7.30%; date-clustered t=3.31; BH q=0.0378; train +5.7%, test +8.3% (n=60) | Post-hoc pick from 351 formal tests / 22 BH hits (5 certified, all subsets of this one slice). Prior-season real-vig outcome-only hit 87.45% (n=1,960; 86.3/86.9/89.1% by season) vs ~89.2% fee break-even. Adjacent lines 1.5/5.5/7.5 are not positive. Forward-leg RFQ ticket haircut turns k=3-12 negative (-1.7% to -8.2%). | Forward-shadow only; NOT PAPER_TEST_READY |
| 2 | SLQ-059 / SLQ-062: NBA period totals high-price arm (85c nominal; bimodal asks) | NBA | n=83, 44 games, 15 dates; mean ask 0.8498; hit 93.98%; ROI +9.30%; BH q=0.0129; date-clustered CI [7.4%, 13.8%] | Parent fails Holm (q=0.168); bimodal ask composition; only 15 dates / 44 games; leave-one-date-out and realistic-slippage fragility; no maker-depth evidence. SLQ-062 verdict: DIAGNOSTIC WATCH ONLY. | Diagnostic watch; NOT PAPER_TEST_READY |
| 3 | MA-03 (new): Period corr stack: 1H total NO + 1Q total NO (same game) | NBA/NCAAB | n=302, 302 games, 46 dates; mean product of asks 0.7749; joint hit 0.8477; lift 1.057; ROI at 0% RFQ haircut +7.06%; t=2.14; BH q=0.084; train +8.24%, test +5.77% | Not BH-certified (q=0.084) and t<3. Break-even RFQ haircut = 0.932; empirical haircut 0.834-0.862 makes ROI -10.38% to -7.44%. No ask sizes/depth in snapshot; single 49-date season. Real correlation exists (~1.06x) but listed product already prices it. | Watchlist only; NOT PAPER_TEST_READY |
| 4 | MA-02 (new): Period total basis: 1H total vs Q1+Q2 totals, delta >= 0.10 | NBA/NCAAB | n=182 events, 44 dates; mean price 0.507; hit 57.69%; exact-fee ROI +9.47%; date-clustered t=2.05; BH q=0.185; train +16.0%, test +3.7% | Fails BH q<=0.05 (q=0.185) and t<3. Test-period ROI only +3.7%. Delta=0.25 arm train +12.8% -> test +0.03%. 2H-vs-Q3+Q4 cells are negative. Single-season 49-date window. | Watchlist only; NOT PAPER_TEST_READY |
| 5 | MA-02 (new): Period winner/total overlay: NBA 2H total 17.5 vs spread-implied fair (n=102) | NBA | n=102, 26 dates; mean cost 0.555; mean payoff 0.657; ROI +12.28% post-fee; t=1.89; p=0.035 one-sided; train +28.8%, test +11.6% | Fails multiplicity: 93 overlay cells, BH q=1.0. 26 dates only and tail threshold cells were selected post hoc; no RFQ/depth test; cost split between YES/NO not subjected to maker sim. | Watchlist only; NOT PAPER_TEST_READY |
| 6 | FBQ-WIN85: NCAAB KXNCAAMBSPREAD YES extreme alt line 90-96c | NCAAB | n=58, 49 games, 15 dates; mean ask 0.949; hit 100%; ROI +4.38%; t=19.16; BH q=1.4e-9; train +4.9%, test +4.0% | Small all-hit sample (58 legs, 15 dates); zero variance makes t meaningless; one miss erases ~18 wins; no independent season validation; outside 85-95% core; tail selection after scanning 291 tests. | Watchlist only; NOT PAPER_TEST_READY |
| 7 | MA-01 (new): NBA 1H TEAMTOTAL YES 85-90c | NBA | n=305, 179 games, 34 dates; mean ask 0.8706; hit 90.49%; hit-price +3.44pp; exact-fee ROI +2.81%; t=1.10; BH q=1.0; train +6.82%, test +2.10% | Not statistically significant (t=1.10) and far from BH (q=1.0 over 63 variants); ROI < 3% and single 49-date season; no RFQ/maker depth test. | Watchlist only; NOT PAPER_TEST_READY |
| 8 | FBQ-WIN85: NBA KXNBA3PT YES line 0.5, 85-90c | NBA | n=210; ROI +4.2% post-fee; BH q=0.111 | Fails BH q<=0.05; no forward season replication; 0.5 three-pointer line near market efficiency. | Not ready |
| 9 | FBQ-WIN85: NHL KXNHLPTS NO line 1.5, 80-85c | NHL | n=416; ROI +3.8% post-fee; BH q=0.348 | Fails BH q<=0.05 by wide margin; small positive ROI within fee noise. | Not ready |
| 10 | FBQ-WIN85: NBA KXNBAAST YES line 3.5-4.5, 85-90c | NBA | n=71; ROI +6.1% post-fee; BH q=0.228 | Small n=71; fails BH q<=0.05; single-month window; no prior-season replication. | Not ready |

## Prior EDGE / PROMOTE labels that do NOT qualify

| ID | Label | Audit result |
|---|---|---|
| FBQ-704 | Antifragile ladder EDGE/PROMOTE | Expected-metric gate only; realized P&L ROI not statistically supported (18 slates); superseded by FBQ-705 (NO EDGE) and FBQ-712 (NO EDGE). |
| FBQ-216 | Same-player K=4 aligned combo frontier | Historical F1/F2 proxy ROIs +33%/+39%; F3 real-ask 2026-27 does NOT confirm (-1.1% pooled / -15.7% NBA); post-Dec-9 fills unobserved. |
| FBQ-382 | Market-anchored coach blowout mixture | Brier/log-loss improvement only; taker folds n_traded=0; F3 has 1 date / 3 games; historical B1 is translated fair; no executable ROI edge. |
| FBQ-378 | Regime-switching CVaR Kelly governor | Later audit verdict: NO EDGE / NOT a deployable fix (EDGE_plus_DEPLOYABLE_FIX=False); top-3 universe ~98% High regime, switch not isolated. |
| FBQ-296 / 311 / 313 | NFL <1h / <90m conformal abstain | F1 +10.8% / F2 +15.3% on proxy asks; NFL has no real-ask F3 period/forward panel; untestable on real asks with current data. |
| FBQ-188 | Prior-fit calibration edge | F3 real-ask selected ROI -2.15% (n=650); historical proxy edge erased by real asks. |
| FBQ-354 | Thin-book high-tail vend | Proxy/book prices only; F3 real-ask lacks thin-book fields; no executable ROI. |
| FBQ-622 / 625 / 623 | Containment SGP / combo overlays | Retracted or killed by CoS-087/088; no deployable edge. |
| FBQ-259 / 295 | Dispersion stake scaling / ask-absorption slope | Holm q=0; no certified real-ask edge after multiplicity. |

## What must be true before Blaine approves a paper test

1. **Forward-only after 2026-12-26:** candidate definition frozen now; evaluated on new ET dates as quotes arrive (at least 15 ET dates / 50+ legs for single-leg cells; 15+ dates for period stacks). Do not use the Dec 2026 window as both selection and confirmation.
2. **Real asks + exact fees:** taker ROI at recorded Kalshi ask, `ceil(0.07*p*(1-p)*100)/100`; no `translated_main_fair` or proxy-book prices.
3. **Multiplicity control:** pre-register one rule per sport/market/side/band; BH q <= 0.05 and date-clustered t >= 3.0 (or cluster bootstrap CI lower bound > 0 after fees).
4. **Fill realism:** for parlays/RFQ combos, apply the empirical haircut (0.834-0.862 from FBQ-400 shadow sim, or a live depth-based haircut). MA-03 needs haircut > 0.932 to stay positive; current empirical haircut fails.
5. **Paper test on single contracts only**, with Blaine's explicit approval; no live promotion until the paper ledger passes.
6. **Ledger:** every new test appended to `research/freebuff_runs/hypothesis_families.jsonl` and `experiment_log.jsonl` via `frozen_evaluator.append_log`.

## Suggested zero-cost forward-shadow list (no bets)

1. NBA KXNBAREB YES line 3.5-4.5 at 85-90c (FBQ-WIN85/W2) — log quotes/outcomes only; test whether the prior-season 87.4% hit rate repeats. It is a post-hoc slice with historical break-even failure and negative RFQ tickets.
2. NBA 1H team total YES 85-90c (MA-01) — log real quotes; full-period panel showed +2.8% ROI, t=1.10, q=1.0.
3. Period 1H total NO + 1Q total NO stack (MA-03) — log quote pairs; correlation lift ~1.057 exists but current RFQ haircut makes ROI -10.4%.
4. Period total basis 1H vs Q1+Q2 delta>=0.10 (MA-02) — log real quotes; test ROI +9.5% was q=0.185.

## Files

- Full audit and tagged inventory: `research/freebuff_runs/ALL_TIME_IDEAS_INVENTORY.md`
- Machine-readable catalog: `research/freebuff_runs/master_audit_work/all_ideas.csv`
- New period studies: `research/freebuff_runs/ma01_period_high_price_scan.{md,json}`, `ma02_period_parity_basis.{md,json}`, `ma03_period_corr_stacks.{md,json}`
- Multiple-testing ledger: `research/freebuff_runs/hypothesis_families.jsonl`
