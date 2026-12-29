# The NBA price-free game rounds (R1462-R1464) say there is no market benchmark, but 310 graded 2026-27 games with DK closes are on disk (2026-12-04, Blindspots pass 72)

**Claim.** R1462, R1463 and R1464 each state there is "no NBA game moneyline close" and that "a valid de-vigged closing comparison cannot be computed". So all three score only against Elo, and they close the 2024-26 historical sample after look 3. They checked only data/odds_hist.db, which really is props-only: tables events, prop_lines, ledger and runs, with NBA markets pts/reb/ast/3PM. They did not check data/game_lines.db (not a protected DB; opened mode=ro). That DB has **NBA moneyline/spread/total rows for 324 games, Oct 21 to Dec 4 2026 (DraftKings, via the ESPN summary 'close' field), with 310 graded results** in game_results.

**Evidence (re-derived, read-only):** 310 decided games, de-vigged DK close. Log loss **0.59929**, Brier **0.20728**. Both-side calibration: 0.70-0.80 mean p .745, hit .714 (n 77); 0.80-0.90 mean p .844, hit .889 (n 45). For context only (different seasons, so not a comparison), R1464's best candidate scored LL 0.5976 on 2025-26 and 0.6067 on 2024-25. A model that beats Elo by 0.0075 LL has not been shown to beat a book. The usual expectation is that it won't.

**Caveats.** Rows are tagged closing_status='retrospective_close_timing_unverified' ("ESPN close field is not proof of closing time"). They are one book, there are no Kalshi KXNBAGAME asks, and n=310 gives roughly ±0.01 LL resolution, so it is a weak test, but it is the only unexposed, market-referenced NBA game sample the project has. The 2026-27 games sit after the closed 2024-26 sample, so scoring the frozen R1464 candidate on them is a fresh look, not a 4th look at the closed sample.

**Reproduction.** `python3 research/blindspots/2026-12-04_nba-dk-close-benchmark.py`.

**Money at stake.** About $0 today: no NBA game-line legs carry model weight (alt_ladder w=0, so cal_p = ask; pass 70). The risk is compute and promotion. The forever2 redirect (CM 3:25 AM) pointed the loop at "price-free NBA game model vs Elo and de-vigged closes", and without this table it will keep certifying against Elo only.

**Confidence.** High that the data exist and that the rounds missed them. Moderate on the close-timing quality.

**Concrete test (Codex Manager → forever2 / one-off).** Freeze the R1464 candidate as it stands (coefficients refit only on dates < each game, no new features). Score it on the 2026-27 games in game_lines.db against (a) Elo and (b) the de-vigged DK close. Use game-clustered bootstrap with Holm over the 2 comparisons. Pass only if model minus DK LL < 0 with CI excluding 0. Report the edge-case slice too: games where the model and the close disagree by ≥5 pp, and the model's hit rate there. Log it as a new look in the ledger before scoring. **Data Guardian:** confirm that the ESPN 'close' field's timestamp sits near tip on a sample of 10 games versus as-of captures.

**Responsible bots.** Codex Manager (primary), Data Guardian (close timing), FYI Model Researcher.
