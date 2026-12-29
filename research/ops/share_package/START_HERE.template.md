# Algo Pass Off - START HERE

{{STATUS_LINE}}

## Prompt to paste first
Copy everything in this box into Claude, Grok or ChatGPT before you upload any code or data:

> You are joining an existing sports-prediction research project called Master Betting. Read this whole briefing before doing anything. It explains the goal, the markets, the code layout, how the model works, the research rules, the current strategy, what has been tested, and the honest status. Rules for you: (1) Treat every strategy as a hypothesis until it passes a preregistered, out-of-sample test at real fill prices after fees. (2) State every hypothesis two-sided (it could push over or under) and never assume a direction. (3) Never place bets, orders or RFQs, and never ask for or handle account credentials. (4) The current honest status is: no proven edge yet, and our models are currently less accurate than the Kalshi midpoint price. Nothing here is financial advice. When you're ready, summarize the project back to me in 10 bullets and ask what I want to work on.

Then share the code snapshot (the `.tar.zst` file in this folder) and the "Algo Pass Off - Daily Picks" sheet as needed.

## 1. Goal and markets
- **Goal:** build a model-driven system that finds sports bets priced wrong by the market, proves it on games it has never seen, and only then sizes up. The long-run aim is compounding a small bankroll; the honest simulation says that needs a proven edge of about 3-5 cents per dollar, about 100 independent +EV bets a week, and deep enough order books (see section 6).
- **Kalshi** (the main venue): a regulated exchange with YES/NO contracts priced 1-99 cents. We look at player props (yards, receptions, points, rebounds, assists, threes, goals, shots, saves), the strike "ladders" (several lines for the same stat), game lines (moneylines, spreads and alt spreads, totals and alt totals, team totals) and RFQ combos (Kalshi parlays). Taker fee is about 0.07 x P x (1 - P) per contract; prop series currently appear to have no maker fee (verify before relying on it).
- **Dabble:** a pick'em app (More/Less on player lines with fixed multipliers). Per-leg break-even is about 57.7% for a 3x 2-pick and about 54.1% for a 6-pick 40x.
- **Sportsbooks** (DraftKings and others, via public odds feeds) are used as a sharp-ish comparison price (de-vigged "no-vig" consensus), not as a betting venue.

## 2. Sports covered
NBA, NFL, NHL, college football (CFB), college basketball (CBB/NCAAB), and MLB when its season returns (set it up before Opening Day). Every research round and every daily list covers all in-season sports, both props and game lines.

## 3. Architecture and data pipeline
Pure Python (the app needs only the standard library; the modeling code uses numpy/pandas/scipy). Main pieces:
- **Recorder** (`recorder/`): polls public feeds on a schedule and writes point-in-time snapshots to `data/snapshots.db` (Kalshi ladders with bid/ask/size, sportsbook lines, injuries, goalies, lineups, news events). Kalshi market data is public and read-only; no auth.
- **App** (`app.py`, `ui_*.py`, `static/`): a local web app on port 8787 that shows today's slate, lists, edges, model lab, tracking and status. It stores every shown pick in `data/master.db` (`pick_log`, `forecasts`, `quotes`, `events`, `list_snapshots`, `list_grades`). Pick-time fields are write-protected by SQLite triggers so history can't be rewritten.
- **Models** (`models/`, `models/v2/`): per-sport stat projections (NBA, NFL, NHL, CFB, game lines) with coefficients/artifacts, plus `models/iterate.py`, the learning loop that re-fits and only promotes a candidate that beats the incumbent on held-out games.
- **Engine** (`engine/`): market-first pricing and selection: calibration and blending with the market (`cal_blend.py`, `calibrate.py`), distribution simulation and correlations (`sim.py`), blowout and script effects (`blowout.py`), quote freshness, injury gates, venue math (`venue.py`), parlay rules and the combo fill haircut (`combo_haircut.py`).
- **Lists** (`daily_top50.py`, `top_lists.py`, `alt50.py`, `unders_list.py`, `scripts/rebuild_freezes.py`): build the daily frozen lists (Top 50, Props 50 per sport, Alt 50, Unders), freeze them before games start, and grade them after finals.
- **Research** (`research/`): every experiment lives in its own dated folder with its script, raw output and a report. The newest work is in `research/grok_work/` and `research/codex_buckwild_2026-11-17/`.
- **Data flow:** public feeds -> recorder snapshots -> point-in-time feature store (every feature must be observable before the game starts) -> per-player/stat distributions -> calibration against the market -> selection / abstain -> venue pricing -> frozen list -> grading after settlement -> learning loop.
- Large databases and raw data are NOT in the snapshot (tens of GB). A small public-market sample is included (see section 9).

