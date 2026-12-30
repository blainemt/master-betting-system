# GB-199 — Research, data architecture, ticket strategy, NCAAB parity (Dec 29 2026, evening PT)

Scope limits respected: master.db, pm.db, snapshots.db, :8787, game_model.py and picks.py were not edited (reads only). No git push, no spending, no external messages. Sports kept separate. The 12/28–2/25 holdout was not opened: every backtest below uses pre-holdout data only. Nothing here has been wired into live placement; research results stay paper-only until Blaine approves.

## 1. Data architecture — chosen and built
**Choice: a local Parquet lakehouse partitioned by sport and season, queried through DuckDB.** It is free, needs no hosted service, fits the box disk, and keeps each sport in its own partition. MotherDuck is hosted DuckDB and would add cost without adding capability at this size. Postgres/Timescale and feature stores add servers to run for no gain on a single box.

Built: `data/lake/` (hive layout `sport=<s>/table=<t>/season=<y>/`), catalog `data/lake/lake.duckdb` (26 views), manifest `data/lake/manifest.json` (0 failures after the Retrosheet fix). Builder: `research/data_arch/build_lake.py`. Rows dated on/after 2026-12-28 carry `is_holdout=1`.

| sport | table | seasons | rows |
|---|---|---|---|
| NCAAB | schedule | 2003–2027 | 143,067 |
| NCAAB | player_box | 2005–2027 | 3,764,001 |
| NCAAB | closing lines (local, registered) | 2024–2027 | 19,214 |
| NCAAB | closing lines ESPN backfill (new, running) | 2014–2023 | in progress |
| NBA | schedule / player_box / shot tables | 2003–2027 / 2003–2027 / 2014–2027 | 32,260 / 830,442 |
| NHL | schedule / player_box / MoneyPuck team seasons | 2011–2027 / 2011–2027 / 2008–2026 | 21,934 / 848,499 / 2,930 |
| NFL | nflverse games with closing lines / player_box | 1999–2026 / 2002–2026 | 7,548 / 538,625 |
| NCAAF | schedule | 2001–2026 | 49,238 |
| MLB | schedule / Retrosheet gamelogs | 2000–2026 / 2000–2025 | 76,558 / 61,634 |

Odds API historical harvest (existing harvester, credits already paid for): I changed the default sport order to ncaaf, ncaab, nhl, nba, nfl, mlb and raised the phase-2 cap so the gap sports run first. Max spend (2.4M) and floor (1.5M) are unchanged. At 20:53 PT it was pulling NCAAF 2024-25 phase-2 snapshots; NCAAB 2025-26 and 2026-27 come next. Credits remaining about 3.81M. Before this change, NCAAB odds history covered only 2024-25 plus Dec 2026, and NCAAF only Dec 15–26 2026.

## 2. NCAAB parity (top item tonight)
**Backfill.** Schedules go back to 2003 and player boxes to 2005, so multi-season game and player data back to 2014 is in the lake. Closing lines were the gap: local closes start in 2024. ESPN's free core odds endpoint has lines back to at least 2013 (sampled 2013–2023). `research/data_arch/ncaab_closing_backfill.py` is pulling seasons 2014–2023 (58,041 completed games, resumable). At ~5.5 games/s it should finish around 23:45 PT. Output: `data/lake/sport=ncaab/table=closing_lines_espn/`. In the 2014 season so far, about 22% of games have no line listed.

**Calibration vs NBA.**
Settled NCAAB Kalshi legs, Nov 1–Dec 16 (51,799 rows, deduped by ticker+side), by ask band, hit / mean ask:
- 0.80–0.85: 0.802 / 0.821
- 0.85–0.90: 0.850 / 0.871
- 0.90–0.95: 0.906 / 0.922
- ≥0.95: 0.951 / 0.975

Placed legs Dec 1–27, NBA: 0.80–0.85 0.816/0.825; 0.85–0.90 0.875/0.872; 0.90–0.95 0.912/0.919; ≥0.95 0.973/0.969.
Placed legs Dec 1–27, CBB: 0.80–0.85 0.727/0.820 (n=66); 0.85–0.90 0.852/0.873; 0.90–0.95 0.899/0.922; ≥0.95 0.963/0.957 (n=27).

