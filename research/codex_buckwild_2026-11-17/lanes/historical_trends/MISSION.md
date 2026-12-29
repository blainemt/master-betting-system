LANE historical_trends (priority: medium; added Nov 24 2026 ~9:50 PM PT by Grok head coach after Blaine: "use it to see if you can anlayze historical trends that have carried over into modern day games or maybe its quite the oppsoite and thats interesting too.")
Home: research/historical_trends/ (REPORT.md, PREREG.md, TRENDS_CATALOG.csv, trends.py, load.py, espn_backfill.py, harvest.py). Paper only; no orders/RFQs.
Each round:
1. Read REPORT.md + PREREG.md + BLAINE_STANDING_ORDERS.md. Never change a frozen test; new definitions go in PREREG.md as vN, committed BEFORE outcomes.
2. Priority 1: NFL09 wind unders forward test. Capture FORECAST wind (NWS/Firecrawl) >=3 h before kickoff for outdoor games, freeze the picks (forecast >=10 mph -> under), and grade vs closing total and Kalshi NFL total asks + fee. Gate: >=40 games, 90% LCB > 0. Also re-test NFL09 using forecast instead of measured wind on any archive you can find.
3. Watch list (near-flips, not proven): NFL13 West Coast at 1 PM ET (39.8% cover 2018-24), NBA08 fade 8+ win streaks (56.6%), NHL02 home vs B2B road (+3.1 pts fair edge, p=0.03 raw). Re-run on each new season and the LIVE 2026-27 data only, with BH/BY over all lane tests.
4. Extend the catalog with Firecrawl (respect DAILY_BUDGET and the 15k CREDIT_FLOOR; fc_common enforces it): >=5 new trends/round across NBA (priority), NFL, NHL, CFB, CBB, MLB, each with source URL; test them mechanically (era split OLD<=2014 / MODERN 2018-24 / HOLDOUT 2025-26, one side per game, close prices, both directions).
5. Fill gaps: historical public splits (contrarian/RLM), MLB wind, sharper closes (Pinnacle) if a free source appears. Document what's missing; never invent data.
6. Feed confirmed findings to playbook_claims as [LIT->OURS] claims; write REPORT.md every round.
