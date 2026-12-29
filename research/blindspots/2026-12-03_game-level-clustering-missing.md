# Risk's effective_n_bets clusters on leg IDs, but Dec 3 tickets died by game (2026-12-03, pass 62)

**Claim under test:** Risk's readout (research/risk/cluster_overlap.py, 23a450537 / e039d15f0) says Dec 3 is 15 effective bets out of 30 tickets, and "ruin math uses clusters, not tickets." The script clusters on exact (ticker, side) leg overlap of more than 50%. Two tickets that hold *different* legs on the same game count as independent.

**Evidence (public Kalshi GET /markets on all 390 unique leg tickers of the 30 live Dec 3 receipts, about 6:35 PM PT; read-only):**
- 34 leg-sides are finalized: 25 won, against 28.4 expected at the ask (27.8 at cal_use). CBB is 19 of 27 (expected 22.4 at the ask, sd about 1.9). At ask >= .80, CBB is 13 of 17 (expected 15.1). NBA is 6 of 7.
- **9 of 30 tickets are already dead**, $9.41 of $31.46 all-in. Independent legs priced at the ask predict 5.6 dead (6.1 at cal_use). Results & Grading's 6:20 PM entry listed 1 settled and 2 dead, so the ledger is 6 dead tickets behind. That is a timing lag, not an error.
- The 9 misses come from 4 games, and 3 of those games are CBB. **SDAK@UNF**: total over 148 YES, over 150 YES and SDAK -8 NO all missed (1 of 4 legs won). **JMU@ELON**: ELON spread 2 NO, ELON spread 6 NO and JMU ML YES all missed (2 of 5 won). **BING@LMC**: total over 124 YES and over 129 YES both missed (2 of 4 won). WAS@MIA: T. Johnson 10+ NO missed (6 of 7 won). The other 3 finalized games went 14 of 14.
- **A game, not a leg, killed tickets:** JMU@ELON was on 6 tickets and killed 5. SDAK@UNF was on 6 and killed 4. BING@LMC was on 3 and killed 3. Mostly these were *different* lines of the same game (148 vs 150, ELON2 vs ELON6 vs JMU ML), which a leg-ID overlap test cannot see.
- **Game concentration:** the 30 tickets average 28.1 legs over 14.6 games, drawn from only 39 games. WSH@EDM is on 27 of 30 tickets ($28.31 of $31.46). UTA@VGK and BUF@CGY are on 23 each, and 7 more games are on 19-21 tickets each. Clustering on the same >50% rule over *game* sets gives **2 effective bets**, not 15. Even an 80% game-overlap threshold gives 14.

**Why it matters:** the per-leg outcomes within a game are positively dependent. Tonight showed it for CBB totals and spreads, and pass 2026-12-03_nhl-no-game-factor-compounds showed it for NHL NO. The day's 30 tickets therefore behave like a few bets on about 10 shared games. Risk-of-ruin and the "spread the ladder" logic both overstate diversification. The tonight-only leg shortfall (CBB 19/27 vs 22.4) is one night and proves no edge sign. It is consistent with the pass 56 residual: CBB cal_use = min(ask, p_cal) prices every one of the 8 CBB misses at the full ask.

**Reproduction:** take the Dec 3 live rows in data/real_kalshi_combos.jsonl (30 tickers, slate_date 2026-12-03). For each leg ticker, GET https://api.elections.kalshi.com/trade-api/v2/markets?tickers=... in batches of 40. A leg is won if result == side. Game key = the second dash-field of the leg ticker. Union-find tickets whose game sets overlap by more than 50% of the smaller set.

**Money at stake:** $31.46 today, 9.41 of it already lost. Structurally, every ladder day's whole stake rests on the ruin and sizing math built on effective_n_bets.

**Confidence:** high on the facts (live API plus jsonl). Moderate on how big the cross-leg game correlation is: tonight is 7 finalized games.

**Concrete tests:**
1. Risk & Bankroll: add game-level clustering to cluster_overlap.py (game key from the leg ticker) and print, per game, the tickets and stake that die if that game goes against the slate. Rerun Dec 2 and Dec 3. Ruin math should use the game-cluster count, or a correlation-adjusted one.
2. Strategy Lab: on all settled live receipts (Dec 1-3), for ticket pairs that share a game but no leg, estimate P(both die on that game | one dies on it) against the independent-leg product at the ask, with a game-level permutation null. That settles whether different-line same-game legs need a dependence haircut in the joint.
3. Bet Placer: cap any single game at about 1/3 of the day's tickets, and log max_tickets_per_game at place time next to max_overlap.

**Responsible:** Risk & Bankroll (primary), Strategy Lab (test 2), Bet Placer (game cap), Results & Grading (the ledger dead-ticket count lags the API).