By market, settled NCAAB:
- Moneyline ≥0.95: hit 0.9945 (n=722). Moneyline 0.90–0.95: 0.965 (n=85).
- Spread ≥0.95: 0.956 vs ask 0.977.
- Total ≥0.95: 0.931 vs ask 0.969. Total 0.93–0.95: 0.914 vs 0.936.
- Placed CBB totals at ask ≥0.90: 0.857 (n=133). Placed CBB spreads at ask ≥0.90: 0.963 (n=107).

Price calibration error (ECE) on placed legs: NBA 0.0037, NHL 0.0179, CBB 0.0304, NFL 0.0434.

**The NCAAB model itself.** On the Dec 1–16 walk-forward test (16,537 legs), Brier was ask 0.14734, model 0.15829, market-anchored blend 0.14815. Log loss was ask 0.46496, model 0.48292, anchor 0.45804. The fitted weight on the model is near zero or negative in most market groups, so the model adds little beyond the Kalshi price. Requiring the model to agree with the price did not reliably help: at ask 0.90–0.93, legs with model ≥ ask hit 0.890 vs 0.901 when model < ask. Legs where the model beat the ask by ≥0.05 hit only 0.721 across sports. A big model "edge" is overconfidence.

**Upgrade built (paper only).** `ncaab_market_anchor.py`: a per-market logistic blend of logit(ask) and logit(model). It improves log loss over the ask but not Brier, and it is slightly underconfident in the high bands. It is not a proven upgrade, and it was not put into live code.

**Verdict.** NCAAB is not at NBA reliability across the 80–95% range, and it will not be by the 4:30 AM ladder. The gap is mostly in totals and in the 80–85% band. One slice is as reliable as NBA or better: NCAAB moneylines at ask ≥0.90 hit 0.976 (Nov) and 0.988 (Dec 1–16).

**Recommendation for tomorrow: limit NCAAB legs, don't ban them.**
- Allow NCAAB moneyline legs (KXNCAAMBGAME / KXNCAAMBML) at ask ≥0.90.
- Allow NCAAB spread legs only at ask ≥0.95.
- No NCAAB total legs (KXNCAAMBTOTAL) at any price until a recalibrated totals model passes a pre-holdout check.
- No NCAAB legs with ask <0.90.
- Keep the standing model check on every leg. Note the conflict: on NCAAB moneylines the model often sits below the ask even when the leg hits (ask ≥0.95 moneylines with model <0.90 hit 0.988). If the gate requires model ≥ ask, it will drop many reliable NCAAB moneylines. That is safe but costs legs. Changing the gate is Blaine's call.

## 3. Ticket-construction strategy (steering: "figure out how to place better bets")
Backtests use placed Kalshi legs from Dec 1–27, pre-holdout. Design window is Dec 1–20 (12 slates), validation Dec 21–27 (6 slates). Payout is proxied by the product of 1/ask. Real combo fills paid a median 0.72 of that product, so quoted multipliers will be lower than the proxy. Scripts: `ticket_strategy_backtest.py`, `ticket_strategy_backtest_v2.py`.

Findings:
- Leg reliability rises with price. Ask 0.90–0.93 hit 0.908, 0.93–0.95 0.920, 0.95–0.97 0.960, 0.97–0.99 0.971, ≥0.99 1.000 (n=62).
- At ask ≥0.90, NO-side legs hit 0.932 vs YES 0.906.
- Weak markets at ask ≥0.90: CBB totals (NO 0.867, YES 0.852), NFL reception props YES (0.81), NFL receiving-yards props YES (0.824), NBA points props YES (0.869).
- Strong markets: CBB spread NO 0.957, NBA rebounds NO 0.954, NHL points NO 0.96.
- Live legs: NFL live hit 0.681 (n=47). Avoid.
- With one leg per game, near-certain legs (≥0.93) top out around 1.5–2x per slate. Allowing 2 legs per game, ask ≥0.93, excluding weak markets, pregame only: validation 5/6 slates won at an average 2.38x proxy; design 6/12 at 3.2x. Allowing 3 per game dropped validation to 3/6.
- Ask ≥0.90 with 2 per game reached a higher multiplier (validation 10x target: 4/6 at 4.6x) but won less often in design (4/12).
- 50x–1000x tickets cannot be built from near-certain legs. The losing tickets in the autopsy had 16–112 legs.