## 4. How the model works
- **Market-first.** Start from the sharp market price (Kalshi mid or de-vigged book consensus) and only move off it when a specific, logged mechanism says the venue is wrong: news the price hasn't absorbed, a stale or thin venue, a strike priced off the wrong distribution, or joint (correlation) mispricing. Pure projection models have repeatedly been wrong when they disagreed sharply with the close.
- **Distributions, not point guesses.** Counts use negative binomial / Poisson-type distributions and yardage uses normal/skewed ones, so every strike on a ladder gets a probability. Combos are priced by Monte Carlo with fitted within-game correlations (10k simulations is the floor; 100k+ for long tickets).
- **Calibration and blending.** Raw model probabilities are shrunk toward the market with an out-of-sample-fitted blend (`engine/cal_blend.py`), because the raw model is overconfident (its 80-90% picks have hit about 60-77%).
- **Learning loop / reweighting.** Weights update as new games arrive: features that start predicting better get more weight, stale ones get less, recent games count more (time-decay). A new weighting only goes live if it beats the incumbent on held-out games (log-loss/Brier/calibration and real-fill ROI), so it doesn't chase one lucky week.
- **Human factors** are first-class inputs to test: fatigue, travel, rest, motivation, coaching habits (running up the score, pulling starters), officials, and bettor psychology (overs/star/longshot bias, herding, when the crowd is sharp).

