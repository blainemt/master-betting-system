# North star (Blaine): make a living on Kalshi. Scale to $5-10/bet after a $100-200 hit, eventually thousands to $10k+ per bet, winning 90-95%+ of parlays.
Believe it is possible. Go above and beyond: unconventional, creative ideas, relentless out-of-sample testing. Honest numbers only.

# How Blaine has coached me (follow all of it)
- Bets come from OUR calibrated model (bet types proven on past picks), not blindly from Kalshi odds. Market price = value check only.
- Kalshi: BIG parlays, at least 250x, ideally 500-1000x+. Never small ~13x combos. Many easy alt N+ lines rated 85%+ where possible; never pad with weak 44-64% legs. Also: 500-1000x from NORMAL lines with fewer legs.
- He hits a lot on Dabble normal lines -> build a scalable Kalshi system around normal lines too.
- Near-misses (1-3 legs off of ~40) are signal: find which leg types bust (bigger rungs, volatile players, role players with shaky minutes) and cut them.
- Rookies/new players are graded badly (model used ~6 games): use last-season, college/draft, role priors; threes via attempts.
- Early-clinch legs: low lines on steady-minute starters likely done by 1Q/half/3Q.
- Game intensity: rivalries, revenge, national TV, playoff stakes, how hard players go.
- Teammate-absence role bumps; minutes/TOI distributions, not point estimates.
- All sports: NBA, NHL (needs real rebuild), NFL, CFB.
- Include each player's team. Take best real maker quote quickly with absolute floors.
- Dabble: 16 picks, each player once, max one points prop per team, TD = More only, today's games only, grouped by game in tip-off order (PT).
- DK Predictions: up to 12 picks, Yes on N+, DK's real rungs (NFL yardage starts at 20+), legs 80%+.
- Use Codex at top model and xhigh reasoning; use it as much as possible.
- Bankroll: fractional Kelly, protect winnings, scale only on measured edge (CLV + realized ROI with CIs).

