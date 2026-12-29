# Blaine's directions, preferences and ideas from old Codex, ChatGPT and Drive work

Compiled 2026-10-20 (PT) by Grok Bot from Blaine's Mac (Codex history, Desktop, Documents) and Google Drive.
Purpose: carry everything he told Codex and ChatGPT about MLB (mlbbm), NFL (nfl-research-app), NHL (nhl-research-app),
NBA and Kalshi/Polymarket into the master app at `/workspace/master-betting`.

Conventions:
- **Quote** means Blaine's own words, typos included. Everything else is a paraphrase or a summary of a prompt he pasted.
  Most of his long prompts were written with ChatGPT and pasted into Codex, so treat them as his directions too.
- Dates are Pacific time. Codex logs are in UTC, so a late-evening PT message can show the next day's date in the source file.
- Source keys:
  - `CX-S` = `~/.codex/sessions/2026/10/06/rollout-2026-10-06T11-50-34-01a1128d-….jsonl` (main NFL thread, Oct 6–20).
  - `CX-MLB` = Codex sessions with cwd `~/Documents/MLBBM Fast Track Main` (Jul 17 – Sep 23).
  - `CX-ATT/<id>` = `~/.codex/attachments/<id>/pasted-text.txt`, a long prompt Blaine pasted.
  - `MEM` = `~/.codex/memories/{MEMORY.md,memory_summary.md,rollout_summaries/}`.
  - `GD:<name>` = a Google Drive doc.
- No credentials appear in this file (see section F).

---

## A. His betting style and goals, in his own words

| What he said | When | Source |
|---|---|---|
| "ok I'm restarting my NFL model. The goal is to be able to win big player prop and game parlays on mainly dabble and Kalshi but also bovada." | ~Oct 6 | ChatGPT thread "NFL Model 10/26", referenced in CX-S |
| "well we're trying to build the best sports betting app for the nfl in here and be able to do 12-16 person parlays and prdict moenlyine game totals and spreads incredibly accurately (90%)" | Oct 6 | CX-S |
| ",and then also stategies to roll over parlayed bets into new bets" | Oct 6 | CX-S |
| "ok keep going until it's finished and can correctly predict player props and game outcomes!" | Oct 6 | CX-S |
| "ok keep going to make this the best betting model possible for the nfl" | Oct 6 | CX-S |
| "and then when you think about stopping, add something new to make it better I want you to continuosly run until youve made the best model in the world" | Oct 19 | CX-S |
| "until you can make predictions with ultra high confidence and they end up being correct, dont stop" | Oct 19 | CX-S |
| "human override dont stop until absolutely high confidence picks can be output from the system" | Oct 20 | CX-S |
| "dont come back to me until youre absolutely done and can give me the best picks after running algorithms and machine learning models on the system etc..." | Oct 16 | CX-S |
| "is there any way to use the framework we have now to help influence beets [bets]?" / "ok so if i give you updated data from fangraphs you can help make bets for today?" | Jul 23 | CX-MLB |
| MLB north star he gave Codex: "Build the best MLB parlay betting system possible by searching for legs that can approach a 95% true-probability standard", but production picks only with fresh exact prices, a same-line model probability, no-vig/consensus support, a positive edge, input-quality proof, freshness and CLV/result tracking. | Jun 15–16 | CX-ATT/cd4ae6ec…, CX-ATT/c8ac73d7… |
| Original MLB brief: "I want to build a serious MLB sports betting model in Python… full-game moneylines, First 5 moneylines, Pitcher strikeout props, Pitcher outs recorded props… production-oriented, not a toy notebook." | May 4 | GD: "MLB Betting App Text Part 1" |
| NHL: "Build a complete, professional, data-driven NHL betting research application that predicts NHL game outcomes, player props, and eventually correlated parlays… I want an application that gets more accurate through disciplined research, historical testing, forward predictions, and evaluation." | Oct 15 | CX-ATT/ecdfd329… |
| NHL data use, his answer: "Private, noncommercial research" | Oct 15 | CX-S (question reply) |
| On the paid Odds API key: "no we already decided we're using it cause it's for personal use only stop making this difficult" | Jul 27 | CX-MLB |