## 5. Research method (the rules)
- **Scientific and two-sided:** every hypothesis is written with the mechanism for both directions; never assume over vs under.
- **Preregister** the metric, sample, held-out window and pass bar before looking at results.
- **Out-of-sample only:** discovery on older games, confirmation on newer games; real promotion only on games after the preregistration timestamp.
- **Metric:** hit minus cost per contract, cost = ask + fee, with standard errors clustered by game and 95% intervals; Benjamini-Hochberg (q = 0.10) across every family of tests.
- **Promotion rule:** at least 200 legs and 3 slates in the forward window (about 40 games for NFL), positive ROI at real fills, and a lower confidence bound above 0 after fees. Only then does real money size up.
- **Self-coaching loop** every round: `COACH_AS_BLAINE.md` (write 20+ hard questions in the owner's voice, each with 3+ levels of "why / what else / what would prove this wrong"), then `IDEA_ENGINE.md` (25+ new ideas, scored), then test the best ones. Every test, win or null, goes in a feature log so nothing is retested blindly.

## 6. Current strategy and bankroll plan
(From `research/grok_work/growth_plan_2026-11-22/GROWTH_PLAN.md`; 14 million simulated bankroll paths.)
- **Bottom line:** with current evidence, no strategy or bet size reached $1M (or $100k) in any simulated path by early 2029. The binding limits are (a) no proven edge, (b) too few independent bets per week, and (c) thin order books (median top-of-book depth on NFL 15-60 cent NO prop rungs is about $232; NBA/NHL are 10-20x thinner).
- **Main bets:** single NO bets on NFL player props priced 15-60 cents (receptions and receiving yards first, skip passing yards), 1 contract each, at most 2 per game on different players, at most about 8 per week, placed as limit orders about 1 cent under the ask.
- **Lottery sleeve:** one big-payout cross-game parlay per week capped at $1 (no same-game stacks, no YES "floor" legs). It scales up only after the legs prove an edge on new games.
- **Stage gates:** sizing grows only when BOTH the bankroll level and forward out-of-sample evidence clear the bar (about 40+ forward NFL games, LCB > 0), mid-December at the earliest. Kill rule: back to paper if the forward mean turns negative after 80+ games or a 50% drawdown.
- **Research priorities, in order:** more independent +EV bets per week (NBA/NHL/CBB/CFB models and game lines), forward validation of the NFL NO lead, maker (limit-order) execution, depth measurement, model-vs-market disagreement calibration, combo correlation lift.

## 7. What has been tested
### Promising leads (positive, NOT proven)
- **NFL receptions NO at 15-40 cents:** about +16% ROI [-1.6%, +34%] over 478 bets / 39 games, positive in both halves. All NFL prop NO 15-60 cents: +2.87 points per contract (90% LCB +0.26), but the recent holdout is weaker (+1.85, LCB -1.16). This is the live forward test from Thanksgiving on.
- **NHL anytime goals and slightly-high game totals:** hit a bit more often than the Kalshi mid, but the spread eats it; only works with our own limit orders.
- **Blowouts in CBB/CFB:** big favourites beat the spread by 21+ more often than a normal curve implies (CBB |spread| >= 14: 4.9% vs 3.1%). Deep favourite alt spreads might be underpriced, but we have no CBB/CFB alt prices to test it yet.
- **Blowout combos:** when a favourite runs away, the losing team's players fall 10-13 points below their prop mids in every sport. A deep alt spread + NO on the losing team's stars is a candidate combo if a venue prices the legs as independent.
- **Watch only:** NBA assists model at >5% EV vs best book price (+8.3%, does not survive multiple testing); NHL assists MORE on Dabble standard legs (59%, CI includes break-even).
### Clearly losing (avoid)
- Kalshi NBA props as taker, either side (about -6% to -7%); NBA "no three" NO (-18%); NBA assists/rebounds NO at 1.5 (-23% / -39%); expensive NO at 85-98 cents in NBA and NHL (-4%); NFL YES props (-12.5%); long shots under 15 cents (-15% to -60%); CBB/CFB moneyline underdogs (-14% to -46%); Dabble priced lines (below break-even).
- **Deep-NO combos** (`research/grok_work/edge_hunt_2026-11-22/NO_COMBO_SCALEUP.md`): every tier (4x to 50x+) is negative EV at measured leg edge; the RFQ fill haircut is about 98% of posted at 4x, 77% at 10x, 50% at 50x and 43% at 90x.
- **Our models vs the market:** every model has worse log-loss than the Kalshi mid on games it had not seen.
### Psychology literature
`research/grok_work/sportsbook_psychology_lit_2026-11-22/LIT_REVIEW.md` reviews peer-reviewed work on how books set lines and how bettors are biased (favourite-longshot, overs, stars, herding, maker vs taker returns). The overs bias replicates at sportsbooks (NBA overs hit about 1.8 points below no-vig consensus over 76k props), but it is smaller than the vig at every venue we have.

## 8. Key research files (read in this order)
1. `research/grok_work/growth_plan_2026-11-22/GROWTH_PLAN.md` - bankroll plan and simulations.
2. `research/grok_work/prop_edge_scan_2026-11-22/PROP_EDGE_SCAN.md` - every prop and game-line slice, leads and avoids.
3. `research/grok_work/sportsbook_psychology_lit_2026-11-22/LIT_REVIEW.md` and `QUICK_TESTS_RESULTS.md` - literature and hypotheses.
4. `research/grok_work/edge_hunt_2026-11-22/NO_COMBO_SCALEUP.md` - deep-NO combos.
5. `research/codex_buckwild_2026-11-17/NEXT_FOCUS.md` - the head coach's current priorities (newest notes at the bottom).
6. `research/codex_buckwild_2026-11-17/FEATURE_UNIVERSE.md` - every feature to test.
7. `research/codex_buckwild_2026-11-17/IDEA_ENGINE.md` - scientific method, extrapolation, accuracy and human-factors rules.
8. `research/codex_buckwild_2026-11-17/STRATEGY_UNIVERSE.md` - the 16 strategy families.
9. `research/codex_buckwild_2026-11-17/COACH_AS_BLAINE.md` - the self-coaching step.
10. `docs/architecture/MODEL_V2.md`, `docs/RUNBOOK.md`, `engine/README.md` - architecture and operations.

## 9. How to run the code
1. Unpack: `zstd -d master-betting-code_DATE.tar.zst -o code.tar && tar -xf code.tar` (if split into `.part00`, `.part01`, ... first run `cat master-betting-code_DATE.tar.zst.part* > master-betting-code_DATE.tar.zst`). Check `SHA256SUMS.txt`.
2. Python 3.11+; `pip install numpy pandas scipy` for the modeling code.
3. `python3 app.py` starts the app at http://localhost:8787. With no databases it starts empty; the recorder (`python3 -m recorder.run`, see `docs/RUNBOOK.md`) builds `data/snapshots.db` and `data/master.db` from public feeds over time. Set `SCHEDULER=0 RECORDER=0 KALSHI_REFRESH_LOOP=0` for an offline session.
4. Research scripts are self-contained: e.g. `python3 research/grok_work/growth_plan_2026-11-22/measure_edges.py` reads the included sample `sample_data/legs_nfl.json` style files (copy them to `research/grok_work/edge_hunt_2026-11-22/`).
5. Tests: `SCHEDULER=0 python3 -m unittest discover -s tests` (some need a database).
6. Optional env vars (you supply your own; none are included): `ODDS_API_KEY` for sportsbook odds. No Kalshi credentials are needed for any research; order-placing code and all keys were removed from this package.
- **Sample data** (`sample_data/`): Kalshi NFL prop ladder legs (last pregame quote, settled), public market data only, about 34k rows from Oct 29 - Nov 22 2026.

## 10. Honest status
- **No proven edge yet.** Every slice that passed the multiple-testing correction was negative. The best lead (NFL receptions NO) still has a confidence interval that includes zero.
- **Our models are currently less accurate than Kalshi's midpoint price** on games they had not seen, in every sport. Closing that gap is the top modeling task.
- The daily picks are paper research output, not recommendations. Past results do not predict future results. **Not financial advice.** Only bet what you can afford to lose, and follow the laws where you live.

## 11. Live numbers
{{LIVE_BLOCK}}

## 12. What's in this folder
- **Algo Pass Off - START HERE** (this doc) and `START_HERE.md` (same text, for pasting into an AI).
- **Algo Pass Off - Daily Picks** (Google Sheet): today's model picks, the lead-strategy watchlist, graded history and a summary. Refreshed nightly.
- `Daily Picks - full history.csv`: every graded model pick from the last 14 days, all sources. Refreshed nightly.
- `master-betting-code_DATE.tar.zst` (+ `SHA256SUMS.txt`, `MANIFEST.txt`): sanitized code snapshot. Refreshed nightly; the newest date is current.