Rules proposed for the 4:30 AM ladder (paper recommendation; needs Blaine's approval before it changes placement):
1. Pregame legs only. No live NFL legs.
2. Every leg ask ≥0.93, and the standing model check still applies to every leg, including the minutes/role gate on props.
3. Exclude CBB totals, NBA points-prop YES, NFL reception and receiving-yards prop YES.
4. NCAAB: moneylines ≥0.90 allowed; spreads only ≥0.95; no totals.
5. At most 2 legs per game, preferring the highest ask.
6. Do not add a leg because the model is far above the price.
7. Expect roughly 2–3x on the safest tickets. For the 50x–1000x ladder rungs, fill the best available ticket as the standing rule says, but treat them as long shots, not near-locks.
8. $2.50 per ticket until a qualifying win.

Sample sizes are small (18 slates), so these are directional, not proven.

## 4. Where sports markets are least efficient
- NCAAB closing lines, 19,153 games (2024–2027, pre-holdout): favorite cover 0.493, over 0.500. Spread error is similar across conference tiers (no-power games 8.79, power vs power 8.88, power vs mid/low 9.59). No naive rule clears the break-even rate with its confidence interval.
- NFL 1999–2026 closing lines: favorite cover 0.488, over 0.495. Efficient.
- Baseline AI's weekly Dec–Jan NCAAB totals "regimes" did not replicate on our closing totals. Under rates by week and season sit around 0.42–0.54 with no consistent pattern.
- Candidate worth testing: same-player leg pairs. Nested rungs (same market, same side) hit together 0.969 vs 0.804 if independent (n=32). Other same-player pairs ran +3 to +8 pp over independence. Same-game, different-player pairs were −0.6 pp. We have no combo-quote data showing makers price these as independent, so this is unproven.
- Kalshi prices themselves are the best available probability in every sport tested. The inefficiency, if any, is more likely in combo pricing and niche props than in game lines.

## 5. Link-by-link verdicts
| link | what it is | helps? | action |
|---|---|---|---|
| x.com/carsonszeder/status/2137644660453752834 | 16-slide guide to a first sports trading bot (Kalshi/Polymarket APIs, market making, paper trading, grading on closing price) | Yes, partly | Adopted the idea of grading legs against the close; closing lines are now in the lake. Market making is not our strategy. |
| x.com/AntoChi90/status/2136920232870756718 | 5-agent parlay review workflow | Partly | Review-before-place matches the standing model check. No new build. |
| x.com/AntoChi90/status/2133191535273394290 | "Leo" leg-pricing analyst; backs each parlay leg as a single too | Idea only | Pricing every leg is already required. Backing legs as singles is a staking change for Blaine to decide. |
| cosmos.ezo.dev | Coding-agent swarm product | No | Not betting-related. |
| scalarfield.io | AI agentic trading desk (equities, options, prediction markets) | No | Paid platform; no new data. |
| motherduck.com | Hosted DuckDB | No | Local DuckDB chosen instead; no cost. |
| x.com/zako_0x/status/2138007900735885441 | "Einstein's thinking" prediction-market habits (write your number first, assume claims are false until proven, a win doesn't prove the math) | Mindset | Consistent with the no-false-positives rule. Nothing to build. |
| x.com/IntelliPickz/status/2137766759805378954 | Simulated one NFL game 10,000 times; showcase parlay hit 6/6 | No | No method or track record shown. |
| x.com/PropGeekZeke/status/2138007651321630865 | Video: "I gave Claude 2 years of odds" | Low | No verifiable formula. |
| x.com/ch3nweiii, danysvnt, 0xKayro (x2), choopyplug1, Mahaximus_, akarixbt, 0xdav1d_k, heyrohitai, iiiichigo_chan, 0xPontiuz, mintzdev, 0xShoopy (x2), fomoebka, Mr_Buzzoni, botskills101, StacyliteAI, Michael_Fenech_, aaravreads, Serantych, bubbubbdex, hanakoxbt, beamnxw, akshay_pachaar, pvergadia | General Grok Bot / agent productivity posts, prompt packs, repo lists, software-factory article | Low | Generic agent advice; nothing betting-specific to implement. |
| x.com/zostaff/status/2046228556234072547 | NBA prediction pipeline article (nba_api, Four Factors, Elo, back-to-backs) | Partly | Standard features; NBA schedule history is now in the lake for back-to-back features. |
| quantleak.zip | Archive of quant books | No | Likely copyrighted; not downloaded. |
| baselinehoops.ai playbook PDF and /research | CBB Dec–Jan seasonality playbook | Tested, not confirmed | Weekly totals regimes did not replicate (section 4). |
| app.billybets.ai/alpha?sport=nfl | Kalshi money/volume signals | Unverified | Needs account; not tested. |
| claude.ai/artifact/... | Claude artifact | Not readable | Could not review content. |
| odds-api.io | Paid odds API | No | Blaine said too expensive for now. |
| cgmbet.com | Paid soccer stats | No | Soccer not in scope; paid. |
| ml.ai | Paid coding agent | No | Not needed. |
| carbonarc.ai sports events | Paid sports event data | No | Schedules only; we have free schedules. |
| limrun.com | Remote iOS build/device cloud | No | Not relevant. |
| jasperbellx/status/2132459634745028611 | "How to use statistics to win on prediction markets" | Low | General stats content. |
| news-pulse-docs-4g7j.pages.grok.bot | News Pulse docs | Failed | Page says "This page could not be loaded." |
| groknolimits.com/V2, aiarchive.digital | Gated behind pasting an X link / following | Failed | Gated; not accessed. |
| letta.com swarm blogs, swarmchat.io, vachiai.com, coderabbit.com, abacus.ai | Agent frameworks, usage tools, code review | No | Not betting-related. |
| "Vercel token pass" | Unclear reference | Unknown | No link to review. |
| x.com/jaredrblock/status/2138008578300518787 | Daily NBA prop trend streaks with injury notes | Yes, as a watch source | Added to research/discovery/x_research/tracked_authors.json. Streaks are descriptive; not a leg signal until tested. |
| x.com/ParlayScience/status/2137912309330641215 | NBA shot-science cards: defenses weak by shot zone and players to attack | Yes | Built `shot_science.py`: defense-by-zone and matchup tables for 2026 and 2027. Descriptive, not validated. Added to tracked authors. |

## 6. Other open-source tools worth using
Already in use or added: DuckDB, pyarrow, sportsdataverse-data releases (NBA/NCAAB/NHL/NCAAF schedules and boxes), nflverse, MoneyPuck, Retrosheet. Worth adding later: hoopR/wehoop R packages only if sportsdataverse releases lag; CollegeFootballData API (free key) for NCAAF advanced stats; pybaseball for MLB Statcast.

## 7. Muse
"Muse" most likely means Meta Muse, a consumer AI agent in the same category as Grok Bot. It could also mean StatMuse, a sports stats lookup site. **Recommendation: no.** Neither adds data or a model we lack, and a second agent platform adds cost and coordination. StatMuse pages can be read as a free lookup without connecting anything.

## 8. Grok Build
A dashboard exists on branch cursor/betting-dashboard-98f8 but is not published. **Recommendation:** keep it as is for now. More Grok Build work is not the bottleneck; data and calibration are. Publish only if Blaine wants to view it outside the repo. Cloud agents can't be launched from here.

## 9. Needs Blaine's approval
- Any change to live placement: the NCAAB limits above, the ticket rules in section 3, and whether the model ≥ price gate should apply unchanged to NCAAB moneylines.
- Promoting the market-anchored NCAAB calibrator (not recommended yet).
- No money needed.