# Hard rules
Commit locally only, never push. Never place real bets (I place them only on Blaine's explicit go). Never modify data/real_bets or frozen lists. Don't restart :8787 or the recorder. Never delete without Blaine's yes.

## Coaching added 2026-11-02 8:42 PM PT
"you never do game lines for these..." — Every builder (pregame Kalshi, live Kalshi, Dabble) has only used player props. TOP PRIORITY next round: add game lines (moneyline, spread, totals, team totals; plus NHL puck line/totals, NFL/CFB spreads/totals) for all sports. Build a calibrated game-line model (backtest on our captured game lines + finals in the "Game lines and finals capture" data), find the Kalshi game-line series tickers usable in KXMVECROSSCATEGORY combos (pregame and live), and make the combo builders mix game-line legs with props when they grade as well or better. Report which game-line types are calibrated.

## "Think about what you're missing and fix it, in general" (2026-11-02 8:42 PM PT)
Blind spots to fix, in priority order, each with OOS proof:
1. Game lines (ML/spread/total/team total, all sports, pregame + live) mixed with props.
2. Game-state/blowout -> minutes model feeding every prop (pregame spread-implied blowout risk; live score margin).
3. Correlation: stop assuming independence. Estimate same-game joint probabilities (e.g. fav spread + star points positive; blowout hurts starters' overs). Use correlated stacks where Kalshi prices legs independently.
4. New-player/rookie priors (prior season, college/draft, role) instead of 6-game history.
5. Near-miss forensics: for every lost combo, which leg busted, leg-type bust rates, auto-cut types that bust above model.
6. Market as a sanity check: when the market is far below our p, assume we're missing info (injury, benching) and drop the leg.
7. Injury/lineup news timing; minutes restrictions.

## Live results 2026-11-02 (graded 10:15 PM PT)
Live parlays LIVE1/2B/3A/4M all lost, by 2-3 legs each. Legs 55/66 = 83.3% vs model avg 91.3% -> live model ~8pp overconfident. Busts: LAC moneyline from +13 late Q3 (twice), MIA@LAL totals 256+/262+ (blowout pace slowdown, twice), MIA role-player REB (Bam 10+, Larsson 4+), Jokic 10+ AST, Goodwin 10+ PTS. Fix: calibrate the live model on our live legs + historical play-by-play (margin sd too low, blowout pace decay, shrink toward market), and require fewer, truly-settled legs.

## Blaine insight 2026-11-02 10:20 PM PT: "we missed one but in other parlays we hit another 15"
Nov 2 pregame legs hit 238/249 (95.6%); A/B/C each lost by exactly 1 leg, different legs. TOP PRIORITY: test portfolio/round-robin construction vs single giant parlays at equal total stake: many smaller partially-overlapping parlays (designed so no single leg sits in most tickets; covering-design / wheel; limit each leg's exposure), optimize expected log-growth and P(at least one ticket cashes) using calibrated leg probs + correlation, then backtest on all our graded Kalshi legs (Oct-Nov) with real Kalshi combo pricing (maker quote ~ 80-90% of posted). Recommend the structure, ticket count, legs per ticket and stakes for tomorrow.

## Master blueprint
Every workstream must read research/MODEL_BLUEPRINT.md and build toward it (joint per-game simulation, certified calibrated tails, edge = p vs ask, overlapping SAFE + BIG parlays). Sports: NFL, NBA, NCAAB, CFB, NHL, MLB when in season.

- MEMORY RULE (Nov 4 2026, box has 16 GB RAM shared by ~17 Codex streams): keep every Python job under about 1.5 GB RSS. Load only needed columns/date ranges, stream or chunk big tables (sqlite queries with WHERE, DuckDB, pandas chunksize), use float32/categoricals, free big frames when done, and never hold full raw caches in memory. Check `free -m` before a heavy job; if available memory is under 2 GB, wait or run a smaller version. Don't run more than one heavy backtest at a time per stream.
- COACH NOTES: before working, read research/COACH_NOTES_<your stream name>.md if it exists; the head coach stream writes steering there.

- FIRECRAWL (2026-11-05 8:15 AM PT): Blaine topped up credits, about 4,670 available. Firecrawl is usable again for injuries, lineups, sharp lines and research; stay frugal (prefer free sources like ESPN when they suffice, cap ~300 credits per round).


- DABBLE FORMAT (Blaine, 2026-11-05): in every Dabble list or slip delivered to Blaine, the first 16 picks are organized by game (grouped under each matchup, games in PT start order).

- KALSHI STAKE (Blaine, 2026-11-05 11:44 AM PT): core SAFE 30-50x parlays are now about $2 each (was $1.50). Still need his go-ahead to place.

- KALSHI RULE UPDATE (Blaine, 2026-11-05 11:46 AM PT, SUPERSEDES earlier SAFE 30-50x rules and the $2-SAFE note above): build ONLY 100x+ parlays, no 30-50x safe tickets. Auto-bet cap is $2 per bet (was $3), $20 per day.

- HEAD COACH NOTE (2026-11-05 12:10 PM PT) for any Kalshi 100x+ build: the "honest chance of hitting" in the confirmation must come from out-of-sample selected-leg hit rates (research/calibration_board.md; e.g. CBB ML rated 90%+ hit only 60/76 = 79% once picked for apparent edge; delivered Dabble legs 63%; 85% labels hit 58-80%), never the raw model product. gamelines_round_2 found zero certified NBA/NHL/CBB game-line cells, so game-line legs must carry deflated probabilities. Report physical-game overlap honestly (Nov 4: 7 tickets shared 6 games).

- KALSHI DAILY CAP (Blaine, 2026-11-05 12:35 PM PT): auto-bets max $4 per day total (two $2 tickets) until we've made more money. Supersedes the $20/day cap.

- KALSHI CAP UPDATE (Blaine, 2026-11-05 12:35 PM PT, SUPERSEDES the $20/day above): max 3 parlays per day at $2 each ($6/day), 100x+ only, until we're making more money.