What this adds up to:
- He mostly bets **multi-leg parlays**, from 2–3 legs up to **12–16 legs**, plus player props. His platforms are Dabble (props pick'em), Kalshi (prediction markets, combos) and Bovada (sportsbook). On Oct 14 he had Codex add 12+ heavy college-football favorites (-305 to -450) to a Bovada parlay slip, and an earlier Bovada slip was a 13-pick parlay. He likes **stacking big favorites into long parlays**.
- He wants **very high hit rates** ("90%", "95% true probability", "ultra high confidence") and **actual picks**, not just infrastructure.
- It is all **personal, noncommercial use**.
- Earlier he tracked bets in Google Sheets: "MLB Betting Model" (2025), "MLB Model Updated", "MLB 4/13", "mlb odds new" and "nba" (Feb 2025). The `nba` sheet has an odds pull (FanDuel/DK/BetMGM/BetRivers h2h/spreads/totals) plus columns for **ML movement, opening vs current spread/total, Sharp %, Public %**. That was his first NBA work: line movement plus sharp/public split.

## B. Modeling ideas, features and data sources he asked for

### All leagues (from the prompts he pasted)
- **Probability first, then price.** Estimate calibrated probabilities, remove the vig from same-book two-sided markets, then compare: `edge = model_p − fair_p`, `EV = p·decimal − 1`. A likely winner is not automatically a bet. (`MLBBM_PREDICTION_LEARNINGS_AND_PHILOSOPHIES.md`, Sep 23; he asked for this doc in his own words: "can you give me a document of learnings and philosophies for predicting winners from what ive given you".)
- **Walk-forward / chronological backtests only.** Freeze every forecast before the game, never backdate, keep no future info in the features, and never tune on the final holdout. Score with log loss, Brier, calibration, interval coverage and CLV. Report ROI at real prices. (NFL prompts CX-ATT/61315d28…, 632079a9…; NHL CX-ATT/ecdfd329…)
- **Challenge the closing market, not only baselines.** His own words: "I would also make the model challenge closing betting-market probabilities whenever legitimate historical lines are available. Beating a basic statistical baseline is one milestone; adding predictive information beyond market prices is substantially harder." (Oct 7, CX-S)
- **Negative-results database.** His own words: "Codex should maintain a negative-results database… record that result and avoid repeatedly rediscovering and retuning the same weak hypothesis… The key outcome… should be a trustworthy prediction engine with an auditable experiment history—not just another round of feature additions." (Oct 7, CX-S)
- **Market-residual learning.** Model what the market is missing, starting from a market prior. Cites Hubáček et al. 2019 and Walsh & Joshi 2024: choose models by **calibration, not accuracy**. (CX-ATT/d6c0ff68…, Oct 8)
- **Opportunity-based player models.** Team plays → pass/rush split → participation → targets/carries → outcome distribution. Redistribute workload when a starter is out. (d6c0ff68)
- **Season-regime modeling.** Use market priors early in the season (Weeks 1–3), then shift weight to current-season opponent-adjusted stats. This comes from Ed Feng's interview, and he wants it tested, not hard-coded. (GD: "Ed Feng NFL Model…" Oct 8; CX-ATT/61315d28…)
- **Line-movement features.** Use a timestamped quote path and no-vig change. Separate line moves from price moves at a fixed line. Measure cross-book dispersion and reversal vs continuation (Simon 2025 found negative autocorrelation). Test current-price-only against current price plus path. (NFL parlay brief, CX-ATT/026bc516…) His Feb 2025 NBA sheet already tracked opening vs current lines and Sharp%/Public%.
- **Playoff leverage, measured.** Use P(playoffs | win) − P(playoffs | loss), clinch/rest state, and announced rests. No "fired up"/revenge bonus without out-of-sample proof. (026bc516)
- **Game-plan scenario layer.** Observed tendencies → predicted adjustment → effect on opportunity, covering personnel/formation, pressure, coverage mix, box counts, WR/CB weighted matchups and OL/DL continuity. (026bc516)
- **Joint simulation for parlays.** All legs must come from the same simulated game draws, never multiplied marginals for same-game legs. (NFL prop slice and NHL design)
- He asked Codex to build ideas "in a loop, on repeat… Never pause", to "think of 100 new ideas to make this better and then implement them", and to "noodle on creatrive and intuititbe ideas" (Oct 6–7).

### NFL
- Free **nflverse** data (schedules, weekly player stats 2020–2026; he authorized the download Oct 6), **nflfastR play-by-play**, **Next Gen Stats**, and **FTN charting via nflreadpy** (2022+: `is_interception_worthy`, `n_blitzers`, `n_pass_rushers`, `n_defense_box`, play action, RPO, `is_catchable_ball`, `read_thrown`). Also **NFL Savant** (red-zone/goal-line), **SumerSports** (personnel/formation), and official injury/inactive reports.
- **Ed Feng / The Power Rank ideas** (GD doc + Codex prompt):
  - opponent-adjusted (PageRank-style) team ratings plus home field;
  - opponent-adjusted QB passing success rate and explosiveness;
  - "bad ball" interception model: `(INT + PD) / attempts`, to be tested against raw INT rate and FTN interception-worthy rate;
  - red-zone share expected-TD model;
  - deeper human review on spreads, model-led on props.
- Specific asks:
  - Team State Index, role-change detection, scheme/coach (OC/DC/HC) fingerprints, game-script simulation;
  - joint 12–16-leg probabilities with **LOCK (2–3 legs) / Core (4–8) / Moonshot (12–16)** tiers, built Oct 6 in `src/nfl_betting/prop_model/`;
  - anytime-TD research from red-zone and inside-10/inside-5 opportunity (NFL learnings PDF on Desktop, Sep 15).
- Model priorities he accepted:
  1. moneylines (market prior + team strength + QB);
  2. QB INTs;
  3. targets/receptions;
  4. RB carries/yards;
  5. TD probabilities;
  6. spreads/totals via a joint score distribution;
  7. correlated parlays.
- Existing results:
  - the WR 6+ targets model is the strongest;
  - QB attempts/yards and RB/WR/TE TD research were "accepted";
  - the target-share add-on was **negative** (log-loss −0.0019, CI crosses 0). Do not re-run it.
- Odds providers he suggested: The Odds API (free key, 500 credits), plus "try using this too" **moviodds.com/bet365-nfl-odds-api** and **4codds.com** (Oct 6).

### MLB
- Original feature list:
  - team strength, starting pitchers (quality, pitch mix, handedness, workload);
  - bullpen usage/fatigue, park and weather, lineup quality/handedness, pitcher K matchup (pitcher K% vs opponent K%, batters faced, leash);
  - defense/baserunning, travel/rest.
- Markets: full-game ML, F5 ML, totals, pitcher K props, pitcher outs props, and later hitter props (hits, total bases, HR/HRR). The old app had a 579-row "hitter watchlist".
- Data: MLB Stats API (`python-mlb-statsapi`), pybaseball/Statcast, **FanGraphs exports** (he manually downloaded FanGraphs zips: Desktop `FanGraph Data up to 7:22`, `Fangraphs 6:5`, etc.), Retrosheet, WeatherAPI, SportsGameOdds (preferred) and The Odds API (fallback). He also paid for **The Odds API START 20K** plan for historical MLB moneylines (Jul 27).
- Research docs on the Desktop under `MLB Betting App Text/` and on Drive cover:
  - "Weird MLB Edge Surface / Non-Obvious Context Signals" (DR_15);
  - Pitcher K/Outs deep dive (DR_13);
  - Luck/Regression process-vs-results detectors (DR_12/14);
  - Starter/lineup news timestamps (DR_12);
  - CLV-first proof dashboard (DR_10/11);
  - the "Blinded by the Win" case study (K-unders seasonal regime: March/April unders soft, not after; outlier dependence; book limits).
- 2008–2025 trend backtest: `02_MLB_Historical_Trend_Backtest_and_Future_Baseline_2008-2025.pdf` (Desktop).
- Literature summary he kept: MLB ML accuracy is usually 55–65%; ensembles (LR/RF/XGBoost/NN) are best; watch the favorite-longshot bias. (`01_2026_MLB_Betting_Edge_Deep_Research_Prompt.pdf`)

### NHL
- MoneyPuck data for private noncommercial use, with attribution and no scraping beyond the listed downloads.
- Model order (`NHL_Research_Model_Design.docx` on Desktop + CX-ATT/ecdfd329…):
  - **A: Player SOG.** P(play) × exposure (EV/PP/SH TOI) × shot rate. Shrinkage, Poisson vs overdispersed, thresholds 1+ to 6+, no rounding to the book line.
  - **B: Team goals.** Poisson benchmark.
  - **C: Game outcomes.** ML, puck line, totals, team totals; keep regulation 3-way separate from OT-inclusive markets.
  - **D: Goals/assists/points.**
  - **E: Goalie saves**, including starter probability and pull risk.
  - Then a **shared game simulation** (pace, penalties/PP, deployment, goalie, score state, empty net).
- First experiment: `nhl-sog-exposure-v1` (lagged EV/PP exposure vs a frozen rate baseline; paired log score).

### NBA
- No Codex NBA project was found. The only NBA material is the Drive sheet `nba` (Feb 2025: multi-book odds, ML/spread/total movement, Sharp %, Public %) and an "Untitled spreadsheet" from Mar 2025.
- The Moshrefi 2026 paper (parlay markup on Kalshi-type markets for NBA/MLB/NHL) is in his NFL reading list.

### Papers and sources already in his reading list (NFL parlay brief, 026bc516)
- Cawley & Talbot 2010 (selection bias / nested CV)
- Brill et al. 2024 (EP models)
- Simon 2025 (moneyline autocorrelation, NFL/NBA/NHL)
- Krieger et al. 2015 (playoff positioning)
- Clegg & Cartlidge 2025 (outlier prices)
- **Moshrefi 2026, "Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets"** (arXiv 2607.14430)
- Walsh & Joshi 2024 (calibration > accuracy)
- Hubáček et al. 2019 (market-residual ML)
- For NHL: Macdonald/Lennon/Sturdivant (weighted shots) and Thomas et al. (competing-process scoring)
- Ed Feng / The Power Rank
- People/sources he wanted watched:
  - X "cheat sheet" posters (`x.com/search?q=nfl cheat sheet`), @TheProfessor305 ("things thave been hitting all season"), @Bet_Labs, @kyle_borg, @nflsavantcom;
  - samthemodelman.smmodel.workers.dev ("interesting data point");
  - the ParlayScience Discord (he later cancelled that membership).

## C. Strategies: Dabble, Kalshi, parlays, bankroll

**Dabble** (props pick'em, his main prop venue):
- Rules must be modeled exactly.
- **All-In vs Hedge entries**: the official guide places 13–16-pick entries in **Hedge**, which pays tiers with partial payouts.
- Rules limit player reuse and highly correlated picks.
- Evaluate big entries across all hit/miss/void states, not only the max payout.
- Store the payout-table version per entry. (Dabble help articles 12051143, 12124973, 12007106; parlay brief §4)

**Kalshi**:
- Combos are **RFQ-priced** and settle as scalars. A leg resolving at 0.70 changes the payout rather than voiding it, and some DNP cases are scalar.
- Use the actual combo quote. Bid/last trade is not an executable price.
- Model **order-book depth, fees and liquidity** ("executability" is the third level after model quality and market-relative value).
- In his Polymarket/Kalshi bot (PMKB, Jul 2026; `Kalshi Paper Bot.app` on the Desktop):
  - Polymarket is the intelligence layer (wallet tracking, copyability) and Kalshi the execution venue;
  - **simulated $100 bankroll**, paper only;
  - short-duration markets with a **"capital velocity"** score;
  - "no combos in MVP; sports combos are future research".

**Parlays** (from the NFL parlay brief he authorized, Oct 12–13):
- **Saturday 7 PM PT selection packet** for Sunday/Monday NFL. Re-check after inactives (90 min pregame). Updates are new linked packets; never edit a placed ticket.
- "Best bets" is **not** sorted by hit rate alone. Keep separate views for hit probability, conservative value, and marginal contribution to a ticket.
- Adding leg B helps only if `P(B|A)·(D′/D) > 1`. Do not pad tickets to hit a leg count.
- Illustration for 16-leg tickets: 16 independent legs at 80% hit together 2.8% of the time, at 85% 7.4%, at 90% 18.5%.
- **Alternate lines**: no blanket "10–20% below main line" rule. Evaluate each offered alt against the predictive distribution. Probabilities must be monotone across thresholds.
- Show the concentration of each ticket (same game/team/QB/weather), the miss-count distribution, and shorter-ticket comparators.
- Keep four ledgers: forecast, selection, actual entry (user-confirmed, with screenshot), outcome.
- Do not build a "ticket" from the best prices across different books.
- **Rollover strategy** ("roll over parlayed bets into new bets") was asked for but **never implemented** (see E).

**Bankroll**:
- No stated unit size. He told Grok Bot "I dont bet with units", and the $50 daily limit is a placeholder he is "unsure" about.
- The early MLB tracker used **conservative fractional Kelly**.
- The learnings doc: Kelly is a risk tool, not a confidence source. Correlated positions count together.
- MLB research flagged **California execution/limit risk** (DR_11) and **book limiting** (Blinded by the Win: theScore and BetRivers limited a winning prop bettor).

## D. Things he disliked or told agents to stop

1. **Stopping early / partial milestones.** This is by far his biggest complaint. Examples:
   - "stop stopping!!!!"
   - "keep going until its completely finished, dont stop at narrow smaller goals"
   - "I'm ending my subscription if you stop again"
   - "youre killing me you just cant follow directions. you paused again"
   - "how many times do i need to tell you"

   (Oct 16–20, CX-S) Codex memory records it as: "keep going till youre finished" = finish the **entire application**, not a milestone.
2. **Being asked to do manual steps.**
   - "man this sucks its way too hard i put it in there YOU NEED TO DO IT", "put the damn api in for me" (Jul 17).
   - Repeated "fix it" / "figure it out" / "just fix it you have full reign" when asked to reload browser tabs (Oct 15–20).
   - "you have full reign of my computer fix it" (Oct 20).
   - He wants agents to solve blockers themselves.
3. **Over-cautious credential/safety friction.**
   - "no thats the point its hidden in my keychain just use it" (Jul 28).
   - "stop making this difficult" (Jul 27).
4. **Notifications.** "please stop giving me notifications" (Oct 7).
5. **Endless governance with no picks.** The MLB and NFL Codex runs produced thousands of tests, gates and audits but every real recommendation stayed `NO_BET`. He kept asking for "the best picks after running algorithms and machine learning models". By the end he said "end all autonomous working sessions", had Codex write a handoff "so I can hand it over to cursor" (Oct 20), and paused System B ("Cancel future hourly System B development runs now", Oct 13).
6. **Idle autonomy.** "lets make something run all the time not just every 6 hours...", "its supposed to be autonomous and coninuous" (Oct 8). But on Oct 8 he also chose the "Always-on data and forecast worker: monitor inputs, freeze eligible forecasts, verify outcomes, and report failures" option, and asked "can you give me feedback of where we are and if these autonomous runs are useful".
7. **UI.** He wanted "world-class UI/UX" and "add dark mode" (Oct 8). He wanted a five-workspace nav (**Slate → Matchups → Ticket Lab → Results → Data & Models**) with Light/Dark/System themes, and wanted the installed product-design plugin used (Oct 15). He also told Grok Bot "Id rather have much better ui/ux".
8. **Mixing projects.** "shit i pasted the nfl in i meant to paste mlb… revert all nfl changes" (Jul 17). Keep leagues cleanly separated inside the master app.

Note: many of the strict guardrails in the old prompts ("NO_BET", no Keychain, no paid calls, no wagering) came from ChatGPT-drafted prompts. Blaine himself kept pushing for speed and picks. A good balance for the master app: real picks and parlays with honest probabilities, while still logging forecasts and grading them, with no auto-wagering.

## E. Open ideas he asked for that were never implemented

| Idea | Where he asked | Status |
|---|---|---|
| Parlay **rollover strategy** (roll winnings from one parlay into the next) | Oct 6, CX-S | Never built |
| 90% accurate ML/spread/total predictions; 12–16-leg parlays that hit | Oct 6, CX-S | Unrealistic as stated. The Moonshot tier exists only as a synthetic slice |
| **Rotation of high-confidence picks into actual output** ("absolutely high confidence picks") | Oct 16–20 | Never output; all states were `NO_BET` |
| **Weekly X/Twitter cheat-sheet monitoring** + list of model accounts on X/Reddit | Oct 7, CX-S | An automation `monitor-nfl-research-accounts` exists on the Mac (15 accounts, 22 claims, 0 reproduced) |
| Mine ParlayScience Discord for patterns/stats | Oct 7 | Blocked by login; later cancelled membership |
| moviodds (bet365 NFL odds API) and 4codds as data sources | Oct 6 | Not integrated |
| samthemodelman.smmodel.workers.dev as a data point | Oct 6 | Not integrated |
| FTN `is_interception_worthy` vs Ed Feng bad-ball vs raw INT model | Oct 8 | Proposed experiment, not run |
| QB/team opponent-adjusted power ratings (Feng) + season-regime blend | Oct 8 | Partially; prospective tests pending |
| Rushing-TD futures / red-zone expected-TD model | Oct 8 | Not built |
| Market-residual model vs closing lines | Oct 7–8 | Not completed (no historical prop prices) |
| Saturday packet → first real-slate parlay rehearsal + forward grading | Oct 13 | Engineering done; real-slate rehearsal had zero quotes |
| Alt-line ladder evaluation + Dabble Hedge/All-In and Kalshi scalar payout contracts | Oct 13 | Partially built in nfl-research-app; needs real rule versions |
| NHL models C–E (game outcomes, goals/points, goalie saves) + shared game sim | Oct 15 | Only SOG model built |
| MLB F5 lines, pitcher K/outs model-vs-market, hitter props (HR/TB), weird context signals (DR_15), luck/regression detectors | May–Jul | Scaffolds/research only |
| MLB paid historical moneyline pilot (10 games, Odds API START 20K) and 500-example forward calibration campaign | Jul 23–31 | Partial; collector paused |
| Polymarket wallet intelligence → Kalshi execution, $100 paper bankroll, capital-velocity queue | Jul 7–17 | Synthetic/paper only |
| NBA model of any kind | Feb 2025 sheet only | Never built before Grok Bot |
| Multi-agent "AI development organization" (data/ML/eval/discovery/product/reliability agents with evidence-triggered tasks) | Oct 8 | Ran, then paused by him |

## F. Sources accessed and gaps

Accessed (read-only):
- Mac `~/.codex`:
  - 127 session files. 895 user messages were extracted, filtered for betting topics.
  - `history.jsonl`, which is unrelated (SHINE project).
  - `attachments/` (877 pasted prompts; about 20 key ones read).
  - `memories/` and `AGENTS.md`.
  - `.chatgpt-projects/` (NHL project).
- Mac Desktop:
  - `MLB Betting App Text/`, `MLB Betting App Text V2/`, `NFL App/`, `PMKB_TEXT_01…/` (folder listings, plus key PDFs read);
  - `NFL_Research_Learnings_and_Prediction_Chat_Handoff.pdf`, `NHL_Research_Model_Design.docx`;
  - the `01_`/`02_` MLB research PDFs and FanGraphs export folders (listed only).
- `~/Documents/MLBBM Fast Track Main/*.md` (learnings doc, Cursor handoff).
- `~/Developer/mlbbm/docs/CODEX_LEARNING_LOG.md`.
- Google Drive:
  - search hits for betting/MLB/parlay/Dabble/NHL;
  - read: Ed Feng NFL doc, "MLB Betting App Text Part 1", "ChatGPT script" (a ChatGPT transcript of MLB build prompts), MLB Deep Research Section A ("Blinded by the Win"), sheets `nba` and `MLB Betting Model`.
  - Many more Drive docs exist and were not read in full: MLB Deep Research Sections 1–7/B, DR_08–DR_29, `37_Combos_Multivariate_Hard_Gate_Sports_Only`, `41_Sports_Specific_Prediction_Market_Module`, `04_Le_Calibration_Dynamics_Prediction_Markets`, monthly sheets "OCTOBER 2024 / DECEMBER 2024 / JANUARY 2025" owned by ace.vegasimb.

Not accessible:
- **ChatGPT web/desktop chats.** The ChatGPT Mac app stores 57 conversations under `~/Library/Application Support/com.openai.chat/conversations-v3-*/` as **encrypted** `.data` files. They were not decrypted (no Keychain access by design). No `conversations.json` export was found in Downloads, Documents or Desktop. Only fragments survive, through Codex "Referenced ChatGPT conversation" previews and the Drive "ChatGPT script" doc. To include those chats, Blaine can export them from ChatGPT **Settings → Data controls → Export data** and send the zip.
- Older Codex session logs (May–early July) are gone. Only their pasted prompts survive in `attachments/`.

Security note:
- Blaine's **The Odds API key and The Odds API account password** were typed in plaintext in Codex chats (Jul 17 and Jul 27 messages in `~/.codex/sessions` / Codex logs).
- They were not copied here. He should rotate both.
