# Blaine Idea Backlog — master test queue for Codex

Compiled Friday, Nov 27, 2026 ~3:45 AM PT for the forever2 / feature-test loop.

**Purpose:** a deduplicated, prioritized list of betting-model ideas, pregame advantage/disadvantage factors, market-structure angles, and hypotheses Blaine has actually raised — plus second-order extrapolations built on those ideas. Pull new hypotheses from here, wire them as real features, and test them strictly out-of-sample against **native Kalshi asks** (never sportsbook prices as a Kalshi proxy) after the R383 sealed forecast-custody ledger is in daily use.

**How to use this file**

- After R383 custody is running, pick the next **open** item from Section 3 (highest signal-to-effort first). Skip items already marked `tested-null` unless you are testing a *richer* version (new data, interaction, or Kalshi-native prices).
- Preregister two-sided (could push over *or* under). Log every result — wins and nulls — in `FEATURE_LOG.md`. Check the item off here (`wired`, `partial`, `tested-null`, or `untested` → new status + round/commit).
- Do not re-slice the same basic columns (home/away, coarse rest, weather flag, price/gap). Build the actual feature, freeze the forecast before quotes, and grade vs real Kalshi asks + fees.

## Provenance (what this file is based on)

`SearchTranscripts` / `ReadTranscript` could not be searched from this executor subagent (`in="session"` and the parent agent id both returned no parent-chat record — the same limit as the Nov 25 instruction audit). This backlog is therefore compiled from every durable extract of Blaine's own words and directions:

| Source | Coverage |
|---|---|
| Parent Grok Bot conversation, as briefed in this run | t1315u–t1322u, Fri Nov 27 2026 ~3:00–3:34 AM PT (travel, recent form, “100 things,” extrapolate, “create the best model,” “go back through the entire chat”) |
| `BLAINE_STANDING_ORDERS.md` v2 | Lasting orders from the Grok Bot chat through Nov 26–27 |
| Bot memory (`/bot/rules`, profile, workstream; 361 facts searched) | Oct 21 – Nov 27 2026 Grok Bot chat, including Oct 21 NBA factor list, blowout lesson, human-factor coaching, Firecrawl/podcasts, early listing, limit orders, overlapping parlays |
| `research/USER_DIRECTIONS.md` | Compiled Oct 20 2026 from **895** Codex user messages (May 4 – Oct 20 2026), Drive docs, and ChatGPT fragments |
| `docs/PRODUCT_BRIEF.md` | Oct 21 2026 ChatGPT-synthesized philosophy brief Blaine handed off |
| `research/self_loop/BLAINE.md`, `research/ops/instruction_audit_2026-11-25/BLAINE_INSTRUCTIONS_FROM_RECENT_CHAT.md` | Nov 2–5 and Nov 24–25 Grok Bot instructions |
| `FEATURE_UNIVERSE.md`, `COACH_AS_BLAINE.md`, `NEXT_FOCUS.md` | Ideas Blaine asked to test on Nov 22–27 (everything, granular matchups, scientific method, literature/psychology, game lines, correlation) |

**Date range covered:** May 4, 2026 (original MLB brief) through Nov 27, 2026 ~3:34 AM PT.

**Known gap:** encrypted ChatGPT Mac app conversations (57 threads) were never exported; only fragments that survived in Codex attachments / the Drive “ChatGPT script” doc are included. If Blaine later exports ChatGPT data, fold any new ideas in here.

## Status legend

| Status | Meaning |
|---|---|
| **wired** | Live model input used for picks |
| **partial** | Collected, context-note, or a coarse mass-search / library column — not a deep, promoted, Kalshi-ask-tested feature |
| **tested-null** | Already tested vs lines or Kalshi in a coarse form; no promoted edge. Do not blindly re-run the same test. A richer specification is allowed. |
| **untested** | Not yet tested out-of-sample against real Kalshi asks |

Current baseline (as of early Nov 27): the broad search mostly re-slices home/away, basic rest, injury flag, blowout risk, projected minutes, weather/surface, divisional matchups, and prior-game margins (~53k Kalshi legs / 236 games since Nov 6, plus long NFL close history). The Oct 21 NBA factor round (`research/nba_factors/RESULTS.md`) went **0/38 vs real closes** (best −0.6%), so rest/travel/matchups/comeback/bench/height currently appear as **context notes only**. R111 bye-vs-totals was underpowered. **None of the deeper versions below are wired.**

---

# Section 1 — Ideas & factors pulled from Blaine's history

Grouped by theme. Each row is one testable idea in Blaine's own direction (paraphrased only when needed; quotes are his). IDs are stable; cite them in preregs and FEATURE_LOG.

## 1.1 Schedule / Travel / Fatigue

| ID | Idea (from Blaine) | When / source | Status |
|---|---|---|---|
| B-TRAV-01 | Travel as a pregame advantage/disadvantage: distance, time-zone jumps, circadian effects, west-to-east early tips | Oct 21 NBA factor list; Nov 21 table-stakes audit; Nov 24 overlooked-factors list (“travel/circadian”); Nov 27 “Travel, recent form, idk what other like 100 things we have” | **partial** — coarse rest exists; true travel/TZ/circadian **untested** vs Kalshi asks |
| B-TRAV-02 | Rest, back-to-backs, 3-in-4 / 4-in-6 nights, road-trip game #3+ | Oct 21; Nov 21; Nov 22 FEATURE_UNIVERSE / NEXT_FOCUS; Nov 27 | **partial** — basic rest/B2B flags only; 3-in-4, trip length **untested** vs Kalshi |
| B-TRAV-03 | Altitude (Denver / Utah and similar) | Nov 24 “altitude”; Nov 22 FEATURE_UNIVERSE; Nov 27 explicit | **untested** vs Kalshi asks |
| B-TRAV-04 | NFL byes (off a bye / before a bye) and short weeks (TNF, long rest after MNF) | Nov 22 FEATURE_UNIVERSE, NEXT_FOCUS item 4 | **partial** — R111 bye-vs-totals underpowered, no promotion |
| B-TRAV-05 | Holiday / non-standard tip times: Thanksgiving, Black Friday early/matinee tips, pre- and post-holiday slates | Nov 25–27 NEXT_FOCUS (Blaine-directed early-tip / holiday tests) | **untested** (forward window just opening) |
| B-TRAV-06 | Schedule quirks the market may miss (flexed divisional rest, lookahead travel) | Nov 24 quirky/overlooked “schedule quirks”; FEATURE_UNIVERSE R135 | **untested** |

## 1.2 Form / Momentum / Role / Opportunity

| ID | Idea (from Blaine) | When / source | Status |
|---|---|---|---|
| B-FORM-01 | Recent form: time-decayed last-5 / last-10 vs season mean; test whether form is signal *or* mean-reverts (fade hot streaks). Two-sided. | Nov 22 FEATURE_UNIVERSE (“recent form”); Nov 27 “Travel, recent form…” | **untested** as a Kalshi-ask feature (two-sided, with half-life tests 2/4/8 games) |
| B-FORM-02 | Minutes / usage / touch / shot-share *slope* (rising vs fading role), not a static average | Nov 21 table stakes; Nov 27 “recent minutes/usage slopes”; PRODUCT_BRIEF opportunity layer | **untested** |
| B-FORM-03 | Opportunity-based player models: participation → role/playing time → opportunity → efficiency. NFL: snaps, routes, targets, carries. NBA: minutes, usage, rotations. NHL: TOI, line, PP role, shot opportunity. Separate opportunity change vs efficiency change vs luck. | Oct 21 PRODUCT_BRIEF; USER_DIRECTIONS §B “Opportunity-based player models”; Oct 21 “next priority: pregame minutes, lineup and news opportunity layer” | **partial** — some minutes/projections exist; full opportunity chain **not wired** |
| B-FORM-04 | Workload redistribution when a starter/teammate is out (see also B-INJ-01) | USER_DIRECTIONS §B; Nov 2 BLAINE.md | **untested** as a live usage-shift feature vs Kalshi |
| B-FORM-05 | Minutes / TOI *distributions*, not point estimates (foul trouble, early sit, ejection tails) | Nov 2 “Think about what you're missing”; Nov 21 syndicate-level “stat/minutes distributions” | **untested** |
| B-FORM-06 | Rookie / new-player / trade priors (prior season, college/draft, role) instead of a tiny current-season sample | Nov 2 BLAINE.md (“rookies graded badly… model used ~6 games”) | **partial** / mostly **untested** in production |
| B-FORM-07 | Role-change detection and a Team State Index (scheme/coach fingerprints, personnel changes) | USER_DIRECTIONS §B NFL specific asks | **untested** |
| B-FORM-08 | Early-clinch legs: low floors on steady-minute starters likely done by 1Q / half / 3Q; score P(done by period) and test whether they make big parlays hit more often. Replaces a separate 1Q/1H-bets idea (clarified Oct 30). | Oct 30; Nov 21 standing rule; BLAINE.md | **partial** — requested and discussed; not a promoted Kalshi-ask feature |
| B-FORM-09 | Return-from-injury minutes ramp (short leash, then climb) | Nov 22 FEATURE_UNIVERSE; Nov 27 | **untested** |
| B-FORM-10 | Depth-chart / snap-share / target-share *trends* (not a one-game shock) | FEATURE_UNIVERSE Personnel; PRODUCT_BRIEF | **untested** |
| B-FORM-11 | Near-miss forensics: which leg *types* bust (bigger rungs, volatile players, shaky-minute role players) and auto-cut types that bust above model | Nov 2 BLAINE.md; PRODUCT_BRIEF near-misses only as clues backed by opportunity data | **partial** — some miss audits exist (low WR floors, 1+ threes, NHL unders); not a closed feedback loop |

## 1.3 Injuries / Lineups / Goalies

| ID | Idea (from Blaine) | When / source | Status |
|---|---|---|---|
| B-INJ-01 | On/off and teammate-out usage shifts: when a teammate sits, redistribute usage, rebounds, assists, targets, TOI | Nov 2 priority list; Nov 21 table stakes; Nov 27 “lineup/on-off usage shifts” | **untested** vs Kalshi asks (a top missing feature) |
| B-INJ-02 | Confirmed starting goalie, backup probability, and pull / empty-net risk | NHL_Research_Model_Design (goalie saves + starter probability + pull risk); Nov 21 “goalie quality”; Nov 27 “confirmed backup goalies” | **partial** — design exists; **untested** as a Kalshi-native feature |
| B-INJ-03 | Opponent injuries that change the matchup (missing CBs / edge / rim protector / starting goalie) | FEATURE_UNIVERSE; Nov 27 | **untested** |
| B-INJ-04 | Injury/lineup *news timing*: late scratches, minutes restrictions, report cascades; seconds-to-reprice on thin Kalshi books | Nov 2; Nov 21; Nov 25 early-entry + injury recheck; NEXT_FOCUS news-lag hunt | **partial** — process (recheck/exit) is a standing bet rule; the *edge test* of news-lag vs Kalshi asks is still open |
| B-INJ-05 | Bench depth (does a deep bench change blowout minutes, comeback ability, or star load?) | Oct 21 NBA factor list, tested coarse 0/38, now context-only | **tested-null** at coarse grain; richer bench-depth × script version **untested** |
| B-INJ-06 | Opening lineup / rotation changes, new coach or coordinator, trades | FEATURE_UNIVERSE; PRODUCT_BRIEF “detect change now” | **untested** |
| B-INJ-07 | Offensive line injuries / OL–DL continuity for rushing and pressure splits | PRODUCT_BRIEF NFL; FEATURE_UNIVERSE | **untested** |

## 1.4 Matchups / Schemes / Pace

| ID | Idea (from Blaine) | When / source | Status |
|---|---|---|---|
| B-MAT-01 | Specific matchups over broad opponent rankings | Oct 21 PRODUCT_BRIEF | **partial** — some DVP-style columns may exist; not a promoted Kalshi feature |
| B-MAT-02 | Defense-vs-position (points / reb / ast / shots / yards allowed by role) and pace mismatch | Nov 21 table stakes; Nov 27 explicit | **untested** vs Kalshi asks |
| B-MAT-03 | Height / wingspan / weight by position vs the primary defender; NBA height-by-position was on the Oct 21 factor list | Oct 21 NBA list (0/38 coarse); Nov 22 GRANULAR MATCHUP FEATURES | **tested-null** coarse; granular version **untested** |
| B-MAT-04 | Super-granular lineup matchups, all sports, two-sided — NBA: handedness, speed/age, defender foul rate, rim protector on/off, switch vs drop vs PnR, 3PA by zone, box-out/long-rebound rates. NFL: WR/CB height-speed, press vs off, route tree vs coverage shell, OL pass-block vs EDGE win rate by side, QB under pressure, RB vs gap tendencies. NHL: shooter handedness vs goalie glove/blocker, line matchups and last change, D-pair vs forward speed, FO handedness, PP vs PK aggressiveness, rink/scorer bias. MLB: platoon, pitch-mix vs whiff, umpire zone, park + wind. | Nov 22 “get super granular”; COACH_AS_BLAINE “lineup matchups (height, hand, speed)” | **untested** (priority Blaine ask) |
| B-MAT-05 | Scheme / coverage / play-calling / game-script layer: personnel, formation, pressure, coverage mix, box counts, WR/CB weighted matchups, pass rate over expected, play-action, screens, deep rate, RZ run/pass, NBA PnR/iso/transition vs defense | PRODUCT_BRIEF; USER_DIRECTIONS “Game-plan scenario layer”; Nov 22 play-type tendencies | **untested** |
| B-MAT-06 | Ed Feng / Power Rank ideas: opponent-adjusted team and QB ratings, “bad ball” INT model vs raw INT vs FTN interception-worthy, red-zone share expected-TD | USER_DIRECTIONS §B, §E (partial / prospective tests pending) | **partial** — some research, not promoted vs Kalshi |
| B-MAT-07 | Team *comeback ability* when the game script turns against them | Oct 21 NBA factor list (0/38 coarse) | **tested-null** coarse; script-conditional version **untested** |
| B-MAT-08 | Tracking / hustle / zone / on-off / play-type stats as model inputs (not just box scores) | Nov 21 “tracking stats, lineup impact”; FEATURE_UNIVERSE data notes | **untested** as Kalshi-ask features |
| B-MAT-09 | NHL shared game simulation (pace, penalties/PP, deployment, goalie, score state, empty net) feeding SOG, goals, points, saves, and game lines from one draw | NHL design doc; USER_DIRECTIONS §B (only SOG model was built in the old app) | **partial** — design exists; full joint sim **untested** / not wired |
| B-MAT-10 | Cross-market consistency: team totals vs game total vs spread; player props vs team totals | Nov 22 FEATURE_UNIVERSE game-line section | **untested** |
| B-MAT-11 | Monte Carlo possession/play-level simulator (NFL drives, NBA possessions, NHL shifts), 10k+ sims (10k is a floor, more if more accurate), joint distribution of all stats for every Kalshi rung and combo | Nov 22 HIGH PRIORITY, Blaine: use whatever sim count is most accurate | **partial** — some sim work in nba_sims lane; not a promoted joint pricer |

## 1.5 Refs / Weather / Venue

| ID | Idea (from Blaine) | When / source | Status |
|---|---|---|---|
| B-ENV-01 | Referee / officiating-crew tendencies (fouls/FTs, penalties, power plays). Two-sided. | Nov 21 table stakes; Nov 24 “factors not typically taken into account (refs, …)”; Nov 27 “ref tendencies” | **partial**; no Kalshi asks |
| B-ENV-02 | Weather: wind, gusts, precip, snow, temperature, dome vs outdoor. **Never assume bad weather = under.** Test direction and size per stat; snow sometimes OVER; cold alone maybe null; dome as control. Also forecast-vs-actual at kickoff (books/Kalshi may over-adjust). | Nov 22 FEATURE_UNIVERSE weather section (Blaine: test BOTH directions); Nov 21; Nov 24 | **partial** — coarse weather/surface flags in the search; directional + forecast-error tests **untested** vs Kalshi |
| B-ENV-03 | Surface (turf vs grass) and venue / arena effects, including home/road shooting and home-scorer assist/block/rebound bias | Nov 24 “surfaces”; FEATURE_UNIVERSE; Nov 27 extrapolations | **partial** (surface flag); arena/scorer-bias **untested** |
| B-ENV-04 | Quirky venue/structural edges, including Voulgaris bench-side / basket-choice half totals, and *original* quirky hypotheses of our own | Nov 24 “get creative and think of quirky things like that then test them” | **partial** — quirky_edges lane exists; many claims still OPEN; not wired |
| B-ENV-05 | Recent rule / regime changes books and Kalshi may lag (track and test) | Nov 24–25 “find recent rule and regime changes books might lag” | **partial** — REGIME_CHANGES.csv exists; Kalshi-ask promotion **open** |

## 1.6 Psychology / Situational / Motivation

| ID | Idea (from Blaine) | When / source | Status |
|---|---|---|---|
| B-PSY-01 | Human factors: player fatigue, motivation, nerves, coach habits — turned into *testable* hypotheses, not vibes | Nov 22 “when coaching myself… think like his ideas do: real human factors… plus creative angles”; Nov 24 nba_human lane | **untested** as Kalshi-ask features (lane exists) |
| B-PSY-02 | Game intensity: rivalries, revenge spots, national TV, playoff stakes, “how hard players are into the game” | Oct 30; Nov 21 workstream; FEATURE_UNIVERSE lookahead/letdown/rivalry | **untested** vs Kalshi (no “fired up” bonus without OOS proof — his own USER_DIRECTIONS rule) |
| B-PSY-03 | Playoff leverage *measured*: P(playoffs \| win) − P(playoffs \| loss), clinch/rest state, announced rests. No revenge bonus without proof. | USER_DIRECTIONS §B; Krieger et al. already on his reading list | **untested** |
| B-PSY-04 | Lookahead / letdown spots, tanking, late-season rest, coach load-management patterns | FEATURE_UNIVERSE; Nov 27 extrapolations | **untested** |
| B-PSY-05 | NBA Cup / playoff-seeding / tiebreaker incentives (point differential can keep starters in) | Nov 27 NEXT_FOCUS, Blaine-directed Black Friday / Cup slate | **untested** (timely) |
| B-PSY-06 | Incentives and psychology as preregistered hypotheses; also *bettor* psychology and market biases (public stars/overs, favorite-longshot, recency) | PRODUCT_BRIEF; Nov 22 literature-psychology priority; Nov 24 “betting psychology (bettor biases, market reactions, player/coach psychology)” | **partial** — H-LIT family started; several nulls logged; not wired |
| B-PSY-07 | Off-court news, attention, and minutes cascades (things books typically underweight) | Nov 24 overlooked-factors list | **untested** |
| B-PSY-08 | Season-regime modeling: market priors early (Weeks 1–3 / early NBA), then shift to current-season opponent-adjusted stats (Ed Feng; test, don’t hard-code). Also early-season NBA spread mispricing. | USER_DIRECTIONS §B; Oct 21 “explore early-season NBA spread mispricing” | **partial** / **untested** vs Kalshi this season |

## 1.7 Market structure / Kalshi execution / Combo pricing

| ID | Idea (from Blaine) | When / source | Status |
|---|---|---|---|
| B-MKT-01 | Stale alt-line ladders lagging sharp books or injury/lineup news; measure lag and size available at stale prices | Nov 27 “maybe you’re testing the wrong things” context (structural/timing edges); Nov 19–25 NEXT_FOCUS news-lag / ladder coherence; Oct 21 “test vs early lines (T-24h, T-6h)… stale-book disagreement” | **partial** — collectors and some tests exist; no promoted OOS edge |
| B-MKT-02 | How Kalshi combo makers misprice correlated legs (price as independent when legs move together, or over-haircut). Measure realized joint hit rates by pair type vs fill-implied correlation. | Nov 2 “Correlation: stop assuming independence”; Nov 22 “safer together” / FEATURE_UNIVERSE correlation; Nov 27 “how Kalshi prices combos versus single legs” | **partial** — some same-game work (makers often already price NBA nested joints); many pair types **untested** vs real fills |
| B-MKT-03 | Limit orders / maker quotes at or below mid vs taking the ask: fill rate, adverse selection, EV | Nov 25 dedicated NBA push (“limit orders versus buying at the ask, order-book signals”) | **untested** as a promoted execution edge (nba_maker lane) |
| B-MKT-04 | Bet early when markets list (night-before NBA props, morning NHL, days-early NFL/CFB); track entry vs close (CLV) and keep early entry only if it pays. Injury-check at entry and again 1–2h before tip; exit if a key player is ruled out. | Nov 25 “do what makes sense. again, i only give you ideas but i shouldnt influence you.” + standing early-listing order | **partial** — process is a standing bet rule; CLV of early entry still being evidenced |
| B-MKT-05 | Order-book depth, fees, liquidity, and fill haircut (“executability is the third level after model quality and market-relative value”). Use the actual combo/RFQ quote, not bid/last. | USER_DIRECTIONS §C Kalshi; NEXT_FOCUS haircut work | **partial** — haircut bounds exist (fill often 0.88–0.96 of posted; worse at high multiples); not fully mapped by sport × leg-count × time-of-day |
| B-MKT-06 | Ladder coherence / monotonicity: alt rungs whose implied probability disagrees with the main line or neighbors | Nov 19–21 NEXT_FOCUS; USER_DIRECTIONS “probabilities must be monotone across thresholds” | **partial** — hunted; no promoted executable snipe |
| B-MKT-07 | Favorite-longshot bias, public bias on stars/overs, time-of-day quote quality, thin overnight/morning books | FEATURE_UNIVERSE; Nov 22 H-LIT; USER_DIRECTIONS MLB literature | **partial** — some H-LIT nulls (thin-rung FLB, primetime underpowered) |
| B-MKT-08 | Settlement quirks: DNP/void in combos, OT, stat corrections, scalar Kalshi legs (a 0.70 resolve can change payout rather than void) | USER_DIRECTIONS §C; FEATURE_UNIVERSE; NEXT_FOCUS | **partial** / mostly **untested** as an edge |
| B-MKT-09 | Market-residual learning: start from a market prior and model what the market is missing; choose models by **calibration, not accuracy**; challenge the *closing* market, not just a statistical baseline | Oct 7–8 USER_DIRECTIONS, his words: “adding predictive information beyond market prices is substantially harder”; Oct 21 methods round 0/342 | **partial** — shrink-toward-market is a known need (model 90%+ hits closer to ~80%); residual model not promoted |
| B-MKT-10 | Overlapping smaller parlays so one missed leg does not sink everything (covering design / wheel; limit each leg’s exposure) | Nov 2, *his* insight after near-misses: “we missed one but in other parlays we hit another 15” | **partial** — preferred ticket style; not optimized on calibrated joints + real combo prices |
| B-MKT-11 | Parlay *rollover*: roll winnings from one parlay into the next. Test; do not assume it is profitable. Also Nov 20: “50-100x maybe is something we aim for and then roll the profits back in.” | Oct 6 USER_DIRECTIONS §E “Never built”; standing orders §5 | **untested** as a formal growth rule (bankroll-building vs moonshot mix is now allowed, Nov 26) |
| B-MKT-12 | Mid-slate cash-out vs hold (motivating case: Nov 22 cash-out +$35.94 vs −$20.72 if held) | Nov 24 NEXT_FOCUS nba_cashout lane | **partial** — lane exists; not a promoted rule |
| B-MKT-13 | Line-movement path features (open/current/close, no-vig change, cross-book dispersion, reversal vs continuation). His Feb 2025 NBA sheet already tracked opening vs current and Sharp % / Public %. Test whether movement adds value; public % is an *input*, never a “fade the public” rule. | Oct 21 PRODUCT_BRIEF + profile; Oct 7 USER_DIRECTIONS; Nov 22 model-first rule | **partial** — tracked; not shown to beat Kalshi asks OOS |
| B-MKT-14 | Sealed, chronological pre-quote forecast log (freeze before looking at Kalshi prices) so we can actually prove an edge | Oct 7–8 walk-forward rule; Nov 27 R383 custody is the current blocker | **partial** — R383/R384 custody being stood up; graders must consume only custody files |
| B-MKT-15 | Never use sportsbook lines as stand-ins for Kalshi prices in economic tests | Nov 27 head-coach ban (R375–R381 style) | standing **process rule** (not a feature) |
| B-MKT-16 | Low-yardage floors and same-team stacks are overrated (Nov 26 KC@BUF 4-leg 10–20 yard receiving floors: raw joint 68.9% and lost). Shrink low floors and same-team target competition. | Nov 27 NEXT_FOCUS real-money miss audit; also model overconfidence at the top end | **untested** as a fitted shrink vs 2021+ Kalshi/NFL (audit just queued) |
| B-MKT-17 | Cheap low-chance NO longshot singles (~15–21¢) are terrible; real money goes to high-hit-chance alt-line parlays, plus smaller bankroll-building combos. Goal is to *win*, not random long shots. Still test both sides of every hypothesis. | Nov 23–26 standing orders (replaces the earlier P5 NO-singles track) | standing **ticket rule**; the underlying NO-rung *research* may continue on paper |
| B-MKT-18 | Polymarket wallet intelligence as a signal layer, Kalshi as the execution venue; short-duration “capital velocity” | USER_DIRECTIONS §C PMKB, Jul 2026; §E synthetic/paper only | **untested** in the master app |
| B-MKT-19 | Near-tip line movement and whether news arrives early enough to beat the line | Nov 25 NBA push; nba_microstructure lane | **untested** as a promoted edge |
| B-MKT-20 | Combos whose implied joint sits outside the Frechet bounds of the leg prices | NEXT_FOCUS item 6 (older) | **untested** / rare; still worth a scan |

## 1.8 Sport-specific markets & external data / Firecrawl sources

| ID | Idea (from Blaine) | When / source | Status |
|---|---|---|---|
| B-DAT-01 | Use Firecrawl generously (keep ≥15,000 credits reserved) for injury/lineup news, odds/props, historical trends, **podcasts and quirky edges**, betting/math/algorithm/backtesting publications, and betting psychology, all sports, NBA first. “get creative like maybe scraping podcasts.” | Nov 24–25, his words | **partial** — `fc_signals.db` + F1–F6 preregs exist; not promoted |
| B-DAT-02 | Historical trends that carried into modern games — *or the opposite* (“maybe its quite the opposite and thats interesting too”). Primary window last 3–5 seasons (~2021–22+); current season is the holdout. | Nov 24 | **partial** — historical_trends lane; few/no Kalshi promotions |
| B-DAT-03 | Bookmakers’ blind spots, how pricing evolved, why Pinnacle is sharp; original off-feed ideas | Nov 25 | **partial** — book_blindspots / offfeed_edges lanes |
| B-DAT-04 | Use RotoBot Pro sims/insights as a model input (not a copy-trade) | Nov 20 standing order | **partial** — access exists; not shown to add OOS Kalshi edge |
| B-DAT-05 | Track outside models (David Sasser, Sam the Model Man) vs lines; agreement ≠ independent confirmation | Oct 21 PRODUCT_BRIEF; USER_DIRECTIONS §E (Sam URL “not integrated” in the old app) | **partial** — collector is paper/NO-GO |
| B-DAT-06 | Weekly X/Twitter cheat-sheet monitoring (@TheProfessor305, @Bet_Labs, @kyle_borg, @nflsavantcom, “nfl cheat sheet”) | Oct 7 USER_DIRECTIONS §E | **untested** in the master app (old Mac automation existed, 0 reproduced) |
| B-DAT-07 | Build and calibrate **game-line** models (ML, alt spreads, alt totals, team totals, period lines) for NBA, NFL, NHL, CFB, NCAAB, and mix them with props when they grade as well or better. “you never do game lines for these…” | Nov 2 BLAINE.md (top priority then); Nov 22 FEATURE_UNIVERSE / sport coverage | **partial** — some game-line work; “our model has no NFL spreads/totals yet” was the Nov 22 gap; not a certified Kalshi mix |
| B-DAT-08 | Add college basketball (tempo/efficiency + sim, barttorvik / sports-reference / ESPN) and keep CFB; prep MLB before Opening Day | Nov 22 “ADD COLLEGE BASKETBALL”; Nov 22 sport coverage | **partial** — inventory/data started; not at NBA/NFL standard |
| B-DAT-09 | MLB when back: F5 vs full game, pitcher K/outs, hitter props, bullpen fatigue, park/weather, platoon, “Weird MLB Edge Surface” (DR_15), luck/regression detectors, March/April K-under seasonal regime (“Blinded by the Win”) | USER_DIRECTIONS §B/E; PRODUCT_BRIEF | **untested** in this app (season deferred; do not forget the file) |
| B-DAT-10 | Period markets (1Q/1H/F5 etc.) — Oct 30 asked for a 1Q prop model; Oct 21 philosophy includes period markets. Scaffolding exists; probabilities do not. | Oct 21–30; docs/PRODUCT_BRIEF period section | **partial** — quote scaffolding only; calibrated period model **untested** |
| B-DAT-11 | Live in-game decisions backed by PBP, who is on the floor, foul trouble, pace vs normal, lead size, in-game injury news | Oct 22 profile | **partial** — Games live UI exists; live model was ~8pp overconfident on Nov 2; not a certified live edge (current real-money rule is pregame-only) |
| B-DAT-12 | Read and test the papers already on his list (Moshrefi 2026 parlay markup; Hubáček 2019; Walsh & Joshi 2024; Simon 2025 autocorrelation; Krieger 2015 playoff positioning; Clegg & Cartlidge 2025 outlier prices; NHL Macdonald/Thomas, etc.) | USER_DIRECTIONS §B; Nov 22 H-LIT; Nov 24 literature_ideas | **partial** — literature lane + some H-LIT tests; many papers not yet turned into Kalshi-ask features |
| B-DAT-13 | nflverse / nflfastR / Next Gen Stats / FTN charting, NFL Savant, SumerSports, official injury reports; MoneyPuck for NHL; FanGraphs / Statcast for MLB | USER_DIRECTIONS §B (he authorized nflverse Oct 6) | **partial** — some feeds in; many charting features unused |
| B-DAT-14 | Form an *original* tested perspective good enough to “write a book or teach a class”; the model *is* that perspective. Playbook claims only enter the model after the OOS promotion gate. | Nov 24, his words | standing **science rule** (playbook_claims lane) |

## 1.9 Modeling science & ticket construction (still testable)

These are process/design ideas Blaine has repeated for years. They are not “factors,” but they gate whether any factor can be proven.

| ID | Idea | Status |
|---|---|---|
| B-SCI-01 | Probability first, then price. Edge = model_p − fair (no-vig) p at the *executable* Kalshi ask + fee. A likely winner is not automatically a bet. | standing rule; calibration still lags (90%+ labels ~80%) |
| B-SCI-02 | Walk-forward only; freeze before the game; negative-results database so we do not rediscover the same weak hypothesis (his Oct 7 words) | custody ledger is the current implementation; FEATURE_LOG is the null registry — **keep using both** |
| B-SCI-03 | Joint simulation for same-game legs; never multiply marginals. Two rankings: most likely to hit vs best value. | joint dependence still largely **unvalidated** for ticket pricing |
| B-SCI-04 | Alt every leg against the predictive distribution (no blanket “10–20% below the main line”). Softest 75%+ (80%+ preferred) calibrated Model % that also beats ask + fee. | standing ticket rule |
| B-SCI-05 | Stress-test (“really test your knowledge”): adversarial checks, holdout replication, leakage audits. Tests must apply to *this* season (3–5 season window, current season holdout). | standing science rule |
| B-SCI-06 | Continuous extrapolation: “think of 100 new ideas,” “when you think about stopping, add something new,” “noodle on creative and intuitive ideas,” “figure out how to create the best model.” | this file + IDEA_ENGINE + COACH_AS_BLAINE — **do not stop at Section 1** |

---

# Section 2 — Extrapolations & second-order combinations

Built directly on Blaine's ideas (travel, form, usage shocks, matchups, refs, weather, motivation, Kalshi lag/correlation). Each is a concrete, two-sided hypothesis. None of these are wired. Test only after custody forecasts exist, against real Kalshi asks.

| ID | Extrapolation | Parent ideas | Why it might be an edge (and the other side) |
|---|---|---|---|
| X-01 | Road-trip finale **and** an early/matinee tip (Black Friday, holiday early windows) | B-TRAV-01/02/05 | Compound circadian + fatigue may cut shooting/pace (unders, softer floors). Other side: more warm-up time / less nightlife, overs. |
| X-02 | Cross-country B2B or 3-in-4 **into altitude** (DEN/UTA) | B-TRAV-01/02/03 | Visiting shooting and late-game rates may collapse; home altitude teams may be over-faded if the market already pounds the under. |
| X-03 | West-to-east 3-in-4 into a national-TV early start | B-TRAV-01, B-PSY-02 | Fatigue + nerves + extra rest for the home team. Other side: prime-time adrenaline wakes them up. |
| X-04 | Teammate-out usage bump **×** a weak DVP / pace-up matchup | B-INJ-01, B-MAT-02 | Opportunity and efficiency rise together — Kalshi role-player rungs may lag the news *and* ignore the matchup. Other side: defense keys on the new usage leader. |
| X-05 | Teammate-out **×** late Kalshi news lag (limit-order the stale rung, don’t lift the ask) | B-INJ-01/04, B-MKT-01/03 | The structural edge may be *timing*, not a better mean. Adverse selection if the “stale” quote is stale because the player is also questionable. |
| X-06 | Backup goalie confirmed late **×** high-danger / high-pace opponent | B-INJ-02, B-MAT-02 | Saves/SOG/goals rungs may lag the confirmation. Other side: backups sometimes face a mid-game pull or a soft script. |
| X-07 | Foul-prone primary defender + high-whistle crew **×** a driver/iso scorer (and the usage bump if the star fouls out) | B-ENV-01, B-MAT-04, B-INJ-01 | FTA/points overs and teammate floors. Other side: the star himself sits with foul trouble (his points under, teammate over). |
| X-08 | Drop coverage vs a pull-up 3pt hunter, or switch-heavy defense vs an iso scorer | B-MAT-04/05 | Scheme mismatch the box-score DVP misses. Other side: the offense may abandon the action the market is pricing. |
| X-09 | NFL wind/precip **×** script: QB/WR long-yardage NO + RB carry/short-reception YES as a *joint*, vs Kalshi combo price | B-ENV-02, B-MKT-02, B-MAT-05 | Makers may still price the stack near-independent, or may over-haircut the obvious weather script. Forecast-vs-actual is a second split. |
| X-10 | TNF / short-week road team + weather + leftover Thursday injury report lag | B-TRAV-04, B-ENV-02, B-INJ-04 | Short-week fatigue and late inactives in a thin weekday book. Other side: short weeks are well-known and already in the close. |
| X-11 | Same-team target/touch competition on low receiving floors (the Nov 26 miss) **×** game script (trailing pass rate vs blowout sit) | B-MKT-16, B-FORM-03, blowout lesson of Oct 21 | Low floors fail from *zero-target games* and sit-downs, not from mean yards. Shrink the joint of same-team WR/TE floors, especially with a large spread. |
| X-12 | Blowout-risk-adjusted star floors: P(minutes cut \| spread, total, bench depth, coach pull habits) | Oct 21 blowout lesson; B-INJ-05; B-MAT-07 | Soft floors die in garbage time. Other side: NBA Cup / seeding nights (B-PSY-05) *keep starters in* even when the spread is large — the model should not cut minutes those nights. |
| X-13 | Early-clinch floors on B2B or load-managed stars: they post average Q1 production, then sit | B-FORM-08, B-TRAV-02, B-PSY-04 | 1Q/half clinch still holds when full-game floors are shaky. Other side: coaches rest them from the opening tip. |
| X-14 | Return-from-injury ramp **×** blowout risk (short leash + early sit) | B-FORM-09, blowout | Unders / no-high-rung on the returning star; overs on the placeholder who may also lose minutes if the returner lasts. |
| X-15 | Rising minutes/usage slope (last 5) **×** opponent allowing that stat, faded when the slope is a hot-streak mean-revert | B-FORM-01/02, B-MAT-02 | Form is either a real role change or noise. Split “role change confirmed by lineup/injury” vs “same role, hot shooting.” |
| X-16 | Rivalry / revenge / prime-time motivation **vs** load-management and travel (they can cancel) | B-PSY-01/02, B-TRAV-01 | Don’t add a motivation bump when the star is on a minutes cap or at the end of a trip. Test the *interaction*, not two main effects. |
| X-17 | Playoff-leverage or Cup-tiebreaker games: starters stay in, official vs recreational whistle, tighter late defense | B-PSY-03/05, B-ENV-01 | Favorite alt spreads / star minutes overs; totals either way (more minutes, but more half-court). |
| X-18 | NHL PP-unit ice-time share **×** penalty-prone referees **×** weak PK | B-ENV-01, B-MAT-04/09, B-INJ-01 | Points/SOG overs for PP1; unders if the market already bakes in the crew. |
| X-19 | Home last-change line matching **×** a confirmed backup goalie and a speed mismatch on one D-pair | B-MAT-04, B-INJ-02 | Targeted SOG/points on the exploited line. Small sample — shrink hard. |
| X-20 | Public/podcast/hype volume on a star over (Firecrawl F4) **×** a quietly fading usage slope or a minutes restriction | B-DAT-01, B-PSY-06, B-FORM-02, B-INJ-04 | Fade hyped overs when opportunity is actually down; the other side is that the touts have the news first. |
| X-21 | Kalshi YES/over premium on star props (H-LIT) **×** blowout favorites (public sides stacked) | B-MKT-07, B-PSY-06, blowout | NO/under or softer alt unders may be the value; test by sport × stat × band, and don’t revive 15–21¢ longshot *singles* as real-money bets. |
| X-22 | Overlapping-parlay construction that caps *shared script risk* (one blowout, one weather game, one goalie) rather than just shared players | B-MKT-10, Oct 21 blowout, B-ENV-02, B-INJ-02 | His Nov 2 insight, but with a risk budget on latent factors. Compare log-growth and P(at least one cashes) to one giant ticket at the same stake. |
| X-23 | Comeback-prone trailing team: QB/WR/pass-volume YES **and** favorite alt-spread NO (or underdog cover), jointly vs combo price | B-MAT-07, B-MKT-02, B-MAT-05 | Script correlation the product of legs misses. Other side: some “comeback teams” just get blown out and empty the bench. |
| X-24 | Height/frontcourt mismatch **×** opponent rim protector or starting C out → rebound floors | B-MAT-03, B-INJ-03 | Opportunity bump the market may reprice slowly. Other side: more 3s, longer rebounds to wings. |
| X-25 | Early-listing CLV **split by factor freshness**: travel/rest are known the day before (maybe no early edge); goalie/injury/lineup are not (maybe yes). | B-MKT-04, B-INJ-02/04, B-TRAV-01 | Early betting should be selective, which matches his “I only give you ideas but I shouldn’t influence you.” |
| X-26 | Maker/limit-order fill quality **in the injury-news hour** (T-90 to T-30) vs at first listing the night before | B-MKT-03/04/19 | Two different microstructure edges; don’t average them. |
| X-27 | Rookie or new-in-role player whose prior (college/last team) disagrees with a stale Kalshi rung built off a tiny sample | B-FORM-06, B-MKT-01 | Both directions: market too low on a real role, or too high on a debut hype. |
| X-28 | Coach pull / rotation habits in large leads, estimated per coach, not league-average garbage-time | FEATURE_UNIVERSE “coaching rotation habits”; Oct 21 blowout | A “blowout” under one coach is a rest night; under another, stars play 38 minutes. |
| X-29 | Off-court attention / rest-day news (births, funerals, trade rumors) scraped from beat podcasts vs same-day minutes and Kalshi lag | B-PSY-07, B-DAT-01 | Rare, messy, two-sided, but it is exactly the “factors not typically taken into account” list he asked Firecrawl to cover. |
| X-30 | Cross-sport ticket: uncorrelated clinch-early floors from NBA + NHL + NFL, vs Kalshi cross-category haircut (do makers overcharge the mix or price it as independent when travel/weather common factors still sneak in on slates like Thanksgiving / Black Friday?) | B-FORM-08, B-MKT-05/10, B-TRAV-05 | Haircut vs residual correlation is the question; Thanksgiving/Black Friday slates are the natural test. |

Keep adding X-31+ every wave (COACH_AS_BLAINE + IDEA_ENGINE). New extrapolations should cite a parent B-* idea so this file stays grounded in what Blaine actually asked for.

---

# Section 3 — Prioritized test order for Codex

Highest signal-to-effort first. **All economic tests use native Kalshi asks + fees, after the R383 sealed forecast-custody ledger is writing daily.** No sportsbook-proxy screens. Two-sided, preregistered, current-season holdout, game-clustered CIs, multiple-testing control. Promote only what replicates.

**Gate (do this first, already queued):** finish and *use* the custody ledger (R383/R384). Graders consume only those files. Until a slate has a committed pre-quote custody file, do not claim a new factor edge.

| Priority | Test first | IDs | Why this high |
|---|---|---|---|
| P0 | Custody ledger live on every slate (NBA/NHL first, then NFL/CFB) | B-MKT-14 | Without sealed pre-quote probs, nothing else can be proven. |
| P1 | Low receiving-floor / same-team stack shrink (the Nov 26 miss) on 2021+ and a forward Kalshi window | B-MKT-16, X-11, X-12 | Immediate real-money leak; data already in-house. |
| P2 | Recalibrate top-end confidence (90%+ labels vs realized ~80%) per sport × market, shrink toward Kalshi ask | B-MKT-09, B-SCI-01 | Parlay math is currently wrong even if means are close. |
| P3 | Confirmed NHL starting goalie / late backup **vs Kalshi SOG, saves, goals, points** and news-lag | B-INJ-02, X-06, B-INJ-04, B-MKT-01 | Binary, high-impact, often posted hours before thin books move. |
| P4 | Teammate-out / on-off usage redistribution (NBA first, then NFL targets and NHL TOI) vs Kalshi role-player rungs, including the lag window | B-INJ-01, B-FORM-04, X-04, X-05 | The #1 missing opportunity feature he has asked for since Nov 2 / Oct 21. |
| P5 | True travel / TZ / 3-in-4 / road-trip-length / altitude features (not a rest-day dummy) vs Kalshi player floors and totals | B-TRAV-01/02/03, X-01, X-02, X-03 | He named travel first on Nov 27; coarse rest already failed to beat the market. |
| P6 | Recent form + minutes/usage *slope*, split by confirmed role change vs same-role hot streak (two-sided, half-lives 2/4/8) | B-FORM-01/02, X-15 | He named “recent form” in the same breath as travel. |
| P7 | Defense-vs-position + pace mismatch, then one granular matchup family (start with NBA primary-defender / rim-protector on-off, or NFL WR vs CB / OL vs EDGE) | B-MAT-02/04, B-MAT-01, X-08, X-24 | Next layer after opportunity; keep samples shrunk. |
| P8 | Ref-crew tendencies (NBA FTA/fouls, NFL penalties, NHL PP) two-sided vs Kalshi; then the interaction with foul-prone matchups and PP units | B-ENV-01, X-07, X-18 | Named repeatedly; still untested vs Kalshi asks. |
| P9 | Combo-maker correlation: realized joint vs RFQ/fill by pair type (same-team targets, QB+WR, blowout NO-NO, weather script, goalie stacks, cross-game). Build “safer together” and overlapping tickets only from mispriced types. | B-MKT-02/05/10, X-09, X-22, X-23, X-30 | This is how parlays actually get an edge if singles are efficient. |
| P10 | Early-listing CLV split by information type (known-yesterday travel vs same-morning goalie/injury) + limit-order vs ask in the news hour | B-MKT-03/04, X-25, X-26 | Execution edge he already authorized; don’t smear all early bets together. |
| P11 | Weather *directional* + forecast-vs-actual, then the weather script joint (X-09 / X-10) | B-ENV-02, B-TRAV-04 | Coarse weather flags are not this test. |
| P12 | Blowout / coach-pull minutes model feeding every star floor, with a Cup/seeding/rivalry override | Oct 21 lesson, X-12, X-17, X-28, B-PSY-05 | We already lose legs this way; Cup weeks are the exception that proves the rule. |
| P13 | Early-clinch period probabilities for low floors on stable starters, including B2B load-management splits | B-FORM-08, X-13, B-DAT-10 | Helps both big parlays and bankroll-building tickets. |
| P14 | Motivation / leverage / rivalry / TV — *measured* (playoff leverage, Cup tiebreakers), never a flat “fired up” bump; always interacted with travel and minutes caps | B-PSY-02/03/04/05, X-16, X-17 | His human-factor taste, with his own “no proof, no bonus” constraint. |
| P15 | Minutes/TOI distributions, rookie/new-role priors, return-from-injury ramps | B-FORM-05/06/09, X-14, X-27 | Needed for tails and alt rungs. |
| P16 | Firecrawl podcast / beat-news / hype-volume / public-split tests (F1–F6) and off-court attention | B-DAT-01, B-PSY-06/07, X-20, X-29 | Credit-expensive; run inside the 15k floor; only after P0–P9 are in motion. |
| P17 | Game-line models mixed with props (NBA first, then NFL spreads/totals — the Nov 22 gap) and cross-market consistency | B-DAT-07, B-MAT-10 | Broad workstream; pick one market family per round. |
| P18 | Full joint sport simulator (once P4–P8 features actually exist to drive it) | B-MAT-09/11, B-SCI-03 | Don’t pour sim compute into the same weak box-score inputs. |
| P19 | Quirky venue/regime/historical-trend claims, Pinnacle/book-evolution ideas, period markets, MLB DR_15 shelf, live in-game (paper only while real bets stay pregame) | B-ENV-04/05, B-DAT-02/03/09/10/11 | Keep the lanes alive, but they do not jump the pregame-advantage queue. |
| P20 | Ticket-level: overlapping-parlay optimizer, selective rollover after a *proven* +EV source, cash-out vs hold | B-MKT-10/11/12, X-22 | Sizing and structure only unlock after a per-leg OOS edge exists. |

**After each test:** update the Status column in Section 1 or 2, add a one-line result (round, n, Kalshi-ask metric, promote or not) in FEATURE_LOG.md, and pull the next open P* or a new X-* extrapolation. The backlog is never finished — that is the point of “think of 100 things” and “extrapolate on that.”

### Round 438 P5 status — partial, tested-null

The back-to-back prior-venue-distance interaction did not improve NBA player points floors in the exposed 2024–25/2025–26 replay; the five-game winner ask slice cannot establish economics. P5 travel/TZ/altitude remains **partial**, not wired or fully tested. [Round 438 report](round_438/REPORT.md).

### Round 449 backlog P5 / X-02 — partial, tested-null

Compressed visitor schedule into DEN/UTA did not pass either exposed player scoring-floor predictive gate. One matched native winner-price game is insufficient for economic inference. 2022–23 training history is truncated, appearance is conditioned on participation, and independently custodied native prop asks are unavailable. P5/X-02 remain partial, not wired; true travel, acclimatization and forward price/settlement evidence remain open. [Report](round_449/REPORT.md).

### Round 450 backlog update — P17: partial, volatility tested-null

P17/B-DAT-07: a prior-five recorded game-total volatility feature did not improve the synthetic alternate-total forecast across exposed chronological 2024–25 and 2025–26 evaluations; the separate winner-ask screen had only 17 games and no authenticated fills. No model or builder promotion; broader game-line and cross-market work remains open. [Report](round_450/REPORT.md).

### Round 451 P8 status — partial, fixed crew asymmetry tested-null

Referee prior home-minus-away FTA differential added to an NBA prior-margin winner forecast gave pooled exposed baseline-minus-challenger log loss +.0000045 [−.0000258,+.0000347] over 2,266 games; local BY q=1. A separate 17-game saved-price screen cannot establish execution or a market edge. P8 remains partial: retrospective assignment timing is not certified, the specification is NOT_GO, and a separately preregistered forward native-price test is required. See [round 451](round_451/REPORT.md).

### Round 452 — P7 opponent blocking, partial / fixed specification tested-null

P7/B-MAT-02 NHL opponent prior block counts did not improve the team-SOG model across both exposed validation seasons. No identical native team-shot price, prequote independently custodied forecast or fill was available; no economic edge or promotion. The broader matchup and confirmed-lineup work remains open. [Report](round_452/REPORT.md).

### Round 453 — P4 prior missing-shot volume, partial / predictive lead

P4/B-INJ-01: prior missing-shot volume improved a simple NBA winner baseline across both exposed chronological evaluation seasons (pooled gain +.001605, date CI [+.001086,+.002133], local BY q=.000275). It is not a confirmed target-game absence; the market beat the challenger on 26 exposed matched games and the six-date economic sample failed its gate. No feature or rule promoted. P4 remains **partial** pending prequote custody, verified contemporaneous availability and an independent native-price forward test. [Report](round_453/REPORT.md).

### Round 454 P12 status — partial, bench-share historical lead

A ten-game scoring share of minutes-ranked non-top-five players added +.000566 [+.000376,+.000753] pooled log-loss improvement to a simple NBA winner baseline in two previously exposed seasons; a 26-game saved-price match favored the market and cannot establish execution. P12 remains partial and not wired; this is a bench proxy, not verified coach-pull behavior, and needs independent prospective native-price testing. [Report](round_454/REPORT.md).

### Round 455 — P7 / second-chance matchup: partial, fixed specification NOT_GO

Prior-ten player-box offensive rebound share × opponent conceded share failed the two-season replication gate for NBA winner prediction (2,143 exposed evaluation games); a separate 26-game saved native winner-price screen was underpowered and execution-unauthenticated. P7 remains **partial**, not wired; no independent forward edge. [Report](round_455/REPORT.md).

### Round 456 — P5 compressed road exposure: partial, fixed specification tested-null

Previously exposed 2024–26 NBA winner development replay, 2,143 games: pooled log-loss gain −.000015 [−.000419,+.000397], local BY q=1, with opposite signs across seasons. Nineteen saved native-price games cannot establish execution or economics. Feature counts prior road games; no actual distance, time zones, altitude, player-floor test or prospective validation. P5 remains partial, not wired. [Report](round_456/REPORT.md).

### Round 457 — P17 scoring mismatch interaction: partial, fixed specification NOT_GO

An opposing scoring-for/allowed interaction did not pass the fixed two-season predictive gate for NBA synthetic total tails (2,143 previously exposed evaluation games; pooled gain +.000077, date CI [−.000040,+.000197]). Its separate 26-game saved winner-price screen is not a total-market test and cannot establish execution. P17 remains partial, not wired; independent prequote custody and exact-rung native total economics remain open. [Report](round_457/REPORT.md).

### Round 458 — P8 team-form-adjusted crew residual: partial, fixed specification tested-null

Previously exposed 2024–26 NBA winner development replay, 2,257 games: pooled baseline-minus-challenger log loss −.000023 [−.000047,+.000002], local BY q=.368; both seasonal point gains negative. A two-sided saved native winner-price screen covered only 17 games / six dates and cannot establish executable economics. P8 remains partial, not wired; assignment publication, independent forecast custody and matched executable asks remain open. [Report](round_458/REPORT.md).

### Round 459 — P4 prior missing-shot concentration: partial, fixed specification NOT_GO

Largest previously absent shooter's share added to aggregate missing volume and form gave pooled exposed 2024–26 NBA winner log-loss gain +.000076 [+.000009,+.000142], but BY q=.1485 failed the registered gate. Twenty-six saved-price games across six dates do not establish executable economics. P4 remains partial, not wired; current confirmed injuries and independently timed player/game prices remain untested. [Report](round_459/REPORT.md).

### Round 461 — P12 prior blowout rotation concentration: partial, tested-null

Prior blowout top-five full-game minute concentration did not pass its preregistered NBA winner predictive gate on exposed 2024–26 development seasons: 1,758 games, pooled log-loss gain +.000044 [−.000036,+.000124], local BY q=1. The 25-game saved native winner-ask diagnostic lacks authenticated execution. P12 remains partial and not wired; actual late substitutions, coach identity and independently timed player-prop economics remain open. [Report](round_461/REPORT.md).

### Round 462 P17 — partial, venue-form specification tested-null

P17 NBA winner: adding prior same-venue margin residual to overall recent form did not replicate across exposed 2024–25 and 2025–26 seasons; pooled gain −.000093 [−.001415,+.001254], local BY q=1, 2,108 games. A 26-game saved native-price diagnostic is underpowered with unauthenticated execution and cannot establish economic edge. No model promoted; P17 remains partial. [Report](round_462/REPORT.md).

- **R463 status update — P4 / B-INJ-01: partial, one added creator-assist specification tested-null.** It did not improve the prior missing-shot-volume control on exposed 2024–26 NBA 10+/20+ points; independently confirmed absences, player-side native ask/depth and a fresh forward cohort remain open. [Report](round_463/REPORT.md).

### P9 — round 464: partial, exposed pair diagnostic; no maker-price test

Different-player NBA high-price NO pair replay: 83/116 pairs jointly won; observed joint minus ask product +2.62 pp, descriptive date CI [−2.48,+7.58 pp]. The residual mixes marginal error and dependence; no split reached ten dates, 1¢ per leg removes the validation proxy gain, and saved asks are not combo fills. P9 remains **partial / NEEDS_FORWARD_DATA**; no correlation or pricing rule promoted. See `round_464/REPORT.md`.

### P7 status update — round 465

**Partial; this assisted-field-goal offense × opponent allowance winner interaction tested-null on exposed chronological 2024–26 replay.** This is not tracking or a defender-specific matchup. The 26-game, six-date saved-price diagnostic is unauthenticated and below the economic gate; native independently custodied player-price tests remain open. [Report](round_465/REPORT.md).

### Round 466 P5 status — partial, workload × travel specification NOT_GO

Prior-game top-five minute concentration × back-to-back venue distance did not improve a controlled NBA winner baseline in exposed 2024–26 replay (1,982 games, pooled loss gain −.00000451 [−.00001431,+.00000489], local BY q=1). Only four matched saved-price games prevent economic inference; SAN/SAS venue codes excluded 325 games. No independent native-price edge or model change; broader travel/TZ/altitude and authenticated availability remain open. [Report](round_466/REPORT.md).

### Round 467 — P12 prior blowout rotation × next-day schedule: partial, tested-null

The fixed next-day interaction failed its preregistered NBA winner predictive gate on 2,143 previously exposed 2024–26 games: pooled baseline-minus-challenger LL +.00000085 [−.00000071,+.00000237], local BY q=1; only one unauthenticated saved winner-price match. P12 remains partial and not wired. Actual substitutions, coach identity and independently timed player-floor economics remain open. [Report](round_467/REPORT.md).

### Round 470 — P4 persistent prior absence, partial developmental lead

Previously exposed 2024–26 NBA winner replay: prior-two-game missing FGA share improved an R453-style one-game missing-share baseline by pooled LL +.000887 [+.000542,+.001230], local BY q=.000275, with positive gains in both seasons. The 26-game / six-date saved native-price screen was fee-negative on both sides and cannot establish execution. This proxy is neither target-game confirmed injury nor player redistribution; no model or ticket rule promoted. P4 remains partial pending independent, timestamped availability and native-price forward evaluation. [Report](round_470/REPORT.md).

### Round 471 — P5 compressed schedule × eastward venue shift: partial, tested-null

Exposed 2024–26 NBA winner replay, n=1,982: pooled baseline-minus-challenger LL −.0000215 [−.0001364,+.0000938], local BY q=1; seasonal gains had opposite signs. Two saved-price games cannot establish execution or economics. P5 remains partial and not wired; actual travel, clock offsets, pregame player floors and independent native-price evidence remain open. [Report](round_471/REPORT.md).

### Round 472 — P17 scoring dispersion matchup: partial, tested-null

P17/B-DAT-07: adding prior offensive and opposing defensive points variability to a synthetic NBA total model did not pass either exposed 2024–26 tail gate (n=2,143, both pooled date CIs cross zero, local BY q=1). No authenticated same-rung native quote or economics; broader P17 remains partial and unwired. [Report](round_472/REPORT.md).

### Round 473 — P12 reserve scoring in prior blowouts: partial, tested-null

Prior full-game minutes-ranked reserve points share × final blowout indicator failed the NBA winner predictive gate on 2,143 exposed 2024–26 games: gain −.0000101 [−.0000582,+.0000374], local BY q=1. Nine unauthenticated saved-price games cannot establish economics. P12 remains partial and unwired; actual substitutions, coach identity, player-floor markets and independently timed native prices remain open. [Report](round_473/REPORT.md).

### Round 474 P4 — partial; interaction tested-null

Prior-two-game missing shooting-volume share × earlier team shooting concentration failed the two-season and local BY gates in an exposed 2024–26 NBA winner replay (n=2,143; pooled gain +.000000030, BY q=.11494). Twenty-six saved-price games across six dates lack authenticated execution; no rule promoted. This is prior-absence history, not confirmed current injury or player redistribution. P4 remains partial. [Report](round_474/REPORT.md).

### Round 475 P5 — partial; cumulative travel interaction tested-null

Compressed-schedule × prior-three-venue cumulative great-circle distance did not pass the two-season predictive gate (exposed NBA winner n=1,825, pooled gain −.000085, BY q=1). Thirteen saved-price games over five dates lack verified execution and do not establish economics. This is a venue proxy, not actual flight history, tip-time acclimatization or a player-floor test. P5 remains partial; no promotion. [Report](round_475/REPORT.md).

### Round 476 — P12 player blowout sensitivity: partial, tested-null

Prior player minutes sensitivity to final-margin blowouts × prior team blowout frequency failed the prespecified 10+ points predictive gate on 24,143 exposed 2024–26 player appearances: gain +0.000023 [-0.000005, +0.000051] date CI. Conditional-on-playing; no native player asks, custody or settlement. P12 remains partial and unwired. [Report](round_476/REPORT.md).

### Round 477 — P17 turnover pressure × total: partial, interaction tested-null

Fixed prior-ten team turnovers × opposing steals interaction failed both synthetic NBA total gates in exposed 2024–26 replay (2,143 games, seasonal gains reversed, both pooled date CIs cross zero, BY q=1). No authenticated exact-contract Kalshi prices or prequote-custodied forecasts; economic evaluation remains open. P17 remains partial and unwired. [Report](round_477/REPORT.md).

- **R478 P7 status: partial / tested-null for this rebounding interaction.** Exposed NBA winner replay failed fixed seasonal replication; saved-price diagnostic underpowered and unauthenticated. Defender-specific matchup and native-ask prospective validation remain open. [Report](round_478/REPORT.md).

- **R479 P7 status: partial / tested-null for the FGA × opponent blocks interaction.** NBA home-winner predictive replay failed the fixed replication gate; 26 unauthenticated saved-price games are an underpowered diagnostic. Genuine rim-protector matchup and prospective native-ask validation remain open. [Report](round_479/REPORT.md).


### Round 480 — P12 bench concentration interaction: developmental lead

P12 remains **partial, not wired**: a previous-ten bench-scoring share × top-five minutes concentration proxy gave pooled exposed baseline-minus-challenger LL +0.000443 [+0.000256,+0.000633], positive in both seasons, local BY q=0.00042. This is not direct coach-pull behavior; the 26-game saved-price replay lacks authenticated execution and custody. Fresh preregistered native-price replication remains necessary. [Round 480](round_480/REPORT.md).


### NBA/NHL game-line backfill — new leads (2026-11-28)

- Freeze a price-free score distribution and injury/goalie receipt before T−3h and T−60, then compare forecast updates and fixed native asks in a later untouched cohort; cluster by night and test whether late information improves Brier and fee-adjusted ROI.
- Preserve timestamped sportsbook main-total and team-total identifiers alongside every Kalshi rung, including full rules and depth, then test whether distance from the authenticated main line predicts residual calibration error after a discovery-only market blend.
- Preregister one outcome-blind NBA ≥95% game-line contract per game and side, then compare hit rate with model and ask in a fresh cohort; separately test extreme YES and NO tails with night clustering, rounded fees, 1¢ slippage and family correction.

### Round 481 — P5 road return × opponent back-to-back: partial, interaction tested-null

A first recorded home game after three recorded away games × opponent's previous-day game failed its prespecified predictive gate on 2,143 exposed 2024–26 NBA games: pooled log-loss gain +.00000044 [−.00000082,+.00000165], local BY q=1. Three saved-price games cannot establish an executable edge. P5 remains partial, not wired; complete schedules, actual travel and independently timed player/contract prices remain open. [Round 481](round_481/REPORT.md).

### Round 482 — P4 missing-shot volume × reserve scoring: partial

Exposed NBA winner replay n=2,143: pooled gain +0.000087, local BY q=0.00042; historical proxy only, 26 unverified price pairs across six dates fail economics. P4 remains partial and not wired; verified availability, genuine player redistribution and independent native-ask evaluation remain open. [Round 482](round_482/REPORT.md).

### Round 483 P12 — partial, developmental team-minutes lead
Prior recorded close-minus-lopsided Q4 starter minutes improved a simple team starter-workload forecast in the pooled exposed 2024–26 replay (3,426 team-games, gain +.003464, date CI [+.001454,+.005482], local BY q=.00495); later season interval crosses zero and the challenger overpredicts by 11.22 points. The initial all-fields-present protocol was untestable; a separate preregistered state-missingness follow-up was scored. Source Q4 definitions, player mapping, prequote availability and native contract economics remain open. No model promotion. [Round 483](round_483/REPORT.md).


### Model continuous round 6 — CBB neutral-site relative travel

- OPEN: Campus-to-venue distance difference may improve or worsen CBB winner calibration, including when both teams travel to a neutral venue. Test both directions with independently timestamped venue and campus coordinates, prequote-custodied forecasts, native asks and settlement under the fixed protocol in `research/model_continuous/round_6/PREREG.md`. No predictive or market result yet.
### Round 484 backlog update — P17: partial, matchup tested-null

P17/B-DAT-07: NBA winner three-point reliance × opponent prior offensive-rebound allowance tested on exposed 2024–26 chronology; the pooled gain's date CI crosses zero, local BY q=1. Six dates of unauthenticated native saved-price diagnostics are inadequate for an economic claim. This particular interaction is tested-null / not wired; the broader game-line workstream remains partial. [Report](round_484/REPORT.md).

### Model continuous round 7 — shared receiver-route overlap

- OPEN: The share of prior pass plays on which two same-team receivers both ran routes may improve or worsen their joint low-yardage floor forecast. Obtain complete play-level routes and authenticated pregame availability, custody forecasts before native prices, and test both directions on fresh settled games under unchanged gates; no prediction or market result exists. See `research/model_continuous/round_7/PREREG.md`.
### Round 485 P8 — partial, fixed whistle × shooting-style interaction NOT_GO

On 2,266 exposed 2024–26 NBA games, the prior crew total-FTA tendency × relative three-point reliance interaction worsened both seasonal winner forecasts; pooled baseline-minus-challenger log loss −.000000155 [−.000000324,+.000000014], local BY q=.3946. A 17-game/six-date saved native winner-ask diagnostic lacks authenticated forecast/quote custody, depth and settlement. No feature promoted. P8 remains partial pending independently timestamped crew assignments and priced forward tests. [Report](round_485/REPORT.md).

### Model continuous round 9 — directional wind and quarterback depth

- OPEN: Forecast crosswind relative to verified field orientation, interacted with the QB's prior air yards per attempt, may improve or worsen NFL passing-yard probability estimates. Do not infer field-level wind from city weather or average direction angles arithmetically; authenticate forecast and prequote custody. Test both signs against native Kalshi asks under the gates in `research/model_continuous/round_9/PREREG.md`; no predictive or market test has run.

- **P5 / B-TRAV-03 status, R486: partial; this exact prior-altitude-exposure interaction tested-null on exposed historical winner outcomes.** It had only 23 evaluation interaction games, one training season and zero qualifying native-price matches. Real travel, player floors, quote custody and fresh forward economics remain open; no production change. [Report](round_486/REPORT.md).


### Model continuous round 10 — concentration of rest-managed missing shot volume

- OPEN: At fixed aggregate absent shot share and count, concentration among officially rest-managed high-usage teammates may improve or worsen remaining-player points forecasts. Unlike R474’s team-winner historical absence proxy, this requires verified target-game official reasons and exact player contracts. Seal forecasts before native asks and test both signs on fresh settled games under `research/model_continuous/round_10/PREREG.md`; no predictive or market result exists.

### Model continuous round 11 — unavailable-center defensive rebound-chance exposure

- OPEN: The share of opponents' prior live defensive rebound chances with at least one now-unavailable center on court may improve or worsen an opposing starting center's rebound forecast. Verify complete substitutions, prior play receipt times, actual prequote status and lineup, exact native asks and settlement, and test both signs on a fresh sealed cohort under `research/model_continuous/round_11/PREREG.md`; no predictive or market test exists.

- **P12 rotation response × team strength, R487 status: partial; this exact historical winner interaction tested-null.** The source's Q4 semantics and live availability remain unverified; player-specific floors and prospective native-ask economics remain open. No production change. [Report](round_487/REPORT.md).

- **R488 P4 / B-INJ-01: partial developmental lead.** Three-game missing-volume persistence adds signal to the existing one/two-game historical baseline in an exposed replay; forecast custody, target-day status, native depth and forward economics remain unverified. No production rule promoted. [Report](round_488/REPORT.md).


### Model continuous round 12 — goalie rebound tendency × skater rebound-shot share

- OPEN: A confirmed goalie’s prior live-rebound allowance interacted with an opposing skater’s prior rebound-shot share may change the skater’s SOG forecast in either direction beyond an additive baseline. Authenticate prior shot sequences and prequote starter status, seal the forecast and cohort, and test both native sides against Kalshi asks under unchanged gates. No feature or market result exists. See `research/model_continuous/round_12/COACH_AS_BLAINE.md`.


### Round 489 P17 — partial, total-skew specification tested-null

Prior eligible-game total skew worsened both exposed 2024–26 alternate-total forecasts (n=1,828; pooled paired gain −.000763 [−.001619,+.000045] date CI); two-sided winner-price diagnostic is not a total-market test. Exact-contract native economics remain open; no promotion. P17 remains partial, not solved. [Report](round_489/REPORT.md).

### Model continuous round 13 — transition workload and matchup

- OPEN: A player's prior-game defensive transition-possession share interacted with the target opponent's prior transition frequency may improve or worsen player-points forecasts beyond additive inputs and back-to-back status. Reconstruct and validate complete lineups and transition possessions; authenticate prequote inputs and seal a fixed model and cohort before a two-sided comparison to native Kalshi asks under unchanged gates. No real-game feature or predictive test exists. [Protocol](../model_continuous/round_13/PREREG.md).

### Round 490 — P12 minutes-volatility interaction: partial, tested-null

Player prior-minute volatility and its interaction with team blowout frequency failed both scoring-floor replication gates in exposed 2024–25/2025–26 games (40,625 conditional appearances). A distinct 26-game winner-price diagnostic is unverified and does not price player floors. P12 remains partial, not wired: coach-specific substitutions, prospective participation, native player asks and fresh forward economics remain open. [Report](round_490/REPORT.md).

### Round 491 P5 — partial; directional back-to-back floor feature tested-null

Eastward and westward venue-offset shifts conditional on consecutive game days failed the prespecified NBA 10+ and 20+ scoring-floor predictive gates against a baseline controlling for distance in exposed 2024–26 data (40,582 appearances, pooled baseline-minus-challenger LL −.000147 / −.000059; local BY q=.245/.299). Zero qualifying winner-price matches; no exact native player-price economics. Incomplete training schedule, participation conditioning and proxy offsets limit interpretation. P5 remains partial and not wired; actual travel and independent exact-contract forward evidence remain open. [Round 491](round_491/REPORT.md).


### Model continuous round 14 — player role concentration × compressed schedule

- OPEN: Prior player target or carry concentration interacted with recent short-rest exposure may change later rushing or receiving yards in either direction beyond additive role and calendar rest. Authenticate prior-game participation and receipt times, target-game role and availability, seal the model and cohort before scoring, and compare exact native asks and final settlement under unchanged gates. This is not measured fatigue and no feature or market test has run. [Research sketch](../model_continuous/round_14/PREREG.md).

### Model continuous round 15 — CFB rivalry × conditional playoff leverage

- BLOCKED: The pregame difference in home and away teams' playoff leverage may interact with an independently designated rivalry in either direction, beyond the main effects. The [Gridpex what-if simulator](https://gridpex.com/playoff/what-if) is a potential future source, but historical vintages, both-team values, receipt times, official rivalry custody and a sealed sized-ask cohort remain unverified. No predictive or market test has run. [Protocol](../model_continuous/round_15/PREREG.md).


### Round 492 — P17 team free-throw/foul matchup

**Partial / fixed developmental specification NOT_GO:** prior-team free-throw attempts per field-goal attempt times opponent personal fouls per opposing attempt did not meet its two-season or pooled-CI replay gates. The local ridge penalty acts on an unstandardized interaction; this is not a blanket null for every foul matchup. Native-ask custody and a fresh independent forward economic test remain open; nothing promoted. [Report](round_492/REPORT.md).

- **R493 B-MAT-01/02/04, three-point attempt share × opponent share allowed:** developmental historical winner replay **tested-null for this fixed interaction**, predictive gate NOT_GO; native Kalshi economic evaluation remains **untested** because the saved-price diagnostic lacks custody, depth and verified settlement. No promotion. [Report](round_493/REPORT.md); prereg `63a7e7c29`.

### Round 494 P4 / B-INJ-01 — missing-shot concentration

**Partial / fixed developmental specification NOT_GO:** prior one-game absent shot concentration conditional on one- and two-game missing shares failed the pooled CI and local BY gates on exposed 2024–26 winner outcomes. Target-day verified availability, player-prop economics, independent exact native asks/depth and fresh forward test remain open. No promotion. [Round 494](round_494/REPORT.md).

### Round 495 — P5 travel × three-point volume: partial, fixed interaction tested-null

Changed-venue road back-to-back × prior player three-point attempt volume failed the 2+ made-threes predictive gate on 40,582 exposed 2024–26 appearances: pooled log-loss gain −.000008 [−.000042,+.000026], local BY q=1. P5 remains partial: venue sequence is not verified travel, DNPs are excluded, and independent exact-player native-ask economics are unavailable. [Report](round_495/REPORT.md).


### R496 P7 / B-MAT-02 — partial; player offensive-rebound × opposing defensive-glass interaction tested-null

The preregistered conditional 5+ rebound floor interaction worsened both exposed historical evaluation seasons; pooled baseline-minus-challenger log-loss gain −0.000000892 [−0.000001132, −0.000000653] date CI. This is distinct from R469’s game-total endpoint but shares its family and data; no native ask comparison, fresh confirmation or promotion. The unscaled interaction and fixed ridge penalty strongly shrink the fitted coefficient, limiting generalization to richer specifications. [Report](round_496/REPORT.md).

### Round 497 — P12 / B-FORM-05: partial, this fixed specification tested-null

Player-specific close-minus-blowout prior minutes plus team blowout interaction failed both 10+ and 20+ scoring-floor developmental gates on exposed 2024–26: pooled gains −.000148 and +.000074 with date intervals crossing zero. A 25-game saved winner-price diagnostic is a different, unauthenticated market and cannot establish a player-prop edge. P12 remains **partial** and unwired; actual substitutions, verified pregame state/availability and independently priced player-floor tests remain open. [Report](round_497/REPORT.md).


### Model continuous round 21 — quarterback overtime dropbacks × recovery

- BLOCKED: A QB’s previous-game overtime dropback count interacting with recovery time might change next-game passing-yards predictions in either direction beyond additive workload, recovery and the existing team overtime flag. Authenticate complete prior plays and forecast/quote custody; fit and seal the fixed candidate on earlier seasons and compare exact-side native asks and settlement on a fresh cohort under `research/model_continuous/round_21/PREREG.md`. No feature, predictive or market test was run.

### Round 498 — P17 pace-disagreement total tails: partial, tested-null

P17 / B-DAT-07 remains partial: prior-ten estimated possession-rate disagreement failed both preregistered exposed 2024–26 synthetic total-tail gates. A separate 26-game winner-ask diagnostic lacks authenticated depth, fills and settlement, and does not price the total contracts. No model or builder rule promoted. [Report](round_498/REPORT.md).

### R499 P8 update
**Partial, fixed interaction tested-null:** prior crew home-away FTA imbalance × team foul-drawing difference did not improve the prespecified exposed winner replay (2,266 games, pooled LL gain +0.000000005, 95% date CI [−0.000000057,+0.000000067]; q=1). Published-assignment custody and independent native-price test remain open. [Report](round_499/REPORT.md).


### Model continuous round 23 — game and team goal-total disagreement

- OPEN: The discrepancy between a synchronized game over-5.5 ask and a team-goal-total ladder may predict clustering of that team’s player-points NO errors beyond both individual prices. Both signs are possible, and settlement-rule mismatch or efficient prices could erase the signal. Later verify common timestamps and rules, then compare a fixed interaction to an additive baseline on held-out settled native player asks with game/night clustering and unchanged gates. No test has run; this is not a preregistered capture. See `research/model_continuous/round_23/COACH_AS_BLAINE.md`.

### R501 P4 — partial; historical creator-vacancy 5+ assist lead

Previous-game nonappearance of the prior-nine-game leading teammate creator entered an NBA 3+/5+ assist-floor model conditional on appearing. On exposed 2024–26 history, 3+ failed; 5+ passed the local developmental gate with pooled baseline-minus-challenger LL +.00001644 [+.00000476,+.00002826], BY q=.05458, n=31,061. This is not a target-day confirmed absence, independent OOS test, or native-priced edge. P4 remains **partial / unwired** pending timestamped availability and exact-contract independent forward economics. [Report](round_501/REPORT.md).

### Round 502 backlog update — P5 / B-TRAV-02: partial, fixed interaction tested-null

Recorded 3-in-4 congestion × prior player minutes failed the fixed 5+ rebound predictive gate in exposed 2024–26 seasons. This is not actual travel or a native Kalshi economic test; P5 remains partial and unwired. [Report](round_502/REPORT.md).

### Round 503 P12 — partial, fixed prior blowout-rest interaction NOT_GO

Prior ≥20-point win × player's preceding minutes reduction did not pass either 10+/20+ points predictive gate on exposed 2024–26 appearances (n=34,617); 20+ local BY q=.1192. Six saved unrelated winner-price games cannot establish economics. Actual substitutions, verified health, independent prequote forecasts and exact native player prices remain open; P12 stays partial, no promotion. [Report](round_503/REPORT.md).

### Model continuous round 24 — cross-sport optimizer displacement

- OPEN: A probability adjustment for one sport may change selection and calibration of another sport through competition for shared targets and game exclusivity; direction is unknown. Later compare fixed switch-on/off replays on untouched frozen pools, quantify per-day displaced sport and market selection and paired probability scores, and check whether the pattern survives game/date clustering. The exposed round 24 replay is motivation only, not a held-out result; no production policy follows. See `research/model_continuous/round_24/COACH_AS_BLAINE.md`.

### R504 P7 — partial, developmental player rebound lead

Prior player 3PA share × opponent missed-three volume improved this fixed conditional 5+ rebound model on two exposed 2024–26 seasons. This is not independent OOS or an executable edge. Validate timing, participation and exact asks on a separately frozen forward cohort before any promotion. [Report](round_504/REPORT.md).

### R505 P17 — recent-margin volatility × strength, fixed winner interaction NOT_GO

On exposed 2024–26 games (n=2,143), the fixed interaction failed its developmental gate: pooled log-loss gain +.0000156, 95% date CI [−.0000191,+.0000489], local BY q=.8176. The 26-game saved native winner-price diagnostic does not condition on the interaction and lacks authenticated quote/settlement custody. P17 remains partial and unwired; no model or ticket change. [Report](round_505/REPORT.md).

### Model continuous round 25 — marginal disagreement and joint dependence

- OPEN: Same-player opposite-direction joint dependence may vary with signed model-versus-market marginal disagreement after controlling for marginals and stat pair; either direction is possible. In an untouched settled cohort fit a fixed interaction on earlier data and compare held-out joint proper scores, with player/game/date dependence and repeated rungs; report real individual asks and require actual joint quotes plus fees for economics. No interaction or edge was tested. See `research/model_continuous/round_25/COACH_AS_BLAINE.md`.

### Round 506 — P4 rebound-leader vacancy: partial, developmental lead

The share of prior team rebounds from the leading teammate missing the immediately previous game gave a tiny positive predictive gain for teammates' 5+ rebounds on exposed 2024–26 appearances. This is not confirmed target-game absence or a priced forward edge; both native YES/NO economic tests remain unrun. P4 remains partial, not wired. [Report](round_506/REPORT.md).

- **P8 status update — partial / fixed specification tested-null (R507):** prior crew free-throw tendency × player prior foul-drawing did not improve 10+ or 20+ points by its prespecified gate in the exposed 2024–26 chronological replay; independently timed crew announcements and exact native-price economics remain untested. No promotion. [Report](round_507/REPORT.md).
- **X-R507-01 (new, OPEN):** Referee foul-asymmetry × player foul propensity × verified defender assignment could change whether a scorer reaches a floor through free throws or instead loses minutes to foul trouble. Parents B-ENV-01 and B-MAT-04. Under a separate prospective prereg, freeze both directions and a strong main-effects model, timestamp crew and defender announcements before native asks, and evaluate DNP-aware settlements with game/date clustering and multiplicity. Untested; distinct from R507's total-whistle proxy.


### Model continuous round 27 — component and aggregate-stat logical constraints

- OPEN: Same-game component and aggregate contracts can make some opposite-side combinations impossible when their verified settlement thresholds nest. Verify rules and voids, then compare a fixed constraint-aware joint forecast with an unconstrained baseline on untouched settled pairs; actual joint quotes and fees are needed for economics. No model or edge has been tested. See `research/model_continuous/round_27/COACH_AS_BLAINE.md`.

### Round 509 P4 status — partial, defensive-vacancy developmental lead

Prior-game missing block share improved an NBA winner baseline controlling missing shot share and margin on exposed 2024–26 seasons (2,143 games; pooled LL gain +.000990, date CI [+.000445,+.001530], local BY q=.003575). A same-market saved-price screen had 26 games and six dates, failed its economic gate, and lacks authenticated timing/depth/settlement. This is not confirmed target-day injury or an executable edge. P4 remains **partial**, not promoted; independent forward native-price testing remains open. [Report](round_509/REPORT.md).

### Round 510 P5 / B-TRAV-01 — partial, tested-null

Late consecutive road game × eastward previous-venue standard-time-zone shift failed both exposed 10+/20+ NBA points-floor predictive gates. The distinct winner-price screen matched only one unauthenticated game; no inference or promotion. P5 remains partial: actual itinerary, timezone/tip-time, independent native player prices and forward evidence remain open. [Round 510](round_510/REPORT.md).

### Round 511 P12 status — partial, historical lead unpriced

Recent team top-five minute share in lopsided versus other games improved winner-model LL by .00008331 [+.00003428,+.00013302] in exposed 2024–26 games, but only 21 copied-price games / five dates matched and the fixed economic gate failed. This is a final-margin rotation proxy, not observed coach-pull behavior; no independent forward evidence or promotion. [Report](round_511/REPORT.md).

### Nightly deep 2026-11-29 — quote freshness × itinerary evidence

OPEN lead: test whether a **known road-trip-final early tip** changes NBA total-price calibration specifically when the last valid Kalshi quote is old relative to the scheduled start; price freshness can interact with travel/circadian information even when either factor alone is priced in. Test both signs, fix quote-age bins and the interaction family before inspection, and compare with a baseline already controlling for trip status, early local tip, and quote age. Require independent prequote itinerary/venue receipts and actual exact-side asks; use game/date clustering and multiplicity correction. Do not treat quote age alone as evidence of mispricing. The parent X-01 forward experiment and its present custody gap are documented in `research/nightly_deep_2026-11-29/EXPERIMENT_PREREG.md` and `experiment_coverage.json`; this freshness interaction is a separate future hypothesis, not included in that two-endpoint test.

### Round 512 — P17 recent wins beyond point margin: partial, developmental lead

P17/B-DAT-07: recent win fraction beyond recent average point margin improved a fixed model on exposed chronological 2024–26 NBA games, pooled gain +.001500 [+.000500, +.002468] date CI, local BY q=.0162; copied winner-price sample n=23/6 dates fails the economic gate and quote custody is unverified. No model or rule promoted; independent price-matched forward OOS required. [Report](round_512/REPORT.md).

### Round 513 P4 — prior turnover-producer vacancy: partial, developmental result unpriced

Exposed 2024–26 NBA winner replay: additional prior turnover vacancy beyond missing FGA and recent margin gave pooled baseline-minus-challenger LL +.000665 [+.000367,+.000959], local BY q=.00110. Prespecified nonneutral eligibility is unverified; saved-price test n=26/six dates fails its gate and lacks authenticated prices, depth and settlement. Prior nonappearance is not confirmed target-day absence. P4 remains partial and unwired; no promotion. [Report](round_513/REPORT.md).

### Round 514 — P3 goalie feature status: partial / no edge
Prior-ten-game likely-goalie save-rate proxy tested in exposed 2023–24 history; persistence failed, opposite direction inconclusive. The specified 2024–26 sources were absent and the proxy is not a confirmed starter. Native price/settlement and independent forward tests remain required; do not mark P3 wired or complete. See `round_514/REPORT.md`.

### Round 515 P5 — post-altitude recovery interaction: partial, fixed replay tested-null

Previous game in Denver/Utah × next-calendar-day game elsewhere did not improve 10+ or 20+ points-floor predictions in exposed 2024–26 conditional appearances. Only 25 games had the interaction; neither actual travel nor pregame availability was verified. The separate saved winner-price screen had zero matches; independent exact player-ask economics remain open. P5 remains partial and unwired. [Report](round_515/REPORT.md).

### Round 517 P17 — second-chance possession share

Prior-10 team offensive-rebound share beyond margin and win fraction failed the fixed exposed-season NBA winner predictive gate; pooled log-loss gain −.000028 [−.000077,+.000021] and seasons disagreed. Saved-price screen n=26/six dates lacks authenticated execution and fails its gate. P17 remains partial and unwired; fresh native-ask forward evidence remains open. [Report](round_517/REPORT.md).

### Round 518 — P7 defensive pressure versus ball security: partial

The fixed team-level steals/opponent-FGA × opponent turnovers/FGA winner proxy failed its exposed 2024–26 predictive BY gate (q=.1361); native copied-price diagnostic covered 26 games on six dates and failed its economic sample gate. This does not test individual defenders, independently observed lineups or authenticated forward asks. P7 remains partial and unwired. [Report](round_518/REPORT.md).

### Round 519 — P12 player blowout-minutes difference: partial / fixed specification NOT_GO

Prior individual blowout-minus-close minutes did not improve 10+ or 20+ points forecasts in both exposed 2024–26 evaluation seasons; 36,878 appearances across 2,159 games. No exact-contract native-priced economic cohort overlapped, so this is not a market test. P12 remains partial and unwired; independent active-list, state-specific substitution and native-price testing remain open. [Report](round_519/REPORT.md).

### P7 partial — round 520

Opponent missed-free-throw volume × player offensive-rebound share: tested-null on exposed predictive replay; native-ask economics untestable, no promotion. [Report](round_520/REPORT.md).

### Round 521 P8 — whistle × team free-throw reliance: partial, tested-null

The fixed crew-FTA × relative team-FTA/FGA interaction failed the two-season predictive gate in 2,124 exposed NBA games; the matched winner-ask screen had 17 games and unauthenticated custody. No promotion. P8 remains partial; confirmed prequote assignments and independent native-price tests remain open. [Report](round_521/REPORT.md).

### Round 522 P4 — offensive-rebound vacancy: partial, unpriced developmental lead

Prior-game absence of offensive-rebound contributors beyond missing FGA share improved an NBA winner baseline on exposed 2024–26 games (n=2,143, pooled LL gain +.000205 [+.000106,+.000306] date CI, local BY q=.00110). The 26-game/six-date copied-price diagnostic fails its gate and lacks authenticated timing, depth and settlement. Prior nonappearance is not confirmed target-day absence. P4 remains partial and unwired; no promotion. [Report](round_522/REPORT.md).

### Round 523 — P5 compressed travel × rotation concentration: partial, developmental lead

P5 remains **partial / not wired**. On exposed 2024–26 NBA winner data (n=1,825), the fixed interaction achieved a tiny pooled predictive LL gain +.00000399 [+.00000099,+.00000709], local BY q=.0657; the first-season CI crosses zero. Nine copied-price games lack verified prequote timing, depth and settlement and fail the economic sample gate. Actual travel, target-day lineups, player-floor outcomes and independent native-price forward proof remain open. [Report](round_523/REPORT.md).

### Round 524 — P7 free-throw reliance × opponent fouling: tested-null, unpriced

P7 remains **partial / not wired**. The specified personal-foul interaction failed its exposed 2024–26 NBA winner predictive gate (n=2,143; pooled LL gain +.00003692 [−.00002553,+.00010187], BY q=1). Twenty-six copied-price games on six dates fail the economic gate and lack authenticated execution. Foul types, player floors and independent forward native-price testing remain open. [Report](round_524/REPORT.md).

### Round 525 — P17: three-point residual tested-null

P17 remains partial. A prior-ten-game three-point make residual added to margin and attempt share worsened exposed NBA winner log loss in both 2024–25 and 2025–26; the 26-game native-price copy lacks verified timing/depth/settlement and fails the economic sample gate. No promotion; independently frozen forecasts and actual native asks remain necessary. [Report](round_525/REPORT.md).

### Round 526 P4 — missing foul-drawing production: partial / unpriced developmental lead

Prior-game absence of foul-drawing contributors beyond missing FGA share improved a simple NBA winner baseline on exposed 2024–26 games (n=2,143, pooled LL gain +.001286 [+.000797,+.001765] date CI, local BY q=.000275). Copied winner prices cover 26 games / six dates and lack authenticated timing, depth and settlement; the economic gate fails. Previous nonappearance is not a confirmed target-game scratch. P4 remains partial, unwired and unpromoted; independent prequote, native-price forward testing is needed. [Report](round_526/REPORT.md).

### Round 527 P5 — excess venue-route distance under compression: tested-null, unpriced

P5 remains partial and unwired. The preregistered interaction worsened NBA winner prediction in both exposed 2024–26 seasons (n=1,825, pooled LL gain −.001172 [−.002566,+.000236] date CI; local BY q=.5775). Eleven copied-price games across five dates fail the economic sample gate, with time, depth and settlement unauthenticated. Prior venues are travel proxies; independent prequote native-price testing remains open. [Report](round_527/REPORT.md).

### Round 528 — P12 rotation concentration × mismatch
P12 remains **partial, not wired**; this fixed developmental specification is **tested-null** at its preregistered gate (BY q=.1411, m=3; pooled LL gain +.000439 [+.000063,+.000834] across 2,143 exposed games). Prior top-five-minute concentration is not actual coach pull; 26 copied winner-price games do not price the blowout endpoint. Prospective game-state substitutions, player floors and native asks remain open. [Report](round_528/REPORT.md).

### Round 530 — P17 passing dependence × opposing steal pressure: partial, fixed specification tested-null

The prior-ten assist-share × opposing steal-pressure interaction failed its preregistered NBA winner developmental gate on 2,143 previously exposed 2024–26 games; pooled LL gain +.00000367 [−.00000637,+.00001358], BY q=1. The 26-game copied-price screen lacks authenticated execution, so native forward economics are open. P17 remains partial, not wired; this result applies only to this specification. [Report](round_530/REPORT.md).

- **R531 P4/P12 projected lineup concentration, status partial:** historical NBA points native-price diagnostic only, YES depth retained but NO depth missing. Two-date high-concentration sample underpowered; no independent forward proof, live lineup wiring or promotion. [Report](round_531/REPORT.md).

P7/B-MAT-04 update (round 532): prior team two-point dependence × opposing block-rate box proxy **tested-null, not wired**, on exposed 2024–26 replay n=2,143; copied winner asks n=26/six dates unauthenticated, no executable edge or promotion. Closely related to R479; individual rim-protector/on-off and prospective authenticated price tests remain open. [Report](round_532/REPORT.md).

### Round 533 — P4 prior absence × margin shock: partial, fixed interaction tested-null

R453's previous missing-shot share was interacted with last-game margin shock, controlling for both main effects. Exposed 2024–26 NBA winner evaluation n=2,143 had opposite seasonal gain signs and pooled LL gain +.000006 [−.000337,+.000346], BY q=1; 26 saved-price games / six dates fail economic and custody gates. **P4 remains partial**, not wired or promoted; this result does not invalidate R453's separate main-effect lead. Confirmed target-game availability, player-prop native depth, prequote custody and independent forward settlement remain open. [Report](round_533/REPORT.md).

### Round 534 — P5 stronger-control challenge: partial, interaction NOT_GO

P5 remains **partial, not wired**: the previously exposed compressed-travel × rotation interaction failed its preregistered predictive test after adding nonlinear main effects (1,825 games, pooled LL gain +.00000300 [−.00000034,+.00000642], local BY q=.4713; seasonal signs differ). Nine copied winner-ask games across four dates cannot establish execution. Actual travel, verified lineups, player-floor prices and independent forward testing remain open. [Round 534 report](round_534/REPORT.md).

### Round 535 — P12 rotation contrast and player floors: partial, 20+ developmental lead, unpriced

Prior top-five rotation concentration difference between lopsided and closer games gave 20+ points a +.00000283 pooled log-loss gain in 17,238 previously exposed conditional-on-playing appearances; its 10+ endpoint missed the gate. The microscopic 20+ lead has no exact-contract authenticated Kalshi economic test, and no independent forward test or promotion. P12 remains partial; direct coach decisions, DNPs and native price economics remain unresolved. [Round 535](round_535/REPORT.md).

### Round 536 P8 — partial / fixed foul-risk interaction tested-null

Prior crew free-throw tendency × player prior personal fouls per minute did not pass the prespecified 10+ or 20+ NBA scoring-floor development gates on previously exposed 2024–26 data. P8 remains partial: no independently timed crew assignments, exact native prices or forward economic evidence; no promotion. [Report](round_536/REPORT.md).

### Round 537 — P17 prior win rate and alternate spreads: partial / unpriced developmental lead

Prior-ten win-rate differential improved a simple recent-margin baseline at synthetic NBA home +10.5 and −10.5 in the previously exposed 2024–26 evaluation seasons (2,143 games; pooled LL gains +.001796 and +.001313, local BY q=.0382). The +10.5 model remains 3.28 pp overconfident. No authenticated exact-contract native ask/depth and independently custodied forward settlement were established. P17 remains **partial, not wired or promoted**; verify against native market prices on a separate preregistered forward cohort. [Report](round_537/REPORT.md).

### Round 538 P4 status — partial, tested-null

Creator prior-game nonappearance weighted by prior assist share did not pass the preregistered historical 5+ rebound developmental gate; n=31,061 appearances, pooled log-loss gain +.00001260 [−.00000230,+.00002763], local BY q=.567. Kalshi player-prop ask economics remain untested and confirmed target-day absences remain open. [Round 538 report](round_538/REPORT.md).

### Round 540 P5 — shooting-mix interaction: partial, fixed replay NOT_GO

Compressed prior-venue travel × prior three-point attempt share failed the fixed exposed 2024–26 NBA winner predictive gate (n=1,825; paired LL gain −.000000395 [−.000001222,+.000000473], BY q=1). Nine copied asks across four dates have unauthenticated timing, depth and settlement. P5 remains **partial, not wired**, with actual itinerary, prequote player availability and independent exact-side prices open. [Report](round_540/REPORT.md).

### Round 541 P12 — partial; exposed rebound interaction leads, unpriced

A prior team blowout rotation contrast × player offensive-rebound-share interaction cleared the fixed developmental gates for 5+ and 10+ rebound floors in 17,238 previously exposed appearances, but improvements were microscopic, conditional on appearance and unpriced. Exact-contract independent prequote custody, native asks and forward economics remain open; nothing is wired or promoted. [Report](round_541/REPORT.md).

### R542 P7 — partial, exposed perimeter matchup replay

Prior team three-attempt mix × opponent conceded three-attempt mix passed the local 3+ assist developmental threshold by only +.0000000326 pooled log-loss on 26,208 previously exposed conditional appearances; 5+ failed. No forecast-to-native-ask/depth-to-settlement custody or fresh forward economic test was established. P7 stays **partial, not wired or promoted**; granular individual matchup and prospective exact-contract economics remain open. [Report](round_542/REPORT.md).

- R543 / P17 **partial**: prior-ten extreme-win/loss asymmetry improved a simple historical NBA ±10.5 predictive baseline on exposed 2024–26 (n=2,143); +10.5 remains 3.31 pp overconfident and independent native-price economic test is missing. No promotion. See [round 543](round_543/REPORT.md).

- R544 / P4 / B-INJ-01 remains **partial**: scorer previous-game absence proxy → teammate 3+ assists failed developmental gate (n=31,061, q=.455); confirmed target-day absence and native-price forward test remain open. No promotion. [Report](round_544/REPORT.md).

### Round 545 P12 — partial; blowout bench-scoring interaction tested-null

On 2,143 exposed NBA 2024–26 games, recent bench scoring in final-margin blowouts failed the stronger-baseline home-winner predictive gate: pooled LL gain +.0000260 [−.0000159,+.0000681], opposite seasonal signs and local BY q=1. The copied 26-game/six-date native winner-ask screen lacks timing, depth and settlement authentication and is not a forward economic result. P12 remains partial and unwired; coach-specific late-rotation behavior and independently priced player floors remain open. [Round 545](round_545/REPORT.md).

### Round 546 P5 — travel × ball movement: partial, fixed interaction tested-null

On 1,825 exposed 2024–26 NBA games the compressed prior-venue travel × prior assists/made-field-goals interaction failed the fixed winner prediction gate: pooled LL gain +.00000015 [−.00000490,+.00000523], opposite seasonal signs, BY q=1. Nine copied-price games/four dates lack authenticated timing, depth, and settlement. P5 remains **partial, not wired**; actual itineraries, prequote player availability and independent exact-side economics remain open. [Report](round_546/REPORT.md).

## Round 547 — P8 referee tendency × offensive-rebound share: tested-null, partial

The fixed-ridge 3+/5+ rebound predictive interactions did not clear gates on 30,720 exposed 2024–26 appearances, local BY q=1; native Kalshi ask metrics and independently timed referee assignments are unavailable. The predictor's small scale under ridge limits the inference. No promotion; a newly specified better-scaled test and independent price custody remain open. [Report](round_547/REPORT.md).

### Round 549 — P17 prior scoring covariance: partial / fixed specification tested-null

P17/B-DAT-07 remains **partial, not wired or promoted**. Prior-ten team scored/allowed covariance beyond means and dispersion worsened exposed 2024–26 NBA synthetic over-235.5 log loss in both seasons (n=2,143, pooled gain −.002676 [−.004377,−.000992]); under-205.5 was inconclusive. No independently custodied prediction, native ask and settlement chain was established. The fixed predictive specification is tested-null, with economic forward work open. [Report](round_549/REPORT.md).

### Round 550 — P4 rebounder absence: partial developmental lead

Previous-game leading-rebounder absence marginally improved a 5+ rebound baseline on 31,061 exposed 2024–26 appearances (pooled log-loss gain +.00001246, 95% date CI [+.00000422,+.00002058], local BY q=.0154, m=3). This proxy is neither confirmed target-game absence nor actual on/off usage; executable native-ask economics and independent validation remain open. P4 remains partial, not wired. [Round 550 report](round_550/REPORT.md).

### Round 551 — P5 travel feature status: partial / no edge
The first-home return after two recorded away games × eastward shift >=2 standard zones failed both exposed 2024–26 developmental scoring-floor gates (40,282 appearances, 651 interaction appearances); no confirmed travel or native-ask economic test. Do not mark the wider P5 family complete or promote a rule. [Report](round_551/REPORT.md).

### Round 553 — P12 player foul rate × opponent foul generation: partial, tested-null

P12 / B-ENV-01: prior personal fouls per minute interacting with opponent prior free-throw generation failed both fixed NBA 10+/20+ points developmental gates in 30,387 exposed 2024–26 player appearances; BY q=1 for both. No independently authenticated exact-player ask economic test, no DNP model and no promotion. Actual foul trouble, defender matchups and a prospective priced cohort remain open. [Report](round_553/REPORT.md).

### Round 554 — P4 creator absence, three-point floors: partial

P4/B-INJ-01: previous-game absence of the prior leading assister did not pass the fixed developmental gate for teammate 1+/2+ threes across exposed 2024–26 seasons. No confirmed target-day absence, authenticated player-contract quote, independent forward economics or promotion was established. P4 remains **partial**. [Report](round_554/REPORT.md).

- **R555 P17 status: partial** — prior-ten extreme-margin imbalance beats a stronger volatility/win-rate baseline on exposed 2024–26 spread replays; no independently custodied exact-rung native ask/settlement test, so no promotion. Winner-price diagnostic is separate and underpowered. See `round_555/REPORT.md`.

- **P12 status update — R556:** partial / tested-null for the specific prior-ten Q3 lead-versus-trail starter-minutes asymmetry on exposed 2023–25 source seasons; independent native player-price evidence and other coach-specific features remain open. See `round_556/REPORT.md` and prereg `df88a5b5a`.

- **P5 status update — R557: partial / tested-null** for fourth game in six days × ≥2 standard venue time-zone shift on 2024–26 exposed player-point floor replays; independent priced evidence and other travel mechanisms remain open. See `round_557/REPORT.md` and prereg `f140d6cae`.

- **P4 / B-INJ-01 status update — R558: partial.** Lagged leading-rebounder vacancy produced a tiny 10+ scoring-floor developmental gain; 20+ failed on 31,061 exposed 2024–26 appearances. Previous-game absence is not confirmed target-day status; independently custodied native-price economics and fresh validation remain open. Not wired or promoted. [Report](round_558/REPORT.md).

### Round 559 — P17 / B-MAT-06: partial, fixed opponent-strength specification tested-null

Lagged opponents' prior-five-game margins did not pass the two-season NBA alternate-spread predictive gate beyond the stronger recent-form baseline, n=2,138 exposed games, local BY q=.782/1. The copied winner-price diagnostic is small and unauthenticated; exact-rung native forward economics remain open. No model promoted or wired. [Report](round_559/REPORT.md).

### Round 560 — P12 bench plus-minus proxy: tested-null / not wired

Prior-ten player bench plus-minus per minute failed the fixed spread-tail predictive gate on exposed 2024–26 seasons (n=2,138, both q=1); no authentic exact-rung native economic test. This is score-state contaminated and distinct from bench scoring-share R454/R545. P12 remains partial; forward confirmation requires prequote forecasts and exact native asks. See `round_560/REPORT.md`.

### Round 561 — P7 turnover-pressure matchup: partial, developmental lead
P7 remains **partial**: prior offensive turnover rate × opposing steals rate passed the fixed local predictive gate on 2,138 exposed NBA winner games, but its incremental gain was tiny and the 28 copied native winner-price matches fail the independent economic gate. The proxy does not establish defensive scheme, and no feature is promoted. A separately preregistered prequote, sized-ask forward test remains open. See [round 561](round_561/REPORT.md).

- **R562 P7 / matchup:** tested-null for the fixed 3PA-share × opposing forced-turnover interaction on exposed historical winner forecasts; exact authenticated forward Kalshi-price evidence remains missing. See [R562 report](round_562/REPORT.md); this does not mark broader P7 matchups resolved.

- **R563 P17 update — tested-null for this specific historical variant; broader P17 remains partial.** Prior-ten made-three volatility did not improve the ±10.5 spread-tail forecasts under the fixed gates; exact native spread pricing remains untested. See [round 563](round_563/REPORT.md).

### Round 564 — P5 travel/schedule status

**Partial, fixed asymmetric compressed-travel winner interaction tested-null:** exposed-season replay worsened pooled log loss; copied winner asks are unauthenticated, so no native-ask forward edge is established. Different travel mechanisms remain open. [Report](round_564/REPORT.md).

- **R565 / P4 / B-INJ-01, partial:** tested the lagged leading-scorer vacancy on teammate rebound floors; exposed predictive NOT_GO, no authenticated exact-ask forward test, no production wiring. See [report](round_565/REPORT.md).

### Round 566 — P3/X-06 status: partial / proxy tested-null
Team prior shot volume × opponent prior goals-per-shot conversion failed both exposed NHL 2024–26 team-score predictive tests; no native-ask economic result or promotion. This is not confirmed starting-goalie data and does not test a surprise backup or goalie-news lag. Those original hypotheses remain open pending prequote custody and forward settlement. See `round_566/REPORT.md`.

### Round 567 — P12 close-game bench plus-minus: tested-null for this proxy; P12 remains partial

Prior-20 close-game versus overall bench plus-minus per minute failed fixed −10.5 and +10.5 predictive gates on exposed 2024–26 history. Copied 28-game native winner asks were unauthenticated and no exact-spread forward economics were available. No promotion. Direct coach decisions and fresh prequote priced cohorts remain open. [Round 567](round_567/REPORT.md).

### Round 569 — P5 / X-02 altitude travel: partial, one-hour interaction NOT_GO

The original >=2-hour eastward shift into Denver/Utah was structurally impossible in the venue map. A separately preregistered post-failure >=1-hour back-to-back/altitude interaction failed both exposed 2024–26 scoring-floor development gates (nine interaction games); exact native player-ask forward economics, actual travel and independent validation remain open. P5/X-02 remains partial, not wired or promoted. [Report](round_569/REPORT.md).

- **R570 P7 matchup, partial:** prior-turnover rate × opposing made-threes-per-possession interaction tested-null in exposed 2024–26 chronological replay; season signs reversed and pooled CI crossed zero. Native ask economics and independent forward test unavailable; not wired. See `round_570/REPORT.md`, prereg `cbb1c8be1`.

### R571 — P8 / B-ENV-01 status: partial

Historical crew whistle × prior team personal-foul differential did not pass the prespecified developmental prediction gate. Crew assignments are retrospectively recorded and copied asks lack authenticated timing and execution; confirmed crews, direct foul mechanisms and independent native-ask forward economics remain open. No feature wired. [Report](round_571/REPORT.md).

### R572 — P7 matchup: partial, this pressure proxy tested-null

Prior offensive rebounds per estimated possession × opposing made threes per estimated possession worsened both exposed developmental seasons. It is not measured transition defense, and saved asks did not satisfy the economic gate or custody requirements. No feature wired; direct tracking and prequote forward native economics remain open. [Report](round_572/REPORT.md).

### Round 573 P5 status — partial, tested-null
Two consecutive eastward arena-offset jumps during a consecutive-away NBA trip did not improve 10+ or 20+ points floor log loss in the exposed 2024–26 replay. The copied NBA winner price sample had zero coded exposure, so it cannot establish travel economics; real travel, prospective native prices and actual fills remain open. P5 remains partial, not wired. [Round 573 report](round_573/REPORT.md).

### R574 backlog update — P17 / alternate NBA game spreads
Status: **tested-null for the R555 extreme-margin feature against the independently tuned baseline**; exact-rung native ask economics remain **untested**. Prior seasons are exposed, and no production feature is promoted. [Report](round_574/REPORT.md); prereg `f794d8cb3`.

### R575 P3 / B-INJ-02 status — partial, exact test untestable
Prior-goalie rotation research encountered a longest-minutes-versus-starter source mismatch; a mixed-definition exposed replay failed both 2+/3+ scoring gates. Confirmed current-game goalie status, homogeneous history and independent native-ask economics remain open. Not wired or promoted. [Report](round_575/REPORT.md).

### Round 577 — P4 persistent missing shot volume / tuned baseline: partial, fixed specification NOT_GO

On exposed 2024–26 NBA winner development replay, R470's persistent-absence feature fails the equal-tuning gate: 2,143 games, pooled log-loss gain +.001084 [−.000552,+.002692], BY q=1 and seasonal signs disagree. A 26-game/six-date saved-ask diagnostic lacks authenticated execution. P4 remains partial, not wired; confirmed target-game absences, usage redistribution and independent player-price economics remain open. [Report](round_577/REPORT.md).

### Round 578 — P12 rotation × workload: partial, fixed interaction tested-null

P12 remains **partial**: player workload interacted with prior team rotation-concentration contrast worsened both 10+ and 20+ point-floor forecasts in each exposed 2024–26 season (17,238 appearances; pooled LL gains −.000107 and −.000033). No exact native ask or authenticated forward economic test; no promotion. Actual late-game substitutions, confirmed availability and an independent price-matched cohort remain open. [Report](round_578/REPORT.md).

### Round 580 — P7 / B-ENV-04 venue assists: partial, tested-null

Prior arena assisted-basket share worsened 3+ assist prediction and did not pass the 5+ gate in exposed 2024–26 history (35,970 appearances); no native-ask cohort or promotion. This is a venue proxy, not causal scorekeeper identification; independent matchup and priced forward tests remain open. [Report](round_580/REPORT.md).

### Round 581 — P5 eastward return home: partial, fixed specification NOT_GO

After three road games, return home at least two standard UTC-offset hours east did not clear the fixed developmental gate for NBA 10+/20+ scoring floors in exposed 2024–26 seasons (2,921 appearances / 305 games, 51 exposed games; pooled LL gains +.000416 / +.000178, both date CIs include zero, BY q=1). One copied native winner-price game is uninformative and unauthenticated. P5 remains **partial**, not wired; actual travel and independently custodied native-price validation remain open. [Report](round_581/REPORT.md).

### Round 582 — P7 player rebound matchup: partial, developmental lead

Opponent previous-ten offensive-rebound share improved 5+/10+ player rebound-floor proper scores in exposed 2024–26 replays, with stronger later-season effects; no fresh holdout, authenticated exact-rung native asks, depth or settlement. P7 remains partial and unwired, with no economic edge or promotion. [Report](round_582/REPORT.md).

### Round 583 — P12 blowout-minute sensitivity: partial, tested-null

Player previous decisive-versus-close-game minute differential failed fixed 10+/20+ scoring-floor developmental gates in exposed 2024–26 replays; it is a final-margin proxy, not actual coach-pull or confirmed target-game script. No prequote-custodied exact-rung native economic test or promotion. P12 remains partial and unwired; richer period-level rotation and pregame game-script data remain open. [Report](round_583/REPORT.md).

- R584 partial B-MAT-02/03: opponent prior turnover share incremental to misses/rebound share tested for NBA rebound floors; predictive NOT_GO on exposed seasons, exact native-price forward test unavailable. No promotion; see round_584/REPORT.md.

### Round 585 — P17 / P7 second-chance matchup: partial, tested-null

P17 and P7 remain **partial**, not promoted: lagged player-summed team offensive rebound share worsened both alt-spread predictive log losses in each exposed 2024–26 season. No authenticated forecast-before-native-ask economic cohort. Possession-level matchup data and genuinely forward execution remain open. [Report](round_585/REPORT.md).

### Round 586 — P4 / B-INJ-01 prior missing playmaking: partial, fixed proxy tested-null

Past missing assist share worsened pooled NBA winner prediction and reversed between exposed 2024–26 seasons; 26 copied winner-ask games across six dates were underpowered and lack verified execution custody. Actual confirmed teammate-out redistribution, player props and independent native-price economics remain open. P4 remains partial, not wired or promoted. [Report](round_586/REPORT.md).

### Round 587 — P7 / B-MAT-02 perimeter defense

P7 remains **partial**: a player three-attempt share × opponent prior allowed three-point conversion proxy failed the 10+/20+ points-floor developmental gates on exposed seasons. Copied winner asks do not validate the player feature; exact player native prices, tracking-quality matchup context and independent forward validation remain open. Not wired. [Report](round_587/REPORT.md).


### Round 588 — P12 previous rotation load × next-day game: partial, tested-null
Prior game top-five player minutes interacted with next-day schedule failed both alternate-spread predictive gates on 2,143 exposed 2024–26 games; native ask economics are unscored. R467 tested a related prior-blowout interaction for winners. Coach identity, actual substitution timing and independently custodied feature forecasts remain unresolved; P12 remains partial and unwired. [Report](round_588/REPORT.md).

### Round 589 — P5 / B-TRAV-01–02 accumulated road-trip distance: partial, fixed feature tested-null

Cumulative scheduled distance across the three prior away venues beyond the final leg and next-day indicator failed both NBA 10+/20+ floor developmental gates across 2,745 exposed 2024–26 appearances. Three copied-price winner games lack authenticated execution; no model promotion. Observed travel, actual rest and native-price forward evidence remain open. [Report](round_589/REPORT.md).

### Round 590 — P7/P17 foul-drawing × concession: partial, fixed interaction tested-null
Prior team free-throw drawing × opposing concession failed both exposed NBA alt-spread developmental gates (2,143 games); no independently custodied feature forecasts matched to exact native ask and settlement. P7/P17 remain partial, unwired; actual referee/lineup mechanisms and independent priced tests remain open. [Report](round_590/REPORT.md).

### Round 591 — P4 missing scorer and assist floors: partial, fixed proxy tested-null

P4 remains partial and unwired: prior-game absence of a leading scorer did not pass either 3+/5+ assist-floor developmental gate across 31,061 exposed appearances. Confirmed target-day availability, DNP settlement and independently custodied exact native-price forward evidence remain open. [Report](round_591/REPORT.md).


### P17 status update — round 592

**partial**: top-three recent team scoring concentration × recent margin volatility tested on previously exposed NBA alt-spread replay; local −10.5 lead only, +10.5 NOT_GO, no independently custodied native-price economic test or promotion. See [round 592](round_592/REPORT.md).

### P12 status update — round 594

**partial**: player-specific recent decisive-game versus overall minutes contrast produced tiny local leads for 10+ and 20+ point floors on previously exposed NBA seasons; native-price forward economics, DNP handling and promotion remain untested. See [round 594](round_594/REPORT.md).

- **R595 update, B-TRAV-02/B-TRAV-03 / P5:** tested-null for this specific away 3-in-4 × Denver/Utah venue proxy on exposed 2024–26 history; only 10/23 interaction games in the two evaluation seasons. Real travel and feature-specific authenticated Kalshi-ask economics remain untested; overall backlog status remains **partial**, with no promotion. [Round 595 report](round_595/REPORT.md).

### Round 596 — P2 calibration: adjacent diagnostic underpowered
Cheap-side model-versus-mid disagreement diagnostic had 8 discovery and 4 validation pairs, below preregistered gates; both copied-price contrasts favor the opposite side descriptively. Real maker fills, joint pricing and independent forward proof remain open. [Report](round_596/REPORT.md).

### Round 598 — P8 referee × perimeter interaction: partial, fixed specification NOT_GO

Prior official total FTA × both teams' prior three-point attempt share did not pass either fixed predictive gate for synthetic NBA total ≥230 or ≤210 over 2,266 previously exposed evaluation games; local BY q=1/.685. A separate 17-game copied winner-price screen is not total-price evidence and lacks authenticated execution. P8 remains **partial**, not wired; timestamped official assignments and independent exact-total native-price evaluation remain open. [Report](round_598/REPORT.md).

### Round 599 — P4 / B-INJ-01: rebounder vacancy and assists, partial

The previous-game leading-rebounder absence proxy failed both 3+/5+ assist-floor predictive gates in 31,061 exposed 2024–26 appearances; pooled intervals cross zero and BY q=.481/.666. Confirmed target-day availability and independently custodied native-price economics remain open. P4 remains partial, unwired and unpromoted. [Report](round_599/REPORT.md).

### Round 600 — B-MKT-01 partial evidence
Local receipt age ≥10 minutes versus <10 minutes did not meet either split’s inference gate on exposed copied NBA prop pairs. This is not a test of injury-news lag or exchange quote persistence; retain **partial**, do not mark wired or profitable. See `round_600/REPORT.md`.

### Round 601 — P5 / B-TRAV-01–02

**Partial:** scheduled away-venue time-zone reversal failed its fixed NBA scoring-floor developmental gate on exposed 2024–26 seasons. Actual itineraries, sleep and independent authenticated Kalshi-ask economics remain untested. No model change. [Report](round_601/REPORT.md).

### Round 602 — P7 / player rebound role × opponent second-chance pressure: partial, tested-null

The prespecified interaction failed the equally tuned developmental gates for 5+/10+ rebound floors on exposed 2024–26 seasons; signs reversed by season and both pooled intervals crossed zero. P7 remains partial and unwired. Actual defensive assignments, availability and independently custodied exact-side native ask economics remain open. No promotion. [Report](round_602/REPORT.md).

- **P12 follow-up R603 — partial, tested-null:** player-specific historical large-win minute sensitivity × pregame team-margin mismatch did not meet either 20+/30+ minute predictive gate; no independent native-price test. Coach-specific behavior and forward player-prop economics remain open. [Report](round_603/REPORT.md).

### Round 605 — P9/P10 wide-book direction: partial, NOT_GO
Model-versus-midpoint selection on wide saved NBA player-prop books reversed paired return direction between exposed discovery and later periods; 9/8 dates miss the inference gate and no executable depth or independent custody was verified. No model or ticket promotion. P9/P10 market-structure work remains partial and requires a distinct prospective native-priced cohort. [Report](round_605/REPORT.md).

### Round 606 — P5: partial, tested-null

Denver/Utah altitude × back-to-back failed the fixed 10+/20+ NBA scoring-floor developmental gates on exposed 2024–26 seasons. Actual itineraries, lineup availability and independently custodied native-price economics remain open. No model change. [Report](round_606/REPORT.md).

- **P7 status update R607 — partial, not wired:** historical shooter-volume × opponent allowed 3PA for made-three floors met its local developmental gates on exposed seasons; much of the gain was captured by a post-hoc duplicate-volume control. Exact native-ask economics and independent confirmation remain open. See [R607](round_607/REPORT.md).

### Round 608 — P17 / rebound × opponent turnover: partial, fixed specification NOT_GO

P17 remains partial and unwired: the two centered prior-ten offensive-rebound-by-opponent-turnover interactions did not improve either synthetic NBA ≥220 / ≥240 total score under the fixed gates on 2,143 exposed 2024–26 games. No authenticated feature-specific native-price economic test or independent confirmation; possession tracking and lineup evidence remain open. [Report](round_608/REPORT.md).

### Round 609 — P4/B-INJ-01, partial; exposed predictive lead, economic NOT_GO
Prior-game missing-assist share adds to a fixed missing-FGA baseline on reused 2024–26 NBA winner outcomes, but a stronger FGA control captures much of the improvement. Matched saved-ask screen has only 26 games / six dates and no authenticated execution; confirmed target-day absences, prop rungs and independent forward economics remain open. P4 remains partial, not wired. [Report](round_609/REPORT.md).


### Round 610 — P8 prior whistle intensity × relative foul drawing: partial, fixed specification tested-null

On 2,266 exposed 2024–26 NBA winner games, the fixed interaction failed its predictive gate: baseline-minus-challenger LL −.000000021 [−.000000092,+.000000049], local BY q=1. The 17-game saved winner-ask screen lacks authenticated prequote forecasts, assignment timing, quote depth and settlement. P8 remains partial and unwired; an appropriately scaled independent forward test is open. [Report](round_610/REPORT.md).


### Round 611 — P12 close-game bench contribution: partial, fixed specification tested-null

On 2,120 exposed 2024–26 NBA winner games, adding the prior close-game versus overall bench scoring contrast worsened pooled predictive log loss by .000406 [date CI .000169,.000646] in the worse direction. A 26-game / six-date saved-price screen is underpowered and lacks authenticated forecasts, native quote depth and settlement. P12 remains partial and unwired; actual lineup availability, in-game substitutions and independently custodied forward economics remain open. [Report](round_611/REPORT.md).



- **P7 partial, round 613:** tested prior free-throw accuracy × opponent foul propensity with volume and strength controls; exposed 2,143-game replay yielded near-zero pooled LL gain and opposite seasonal signs; NOT_GO. PF is a crude proxy and no authenticated forward native-ask cohort was available. [Report](round_613/REPORT.md).


### Round 614 — P12/P7 bench FTA share × opposing fouls: partial, tested-null

The fixed NBA winner interaction failed its predictive gate on 2,143 previously exposed 2024–26 games; pooled log-loss gain −.000001908 [−.000004200,+.000000422], local BY q=.9445. Both sides' 26 saved-price matches lack authenticated timing, depth and settlement. P12/P7 remain partial and not wired; this is a minutes-ranked bench proxy, not a coach-pull model. [Report](round_614/REPORT.md).


### Round 615 — P4/B-INJ-01 missing rebound share: partial, fixed proxy tested-null

Prior-game missing rebound share failed against missing-shooting and playmaking controls on 2,143 exposed 2024–26 NBA winner games. No authenticated forward native-price sample. P4 remains partial and unwired; the proxy is not target-day confirmed injury or a replacement-lineup measure. [Report](round_615/REPORT.md).


### Round 616 — P9/P10 market structure: partial / unpriced
Width × favorite/longshot economic interaction: underpowered on 4 and 2 wide-book pairs; copied prices, size and settlement unauthenticated, no independent forward result and no promotion. Full details: round_616/REPORT.md. A distinct prospective quote/depth and finality cohort is needed.


### Round 617 — P5 interaction: tested-null, partial workstream

Cumulative prior road venue distance × B2B did not pass either points-floor gate in exposed 2024–26 development; 0 qualified saved-price winner matches. This is not proof of no travel effect and P5 remains partial pending real prequote data and forward economics. [Report](round_617/REPORT.md).

Future two-sided leads, unvalidated: goalie-pull timing × opponent point joint; live score-correction time × crossed milestone depth; injury halt duration × prop quote replenishment; same-team missed-shot common shock × rebound dependence; weather forecast revision × receiver depth.


### Round 618 — P3 / B-INJ-04 goalie-news test: partial, untestable

Three recorded confirmation events yielded zero qualifying two-sided sized player-points quotes in the preregistered 15-minute pregame window; two event IDs had no exact-match ladder rows. No hypothesis about price response, backup quality or ROI was established. Future confirmed-goalie/news-lag work needs independently validated event matching, true news timestamps, side-specific depth, model custody and final venue settlement. [Report](round_618/REPORT.md).


### Round 619 — P17/P7 foul-pressure × opponent foul interaction: partial, tested-null

The fixed prior-ten FTA × opposing personal-foul interaction failed both exposed NBA alternate-total prediction gates over 2,143 evaluation games. A 28-game / six-date copied winner-price diagnostic is underpowered and lacks authenticated timing, depth and settlement. P17 remains partial; the broader game-line model, native total economics and independent forward validation remain open. No model or strategy was promoted. [Report](round_619/REPORT.md).


### Round 621 — P4 / B-INJ-01 absent playmaker, partial / tested-null

The previous-game absence of a team's recent assist leader did not improve teammate 5+ or 10+ rebound floors under the fixed predictive gates in the exposed 2024–26 replay. The distinct saved-price diagnostic is not feature-matched and does not establish execution. P4 remains **partial**: confirmed target-day news, on/off redistribution and native-price prospective economics are still open; no promotion. [Report](round_621/REPORT.md).


### Round 622 — P12 player blowout minutes, partial developmental lead with close prior overlap

Prior blowout minutes and exposure improved 10+ and 20+ points forecasts by pooled LL .000063 and .000088 on exposed 2024–26 appearances, local BY q=.00146/.00042. R476 already tested a closely related player blowout-minutes feature for 10+ and failed; this is an adaptive variant, not independent evidence. P12 remains partial and unwired: no point-in-time lineup, sized exact native ask, independent forward cohort or settlement test. [Report](round_622/REPORT.md).


### Round 623 — P7 opponent steals and assist floors: partial, fixed specification tested-null

Adding prior opposing steals to an assist-opportunity baseline did not clear the 3+ or 5+ predictive gates over 40,625 exposed 2024–26 NBA appearances; no feature-matched independently priced forward cohort was available. P7 remains partial and unwired; confirmed individual matchups and native-ask forward economics remain open. [Report](round_623/REPORT.md).


### Round 624 — P5 altitude × consecutive road games

P5 remains **partial**: the specific third-or-later recorded road game × Denver/Utah interaction failed both NBA 10+/20+ scoring-floor developmental gates on exposed 2024–26 player appearances; only one saved winner-price game matched, with no feature-priced economics. No model promotion. Actual travel and prospective, exact-price/settlement evidence remain open. [Report](round_624/REPORT.md).


### Round 625 — P17 status: partial, development only

Prior-ten offensive rebounding × opponent rebounding concession showed a small exposed historical synthetic −10.5 lead and worsened +10.5; no qualified native-priced economic cohort. Related to R455/R469/R478/R585. P17 remains partial and unwired, with independent forward testing required. [Report](round_625/REPORT.md).


### Round 626 P4 status: tested-null (fixed interaction only)
Previous-game absent-scorer share × prior opponent fouls failed both 10+/20+ points-floor gates on repeatedly exposed 2024–26 development seasons. Strong ridge shrinkage and unverified target-game availability limit interpretation. No feature-matched native-price/settlement evidence and no promotion; see [report](round_626/REPORT.md).


### Round 627 — P12 prior workload × lopsided score and next-game appearance

P12 remains **partial and unwired**. On 38,539 exposed 2024–26 next-game candidate appearances, the interaction improved fixed-model log loss by .000326 [+.000226,+.000419] date CI, local BY q=.000275 (m=3). It is a developmental lead, not a coach-pull measure: trades, injuries, suspension, rotation and data coverage can all explain the label. The challenger overpredicted appearance by 1.24 pp; no feature-matched native-ask economic test, venue DNP/void mapping or independent forward evidence is established. [Round 627](round_627/REPORT.md).


### Round 628 — P5 status: partial, unwired

Short-rest × prior workload has a small developmental availability lead on previously exposed NBA seasons; appearance is not contract settlement, and economic evidence is absent. Travel, independent forward pricing and contract-specific DNP rules remain open. [Report](round_628/REPORT.md).


- **R629 P7 status: partial, this fixed blocked-miss matchup tested-null.** Opponent blocked-miss composition did not improve 5+/10+ rebound forecasts in the exposed 2024–26 replay. Independently custodied feature forecasts and native priced, sized, settled sides remain untested. No builder integration. [Report](round_629/REPORT.md).


### R630 backlog update: P17 alt game lines — partial / tested-null for this feature
Pace-mismatch interaction on NBA synthetic ±10.5 spread tails was tested chronologically on exposed 2024–26 seasons; both preregistered endpoints failed and the native Kalshi economic test remains unavailable. P17 is **partial**, not wired; other P17 mechanisms remain open. See `round_630/REPORT.md`.


### Round 631 — P4 scorer vacancy → assist floors: partial, fixed proxy tested-null

Prior-game absence of the team's prior-nine leading scorer did not meet either 3+/5+ assist-floor predictive gate in exposed 2024–26 development. This is not confirmed target-game lineup news. No feature-matched independent native-priced cohort or promotion; P4 remains partial and unwired. [Report](round_631/REPORT.md).


### Round 632 — P12: PARTIAL, developmental predictive lead only
Prior blowout-margin/minutes interaction improves both minutes-floor log losses on exposed historical seasons; conditional on appearance, no independently native-priced feature match, no promotion. [Report](round_632/REPORT.md).

### Round 633 — P5 eastward travel × compression: partial, tested-null

The interaction failed both preregistered 15+ and 25+ points predictive gates on previously exposed 2024–26 conditional-appearance history (29,245 appearances, 2,091 games; BY q=1 for each). Fixed arena zones proxy itinerary; feature-matched native-price economics remain unknown. P5 remains partial and unwired, not an established edge. [Report](round_633/REPORT.md).


### Round 634 — P10 quote-side compression: partial, fixed specification NOT_GO

A preregistered two-sided NBA native-price replay found negative fee-proxy ROI for all four one-sided quote-compression trigger/side combinations on already-exposed data; its later slice spans only three dates. Positive YES size is copied and NO size is missing, with no authenticated fills or independent forecast. P10 remains partial; no execution or builder rule is promoted. [Report](round_634/REPORT.md).


### Round 635 — P17 turnover-pressure × opponent turnovers: partial, tested-null

The fixed prior-ten cross-matchup interaction failed both synthetic NBA total prediction gates in exposed 2024–26 seasons (2,143 games). No feature-matched native-priced economic cohort; P17 remains partial and unwired. [Report](round_635/REPORT.md).


### Round 636 — P7 perimeter matchup, partial / fixed specification tested-null

Team prior-ten 3PA share × opponent prior-ten allowed 3PA share failed both fixed synthetic total predictive gates in 2,143 previously exposed 2024–26 games. Exact independently custodied native-ask economics remains untested; no model promotion. P7 remains partial, not generally exhausted. [Report](round_636/REPORT.md).


### Round 637 — P4 opponent shot-block vacancy: partial developmental lead

A prior-game opponent blocker-absence proxy gives tiny positive model-only log-loss changes on exposed 2024–26 synthetic player points floors; neither actual target-day absence nor an independently custodied native-ask test is established. P4 remains partial and unwired. The first round-637 protocol duplicated R599; it is not a new test. [Report](round_637/REPORT.md).


### Round 639 backlog status — P3
P3 remains **partial**: a recent-goalie-rotation × opposing-shot-volume test of save thresholds used mixed starter/longest-playing definitions and is UNTESTABLE as preregistered. No confirmed-goalie, priced forward test or promotion. See [round 639](round_639/REPORT.md); this is not a completed P3 market test.


### Round 641 — P7 opposing shot-blocker vacancy, rebound floors
P7/B-MAT-04 remains **partial; this lagged box-vacancy proxy tested-null** on exposed 2024–26 player 5+/10+ rebound predictive gates. No verified target-game availability, granular matchup, native-priced independent cohort or promoted feature. [Report](round_641/REPORT.md).


### R642 P10 status: partial; fixed width-shock specification tested-null
Symmetric NBA points bid–ask width shock with near-stationary midpoint did not clear any of four predeclared developmental lead gates on exposed copied quotes; NO depth was missing, YES size and settlement unauthenticated. No forward execution claim or model promotion. See [round 642](round_642/REPORT.md).


### R644 P9/P10 status: partial, near-tip stale receipt untestable
A fixed >=15-minute receipt-age trigger <=120 minutes pregame found zero matched NBA/NHL paper prop pairs on the safe Nov 20–28 subset; eight fresh pairs were descriptive only. This is not an authenticated injury-news lag, quote lifetime or executable fill. Forward timestamped news and native depth remain needed. [Round 644](round_644/REPORT.md).


### Round 645 — P7 opponent creator vacancy, partial / tested-null

The opposing prior-game assist-creator absence proxy did not improve 5+ or 10+ NBA rebound-floor predictions under the fixed exposed two-season gate. It is not confirmed target-game availability or defender tracking. No native-price economic endpoint was available, so P7 remains partial and unwired. [Report](round_645/REPORT.md).


### Round 646 — P5 post-altitude carryover, partial / tested-null

The fixed previous-away-at-DEN-or-UTA, next-game-elsewhere 1–3 days later proxy did not clear either synthetic NBA points-floor predictive gate on exposed 2024–26 seasons. Actual travel, individual exposure, native-priced forward economics and promotion remain untested; P5 remains partial. [Report](round_646/REPORT.md).


### Round 647 P17/P7 status — partial, tested-null

Prior offensive rebounds per field-goal attempt × opponent turnover rate for NBA winner: developmental NOT_GO on 2,138 previously exposed 2024–26 games; pooled LL gain +.00001750 [−.00000038,+.00003589], BY q=.339. Two copied native-price sides on 28 games / six dates are underpowered and unauthenticated; no executable claim or promotion. A new lead: opponent scratch announcement × disappearance of displayed size before the rung changes, with timestamped news, forecast custody and venue settlement; test both signs in a genuinely prospective window. [Report](round_647/REPORT.md).



### Round 648 — P12 rotation concentration × lagged team strength: partial, developmental lead only

Prior-ten top-five-minutes scoring concentration and its interaction with prior margin improved home-winner prediction versus a margin-only model in two repeatedly exposed evaluation seasons (2,143 games, pooled log-loss gain .000577); feature is not measured bench strength or a causal coach-pull variable. Copied-price check of 28 games / six dates is underpowered and unauthenticated. No forward economic test or promotion. See `round_648/REPORT.md`. Preserve the wider P12 family as partial, not proven.


### Round 649 — P8 free-throw pressure matchup: partial, fixed proxy tested-null

Prior-ten team free-throw pressure × opponent allowance did not clear the fixed NBA winner predictive gate on exposed 2024–26 seasons. This is neither referee assignment nor a pregame injury model; no authenticated, independently custodied native-price economic cohort or promotion. P8 remains partial; actual crew-level mechanisms remain open. [Report](round_649/REPORT.md).


### Round 650 — P5 signed short-turnaround venue displacement: partial, tested-null

P5/B-TRAV-01/02: a signed longitude displacement × short-turnaround game-winner feature failed its exposed chronological predictive gate (2,143 games, pooled log-loss gain −.000031, local BY q=1, opposite signs by season). Copied native-ask diagnostic had 28 games on six dates and unauthenticated timing/depth; no edge or promotion. This is a venue proxy, not measured flight or sleep; actual itinerary/altitude and independent forward testing remain open. [Report](round_650/REPORT.md).


### R651 — P7 / B-MAT-02 matchup proxy: tested-null

Prior offensive turnovers × opponent FTA allowed for NBA winner failed its fixed predictive gate on 2,143 previously exposed 2024–26 games. Copied-price economics are underpowered and lack verified custody, depth and settlement; 0 independent priced forward legs. No promotion. This does not test actual defensive scheme or confirmed lineups. [Report](round_651/REPORT.md).


### Round 653 — P12 prior bench-share variability: partial, fixed proxy tested-null

On 2,143 repeatedly exposed 2024–26 NBA winner games, difference in prior-ten-game bench-minute-share variability missed the fixed predictive gate: pooled paired log-loss gain +.000287 [−.000023, +.000595], local BY q=.252. The 28-game / six-date copied-ask diagnostic cannot establish execution or economics. P12 remains **partial**, not wired; this proxy does not directly measure coach-pull decisions, player floors or current availability. A separately preregistered authentic forward native-ask test remains necessary. [Report](round_653/REPORT.md).


### Round 654 — P3 starter workload fragility: partial, no promotion

A prior-ten short-start frequency × opponent shots interaction produced tiny improvements on exposed 2024–26 starter saves, but its two challenger forecasts overpredicted observed 25+ and 30+ by 11.71 and 10.74 pp. Historical starter selection was retrospective; no feature-matched native economic test or pregame goalie confirmation was available. P3 remains **partial**; require authenticated sources and an independently custodied forward test. [Report](round_654/REPORT.md).


### Round 656 — P10 news-window timing proxy: partial / NEEDS_FORWARD_DATA

A fixed, paired copied-price replay found zero final-hour captures and therefore could not test the news-hour hypothesis. The earlier YES and NO sides both had negative fee-proxy returns with wide date intervals; no news timestamp, depth or execution was authenticated. P10 remains partial. [Report](round_656/REPORT.md).



### Round 657 — P5 extra-period workload: partial, fixed specification NOT_GO

Previous-seven-day extra-period proxy count difference failed its preregistered NBA winner predictive gate on 2,143 exposed 2024–26 games: pooled log-loss gain −.000077 [−.000229,+.000076], local BY q=.604. The copied two-sided 28-game, six-date native-price diagnostic was underpowered and lacks verified execution. P5 remains partial and unwired; authenticated overtime, player floors, travel interactions and fresh native-price forward evidence remain open. [Report](round_657/REPORT.md).



### Round 658 — P4 previous-game missing-minutes share: partial, developmental lead only

Prior missing-minutes share improved a weak margin-only baseline in exposed 2024–26 NBA winner replay (2,143 games; gain +.001537, date CI [+.001066,+.002011], local BY q=.000275). It closely echoes R453's prior missing-shot feature without controlling for it or R470; 28 copied-price games across six dates fail the economic gate. P4 remains **partial**, not wired; current confirmed availability and independent native-price forward evidence remain open. [Report](round_658/REPORT.md).



- **P17 / margin-tail third moment, R659: tested-null for this exact incremental feature on exposed multi-season synthetic spread endpoints; not wired.** Against R555's stronger mean/volatility/win/extreme-count baseline, both pooled log losses worsened and local BY q=1. Native exact-spread forward economics remain unavailable; broader game-line workstream stays partial. [Report](round_659/REPORT.md).



### Round 660 — P9/P10 width proxy: partial / NOT_GO

Two-sided copied NBA quote-width replay fails its preregistered lead gate, n=12/104 games across 9/17 dates per width. Broadly related wide-book testing in R605 was discovered after this round's prereg; this is not independent confirmation. Executable depth, simultaneous availability, news timing and actual fill remain unverified. P9/P10 stays partial; no market or model rule is promoted. [Report](round_660/REPORT.md).


Round 661 P12: **partial / developmental only** — prior lopsided-minus-close bench-minute response improved the exposed 2024–26 winner-model replay, but copied-price winner sample fails the economic gate and is unauthenticated; no forward result or promotion. [Report](round_661/REPORT.md).



### Round 662 — P7 perimeter-efficiency interaction: partial, tested-null

Prior team three-point reliance × opponent allowed conversion failed the fixed exposed-season home-winner predictive gate; copied winner prices were underpowered and unauthenticated. No model or builder rule promoted; P7's broader defender and lineup work remains open. [Report](round_662/REPORT.md).


### Round 663 — P5/P7 status: partial, fixed specification NOT_GO

Rapid venue displacement × opponent forced-turnover pressure failed the exposed historical predictive gate (2,143 games, gain +.000061 [−.000136,+.000260], local BY q=.9905). Copied winner-price sides were 28 games / six dates with unauthenticated timing, depth and settlement. No promotion; P5 remains partial and unwired. [Report](round_663/REPORT.md).

### Round 665 — P4/P7 vacancy × opponent steal rate: partial developmental lead

Persistent missing shot share × prior opponent steals per estimated possession improved an exposed historical nonmarket NBA winner baseline over 2,143 games, but the 26-game copied-price check favored the market and lacked authenticated execution. P4/P7 remain partial and not wired; confirmed availability and independently custodied native-price forward testing remain open. [Report](round_665/REPORT.md).

- Round 666, P9/P10 forecast-pair coherence: tested-null on 116 exposed paired NBA props; YES + NO model probabilities already equal one, and copied-quote economics miss date and authentication gates. No promotion; independent prequote custody and sized native quotes remain necessary. See `round_666/REPORT.md`.

### Round 667 — P17/P7 three-point reliance × opponent turnover pressure: partial, tested-null

The fixed prior-ten interaction failed both synthetic NBA alternate-spread developmental gates on 2,143 previously exposed 2024–26 games. The 26-game / six-date copied winner-price comparison lacks authenticated timing, size and settlement and misses its sample gate. No independent native-priced spread economics or promotion. Broader P17/P7 work remains partial; genuine style, lineup and news measures remain open. [Report](round_667/REPORT.md).


### Round 668 — P7/P17 pace mismatch × three-point reliance

**Partial / tested-null for fixed development specification.** Synthetic total >215.5 and >235.5 each failed the predeclared historical gate on exposed 2024–26 seasons. Estimated team pace and 3PA share are box-score proxies; authenticated exact-side Kalshi total asks and independent forward settlement remain untested. No model promotion. The selected Nov 28 NHL points archive reconciliation is a separate post-hoc lead needing a new preregistered forward cohort. [Report](round_668/REPORT.md).

### Round 669 — P12/P7 rotation concentration × opposing foul tendency

**Partial / tested-null for this exact historical specification.** Previous-ten player-minute HHI × opponent personal fouls per possession missed both synthetic spread predictive gates; the copied winner-price diagnostic fails the economic gate and lacks authenticated execution. Broader P12/P7 remains partial; actual lineup, foul-out, ref and forward native-market evidence remains open. [Report](round_669/REPORT.md).

### Round 670 — P7/P17 passing × opposing block pressure

**Partial / tested-null for this exact developmental specification.** Prior-ten assist/FGM × opposing blocks/estimated possession failed both synthetic spread predictive gates on repeatedly exposed 2024–26 NBA games. The 26-game copied-winner screen is unauthenticated and fails its economic sample/multiplicity gates. No promotion; confirmed lineups, tracking-based features and native-price forward replication remain open. [Report](round_670/REPORT.md).

### Round 671 — P4/P7 persistent shooter vacancy × opposing foul rate

**Partial / developmental lead only.** This fixed interaction improved an exposed historical NBA winner baseline in pooled 2024–26 data, but the newer-season interval spans zero and both copied-price sides fail economic gates. Not wired or promoted; confirmed current availability, true matchup measures and independently custodied native-price forward evidence remain open. [Report](round_671/REPORT.md).

### Nightly deep 2026-11-30 — crease-clearance × rebound exposure (new lead, untested)

A goalie's tendency to yield live rebounds may interact with an opposing skater's rebound-shot share differently when that skater's own line tends to sustain net-front recoveries against the defending pair. This is a separate, still more granular extension of the registered goalie × skater interaction, not a measured effect. Require prequote line/defender and event-receipt custody, prior-only rate shrinkage, a fixed additive baseline, native SOG asks and a chronological forward test with correction; the feature may add no information after goalie, skater role and price. No result or promotion is claimed. See `research/nightly_deep_2026-11-30/EXPERIMENT_PREREG.md`.

### Round 672 — P5/P17 altitude × visitor pace: partial, fixed interaction tested-null

The synthetic NBA total tails failed both exposed developmental gates; native same-line asks, custody and settlement were unavailable. P5 and P17 remain partial; no promotion. [Report](round_672/REPORT.md).

### Round 673 — P8/P17 crew whistle × turnover environment: partial, fixed interaction tested-null

The two synthetic NBA total-tail forecasts did not meet the exposed chronological developmental gates (2,124 games; both pooled date CIs include zero; local BY q=1). Exact-line Kalshi asks, depth, prequote custody and settlement were unavailable; crew publication timing was unverified. P8 and P17 remain partial and unwired; no promotion. [Report](round_673/REPORT.md).

### Round 674 — P4/P7 persistent shooter vacancy × opponent offensive rebounds

**Partial / developmental lead only.** The fixed interaction improved an exposed historical NBA winner baseline in both 2024–26 seasons, but 26 copied price pairs fail the economic sample and significance gates and +1¢ stress is negative. P4/P7 remain partial and unwired; current availability, quote size, timing and final settlement need prospective independent proof. No promotion. [Report](round_674/REPORT.md).

### Round 676 — P5/P17 altitude × visiting three-point attempt share

**Partial / tested null on exposed developmental data.** Both synthetic total endpoints fail prespecified predictive gates; exact-line native economics unavailable. A team-level prior shot-mix proxy and altitude venue are not direct measures of travel or fatigue. No promotion. [Report](round_676/REPORT.md).

### Round 677 — P4/P7 shooter vacancy × opposing blocks

**Partial / developmental lead only.** Exposed 2024–26 home-winner replay improved a nonmarket baseline, but the 26-game copied-price screen fails both economic sides and lacks authenticated timing, depth and finality. The vacancy and rim-protection variables are proxies, not confirmed scratches or tracking data. No promotion; an independently custodied native-price forward test remains necessary. [Report](round_677/REPORT.md).

### Round 678 — P7/P17 free-throw pressure × pace: tested-null, still partial

On repeatedly exposed 2024–26 NBA development seasons (2,143 games), the pregame box-derived free-throw × pace interaction did not pass either preregistered total-tail gate; local BY q=1 for both. No independently custodied exact-side native asks, depth and final settlements were available, so economics remain unknown and no model was promoted. This is not a referee or confirmed-lineup feature. [Report](round_678/REPORT.md).

### Round 679 — P3 / B-INJ-02 status: partial; defensive volatility proxy tested-null
Prior-ten game-to-game team goals-allowed standard deviation did not pass either ≥4 or ≥5 goal developmental gate in exposed 2024–26 NHL seasons. It does not identify the target starter or confirm a backup, and no eligible native-ask economic test was completed. Confirmed-goalie and news-lag hypotheses remain open; no model promotion. See `round_679/REPORT.md`.

P8/P12, B-MAT-04 update (round 681): **partial**; the narrow last-five player foul-exposure copied-ask screen is **tested-null** against its fixed lead gate (only nine high-exposure pairs, no independent execution). Actual referee crews, matchup assignments and prospective native-ask economics remain untested. [Report](round_681/REPORT.md).

### P5 / B-TRAV-01–02 update (round 682)

**Partial; exact cumulative venue-mileage specification tested-null, not wired.** Multiseason chronological replay missed its predictive gate; the copied native-ask comparison missed the 30-game/20-date gate and cannot establish execution. Travel itineraries, player-level fatigue and independent prospective evidence remain open. [Report](round_682/REPORT.md).

### Round 683 — P17/P12 prior blowout exposure: partial, fixed specification tested-null

Prior-ten team blowout-frequency differential failed the NBA winner predictive gate in both exposed historical evaluation seasons: pooled gain −.000206 [−.000622,+.000216], local BY q=1, 2,143 games. The copied 28-game winner-price diagnostic fails its size and date gates and lacks authenticated execution. P17/P12 remain partial and not wired; this is not an alt-spread or player-minute test. [Report](round_683/REPORT.md).

### Round 685 — P11 weather × kicking opportunity: partial, fixed specification tested-null

Archived outdoor-game wind and wind × prior 40+ kicking opportunity failed the prespecified chronological developmental gates for both 40+ makes and attempts. Weather vintage and kicker availability were not authenticated and no native-price forward economics were assembled. No model or ticket rule promoted; forecast-time weather and contract-specific prospective testing remain open. [Report](round_685/REPORT.md).

### Round 686 — P4/X-11 receiving-floor target competition: partial, fixed specification tested-null

Prior largest-other-recipient target share and its interaction did not pass either 10+ or 20+ receiving-yard predictive gate in the exposed 2024–25 replay. This is not target-game confirmed teammate absence, same-team joint calibration or a native-price economic test. P4/X-11 remain partial and unwired; see [report](round_686/REPORT.md).

### Round 687 P5 / X-02 status — partial, tested-null

Rapid prior-low-altitude venue to Denver/Utah on 1–2-day rest did not improve winner prediction in either exposed 2024–26 replay season (2,143 games; pooled log-loss gain −.000310, 95% date CI [−.000853,+.000239], local BY q=1). Only one of 28 copied-price games had a nonzero altitude indicator; independent prequote-sized native asks and final settlements are missing. P5/X-02 remains partial and unwired; actual travel, acclimatization and prospective economics remain open. [Report](round_687/REPORT.md).

### Round 688 — P3 / B-INJ-02: partial, no validated goalie edge
Prior recorded goalie rotation × attack form failed both fixed exposed-season scoring gates. Mixed historical starter definitions make this only sensitivity evidence, not a confirmed-goalie test. Obtain authenticated prequote starter and news receipts, native asks and independent finality before an economic claim. No model promotion. [Report](round_688/REPORT.md).

### Round 689 — P17/P7 foul-pressure matchup: partial, fixed specification tested-null

Prior-team FTA rate × opposing conceded-FTA rate did not meet the preregistered BY gate for NBA winner prediction on exposed 2024–26 seasons (2,143 games; q=.1614). Two copied-price sides have 28 overlapping games, unauthenticated execution and wide intervals. This is not referee assignment, tracking-based rim pressure, an independent prospective market test or a validated edge. P17/P7 remain partial and unwired. [Report](round_689/REPORT.md).

### Round 690 — P7 opponent shot-block rate × NBA three-point floors: partial, developmental lead only

Prior-ten opponent blocks / opponent two-point attempts added a tiny, same-sign predictive improvement for 1+ made threes across exposed 2024–26 seasons (pooled LL gain +.00000777 [+.00000298,+.00001245], local BY q=.00465), but worsened 2+ prediction (−.00005860). The 1+ result is a selected development lead, not independent OOS evidence, a tested Kalshi price edge, a rim-protector measurement or a promoted model. P7 remains partial; independently time-stamped player availability, feature forecasts, exact side/size/fees and final settlements are required. [Report](round_690/REPORT.md).

### Round 691 — P12 individual blowout-minute sensitivity: partial, developmental lead only

Prior 20-appearance close-versus-blowout minutes improved the 20+ minute predictive baseline on exposed 2024–26 seasons (pooled gain +.000617, 95% date CI [+.000149,+.001089], local BY q=.036); 30+ failed. Primary 20-game copied-price screen selected zero; an adaptive 10-game follow-up found no qualifying economic cell across 109 paired props / 17 dates and lacked authenticated depth, custody and settlement. This is a final-margin proxy, not actual coach decisions or independent OOS evidence. P12 remains partial and unwired; preregister a genuine forward prop/void test before promotion. [Report](round_691/REPORT.md).

- Round 692 — P7/P12 individual prior foul rate per minute: **partial, retrospective null**. Four predeclared YES/NO × high/low fee-proxy cells all failed sample and economic gates; no authenticated forward ask/settlement chain and no promotion. [Report](round_692/REPORT.md).

- Round 693 — P4 missing-teammate personal-foul burden vs NBA points: **partial, fixed specification NOT_GO**. Neither historical predictive endpoint nor any copied-price high/low × YES/NO cell met the preregistered gates; target-game confirmed availability and independent priced forward tests remain open. No promotion. [Report](round_693/REPORT.md).

### Round 694 — P17 partial, fixed dispersion split tested-null

For NBA synthetic total tails, matchup-imbalance-specific training residual sigmas did not improve the preregistered exposed 2024–26 evaluation (pooled baseline-minus-challenger LL −.0000067, date CI [−.0000944,+.0000820]; local BY q=.942). A separate 26-game copied winner-price screen cannot prove execution, and is not a total-market test. P17 remains partial, not promoted; native exact-rung prospective economics remain open. [Report](round_694/REPORT.md).


### Round 695 — P5 same-arena consecutive away games: partial, fixed specification NOT_GO

The visitor's repeated scheduled arena did not pass its historical NBA winner predictive gate on 2024–26 exposed seasons (2,143 games, 64 repeats, pooled baseline-minus-challenger LL +.000048 [−.000051,+.000145], local BY q=1). Zero repeat-arena games in 28 copied-price matches, so no feature-specific native-price inference. P5 remains partial and not wired; true travel and independent, timed exact-side prices remain open. [Report](round_695/REPORT.md).


### Round 697 P4/P7 status — partial, exposed-development lead

The prior minutes-ranked bench-scoring share × opposing prior steal-rate interaction met its fixed two-season predictive development gate, pooled gain +.000305 [+.000191,+.000421] over 2,143 repeatedly exposed games. The 26-game / six-date copied winner-price comparison favored the market on log loss, failed its economic gates and did not authenticate depth or settlement. No feature is promoted; prospectively confirmed lineups, prequote forecasts and native execution/settlement remain needed. [Report](round_697/REPORT.md).


### Round 698 — P12 signed prior blowout response: partial; this specification tested-null

Distinguishing prior large wins from losses did not improve either conditional 25+ or 30+ player-minute predictor in the two exposed 2024–26 seasons (31,061 appearances); pooled baseline-minus-challenger gains −.00000114 and −.00000030. The separate 117-pair NBA points replay is not feature-matched and lacks verified custody, size or settlement. Broader P12 remains **partial**, unwired and unproven against actual asks. [Report](round_698/REPORT.md).


### Round 699 — P3/P7 NHL shot-pressure interaction

Partial, tested-null and unwired: opponent prior-ten shots-allowed volatility × own prior-ten shot volume failed both exposed NHL scoring-tail development gates. This proxy is not confirmed goalie news or a feature-matched native-price test; those remain open. No model promotion. [Report](round_699/REPORT.md).


### Round 701 — P17 alternate-spread margin asymmetry: partial, tested-null

Prior-ten signed squared margin deviations did not improve either fixed alternate-spread target in exposed 2024–26 replay (2,143 games, both pooled date CIs cross zero, BY q=1); no independently custodied feature-matched native-ask economics. Retire this fixed specification; P17 remains partial and unwired. [Report](round_701/REPORT.md).


### Round 702 P5 — partial, fixed cumulative-travel interaction tested-null

Away-minus-home scheduled travel over the prior three venue transitions interacted with compressed rest did not improve the NBA winner baseline consistently across two exposed evaluation seasons (pooled gain −.000359 [−.002204,+.001511], 2,138 games, BY q=1). The 11-game copied winner-price screen lacks authenticated depth and settlement. P5 remains partial and unwired; exact itinerary, participant availability and independent native-price tests remain open. [Report](round_702/REPORT.md).


### Round 703 P4/P7 status — partial, unwired
Reserve scoring dependence × opponent foul pressure passed the repeatedly exposed historical winner-forecast development gate but failed the small unauthenticated copied-price economic gate. No independent Kalshi forward validation or confirmed teammate-out feature; P4 and P7 remain partial. See [round 703](round_703/REPORT.md). Do not repeat the same specification as an independent test.


### Round 704 — P4/P7 reserve scoring × opposing offensive rebounding

Status: **partial; development predictive lead, economic NOT_GO; not wired.** Two repeatedly exposed seasons improved pooled home-win log loss by .000290; 26 copied-price games fail the preregistered sample gate and do not establish execution. Needs an independent prequote native-ask forward cohort. [Report](round_704/REPORT.md).


### Round 705 P17 — partial; period-margin swing tested-null

Prior regulation second-half minus first-half margin did not pass either fixed NBA alternate-spread development gate on 1,985 repeatedly exposed 2024–26 games; seasonal signs disagreed and both pooled date intervals crossed zero (local BY q=1). Strict team-label and score matching excluded 354 source games. Exact-rung prequote forecasts, native sized asks and independent forward settlement remain unavailable. P17 remains partial and unwired. [Report](round_705/REPORT.md).


### Round 706 — P12 halftime-blowout minutes: partial, developmental lead

Prior individual minutes deviations in first-half blowouts gave tiny positive log-loss gains for 25+ and 30+ minutes in two previously searched 2024–26 seasons; it is a historical proxy conditional on participation, not observed coach behavior. Independent feature-specific native-sized asks and settlements are missing; no edge or promotion. P12 remains partial and unwired. [Round 706](round_706/REPORT.md).


### Round 707 — P3/P7 team conversion versus concession: partial, fixed interaction tested-null

The prior-ten NHL shooting-conversion × opponent goals-allowed-per-shot interaction failed the two-season predictive development gate; tighter post-hoc optimizer tolerance nearly erased the 5+ replay gains. This is not a confirmed starter or an independent native-price economic test. P3/P7 remain partial and unwired. [Report](round_707/REPORT.md).


### Round 708 — P12 halftime lead/deficit response

25+: NOT_GO, 30+: NOT_GO in exposed historical replays; feature-matched forward economics unavailable, P12 remains partial and unwired. [Report](round_708/REPORT.md).


### Round 709 — P7 NHL missed-shot interaction: tested-null, partial

Team prior-ten missed-attempt fraction × opponent prior-ten forced-miss fraction failed both scoring-tail gates on exposed seasons; forecast custody, native prices, execution and prospective economic performance are unproven. Keep P7 open for independent matchup features, no promotion. [Report](round_709/REPORT.md).


### Round 711 — P4/P7 reserve-turnover matchup: partial, unwired

Exposed historical winner replay yielded a predictive development lead for reserve turnover main effect plus opponent-steals interaction, but the 26-game copied-price screen fails sample/date gates and lacks verified execution. This is not a confirmed teammate-out feature or an independent edge; P4/P7 remain partial and unwired. [Report](round_711/REPORT.md).


### Round 713 — P7 NHL physical pressure × blocking: partial, fixed specification tested-null

Prior-ten opponent hits, blocks per opposing shot attempt and their interaction did not pass the preregistered two-season team-goals 4+/5+ predictive gates on previously exposed 2024–26 replay. No feature-specific independently custodied native-ask forward evaluation; no promotion. Broader P7 remains partial. [Report](round_713/REPORT.md).


### Round 714 — P5 NBA short-rest travel interaction: tested-null, partial coverage

Prior-venue distance and eastward time-zone shift on back-to-backs worsened game-winner LL in both reused 2024–26 seasons. Native-ask forward test absent; actual itineraries, altitude, 3-in-4s, player floors and game totals remain untested by this specification. See [R714](round_714/REPORT.md). No promotion.


### Round 715 — P7 NBA playmaking vs disruptive defense: partial, fixed specification tested-null

Prior-ten team assist share, opponent steal rate and their interaction failed the two-season predictive gate; the copied winner-price sample was 26 games, six dates, with unauthenticated execution. No independent native-ask edge or model promotion. Team aggregate proxy does not close P7 granular defender, scheme or lineup work. [Report](round_715/REPORT.md).


### Round 716 — P7 rebound/shot-block matchup: tested-null in this specification

The prior-ten team offensive-rebound and opponent-block-rate interaction failed the fixed developmental gate on reused seasons and lacks an independently custodied native-ask test. Do not promote or repeat unchanged; P7's broad matchup family remains partial. The additional foul-pressure specification also failed and overlaps R492/R524. Full details: `round_716/REPORT.md`.


### Round 717 — P4 × P5: partial, developmental lead only

Prior missing-shot share × >=3 calendar-day gap gave pooled exposed NBA winner log-loss gain +.000088 [+.000024,+.000153], local BY q=.039, with positive point gains in both reused seasons. The 26-game copied winner-price diagnostic is unauthenticated and failed its economic sample gate; no feature, rule or ticket is promoted. P4/P5 remain partial; verified target-game availability and prequote-custodied native asks are open. [Report](round_717/REPORT.md).


### Round 718 — P7/P12 rotation turnover share × opponent steals: partial, developmental lead only

Prior-ten outside-top-five-minutes turnover share × opponent steal rate showed a tiny positive gain in each of two exposed NBA seasons relative to baseline main effects (pooled LL +.000087 [+.000034,+.000142]; local BY q=.0143). The copied 26-game price sample failed its economic minimum and lacks authenticated execution. Status **partial / not wired**; next requires an independent prospective native-ask cohort. [Report](round_718/REPORT.md).


### Round 719 — P7 NHL attacking hits × opponent blocking: tested-null

The specific prior-ten-game count interaction fails its fixed predictive gate on reused 2024–26 seasons. This does not establish causal physicality, forechecking, goalie status or an executable market edge; P7 remains partial and unwired. [Report](round_719/REPORT.md).


### Round 721 — P4/P7 prior missing-shot share × opponent turnovers: partial developmental lead

On exposed 2024–26 replay, the fixed interaction beat the historical baseline in both seasons and passed the local pooled predictive gate, but has no independently custodied native-ask forward test. Opponent turnover rate is a proxy, not actual transition plays, and prior absence is not a confirmed scratch. P4/P7 remain partial and unwired; no promotion. [Report](round_721/REPORT.md).


### Round 722 — P5 / B-TRAV-01 and B-TRAV-02 status: tested-null for this specification

Two-hop scheduled-venue distance × compressed prior two games failed its two-season developmental predictive gate. It is a schedule proxy, not verified travel, and its native-ask economic evidence remains untested. Do not generalize this null to other travel specifications or mark it wired. See [report](round_722/REPORT.md).

### Round 723 P12 status — partial, historical lead, not wired

Player-specific prior large-margin minutes susceptibility improved a fixed NBA conditional-on-playing 30-minute classifier in both previously exposed 2024–25 and 2025–26 seasons; a post-hoc stronger minutes baseline reduced the gain. Final margin is a proxy, not verified coach-pull behavior; DNP and contemporaneous injury/lineup information, independent forecasts and executable native-ask economics remain open. No model, builder or ticket promotion. [Report](round_723/REPORT.md).

### Round 724 — P4/P12 scoring-share volatility

Fixed prior-20 player points-share volatility added to a recent-points, attempts and role baseline passed a numerical historical development gate in two reused seasons, but the absolute log-loss gains were only +.0000046 / +.0000048. Post-hoc weaker regularization yields substantially better baselines and both feature-gain intervals cross zero. No independently custodied feature-specific sized native-ask or settlement test; no model, ticket or selection rule promoted. Keep the wider role/lineup family open; do not repeat this exact specification on the same years. [Report](round_724/REPORT.md).

### Round 725 — P7/P17 NHL shot-volatility matchup: tested-null for this specification

An attacking team's prior-ten shots-on-goal standard deviation × opponent's prior-ten shots-allowed standard deviation did not pass either two-season team-goal tail developmental gate; all four local BY q=1 on reused seasons. This is a box-score proxy with no independently custodied feature-specific sized native-ask economic test. P7/P17 remain partial and unwired; no promotion. [Report](round_725/REPORT.md).

### Round 726 — P4 lagged teammate absence workload: tested-null at the fixed gate

Prior-ten-game workload missing from the immediately previous roster was tested as a lagged proxy for NBA lineup redistribution on 2024–25 / 2025–26 scoring attainment conditional on appearance. LL gain +.000129 / +.000199, BY q .0613 / .0276; the fixed two-season gate failed. These seasons are exposed; current lineup, injury, DNP and native-priced independent OOS evidence are absent. No model promotion. See [round 726](round_726/REPORT.md).

### Round 727 — P1 low receiving floors: long-catch share tested-null

Prior-three-game 10+ yard catches per reception worsened 10+ and 20+ individual receiving-floor log loss in both previously exposed 2024 and 2025 seasons; all local BY q=1. Conditional on recorded current player, with no independently custodied and priced forward test; not a model promotion or proof of contract economics. Related pair air-depth work already used some of the same seasons. [Report](round_727/REPORT.md).

### Round 728 — P3 goalie efficiency × opponent shots: partial, no market proof

The specified exposed historical replay passed its local development gate, but forecasts overpredicted >=25 and >=30 saves by 11.16 and 10.28 percentage points. Centering the interaction post hoc reduced pooled log-loss gains by >99%, indicating strong ridge-parameterization sensitivity. Goalie identities are retrospective; no confirmed-starter forecast, native-ask economic test or promotion. P3 remains partial and unwired. [Report](round_728/REPORT.md), prereg `f0d2958a0`.

### Round 729 — P4/X-11 rival target concentration: partial, tested-null

The previous-three-game non-focal WR/TE squared target-share concentration failed both two-season predictive development gates for 10+/20+ receiving-yard floors on exposed 2024/2025 seasons. A fixed saved-ask replay had only four paired sides per endpoint across two games on one date; quote depth, final settlement and execution were unauthenticated. No promotion. P4 remains partial: authenticated current lineup shocks and independent forward native-price testing remain open. [Report](round_729/REPORT.md).

### Round 730 — P5 compressed timezone direction reversal: partial, tested-null

The home-minus-away flag for two opposing arena time-zone shifts within four calendar days failed its fixed historical NBA winner gate; pooled LL gain +.000515 [−.000251,+.001312], BY q=1. The 26-game copied-price replay cannot establish execution or economic advantage. Time-zone direction is an itinerary proxy, not actual travel or sleep. P5 remains partial; fresh custody and native forward pricing remain open. [Report](round_730/REPORT.md).

### Round 731 — P12 blowout response for points floors: partial, no promotion

The fixed 10+ NBA points prediction failed its developmental gate. The 20+ numerical gain in repeatedly exposed seasons was penalty-sensitive: scaling the added response feature by 10 changed pooled gain from +.000230 to −.000034. The feature lacks independently custodied forecasts, sized native asks and settled economics; P12 remains partial, not wired. [Report](round_731/REPORT.md).


### Round 732 — P3 goalie workload × short recovery: tested-null, not promoted

Prior team starter shot workload × next-game short recovery failed both standardized predictive gates on exposed 2024–26 seasons; no matched native goalie ask or confirmed pregame starter. Real goalie-specific fatigue and a prospective ask test remain open. See round_732/REPORT.md.

### Round 733 — P7 rebound-share × missed-shot opportunity: tested-null, not promoted

Prior player defensive-rebound share × opponent prior missed shots failed both 5+ and 10+ historical floor gates in repeatedly exposed 2024–26 development. A separate two-sided NBA rebound saved-price diagnostic lost after fee proxy and was not feature matched. No sized-ask prospective test or model change. [Round 733](round_733/REPORT.md).

### Round 734 — P12 rotation continuity × bench share: tested-null, not promoted

NBA home-winner historical development, 2,143 repeatedly exposed 2024–26 games: pooled baseline-minus-challenger LL −.000009 [−.000067,+.000048], BY q=1; seasonal gains disagree. Feature-matched native ask and independent post-prereg settlement unavailable. P12 remains partial and unwired; lineup availability, coach decisions and fresh OOS market economics remain open. [Report](round_734/REPORT.md).

### Round 735 — P5 altitude and compressed recovery: partial, developmental test failed

Arena-proxy away three-in-four × Denver/Utah interaction missed its preregistered CI and local multiplicity gates on already exposed historical seasons. Real flight, recovery, quote depth and independent settlement remain unverified. Economic evaluation NEEDS_FORWARD_DATA; do not promote. See round_735/REPORT.md.

### Round 736 — P17 shooting × rebound weakness on NBA total tails

P17 remains partial; this fixed box-proxy interaction is tested-null for improvement in the exposed 2024–26 developmental seasons (>210.5 and >240.5 both worse). Feature-matched, independently custodied Kalshi total asks and settlement remain untested. No builder or model promotion. [Report](round_736/REPORT.md).

### Round 737 — P4 creator-vacancy robustness, partial / tested-null

R501's prior-game creator-vacancy interaction was re-tested with training-standardized ridge predictors on exposed 2024–26 NBA 3+/5+ assists. Neither cleared its seasonal, interval or BY gates; the 5+ pooled gain was +.00000089 [−.000358,+.000358], q=1. This changes all penalty geometry, so it does not isolate the added feature's scaling. P4 remains partial and unwired: target-game confirmed absence, participant/void treatment, prequote custody and matched sized native asks remain open. [Round 737](round_737/REPORT.md).

### Round 738 — P3 goalie shot volatility × early exit, partial / tested-null

The standardized interaction missed both preregistered developmental gates in previously searched 2024–26. Zero independently priced feature-specific legs; P3 confirmed goalie/news lag remains partial and unwired. [Report](round_738/REPORT.md).

### Round 739 — P7 player steal opportunity, partial / tested-null

Player prior steal share × opposing prior turnovers worsened 1+/2+ steals-floor forecasts in both repeatedly exposed evaluation seasons. This is not a verified native Kalshi market, a confirmed defensive matchup, or a priced forward test. P7 remains partial, not wired. [Report](round_739/REPORT.md).

- **R741 P7 — partial / tested, no promotion:** prior rebound share × opponent missed shots; preregistered exposed 10+ LL gain did not survive post-hoc penalty-geometry sensitivity. No independent sized-ask economic test. See [round 741](round_741/REPORT.md); does not complete P7's defender/on-off matchup agenda.

**R742 P12/P7 — partial / fixed matchup tested-null:** residualized historical player foul rate × opponent free-throw pressure failed 6+ and 10+ rebound development gates on exposed 2024–26 data; no authenticated feature-matched priced forward test or promotion. True foul trouble, individual matchup and prequote execution remain open. [Report](round_742/REPORT.md).

- **R743 P17/P7 — partial, fixed interaction tested-null:** historical three-point attempt share × opponent FTA allowed failed both NBA synthetic-total development gates in 2,143 exposed games; pooled LL gain −.001064 / −.000903, local BY q=1. Native-ask independent economics unavailable; no model promotion. [Report](round_743/REPORT.md).

### Round 745 — P5 / B-TRAV-02 homecoming: partial, fixed test failed

First home game after at least three consecutive prior road games did not improve home-winner log loss in both exposed evaluation seasons; pooled gain −.000177 [−.000736,+.000373], 2,110 games, local BY q=1. A 26-game copied-price replay has no authenticated liquidity or settlement and fails the economic sample gate. This specification is tested-null; P5 remains partial and unwired. Exact schedule completeness, travel and independent priced forward evidence remain open. [Report](round_745/REPORT.md).

### Round 746 — P4/P7 / B-INJ-01 rebound vacancy × opposing missed FGs

**Partial / tested-null development:** on repeatedly exposed 2024–26 box histories the interaction failed both 6+ and 10+ rebound developmental gates (BY q=1); 30,895 conditional appearances, 2,143 games. Prior-game absence is not a verified target-game scratch. Feature-matched independent native-ask economics remain untested; no promotion. See [report](round_746/REPORT.md).

### Round 747 — P7 / B-MAT-02 player block share × opponent shot mix

**Partial / tested-null development:** player block share × opponent three-point attempt share failed both fixed 1+/2+ block predictive gates on 29,164 exposed 2024–26 appearances. Feature-specific independent native ask and settlement evidence is unavailable; no promotion. This is a box-score proxy and does not close the broader granular matchup family. See [report](round_747/REPORT.md).


**R748 P12 — partial / this variant tested-null:** Prior 20-appearance final-margin minutes response worsened NBA 10+ and 20+ points-floor LL on exposed 2024–26 seasons. This is a respecification close to R731, not a fresh mechanism. Feature-matched native ask, independent settlement and economic results remain unavailable; P12 remains partial and unwired. [Report](round_748/REPORT.md).


P18: partial; creator 4+ assists / teammate 20+ points pair-specific co-appearance joint adjustment NOT_GO on exposed chronological replay. No native combo fill or independent forward proof. See round_749/REPORT.md.


### Round 750 — P17/P7 partial, turnover-pressure synthetic totals NOT_GO

The prior team turnover × opposing steal interaction failed both synthetic NBA total development gates in 1,489 repeatedly exposed 2024–26 games. This is not a transition measurement or a feature-specific native-ask test; P17 remains partial and no rule is wired. [Report](round_750/REPORT.md).


### Round 751 — P4/X-05 partial, injury-news proxy tested-null

The fixed NBA points teammate OUT/doubtful news plus unchanged-quote proxy gave 21 exposed game pairs; YES / NO fee-proxy ROI −62.07% / +27.03%, but NO replay was −1.48% on three games and NO depth absent for all 21. No fixed development gate passed. P4/X-05 remain **partial, not wired**: verify first-seen clocks, player identity and actual two-sided priced depth, then test an independently frozen forward cohort. [Report](round_751/REPORT.md).


### R753 — P12/P7 bench second chances: partial, fixed interaction NOT_GO

A ten-game lower-minute-unit offensive-rebound volume × opponent allowed-offensive-rebound share worsened NBA synthetic total-tail forecasts in both exposed 2024–26 evaluation seasons; n=1,489 pooled, no matched feature-specific native-ask test. No promotion; independently timed unit, lineup and quote evidence is still required. [Report](round_753/REPORT.md).


### R754 P5 status — partial, developmental null

Prior extra-period team-minute proxy × next-day venue travel worsened both exposed 2024–26 NBA winner forecasts; NOT_GO for this fixed interaction. P5 remains **partial** because actual travel, prequote custody and feature-matched native execution have not been independently tested. See [R754](round_754/REPORT.md). Do not repeat this fixed historical specification as fresh proof.


### R755 P7/P17 — turnover versus shot-block matchup: partial, fixed specification NOT_GO
The prior-ten offense turnover rate × opponent block rate interaction failed both exposed 2024–26 synthetic NBA total-tail predictive gates (1,489 games). Forecast custody and exact priced native-ask economics remain untested; the broader matchup and game-line families remain open. No promotion. [Report](round_755/REPORT.md).


### Round 756 — P7/P17 shot mix and conceded rebounds: partial, fixed specification NOT_GO

NBA prior-ten three-point attempt share × opponent conceded offensive rebound share worsened both synthetic total-tail forecasts on exposed 2024–26 evaluation seasons, n=1,489. The separate copied-ask economic screen did not price this feature; no independent forward edge or promotion. The wider matchup and game-line workstreams remain open. [Report](round_756/REPORT.md).


### Round 757 — P5 / P12 partial, tested-null

A prior rotation-concentration × compressed-travel specification worsened NBA winner log loss in both exposed 2024–26 seasons. The 26-game copied-price comparison is underpowered and unauthenticated. P5 and P12 remain partial and unwired pending actual travel/availability, prequote forecast custody and independent native-priced settlement. [Report](round_757/REPORT.md).


### Round 759 — P8 status: partial, fixed dispersion tested-null

A prior crew free-throw-dispersion addition failed both exposed NBA total-tail predictive gates (n=2,124; pooled gains +.000069 and −.006186). This is a noisy box-score proxy, not causal officiating evidence; exact-line native priced forward economics remain unavailable. P8 remains partial, not wired. [Report](round_759/REPORT.md).


### Round 760 P7/P17 — foul pressure × opponent steals: partial, fixed specification NOT_GO

Prior-ten FTA/FGA × opponent steals per estimated possession worsened both exposed NBA synthetic total forecasts (n=1,489). This is a box proxy, not causal transition or an independently priced native-ask test. P7/P17 remain partial; no promotion. [Report](round_760/REPORT.md).


### Round 761 — P7 / P12 reserve shooting × blocks: partial, fixed specification NOT_GO

Prior-ten lower-minute three-attempt share × opponent block rate worsened NBA winner forecasts in both exposed 2024–26 seasons, n=1,489. The copied 18-game price screen is underpowered and lacks authenticated size and execution. The broad matchup/rotation families remain partial; no feature is wired or promoted. [Report](round_761/REPORT.md).


### Round 762 P3 status — partial, shot-volume × save-efficiency interaction NOT_GO

The fixed historical starter-saves interaction failed both developmental gates; season gains disagreed in direction. This was a team history proxy, not a confirmed target starter. P3 remains partial and not wired pending confirmed-starter, independently custodied, native-priced forward evidence. [Report](round_762/REPORT.md).


### Round 763 P5 / P12 — partial, tested-null
Previous-game top-five rotation share × next-day venue distance failed the preregistered 2024–26 exposed-season prediction gate; independent exact-ask forward economics remain untested. Venue distance and historical rotation are proxies. See [report](round_763/REPORT.md).


### Round 764 backlog update — P12/P5 bench scoring × opponent compressed travel

Tested-null in repeatedly exposed 2024–26 developmental NBA winner history, not independently wired or promoted. Pooled baseline/challenger log loss .623396/.623546; opposite seasonal gains and BY q=1 fail the preregistered gate. Exact native-price forward economics remain unavailable. [Report](round_764/REPORT.md).


### Round 765 — P3/P7 goalie efficiency and shot volatility: partial / tested-null in exposed development
NHL team prior-starter save efficiency × opponent shot SD failed both historical saves thresholds (4,418 sides, q=1); confirmed starting-goalie and independent native-priced forward tests remain uncompleted. No feature promoted. [Report](round_765/REPORT.md).


### Round 766 P7/P17 — partial, fixed interaction NOT_GO

Prior-ten scoring SD × opponent turnovers failed both exposed NBA synthetic total-tail predictive gates; no feature-specific independently custodied native-ask forward economics. The broader matchup and game-line workstreams remain partial, not wired. [Report](round_766/REPORT.md).

### Round 767 P4/P12 status — partial, tested-null

Previous-game missing-shot share × minutes-ranked reserve scoring share worsened home-winner forecasts in both exposed 2024–26 development seasons; 18 saved-price games across six dates are too sparse and unauthenticated for a native-price conclusion. P4 and P12 remain **partial, not wired**; a confirmed prequote target-game availability feed and independent native-ask cohort remain open. [Report](round_767/REPORT.md).

### Round 769 — P7/P17 / B-MAT-02 matchup: partial, tested-null in exposed development

The ten-game box-score offensive-board × opponent defensive-board rate interaction failed the historical winner prediction gate in both 2024–26 seasons. The copied-ask screen (18 games, six dates) lacked verified native size, prequote custody and finality and did not reach its preregistered inference thresholds. No independent Kalshi economic test or promotion; detailed report: `round_769/REPORT.md`.

### Round 770 — P5 rapid time-zone reversal: partial, tested-null

Recorded-venue reversal intensity did not clear its historical developmental lead gate: pooled home-winner LL gain +.000489 [−.000321,+.001308], local BY q=1; three copied winner-price games cannot establish execution or economics. P5 remains partial and unwired; actual itinerary, exact forecasts and future native-price evidence are still open. [Report](round_770/REPORT.md).

### Round 771 — P4/B-INJ-01, partial: historical assisted-offense interaction
Lagged previous-game missing-shot share × team assisted-FG share passes a tiny local development gate on exposed 2024–26 winner outcomes; not confirmed target-game absences, native-priced forward evidence or a model promotion. Saved-price sample 18 games / six dates fails economic gates. See [report](round_771/REPORT.md).


- Round 773 — **P7 / B-MAT-02: partial, tested-null for this developmental interaction.** Prior offensive-rebound strength × opponent allowed offensive-rebound rate worsened pooled historical NBA winner LL by .000288; n=1,489. Native sized-ask OOS and authenticated lineup/vintage data are absent, so the wider matchup family remains open. See `round_773/REPORT.md`.

- **R774 B-MAT-05 / P7: partial; fixed interaction tested-null, not wired.** Prior team assisted-basket share × opponent forced-turnover rate worsened exposed pooled NBA winner log loss; no authenticated prospective native-ask evidence. Other scheme hypotheses remain untested. See `round_774/REPORT.md`.

- **R775 P7 / foul-drawing × defensive-rebound vulnerability: partial; this interaction tested-null, not wired.** Historical predictive CI crosses zero and evaluation seasons disagree; no independently priced forward cohort. Other matchup mechanisms remain open. See `round_775/REPORT.md`.


- **R776 P7 / turnover × defensive-rebound vulnerability: partial, this interaction tested-null, not wired.** Exposed 2024–26 winner LL worsened by .000366 with mixed seasonal signs; 18 copied-price games do not provide independent native-ask evidence. The broader matchup family remains open. See `round_776/REPORT.md`.

### Round 777 P4/P7 — partial, exposed developmental lead

Previous-game missing defensive-rebound share × opponent offensive-rebounding rate produced a small positive home-winner log-loss gain in both exposed 2024–26 seasons; copied prices from 18 games lack authenticated execution and fail sample gates. P4/P7 remain **partial, not wired**; do not retest this same searched history as fresh proof. Confirmed pregame availability, forecast custody, native sized asks and final settlement are necessary for an independent forward test. [Report](round_777/REPORT.md).

- **R778, P5 / B-TRAV-02:** partial; restricted away 3-in-4 × third-or-later road game failed the exposed-season predictive gate. One unauthenticated copied-price match is not an economic test with inference. Real travel, synchronized native asks and forward evidence remain open; no promotion. [Report](round_778/REPORT.md).

### Round 779 — P12 rotation relief: partial, fixed interaction NOT_GO

Top-three minutes-share relief × prior blowout failed its exposed 2024–26 winner-prediction CI gate. Ten copied-price games across four dates have no authenticated price/depth/custody/finality and cannot establish economics. P12 remains partial and unwired; coach intent, prospective availability and independent native-ask evidence remain open. [Report](round_779/REPORT.md).

### Round 780 — P7 concentration × opposing foul pressure: partial, fixed interaction NOT_GO

Team scoring HHI × opponent fouls per opposing FGA failed the exposed 2024–26 winner-prediction sign and confidence gates. Eighteen copied-price games on six dates have no authenticated quote depth, timing, prequote custody or final settlement and cannot establish executable economics. P7 remains partial and unwired; this related proxy is not independent of the wider P7 search. [Report](round_780/REPORT.md).

### Round 781 — P4 missing-playmaker proxy: partial

Exposed 2024–26 NBA winner replay: missing prior-game assist share × opponent steals per opposing FGA improved the simple baseline by .000321 pooled LL [+.000118,+.000522], local BY q=.01595. This is not a confirmed target-day absence; 18 copied-price games across six dates cannot establish executable edge. P4 remains **partial**, unwired pending a genuinely independent prequote forward test and verified availability. [Report](round_781/REPORT.md).


### Round 782 — P3 remains partial

Previous-game non-modal goalie rotation × opponent shot volume failed both exposed 25+/30+ saves predictive gates. It is a historical team rotation proxy, not a confirmed target-game starter; independent native-sized-ask forward economics remain open. [Report](round_782/REPORT.md).


### Round 783 backlog update — P5 / B-TRAV-01–02

**tested-null for this specified homecoming × time-zone-reversal interaction** on repeatedly exposed 2024–26 historical NBA winners: pooled LL gain +.000091 [−.000164,+.000340]; no qualifying copied-price economic observations. No forward edge or promotion; true flight timing and independent sized native ask evidence remain open. See [round 783 report](round_783/REPORT.md).

### Round 784 — P17/P7: total matchup partial, fixed specification tested-null

Prior-ten three-point-attempt share × opponent defensive-rebound share failed the registered pooled confidence gates on synthetic NBA total tails in 1,489 previously searched 2024–26 games. No qualified native-priced economic cohort was assembled; the broader game-line workstream remains partial, without promotion. [Report](round_784/REPORT.md).

### Round 785 — P4/P7 prior missing rebounders × opponent offensive rebounding: partial, developmental lead

The fixed matchup passes predictive gates on 1,489 previously searched 2024–26 NBA games (baseline/challenger LL .614452/.614194; local BY q=.000275). The two-sided copied native winner-price sample has 18 games/six dates, fails inference and lacks verified quote depth, prequote custody and venue settlement; market LL beats model. P4/P7 remain **partial**, with target-game availability, redistribution and independent forward economics untested. No model or ticket rule promoted. [Report](round_785/REPORT.md).

### Round 786 — P12/P7 scoring-rate response: partial, fixed specification tested-null

Prior player scoring-rate difference in lopsided vs other games interacted with opponent lopsided frequency failed both 10+ and 20+ predictive gates on 16,915 exposed 2024–26 NBA appearances; local BY q=1. No feature-matched prequote-custodied native ask and final settlement cohort was assembled. This is conditional on player participation and a final-margin proxy, not coach behavior or proof of ticket economics. P12 remains partial and unwired. [Report](round_786/REPORT.md).

- R787 P7/P17 tested partial: trailing turnover exposure × opponent steals on NBA winners. Exposed historical prediction passed its local development gate, but 18 copied-price games and six dates are underpowered and lack authenticated execution; fresh forward economic cohort still needed. No promotion. [Report](round_787/REPORT.md).

### Round 788 — P5/P12 rotation concentration × schedule: partial, fixed specification NOT_GO

In exposed 2024–26 NBA winner development the compressed-schedule × top-five-minute-share interaction worsened held-forward-season prediction (1,893 games, pooled LL gain −.000114); 14 copied native-price games on five dates cannot establish execution or economics. P5/P12 remain partially tested, not wired. Actual travel, game-day rotations, prequote custody and independent native-ask settlement remain unresolved. [Round 788](round_788/REPORT.md).

### 2026-11-30 — quote age × width and last-trade disagreement (round 168)
- Original lead, untested: quote-update age may interact with bid–ask width when explaining last-trade versus contemporaneous-midpoint divergence. Direction unknown. A stale last trade and a wide book can each misstate the current state; the interaction may already be priced and need not produce any executable edge.
- If pursued later, freeze synchronized book/trade receipt timestamps and a prospective settled cohort first; compare an age-by-width term with additive age and width, then score exact-side forecasts against the actual ask plus fees on untouched games. No collection, forecast, or trade was initiated in round 168. See `research/model_continuous/round_168/COACH_AS_BLAINE.md`.

### Round 172 — Cross-threshold component bounds
For component ≥ k, PRA < m, k < m, a same-player component ≥ m event is incompatible with the joint. Test whether independently timed component forecasts tighten the joint bound and improve predictions on a sealed later set, against actual combo quotes; fee and custody matter. OPEN lead, no effect or edge demonstrated; `research/model_continuous/round_172/`.

### 2026-11-30 — Reliability-weighted joint bounds (round 173)
- Claim: A coherent joint forecast weighted by independently estimated marginal reliability may behave differently from an unweighted cross-threshold cap. Direction and market value are unknown.
- Suggested test: Fix reliability weights using strictly earlier games, authenticate simultaneous forecasts and native combo asks, and score a sealed later cohort against the unweighted bound and actual asks after fees.
- Status: OPEN, untested lead; `research/model_continuous/round_173/`.

### Round 174 — Threshold-limit-preserving marginal calibration
- Claim: A calibration transform constrained to approach probability one at the lower threshold limit and zero at the upper threshold limit may preserve cross-threshold gaps better than uniform shrinkage toward 50%; direction and market value are unknown.
- Suggested test: Fit both transforms only on earlier independent games, freeze them before a later cohort, verify simultaneous marginals and compatible settlement rules, and compare joint scores against native combo asks after costs. No prospective results claimed.
- Status: OPEN, untested lead; `research/model_continuous/round_174/`.

### Round 175 — Interval-mass joint forecast
- Claim: A separately estimated probability mass between two component thresholds may produce a less distorted joint bound than shrinking the two tail probabilities uniformly toward 50%; direction and market value are unknown.
- Suggested test: Fit interval mass on earlier independent games, freeze before a later cohort, and score against reconstructed joint outcomes and native combo asks with costs; verify synchronized forecasts and contract compatibility.
- Status: OPEN, untested lead; `research/model_continuous/round_175/`.

### Round 176 — Conditional contribution within a component interval
- Claim: Given k≤component<m, modeling the other PRA components may improve or worsen joint component≥k and PRA<m probabilities compared with a raw interval cap. A cap alone is not a joint probability.
- Suggested test: Fit conditional probabilities on strictly earlier independent games, freeze before later games, authenticate compatible simultaneous forecasts and native combo asks, and score both proper scores and costs with clustered uncertainty. OPEN lead; no evidence of market value. See `research/model_continuous/round_176/`.

### Round 177 — Remaining PRA allowance within the component interval
- Claim: Given an exact component value within its interval, remaining distance to the PRA threshold may change the probability that the other components fit below that threshold. Direction and market value are unknown.
- Suggested test: Fit a prespecified allowance-to-remaining-stat distribution on earlier independent games and compare it to the pooled conditional fraction on a freshly frozen cohort, with simultaneous compatible forecasts, native sized joint asks, fees and game/date clustering.
- Status: OPEN, untested lead; `research/model_continuous/round_177/`.

### Round 178 — intermediate-rung component mass
- Claim: for component≥k and PRA<m, recorded intermediate component thresholds may estimate nonuniform mass inside [k,m), improving on round 178's uniform allocation. Direction and market value are unknown.
- Suggested test: freeze an interpolation rule from simultaneous compatible component rungs and estimate other-component dependence only on earlier independent games; evaluate later settlements against the uniform-allocation baseline and actual sized joint asks after fees, with game/date clustering. OPEN; `research/model_continuous/round_178/`.

### Round 179 — Component-level dependence of remaining PRA
- Claim: The distribution of the other two PRA components may vary with the exact value of a player's measured component; an independently estimated conditional distribution might improve or worsen the joint forecast compared with round 179's pooled distribution. Direction and market value are unknown.
- Suggested test: Prespecify a low-dimensional conditional distribution and fit it only on earlier independent games; evaluate a later independently frozen cohort with synchronized compatible marginals, actual sized joint asks, fees and game/date clustering.
- Status: OPEN, untested lead; `research/model_continuous/round_179/`.

### Round 180 — Role-conditioned remaining PRA
- Claim: A player's earlier share of team assists may interact with component value in the distribution of the remaining PRA components; either direction is possible.
- Suggested test: Fit the interaction only on prior player-games, freeze simultaneous compatible forecasts, and evaluate a later cohort against the pooled and component-dependent forecasts and actual sized joint asks after fees, with game/date clustering and verified availability.
- Status: OPEN, untested lead; `research/model_continuous/round_180/`.

### Round 181 — Role stability under teammate availability change
An earlier assist share may become less stable when a high-usage teammate's availability changes before tipoff; direction and market effect are unknown. Test with independently timed pregame availability and earlier role data on a fresh, frozen cohort against actual sized joint asks after fees, clustering by game and date. Do not infer availability from final boxes. Status: OPEN, untested lead; `research/model_continuous/round_181/`.

### Round 182 — Scorer-assist network under a confirmed absence
A player’s role response to a high-shot scorer being ruled out may depend on the player’s prior assists to that scorer. Compare the interaction with additive role and absence on independently timed reports, pregame play-by-play, frozen compatible forecasts and actual sized asks after fees. Direction and market value unknown; untested. See `research/model_continuous/round_182/COACH_AS_BLAINE.md`.

### Round 183 — Visiting team crowd familiarity × expected host crowd
- Claim: A visiting team’s prior large-crowd exposure may interact with expected host crowd size; direction and market value are unknown.
- Suggested test: Fit both main effects and the interaction on earlier games using time-custodied venue attendance, capacity and team schedules; evaluate a sealed later cohort against native asks with fees and clustered uncertainty. Do not infer causation.
- Status: OPEN, untested lead; `research/model_continuous/round_183/`.


### Round 184 — Crowd expectation instability × visitor exposure
- Claim: At a given average host crowd, greater variability in recent attendance may change how visitor prior crowd exposure relates to the home spread; direction and market value are unknown.
- Suggested test: Authenticate prior-only attendance and receipt times; fit a fixed dispersion interaction against an additive control and score a newly frozen multi-date cohort against timed native asks and fees.
- Status: OPEN, untested; `research/model_continuous/round_184/`.

### Round 185 — Prior opponent strength and crowd variability
Prior opponent strength may explain part of home attendance variability and alter the interaction between crowd variability and visiting crowd exposure. Test both signs with independently timed prior strength and attendance, compare a fixed strength-adjusted dispersion interaction to an additive baseline and real sized native asks on a newly frozen multi-date cohort. Untested; round 185 is exposed and provides no evidence for this claim.

### Nightly deep 2026-12-01 — prospective official-assignment custody
Capture timestamped pregame CBB crew assignments alongside one exact-side native total quote and a prior-only official foul-rate feature; the retrospective summary archive cannot prove crew availability before the quote. Test the frozen two-sided crew foul tendency experiment in `research/nightly_deep_2026-12-01/EXPERIMENT_PREREG.md` only on later authenticated games, including fee-adjusted returns and both game/date clustering. Consider whether lineup or conference controls explain the referee association as a separately preregistered experiment; do not retrofit the initial test.

### Round 186 — Conference familiarity and crowd variability
Conference membership may change the association between prior home-crowd variability and spread outcomes; either direction is possible. Authenticate game-date conference membership and prior attendance, fit a fixed interaction on earlier games, and test on a frozen later cohort against sized native asks after fees with clustered uncertainty. Untested; round 186 establishes no such effect.

### Round 187 — Participant-continuity-weighted familiarity
- Claim: previous head-to-head meetings may be more informative when more projected players and coaches remain from the earlier meeting; direction and market value are unknown.
- Suggested test: authenticate earlier and pregame rosters and coaches, compare a fixed overlap-weighted feature against the unweighted control, and score a newly frozen multi-date cohort against sized native asks after fees.
- Status: OPEN, untested lead; `research/model_continuous/round_187/`.

### Round 188 — Prior opponent-pair continuity
- Claim: familiarity may depend on the share of earlier possessions featuring the same opposing player pairs rather than team-wide participant continuity; direction and market value are unknown.
- Suggested test: authenticate earlier lineup/stint data and pregame projected availability, fit a fixed matchup-overlap coefficient on earlier games, and score a freshly frozen multi-date cohort against sized native asks after fees with game/date clustering.
- Status: OPEN, untested lead; `research/model_continuous/round_188/`.

### Round 189 — Prior direct-contest matchup network
- Claim: prior direct contests between returning opposing players may predict matchup familiarity beyond team continuity and shared-court overlap; direction and market value are unknown.
- Suggested test: authenticate earlier events and stints plus pregame availability, fit the direct-contest interaction on strictly earlier games, and score a freshly frozen cohort against native sized asks after fees with game/date clustering.
- Status: OPEN, untested lead; `research/model_continuous/round_189/`.

### Round 190 — Returning contest rates and defensive opportunity
- Claim: For returning opposing players, prior direct blocks per observed shared-court opposing shot opportunity may carry more information than raw block counts; the direction and market effect are unknown.
- Suggested test: reconstruct authenticated historical stints, opposing shots and direct blocks, verify projected availability before quote, fit an exposure-adjusted signed feature on earlier games, and score an independently frozen cohort against sized native asks and fees with game/date clustering.
- Status: OPEN, untested lead; `research/model_continuous/round_190/`.

### Round 191 — Post-block shooter adaptation
- Claim: A returning shooter's later shot-location mix after a previous head-to-head block may add information beyond the block count and prior shot mix; either direction is possible.
- Suggested test: Authenticate earlier ordered shot locations, blocks and opposing stints plus prequote availability, fit a fixed interaction against simpler controls, and evaluate a separately frozen later cohort versus sized native asks after fees with game/date clustering. This is untested.
- Status: OPEN, untested lead; `research/model_continuous/round_191/`.

### Round 192 — scoring-run lineup response × opposing bench shooting

A team’s earlier substitutions after opposing scoring runs may interact with the opponent’s earlier bench shooting profile for late-game total tails; direction and market effect are unknown. Test against fixed additive controls with authenticated earlier stints and prequote availability, on a separately frozen later cohort against exact-side sized native asks and fees, accounting for game/date dependence. OPEN, untested; `research/model_continuous/round_192/COACH_AS_BLAINE.md`.

### Round 195 — Game-scenario concentration in paper allocation (OPEN, untested)
- Claim: for an equal hypothetical daily budget, an allocation penalizing concentration in legs exposed to the same simulated game scenario may improve or worsen tail returns compared with unconstrained Brier-gradient sizing; the direction is unknown.
- Suggested future test: compare a fixed scenario-concentration penalty against the unpenalized rule on independently frozen future forecasts, scenario simulations, sized native asks and settlements; include fees, game/date clustering and multiple-testing controls. This is a lead, not a prospective preregistration or a finding of this round.

### Round 200 — non-QB overtime snap workload × recovery (OPEN, untested)
- Claim: a player's own overtime snap share may interact with recovery time in their next-game yardage distribution beyond a team overtime flag; either direction is possible.
- Suggested test: authenticate prior snap participation and prequote availability, fit a signed interaction on earlier games and score a separately frozen later cohort against exact-side sized native asks and settlements, with fees and game/date clustering. Round 200 contains no previous-overtime sides and provides no evidence for this lead.

### Round 201 — Fourth-down tendency × kicker accuracy (OPEN, untested)
- Claim: earlier team fourth-down choice tendency near field-goal range may interact with the current kicker's independently measured long-distance accuracy when predicting team-total outcomes; either direction is possible.
- Suggested test: verify prior coach/team identity and kicker availability, fit fixed main effects and interaction on earlier games, and evaluate a separately frozen future cohort against timed sized native asks and settlements with fees, game/date clustering and multiple-test correction. No cohort is enrolled; round 201 did not test this interaction.

### Round 202 — prior kicker success × kick-distance concentration
- OPEN, untested: prior individual long-kick success may interact with the concentration of earlier attempts near range limits when forecasting team totals; either direction is possible. Authenticate prequote kicker and coach continuity, fit fixed main effects and interaction on earlier games, and evaluate independently frozen future sides against timed sized native asks and settlements after fees, accounting for game/date dependence. No cohort enrolled; `research/model_continuous/round_202/`.

### Round 203 — Prior kicker wind sensitivity × forecast wind (OPEN, untested)
- Claim: The association of pregame forecast wind with team-total outcomes may vary with the current kicker's earlier accuracy in comparable wind, beyond the separate factors; either direction is possible.
- Suggested test: Authenticate prior individual kicks and weather, prequote forecast wind and kicker/coach identity; fit fixed main effects and interaction only on earlier games, then score a separately frozen future team-total cohort against timed, sized exact-side native asks and settlement after fees, with game/date clustering. No cohort is enrolled and round 203 did not test this claim.

### Round 204 — Receiver-route overlap × concentration of teammate absences (OPEN, untested)
- Claim: The association between historical shared receiver-route frequency and a receiving-floor joint outcome may depend on how much of the prior target concentration belongs to teammates confirmed absent before the quote; direction and market value are unknown.
- Suggested test: Authenticate prior routes, targeted-player and teammate identities, prequote availability and synchronized sized joint asks; fit overlap, absence concentration and their interaction only on earlier games, then score a separately frozen later cohort after fees with game/date clustering. Round 204 did not measure routes, actual absences or joint outcomes.

### Round 210 — Absent scorer assist-network concentration (OPEN, untested)
- Claim: response to a scorer being ruled out may depend on how concentrated their prior assists were among teammates and whether the replacement shares those playmakers; either direction is possible.
- Suggested test: authenticate earlier teammate networks, prequote absence, replacement and role continuity; fit a fixed interaction against additive controls on earlier games, then score a separately frozen cohort versus timed sized exact-side asks and settlements after fees with game/date clustering. Round 210 did not measure this interaction.

### Round 218 — fourth-down distance and opponent short-yardage defense
- Claim: historical kicking choices conditional on yards to gain near field-goal range may interact with an opponent’s earlier short-yardage defense when forecasting kicker or team-total outcomes; either sign is possible.
- Suggested test: verify prior decision context and prequote identities, compare a fixed interaction with both main effects, then score a separately frozen later cohort against exact-side timed sized native asks and settlements after costs, with game/date clustering. No cohort is enrolled.
- Status: OPEN, untested lead; `research/model_continuous/round_218/`.

### Round 219 — Short-yardage decision context × defensive success (OPEN, untested)
- Claim: a coach’s earlier run/pass versus kick choice near field-goal range may interact with an opponent’s prior defensive success after accounting for score and yards-to-go distribution; either direction is possible.
- Suggested test: authenticate earlier coaching tenure, decision context and opponent exposure; fit fixed main effects and interaction on earlier games and score a separately frozen kicker or team-total cohort against timed sized native asks and settlement after fees with game/date clustering. Round 219 tested a different, unadjusted exposed player-prop proxy; no cohort is enrolled.

### Round 275 — Timeout response × accumulated travel burden (OPEN, untested)

A coach's prior timeout response to opponent scoring runs may interact with pregame accumulated team travel burden to predict late-game pace and total tails beyond additive effects; either direction is possible. Authenticate earlier timeout sequences, stints, travel and prequote availability; fit fixed interaction and main effects on earlier games and score a separately frozen cohort against additive controls and timed sized native asks after fees, clustering by game and date. No cohort is enrolled and round 275 provides no evidence for this claim. `research/model_continuous/round_275/COACH_AS_BLAINE.md`.

### Round 276 — Defensive substitution response × second-chance concentration (OPEN, untested)

A coach's earlier rate of substituting defensive specialists after an opponent's offensive rebound may interact with that opponent's prior second-chance conversion concentration to alter scoring tails beyond additive effects; either direction is possible. Authenticate prior play-by-play lineups and substitution triggers, use only prequote information, fit fixed interaction and main effects on earlier games, and score a separately frozen cohort against additive controls and timed sized exact-side asks after fees, with game/date clustering. No cohort is enrolled; round 276 supplies no evidence. `research/model_continuous/round_276/COACH_AS_BLAINE.md`.

### Round 277 — Foul-to-give use × after-timeout inbound design (OPEN, untested)

A coach's earlier foul-to-give use before a final possession may interact with the opponent's earlier after-timeout inbound scoring design in predicting final-possession points and tight-game total tails; either direction is possible. Authenticate earlier foul context, game clock, possession, coaching tenure and play identity, fit fixed interaction and main effects on earlier games, and score a separately frozen cohort against additive controls and timed sized exact-side asks after fees with game/date clustering. No cohort is enrolled; round 277 supplies no evidence. `research/model_continuous/round_277/COACH_AS_BLAINE.md`.

### Round 278 — Opponent press break × prior bench ball-handling (OPEN, untested)

A coach's historical use of full-court pressure may interact with the opposing bench's prior turnover rate against pressure to affect late-game total tails, beyond both main effects; either direction is possible and markets may already price it. Authenticate earlier possession and lineup sequences, coaching tenure and prequote availability; fit fixed interaction and main effects on earlier games, then score a separately frozen cohort versus timed sized native exact-side asks after fees with game/date clustering. No cohort is enrolled; round 278 supplies no evidence. `research/model_continuous/round_278/COACH_AS_BLAINE.md`.

### Round 281 — Fourth-down clock leverage × opposing red-zone defense (OPEN, untested)

A team's earlier fourth-down choice sensitivity to time remaining near field-goal range may interact with the opposing defense's prior red-zone touchdown prevention when forecasting team totals; either sign is possible. Compare the interaction with both main effects using authenticated prior decisions, defensive opportunities, coaching continuity and prequote availability, then evaluate a separately frozen later cohort against timed sized exact-side asks after fees with game/date clustering. Round 281 supplies no evidence. `research/model_continuous/round_281/COACH_AS_BLAINE.md`.

### Round 282 — Hurry-up tendency × defensive substitution delay (OPEN, untested)
Earlier no-huddle use inside two minutes may interact with the opponent’s prior substitution response in late-half scoring and team-total tails, beyond additive effects. Authenticate prior snap timing, no-huddle, substitutions, coaching continuity and prequote availability; fit on earlier games and score a separately frozen cohort versus timed, sized native asks after fees with game/date clustering. No cohort is enrolled; round 282 supplies no evidence. `research/model_continuous/round_282/COACH_AS_BLAINE.md`.

### Round 283 — No-huddle response to clock stoppage × opposing timeout use (OPEN, untested)
A team's earlier propensity to retain no-huddle immediately after a clock-stopping first down may interact with an opponent's prior defensive timeout use in close late halves when forecasting passing-volume tails; either direction is possible and the ask may already account for it. Authenticate sequential plays, first-down and timeout timing, coach continuity and prequote information; compare a train-only interaction against both main effects on a separately frozen, later exact-side passing-prop cohort with timed sized Kalshi asks and game/date clustering. Round 283 provides no evidence for this claim. See `research/model_continuous/round_283/COACH_AS_BLAINE.md`.

### Round 284 — After-sack tempo × pass-rush substitution (OPEN, untested)
A team's tendency to hurry after a sack may interact with opposing pass-rusher substitution patterns in forecasting passing-volume or sack tails. Authenticate sequential snaps, substitutions, coaching continuity and prequote availability; fit main effects and interaction on earlier games, then score a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering. Round 284 provides no evidence. See `research/model_continuous/round_284/COACH_AS_BLAINE.md`.

### Round 285 — Post-sack protection shifts × opponent blitz persistence
Test whether the offense’s prior tendency to retain extra pass protection after a sack interacts with the defense’s prior tendency to blitz again after a sack when predicting passing-volume tails. Authenticate sequential plays, eligible receiver releases, assignments, coaching continuity and prequote availability; fit both main effects and interaction on earlier games, and score a separately frozen later cohort against timed, sized same-side Kalshi asks after fees, clustering by game/date. Either sign is possible; round 285 provides no evidence for this original idea. `research/model_continuous/round_285/COACH_AS_BLAINE.md`.

### Nightly deep 2026-12-02 — CBB pace mismatch × opponent transition defense (OPEN, untested)

The effect of a pregame tempo mismatch on game-total tails may depend on the faster team's prior transition shot share and the slower opponent's prior transition points allowed per opportunity. Authenticate possession classifications, prequote rosters, pace and box data using only settled earlier games; fit both main effects and the interaction on strictly earlier dates. Score a separately frozen future total cohort against exact-side sized Kalshi asks and outcomes after taker fees, with game/date clustering and multiplicity correction. The tempo-only diagnostic in `research/nightly_deep_2026-12-02/` does not measure this interaction.

### 2026-12-02 — Replacement-lineup continuity × opponent pace after ejection (round 310)

Historical continuity of the first lineup after an ejection may interact with the opponent’s historical post-ejection pace response and change later scoring tails in either direction. Authenticate prequote sequential lineup and ejection data and coach continuity; fit main effects and interaction on earlier games, then evaluate a separately frozen exact-side later cohort against timed, sized Kalshi asks with game/date clustering. Untested; `research/model_continuous/round_310/COACH_AS_BLAINE.md`.

### Round 312 — price-path persistence × displayed size imbalance (OPEN, untested)
A pregame midpoint move may convey different information when same-side displayed best-level size imbalance persists across snapshots; direction unknown and quotes may be stale or canceled. Authenticate sequenced book updates, timestamped forecasts, size and exact-side asks; fit main effects plus interaction on earlier games and test a separately frozen multi-date cohort against asks after fees, clustered by game/date. Round 312 did not test this idea; see `research/model_continuous/round_312/COACH_AS_BLAINE.md`.


### Round 313 — Quote replenishment × midpoint movement (OPEN, untested)

A pregame midpoint move may carry different information when the displayed imbalance is replenished after a trade or quote update, beyond both separate effects; either direction is possible. Authenticate full sequenced exchange events, actual replenishment and exact-side timed asks, prequote issuance and game starts. Fit main effects and interaction on earlier games and evaluate a separately frozen multi-date cohort after fees with game/date clustering and multiplicity control. Round 313 has only two snapshots and does not measure replenishment; `research/model_continuous/round_313/COACH_AS_BLAINE.md`.

### Round 314 — Quote disappearance × scheduled injury announcement (OPEN, untested)

A pregame midpoint move may carry different information when the moving-side best quote disappears and reappears at the same price after a scheduled injury announcement, beyond the separate announcement and price-move effects; either direction is possible. Authenticate announcement timestamps, full sequenced book updates and cancellations, prequote model issuance, exact-side timed asks and game starts. Fit main effects and interaction on earlier games and evaluate a separately frozen multi-date cohort after fees with game/date clustering and multiplicity control. Round 314 cannot measure this mechanism; `research/model_continuous/round_314/COACH_AS_BLAINE.md`.

### Round 317 — Post-substitution quick-shot exposure × opponent response (OPEN, untested)

A team's historical tendency to allow quick shots immediately after it substitutes may interact with its opponent's historical rate of attacking quickly after substitutions, beyond both main effects. Either sign is possible; substitutions occur in selected dead-ball contexts. Authenticate ordered substitutions, lineups, possessions, opportunity denominators, coaching continuity and prequote availability; fit main effects and interaction on earlier games, then score a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity correction. Round 317 does not measure this mechanism; `research/model_continuous/round_317/COACH_AS_BLAINE.md`.

### Round 319 — Post-offensive-rebound substitution × opponent shot-location mix (OPEN, untested)
A team’s earlier tendency to substitute immediately after allowing an offensive rebound may interact with the opponent’s prior second-chance shot-location mix in scoring tails, in either direction. Authenticate ordered rebound, substitution, possession and lineup data plus prequote availability and coaching continuity; fit main effects and interaction only on earlier games, and evaluate a separately frozen later cohort against timed sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity control. Round 319 provides no evidence for this mechanism; see `research/model_continuous/round_319/COACH_AS_BLAINE.md`.

### Round 320 — Defensive-rebound outlet delay × opponent backcourt pressure (OPEN, untested)
A team's historical delay between a defensive rebound and its next controlled outlet may interact with its opponent's earlier backcourt-pressure frequency in predicting turnovers and scoring tails. Either sign is possible. Authenticate ordered possessions, outlet and pressure events, game state, lineups, coach continuity, opportunity denominators and prequote receipt; fit main effects and interaction on earlier games, then score a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity correction. Round 320 supplies no evidence for this claim. `research/model_continuous/round_320/COACH_AS_BLAINE.md`.

### Round 327 — Offensive-rebound crash commitment × transition defense (OPEN, untested)

A team's earlier tendency to send multiple players toward an offensive rebound may interact with an opponent's earlier fast-break conversion after defensive rebounds when forecasting transition scoring; either sign is possible and the exchange may price it. Use authenticated player-tracking or lineup/position data to measure crash commitment and transition opportunities, coach and roster continuity, and prequote custody. Fit additive and interaction terms on earlier games, and score a separate frozen future cohort against timed, sized exact-side asks after fees, clustering by game and date. Round 327 measures neither crash commitment nor transition conversion; it provides no evidence for this claim. `research/model_continuous/round_327/COACH_AS_BLAINE.md`.

### Round 328 — Defensive timeout response to repeated second chances × after-timeout offense (OPEN)
A defense's earlier timeout response after consecutive second-chance attempts might interact with the offense's prior scoring after such timeouts; either sign is possible. Authenticate possession, timeout context, teams, coach continuity and prequote custody; estimate both main effects and interaction on earlier games and evaluate a separately frozen future cohort against timed, sized exact-side asks after fees with game/date clustering and multiplicity control. Round 328 did not test this hypothesis. `research/model_continuous/round_328/COACH_AS_BLAINE.md`.

### Round 329 — Offensive-foul substitutions × opponent inbound scoring (OPEN, untested)
A team's earlier immediate substitutions after offensive fouls may interact with its opponent's earlier scoring on the subsequent inbound possession; either sign is possible. Authenticate dead-ball sequences, substitution lineups, inbound possessions, coaches and prequote custody; fit main effects and interaction on earlier games and evaluate a separately frozen future cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity control. Round 329 does not test this claim; `research/model_continuous/round_329/COACH_AS_BLAINE.md`.

### Round 330 — Coach's challenge lineup response × opponent post-review scoring (OPEN, untested)
A team's prior lineup changes during successful versus unsuccessful coach's challenges may interact with the opponent's prior immediate scoring response after a review; either sign is possible, and review circumstances can confound the association. Authenticate review decisions, possession, lineup, coach continuity and prequote custody; fit both main effects and interaction on earlier games, then score a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity correction. No cohort is enrolled; round 330 supplies no evidence for this claim. `research/model_continuous/round_330/COACH_AS_BLAINE.md`.

### Round 331 — Review interruption length × free-throw routine (OPEN, untested)
A player's earlier free-throw performance following unusually long video-review stoppages may interact with their prior performance after ordinary dead-ball stoppages, affecting player scoring tails; either sign is possible, and selection into reviewed fouls can confound the association. Authenticate wall-clock review duration, shooter identity, review and foul context, lineup and prequote custody. Fit main effects and interaction on earlier games, then score a separately frozen later cohort against timed, sized exact-side asks after fees with game/date clustering and multiplicity correction. Round 331 provides no evidence for this claim. `research/model_continuous/round_331/COACH_AS_BLAINE.md`.

## 2026-12-02 — Defensive timeout before free throws × shooter routine (OPEN)
A defense's prior tendency to call timeouts immediately before an opponent's free throws may interact with the shooter's prior free-throw response to timeouts, potentially affecting player scoring tails; selection by game state, intentional fouls and shooter skill may explain any pattern, in either direction. Authenticate timeout ownership, its timing relative to the free-throw sequence, shooter and foul context, coaching continuity and prequote data custody. Fit main effects and interaction on earlier games and score a separately frozen future cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. Round 332 did not measure timeout ownership or test this claim. `research/model_continuous/round_332/COACH_AS_BLAINE.md`.

### Round 333 — Free-throw substitution × missed-final-attempt rebound (OPEN, untested)
A team’s earlier tendency to substitute a rebounder before an opponent’s final free throw may interact with the shooter’s prior missed-final-attempt rate in predicting rebound or scoring tails. Authenticate ordered substitutions, final attempts, possession, lineups, coaching continuity and prequote custody; estimate both main effects and interaction on earlier games, then score a separately frozen future cohort against timed sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. Game state, foul trouble and lineup strength may confound either direction. Round 333 provides no evidence for this idea; `research/model_continuous/round_333/COACH_AS_BLAINE.md`.


### Round 334 — Between-attempt substitution × offensive-rebound response (OPEN, untested)
A team's prior tendency to substitute after the first missed free throw in a two-shot sequence may interact with the opponent's previous offensive-rebound success after missed final attempts, affecting scoring or rebound tails; either direction is possible and selection by game state and foul context can confound the association. Authenticate attempts, substitution ownership and incoming players, lineups, missed-final rebound opportunities, coach continuity and prequote custody. Fit main effects and interaction on earlier games, then score a separately frozen future cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. Round 334 supplies no evidence for this claim; `research/model_continuous/round_334/COACH_AS_BLAINE.md`.

### Round 335 — Kicked-ball substitution × inbound response (OPEN, untested)
A defense’s earlier tendency to substitute during kicked-ball stoppages may interact with the opponent’s prior scoring after kicked-ball inbounds in predicting scoring tails; either direction is possible and possession selection and game state may confound it. Authenticate event order, inbound possession, lineup, coach continuity, opportunity denominators and prequote custody; fit main effects and interaction on earlier games, then score a separately frozen later cohort against timed sized exact-side asks after fees with game/date clustering and multiplicity control. Round 335 supplies no evidence; `research/model_continuous/round_335/COACH_AS_BLAINE.md`.

### Round 336 — Inbound-screen switching × screener targeting (OPEN, untested)
A defense’s earlier tendency to switch after an inbound screen may interact with its opponent’s earlier rate of targeting the screener in forecasting scoring tails. Authenticate assignments, lineups, inbound location, screen and subsequent action, coach continuity and prequote custody; fit main effects and interaction on earlier games and evaluate a separately frozen later cohort against timed sized exact-side asks after fees, with game/date clustering and multiplicity control. Either sign is possible; game-state and personnel selection can confound the association. Round 336 provides no evidence for this idea. `research/model_continuous/round_336/COACH_AS_BLAINE.md`.

### Round 337 — Same-price depth recovery after depletion (OPEN, untested)

When a best quote loses displayed size and subsequently recovers at the same price, the eventual imbalance recovery may interact with the concurrent midpoint move differently from a depletion that does not recover. Either direction is possible; a sequence of snapshots cannot distinguish cancellations, trades or hidden liquidity. Authenticate complete sequenced book updates, executed trades, quote-level sizes and timestamps, prequote forecasts and game starts; estimate main effects and interaction on earlier games, and score a separate later cohort against timed, sized exact-side asks after fees with game/date clustering and multiplicity correction. Round 337 used only two snapshots and does not measure recovery. `research/model_continuous/round_337/COACH_AS_BLAINE.md`.

### Round 339 — Adjacent-rung depth disagreement × threshold spacing (OPEN, untested)
After a common game price move, opposite best-level imbalances on adjacent spread or total thresholds may interact with their spacing in forecasting relative threshold probabilities; the direction is unknown. Authenticate synchronized sequenced books, contract rules and prequote issuance, fit main effects and interaction on earlier games and evaluate a separately frozen later cohort against timed, sized native asks after fees with game/date clustering and multiplicity control. No cohort enrolled; round 339 did not test this claim. `research/model_continuous/round_339/COACH_AS_BLAINE.md`.


### Round 340 — Defensive-three-seconds lineup response × technical shooter selection (OPEN, untested)

A team’s prior lineup response to defensive-three-seconds whistles may interact with its opponent’s prior technical free-throw shooter selection when forecasting player scoring tails. Either sign is possible; selection by game state and personnel can confound it. Authenticate whistle, lineup, shooter, roster and coaching continuity and prequote custody; fit both main effects and interaction on earlier games and evaluate a separately frozen future cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity correction. Round 340 provides no evidence; `research/model_continuous/round_340/COACH_AS_BLAINE.md`.


### Round 341 — Defensive-three-seconds frequency × opponent rim attacks (OPEN, untested)

A defense's earlier defensive-three-seconds whistle rate per defensive possession may interact with an opponent's earlier rim-attack frequency in predicting team scoring tails. Either sign is possible; rim protection, lineup selection and officials can confound the association, and market prices may already incorporate these tendencies. Authenticate whistle ownership, defensive possessions, shot locations, lineups and coaching continuity, and prequote data custody. Fit both main effects and interaction on earlier games and evaluate a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity correction. Round 341 does not measure possessions or rim attacks and supplies no evidence for this claim. `research/model_continuous/round_341/COACH_AS_BLAINE.md`.

### Round 342 — Shot-clock violations × late-clock shot quality (OPEN, untested)

A team's prior shot-clock violation rate may interact with the opponent's prior tendency to force difficult late-clock attempts when predicting team scoring tails. Authenticate violation ownership, possession and shot-clock timing, shot quality, lineups, coach continuity and prequote custody; fit the main effects and interaction on earlier games and evaluate a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. Either sign is possible; team strength, game state and personnel may confound the association. Round 342's label audit does not test this claim; `research/model_continuous/round_342/COACH_AS_BLAINE.md`.

### Round 343 — Shot-clock reset recognition × defensive pressure (OPEN, untested)

An offense's earlier tendency to turn the ball over immediately after a shot-clock reset may interact with the opponent's earlier pressure after resets in predicting turnover and scoring tails. Either sign is possible; reset type, opponent strength, game context and personnel can confound the association. Authenticate reset events and timing, possession, pressure assignments, lineups, coaching continuity, opportunity denominators and prequote data custody; fit main effects and interaction on earlier games and evaluate a separately frozen later multi-date cohort against timed, sized exact-side asks after fees with game/date clustering and multiplicity control. Round 343 did not measure reset or pressure and supplies no evidence for this claim; `research/model_continuous/round_343/COACH_AS_BLAINE.md`.


### Round 344 — Contested rebound fouls × opponent second-chance shooting (OPEN, untested)

A team's loose-ball foul tendency while defending offensive rebounds may interact with the opponent's prior second-chance shooting distribution when predicting team-scoring tails. Either direction is possible; foul bonus, lineups, officiating and game state may confound it. Authenticate rebound contests, foul ownership and timing, second-chance possessions, bonus, lineups, coach continuity and prequote custody; fit main effects and interaction on earlier games and evaluate a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity control. Round 344 did not measure these factors; `research/model_continuous/round_344/COACH_AS_BLAINE.md`.


### Round 345 — Lane violations × free-throw rebound positioning (OPEN, untested)

A team's historical lane-violation rate during opponents' final free throws may interact with the opponent's historical offensive-rebound tendency on missed final attempts, changing second-chance scoring in either direction. Shooter, lineup, score, officiating and selection into missed attempts can confound it. Authenticate ordered violations and whether attempts are retaken or nullified, rebound eligibility and possession, lineups, roster and coach continuity, and prequote custody. Estimate both main effects and their interaction on strictly earlier games and evaluate a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity correction. This round did not measure lane violations or enroll a cohort; `research/model_continuous/round_345/COACH_AS_BLAINE.md`.

### Round 347 — Intentional-foul substitution × opponent free-throw lineup (OPEN, untested)

A defense’s historical substitution after intentional fouls may interact with the offense’s prior free-throw lineup choices in subsequent rebound and scoring forecasts, in either direction. Authenticate intentional fouls, ordered lineups, shots, possession, coach and roster continuity, and prequote custody; fit prior additive and interaction terms and test a separately frozen future multi-date cohort against timed, sized exact-side Kalshi asks after fees with clustered uncertainty and multiplicity correction. Game state, bonus, personnel and foul selection confound it. No factor or cohort was measured in round 347; see `research/model_continuous/round_347/COACH_AS_BLAINE.md`.


### Round 365 — Goalie equipment stoppage × post-stoppage faceoff defense (OPEN, untested)

A team's historical offensive-zone faceoff conversion after an opponent goalie-equipment stoppage may interact with its opponent's historical post-stoppage defensive changes in either direction. Authenticate stoppage reason, player changes, faceoff location, game state, personnel and prequote histories; fit main effects and the interaction on earlier games and score a separately frozen later cohort against timestamped, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity control. No cohort was enrolled or tested; `research/model_continuous/round_365/COACH_AS_BLAINE.md`.

### Round 366 — Skater changes after disallowed goals × opponent response (OPEN, untested)

After an NHL goal is disallowed, a team's historical skater changes before the ensuing faceoff may interact with the opponent's prior response to that stoppage, in either direction. Faceoff location, review reason, game state, fatigue and selection can confound it, and markets may already price it. Authenticate review outcomes, player changes, faceoff location, possessions and prequote histories; fit main effects and interaction only on earlier games and evaluate a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort was enrolled and round 366 did not test the hypothesis; `research/model_continuous/round_366/COACH_AS_BLAINE.md`.

### Round 370 — Goalie lost-stick defense × opponent attack (OPEN, untested)

An NHL team's prior defensive response when its goalie loses a stick may interact with the opponent's prior sustained zone pressure after that event, affecting scoring tails in either direction. Goalie skill, delayed penalties, skater fatigue and selection into pressure can confound it. Authenticate lost-stick interval, possession, lineups, recovery or stoppage, shooter opportunities and prequote history; fit earlier main effects and interaction, then score a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort or observation was enrolled; `research/model_continuous/round_370/COACH_AS_BLAINE.md`.


### Round 417 — Overtime load × opponent early scoring (OPEN; historical look invalid for inference)
A team's recent overtime exposure may interact with its opponent's prior early-game scoring environment when forecasting college first-half totals, in either direction. Overtime selection, team strength and the market may explain the association. Round 417's 45 reused sides overlap an already repeatedly examined market family and are not evidence. For any later independent test, authenticate period counts and availability, fix main effects and the interaction before games, and compare timed exact-side Kalshi asks after fees with game/date uncertainty and multiplicity control. Do not reuse the Exp 54 archive. See `research/model_continuous/round_417/REPORT.md`.

## 2026-12-02 — Prior overtime load × short-rest rotation concentration

Test whether overtime in a team’s previous game interacts with heavy rotation concentration and short turnaround to predict its next game; compare a frozen model to a bookmaker close and later to timed exact-side Kalshi asks. Prior total minutes are a proxy, not overtime-specific workload, and archived data do not prove historical custody. Round 421 is an exposed paper diagnostic.

### Round 423 — Timeout lineup adaptation × opponent response (OPEN, untested)

After a coach's timeout following an opponent run, the team's prior tendency to change its lineup may interact with the opponent's prior substitution response, in either direction. Timeout selection, score, fatigue and personnel are major confounders. Authenticate ownership, triggering run, ordered substitutions, possession, coach continuity and prequote histories; fit main effects and interaction on earlier games and evaluate a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees with game/date uncertainty and multiplicity control. Round 423 did not measure the mechanism or enroll a cohort; `research/model_continuous/round_423/COACH_AS_BLAINE.md`.

### Round 424 — Early foul protection × opponent foul drawing (OPEN, untested)

A coach's historical tendency to sit a starter after an early second personal foul may interact with the next opponent's pregame tendency to draw fouls, affecting first-half scoring in either direction. The market may price both, and player quality, officiating, foul selection and game state confound the association. A later independent test needs authenticated foul timing and substitutions, lineup and coach continuity, prequote opponent histories and matched, sized exact-side Kalshi asks; fit the main effects and interaction on earlier games and assess a separately frozen future cohort after fees with game/date clustering and multiplicity control. No cohort has been enrolled; round 424 does not measure this mechanism. `research/model_continuous/round_424/COACH_AS_BLAINE.md`.

### Round 425 — Late foul response × free-throw lineup (OPEN, untested)
A coach's previous tendency to substitute free-throw shooters when protecting a late lead may interact with the opponent's earlier intentional-foul timing, affecting late scoring and totals in either direction. The market, score, possession, lineups, bonus and opponent can confound it. Authenticate prequote histories, substitutions, on-court players, foul intent, clock and game state; fit both main effects and interaction on earlier games and evaluate a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort was enrolled and round 425 did not measure this mechanism; `research/model_continuous/round_425/COACH_AS_BLAINE.md`.

### Round 426 — Icing-induced mismatch × quick faceoff attack (OPEN, untested)

An NHL team's prior quick-shot conversion after offensive-zone faceoff wins following icing may interact with the opponent's prior defense in those constrained-lineup situations when forecasting team scoring tails. Both signs are possible; faceoff selection, lineups, fatigue, game state and the market confound the association. Authenticate icing, eligible changes, faceoff, subsequent shots, goalie and player continuity, prequote custody and exact market rules; estimate both main effects and interaction on earlier games, then score a separately frozen later cohort against timed, sized exact-side asks after fees, with game/date clustering and multiplicity control. No cohort was enrolled or tested; `research/model_continuous/round_426/COACH_AS_BLAINE.md`.

### Round 427 — Bench perimeter substitutions × opponent closeout tendency (OPEN, untested)

A team's prior quick three-point attempts after bench-shooter substitutions may interact with the opponent's prior contest response, in either direction. Shooter quality, lineups, score, possession and selection confound the claim. Authenticate substitution order, lineups, shot timing, defensive contests and prequote custody; fit both main effects and interaction on earlier games, then evaluate a separately frozen future cohort against timed sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity control. No cohort was enrolled or tested; `research/model_continuous/round_427/COACH_AS_BLAINE.md`.

### Round 429 — Timeout after opponent enters bonus × foul drawing (OPEN, untested)

A defense's historical timeout response immediately after the opponent enters the bonus may interact with the opponent's pregame foul-drawing tendency. Both directions are plausible; score, clock, fouls, lineups, officials, coach and market expectations confound the association. Authenticate possession-level foul counts, bonus rules, timeout/substitution order, coach and lineup continuity, prequote histories and exact-side prices. Fit earlier games and evaluate a separately frozen future cohort against timed sized Kalshi asks after fees, with game/date clustering and multiplicity control. No cohort is enrolled; the round 429 prior-box proxy did not test the mechanism. `research/model_continuous/round_429/COACH_AS_BLAINE.md`.

### Round 430 — Late arrival after time-zone crossing (OPEN, untested)
A team's late arrival after a time-zone crossing may interact with early local tip time and affect next-game performance in either direction. Venue changes and schedule gaps do not establish travel or arrival. Authenticate travel arrival, time zone, tip, roster and prequote custody; fit main effects and interaction on earlier games and evaluate a separately frozen future cohort against timed, sized exact-side Kalshi asks and settlements after fees, with game/date clustering and multiplicity control. No cohort was enrolled; round 430 did not test this mechanism. `research/model_continuous/round_430/COACH_AS_BLAINE.md`.


### Round 431 — Technical free throw inbound execution × pressure (OPEN, untested)

A team's prior sideline-inbound execution after a dead-ball technical free throw may interact with its opponent's prior inbound pressure when forecasting possession scoring, in either direction. Technical selection, location, score, lineup, coach and the market can confound it. Authenticate technicals, inbound ownership, location, pressure, possessions, lineup and coach continuity and prequote custody; fit main effects and interaction on earlier games and score a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity control. No cohort was enrolled or tested; `research/model_continuous/round_431/COACH_AS_BLAINE.md`.

### Round 432 — Baseline-inbound screening × defensive switching (OPEN, untested)
An offense's prior quick-attempt rate following screens on baseline inbounds may interact with its next opponent's prior switch response, in either direction. Authenticate inbound ownership, screens and assignments, switching, possession results, personnel and prequote custody; fit prior main effects and interaction and evaluate a separately frozen future cohort against timed, sized exact-side Kalshi asks after fees with game/date uncertainty and multiplicity control. No cohort was enrolled; see `research/model_continuous/round_432/COACH_AS_BLAINE.md`.

### Round 433 — Defensive substitutions after consecutive threes × opponent next-shot tempo (OPEN, untested)

A defense's historical substitution response after an opponent makes consecutive three-point shots may interact with the opponent's prior speed to attempt the next three, affecting scoring tails in either direction. Made-shot selection, score, timeouts, lineup quality, coaching changes and the market can confound the relationship. Authenticate consecutive makes, possession order, substitutions, shot clock, lineup and coach continuity and prequote history. Fit both main effects and their interaction on earlier games, then evaluate a separately frozen later cohort against timed, sized exact-side Kalshi asks and settlement after fees, with game/date uncertainty and multiplicity control. No cohort enrolled; round 433 did not test this claim. `research/model_continuous/round_433/COACH_AS_BLAINE.md`.

### Round 434 — Starter withdrawal in large leads × opponent comeback tempo (OPEN, untested)

A coach's prior tendency to withdraw starters early after a game reaches a large lead may interact with the next opponent's prior speed of reducing large deficits, affecting later scoring tails in either direction. Game state, lineup quality, time remaining, opponent strength and the market can confound it. Authenticate game-clock lead changes, ordered substitutions, lineups, coach continuity, opponent response and prequote custody; fit both main effects and interaction on earlier games and evaluate a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort was enrolled or tested; round 434's prior-game box score does not measure this claim. `research/model_continuous/round_434/COACH_AS_BLAINE.md`.

### Round 435 — Bench ball-handler response to traps × opponent recovery (OPEN, untested)

A coach's historical substitution of a primary ball handler immediately after an opponent's defensive trap may interact with the opponent's earlier trap recovery speed in predicting subsequent turnovers and scoring, in either direction. Trap selection, score, personnel and the market can confound it. Authenticate trap assignments, substitutions, ball-handler roles, ordered possessions, coach continuity and prequote data custody; fit the main effects and interaction on earlier games, and score a separately frozen future cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity control. No cohort enrolled; round 435's prior-game bench-assist and steals proxy does not test this mechanism. `research/model_continuous/round_435/COACH_AS_BLAINE.md`.

### Round 436 — Missed-free-throw deflection × inbound execution (OPEN, untested)

A team’s prior defensive response after a missed final free throw is tipped out of bounds may interact with its next opponent’s prior sideline-inbound scoring execution in either direction. Rebound selection, possession rulings, lineups, score, coaching changes and the market confound it. Authenticate free-throw sequence, touches, out-of-bounds possession, inbound location, subsequent possessions, personnel, coach continuity and prequote data custody; fit both main effects and interaction on earlier games and evaluate an independently frozen later cohort against timed, sized exact-side Kalshi asks after fees, with game/date uncertainty and multiplicity control. No cohort was enrolled or tested; `research/model_continuous/round_436/COACH_AS_BLAINE.md`.

### Round 437 — Two-for-one substitution response × opponent transition defense (OPEN, untested)

A coach's prior substitution response immediately after a late-quarter two-for-one attempt may interact with the next opponent's prior transition defense following early-clock shots. Either direction is possible; score, time, possession, personnel, coaching continuity and markets confound it. Authenticate the possession sequence, clock, substitutions, transition opportunities and prequote history; an early-clock shot alone does not prove intent. No cohort was enrolled or tested; `research/model_continuous/round_437/COACH_AS_BLAINE.md`.


### Round 438 — Defensive pressure after retained-possession technicals (OPEN, untested)

A team's historical defensive pressure on an inbound after an opponent's technical free throw with possession retained may interact with that opponent's prior inbound turnover rate. Selection, foul type, score, player availability, possession entitlement, coach continuity and pricing may explain any association. Authenticate technical type, possession, inbound and turnover sequence and prequote custody; fit the main effects and interaction on earlier games, then evaluate a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks and settlements after fees, with game/date clustering and multiplicity control. No cohort or effect was measured in round 438; `research/model_continuous/round_438/COACH_AS_BLAINE.md`.

### 2026-12-03 — Repair roster continuity source and historical custody

The current CBB continuity CSV is zero for all 727 teams, while a normalized player-ID join gives nonzero returning-minutes shares for 585. The UConn 2025 and 2026 roster name lists are identical, so a historical season label alone is not reliable point-in-time roster evidence. Rebuild with normalized IDs and same-team prior minutes, test transfer assignments and denominators, and archive dated pregame roster receipts; independently validate historical season rosters before fitting continuity-by-season-stage. The audit is `research/nightly_deep_2026-12-03/continuity_audit.json`; the effect is untested.

### Nightly deep 2026-12-04 — NHL goalie-out regime and next leads

The score-aware, prior-date NHL team regime was tested on 4,395 parsed final regular-season games. On 262 exposed 2026–27 spread and 262 total YES sides, the outcome-only model was +0.00154 and +0.00107 Brier versus the recorded ask; both date intervals included zero. The fixed spread rule returned +29.66% on 34 hypothetical trades (date CI [-24.13%, +79.70%]), not verified fills. The no-factor spread baseline was weaker in the final-year priced sample, but an improvement was not detected in 2025–26 fixed-line validation. Exact features, Holm family, coefficients, and a forward capture script are in research/nightly_deep_2026-12-04/. No promotion.

**Lead: delayed-penalty versus deliberate goalie-out state.** An observed goalie-absent situation may reflect a delayed penalty rather than a trailing-team coaching pull. Authenticate substitution, penalty and whistle sequences and match coach identity before constructing an opportunity-normalized pull rate; test the signed interaction with opponent empty-net finishing on strictly later timed and sized spread/total asks. Do not treat the current proxy as a coach effect. OPEN, untested.

**Lead: first quote versus first two-sided CBB book.** In the 22-game Dec 3 shadow input set, 88 of 283 spread YES quotes had zero/missing bid and the median first quote was 26.65 hours before tip. Test, on a newly frozen later cohort, whether candidate-minus-ask loss changes when comparing the first quote to the first later positive bid with bounded spread for the same contract; retain both raw asks, exact timestamps, sizes and all candidates, cluster by game/date, and correct the paired family. This is an untested book-maturation hypothesis, not proof of edge or a repeat of the current one-date calibration.

### Round 478 — Substitutions after an overturned foul × opponent post-review tempo (OPEN, untested)

An NBA team's prior substitution response immediately after an opponent's challenge overturns a foul might interact with the opponent's prior post-review pace in either direction. Review selection, score, clock, personnel and market anticipation confound it. Authenticate challenge result, ordered substitutions, lineups, possession times and prequote histories before any independent timed-price test. No cohort was enrolled or measured; `research/model_continuous/round_478/COACH_AS_BLAINE.md`.

### 2026-12-08 — NFL cross-market receiving role (Scout #217; queued by round 484)

Scout hypothesizes that a player's pregame receiving-yards main line divided by the reception main line may distinguish reception-floor risk beyond the reception line itself. The cited analysis is exploratory and uses bookmaker-derived probabilities, not matched Kalshi asks; position, workload, scratches and market information may explain the association. Test against a simple position indicator and existing model using authenticated prequote lines, player identity and exact-side native asks on an eligible settled sample with remaining overlapping-sample and family look capacity. Separate any exposed diagnostic from a prospectively frozen test. Scout source: `research/scout/FINDINGS.md` #217; round 484 did not score or validate it.

### 2026-12-08 — NHL player-prop bookmaker coverage (Scout #222; round 486)

Distinct-book count on a player's main line may relate to shots-on-goal or points floor calibration beyond the line, model probability and price. The Scout's near-close bookmaker study is exploratory, not a Kalshi test; player role, availability, market price and timing may confound it. A test needs authenticated prequote distinct-book counts, identity, recorded model probability, timed exact-side Kalshi ask and settlement, plus available family and overlapping-sample look capacity. Fix the model before outcomes and use game-clustered uncertainty and multiplicity control. See `research/model_continuous/round_486/`.

### 2026-12-08 — CBB underdog cushion × prequote main-spread size (Scout #225; round 488)

Scout hypothesizes that underdog cushion outcomes vary with the size of the pregame main spread. Its analysis uses retrospectively retrieved provider-labeled closing spreads and final scores, not a matched real-Kalshi model-vs-ask test; selection, market pricing, correlated strikes and the timing of the close are alternative explanations. A future test needs an authenticated main spread observed before the exact Kalshi quote, aligned team/contract and settlement rules, recorded model p, sized exact-side ask and verified settlement. Identify all prior overlapping sample and family looks before registering and scoring, and use game/date clustering and multiplicity control. The December 8 real-ticket family has already been repeatedly examined; do not re-score it. The existing forward tracker can log CBB spreads, but its output does not itself record the book main spread. Round 488 did not fit or score this hypothesis; no proposed preference is validated. See `research/model_continuous/round_488/` and `research/scout/FINDINGS.md` #225.

### 2026-12-08 — CBB margin dispersion versus prequote total (Scout #226; round 489)

Scout reports a small exploratory difference between pooled and total-dependent CBB margin dispersion using final scores and retrospectively retrieved median closing lines. Its script compares synthetic cushion probabilities, not recorded model probabilities versus Kalshi asks, and the close is not authenticated as available before the relevant Kalshi quote. It does not establish an edge or justify a production rule. For a later test, first identify an independent, scoreable settled cohort with a prequote main total, exact contract mapping, recorded model probability, timed exact-side ask and binary settlement; establish all overlapping look capacity and coordinate with Strategy Lab's related early-season variance work before freezing a test. Do not re-score the compromised December 8 tickets or unseal round 450 early. No cohort was enrolled, factor fitted, or comparison scored in round 489. See `research/web_scout/scout226_cbb_sigma_by_total.py`, `research/scout/FINDINGS.md` #226, and `research/model_continuous/round_489/REPORT.md`.

### Nightly deep 2026-12-09 — CBB fatigue did not improve anchored probabilities

Written 2026-12-09T01:18:31-08:00. A frozen prior-season schedule-density residual model on 2026–27, applied conservatively to recorded CBB ladders, did not improve anchor Brier: totals +0.000040 [−0.000342, +0.000376] on 5,468 sides / 328 games; spreads +0.000010 [−0.000113, +0.000098] on 8,117 sides / 319 games (date bootstrap). The total-residual mean squared error versus the close worsened +2.772 [0.588, 5.177] on 1,663 games; two-sided Holm p=.0354 within the six prespecified comparisons. The ladder set includes overlap with exposed December 8 ticket legs and is not independent certification. No promotion. See research/model_continuous/nightly_2026-12-09/CODEX_REPORT.md.

Next leads: authenticate pre-tip venue coordinates and travel/time-zone changes with new prospective priced data; preserve all CBB tracker candidates with model-before-quote receipts and size so the anchor and future factors can be tested without selection or closed-cohort reuse.

### 2026-12-09 — Scout #233: book width × lead time and model disagreement

Scout's exploratory `research/web_scout/scout233_edge_outcomes_by_book.py` stratifies recorded calibrated model probabilities by bid-ask width and time to tip, and compares them with the midpoint on settled `research/forward_tracker/` rows. It has already examined outcomes; repeats per contract across width/time cells and naive standard errors weaken the apparent evidence, and midpoint is not the executable ask. The input includes selected candidate rows and can contain imported seed rows. Whether a prequote book-width interaction improves a genuinely new factor against the exact-side ask remains unknown. Before any new score, establish model/feature/quote timing and independent settlement, reconcile all family-wide and overlapping looks including Scout #233, freeze the feature and test, and use game-clustered uncertainty and ask plus fees for economics. No policy recommendation, new look, or fitted coefficient in round 490; see `research/scout/FINDINGS.md` #233 and `research/model_continuous/round_490/REPORT.md`.

### 2026-12-09 — Scout #235 as a countercheck to early wide-book claims

Scout's `research/web_scout/scout235_early_ask_pnl.py` examines selected settled forward-tracker sides at the early ask across several width, model-minus-ask and ask thresholds. Its row-level standard errors do not account for correlated legs; the tracker includes selected candidates and may include seed imports. This is an exposed exploratory follow-up to #233, not a new factor or verified fill performance. Account for this and other overlapping looks before any new study; an independent prequote-custodied feature, recorded probability, exact-side ask and settled cohort are needed. Round 491 scored nothing and made no policy recommendation. See `research/model_continuous/round_491/REPORT.md`.


### 2026-12-09 — Scout #236 price drift: countercheck and open mechanism (round 492)

Existing lead B-MKT-19 covers near-tip movement. Scout #236's apparent fade edge used an already examined tracker sample; Strategy Lab Exp 225, 227 and 228 added overlapping looks. Exp 230's separate earlier historical ladder test did not pass its date-clustered conditions and had too few NHL games for its league check; it did not include model probabilities, CBB, verified fills or a prospectively frozen model comparison. Injury/news timing and early quote noise remain plausible explanations; Exp 227's broad news tag was inconclusive. Do not rescore those samples or treat drift alone as a genuinely new factor. An eventual distinct mechanism needs prequote custody, exact-side asks, settlement and family-wide look capacity; no new cohort or prospective test was enrolled in round 492. See `research/model_continuous/round_492/REPORT.md`.

### 2026-12-09 — CBB moneyline versus spread residual (Scout #258; round 493)

Exploratory idea: a prequote bookmaker moneyline residual after controlling for spread and spread juice may contain information about CBB margin tails. Scout #258 used retrospective book closing lines and final scores; no recorded model-p versus Kalshi-ask comparison was made. Related Scout #257 already inspected tracker settlements, using separate last pretip market quotes without proving they all preceded each scored ask. Timing, shared market information, selection, and repeated looks can explain the findings. For a future eligible test, authenticate all prequote inputs, model p, exact-side timed Kalshi asks, contract identity, terminal outcomes and remaining family-wide look capacity; fit only on earlier data and evaluate a frozen independent later cohort. No cohort, coefficient, score, or promotion in round 493. See `research/model_continuous/round_493/REPORT.md`.

### Nightly deep 2026-12-10 — CBB travel distance / time-zone / body-clock: null
Frozen ea91f54a1 before scoring. Venues geocoded (GeoNames cities500 + 13 manual), 13 features, ridge on 2024-26 (16,934 games). Held-out 2026-27: closing total MSE -0.38 [-1.35,+0.46], margin +0.11 [-0.30,+0.57] (1,701 games); vs real Kalshi ladders total Brier -0.000078 [-0.000213,+0.000055] (5,923 sides/355 games), spread -0.000027 [-0.000156,+0.000122] (8,862/348); Holm 1.0. The close prices travel. See research/model_continuous/nightly_2026-12-10/REPORT.md.
Next leads: (1) score every CBB/NBA/NHL tracker comparison on the LAST pre-tip quote (spread<=.10); earliest-quote comparisons flip sign in CBB totals. (2) CBB total legs with served p>=.95 hit .915 vs ask .962 (223 sides/126 games): test a hard cap at ask for CBB totals at served p>=.95 on Dec 10+ games. (3) NBA assists/rebounds are the only cells beating the last ask walk-forward (13 games); keep logging, re-check at 50+ games.

### Nightly deep 2026-12-16 — P6 / B-FORM-01 / B-FORM-02 NBA recent form (minutes/role change vs same-role streak): tested-null vs Kalshi
Written 2026-12-16T01:07:43-08:00. Prereg c84b07572, coefficients frozen fdb048a6a (2023-26 fit, half-life 2). Real in held-out 2026-27 box scores (reb MSE -0.083 [-0.145,-0.019], 3pm -0.012 [-0.024,-0.001]; 4,022 player-games) but adds nothing vs Kalshi: 6,337 tracker sides / 48 games, Brier on served p pts +0.0023 [+0.0001,+0.0046], ast +0.0021, reb -0.0003, 3pm -0.0005; on ask similar; Holm >= .37. Slope of (hit-ask) on form signal +0.046 [-0.044,+0.135]; streak-only ~0 — no over/under-reaction, no fade edge. Streaks mean-revert ~80% in history (c_RF .13-.23) and the market knows it. See research/model_continuous/nightly_2026-12-16/REPORT.md.
Next leads: none on form itself. Remaining untested pregame items with real data paths: B-INJ-03 opponent rim-protector/starting-C out -> rebound/points props; B-FORM-09 return-from-injury minutes ramp.

### Round 498 — Scout #354/#355 CBB cal_p vs Kalshi mid sorting (exposed Dec 16 shadow near-tip increment)
Scout #354: when CBB `cal_p` is 3pp+ above the Kalshi mid near tip, the gap is model mis-sorting; the legs hit at the mid. Scout #355 mirror: CBB legs the mid rates >=80% but `cal_p` rejects hit at the mid and well above `cal_p`. Scored on the fresh CBB shadow capture (`cbb_track_travel_v1`) near-tip cohort for Dec 14–16 PT (only Dec 16 had <=3h quote runs): 773 legs / 39 games / 1 date. #355 subset (mid>=0.80, mid-cal>=0.03, cal<0.80) n=69/35 games hit 86.96% vs mean cal 75.84% vs mid 87.82% (hit-cal +11.11 pp, hit-mid -0.86 pp), Brier cal-mid +0.016219 [-0.007411, +0.036828]. #354 model-favored n=229/38 games hit 73.80% vs mean cal 92.33% vs mid 81.62% (hit-cal -18.53 pp, hit-mid -7.82 pp), Brier cal-mid +0.041664 [+0.003015, +0.080767]. Both below Scout's 400/500-leg bars; family Holm p 0.357 and 0.104; exposed diagnostic only, no promotion. Next: freeze a prospective multi-date near-tip CBB check on upcoming slates before tip and score after settlement; do not reuse the Dec 16 cohort. See research/model_continuous/round_498/REPORT.md.

### Nightly deep 2026-12-17 — P3 / B-INJ-02 / X-06 NHL opposing starter goalie -> skater points: tested-null vs Kalshi
Written 2026-12-17T01:14:50-08:00. Prereg 365471d31, frozen 61c414741 (fit 2023-26, 128,602 skater-games). GQ -0.0426/pp sv% (sign stable 3 seasons), minority starter +3.8%. Full-season WF: 2024-25 +0.00049 [+0.00019,+0.00078], 2025-26 +0.00009 [-0.00034,+0.00051] (fails); 2026-27 YTD +0.00060 [+0.00002,+0.00117]. Kalshi 1,768 sides / 82 games: Brier -0.00026 [-0.00077,+0.00026] (avg ask move 0.67c). First P3 test on skater points; real but too small to beat Kalshi. See research/model_continuous/nightly_2026-12-17/REPORT.md.
Next leads: B-INJ-03 opponent rim-protector out; B-FORM-09 return-from-injury ramp; NHL goalie effect on SOG/goals rungs only if Kalshi tracker starts logging them.


## 2026-12-17 — Scout #255 ask-cent clustering (exposed non-replication, round 501)

Tested asks one cent above a round five-cent level (cents 1 or 6) on 31,414 settled chalk_capture real-Kalshi legs (Dec 2–16, 2026 PT; ask 0.88–0.995, spread ≤5¢). Tagged-minus-rest hit-minus-ask was +0.27 pp (95% event-cluster CI −0.50 to +1.00 pp, Holm p 0.979), not Scout's exploratory +1.2 pp; ask-Brier contrast was also null. No rule adopted. Details: `research/model_continuous/round_501/REPORT.md`.


## 2026-12-18 — Scout #349 log-opinion-pool weights (exposed non-replication, round 502)

Tested Scout #349's claim that near tip the Kalshi mid absorbs `cal_p` in CBB and NHL while NBA keeps a small cal weight, on the fresh Dec 17, 2026 PT near-tip forward-tracker increment (670 settled real-Kalshi sides, 26 games; 0 overlap with rounds 494/496/498/500). CBB+NHL `Brier(cal_p) − Brier(mid)` was −0.001700 (95% game-cluster CI −0.016304 to +0.011151, Holm p 0.795), slightly the opposite of the scout's direction and crossing zero; NBA was +0.000847 with only 3 game clusters, so not usable evidence. No rule adopted. Follow-up lead: a multi-night prospectively frozen near-tip cohort with all overlapping looks accounted for would be needed to test per-sport cal-vs-mid pool weights. Details: `research/model_continuous/round_502/REPORT.md`.


## 2026-12-18 — Scout #357 early-vs-late Kalshi mid timing (exposed diagnostic, round 503)

Tested Scout #357 on the Dec 14+, 2026 PT forward-tracker holdout (1,684 paired settled legs in 84 games, Dec 16–17; 1,504 ticker-sides overlap rounds 496/500/502; 180 clean legs on Dec 16). Early (4–8h) minus late (<=1h) mid Brier +0.001141 [−0.000270, +0.002624], Holm p 0.113; NBA-only drift slope of (y − early mid) on (late − early) 1.266 [+0.435, +2.179], Holm p 0.0057 over 16 game clusters; floor early-mid>=0.80 n=1,078, down-drift share 4.55%. Below the scout's 3,000-new-leg bar; exposed, not held-out OOS; nothing promoted. Next lead: test whether NBA late drift carries outcome information (slope >1) on a later, larger NBA-only prospectively frozen set before using it; do not rescore this cohort. See research/model_continuous/round_503/REPORT.md.

## 2026-12-21 — Scout #395 Kalshi NBA spread-vs-total alt-rung sigma (exposed, round 505)

Scored Scout #395 on 3,256 settled chalk_capture real-Kalshi NBA SPREAD/TOTAL legs (Dec 2–17, 2026 PT; 76 games; ask 0.88–0.995, nearest snapshot 5h pre-occurrence; 3,160 legs overlap round 501 exposed outcomes). In the registered ask 0.88–0.93 band (n=1,520), SPREAD minus TOTAL hit−mid was −0.009764 [−0.055875, +0.034952], Holm p 1.000; within SPREAD, small-|spread| (<9) minus large-|spread| (>=9) was −0.023356 [−0.101461, +0.063879], Holm p 1.000. Direction matched the scout and the descriptive all-ask SPREAD hit−mid gradient was monotonic (<4.5 −1.73 pp, 4.5–8.5 +0.85 pp, >=9 +2.77 pp), but intervals cross zero and the band excludes 0.70–0.88. No rule adopted. Lead: prospectively freeze a full-ladder 0.70–0.93 Kalshi NBA spread/total capture with the live main line and 50+ post-freeze games. Details: `research/model_continuous/round_505/REPORT.md`.

## 2026-12-21 — Scout #380 Kalshi NFL total-rung low-total deep unders (exposed, round 506)

Scored Scout #380 on 349 settled chalk_capture real-Kalshi NFL KXNFLTOTAL legs (Dec 3–17, 2026 PT; 29 games; ask 0.88–0.995, nearest snapshot 5h pre-occurrence; 343 legs overlap round 501 exposed outcomes). Blocked slice (low-total median <= 41, cushion >= 7, under legs): n=27 in 5 games, hit 88.89% vs mean ask 94.11%, hit−ask−fee −5.60 pp, game-cluster bootstrap CI [−36.57, +6.20] pp, Holm p 0.704. Deep-under minus deep-over hit−mid −0.23 pp [−10.63, +9.53] pp over 129 vs 140 legs / 29 games, Holm p 0.964. Low-total deep over legs also lagged (−6.14 pp after fee), so the deficit is not under-specific and the sample is far below Scout's 40+ game bar. Exposed diagnostic, no promotion; do not rescore this cohort. `research/model_continuous/round_506/`.

## 2026-12-21 — Scout #381 Kalshi NFL spread-rung fav-by-3.5+ overpricing (exposed, round 507)

Scored Scout #381 on 516 settled chalk_capture real-Kalshi NFL KXNFLSPREAD legs (Dec 3–17, 2026 PT; 29 games; ask 0.88–0.995, nearest snapshot 5h pre-occurrence; 506 legs overlap round 501 exposed outcomes; Dec 18/21 snapshots have 0 settled ticker-sides). Far-favorite YES slice (fav wins by over t >= 3.5): n=68 in 11 games / 3 dates, hit 95.59% vs mean ask 93.69%, hit−ask−fee +1.49 pp, game-cluster bootstrap CI [−6.68, +6.18] pp, Holm p 1.000 — point estimate opposite Scout's predicted overpricing but CI crosses zero and 11 games is far below Scout's 40+ game bar. Far minus near-ML (fav by 1.5/2.5, n=68 vs 26) hit−mid +1.98 pp [−11.19, +19.46] pp, Holm p 1.000. Exposed diagnostic, no promotion; do not rescore this cohort. `research/model_continuous/round_507/`.

## 2026-12-21 — chalk_capture occ timestamp offset (+3h) leaks in-game quotes into nearest-5h selection (round 508 lead)
- Finding: `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` `occ` timestamps look like Pacific wall-clock time with a `Z` suffix, +3 h from real ET-based UTC kickoff. Example: DALSEA KXNFLTOTAL over 42.5–54.5 asks jump to 0.91–0.99 in rows labeled 2.029 h before `occ` (actually ~1 h after kickoff) while absent at the 5.083 h snapshot; game finished between 45.5 and 48.5.
- Impact: nearest-5.0h selection is true pregame (~2 h real lead) only for tickers already in the chalk band; late-appearing tickers pick in-game rows. 186 of 349 selected NFL TOTAL rows in round 508 have `hours_to_occ <= 3.5`.
- Suggested test: verify `occ` against a real kickoff feed, then re-derive pregame rows (hours_to_occ > 3.5) for the chalk-band cohorts (round 501 overall, round 505 NBA sigma, round 506 NFL total, round 507 NFL spread) before reusing their gradients; do not treat hours_to_occ <= 3.5 rows as pregame quotes.

## 2026-12-21 — Scout #393 NBA total residual shape and over-under symmetry (exposed, round 509)

Scored Scout #393 on 783 settled chalk_capture real-Kalshi NBA KXNBATOTAL pregame legs (Dec 2–17, 2026 PT; 75 games, 13 dates; ask 0.88–0.995; pregame filter hours_to_occ > 3.5 after round 508's +3h occ offset; 783/783 overlap round 505 and 753/783 round 501 exposed outcomes). Primary all-legs hit−ask−fee −0.30 pp, game-cluster bootstrap CI [−4.47, +2.99] pp, Holm p 1.000. Over-minus-Under hit−mid +0.005 pp [−7.88, +7.85] pp, Holm p 1.000 — Scout's residual symmetry holds cleanly. Scout's stated 10.5–14.5 shoulder band is barely covered (1 leg); the descriptive 15–18.5 cushion bucket (48 legs/39 games) hit 81.25% vs mean ask 88.60% (−8.06 pp after fee, prior empirical p 0.838), consistent with Scout's thin-shoulders direction but small and not a registered contrast. Empirical-CDF rule block set (703/783 legs) hit−ask−fee −0.58 pp descriptive. No rule adopted; exposed diagnostic, no promotion; do not rescore this cohort. Lead: prospectively freeze a pregame KXNBATOTAL capture covering ask 0.70–0.88 with real kickoff timestamps and the live Kalshi main line, fit on 2021-26 closing totals + finals, and check whether the 15–18.5 cushion gap replicates on fresh post-Dec-17 legs. Details: `research/model_continuous/round_509/REPORT.md`.

## 2026-12-22 — Post-Dec-18 forward-tracker shadow validation of engine/shadow_fixes.py (exposed, round 510)

Scored the frozen MR-60 zero-refit shadow evaluation on the new post-Dec-18 settled slice (tk 5,239 deduped pre-tip forward-tracker legs; Dec 19/21/22, 2026 PT; NCAAB 3,614, NBA 1,529, NHL 96; 0 overlap with MR-60 Dec 3–18 n=20,665). GH-010 NCAAB p>=0.80 dBrier −0.002322 [−0.005301, +0.000475], p>=0.90 −0.002415 [−0.004780, −0.000112] (ROI ceil −2.86%); FBQ-188/202 pooled 80–99% dBrier −0.001587 [−0.003432, +0.000205]; GH-008 ast/reb 0.90–0.95 dBrier +0.002334 [+0.000966, +0.003493] with n=2 gated and n=1 at 95%+; FBQ-191 NCAAB kept-vs-vetoed ROI gap +0.25 pp vs MR-60's +3.57 pp (veto win did not replicate); FBQ-029 harm replicated (NBA +0.002541); FBQ-048 copula worse (+0.0017/+0.0070 Brier); FBQ-190 descriptive lift 1.163x both OO (n=92) and UU (n=135); FBQ-197 flat. No edge shown, 0 promotions; exposed diagnostic, not held-out OOS. Next lead: rerun the same frozen scoring on a full post-Dec-22 week (5-7+ PT dates, more NBA/NHL) and require one sign across 3+ independent weekly increments before any shadow fix approaches production. See `research/model_continuous/round_510/REPORT.md`.

## 2026-12-22 — Full-season NHL prior-10 PDO mean reversion on skater points/SOG props (round 511)

Full multi-season walk-forward (2023-24→2024-25, +2024-25→2025-26, +2025-26→2026-27 through Oct 20) on read-only `research/freebuff_runs/fs_nhl_contracts_features.parquet` and `fs_nhl_dataset.parquet`: 10,275 bookmaker-close contract test rows / 284 games and 99,604 box skater-game test rows / 2,767 games; 3 looks registered under `nhl_pdo10_skater_fs_wf_2023_2026`. Own-team prior-10 PDO (percentage points) predicts next-game skater points in box scores (ΔLL/row +0.001132 [+0.000700, +0.001555], Holm p 5.56e-7; β −0.0192/−0.0202/−0.0215 per +1 pp, IRR 0.979–0.981, all 3 folds negative) but is null for SOG (ΔLL −0.0000156, Holm p 0.748) and adds no edge over the calibrated closing bookmaker prop market (ΔBrier +0.0000665 [−0.0000638, +0.0002118], Holm p 0.682; residual β positive in all folds; raw book Brier 0.238629, baseline 0.238391, challenger 0.238458). Historical prices are bookmaker closing consensus proxies, not real Kalshi asks; 0 new real-Kalshi comparisons, 0 held-out OOS, 0 promotions. Lead: do not rerun on the bookmaker-consensus panel; if revisited, test on fresh post-Dec-22 real-Kalshi asks with prior PDO recomputed for 2026-27 box rows (14,292 box-only 2026-27 rows lack packaged pdo10) and a richer player-prop baseline than prior-rate×TOI. Details: `research/model_continuous/round_511/REPORT.md`.

## 2026-12-23 — Full-season NHL own-team goalie-pull aggressiveness (`pull_secs`) on skater points/SOG props (round 512)

Full multi-season walk-forward (2023-24→2024-25, +2024-25→2025-26, +2025-26→2026-27 rows with pull_secs) on read-only `research/freebuff_runs/fs_nhl_contracts_features.parquet` and `fs_nhl_dataset.parquet`: 14,235 usable contract rows / 387 games (test 10,275 / 284) and 99,766 box skater-game test rows / 2,772 games; 3 looks registered under `nhl_pull_secs_skater_fs_wf_2023_2026`. `pull_secs` (own-team goalie-pull aggressiveness, PRIOR, EWMA hl=20) adds no edge over a calibrated bookmaker-close prop baseline: pooled ΔBrier −0.0000537 [−0.0001413, +0.0000364], Holm p 0.233; residual β per +10 s negative in all 3 folds (−0.0150/−0.0164/−0.0215), opposite the pre-registered positive direction. Box points +0.0000446 log-likelihood/row [0.0000062, 0.0000810], Holm p 0.0591 (fails), β +0.0050/+0.0073/+0.0091 (~+0.5–0.9% points per +10 s); box SOG null/slightly worse (−0.0000135 [−0.0000252, −0.0000020], Holm p 0.0591). Historical prices are bookmaker close proxies, not Kalshi asks; 0 new real-Kalshi comparisons, 0 held-out OOS, 0 promotions. Lead: do not rerun on the bookmaker-consensus panel; if any skater-prop factor is pursued, test on a prospectively frozen post-Dec-22 real-Kalshi ask cohort with real prop legs. Details: `research/model_continuous/round_512/REPORT.md`.

## 2026-12-23 — Full-season NHL own-team penalty-drawing rate (`pens_drawn`) on skater points/SOG props (round 513)

Full multi-season walk-forward (2023-24→2024-25, +2024-25→2025-26, +2025-26→2026-27 rows with pens_drawn) on read-only `research/freebuff_runs/fs_nhl_contracts_features.parquet` and `fs_nhl_dataset.parquet`: 14,235 usable contract rows / 387 games (test 10,275 / 284) and 99,766 box skater-game test rows / 2,772 games; 3 looks registered under `nhl_pens_drawn_skater_fs_wf_2023_2026`. `pens_drawn` (opponents' penalties taken per game, i.e. PP opportunities drawn by this team, PRIOR EWMA hl=20, per +1/game) adds no edge over a calibrated bookmaker-close prop baseline: pooled ΔBrier +0.0001062 [−0.0002725, +0.0004872], Holm p 1.000; residual β per +1 negative in all 3 folds (−0.1091/−0.0934/−0.0498), opposite the pre-registered positive direction. Box points null (−0.000008678 log-likelihood/row [−0.00004961, +0.00003362], Holm p 1.000, β +0.0103/+0.0040/+0.0051); box SOG only marginal (+0.00001127 [−0.000000771, +0.00002320], raw p 0.0624, Holm p 0.187; 2024-25 fold significantly worse; β −0.00056/+0.00343/+0.00568). Historical prices are bookmaker close proxies, not Kalshi asks; 0 new real-Kalshi comparisons, 0 held-out OOS, 0 promotions. Lead: do not rerun on the bookmaker-consensus panel; if any skater-prop factor is pursued, test on a prospectively frozen post-Dec-22 real-Kalshi ask cohort with real prop legs. Details: `research/model_continuous/round_513/REPORT.md`.

- 2026-12-23 (round 514): NHL own-team faceoff win percentage (`fo_pct`, EWMA hl/prior clock) tested as full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (10,275 test rows, 284 games) and box skater-games (99,766 rows, 2,772 games) — null on all three looks (contracts ΔBrier +0.00001447, CI crosses 0, Holm p 1.000; box points/SOG ΔLL CIs cross 0, Holm p 1.000). Lead closed on this panel; next team/player trait factor should use fresh real-Kalshi asks with a post-Dec-22 settled prop cohort.

- 2026-12-23 (round 515): NHL closing game total environment (`close_tot`, per +1.0 goal centered at 6.0) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (10,275 test rows, 284 games) and box skater-games (99,784 rows, 2,772 games) — null/opposite on contracts (ΔBrier +0.000409, CI crosses 0, Holm p 0.442; β negative in all 3 folds) and SOG significantly worse pooled (ΔLL/row −0.0000697, Holm p 0.0112); lead closed on this panel. Next team/player trait factor should use fresh real-Kalshi asks with a post-Dec-22 settled prop cohort.

- 2026-12-23 (round 516): NHL own-team power-play goals for per game (`ppg_for`, EWMA hl=20, PRIOR clock; `ppgf = ppg_for − 0.70`, per +1.0 PP goal/game) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (10,275 test rows, 284 games) and box skater-games (99,766 rows, 2,772 games) — null on all three looks: contracts ΔBrier +0.00001828 [−0.00003062, +0.00006668], Holm p 0.478, residual β negative in all 3 folds (−0.06328/−0.04199/−0.02905, opposite pre-registered); box points ΔLL/row −0.000006737 [−0.00001612, +0.000002734] Holm p 0.478; box SOG ΔLL/row −0.000001057 [−0.000002665, +0.000000431] Holm p 0.478. Lead closed on this bookmaker-close panel; next team/player trait factor should use fresh real-Kalshi asks with a post-Dec-22 settled prop cohort. Details: `research/model_continuous/round_516/REPORT.md`.

- 2026-12-23 (round 517): NHL own-team process-vs-results shot-minus-goal share (`shot_minus_goal` = season-to-date shrunk shot share minus goal share, PRIOR clock; `smg_pp = 100 * shot_minus_goal`, per +1 pp) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (13,783 usable rows / 377 games; test 9,888 rows / 276 games) and box skater-games (140,098 usable rows / 3,915 games; test 94,600 rows / 2,646 games). No market edge: contracts ΔBrier +0.00009973 [−0.00013073, +0.00035617], Holm p 0.839, residual β negative in all 3 folds (−0.00725/−0.01850/−0.01042 per +1 pp, opposite pre-registered); SOG box null (ΔLL/row −0.00001190 [−0.00008148, +0.00005360], Holm p 0.839). Box points positive signal (ΔLL/row +0.00027190 [+0.00011400, +0.00042958], Holm p 0.00229; β +0.00608/+0.00820/+0.00969 per +1 pp, IRR 1.0061/1.0082/1.0097), but outcome-only and not above the closing market. Lead closed on this bookmaker-close panel; any next team/player trait factor should use fresh real-Kalshi asks with a post-Dec-22 settled prop cohort. Details: `research/model_continuous/round_517/REPORT.md`.

- 2026-12-23 (round 518): NHL opponent penalty-kill weakness (`opp_ppg_against`, opponent's EWMA hl=20 prior power-play goals allowed per game, PRIOR clock; `pk = opp_ppg_against − 0.70`, per +1.0 PP goal allowed/game) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (14,235 usable rows / 387 games; test 10,275 rows / 284 games) and box skater-games (146,415 usable rows / 4,071 games; test 99,766 rows / 2,772 games). No market edge: contracts ΔBrier +0.00001099 [−0.00000802, +0.00003066], Holm p 0.254, residual β sign-flipped (+0.02089/+0.00327/−0.03178 per +1.0); box points borderline (ΔLL/row +0.00004547 [+0.00000300, +0.00008650], Holm p 0.0666; β +0.03781/+0.04702/+0.05093, IRR 1.0385–1.0522); box SOG positive and significant (ΔLL/row +0.00006988 [+0.00004633, +0.00009238], Holm p 1.76e-8; β +0.01151/+0.02477/+0.02772, IRR 1.0116–1.0281). Lead closed on this bookmaker-close panel; remaining untested team traits in the same panel include opponent backup goalie (`backup`/`opp_backup`), goalie workload (`g_workload`), comeback ability (`comeback`) and empty-net goal rates (`en_gf`/`en_ga`), but any next factor should use fresh real-Kalshi asks with a post-Dec-22 settled prop cohort. Details: `research/model_continuous/round_518/REPORT.md`.

- 2026-12-23 (round 519): NHL own-team empty-net goal rate (`en_gf`, EWMA hl=20 prior empty-net goals scored per game, PRIOR clock; `en1 = en_gf − 0.20`, per +1.0 EN goal scored/game) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (14,235 usable rows / 387 games; test 10,275 rows / 284 games) and box skater-games (146,415 usable rows / 4,071 games; test 99,766 rows / 2,772 games). No market edge: contracts ΔBrier +0.00005877 [+0.00000432, +0.00011464] (challenger worse), Holm p 0.0758, residual β negative in all 3 folds (−0.19334/−0.10271/−0.04046 per +1.0, opposite pre-registered); box points null (ΔLL/row +0.00001720 [−0.00000083, +0.00003555], Holm p 0.0758; β −0.01931/−0.04313/−0.05488, opposite pre-registered sign); box SOG positive and significant (ΔLL/row +0.00002830 [+0.00000978, +0.00004749], Holm p 0.01098; β +0.02402/+0.02810/+0.03729, IRR 1.0243–1.0380). Lead closed on this bookmaker-close panel; remaining untested team traits in the same panel include comeback ability (`comeback`) and empty-net goals against (`en_ga`), but any next factor should use fresh real-Kalshi asks with a post-Dec-22 settled prop cohort. Details: `research/model_continuous/round_519/REPORT.md`.

- 2026-12-23 (round 520): NHL own-team comeback ability (`comeback`, shrunk EWMA share of games trailing after two periods with >=1 point, PRIOR clock; `cb1 = (comeback - 0.24) / 0.10`, per +0.10) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (14,298 usable rows / 389 games; test 10,275 rows / 284 games) and box skater-games (147,005 usable rows / 4,084 games; test 99,784 rows / 2,772 games). Clean null on all three looks: contracts dBrier +0.00012050 [-0.00025119, +0.00050906], Holm p 1.000 (residual beta positive in all 3 folds +0.1880/+0.1462/+0.1039 per +0.10, all CIs cross 0); box points dLL/row -0.00001083 [-0.00005699, +0.00003581], Holm p 1.000 (beta -0.01536/-0.01594/-0.00615, IRR 0.9848/0.9842/0.9939, opposite pre-registered sign); box SOG dLL/row +0.00001415 [-0.00005920, +0.00008599], Holm p 1.000 (beta +0.02042/+0.01870/+0.01513, IRR 1.0206/1.0189/1.0152). Ninth consecutive full-season factor (rounds 511-520) with no market edge on this bookmaker-close panel; remaining untested team traits in the same panel include opponent PDO (`opp_pdo10`), opponent goalie-pull aggressiveness (`opp_pull_secs`) and opponent empty-net goals against (`opp_en_ga`), but any next factor should use fresh real-Kalshi asks with a post-Dec-22 settled prop cohort. Details: `research/model_continuous/round_520/REPORT.md`.

- 2026-12-24 (round 521): Zero-refit real-ask shadow validation of `engine/shadow_fixes.py` on the fresh Dec 23, 2026 PT forward-tracker settled slice (2,116 exposed dedup pre-tip legs, 24 games; NBA 1,880, NCAAB 236; 0 overlap with MR-60 Dec 3–18 and round 510 Dec 19–22). No replication of the prior shadow wins: GH-010 NCAAB p>=0.80 dBrier −0.004524 [−0.019073, +0.006580] (n=170), p>=0.90 +0.000438 [−0.007699, +0.006314] (flipped worse); FBQ-188/202 pooled 80–99% dBrier −0.000557 [−0.002467, +0.001000] (n=1,207; ROI ceil −3.51% [−6.49%, −0.86%]); GH-008 ast/reb 0.90–0.95 dBrier −0.000088 [−0.001496, +0.001238] with 0 gated legs and p>=0.95 n=0; FBQ-191 veto kept vs vetoed ROI gap flipped to −7.04 pp (round 510 +0.25 pp; MR-60 +3.57 pp); FBQ-029 NBA harm persists (+0.001478); FBQ-197 flat/negative; FBQ-048/190 single-date descriptive. 0 promotions. Next increment needs a multi-date post-Dec-23 week (5–7+ PT dates with NBA/NHL props) before any shadow fix approaches production. Details: `research/model_continuous/round_521/REPORT.md`.

- 2026-12-24 (round 522): NHL opponent goalie-pull aggressiveness (`opp_pull_secs`, EWMA hl=20 prior seconds per game with opponent net empty while trailing in regulation P3, PRIOR clock; `op1 = (opp_pull_secs - 28.0) / 10.0`, per +10 s) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (14,235 usable rows / 387 games; test 10,275 rows / 284 games) and box skater-games (146,415 usable rows / 4,071 games; test 99,766 rows / 2,772 games). No market edge: contracts dBrier +0.00002967 [-0.00003720, +0.00010105], Holm p 0.767 (residual beta negative in all 3 folds -0.01905/-0.01530/-0.00995 per +10 s, opposite pre-registered positive sign); box points significantly worse (dLL/row -0.00003163 [-0.00005657, -0.00000777], Holm p 0.0328; beta -0.005227/-0.000683/+0.003599, IRR 0.9948/0.9993/1.0036); box SOG null (+0.000000099 [-0.00000451, +0.00000474], Holm p 0.967). Eleventh full-season factor (rounds 511-520 and 522) with no market edge on this bookmaker-close panel; remaining untested team traits are opponent PDO (`opp_pdo10`) and opponent empty-net goals against (`opp_en_ga`), but next tests should use fresh real-Kalshi asks on a multi-date post-Dec-23 settled prop cohort. Details: `research/model_continuous/round_522/REPORT.md`.

- 2026-12-24 (round 523): NHL opponent prior-10-game PDO (`opp_pdo10`, opponent sh%+sv% over its previous up-to-10 games minus 1.000, PRIOR clock; `op1 = 100 * opp_pdo10`, per +1 pp) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (14,057 usable rows / 382 games; test 10,275 rows / 284 games) and box skater-games (144,040 usable rows / 4,009 games; test 99,694 rows / 2,772 games). No market edge: contracts dBrier +0.00003751 [-0.00003482, +0.00011241], Holm p 0.313 (raw bookmaker Brier 0.238629, baseline 0.238392, challenger 0.238430; residual beta mixed +0.003280/+0.001827/-0.005141 per +1 pp, tiny); box points +0.00011643 log-likelihood/row [-0.00001961, +0.00027262], Holm p 0.261 (beta -0.006198/-0.006649/-0.007209, IRR 0.9938/0.9934/0.9928, opposite the pre-registered positive sign); box SOG -0.00002475 [-0.00005269, +0.00000297], Holm p 0.261 (beta -0.001042/-0.000966/+0.000463, IRR 0.9990/0.9990/1.0005). Twelfth full-season factor (rounds 511-520 and 522-523) with no market edge on this bookmaker-close panel; only `opp_en_ga` remains untested in that series, but next tests should use fresh real-Kalshi asks on a multi-date post-Dec-23 settled prop cohort. Details: `research/model_continuous/round_523/REPORT.md`.

- 2026-12-25 (round 524): NHL opponent prior empty-net goals against (`opp_en_ga`, opponent EWMA hl=20 prior EN goals conceded per game, PRIOR clock; `oe1 = (opp_en_ga - 0.20) / 0.10`, per +0.10) tested as a full-season walk-forward skater points/SOG factor on fs_nhl bookmaker-close contracts (14,235 usable rows / 387 games; test 10,275 rows / 284 games) and box skater-games (146,415 usable rows / 4,071 games; test 99,766 rows / 2,772 games). No market edge: contracts dBrier +0.00001939 [-0.00003130, +0.00007169], Holm p 0.465 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238432; residual beta negative in all 3 folds -0.014770/-0.017784/-0.012382 per +0.10, opposite the pre-registered positive sign); box points +0.000008377 log-likelihood/row [-0.0000003318, +0.000016687], Holm p 0.105 (beta -0.000982/+0.001933/+0.005842, IRR 0.9990/1.0019/1.0059); box SOG +0.00007505 [0.00005695, 0.00009406], Holm p 1.15e-14 (beta +0.002456/+0.003381/+0.006369, IRR 1.0025/1.0034/1.0064) — a standalone box association vs own prior rate/TOI baseline only, no price edge. Thirteenth full-season factor (rounds 511-520 and 522-524) with no market edge on this bookmaker-close panel; the round 511-524 team-trait series is closed. Next tests should use fresh real-Kalshi asks on a multi-date post-Dec-23 settled prop cohort and non-team-context prior-timed factors. Details: `research/model_continuous/round_524/REPORT.md`.

- 2026-12-25 (round 525): NFL implied yards-per-reception cross-market factor (Scout #217; `ypr1 = (same-game modal receiving-yards main line / modal receptions main line − 9.50) / 1.0`, per +1.0 ypr) tested as a full-season walk-forward factor on `research/freebuff_runs/fs_nfl_contracts_features.parquet` (2023–2025, 2 folds: train 2023 → test 2024; train 2023–24 → test 2025; bookmaker-close proxy). Receptions pooled test 6,621 rows / 388 games: ΔBrier +0.0000526 [−0.0001663, +0.0002642], Holm p 1.000 (raw bookmaker Brier 0.236097, baseline 0.237310, challenger 0.237363; β +0.01514/+0.01734 positive both folds, negligible; full-rank robustness ΔBrier +0.0000470 [−0.0001642, +0.0002531]). Receptions main-line only 4,506 / 388 games: ΔBrier +0.0000284 [−0.0000660, +0.0001281], Holm p 1.000. Receiving-yards 14,272 / 388 games: ΔBrier +0.0000341 [−0.0000634, +0.0001307], Holm p 1.000. Fixed-YPR tercile descriptives do not show the Scout pattern: low ≤8.6 hit−market_p −1.14 pp, mid −0.66 pp, high ≥11.4 −2.14 pp (high-YPR most overpriced). Scout #217 closed as null against closing consensus; 0 new real-Kalshi comparisons, 0 held-out OOS, 0 promotions. Details: `research/model_continuous/round_525/REPORT.md`.
- New lead from round 525 (descriptive only, NOT a pre-registered test): across all three fixed YPR terciles and both receptions folds (2024–2025), realized over hit rate sat about 0.6–2.2 pp below vig-free closing consensus `market_p` on receptions (pooled 2024 47.40% vs 48.01%; 2025 46.24% vs 48.40%), i.e., bookmaker closing consensus slightly over-prices NFL reception overs in this panel. Worth a pre-registered calibration test on fresh real-Kalshi asks/props once a multi-date post-Dec-23 settled cohort exists; do not treat this exposed descriptive as evidence.
- New lead from round 525 (needs a proper alt-rung selection design): Scout #217 specifically claimed the low-YPR gap is concentrated on reception floors (model p 0.80–0.95, catch lines 1.5–2.5). Round 525's all-lines linear log-odds factor does not isolate a floor-only interaction; a future test would need a frozen alt-rung selection rule and an independent settled cohort with exact-side asks.

- 2026-12-25 (round 526): NHL skater individual finishing luck (`finish_luck` = prior up-to-10-game shooting% minus prior up-to-40-game shooting%, both shrunk to 0.10 with 30 shots, strictly PRIOR within player groups; `fl1 = finish_luck / 0.05`, per +5.0 pp) tested as a full-season walk-forward factor on fs_nhl bookmaker-close contracts (7,362 points usable rows / 382 games; test 5,250 / 284 games) and box skater-games (149,588 usable rows / 4,406 games; test 108,257 / 3,169 games), folds 2024-25/2025-26/2026-27. No market edge: contracts points ΔBrier +0.0001862 [−0.0000104, +0.0003905], Holm p 0.1393 (raw bookmaker Brier 0.233942, baseline 0.233893, challenger 0.234079; residual β +0.03106/−0.07915/−0.03063 per +5 pp, mixed sign); descriptive contracts SOG ΔBrier +0.0000770 [−0.0000999, +0.0002488]. Strong standalone box association for points beyond prior rate×TOI: ΔLL/row +0.0017761 [0.001418, 0.002136], Holm p 4.51e-22; β −0.14254/−0.14373/−0.14631, IRR 0.8671/0.8661/0.8639, all 3 folds (hot finishers score less than prior rate implies) — outcome-only, not above closing market; box SOG null (ΔLL/row +0.00001926 [−0.00003243, +0.00007149], Holm p 0.4717). Lead closed on this bookmaker-close panel; do not promote the box signal; any revisit must use fresh real-Kalshi asks on independently captured seasons. Details: `research/model_continuous/round_526/REPORT.md`.

- 2026-12-25 (round 527): NHL team prior-7-day cumulative travel load (`travel7`) was null against bookmaker closing consensus (contracts ΔBrier +0.0000445, Holm p 0.434; box points/SOG null). Lead: any future travel/schedule factor should be tested against real Kalshi asks on fresh seasons, not another closing-consensus column.

- 2026-12-25 (round 528): NHL skater prior on-ice shot-attempt share (`oi_cf_share` = prior up-to-20-game on-ice CF/(CF+CA), shrunk to 0.500 with 100 pseudo attempts, strictly PRIOR within player groups; per +10.0 pp) was null against bookmaker closing consensus on contracts points (5,282 test rows/284 games, ΔBrier +0.00001227 [−0.00005634, +0.00008461], Holm p 0.733; residual β +0.04436/−0.00507/+0.00394 mixed) and contracts SOG descriptive (ΔBrier +0.00000986). Standalone box association positive for points (99,031 test rows/2,909 games, ΔLL/row +0.00075756, Holm p 1.17e-5, IRR ≈ 1.15 per +10 pp) and SOG (+0.00149258, Holm p 1.17e-13, IRR ≈ 1.11) beyond prior rate×TOI only — outcome association, not a market edge. Lead closed on this bookmaker-close panel; do not promote; any revisit needs fresh real-Kalshi asks on independently captured seasons. Details: `research/model_continuous/round_528/REPORT.md`.

- 2026-12-25 (round 529): NHL skater prior on-net shot accuracy (`shot_acc_prior` = prior up-to-20-game `y_sog/iff`, shrunk to 0.67 with 100 pseudo unblocked attempts, strictly PRIOR within player groups; per +5.0 pp) was null against bookmaker closing consensus on SOG contracts (5,256 usable rows/379 games; test 3,969/284, ΔBrier −0.00005171 [−0.00041836, +0.00032282], Holm p 0.847; residual β −0.0742/−0.0976/−0.0967, all 3 folds pre-registered negative direction but CIs cross 0) and descriptive points contracts (test 3,580/284, ΔBrier +0.00009253). Strong standalone box association for SOG (38,849 test rows/2,817 games, ΔLL/row +0.0015130 [0.0008934, 0.0021205], Holm p 7.85e-6; β −0.0653/−0.0690/−0.0710, IRR 0.9368/0.9333/0.9315, mean reversion toward 0.67) and null for box points (ΔLL +0.00005363, Holm p 0.847) — outcome association only, not a market edge. Lead closed on this bookmaker-close panel; do not promote; any revisit needs fresh real-Kalshi asks on independently captured seasons. Details: `research/model_continuous/round_529/REPORT.md`.

- 2026-12-25 (round 530): NHL skater prior venue-specific SOG rate divergence (`venue_sog_dev` = prior up-to-20-game SOG/60 at the target venue minus overall prior SOG/60, strictly PRIOR within player groups, shrunk toward 0 with 240 pseudo-minutes; per +0.50 SOG/60) was null against bookmaker closing consensus on SOG contracts (6,556 usable rows/382 games; test 4,919/284, ΔBrier +0.0000256 [−0.0000955, +0.0001530], Holm p 1.000; residual β −0.0287/−0.0130/−0.0055, opposite pre-registered positive direction, all CIs cross zero) and descriptive points contracts (test 5,269/284, ΔBrier −0.0001283). Box SOG null (111,805 test rows/3,169 games, ΔLL/row +0.00000196 [−0.00002970, +0.00003374], Holm p 1.000; β +0.00573/+0.00285/+0.00324, IRR 1.0058/1.0029/1.0032) and box points null (−0.00000827, Holm p 0.976) — no persistent venue split after shrinkage and no market edge. Lead closed on this bookmaker-close panel; do not promote; any revisit needs fresh real-Kalshi asks on independently captured seasons. Details: `research/model_continuous/round_530/REPORT.md`.

- 2026-12-26 (round 531): Non-linear LightGBM residual challenger (fixed hyperparameters) on NFL player-props contracts (bookmaker-close proxy, 41,038 rows / 561 games, walk-forward train 2023 → test 2024 and 2023–24 → test 2025). The as-run race reported receptions ΔBrier −0.005035 [−0.007867, −0.002032], Holm p 0.00293, but challenger column `route_proxy_prior` is CURRENT-game `snap_pct` × prior team pass rate (41,038/41,038 rows; corr 0.1114 with y vs 0.0083 for prior `route_proxy_last`), so the result is a target-game leak and invalid. Leak-corrected re-run (column removed) is significantly WORSE than the calibrated market-logit baseline in all 3 markets: receptions +0.004400 [+0.002083, +0.006671] Holm p 0.000336 (6,634/388), receiving yards +0.003897 [+0.001412, +0.006468] Holm p 0.002025 (14,671/388), rushing yards +0.010634 [+0.005450, +0.015529] Holm p 9.60e-5 (7,104/386); both folds worse in every market; raw market Brier better than both baseline and challenger in all 3. LEAD: `fs_nfl_build.py`'s `route_proxy_prior` must be treated as contaminated by every consumer of `fs_nfl_contracts_features.parquet` / `fs_nfl_dataset.parquet` (including `fs_gbdt_nfl.py`); fix the builder (rename or rebuild from prior-game `snap_pct_last * team_pass_rate_ewm5`) and re-check any model that used it. Any future non-linear GBDT pivot should use inner chronological validation inside training seasons, raw `market_p` as a comparator, and real Kalshi asks. 0 promotions. Details: `research/model_continuous/round_531/REPORT.md`.

## 2026-12-26 — Full-season NBA non-linear GBDT residual test on player props (round 533)

Full multi-season walk-forward (train 2023-24 -> test 2024-25; train 2023-24..24-25 -> test 2025-26) on read-only `research/freebuff_runs/fs_nba_base.parquet` (73,943 rows / 1,297 games; 4 markets: points/rebounds/assists/threes; bookmaker-close no-vig proxy `nv_over`). Fixed 78-feature LightGBM residual challenger (strictly-prior player-summary rates + pregame context + logit market/line) with time-based inner-series early stopping vs calibrated 2-feature market logit. On 49,231 test rows / 874 games the challenger is significantly WORSE in all 3 pre-registered looks (pooled ΔBrier +0.00074416 [+0.00042613, +0.00106625], Holm p 1.36e-05; scoring +0.00073317, non-scoring +0.00075502; 8/8 market×fold fits worse), and the raw no-vig closing line beats the challenger in every market. Leakage audit flags 0 (max |r| with actual 0.844, with minutes 0.613). 0 real-Kalshi comparisons, 0 promotions; `research/model_continuous/round_533/`. Lead closed on this panel/spec: do not rerun this GBDT feature set; future NBA work needs genuinely new inputs (lineup/injury/possession state) or a fresh pre-registered count/copula model with real Kalshi asks.

## 2026-12-26 — Post-Dec-18 real-Kalshi microstructure quote-shock follow/fade + MR-80 low-minutes NO side (round 534)

Exposed real-Kalshi diagnostic on `research/model_continuous/quote_time_log` snapshots joined to `research/forward_tracker/results.jsonl` for `game_date_pt` 2026-12-19..2026-12-25 (5 settled PT dates: Dec 19/21/22/23/25; outcomes already exposed under other shadow-fix rules; not held-out OOS). Test A: first ≥3¢ consecutive-snapshot yes-mid shock per ticker (537 events / 102 games / 5 dates) scored at the event snapshot ask with exact ceil taker fee; fade-all ROI −0.03% [95% game CI −9.61%, +9.79%], Holm p 1.000; follow-all ROI −9.88% [−18.58%, −1.38%], raw p 0.0234, Holm p 0.0701; fade 35–70¢ band n=168 ROI −0.01% [−14.88%, +13.05%], Holm p 1.000. Test B (1 look): 38 near-tip NBA `proj_minutes<=18` & `yes_ask>=0.75` legs (17 games, 4 dates); buy NO hit 21.05% vs mean no_ask 19.61%, ROI −1.11% [−70.94%, +76.50%], p 0.976; descriptive YES side hit 78.95% vs ask 82.95% (−4.00 pp, reproduces MR-80 direction but smaller than the broader −8.58 pp panel). Descriptive 8¢+ threshold tick: follow ROI +11.98% [−5.41%, +40.76%] (n=75 / 15 games) vs fade −24.75% [−51.01%, −5.36%] — post-hoc small-n lead only, requires a fresh pre-registered prospective sample. 1,103 unique exposed real-Kalshi ticker-sides / 566 tickers; 0 promotions; production unchanged. Details: `research/model_continuous/round_534/REPORT.md`.

## 2026-12-26 — NHL player-props non-linear GBDT residual walk-forward (round 535)

Full-season multi-season walk-forward on `fs_nhl_contracts_features.parquet` (14,298 rows / 389 games; points 7,572, SOG 6,726; seasons 2023-24..2026-27, but 2026-27 only 14 dates/96 games through 2026-10-20 because `data/projection_cache/nhl_contracts.pkl` ends there). LightGBM residual challenger (105 strictly-prior/pregame features, inner time-series early stopping then refit) vs calibrated closing-market logit baseline (`y ~ 1 + logit(market_p) + line`), test 10,275 rows / 284 games across 3 chronological folds. Challenger significantly WORSE in all 3 looks: player_points ΔBrier +0.005346 [+0.003601, +0.007071], Holm p 3.64e-09; player_sog +0.002913 [+0.001493, +0.004214], Holm p 2.43e-05; pooled +0.004172 [+0.003067, +0.005287], Holm p 1.74e-13; 6/6 market×fold fits worse; leakage audit flags 0. With round 533 (NBA, 8/8 folds worse) and leak-corrected round 531 (NFL, 3/3 worse), the GBDT-residual-on-closing-market family is closed as null across NBA/NFL/NHL props. Lead: future full-season work needs genuinely new inputs (confirmed goalie/injury/lineup state, own/opponent confirmed lines, real Kalshi ask paths) or a fresh pre-registered discrete count/copula model; do not rerun GBDT on this prior-feature family. 0 real-Kalshi comparisons, 0 promotions; details: `research/model_continuous/round_535/REPORT.md`.

## 2026-12-26 — NBA player-props discrete Negative Binomial count decomposition alt-line walk-forward (round 536)

Full-season multi-season walk-forward on `fs_nba_base.parquet` (73,943 rows / 1,297 games; seasons 2023-24..2025-26; bookmaker-close proxy, not Kalshi asks): Negative Binomial count distribution per market anchored at the closing main-line no-vig probability (`nv_over`), dispersion r fitted by training-only MLE (points r≈5.7–5.8, rebounds ≈18.8, assists ≈19.5–20.9, threes ≈15.2–16.0), scored on alt-line outcomes (YES k=1..6, NO k=1..8); test 49,231 rows / 874 games across 2 chronological game-disjoint folds, 558,506 complete-case alt-line observations. All 3 registered looks show no significant difference vs the panel's Gaussian/Poisson alt-line proxy (`p_implied_*`): pooled ΔBrier −0.000038 [−0.000177, +0.000106], raw p 0.603, Holm p 0.974 (Brier NB 0.109830 vs proxy 0.109867); YES alt n=166,090 −0.000283 [−0.000663, +0.000072], Holm 0.399; NO alt n=392,416 +0.000066 [−0.000117, +0.000253], Holm 0.974; 3 looks registered under `nba_count_decomp_altline_fs_wf_2023_2026`. Descriptive: NB beats empirical prior ΔBrier −0.008150 [−0.008780, −0.007536]; Δlog-loss pooled −0.003348 [−0.004186, −0.002549] favors NB while Brier is flat; market×fold signs mixed (assists −0.000802/−0.000787 and rebounds −0.000903/−0.000732 NB better; points +0.000666/+0.001658 NB worse; threes −0.000027/−0.000064); cushion pattern NB better at shallow alt rungs (YES c1–c3, NO c1–c3) and worse at deep tails (NO c5–c8, YES c5); unregistered row-equal sensitivity −0.000182 [−0.000343, −0.000023]. Fixed spec closed as null on this panel. Lead: if revisited, pre-register on real Kalshi alt-rung asks only (player-specific dispersion, one observation per row, game-clustered), not on this bookmaker-close panel. 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions; details: `research/model_continuous/round_536/REPORT.md`.

## 2026-12-26 — NFL player-props discrete count decomposition on alt-line rungs (round 537)

Full-season multi-season walk-forward on `research/freebuff_runs/fs_nfl_contracts_features.parquet` (41,038 rows / 561 games, 2023–2025; 3 markets reception_yds/rush_yds/receptions; bookmaker-close no-vig proxy, not Kalshi asks), scored on the panel's multi-threshold **alt-line rungs** (`modal`/`modal_line`/`alt_dir` labels; 24,642 alt rows total, 16,839 test-fold alt rows / 387 games across folds 2023→2024 and 2023–24→2025). Negative Binomial anchored at each player-game's main line (μ solved so P(X>modal_line)=main `market_p`, max anchor err 9.44e-15) with dispersion `r` fitted by training-only MLE on main-line rows (reception_yds r 1.113/1.088, rush_yds 1.641/1.463, receptions 17.468/17.012; a first-run logpmf-underflow bug was clipped to a finite floor and voided the original sample id, re-scored under `nfl_count_decomp_altline_fs_wf_2023_2025_fix`). Registered looks: NB vs Poisson shape all-alt ΔBrier −0.016138 [−0.018388, −0.013947], Holm p 1.8e-45 (NB rightly captures count overdispersion, Poisson is a strawman); NB vs closing bookmaker alt-line price all-alt +0.000277 [−0.000251, +0.000802], Holm p 0.304 (null); NB vs market on player_receptions n=2,115 +0.000783 [−0.000222, +0.001878], Holm p 0.288 (null). Per-market×fold NB-vs-market signs mixed (reception_yds +0.000569/−0.000346, receptions +0.000116/+0.002428, rush_yds +0.001299/−0.000219, all CIs cross 0); Poisson-vs-market +0.016415 [+0.014077, +0.018829]; row-equal sensitivity NB-vs-market +0.000542 [−0.000094, +0.001187]. 47/47 verification PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions. Fixed NB spec closed as null vs the closing market price on this panel. LEAD: a fitted-dispersion NB captures NFL count overdispersion far better than Poisson but the bookmaker alt-line ladder already prices it; any revisit needs **fresh Kalshi alt-line asks** with both sides and a main-line anchor (Dec 18–25 chalk_capture has no main line; post-Dec-18 quote_time_log/forward-tracker slices are overlap-blocked). Details: `research/model_continuous/round_537/REPORT.md`.

## 2026-12-26 — Residual quote-log real-ask shadow slice and both-sides dedup lesson (round 539)

- Quote-log (`research/model_continuous/quote_time_log/log/snap_*.parquet`) records **both** YES and NO rows for every contract. A residual cohort built as last pre-tip `(ticker, side)` row mixes both sides of the same contract and forces pooled hit = 0.5 by construction (first run n=537, hit 0.499069; voided). Future quote-log cohorts must keep one canonical side per contract (`side == 'yes'`) or the tracker-selected side before scoring.
- Residual `26DEC25` tickers not in the forward tracker (269 contracts after excluding 741 tracker tickers and 566 round-534 tickers, 8 games) are a selected longshot-YES slice (mean ask 0.327, model mean 0.357, hit 0.167, ROI ceil -0.511) rather than a random shadow panel; shadow fixes do not show an edge on it (FBQ-188/202 and GH-008 slightly worse on the 11 high-confidence legs where the live model was 11/11; FBQ-029 NBA CI crosses 0). Do not treat residual quote-log universes as representative for post-Dec-23 validation; score the tracker's chosen legs on newly settled dates instead.

## 2026-12-26 — Served NFL alt-rung model line-responsiveness audit (round 540)

- The `quote_time_log` NFL spread/total alt-rung `model_p` served by `game_model:v2-games-frozen:nfl:spreads:elo` / `totals:elo` (364 snapshots, 2026-12-03T06:18Z–2026-12-26T17:05Z, 61,304 YES rows) was near line-invariant: median within-ladder slope −0.00363/pt spread vs same-ladder ask −0.01693 and −0.00144/pt total vs ask −0.02364; `model_p` range 0.373–0.537 / 0.417–0.557; 20,722/35,255 spread and 14,268/26,049 total rows off ask by >0.20. On the fresh settled 2026-12-24 PT NFL slice (32 canonical YES legs, 1 game) the old serve lost to the closing ask by +0.174528 Brier and +0.426832 log-loss (Holm p < 1e-6; exposed, 1 game, 2 nested ladders).
- From 2026-12-26T18:38Z (10:38 AM PT) snapshots switch to `game_model:elo-glm-ml+alt_dist-v1` (spread) and `prior-scoring-total+alt_dist-v1` (total) with line-responsive probabilities close to the market slope (270 spread + 1,045 total rows, no settled score yet).
- Lead: add a serve guard asserting monotone alt-rung `model_p` in line and a slope/span floor relative to the same-snapshot market ask slope; treat prior Dec 2026 `model_continuous` NFL spread/total real-ask comparisons from `quote_time_log` before Dec 26 17:05Z (including round 539's 85 NFL legs) as scored against the flat serve.

## 2026-12-26 — Same-player cross-market copula dependence on closing prop marginals (round 541)

- Full-season walk-forward bivariate Gaussian copula anchored at closing main-line no-vig marginals vs the independence product of the same marginals on same-player same-game prop pairs (bookmaker-close proxy, 0 Kalshi asks): copula beat independence in joint 4-cell Brier OOS in all 3 sports — NBA 36,657 rows/872 games ΔBrier −0.003124 [−0.003842, −0.002422] (Holm p 6.3e-17), NHL PTS×SOG 4,221/284 −0.004039 [−0.006180, −0.001861] (Holm p 0.000252), NFL REC×RECYDS 4,506/388 −0.089990 [−0.097191, −0.082428] (Holm p 3.17e-119); latent ρ stable across folds (NBA 0.12–0.29, NHL 0.23–0.26, NFL 0.81–0.83; low-dependence NFL pairs null).
- Interpretation guard: independence of marginal bookmaker probabilities is a strawman baseline, not a joint/SGP quote; the result shows marginals are not jointly coherent under independence (independence understates both-win and both-lose cells for positively dependent same-player pairs) and is NOT an edge over any executable Kalshi or bookmaker joint price.
- Lead: test the frozen copula-implied joint against real Kalshi same-game/same-player combo or multi-leg asks on a prospectively frozen post-Dec-26 cohort, and consider adding a correlation-aware joint probability to parlay paper win-chance with the frozen ρ table before any certification claim.

## 2026-12-26 — Same-game cross-player copula dependence on closing prop marginals (round 542)

- Full-season walk-forward bivariate Gaussian copula anchored at closing main-line no-vig marginals vs the independence product of the same marginals on same-game cross-player same-market prop pairs (two different players, teammate or opponent; bookmaker-close proxy, 0 Kalshi asks): 472,709 exposed test pair-rows — NBA 332,253 pairs/874 games ΔBrier −0.000084 [−0.000109, −0.000059] (Holm p 4.96e-11), NHL 81,887/284 −0.000854 [−0.001260, −0.000445] (Holm p 6.09e-05), NFL 58,569/387 null +0.000022 [−0.000037, +0.000084] (Holm p 0.481). Gains are entirely same-team pairs: NHL teammates' points are positively dependent (training ρ +0.17 to +0.19, stable over 3 folds), NBA teammates weakly negatively dependent (ρ −0.007 to −0.059); opponent pairs in all 3 sports are null.
- Interpretation guard: independence of marginal bookmaker probabilities is a strawman baseline, not a joint/SGP quote; the effect is minuscule, pair-rows are pseudo-replicated within games, and both models leave the same marginal miscalibration unfixed, so this is a joint-dependence fact and NOT an edge over any executable Kalshi or bookmaker joint price.
- Lead: for paper parlay win-chance, use the frozen same-team ρ values only (NHL same-team points ≈ +0.18; weak NBA same-team negative) instead of a blanket same-game haircut; score the copula-implied joint against real Kalshi same-game multi-leg combo asks on a prospectively frozen post-Dec-26 cohort.

## 2026-12-26 — Cross-player cross-market copula dependence on closing prop marginals (round 543)

- Full-season walk-forward bivariate Gaussian copula anchored at closing main-line no-vig marginals vs the independence product of the same marginals on same-game cross-player cross-market prop pairs (two different players, two different markets; bookmaker-close proxy, 0 Kalshi asks): 1,177,740 exposed test pair-rows — NBA 992,483 pairs/873 games ΔBrier −0.000032 [−0.000044, −0.000019] (Holm p 2.46e-06), NHL 79,321/284 null +0.000029 [−0.000006, +0.000068] (Holm p 0.237), NFL 105,936/387 null +0.000008 [−0.000030, +0.000045] (Holm p 0.665). NBA gain is entirely same-team pairs (−0.000068 vs opponent −0.000001); fitted |ρ| ≤ 0.06 everywhere (NBA same-team assists×points +0.03 to +0.04, assists×threes +0.05 to +0.06, points×threes −0.04; opponent pairs, NHL and NFL near zero).
- Interpretation guard: independence of marginal bookmaker probabilities is a strawman baseline, not a joint/SGP quote; the effect is minuscule, pair-rows are pseudo-replicated within games, and both models leave the same marginal miscalibration unfixed, so this is a joint-dependence fact and NOT an edge over any executable Kalshi or bookmaker joint price. The same-game 2×2 is now complete: dependence is material only when the SAME PLAYER appears in both legs (round 541), modest for same-team same-market (round 542), and near zero for cross-player cross-market (this round).
- Lead: any builder correlation correction across two different players/markets can use the frozen NBA same-team ρ table (weak: ±0.01–0.06) or ignore it (opponent pairs, NHL, NFL all ≈ 0); the real pending test remains scoring the copula-implied joint against actual Kalshi same-game/multi-leg combo asks on a prospectively frozen post-Dec-26 cohort once settled legs exist.

## 2026-12-26 — Fresh residual quote-log real-Kalshi slice + served-model line-responsiveness audit (round 544)

- Fresh un-scored residual settled real-Kalshi slice from `quote_time_log` (`game_date_pt >= 2026-12-18`, non-null served `model_p`, 0 overlap with `forward_tracker/log.jsonl` and rounds 534/539/540; all chalk-only settlements): 1,370 canonical YES legs / 91 games / 4 dates (Dec 18/21/22/23, 2026 PT) — NBA props 1,130, NCAAB 153, NHL points 71, NFL 16 (old flat `v2-games-frozen`). Sample `qtl_residual_post_dec18_exposed_2026` (3 looks, closed).
- Registered exposed looks all null: pooled model-minus-ask Brier +0.004031 [−0.002705, +0.012364] (Holm p 0.577; Brier model 0.104981 vs ask 0.100950), pooled log-loss +0.001233 [−0.018323, +0.023507] (Holm p 0.908), NBA props Brier −0.004025 [−0.009439, +0.000279] (n=1,130/38 games, Holm p 0.319). Pooled hit 0.215328 vs mean ask 0.280190, ROI at ask+ceil fee −0.267445. Descriptive NCAAB +0.041774 Brier (n=153/45 games; totals +0.06442), NHL +0.005218 (n=71), one-game old-flat-NFL +0.206825 Brier (n=16/1 game; CI/p undefined).
- Outcome-free audit of 536 recorded `quote_time_log` snapshots (`snap_20261203T0610Z`..`snap_20261227T0040Z`): old NFL `v2-games-frozen` is the only flat serve (spread median model slope −0.00433 vs ask −0.02395, 35,255 rows, model_p 0.3734–0.5366, 58.78% rows off ask >0.20; total −0.00144 vs −0.02383, 26,049 rows, 54.77% off); NCAAB shadow is line-responsive (spread −0.02061 vs ask −0.01875, 174,007 rows; total −0.01903 vs −0.01935, 220,122 rows; ≤1.43% wide ladders span <0.05); new NFL `alt_dist-v1` is line-responsive (spread −0.02046 vs −0.02063, 513 rows; total −0.02334 vs −0.02398, 2,584 rows). Net-lock scan: 0/1,550,745 snapshot-tickers with raw or fee-adjusted yes_ask+no_ask<1.
- Interpretation guard: the residual slice is an exposed non-random chalk-only subset (4 dates, 91 games, 1,130/1,370 NBA props) — diagnostic replication, not OOS and not a tradable edge. 146/146 verification checks PASS; 0 promotions.
- Lead: keep the line-responsiveness serve guard (monotone model_p in line, span floor ≥0.30 on ≥10-point ladder, slope ≥~0.5× ask); score the new `alt_dist-v1` NFL alt-rung model prospectively on the first settled Dec 26+ slice once results settle; do not rescore `qtl_residual_post_dec18_exposed_2026`.

## 2026-12-26 — Scout #396 NBA ML vs 1.5 spread one-point band on settled real-Kalshi quotes (round 545)

- First settled real-Kalshi test of Scout #396 (`quote_time_log` NBA games Dec 3–25, 2026 PT where both teams' KXNBAGAME and KXNBASPREAD line==1.5 rungs existed in the same near-tip snapshot; settled finals from `data/raw/nba_v2/updates/2026-12-26/*.json`): 218 team-sides / 109 games / 17 dates / 436 quoted tickers. Sample `nba_ml_vs_1p5_onepoint_band_qtl_dec3_25_exposed_2026` (3 looks, closed).
- Registered exposed looks all null or negative: 35–65c realized-minus-implied −0.015000 [−0.024569, +0.003308] (1/115 vs implied 2.370%, Holm p 0.081; exact binomial CI [0.0002, 0.0475] contains implied), 45–55c −0.027041 (0/49 vs implied 2.704%, exact binomial CI [0, 0.0725] contains implied; registered bootstrap p 7.72e-202 is a zero-event degeneracy artifact, not significance), execution fee-inclusive profit −0.066348/position [−0.076121, −0.047786] with mean cost 7.50c vs exact upper 95% realized bound 4.75%. Overall realized one-point rate 6/218 = 2.752% [1.02%, 5.89%] vs implied 2.147%; 6/109 games |margin|=1 = 5.50% [2.05%, 11.60%]; 1/218 bound violation (MIL q_win1 −0.010); 0/218 ask<bid. 71/71 verification checks PASS; 0 held-out OOS; 0 promotions.
- Interpretation guard: exposed, non-random 109-game slice with only 6 one-point games and 0–1 realized events in the registered bands; bootstrap CIs there are degenerate. Result is a null/guard-rail: Kalshi's ladder-difference q looks well calibrated in this slice and buying the exact one-point band loses after exact ceil fees. Do not treat ML vs 1.5-rung gaps as a Hidden Lock; do not rescore this cohort; re-open only on a prospectively frozen post-Dec-26 setup with ≥100 settled one-point games.
- Related untested Scout leads: #397 NBA teams after OT (next-game ATS), #398 NFL/NHL discrete-boundary exact masses, #399 NBA halftime 3PT luck (needs live halftime prices), #400 NCAAB KenPom experience (holdout from Dec 27).

## 2026-12-26 — Same-player three-market trivariate copula dependence on closing prop marginals (round 546)

- Full-season walk-forward trivariate Gaussian copula anchored at closing main-line no-vig marginals vs the independence product of the same marginals on same-player three-market prop triples (bookmaker-close proxy, 0 Kalshi asks): 46,390 exposed test triple-rows across four NBA combos and NFL REC/RECYDS/RUSHYDS. All 3 pre-registered looks beat independence on 8-cell joint Brier OOS, same sign in both folds and joint log-loss: NBA PRA 11,957 triples/872 games ΔBrier −0.004452 [−0.005559, −0.003328] (Holm p 5.71e-15; Brier 0.865670 vs 0.870122); NFL REC 1,260/386 ΔBrier −0.037307 [−0.044154, −0.030205] (Holm p 4.30e-26; 0.831466 vs 0.868774); NBA non-PRA pooled PRT+PAT+RAT 33,173/871 ΔBrier −0.023807 [−0.025250, −0.022402] (Holm p 2.17e-232; 0.842141 vs 0.865948), driven by PRT −0.035725 and PAT −0.033031 while RAT is −0.002155. All 10 fitted 3×3 correlation matrices PD without projection; fitted ρ stable across folds (points×threes ≈0.71, receptions×receiving yards ≈0.77–0.78, rebounds/assists/threes ≤0.19).
- Interpretation guard: independence of marginal bookmaker no-vig probabilities is a strawman baseline, not a joint/SGP quote; the effect is mechanical same-player stat dependence (made threes are points; catches accumulate yards), rows repeat within games (clustered by gid), both models leave the same marginal overpricing unfixed, and the seasons were already exposed in rounds 541–543 — a stable joint-dependence fact, NOT an edge over any executable price.
- Lead: if a real Kalshi same-game/same-player 3-leg combo or SGP ask panel becomes available, freeze the 3×3 ρ table and score the copula-implied 8-cell joint (canonical YES side per contract, exact ceil fee, prospective pre-registration); do not rescore `trivariate_copula_same_player_fs_wf_2023_2026` (3 of 3 looks used). Verification 100% PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions; round folder `research/model_continuous/round_546/`.

## 2026-12-26 — Same-player four-market 16-cell quadrivariate copula dependence on closing prop marginals (round 547)

- Full-season walk-forward quadrivariate Gaussian copula anchored at closing main-line no-vig marginals vs the independence product of the same marginals on same-player four-market NBA prop quads (points, rebounds, assists, threes; bookmaker-close proxy, 0 Kalshi asks): 10,896 exposed test quad-rows / 871 games (total 16,370 quads / 1,294 games). All 3 pre-registered looks beat independence, same sign in both folds: 16-cell joint Brier Δ −0.019161 [−0.020428, −0.017817] (Holm p 1.19e-183; 0.912907 vs 0.932067), 16-cell joint log-loss Δ −0.153023 [−0.162065, −0.143234] (Holm p 9.69e-217), all-4-over event Brier Δ −0.001357 [−0.002136, −0.000609] (Holm p 4.42e-4). Both 4×4 R matrices PD without projection (min eig 0.2774/0.2727); ρ stable across folds: points×threes 0.7074/0.7158, points×rebounds 0.2904/0.2517, rebounds×assists 0.1911/0.1789, rebounds×threes 0.1595/0.1296, points×assists 0.1406/0.1215, assists×threes 0.0562/0.0678.
- Interpretation guard: independence of marginal bookmaker no-vig probabilities is a strawman baseline, not a joint/SGP quote; the effect is mechanical same-player stat dependence (made threes are points), quad-rows repeat within games (clustered by gid), both models leave the same 1.5–2.4 pp marginal overpricing unfixed, and the seasons/markets were already exposed in rounds 541–543/546 — a stable joint-dependence fact, NOT an edge over any executable price.
- Lead: any paper parlay/SGP joint for same-player 4-market legs can use the frozen 4×4 ρ table (points×threes ≈0.71 dominant) as a descriptive starting point; the real pending test remains scoring the copula-implied 16-cell joint against actual Kalshi same-game/same-player combo asks on a prospectively frozen post-Dec-26 cohort. Do not rescore `quadrivariate_copula_same_player_nba_fs_wf_2023_2026` (3 of 3 looks used). Verification 151/151 PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions; round folder `research/model_continuous/round_547/`.


## 2026-12-26 — Covariate-conditional same-player copula dependence on closing prop marginals (round 548)

- Full-season walk-forward covariate-conditional Gaussian copula (ρ(z)=tanh(β0+β1·z), z = training-standardized closing anchor-market line) vs constant-ρ copula on the same closing no-vig main-line marginals, on 27,933 exposed bookmaker-close-proxy test rows (0 real Kalshi asks): NBA points×threes 11,470/872 ΔBrier −0.000873 [−0.001402, −0.000326] (Holm p 0.00453; β1 −0.1818/−0.1517; ρ 0.851 at z=−2 → 0.488 at z=+2), NFL receptions×receiving yards 4,506/388 −0.000365 [−0.000663, −0.000070] (Holm p 0.03033), NBA PRA triple 11,957/872 −0.000167 [−0.000350, +0.000020] (Holm p 0.0703, null); 175/175 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is a constant-ρ copula on the same bookmaker marginals, not a joint/SGP quote or executable price; gains are 0.04–0.09 pp Brier and both models leave the same 1.0–2.4 pp marginal overpricing unfixed — a mild dependence-moderation fact, not an edge. Constant-ρ tables from rounds 541–547 remain adequate for paper parlay joint use; optional descriptive refinement is NBA points×threes ρ ≈0.85 at very low lines down to ≈0.50 at very high lines.
- Lead: keep the prospective post-Dec-26 real-Kalshi SGP/combo-ask test as the pending validation; do not rescore `conditional_copula_same_player_fs_wf_2023_2026` (3 of 3 looks used).


## 2026-12-27 — Dec 26, 2026 PT forward-tracker zero-refit shadow validation (round 549)

- Newly settled Dec 26 PT slice from `forward_tracker/log.jsonl` + final ESPN box scores in `data/raw/grading/`: 1,281 dedup legs → 16 DNP/scalar legs excluded → 1,265 settled binary legs / 19 games / 1 date (NBA 972 across 8 games, NHL player points 293 across 11; 0 legs at model_p≥0.95). Exposed real-Kalshi asks, zero refit, sample `shadow_fixes_post_dec26_2026` (3 looks, closed, round 549).
- Registered looks: FBQ-188 pooled 80–99% n=754 ΔBrier +0.000117 [−0.001443, +0.001395] (Holm p 1.000, null); FBQ-029 NBA all n=972 +0.002230 [+0.000759, +0.003669] (Holm p 0.00774, shadow **worse** — third real-ask slice: r532 +0.001724 worse, r539 −0.002141 CI crosses 0, r549 +0.002230 worse); FBQ-029 NHL all n=293 +0.000402 [−0.001882, +0.002327] (null). Pooled hit 0.839526 vs mean ask 0.836403, ROI ceil −0.013075.
- Descriptive: GH-008 conformal gate accepted 0/972 NBA legs (never accepts on this slice — check if the gate is a no-trade rule in p 0.90–0.95); GH-010 NCAAB 0 rows; FBQ-191 kept n=1,132 hit 0.857774 vs ask 0.851060; FBQ-048 single-date tails all won (hit 1.0); FBQ-190 OO n=52 lift 1.030 vs ask product, UU n=84 lift 1.191.
- Lead: retire/flag FBQ-029 NBA as harmful in shadow registry documentation (not production); wait for multi-date pooled Dec 27+ forward-tracker slices before judging any band; do not rescore `shadow_fixes_post_dec26_2026`. 60/60 verification checks PASS; 0 held-out OOS; 0 promotions; round folder `research/model_continuous/round_549/`.

## 2026-12-27 — Dec 26, 2026 PT residual quote-log zero-refit shadow validation (round 550)

- Residual settled Dec 26 PT quote-log slice never scored by round 549 (`round_549/legs_dec26.csv` tickers excluded, YES side only): 901 candidates → 14 DNP/unmatched legs excluded → 887 settled binary legs / 21 games / 1 date (NBA 533 across 8 games: assists 136, points 108, rebounds 122, threes 167; NHL player points 258 across 11 games; NFL game lines 96 across 2 games: spread 54, total 38, moneyline 4). Exposed real-Kalshi asks, zero refit, sample `shadow_fixes_post_dec26_qtl_residual_yes_2026` (3 looks, closed, round 550).
- Registered looks (all null, positive ΔBrier shadow − live model): FBQ-188 pooled 80–99% n=25 +0.000888 [−0.003264, +0.004592] (Holm p 0.735); FBQ-029 NBA all n=533 +0.000838 [−0.000547, +0.002111] (Holm p 0.689); FBQ-029 NHL all n=258 +0.000466 [−0.000615, +0.001402] (Holm p 0.735). Pooled live-model hit 0.394589 vs mean ask 0.389188, ROI ceil −0.028264.
- Descriptive: GH-008 gate accepted 0/533 NBA legs; GH-010 NCAAB 0 rows; FBQ-191 kept 817 hit 0.402693 vs ask 0.390759; FBQ-190 NBA pts+tpm OO n=81 lift 1.418; high-p tail (`model_p`>0.90, n=17) hit 0.941176 vs ask 0.969412.
- New lead (descriptive only, 2 games): the served NFL game-line models — old `v2-games-frozen:nfl:h2h:glm` moneyline and new `elo-glm-ml+alt_dist-v1` spread / `prior-scoring-total+alt_dist-v1` total — were worse calibrated than the Kalshi ask in Brier on the Dec 26 NFL YES-side ladder legs (spread +0.052609 n=54, total +0.035516 n=38, moneyline +0.033582 n=4). Check across multiple settled PT dates before drawing any conclusion; one date / two games cannot separate a real problem from noise.
- Lead: retire/flag FBQ-029 NBA as harmful in shadow registry documentation (not production); do not rescore `shadow_fixes_post_dec26_qtl_residual_yes_2026`; wait for multi-date pooled Dec 27+ forward-tracker slices before judging any band. 55/55 verification checks PASS; settlement rule validated 1,265/1,265; 0 held-out OOS; 0 promotions; round folder `research/model_continuous/round_550/`.

## 2026-12-27 — Dec 25, 2026 PT residual quote-log ESPN-settled shadow validation (round 551)

- Fresh never-scored settled real-Kalshi slice: the `26DEC25` quote-log canonical YES tickers absent from `chalk_capture` settlements (211 candidates → 10 DNP/absent excluded → 201 legs / 8 games / 1 PT date; NBA 148 across 5 games [assists 27, points 42, rebounds 36, threes 43], NFL 53 across 3 games [moneyline 6, spread 32, total 15]); 0 overlap with forward-tracker 741 tickers, round 534/539/544/545 leg sets; settled from completed ESPN finals with the round 550 rule, validated 269/269 against round 539.
- Registered looks (sample `shadow_fixes_post_dec25_qtl_espn_residual_yes_2026`, 3 looks, closed; all exposed, 0 held-out OOS): FBQ-188 pooled 80–99% n=1 ΔBrier −0.066031 (CI undefined, Holm p 1.000); FBQ-029 NBA n=148 ΔBrier +0.002283 [−0.001607, +0.006249] (Holm p 0.777, null/worse sign); FBQ-029 NFL n=53 ΔBrier −0.002351 (CI undefined, 3 clusters, Holm p 1.000). Pooled hit 0.517413 vs mean ask 0.499303, ROI ceil −0.003163 [−0.217403, +0.204098].
- Descriptive: GH-008 gate accepted 1/148 NBA legs; GH-010 0 rows; FBQ-191 mixed; FBQ-048 0 pseudo-tickets; FBQ-190 NBA pts+tpm OO n=21 lift 1.778; old `v2-games-frozen` NFL spread/total serves worse than ask in Brier (spread +0.093089 n=32, total +0.058935 n=15, moneyline −0.004137 n=6) — third settled date confirming the round 540/544/550 flat-serve miscalibration.
- Lead: this Dec 25 residual slice is now exhausted; wait for settled Dec 27+ forward-tracker / quote-log slices and pre-register the new `alt_dist-v1` NFL serve prospective look (one canonical YES side per contract before settlement). Keep FBQ-029 NBA flagged as harmful/worse. Do not rescore `shadow_fixes_post_dec25_qtl_espn_residual_yes_2026`. 61/61 verification checks PASS; 0 promotions; `research/model_continuous/round_551/`.

## 2026-12-27 — Closing no-vig over-bias scalar logit shift walk-forward (round 552)

Full multi-season walk-forward (NBA train 2023-24 → test 2024-25, +2024-25 → test 2025-26; NFL 2023 → 2024, +2024 → 2025; NHL 2023-24 → 2024-25, +2024-25 → 2025-26, +2025-26 → 2026-27 partial) on read-only `research/freebuff_runs/fs_nba_base.parquet`, `fs_nfl_contracts_features.parquet` (modal rows) and `fs_nhl_contracts_features.parquet` (modal rows; bookmaker-close proxy, 0 real Kalshi asks): 70,461 exposed test rows (NBA 49,231/874 games; NFL 11,570/388; NHL 9,660/284). Challenger: training-only scalar logit shift `p_cal = sigmoid(logit(p_raw) + δ_sport)` vs raw closing no-vig probability. Registered looks under `closing_novig_overbias_shift_fs_wf_2023_2027` (3 looks, closed): NBA ΔBrier −0.000234 [−0.000396, −0.000060] (Holm p 0.0211; both folds negative; Δlog-loss −0.000482 [−0.000817, −0.000131]; δ −0.0797/−0.0708; realized over 0.47724 vs mean raw p 0.49296; all 4 markets negative, threes −0.000509 CI below 0); NFL +0.000145 [−0.000003, +0.000297] (Holm p 0.124; fold 1 worse +0.000364 after training δ +0.0430 opposite sign); NHL −0.000369 [−0.000945, +0.000203] (Holm p 0.205; mixed fold signs; δ −0.110/−0.083/−0.103). Only NBA meets the pre-registered paper-only calibration-shape criterion. Descriptive Platt NBA Brier 0.244795. 0 clipped logits, 0 fit failures, 219/219 verification checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions. Lead: test the frozen NBA shift against real Kalshi states/asks on a newly settled Dec 27+ slice; do not apply a pooled per-sport shift on small training windows. `research/model_continuous/round_552/`.


## 2026-12-27 — Fresh never-scored quote-log residual slice: shadow looks + round-552 NBA over-bias shift on real asks (round 553)

- Cohort: fresh never-scored settled residual tickers from quote_time_log (Dec 23, 2026 PT NBA 15 games + Dec 24, 2026 PT NFL 1 game) after excluding forward_tracker log/results and rounds 534/539/540/544/545/549/550/551 tickers (0 overlap): 498 YES candidates → 39 DNP/absent excluded → 459 settled binary legs / 16 games / 2 dates (NBA 443: assists 86, points 118, rebounds 105, threes 134; NFL 16: moneyline 2, spread 11, total 3); 13 had chalk_capture scalar records only; settlement from ESPN finals validated 632/632 (round 544 NBA) and 32/32 (round 540 NFL).
- Registered looks (sample `shadow_and_obshift_post_dec23_qtl_espn_residual_yes_2026`, 3 looks, closed; exposed, 0 held-out OOS): FBQ-188 pooled 80–99% n=2 ΔBrier +0.002712 (CI undefined, Holm p 1.000); FBQ-029 NBA n=443 ΔBrier +0.002039 [−0.000099, +0.004057] (Holm p 0.0984, null/worse); round-552 frozen NBA δ=−0.075 logit shift on served model_p n=443 ΔBrier **+0.004410 [+0.001523, +0.007079]** (Holm p 0.00439, shift significantly WORSE; Brier 0.254591 vs model 0.250182, ask 0.238626). Pooled hit 0.588235 vs mean ask 0.514270, ROI ceil +10.16% [−2.20%, +22.76%] descriptive.
- Lead: do NOT apply the round-552 bookmaker-close NBA over-bias shift to the served NBA prop model (round 552 stays a bookmaker-close calibration fact only); keep FBQ-029 NBA flagged null/worse on real-ask slices; wait for the first newly settled Dec 27+ PT slice to score the new `alt_dist-v1` NFL serve and any neutral prospective served-model look. Do not rescore this cohort. 69/69 verification checks PASS; 0 promotions; `research/model_continuous/round_553/`.

## 2026-12-27 — Fresh never-scored quote-log residual slice: box-settled Dec 18/21/22 2026 PT NBA props (round 554)

- Cohort: quote_time_log valid pre-tip canonical YES tickers on Dec 18/21/22, 2026 PT NBA player props, excluding forward_tracker log/results, chalk settlements and all prior round leg/event files (union 71,464 tickers; 0 overlap): 1,379 candidates → 33 DNP/absent excluded → 1,346 settled binary legs / 25 games / 3 dates (assists 310, points 318, rebounds 350, threes 368). Settled from NBA box scores: `data/raw/nba_v2/box` 1,137 legs (22 games) + `data/raw/nba_box` fallback 209 legs (3 Dec 22 PT games, game IDs 401910169/170/171).
- Registered looks (sample `shadow_and_obshift_post_dec18_qtl_box_residual_yes_2026`, 3 looks, closed; exposed, 0 held-out OOS): FBQ-188 pooled 80–99% n=9 ΔBrier **+0.002152 [+0.001182, +0.003471]** (Holm p 0.001059, shadow worse; all 9 hit); FBQ-029 NBA n=1,346 ΔBrier +0.000317 [−0.000645, +0.001237] (Holm p 0.507, null); round-552 NBA δ=−0.075 shift n=1,346 ΔBrier +0.000973 [−0.000193, +0.002130] (Holm p 0.190, null/worse; assists/threes/p≤0.50 CIs above 0). Pooled hit 0.468053 vs mean ask 0.480468, Brier model 0.223669 vs ask 0.219643, ROI ceil −6.30% [−12.63%, −0.11%] descriptive.
- Settlement-source lead: `nba_v2/box` matched grading 442/442 on overlapping settled tickers; the `nba_box` fallback disagreed with the grading box score on 1 of 443 validation tickers (AJ Dybantsa AST 4/REB 5 vs grading AST 3/REB 6). Prefer grading then `nba_v2/box`, and disclose `nba_box` fallback in any future box-settled residual slice.
- Lead: flag FBQ-188/202 80–99% as harmful in shadow-registry documentation (round 539 n=11 +0.001616; round 554 n=9 +0.002152); keep FBQ-029 NBA flagged null/worse; do not apply the round-552 bookmaker-close NBA over-bias shift to served NBA `model_p`. Remaining Dec 18/21/22 residual non-NBA tickers (NHL 99, NFL 31, NCAAB) unscored. 68/68 verification checks PASS; 0 promotions; `research/model_continuous/round_554/`.

## 2026-12-27 — Fresh never-scored quote-log residual slice: NCAAB + NFL game lines (round 555)

- Cohort: quote_time_log valid pre-tip canonical YES tickers on Dec 18/19/21/22/23, 2026 PT NCAAB + NFL game lines, excluding forward_tracker log/results, chalk settlements and all prior round leg/event files (union 74,732 tickers; 0 overlap): 1,354 candidates → 99 NHL excluded (no player box source on disk for 401892958–60/979–82) → 1,255 settled legs / 202 games / 5 dates (NCAAB 1,131 across 199 games: moneyline 233, spread 333, total 565; NFL 124 across 3 games: moneyline 6, spread 68, total 50). Settlement: `data/cbb/scoreboard_*.json` + `data/raw/nfl_games.csv` season 2026 with explicit Kalshi→ESPN alias tables; validated 270/270 against rounds 540/544/551/553.
- Registered looks (sample `shadow_fixes_post_dec18_qtl_ncaab_nfl_residual_yes_2026`, 3 looks closed; exposed, 0 held-out OOS): first real-ask NCAAB score of GH-010 n=1,131 ΔBrier −0.006078 [−0.011074, −0.001065] (raw p 0.0170, Holm p 0.05112 misses alpha 0.05; shadow Brier 0.221413 vs model 0.227492 vs ask 0.220017; moneyline −0.013669, spread −0.013886, total +0.001653); FBQ-029 NCAAB ΔBrier −0.000803 [−0.002723, +0.001117] (Holm p 0.838, null); FBQ-188 pooled 80–99% n=10 (all NCAAB, 3 games) ΔBrier −0.022282 (CI/raw p undefined, Holm p 1.000).
- Descriptive: pooled hit 0.474104 vs mean ask 0.445745 (model 0.468394; Brier model 0.227134 vs ask 0.213513; ROI ceil +0.020863 [−0.06952, +0.117311]); NFL old `v2-games-frozen` serve vs ask spread +0.056049 n=68, total +0.108048 n=50, moneyline −0.095572 n=6; FBQ-191 NCAAB kept hit 0.489645 ROI −4.92% vs vetoed hit 0.463736 ROI +17.86%; 72/72 verification checks PASS.
- Settlement-source lead: cbb scoreboards + nfl_games.csv settle residual NCAAB/NFL game lines 270/270 against already-settled tickers; adopt as residual fallback (prefer official chalk/results where present).
- Lead: GH-010 NCAAB is directionally positive on moneyline/spread and low-p NCAAB legs but misses Holm and still trails the ask — keep paper-only shadow; do not promote FBQ-188/202 80–99% (conflicting small-sample signs rounds 539/554/555); wait for settled Dec 27+ forward-tracker slice and score the new `alt_dist-v1` NFL serve prospectively; NHL residual 99 legs need an ESPN-id-mapped box source. `research/model_continuous/round_555/`.


## 2026-12-27 — NBA prior blowout-script context factor on closing no-vig prop probabilities (round 556)

- Full-season multi-season walk-forward test of strictly-prior team blowout-script context (`blowout_proxy` = abs prior 20-game team margin differential + 2.5; `blowout_rate_prior` = mean prior 20-game team blowout-game share) added to a closing no-vig main-line logit baseline `y ~ 1 + logit(nv_over) + line` on `fs_nba_base.parquet` (73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). Baseline Brier 0.244839 / LL 0.682634. All 3 looks null or slightly worse: look 1 `blowout_proxy` ΔBrier +0.0000365 [+0.0000034, +0.0000729] (raw p 0.0350, Holm p 0.105; slightly worse; training slopes −0.0205/−0.00084), look 2 `blowout_rate_prior` −0.0000054 [−0.0000232, +0.0000123] (Holm p 0.540), look 3 both +0.0000288 [−0.0000101, +0.0000675] (Holm p 0.304). Descriptive blowout terciles show no under-hit gradient in likely blowouts (high-tercile realized over 0.48029 vs mean raw 0.49272).
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and the two columns were among round 533 GBDT inputs; this is a null calibration fact (coach blowout-rest script does not show up in closing no-vig main-line prop probabilities), not an edge and not a real-Kalshi test.
- Lead: any future blowout/rest test should use actual observed coach rest decisions (4Q minutes/starter rest) and real Kalshi asks on a prospectively frozen post-Dec-27 cohort; do not rescore `nba_blowout_script_prop_fs_wf_2023_2026` (3 of 3 looks used). 67/67 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions; round folder `research/model_continuous/round_556/`.

## Round 557 (2026-12-27 PT) — NBA player workload / return-from-absence context on closing no-vig prop probabilities (null)

- Test: full-season multi-season walk-forward on `fs_nba_base.parquet` left-joined (100% coverage) on `(gid, pid)` to strictly-prior `first_back` (first game back after ≥3 team games missed; 962/73,943 rows) and `min_last7` (prior-7-day minutes sum) from `data/nba_factors/player_features.pkl`, added to a closing no-vig main-line logit baseline `y ~ 1 + logit(nv_over) + line` (73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.244839 / LL 0.682634). All 3 looks null: look 1 `first_back` ΔBrier +0.000000037 [−0.00000090, +0.00000096] (Holm p 1.000; training slopes +0.00041/−0.000087), look 2 `min_last7` +0.0000115 [−0.0000160, +0.0000398] (Holm p 1.000), look 3 both +0.0000122 [−0.0000163, +0.0000400] (Holm p 1.000). Descriptive `first_back=1` test subgroup n=675/166 games hit 0.478519 vs mean raw no-vig 0.492165; `min_last7` terciles no monotone hit gradient.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and `first_back` is a coarse proxy with only 675 test rows; this is a null calibration fact (recent workload / return from absence does not show up in closing no-vig main-line prop probabilities), not an edge and not a real-Kalshi test.
- Lead: any future minutes-restriction / workload test should use a real pregame injury-report or minutes-limit flag (`data/raw/nba_v2/injuries`, `data/raw/nba_injury_pdf`) and real Kalshi asks on a prospectively frozen post-Dec-27 cohort; do not rescore `nba_workload_return_prop_fs_wf_2023_2026` (3 of 3 looks used). 69/69 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions; round folder `research/model_continuous/round_557/`.


## Round 558 (2026-12-27 PT) — NBA three-point shot-luck / volume stability on closing no-vig threes prop probabilities (null)

- Test: full-season multi-season walk-forward on `fs_nba_base.parquet` player_threes main-line rows (17,255) left-joined on `(gid, pid)` to strictly-prior `three_luck` and `three_vol_ratio` from `data/nba_factors/player_features.pkl`; common-support panel 14,161 rows / 1,227 games; added to a closing no-vig main-line logit baseline `y ~ 1 + logit(nv_over) + line` (10,167 exposed bookmaker-close-proxy test rows / 873 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.241686 / LL 0.676286). All 3 looks null or slightly worse: look 1 `three_luck` ΔBrier −0.00000436 [−0.0000340, +0.0000264] (Holm p 1.000; folds opposite; training slopes +0.00249/−0.00914), look 2 `three_vol_ratio` +0.00005967 [−0.0000861, +0.0002041] (Holm p 1.000), look 3 both +0.00006170 [−0.0000778, +0.0002062] (Holm p 1.000; worse in both folds).
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused, the threes common-support filter drops early 2023-24 games (354 of 423), and both factors are heavily shrunk player estimates; this is a null calibration fact, not an edge and not a real-Kalshi test.
- Lead: any future threes shot-luck / volume test should use served model probability against real Kalshi asks on a prospectively frozen post-Dec-27 PT cohort; do not rescore `nba_threes_shotluck_volume_fs_wf_2023_2026` (3 of 3 looks used). 70/70 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions; round folder `research/model_continuous/round_558/`.

## Round 559 (2026-12-27 PT) — NBA opponent defensive-matchup context on closing no-vig prop probabilities (null)

- Test: full-season multi-season walk-forward on `fs_nba_base.parquet` (73,943 rows / 1,297 games) left-joined (100% coverage) on `(gid, pid)` to strictly-prior market-aligned `dvp_posg_match` (opponent as-of allowed stat per minute to the player's position group divided by league average) and `dvp_arch_match` (same by player archetype) from `data/nba_factors/player_features.pkl`; 49,231 test rows / 874 games, folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.244839, LL 0.682634, hit 0.477240 vs mean p 0.474199; 3 registered looks all null: posg −0.00004231 [−0.00008952, +0.00000645] Holm p 0.2699, arch −0.00003927 [−0.00012238, +0.00004514] Holm p 0.7416, both −0.00003877 [−0.00012450, +0.00004478] Holm p 0.7416; 72/72 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and the factors are team-level EWMAs shrunk over ~15 games; this is a null calibration fact, not an edge.
- Lead: any future defensive-matchup test should use a less-shrunk player-level matchup measure (opponent defender assignments/tracking) or real Kalshi asks on a prospectively frozen post-Dec-27 cohort; do not rescore `nba_defense_matchup_fs_wf_2023_2026`.

## Round 560 (2026-12-27 PT) — NBA coaching-rest / rotation-tendency context on closing no-vig prop probabilities (null)

- Test: full-season multi-season walk-forward on `fs_nba_base.parquet` (73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games) left-joined on `(gid, pid)` to strictly-prior `t_pull_when_leading` (team prior Q4-close minus Q4-big-lead starting-five minutes, pseudo-count 8) and `t_bench_share` (prior EWMA halflife 15 of bench minute share) from `data/nba_factors/player_features.pkl`; all 3 looks null (look 1 ΔBrier +0.00000920 [−0.00003444, +0.00005421], Holm p 1.000; look 2 +0.00000631 [−0.00000627, +0.00001923], Holm p 0.9535; look 3 +0.00000341 [−0.00004533, +0.00005200], Holm p 1.000), 84/84 verification checks PASS, 0 real-Kalshi comparisons, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused; both factors are heavily shrunk team-level EWMAs and were part of the research/nba_factors NS1 combined-model screen (0 survivors) — a null calibration fact, not an edge.
- Lead: any future coach-rest / rotation test should use real pregame injury/rotation reports or a less-shrunk per-quarter starter-minutes measure and real Kalshi asks on a prospectively frozen post-Dec-27 PT cohort; do not rescore `nba_coach_rest_rotation_fs_wf_2023_2026`.
- Confidence: high in counts, fit arithmetic and verification; moderate in the slice-specific null claim; low in any general or tradable-edge claim. `research/model_continuous/round_560/`.

## Round 561 (2026-12-27 PT) — NBA officiating-crew / arena-scorekeeper / rebound-channel context on closing no-vig prop probabilities (null)

- Test: full-season multi-season walk-forward on `fs_nba_base.parquet` single-market main-line panels (73,943 rows / 1,297 games total) left-joined on `(gid, pid)` to strictly-prior `reb_channel_ratio`, `arena_ast_index` and `crew_x_fta` from `data/nba_factors/player_features.pkl`; rebounds test 12,719 rows / 872 games, assists 12,048 / 872, points 12,957 / 874; added to a market-aligned closing no-vig main-line logit baseline `y ~ 1 + logit(p_raw) + line` (folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.246614 / 0.244553 / 0.249318); missing factor values imputed to z = 0 (training mean) as pre-registered.
- Result: all 3 registered looks null — look 1 ΔBrier +0.00003499 [−0.00003532, +0.00010837] (raw p 0.3398, Holm p 0.3978), look 2 +0.00008160 [−0.00000846, +0.00016839] (raw p 0.0820, Holm p 0.2459, worse sign), look 3 −0.00001992 [−0.00005251, +0.00001030] (raw p 0.1989, Holm p 0.3978); 0 clipped fits, max |grad| 1.90e-12, 128/128 verification checks PASS.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused; factors are heavily shrunk team/venue as-of estimates from the research/nba_factors NS1 screen (0 survivors) and look 3 imputes 15.2% of training rows — a null calibration fact, not an edge.
- Lead: any future officiating/venue/rebound-channel test should use unshrunk officials'crew data and real Kalshi asks on a prospectively frozen post-Dec-27 PT cohort; do not rescore `nba_officiating_arena_rebchannel_fs_wf_2023_2026`.
- Confidence: high in counts, fit arithmetic and verification; moderate in the slice-specific null claim; low in any general or tradable-edge claim. `research/model_continuous/round_561/`.


## Round 562 (2026-12-27 PT) — NBA size-mismatch / national-TV attention / travel time-zone context on closing no-vig prop probabilities (null)

- Test: full-season multi-season walk-forward on `fs_nba_base.parquet` single-market main-line panels (73,943 rows / 1,297 games total) left-joined on `(gid, pid)` to strictly-prior `height_delta_pos`, `national` and `tz_abs` from `data/nba_factors/player_features.pkl`; rebounds test 12,719 rows / 872 games, points 12,957 / 874 for each of `national` and `tz_abs`; added to a market-aligned closing no-vig main-line logit baseline (`y ~ 1 + logit(p_raw) + line`), folds 2023-24→2024-25 and 2023-24..24-25→2025-26.
- Result: all 3 registered looks null — look 1 ΔBrier +0.00002275 [−0.00002193, +0.00006638] (raw p 0.3258, Holm p 0.3258), look 2 +0.00005419 [−0.00001153, +0.00012027] (raw p 0.1099, Holm p 0.2199, worse sign), look 3 +0.00003066 [+0.00000130, +0.00006257] (raw p 0.0390, Holm p 0.1169, worse sign); 0 clipped fits, max |grad| 1.90e-12, 128/128 verification checks PASS; pre-fit amendment replaced draft `revenge` (prevalence 0.9%) with `national` before any fit.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused; factors are heavily shrunk as-of estimates from the research/nba_factors NS1 screen (0 survivors) and look 1 imputes 1.5–2.9% of training rows — a null calibration fact, not an edge.
- Lead: any future size/national-TV/travel test should use receipt-level measures and real Kalshi asks on a prospectively frozen post-Dec-27 PT cohort; do not rescore `nba_size_national_tz_fs_wf_2023_2026`; `revenge` needs a longer player-history window or lower threshold.
- Confidence: high in counts, fit arithmetic and verification; moderate in the slice-specific null claim; low in any general or tradable-edge claim. `research/model_continuous/round_562/`.


## Round 563 (2026-12-27 PT) — NBA road-trip position / body-clock tip hour / prior-overtime context on closing no-vig prop probabilities (null)

- Test: full-season multi-season walk-forward on `fs_nba_base.parquet` pooled all-4-market main-line panel (73,943 rows / 1,297 games total) left-joined on `(gid, pid)` to strictly-prior `trip_game_no` (road-trip game number; 0 home, 1..k away), `tip_body_hour` (scheduled tip hour in previous-venue time-zone clock) and `prev_ot` (prior team game went to overtime) from `data/nba_factors/player_features.pkl` (100% coverage); test 49,231 exposed bookmaker-close-proxy rows / 874 games; baseline `y ~ 1 + logit(p_raw) + line`, one standardized factor per look; folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.244839, LL 0.682634, hit 0.477240 vs mean p 0.474199.
- Result: all 3 registered looks null — look 1 ΔBrier −0.00000638 [−0.00004801, +0.00003778] (raw p 0.8226, Holm p 1.000), look 2 −0.00000075 [−0.00001738, +0.00001643] (raw p 0.9185, Holm p 1.000), look 3 −0.00000661 [−0.00003388, +0.00001958] (raw p 0.6237, Holm p 1.000); no shape (look 3 same-sign but tiny with CI crossing 0; look 1/2 fold signs opposite); 0 imputed rows, max |grad| 7.39e-10; 123/123 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused; the three factors are pregame schedule facts already in the research/nba_factors NS1 screen (0 survivors) — a null calibration fact, not an edge.
- Lead: any future travel/body-clock/overtime-fatigue test should use receipt-level measures (flight itinerary, sleep/tip logs, per-game OT minutes) and real Kalshi asks on a prospectively frozen post-Dec-27 PT cohort; do not rescore `nba_roadtrip_bodyclock_ot_fs_wf_2023_2026`; `tip_body_hour` and `trip_game_no` remain B-TRAV-01/02 partial/untested against executable asks.
- Confidence: high in counts, fit arithmetic and verification; moderate in the slice-specific null claim; low in any general or tradable-edge claim. `research/model_continuous/round_563/`.


## Round 564 (2026-12-27 PT) — NBA teammate-absence vacated minutes / player age / team bench quality on closing no-vig prop probabilities (null)

- Test: full-season multi-season walk-forward on `fs_nba_base.parquet` pooled all-4-market main-line panel (73,943 rows / 1,297 games total) left-joined on `(gid, pid)` to `vacated_min` (sum of prior-EWMA rotation minutes of absent teammates in this game; CLOSE_KNOWN), `age` (years from bios) and `t_bench_pm48` (team prior EWMA bench plus-minus per 48) from `data/nba_factors/player_features.pkl` (100% coverage); test 49,231 exposed bookmaker-close-proxy rows / 874 games; baseline `y ~ 1 + logit(p_raw) + line`, one standardized factor per look; folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.244839, LL 0.682634, hit 0.477240 vs mean p 0.474199.
- Result: all 3 registered looks null — look 1 ΔBrier −0.00000065 [−0.00000596, +0.00000464] (raw p 0.8206, Holm p 1.000), look 2 −0.00000703 [−0.00003819, +0.00002516] (raw p 0.6767, Holm p 1.000), look 3 −0.00000332 [−0.00003090, +0.00002345] (raw p 0.8136, Holm p 1.000); no shape (look 2/3 same-sign but tiny with CI crossing 0; look 1 fold signs opposite); 0 imputed rows, max |grad| 2.53e-12; 123/123 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused; look 1 is CLOSE_KNOWN (target-game teammate absence, public ~30 min pre-tip, not strictly as-of); all three factors are heavily shrunk estimates already in the research/nba_factors NS1 screen (0 survivors; S14 used vacated_min + t_bench_pm48, the combined model included age) — a null calibration fact, not an edge.
- Lead: any future teammate-absence factor should use a timestamped pregame inactive/injury report before the close (not target-game participation); any future age/bench test should use real Kalshi asks on a prospectively frozen post-Dec-27 PT cohort; do not rescore `nba_vacated_age_benchq_fs_wf_2023_2026`; the remaining untested `player_features.pkl` columns are mostly current-game outcome proxies or already NS1-screened.
- Confidence: high in counts, fit arithmetic and verification; moderate in the slice-specific null claim; low in any general or tradable-edge claim. `research/model_continuous/round_564/`.


## Round 565 (2026-12-27 PT) — closing no-vig probability curvature (quadratic logit term) on NBA main-line prop probabilities (null; new non-linear model class)

- Test: full-season multi-season walk-forward on the NBA closing no-vig main-line panel `fs_nba_base.parquet` (73,943 rows / 1,297 games; read via the round 564 extraction CSV, source sha256 `c19cd1c2…`); baseline logistic MLE `y ~ 1 + logit(p_raw) + line` per fold; challenger adds `q = ((L − mu_train)/sd_train)^2` (L = logit(p_raw), training-only mu/sd, no new data, deterministic in `p_raw`); folds 2023-24→2024-25 and 2023-24..24-25→2025-26; pooled / scoring (points+threes) / non-scoring (rebounds+assists) looks; 49,231 / 24,464 / 24,767 exposed bookmaker-close-proxy test rows across 874 / 874 / 872 games; baseline reproduces rounds 560–564 exactly (Brier 0.244839, LL 0.682634, hit 0.477240 vs mean p 0.474199).
- Result: all 3 registered looks null — look 1 pooled ΔBrier +0.00000040 [−0.00000204, +0.00000306] (raw p 0.7366, Holm p 0.8116), look 2 scoring +0.00000743 [−0.00000948, +0.00002461] (raw p 0.4058, Holm p 0.8116, wrong sign), look 3 non-scoring +0.00005127 [+0.00000239, +0.00010128] (raw p 0.0370, Holm p 0.1109, wrong sign, significantly worse before adjustment); no shape; curvature coefs near zero or fold-sign-flipped (−0.00076/−0.00115; +0.00282/−0.00613; −0.01229/+0.01646); 0 clipped fits, max |grad| 1.35e-12, 118/118 verification checks PASS; descriptive calibration bands show one-sided over-pricing below 0.55 rather than symmetric tail curvature.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; closing main-line probabilities cluster near 0.50 (logit sd 0.246–0.278, only 1,140 test rows outside [0.35, 0.65]) so the quadratic term has little tail power; the apparent over-pricing is a level shift already found by round 552 — a null calibration fact, not an edge.
- Lead: any future tail-calibration/curvature test should use alt-line ladder rows (wide probability support) and real Kalshi asks on a prospectively frozen post-Dec-27 PT cohort; do not rescore `nba_closing_curvature_fs_wf_2023_2026` (3 of 3 looks used); wait for the first freshly settled Dec 27+ slice and score the `alt_dist-v1` NFL serve prospectively.
- Confidence: high in counts, fit arithmetic and verification; moderate in the slice-specific null claim; low in any general or tradable-edge claim. `research/model_continuous/round_565/`.


## Round 566 (2026-12-27 PT) — calibration of NBA closing no-vig alt-line translation probabilities in the 85–95% safe-leg bands (1 of 3 looks shape-met; 0 promotions)

- Test: full-season multi-season walk-forward on the NBA closing no-vig alt-rung panel built from `fs_nba_base.parquet` (source sha256 `c19cd1c2…`; 822,305 complete synthetic alt rungs / 1,297 games; YES k=1..6 `line−k`, NO k=1..8 `line+k`; `p_implied_*` is the panel's Gaussian/Poisson translation of main-line `nv_over` + player prior SD, NOT a bookmaker alt-line quote); folds 2023-24→2024-25 and 2023-24..24-25→2025-26; test 558,876 rungs / 874 games; 3 looks: (1) 2-param logistic recalibration on all rungs, (2) in-band scalar logit shift on YES 85–95% rungs (n=35,473 / 874 games), (3) in-band scalar logit shift on NO 85–95% rungs (n=68,272 / 874 games); compute off-box on Agent37 (batch `7bd382103e9a47a9822aa3898b197f99`, cost $0.00127123).
- Result: look 1 significantly WORSE in Brier ΔBrier +0.00021183 [+0.00016426, +0.00025673] (raw p 0.0009995, Holm p 0.002999; slope 0.74340/0.77737; Δlog-loss −0.001196), look 2 null ΔBrier +0.00001065 [−0.00001575, +0.00003641] (Holm p 0.4078; folds +0.00007465/−0.00005579; raw mean 0.89826 vs hit 0.90830), look 3 meets the pre-registered shape criterion ΔBrier −0.00017984 [−0.00034214, −0.00002477] (raw p 0.01599, Holm p 0.03198; folds −0.00019415/−0.00016485; δ −0.24328/−0.21443; raw mean 0.90271 vs hit 0.88549; row-equal −0.00016854, game-equal −0.00021487; threes +0.00020008); descriptive non-registered quadratic curvature vs fitted Platt ΔBrier −0.00022768 [−0.00025066, −0.00020368], q coefficient −0.56011/−0.56020; 220/220 verification checks PASS; 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions.
- Interpretation guard: comparator is the panel's synthetic main-line-to-alt translation, not a Kalshi ask or even a bookmaker alt quote; the panel is reused and exposed (rounds 533–536, 556–565); rung rows are strongly dependent within games (874 game clusters); the look-3 gain is tiny with mixed per-market and per-cushion signs and is one of three looks; the descriptive curvature term was not pre-registered and its fitted Platt baseline is worse than raw — a small calibration fact, not an edge.
- Lead: test the NO 85–95% optimism (raw synthetic translation over-states realized hit by about 1.7 pp in the test NO 85–95% band) on real Kalshi alt asks in a prospectively frozen cohort; do not adopt global Platt recalibration of the alt translation; do not rescore `nba_alt_rung_highprob_calib_fs_wf_2023_2026` (3 of 3 looks used); respect the Dec 27+ holdout lock (max_date <= 2026-12-26) before scoring any new settled real-Kalshi slice.
- Confidence: high in counts, fit arithmetic and verification; moderate in the slice-specific look-3 shape claim; low in any general or tradable-edge claim. `research/model_continuous/round_566/`.

## 2026-12-27 — Round 567 NBA closing no-vig main-line residual (null): homecoming-after-trip / layoff days / blown-lead tendency
- Tested `home_after_trip_len`, `layoff_log` (log1p-clipped `player_days_since`) and `t_blown_lead` as additive-logit terms on the closing no-vig main-line NBA prop panel (49,231 test rows / 874 games, folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All three null; 0/3 shape-met; 0 promotions; `research/model_continuous/round_567/`.
- Lead for later (do not repeat on this exposed panel): any further calibration-shape test on NBA closing no-vig prop probabilities should run on a fresh never-scored real-Kalshi ask slice, not another exposed main-line proxy look. The 3-look budget for `nba_homecoming_layoff_blownlead_fs_wf_2023_2026` is closed.

## 2026-12-27 — Round 568 NBA closing no-vig main-line hierarchical player×market random-intercept calibration (all 3 looks worse, no promotion)
- Tested a new hierarchical model class — group random intercepts for (player, market) with a Gaussian prior, λ selected on training seasons only by Laplace-approximate log marginal likelihood — added to the pooled `y ~ 1 + logit(nv_over) + line` baseline on the 4-market NBA closing no-vig main-line panel (73,943 rows / 1,297 games; 569 players; 2,186 player×market groups; 49,231 exposed bookmaker-close-proxy test rows / 874 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All 3 registered looks significantly worse: pooled ΔBrier +0.0010890 [+0.0008096, +0.0013831] (raw p 0.0009995 floor, Holm p 0.0029985), scoring +0.0011793 [+0.0007441, +0.0016336], non-scoring +0.0009998 [+0.0006207, +0.0013763]; folds and all 4 markets worse; descriptive player-only grouping also worse (+0.0013061); λ = 10 grid boundary in both folds; 250/250 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the training-only empirical-Bayes λ at the weak-shrinkage boundary suggests the intercepts fit training-season noise, so do not use player random intercepts for live calibration and do not rescore `nba_player_random_intercept_calib_fs_wf_2023_2026` (3 of 3 looks used).
- Lead for later: any test of persistent player-specific market bias should freeze a specific prior/shrinkage or a real pregame injury/role flag and score served model p against real Kalshi asks on a prospectively frozen post-Dec-27 PT cohort; do not add another exposed main-line proxy look.

## 2026-12-27 — Round 569 NBA closing no-vig main-line same-player cross-market closing-probability calibration (all 3 looks slightly worse, no promotion)
- Tested a new model class — market-aligned same-player other-market closing no-vig logits (training-standardized) plus missing-indicator dummies — added to the pooled `y ~ 1 + logit(nv_over) + line` baseline on the 4-market NBA closing no-vig main-line panel (73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All 3 registered looks slightly worse: pooled ΔBrier +0.0001027 [+0.00000036, +0.0002116] (raw p 0.05097, Holm p 0.1529), scoring +0.0000885 [−0.0000601, +0.0002371] (Holm p 0.2099), non-scoring +0.0001168 [−0.0000172, +0.0002542] (Holm p 0.1899); all 4 markets worse; descriptive cross-market-only model also worse (+0.0000943); 236/236 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; cross-market closing probabilities are strongly correlated with the own-market probability (e.g. points×threes), so the added features mostly add noise.
- Lead for later: do not add same-player other-market closing no-vig logits as additive features to main-line closing calibration; do not rescore `nba_crossmarket_sameplayer_calib_fs_wf_2023_2026` (3 of 3 looks used). Any remaining calibration work on this panel should wait for a fresh settled Dec 27+ real-Kalshi slice and test served `model_p` prospectively.

## 2026-12-27 — Round 570 NBA closing no-vig main-line bookmaker vig-structure calibration (all 3 looks null, no promotion)
- Tested new pregame market-structure channels — total bookmaker vig `overround = po + pu`, over-side vig-share deviation `vig_skew = (po − nv_over)/(overround − 1) − nv_over`, and book breadth `nbooks_all` — added to the pooled `y ~ 1 + logit(nv_over) + line` baseline on the 4-market NBA closing no-vig main-line panel (73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All 3 registered looks null: overround ΔBrier +0.00003209 [+0.000000107, +0.00006624] (raw p 0.04798, Holm p 0.14393, worse sign), vig_skew +0.00000707 [−0.00002196, +0.00003646] (Holm p 0.93353), book breadth −0.00000597 [−0.00002218, +0.00000975] (Holm p 0.93353); baseline Brier 0.244839123, LL 0.682634188, hit 0.477240 vs mean p 0.474199; 244/244 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the vig channels are nearly degenerate (overround sd 0.00346; vig_skew deviation sd 0.000652 and partly an aggregation artifact of marginal consensus medians vs median per-book no-vig) — a narrow negative calibration fact, not proof about Kalshi prices.
- Lead for later: do not add overround/vig_skew/nbooks_all as additive main-line closing calibration features; do not rescore `nba_vig_structure_calib_fs_wf_2023_2026` (3 of 3 looks used). The `fs_nba_base` open tape covers only 2.99% moved rows, so a real open-to-close line-movement / cross-book dispersion test should use the 2026-27 `sharp_event_odds.parquet` snapshot tape (open/close, 11 books), and served-model calibration should be scored prospectively against real Kalshi asks on a fresh settled Dec 27+ PT slice.

## 2026-12-27 — Round 571 NBA closing no-vig main-line opponent-side context calibration (all 3 looks null, no promotion)
- Tested opponent-side pregame context channels — opponent vacated rotation minutes `opp_vacated_min` (CLOSE_KNOWN), opponent prior-7-day travel load `opp_travel_miles` (1.355% missing imputed z=0), and opponent road-trip position `opp_trip_game_no` — added to the pooled `y ~ 1 + logit(nv_over) + line` baseline on the 4-market NBA closing no-vig main-line panel (`fs_nba_base.parquet`, 73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All 3 looks null (ΔBrier +0.00000078 / −0.00000040 / −0.00000591, all CIs cross zero, Holm p 1.000; 254/254 verification checks PASS; 0 real-Kalshi comparisons; 0 promotions).
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; all three factors are opponent-side facts already built in the NS1 feature store (`models/nba_situ/features.py`) and screened in the NS1 combined model with 0 survivors; does not prove zero opponent-context signal at any price.
- Lead for later: do not add `opp_vacated_min` / `opp_travel_miles` / `opp_trip_game_no` as additive main-line closing calibration features; do not rescore `nba_opponent_context_calib_fs_wf_2023_2026` (3 of 3 looks used). A genuine cross-book dispersion / open-to-close timing test needs the 2026-27 `sharp_event_odds.parquet` tape plus an event→box-score outcome join; wait for a freshly settled Dec 27+ PT real-Kalshi slice to score frozen `engine/shadow_fixes.py` prospectively.

## 2026-12-27 — Round 572 NBA closing no-vig main-line rotation-tightness calibration (all 3 looks null, no promotion)
- Tested NBA rotation-tightness context channels — own prior top-8 minutes share `t_top8share`, opponent prior top-8 minutes share `ot_top8share`, own prior rotation depth `t_rot10` — added to the pooled `y ~ 1 + logit(nv_over) + line` baseline on the 4-market NBA closing no-vig main-line panel (`fs_nba_base.parquet`, 73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All 3 looks null (ΔBrier +0.00000081 / +0.00000086 / −0.00000018, all CIs cross zero, Holm p 1.000; 254/254 verification checks PASS; 0 real-Kalshi comparisons; 0 promotions). Pre-fit correction: originally registered altitude factors replaced before any fit because `altitude_second_night` / `opp_altitude_second_night` are identically zero on the panel (0/73,943 rows) and `altitude_game` covers only 992 rows / 17 games.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the three factors are team rotation traits already built in the NS1 feature store and related to the null round-560/564 bench-rotation traits.
- Lead for later: do not add `t_top8share` / `ot_top8share` / `t_rot10` as additive main-line closing calibration features; do not rescore `nba_rotation_tightness_calib_fs_wf_2023_2026` (3 of 3 looks used); altitude second-night columns have no variance on this panel. A genuine cross-book dispersion / open-to-close timing test needs the 2026-27 `sharp_event_odds.parquet` tape plus an event→box-score outcome join; wait for a freshly settled Dec 27+ PT real-Kalshi slice to score frozen `engine/shadow_fixes.py` prospectively.

## 2026-12-27 — Round 573 NBA closing no-vig main-line team style-rate calibration (all 3 looks null, no promotion)
- Tested team style-rate channels — own prior offensive-rebound percentage `t_oreb_pct` (mean 0.247754, sd 0.023538), own prior turnovers forced per 100 possessions `t_tov_forced` (mean 13.243194, sd 1.062038), and own prior free throws drawn per 100 possessions `t_fta_drawn` (mean 21.834784, sd 1.693160), all strictly prior as-of EWMAs (half-life 15, pseudo-count 5) from `data/nba_factors/player_features.pkl` with 100% join coverage / 0 missing — added to the pooled `y ~ 1 + logit(nv_over) + line` baseline on the 4-market NBA closing no-vig main-line panel (`fs_nba_base.parquet`, 73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All 3 looks null: look 1 ΔBrier +0.00000186 [−0.00001269, +0.00001552] (raw p 0.84158, Holm p 0.84158), look 2 +0.00001669 [−0.00000975, +0.00004498] (raw p 0.24888, Holm p 0.56372), look 3 −0.00002221 [−0.00005788, +0.00001021] (raw p 0.18791, Holm p 0.56372); baseline Brier 0.244839123, LL 0.682634188, hit 0.477240 vs mean p 0.474199 (exact repro of rounds 560–572); 254/254 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the three factors are public slow-moving team style EWMAs from the NS1 feature store (`models/nba_situ/features.py`) and follow 13 null/worse additive-logit looks on this panel.
- Lead for later: do not add `t_oreb_pct` / `t_tov_forced` / `t_fta_drawn` as additive main-line closing calibration features; do not rescore `nba_team_style_rates_calib_fs_wf_2023_2026` (3 of 3 looks used). A genuine cross-book dispersion / open-to-close timing test needs the 2026-27 `sharp_event_odds.parquet` tape plus an event→box-score outcome join; wait for a freshly settled Dec 27+ PT real-Kalshi slice to score frozen `engine/shadow_fixes.py` and served `model_p` prospectively.

## 2026-12-28 — Round 574 NBA closing no-vig main-line opponent defensive-profile calibration (all 3 looks null, no promotion)
- Tested opponent defensive-profile channels — opponent prior 3PA allowed per 100 possessions `ot_opp3pa_rate` on the player_threes panel, opponent prior defensive rebound percentage `ot_dreb_pct` on the player_rebounds panel, and opponent prior block rate `ot_blk_rate` on the player_points panel — all strictly prior as-of EWMAs from `data/nba_factors/player_features.pkl` (0 missing) added to market-aligned `y ~ 1 + logit(nv_over) + line` baselines on `fs_nba_base.parquet` (73,943 rows / 1,297 games; 11,507 / 12,719 / 12,957 exposed bookmaker-close-proxy test rows; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All 3 looks null: ΔBrier +0.00013659 [−0.00031165, +0.00054450] (Holm p 1.0), −0.00000477 [−0.00004124, +0.00003130] (Holm p 1.0), +0.00003911 [−0.00000444, +0.00008371] (Holm p 0.2549, worse sign); 288/288 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the three factors are public slow-moving opponent team EWMAs from the NS1 feature store (`models/nba_situ/features.py`) and follow 14 null/worse additive-logit looks on this panel.
- Lead for later: do not add `ot_opp3pa_rate` / `ot_dreb_pct` / `ot_blk_rate` as additive main-line closing calibration features; do not rescore `nba_opponent_defense_profile_calib_fs_wf_2023_2026` (3 of 3 looks used). A genuine cross-book dispersion / open-to-close timing test needs the 2026-27 `sharp_event_odds.parquet` tape plus an event→box-score outcome join; wait for a freshly settled Dec 27+ PT real-Kalshi slice to score frozen `engine/shadow_fixes.py` and served `model_p` prospectively.

## 2026-12-28 — Round 575 NBA closing no-vig main-line player skill-profile / split calibration (all 3 looks null, no promotion)
- Tested player-level skill-profile / split channels — prior 3PA share `p_tpa_share` on the player_threes panel (911 threes rows missing, 128 test rows imputed z=0), padded prior free-throw percentage `p_ft_long` on the player_points panel (0 missing), and player-specific back-to-back rebound split `split_b2b_reb` on the player_rebounds panel (6 test rows imputed z=0) — strictly prior from `data/nba_factors/player_features.pkl` added to market-aligned `y ~ 1 + logit(nv_over) + line` baselines on `fs_nba_base.parquet` (73,943 rows / 1,297 games; 11,507 / 12,957 / 12,719 exposed bookmaker-close-proxy test rows; folds 2023-24→2024-25 and 2023-24..24-25→2025-26). All 3 looks null: ΔBrier -0.00000273 [−0.00002864, +0.00002582] (Holm p 0.8746), +0.00014546 [−0.00000460, +0.00029853] (Holm p 0.1739, worse sign), +0.00007312 [−0.00006282, +0.00020731] (Holm p 0.5977, worse sign); 294/294 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; the three factors are public slow-moving player-history summaries from the NS1 feature store (`models/nba_situ/features.py`) and follow 15 null/worse additive-logit looks on this panel.
- Lead for later: do not add `p_tpa_share` / `p_ft_long` / `split_b2b_reb` as additive main-line closing calibration features; do not rescore `nba_player_skill_splits_calib_fs_wf_2023_2026` (3 of 3 looks used). A fresh settled `26DEC27` forward-tracker slice (1,578 finalized lines in `research/forward_tracker/results.jsonl`, mtime 02:08 PT Dec 28) appeared after round 575 PREREG and was not scored this round — score it next under a fresh sample id with frozen `engine/shadow_fixes.py` zero-refit exposed diagnostics.

## 2026-12-28 — Round 576 zero-refit real-ask shadow validation on settled 26DEC27 forward-tracker slice (all 3 looks null after Holm, no promotion)
- Scored frozen `engine/shadow_fixes.py` zero-refit exposed diagnostics on the fresh Dec 27, 2026 PT forward-tracker slice: 7,568 pregame rows → 1,583 dedup legs / 1,578 tickers → 71 void/scalar legs excluded → 1,512 settled binary legs / 1,507 tickers / 19 games / 1 date (NBA 1,349 across 12 games; NHL player_points 163 across 7 games); settlement from `forward_tracker/results.jsonl`, cross-validated 860/860 against ESPN box scores where grading files exist. Sample `shadow_fixes_post_dec27_2026` (3 looks, closed, round 576).
- Registered looks: FBQ-188 pooled 80–99% n=865 ΔBrier −0.000603 [−0.002170, +0.000881] (Holm p 0.880942, null); FBQ-029 NBA n=1,349 ΔBrier +0.001661 [+0.000032, +0.003131] (raw p 0.03411, Holm p 0.102321, worse sign, null after Holm); FBQ-029 NHL n=163 ΔBrier −0.000399 [−0.002271, +0.001508] (Holm p 0.880942, null). Pooled hit 0.822751 vs mean ask 0.828869, ROI ceil −2.4444% [−5.9044%, +0.5633%].
- Interpretation guard: exposed single PT date settled before PREREG; 12 NBA / 7 NHL game clusters; tracker-selected legs; pregame quotes not fills; 26DEC27 repeats FBQ-029 NBA worse direction and FBQ-188/FBQ-029 NHL nulls, not proof of any executable edge.
- Lead for later: keep FBQ-029 NBA flagged harmful/worse; do not rescore `shadow_fixes_post_dec27_2026` (3 of 3 looks used); pool multiple settled dates before judging any band; score newly settled Dec 28+ PT slices and the pending `alt_dist-v1` NFL serve look. 65/65 verification checks PASS; 1,512 exposed real-Kalshi comparisons; 0 held-out OOS; 0 promotions; `research/model_continuous/round_576/`.

## 2026-12-28 — Round 577 first exposed real-ask look at the `alt_dist-v1` NFL total serve (descriptive, no edge claim)
- Tested frozen `engine/shadow_fixes.py` zero-refit on the residual Dec 27, 2026 PT quote-time-log slice (YES-only, 1,123 settled real-Kalshi legs / 23 games / 1 date; 12 NBA / 8 NFL / 3 NHL). FBQ-029 NBA was significantly worse than the live model after Holm (n=686, ΔBrier +0.001087, Holm p 0.00922); FBQ-188 pooled and FBQ-029 NHL were null.
- Descriptive NFL game lines on 8 completed Dec 27 games (first exposed real-ask look at the `alt_dist-v1` NFL total serve): NFL `total` n=152 hit 0.322368 vs mean ask 0.512303 (mean model 0.526945, ROI ceil −39.0168%), NFL `spread` (nfl:spreads:elo) n=199 hit 0.326633 vs ask 0.273166 (ROI ceil +12.7102%, CI wide), NFL `moneyline` n=16 hit 0.5 vs ask 0.504375. Deep alt-ladder YES-only rungs on one low-scoring Sunday, 8 game clusters — not separable from one date's outcomes.
- Lead for later: score the `alt_dist-v1` NFL total serve (and `nfl:spreads:elo`) on multiple settled dates with both sides of the ladder before any judgment; do not treat the Dec 27 total underperformance as systematic overconfidence. Do not rescore `shadow_fixes_post_dec27_qtl_residual_yes_2026` (3 of 3 looks used). Round folder `research/model_continuous/round_577/`.

## 2026-12-28 — Round 578 first cross-book microstructure walk-forward on the fresh 2026-27 NBA props sharp tape (all 3 looks null, 0 promotions)
- Built the first event→box-score outcome join for `research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet` (NBA main prop close/open rows; 85 events / 85 games Dec 15–26, 2026 PT; 4,406 modal main lines → 4,394 settled rows / 85 games after 12 DNP/absent exclusions; all `nba_box` outcomes; 0 ties).
- Registered looks on exposed bookmaker-close proxy (`nba_2026_27_sharp_tape_microstructure_singlewf`, 3 looks closed): look 1 `disp` n=2,723 ΔBrier +0.00011565 [−0.00052250, +0.00071908] (raw p 0.71664, Holm p 1.000); look 2 `nbooks` n=2,844 ΔBrier +0.00009063 [−0.00017029, +0.00036371] (raw p 0.49775, Holm p 1.000); look 3 `prob_drift` n=1,760 ΔBrier +0.00017621 [−0.00055622, +0.00097344] (raw p 0.69465, Holm p 1.000). All null; point estimates slightly worse; 0 shape criteria met; 196/196 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; single exposed 11-date 85-game window with 27–28-game folds; main lines near 50% only; dispersion tiny (median 0.0117).
- Lead for later: do not add `disp` / `nbooks` / `prob_drift` to closing-consensus calibration; do not rescore the sample. For power, join the tape's alternate game-line ladders (223k alternate_spreads + 280k alternate_totals rows across 464 events, Oct–Dec 2026) to final scores as a separate prereg, or extend the tape. Round folder `research/model_continuous/round_578/`.


## 2026-12-28 — Round 579 first outcome-joined alternate game-line ladder walk-forward on the fresh 2026-27 sharp tape (all 3 looks null, 0 promotions)
- Built the first outcome join for the sharp tape's alternate game-line ladders (`alternate_spreads` + `alternate_totals`, NBA 464 / NFL 230 / NHL 607 events, PT dates 2026-09-09..2026-12-26): 131,081 consensus rungs → all 1,301 events matched to final scores (0 unmatched, 0 score conflicts) → 922 pushes dropped → 130,159 settled rows; 2-fold walk-forward pooled test 67,744 rows / 656 events (train ≤Nov 14 → test Nov 15–Dec 4; train ≤Dec 4 → test Dec 5–26).
- Registered looks on exposed bookmaker-close proxy (`sharp_game_ladders_microstructure_singlewf_2026`, 3 looks closed): look 1 tail curvature `logit(p_raw)^2` n=67,744 ΔBrier +0.00000189 [−0.00000342, +0.00000721] (raw p 0.51874, Holm p 1.000); look 2 cross-book dispersion `disp` n=41,454 ΔBrier +0.00000839 [−0.00003350, +0.00005161] (raw p 0.70365, Holm p 1.000); look 3 integer-rung indicator n=67,744 ΔBrier +0.00000909 [−0.00000607, +0.00002381] (raw p 0.23688, Holm p 0.71064). No look meets the shape criterion; 217/217 verification checks PASS; 0 real-Kalshi comparisons; 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; single exposed current-season window; rows heavily clustered in 1,301 events; 38.4% single-book consensus rungs.
- Lead for later: do not add these factors to closing game-line calibration; do not rescore the sample. Next fresh panels on this tape: alternate player-prop rungs (`player_*_alternate`, never joined to outcomes) as a separate prereg; look for newly settled Dec 28+ PT real-Kalshi slices for frozen zero-refit rules and the `alt_dist-v1` NFL total serve.


## 2026-12-28 — Round 580 first outcome-joined alternate player-prop ladder walk-forward on the sharp 2026-27 tape (all 3 looks null, 0 promotions)
- Built the first outcome join for the sharp tape's alternate player-prop rungs (`player_*_alternate`, 9 markets, Over-only close quotes: NBA 85 / NFL 22 / NHL 76 events, PT dates 2026-12-15..2026-12-26): 379,785 raw rows → 371,177 per-book quotes (8,608 duplicate groups collapsed) → 83,256 consensus rungs / 6,935 ladders → all 183 events matched to player outcomes → 1,439 exclusions → 81,817 settled rows; 2-fold walk-forward pooled test 55,871 rows / 121 games (train ≤Dec 18 → test Dec 19–22; train ≤Dec 22 → test Dec 23–26).
- Registered looks on exposed bookmaker-close proxy (`sharp_player_ladders_microstructure_singlewf_2026`, 3 looks closed): look 1 tail curvature `logit(p_raw)^2` n=55,871 ΔBrier −0.00008185 [−0.00033047, +0.00015709] (raw p 0.49875, Holm p 0.49875; descriptive ΔLogLoss −0.0022814 [−0.0030470, −0.0015488] not a pass); look 2 cross-book dispersion `disp` n=47,692 ΔBrier +0.00006912 [−0.00002101, +0.00016072] (raw p 0.14493, Holm p 0.28986); look 3 ladder depth `ladder_len` n=55,871 ΔBrier +0.00008315 [−0.00000925, +0.00017730] (raw p 0.07296, Holm p 0.21889). No look meets the shape criterion; 268/268 verification checks PASS; 0 real-Kalshi comparisons; 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus with one-sided vig-inclusive Over quotes, not a Kalshi ask or executable price; single exposed current-season window; rows heavily clustered in 6,935 ladders and 14.3% single-book consensus rungs.
- Lead for later: do not add these factors to closing player-prop calibration; do not rescore the sample. All three batch14 sharp-tape panels are now outcome-joined and closed (r578 NBA main props, r579 alternate game lines, r580 alternate player props); a powered follow-up needs a longer tape or a new microstructure feature (e.g. same-point open-to-close drift on alternate player ladders) under its own prereg. Look for newly settled Dec 28+ PT real-Kalshi slices for frozen zero-refit rules and the `alt_dist-v1` NFL total serve. Round folder `research/model_continuous/round_580/`.

## 2026-12-28 — Round 581 first outcome-joined NHL main-line player-prop walk-forward on the sharp 2026-27 tape (all 3 looks null, 0 promotions)
- Built the first outcome join for the sharp tape's NHL main-line player props (`player_points`, `player_shots_on_goal`, `player_assists`, `player_goals`; Over/Under two-sided devig; close + open snapshots): 76 events / 9 PT dates 2026-12-15..2026-12-26; 41,775 raw rows → 20,594 book pairs → 4,888 close modal rows → all 76 events matched to `nhl_games.parquet` and `nhl_box_player_games.parquet` → 227 exclusions (`player_absent` 220, `ambiguous_name` 7) → 4,661 settled rows / 76 games; 2-fold walk-forward pooled test 2,923 rows / 45 games (train ≤Dec 18 → test Dec 19–22, 2,120 / 34; train ≤Dec 22 → test Dec 23–26, 803 / 11).
- Registered looks on exposed bookmaker-close proxy (`sharp_nhl_main_props_microstructure_singlewf_2026`, 3 looks closed): look 1 cross-book dispersion `disp` n=2,367 ΔBrier +0.000588 [−0.000143, +0.001276] (raw p 0.10895, Holm p 0.32684); look 2 same-point open-to-close drift `prob_drift` n=741 ΔBrier +0.001506 [−0.000969, +0.004145] (raw p 0.24388, Holm p 0.48776); look 3 tail curvature `logit(p_raw)^2` n=2,923 ΔBrier −0.000035 [−0.000274, +0.000212] (raw p 0.75362, Holm p 0.75362). No look meets the shape criterion; 197/197 verification checks PASS; 0 real-Kalshi comparisons; 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus (two-sided devig main lines), not a Kalshi ask or executable price; single exposed current-season window; 11-game fold 2 and a 741-row drift slice in 2 markets; 17.6% single-book modal rows.
- Lead for later: do not add `disp` / `prob_drift` / `logit(p_raw)^2` as additive calibration terms on the closing NHL main-line player-prop consensus; do not rescore the sample. All four main batch14 sharp-tape panels are now outcome-joined and closed (r578 NBA main props, r579 alternate game lines, r580 alternate player props, r581 NHL main props). Still unscored on the tape: `open` snapshots on alternate game-line ladders (NBA 85 / NFL 22 / NHL 75 events) and NCAAB/NCAAF alternate game-line ladders (371 + 25 events, close only, no outcome join yet). Look for newly settled Dec 28+ PT real-Kalshi slices for frozen zero-refit rules and the `alt_dist-v1` NFL total serve. Round folder `research/model_continuous/round_581/`.

## 2026-12-28 — Round 582 first outcome-joined college alternate game-line ladder walk-forward on the 2026-27 sharp tape (2 null, 1 significantly worse, 0 promotions)
- Built the first outcome join for the sharp tape's college alternate game-line ladders (`alternate_spreads` + `alternate_totals`, `kind=close`: NCAAB 371 events + NCAAF 25 events, PT dates 2026-12-15..2026-12-26): 164,355 raw rows → 82,108 bookmaker pairs → 32,362 consensus rungs → 110 pushes dropped → 32,175 settled rows / 395 events (NCAAB 370/371 matched from `data/cbb/scoreboard_*.json` — 1 unmatched Pennsylvania vs American 2026-12-22; NCAAF 25/25 from `data/raw/cfb/scoreboard/*.json`; 16 NCAAB + 1 NCAAF neutral-site reversed orientation; 34.9% single-book rows).
- Registered looks on exposed bookmaker-close proxy (`sharp_college_game_ladders_microstructure_singlewf_2026`, 3 looks closed): look 1 `logit(p_raw)^2` n=24,860 ΔBrier −0.000126160 [−0.000400730, +0.000148184] (Holm p 0.437781; folds −0.00007565/−0.00017219); look 2 `disp` n=16,139 ΔBrier +0.000692172 [+0.000198141, +0.001213904] (raw p 0.003998, Holm p 0.011994 — significantly WORSE; folds +0.001424379/+0.000001148); look 3 `integer_rung` n=24,860 ΔBrier +0.000035283 [−0.000022474, +0.000089665] (Holm p 0.437781; folds +0.00008235/−0.00000761). 0 of 3 meet the shape criterion; 203/203 verification checks PASS; 65,859 exposed test rows; 0 real-Kalshi comparisons; 0 held-out OOS; 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; single exposed current-season window with outcomes settled before PREREG; 395 events and 95-event fold-1 training; `disp` harm is a negative calibration fact on a small proxy panel, not proof about Kalshi prices.
- Lead for later: do not add `logit(p_raw)^2` / `disp` / `integer_rung` to closing college game-line calibration; do not rescore the sample. Remaining unscored sharp-tape panels: `open` snapshots on alternate game-line ladders (NBA 85 / NFL 22 / NHL 75 events) and NCAAB/NCAAF main player props (no college player box source on disk). Round folder `research/model_continuous/round_582/`.

## 2026-12-28 — Round 583 first outcome-joined OPEN alternate game-line ladder walk-forward on the 2026-27 sharp tape (all 3 looks null, 0 promotions)
- Built the first outcome join for the sharp tape's `open` snapshot alternate game-line ladders (`alternate_spreads` + `alternate_totals`, `kind=open`, NBA 85 / NFL 22 / NHL 75 events; PT dates 2026-12-15..2026-12-26): 91,890 raw rows → 45,877 bookmaker pairs → 17,557 consensus rungs → 116 pushes dropped → 17,441 settled rows / 182 events (outcomes reused from the round 579 event-level join; 0 unmatched, 0 score conflicts; 40.7% single-book rows; closing consensus matched at 16,422 rows).
- Registered looks on exposed bookmaker-open proxy (`sharp_open_game_ladders_microstructure_singlewf_2026`, 3 looks closed): look 1 `logit(p_raw)^2` n=11,472 ΔBrier −0.000287022 [−0.000705019, +0.000151187] (raw p 0.224888, Holm p 0.674663; folds −0.000513388/+0.000000132); look 2 `disp` n=6,979 ΔBrier −0.000113051 [−0.000441888, +0.000210959] (raw p 0.506747, Holm p 1.000; folds −0.000194884/+0.000004317); look 3 `prob_drift` (p_close − p_raw) n=10,943 ΔBrier −0.000787254 [−0.003351482, +0.001908950] (raw p 0.555722, Holm p 1.000; folds +0.000316095/−0.002193038). 0 of 3 meet the shape criterion; 225/225 verification checks PASS; 29,394 exposed test rows; 0 real-Kalshi comparisons; 0 held-out OOS; 0 promotions.
- Interpretation guard: comparator is the sharp opening bookmaker consensus, not a Kalshi ask or executable price; single exposed current-season window with outcomes settled before PREREG; 182 events, 76-event fold-1 training with only 3 NFL events, 40.7% single-book rungs.
- Lead for later: do not add `logit(p_raw)^2` / `disp` / `prob_drift` to opening game-line calibration; do not rescore the sample. Remaining unscored sharp-tape panels: NFL main player props (open+close main lines) and NCAAB/NCAAF main player props (close only, small, no college player box source on disk). Round folder `research/model_continuous/round_583/`.

## 2026-12-28 — Round 585 first outcome-joined college (NCAAB + NCAAF) main-line player-prop walk-forward on the 2026-27 sharp tape (all 3 looks null, 0 promotions)
- Built the first outcome join for the sharp tape's college main-line player props (`player_points`, `player_rebounds`, `player_assists`, `player_pass_yds`, `player_reception_yds`, `player_rush_yds`; `kind=close`, Over/Under two-sided devig): 6,149 raw rows → 3,454 quote groups → 2,695 two-sided pairs → 1,148 close modal rows / 98 events (NCAAB 73, NCAAF 25; PT dates 2026-12-15..2026-12-26) → 98/98 events matched → 68 exclusions (`player_absent` 41, `dnp_or_empty_stats` 27) → 1,080 settled rows / 98 games (NCAAB 713/73 from `data/cbb/player_box_2027.parquet`; NCAAF 367/25 from `data/raw/cfb/summary/*.json`). Folds train ≤Dec 18 → test Dec 19–21 and train ≤Dec 21 → test Dec 22–26; pooled test 803 rows / 66 games.
- Registered looks on exposed bookmaker-close proxy (`sharp_college_main_props_microstructure_singlewf_2026`, 3 looks closed): look 1 `disp` n=409 ΔBrier +0.000909079 [−0.002516257, +0.004355379] (raw p 0.626687, Holm p 1.0); look 2 `logit(p_raw)^2` n=803 ΔBrier +0.000171698 [−0.000382552, +0.000752335] (raw p 0.567716, Holm p 1.0); look 3 `nbooks` n=803 ΔBrier +0.000076528 [−0.000358085, +0.000544707] (raw p 0.768616, Holm p 1.0). All 3 null, point estimates slightly worse, 0 promotions, 226/226 verification checks PASS.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; single exposed current-season window with outcomes settled before PREREG; 98 events, 25 NCAAF events, 47.6% single-book modal rows, `p_raw` pinned near 0.5, and the pre-registered baseline scores worse than naive `p_raw` on test (0.249399 vs 0.247406).
- Lead for later: do not add `disp` / `logit(p_raw)^2` / `nbooks` to college main-line prop calibration; do not rescore the sample. Every batch14 sharp-tape panel is now outcome-joined and closed; a powered follow-up needs a longer tape, a new microstructure feature, or a simpler pre-registered baseline (raw `p_raw` + per-market intercept). Note for future rounds: `data/cbb/player_box_2027.parquet` and `data/raw/cfb/summary/*.json` ARE college player outcomes on disk. Round folder `research/model_continuous/round_585/`.

## 2026-12-28 — Round 586 first outcome-joined NFL anytime-TD close panel walk-forward on the sharp tape (all 3 looks null)
- Built the first outcome join for the 2026-27 sharp bookmaker tape's NFL `player_anytime_td` close rows (4,938 rows → 685 player-event consensus rows / 22 events; 482 week-csv matches + 203 `no_stat_line` scored `y=0`; 685 settled rows, 98 `y=1`).
- 3 pre-registered looks on the exposed one-sided vig-inclusive consensus (sample `sharp_nfl_anytime_td_microstructure_singlewf_2026`, closed): `disp` n=203 ΔBrier −0.0000787 [−0.0003261, +0.0001809] (Holm p 1.0); `logit(p_raw)^2` n=215 +0.0004562 [−0.0036703, +0.0041855] (Holm p 1.0); `nbooks` n=215 +0.0009876 [−0.0028335, +0.0044613] (Holm p 1.0). All null; 155/155 verification checks PASS; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Lead for later: every batch14 sharp-tape market family is now outcome-joined and closed; anytime-TD consensus is one-sided vig-inclusive and tiny (22 events, 7 test games) — do not add these channels; a future anytime-TD calibration test needs vig removal (per-event normalization) and a longer tape. `research/model_continuous/round_586/`.

## 2026-12-28 — Round 587 first pre-registered NFL key-number 3/7 alternate-spread rung walk-forward on the sharp tape (SCH-P06; all 3 looks null)
- Built the first NFL key-number 3/7 outcome-joined alternate-spread panel from the 2026-27 sharp tape (`alternate_spreads`, one close ladder per event; 230 events, PT dates 2026-09-09..2026-12-26): 134,891 tape rows → 20,924 consensus rungs → 230/230 events matched to `data/raw/nfl_games.csv` 2026 → 201 pushes dropped → 20,723 settled rows; folds train ≤Nov 14 → test Nov 15–Dec 4 and train ≤Dec 4 → test ≥Dec 5, pooled test 8,341 rows / 93 events; key-inclusion boundary rows 1,840 (test 744) and exact key-number integer rows 845 (test 336).
- 3 pre-registered looks on exposed bookmaker-close proxy (`sharp_nfl_keynum_altspreads_singlewf_2026`, closed): signed key-number inclusion n=744 ΔBrier +0.000006294 [−0.000015233, +0.000027267] (raw p 0.566717, Holm p 1.0); exact key-number rung n=8,341 ΔBrier −0.000002586 [−0.000031758, +0.000027721] (raw p 0.890555, Holm p 1.0); signed implied key-number mass n=744 ΔBrier +0.000012225 [−0.000027551, +0.000051107] (raw p 0.504748, Holm p 1.0). All 3 null, 0 promotions, 187/187 verification checks PASS.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; single exposed 2026-27 window; only 93 test events, 744 boundary rows / 336 exact-key rows; 22.8% single-book rungs; the pre-registered baseline itself scores worse than naive `p_raw` on test (0.136911 vs 0.133228; 0.174618 vs 0.169804) because fold-1 training hit was 0.462607 vs mean `p_raw` 0.501758.
- Lead for later: do not add key-number inclusion / exact key-rung / implied key-mass terms to closing NFL alternate-spread calibration; do not rescore the sample. SCH-P06 is DONE for this tape (null); a powered follow-up needs a longer multi-season NFL alternate-spread tape or a simpler baseline. Round folder `research/model_continuous/round_587/`.

## 2026-12-28 — Round 588 powered multi-season NFL key-number 3/7 alternate-spread rung walk-forward on the fresh odds_api_historical close_alts source (SCH-P06 follow-up; all 3 looks null)
- Built the first fresh multi-season NFL alternate-spread close-ladder panel from `data/odds_api_historical/event_odds/sport=nfl/kind=close_alts` (801 files, 882,944 tape rows, 8 books, 23 empty 2024-postseason files); excluded the 208 2026-season events (all overlap the closed round-587 panel) and used the fresh 2024–2025 seasons (49,250 consensus rungs / 570 events → 570/570 matched to `nfl_games.csv` → 466 pushes dropped → 48,784 settled rows / 570 events).
- 3 pre-registered looks on exposed bookmaker-close proxy (`oa_hist_nfl_keynum_altspreads_multi_season_wf_2024_2025`, closed): signed key-number inclusion n=2,279 ΔBrier +0.0000294905 [−0.0000302655, +0.0000891103] (raw p 0.349825, Holm p 1.0); exact key-number rung n=25,326 ΔBrier −0.0000051406 [−0.0000260591, +0.0000184287] (raw p 0.655672, Holm p 1.0); consensus-implied key-number mass n=2,278 ΔBrier +0.0000256201 [−0.0000331338, +0.0000862578] (raw p 0.406797, Holm p 1.0); 0 shape-met, 190/190 verification checks PASS, 0 promotions.
- Interpretation guard: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price; SCH-P06 replicates null after round 587's single-season null; exposed 2024–2025 seasons settled before PREREG; 32.4% single-book consensus rungs; fold-1 training is a single 2024 season; same source used by separate freebuff_runs FBQ-782/799 for other questions.
- Lead for later: SCH-P06 is DONE and null on both the 2026-27 sharp tape and the fresh 2024–2025 multi-season source; do not rescore the sample. Untested fresh-source material remains in `data/odds_api_historical`: `alternate_totals` ladders (NBA/NFL/NHL/NCAAB) and multi-season `game_snapshots/` (prefer fresh 2024–2025 outcomes; 2026 overlaps batch14 scored slices).

## 2026-12-28 — Round 589 zero-refit real-ask shadow validation on the fresh 2026-12-28 PT NCAAB quote-time-log residual slice (second real-ask look at GH-010 NCAAB; all 3 looks null, 0 promotions)
- Cohort: fresh never-scored settled 2026-12-28 PT `quote_time_log` NCAAB residual (597 snapshots → 50,552 Dec 28 NCAAB rows → 12,523 eligible pregame pre-tip rows → 523 canonical-YES tickers → 309 in `forward_tracker/log.jsonl` excluded → 214 unscored YES candidates / 20 games → 32 excluded [`no_completed_scoreboard_event`: 3 unfinished games] → 182 settled binary YES legs / 17 games / 1 date; moneyline 18, spread 68, total 96; `y` ones 85, mean 0.467033; model source `ncaab_shadow:cbb_track_travel_v1_2026-11-30`; settlement from `data/cbb/scoreboard_20261228.json` completed events, validated 1,284/1,284 on round 555 + round 544 NCAAB legs; 0 overlap with the 82,853-ticker scored union). Off-box Agent37 (CoS-108): fit + 2 verifies, total cost $0.00064659.
- 3 pre-registered looks (`shadow_fixes_post_dec28_qtl_ncaab_residual_yes_2026`, closed; 2,000-draw game-cluster bootstrap seed 20261291; Holm): `gh010_ncaab_all_dBrier_vs_model` n=182 ΔBrier −0.007886 [−0.021127, +0.004432] (raw p 0.22183, Holm p 0.66550, null; shadow Brier 0.191114 vs model 0.199000 vs ask 0.191407); `fbq029_ncaab_all_dBrier_vs_model` n=182 ΔBrier +0.002461 [−0.002305, +0.006509] (raw p 0.26616, Holm p 0.66550, null); `fbq188_pooled_p080_099_dBrier_vs_model` n=11 / 1 game ΔBrier −0.020281 (CI/raw p undefined, Holm p 1.000). 129/129 verification checks PASS; 182 exposed real-Kalshi comparisons; 0 prospective, 0 held-out OOS, 0 promotions.
- Interpretation guard: exposed single residual PT date settled before PREREG; the slice is the tracker-complement (309 of 523 eligible YES tickers were already in `forward_tracker/log.jsonl`), dominated by alt-line rungs on small-school games; 17 game clusters; high-p band is 11 legs from one game; the served NCAAB shadow model is worse than the Kalshi ask and GH-010 only ties the ask (0.191114 vs 0.191407), so this is calibration toward the market, not an edge. GH-010 is now 0-for-2 on confirmed-winner status (round 555 Holm p 0.0511; round 589 Holm p 0.6655).
- Lead for later: do not promote GH-010/FBQ-029/FBQ-188 from this slice and do not rescore the closed sample; wait for the Dec 28 forward-tracker settlement (1,109 `26DEC28` tickers in `forward_tracker/log.jsonl`; `results.jsonl` still ends `26DEC27`) and score a fresh non-overlapping slice; for GH-010 NCAAB pool more fresh NCAAB dates under one new prereg — if a pooled panel still only ties the ask, close the line as a calibration-only fact.

## 2026-12-28 — Round 590 fresh multi-season NBA/NFL/NHL `alternate_totals` close-ladder walk-forward on `odds_api_historical` (all 3 looks null, 0 promotions)
- Source/cohort: `data/odds_api_historical/event_odds/sport={nba,nfl,nhl}/kind=close_alts/*.parquet` `market=="alternate_totals"`, pt_date in [2024-09-01, 2026-09-01) (2026-27 excluded for overlap): 3,039+801+3,340 files → 2,643+570+2,792 in-window events → 299,536 consensus rungs / 6,005 events (NBA 211,046; NFL 52,220; NHL 36,270; book Over/Under devig, median across books) → matched 2,433+570+2,624 events (NBA 210, NHL 168 unmatched, mostly playoffs) → 3,403 pushes dropped → 277,033 settled rows / 5,627 events / 5,626 games (y ones 137,042, mean 0.494678); folds train <2025-09-01 → test 2025-09-01..12-31 and train <2026-01-01 → test 2026-01-01..08-31; pooled test 141,319 rows / 2,809 games; `disp` subset 100,950 rows.
- Registered looks (`oa_hist_alt_totals_microstructure_multi_season_wf_2024_2026`, 3 looks closed; baseline `y ~ 1 + logit(p_raw) + z_rung + nfl + nhl`, training-only; 2,000-draw event-cluster bootstrap seed 20261295+look; Holm): look 1 `logit_sq` n=141,319 ΔBrier −3.3167e-06 [−1.5670e-05, +8.0208e-06] (raw p 0.57371, Holm p 0.79760; folds +6.32e-06/−1.279e-05); look 2 `disp` n=100,950 ΔBrier −2.2920e-05 [−5.8186e-05, +1.2022e-05] (raw p 0.18591, Holm p 0.55772; folds −4.05e-06/−4.075e-05); look 3 `overround_mean` n=141,319 ΔBrier +1.8461e-05 [−2.2220e-05, +6.0375e-05] (raw p 0.39880, Holm p 0.79760; both folds worse). 0 shape; 0 failed fits, max |grad| 6.906e-12; 271/271 verification checks PASS; 0 real-Kalshi comparisons, 0 promotions; 383,588 exposed bookmaker-close-proxy look-rows; cost $0.00550868.
- Interpretation guard: closing bookmaker consensus on two-sided devigged alternate totals, not a Kalshi ask/executable price; exposed historical seasons settled before PREREG; 210 NBA + 168 NHL events unmatched and NCAAB excluded (no multi-season college scores on disk); 40.9% single-book rows excluded from look 2; source reused by round 588 and separate freebuff_runs; baseline within 0.00026 Brier of naive `p_raw`.
- Lead for later: do not add `logit(p_raw)^2` / `disp` / `overround_mean` as additive calibration terms to closing NBA/NFL/NHL `alternate_totals` consensus; do not rescore the closed sample. Fresh `odds_api_historical` still has untested multi-season `game_snapshots/` and NCAAB `alternate_totals` (needs multi-season college results source). Wait for settled Dec 28+ forward-tracker/QTL slices and score frozen zero-refit rules under a fresh sample id. Round folder `research/model_continuous/round_590/`.

## 2026-12-28 — Round 591 zero-refit real-ask shadow validation on the fresh 2026-12-28 PT NCAAB quote-time-log forward-tracker slice (third real-ask look at GH-010 NCAAB; all 3 looks null, 0 promotions)
- Cohort: fresh never-scored settled 2026-12-28 PT `quote_time_log` NCAAB forward-tracker slice (600 snapshots → 50,552 Dec 28 NCAAB rows → 12,523 eligible pregame pre-tip rows → 523 canonical-YES tickers → 309 in `forward_tracker/log.jsonl` and not in the 80,876-ticker scored union → 309 settled binary YES legs / 19 games / 1 date: moneyline 5, spread 142, total 162; `y` ones 189, mean 0.611650; model source `ncaab_shadow:cbb_track_travel_v1_2026-11-30`; settled from `data/cbb/scoreboard_20261228.json` completed events [mtime 23:00 PT], rule validated 1,466/1,466 [r555 1,131 + r544 153 + r589 182]; 0 ticker overlap with round 589; `forward_tracker/results.jsonl` still ends 26DEC27 with 0 26DEC28 lines).
- 3 pre-registered looks (`shadow_fixes_post_dec28_qtl_ncaab_tracker_yes_2026`, closed; 2,000-draw game-cluster bootstrap seed 20261301; Holm): `gh010_ncaab_all_dBrier_vs_model` n=309 ΔBrier −0.007568 [−0.025273, +0.007644] (raw p 0.365765, Holm p 1.000, null; shadow Brier 0.134594 vs model 0.142162 vs ask 0.130210; ΔLL −0.023534 [−0.100012, +0.032805]); `fbq029_ncaab_all_dBrier_vs_model` n=309 ΔBrier −0.002278 [−0.014490, +0.007823] (raw p 0.686072, Holm p 1.000, null); `fbq188_pooled_p080_099_dBrier_vs_model` n=157 / 19 games ΔBrier −0.006191 [−0.023787, +0.008228] (raw p 0.470408, Holm p 1.000, null). Pooled hit 0.611650 vs mean ask 0.611683, mean model 0.644567, Brier model 0.142162 vs ask 0.130210, ROI ceil −0.023559 [−0.181266, +0.129145]. 131/131 verification checks PASS; 309 exposed real-Kalshi comparisons; 0 prospective, 0 held-out OOS, 0 promotions.
- Interpretation guard: exposed single tracker-complement PT date settled before PREREG; 16 of 19 games shared with round 589; settlement from completed ESPN finals, not the official tracker results (still `26DEC27`); tracker-selected alt-rung legs; served model worse than ask and GH-010 only narrows the gap to the ask (0.134594 vs 0.130210).
- Lead for later: do not rescore the sample; do not apply GH-010 to served NCAAB `model_p` for real tickets; pool fresh NCAAB dates under one new prereg before any GH-010 conclusion (three single-date slices now show the same sign against a weak comparator, none significant; descriptive n-weighted ΔBrier −0.006565 on 1,622 legs); compare the ESPN-derived Dec 28 `y` with the official tracker settlement when it lands and score only genuinely new tickers. Round folder `research/model_continuous/round_591/`.

## 2026-12-29 — Round 592 zero-refit real-ask shadow validation on the fresh 2026-12-28 PT NBA + NHL quote-time-log slice (all 3 looks null, 0 promotions)
- Cohort: fresh never-scored settled 2026-12-28 PT `quote_time_log` NBA + NHL slice (600 snapshots → 62,340 Dec 28 NBA/NHL rows → 39,292 eligible pregame pre-tip rows both sides → 1,156 eligible canonical-YES tickers / 0 in the 81,185-ticker scored union → 2 `unmatched_player` excluded → 1,154 settled binary YES legs / 11 games / 1 date: NBA 806 across 4 games [assists 166, points 201, rebounds 225, threes 214], NHL 348 player points across 7 games; `y` ones 424, mean 0.367418; settled from completed `data/raw/grading/espn_{nba,nhl}_*.json` finals, mapper validated 791/791 against round 550).
- 3 pre-registered looks (`shadow_fixes_post_dec28_qtl_nba_nhl_yes_2026`, closed; 2,000-draw game-cluster bootstrap seed 20261302; Holm): `fbq188_pooled_p080_099_dBrier_vs_model` n=98 / 4 games ΔBrier +0.001723 (CI/raw p undefined: 4 clusters; Holm p 1.000, null); `fbq029_nba_all_dBrier_vs_model` n=806 / 4 games ΔBrier +0.000721 (CI/raw p undefined: 4 clusters; Holm p 1.000, null); `fbq029_nhl_all_dBrier_vs_model` n=348 / 7 games ΔBrier +0.000780 [−0.000157, +0.001392] (raw p 0.055625, Holm p 0.166875, null). All 3 positive (shadow worse than model); 0 promotions.
- Interpretation guard: exposed single PT date settled before PREREG; 11 game clusters (only 4 NBA) so two looks have undefined cluster CI; served models worse than the Kalshi ask on every sport (pooled Brier 0.153342 vs ask 0.149214); mixed tracker membership 709 in / 445 not; settlement from ESPN grading finals, not official tracker results (still `26DEC27`).
- Lead for later: do not promote or rescore; wait for Dec 29+ settled QTL/tracker slices; pool fresh NBA/NHL real-ask dates under one new prereg before any FBQ-029 conclusion; compare ESPN-derived Dec 28 `y` with the official tracker settlement when it lands. Round folder `research/model_continuous/round_592/`.

## 2026-12-29 — Round 593 zero-refit real-ask evaluation on the fresh 2026-12-28 PT NFL quote-time-log residual slice (new `alt_dist-v1` NFL serve; all 3 looks null, 0 promotions)
- Cohort: fresh never-scored settled 2026-12-28 PT `quote_time_log` NFL residual slice (432 NFL-bearing manifest snapshots → 4,512 Dec 28 NFL rows → 3,162 eligible pregame pre-tip rows both sides → 48 eligible canonical-YES tickers → 35 already in `chalk_capture/data/settled.jsonl` excluded → 13 residual YES candidates → 13 settled binary YES legs / 13 tickers / 1 game / 1 date: spread 11 [DET-only ladder lines 4.5–20.5, model `elo-glm-ml+alt_dist-v1`], total 2 [overs 37.5/40.5, model `prior-scoring-total+alt_dist-v1`]; `y` ones 3, mean 0.230769; ask 0.18–0.85, model_p 0.1568–0.8137; 0 in tracker; settled from `data/raw/nfl_games.csv` 2026 row `2026_16_NYG_DET` [NYG 10 at DET 17, total 27], mapper validated 117/117 against rounds 551/553/544/540 with 0 mismatches; union check 0 residual overlap).
- Registered looks (`shadow_fixes_post_dec28_qtl_nfl_yes_2026`, closed; 2,000-draw game-cluster bootstrap seed 20261303; Holm across 3; 1 game cluster so every CI/raw p undefined): `fbq029_nfl_all_dBrier_vs_model` n=13 ΔBrier −0.003747 (shadow Brier 0.204854 vs model 0.208602; ΔLL −0.011875); `fbq188_pooled_p080_099_dBrier_vs_model` n=1 ΔBrier −0.040120 (shadow Brier 0.621991 vs model 0.662111); `nfl_altdist_v1_model_vs_ask_dBrier` n=13 ΔBrier −0.006298 (Brier model 0.208602 vs ask 0.214900; ΔLL −0.025097; mean model 0.471704 vs mean ask 0.457692; mean |model−ask| 0.029836, max 0.072333); all 3 null (Holm p 1.000), 0 promotions; 89/89 verification checks PASS; 13 exposed real-Kalshi comparisons; 0 prospective, 0 held-out OOS, 0 clock snapshots.
- Descriptive: hit 0.230769 vs mean ask 0.457692 (ROI ceil −0.516129); spread n=11 Brier model 0.135657 vs ask 0.131555 (+0.004102); total n=2 model 0.609796 vs ask 0.673300 (−0.063504); FBQ-191 kept 12 hit 0.25 vs vetoed 1 hit 0; FBQ-048 K=5/K=10 0; FBQ-190 0 pairs; GH-010 0 rows; GH-008/FBQ-197 blocked.
- Interpretation guard: exposed single PT date and single game settled before PREREG with the final score visible during metadata checks; 1 game cluster so every CI undefined; residual chalk-capture-complement selection (11 DET-only spread ladders + 2 total overs); n=1 FBQ-188 band; the model-vs-ask Brier gain comes entirely from the 2 losing total legs while spread is slightly worse and realized ROI is −51.6%.
- Lead for later: do not promote or rescore; wait for Dec 29+ settled QTL/tracker slices and score only genuinely new tickers; pool fresh NFL real-ask dates under one new prereg before any conclusion on the new `alt_dist-v1` NFL serve; fresh `odds_api_historical` still has untested multi-season `game_snapshots/` and NCAAB `alternate_totals` (needs multi-season college results source). Round folder `research/model_continuous/round_593/`.

## 2026-12-29 — Round 594 fresh NCAAB `alternate_totals` close-ladder walk-forward on `odds_api_historical` (tail curvature, cross-book dispersion, ladder vig; all 3 looks null, 0 promotions)
- Cohort: `data/odds_api_historical/event_odds/sport=ncaab/kind=close_alts` (2,032 files → 3 files with no alt-totals rows → 2,029 events / 99,832 consensus rungs / 165,467 book pairs / 330,946 raw rows; date range 2024-11-04..2024-12-28, a single partial season Nov–Dec 2024, NOT multi-season as round 590's lead called it) → `data/cbb/games.parquet` season 2025 finals (554 pushes dropped, 2 unfinished events excluded) → **99,246 settled rows / 2,027 events / 2,026 games**, 48,542 ones, mean y 0.489108. Folds: train1 `pt_date<2024-12-01` 62,887 rows/1,228 events → test1 `2024-12-01..12-15` 24,023/498; train2 `<2024-12-16` 86,910/1,726 → test2 `2024-12-16..12-31` 12,336/301; pooled test 36,359 rows / 799 events. Baseline `y ~ 1 + logit(p_raw) + z_rung`; exposed bookmaker-close proxy, zero refit; sample `oa_hist_ncaab_alt_totals_microstructure_wf_novdec2024` (3 looks, closed, round 594).
- Registered looks (2,000-draw game-cluster bootstrap seed 20261304+look; Holm across 3): look 1 `logit_sq` n=36,359/798 games ΔBrier −0.0000189 [−0.0002507, +0.0002053] (raw p 0.8786, Holm p 1.000, null; folds −0.0000371/+0.0000166; slopes −0.0864/−0.0653); look 2 `disp` (nbooks≥2) n=12,258/795 games ΔBrier +0.0000936 [−0.0003822, +0.0005713] (raw p 0.7036, Holm p 1.000, null; folds +0.0000322/+0.0002976); look 3 `overround_mean` n=36,359/798 games ΔBrier +0.0003009 [+0.0000238, +0.0005881] (raw p 0.0340, Holm p 0.1020, null, positive/WORSE sign; folds +0.0003273/+0.0002495; ΔLL +0.001036 [+0.000338, +0.001802], raw p 0.0040). 0 of 3 shape; 0 clipped/failed fits, max |grad| 1.022e-11; 246/246 verification checks PASS; settlement mapper validated 1,482/1,482 covered prior NCAAB legs (r589 165, r591 293, r555 1,024; 0 mismatches; 140 uncovered team-code alias legs disclosed); leakage |corr| max 0.0332.
- Counts: 84,976 exposed bookmaker-close-proxy test rows across the 3 looks; 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions. Cost $0.00211872 Agent37 (scoring $0.00042374 + failed verifier bug run $0.00105936 + passed verify $0.00063562).
- Interpretation guard: comparator is the closing bookmaker consensus on NCAAB alternate totals, not a Kalshi ask or executable price; single partial-season Nov–Dec 2024 window, exposed outcomes settled Dec 2024–Jan 2025 before PREREG; 60.8% single-book rows and look 2 only 12,258 test rows; baseline barely beats naive `p_raw` on looks 1/3 (0.192400 vs 0.193122) and is WORSE on look 2 subset (0.243791 vs 0.243463); look 3 is weakly worse after Holm. No clean fresh settled real-Kalshi per-leg slice existed this round (forward_tracker results end 26DEC27; chalk settled 0 26DEC29 rows; scoreboard_20261229 0 completed; QTL snapshots pre-tip Dec 29; the 32 newly completed r589-excluded NCAAB legs are in r589's legs file and 22 in chalk settled, so not rescored).
- Lead for later: do not add `logit(p_raw)^2` / `disp` / `overround_mean` as additive calibration terms to NCAAB `alternate_totals` closing consensus; do not rescore `oa_hist_ncaab_alt_totals_microstructure_wf_novdec2024` (3 of 3 looks used). Fresh `odds_api_historical` still has untested multi-season `game_snapshots/` (NBA/NFL/NHL 2024-10..2026-12) and main `event_odds` `kind=close`/`open` for NBA/NFL/NHL (2026-12 only); a true multi-season NCAAB alt-totals test needs a longer NCAAB `close_alts` harvest (current one is Nov–Dec 2024 only). Wait for Dec 29+ settled QTL/tracker slices and score only genuinely new tickers; when `forward_tracker/results.jsonl` updates past 26DEC27, compare official Dec 28 settlement with the ESPN/chalk-derived `y`. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED. Round folder `research/model_continuous/round_594/`.
- Status: DONE (queue order step 5 / HARD RULE 2026-12-26 PT option 1/2 fresh-source walk-forward on exposed bookmaker-close-proxy rows only; 0 promotions; 3 of 3 looks used; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED). `research/model_continuous/round_594/`.


## 2026-12-29 — Round 595 fresh multi-season NFL `game_snapshots` closing-moneyline walk-forward (market move, cross-book dispersion, sharp-consensus gap; all 3 looks null, 0 promotions)
- Cohort: `data/odds_api_historical/game_snapshots/sport=nfl` (1,199 files → 2,858,126 rows → 987,050 pregame h2h rows → 827 ≥3-book close events → 807 settled games after 1 duplicate event dropped, 3 ties dropped, 17 unmatched; 2024 285, 2025 284, 2026 238; `y_ones` 431) → pooled test 522 games across folds train 2024→test 2025 and train 2024+2025→test 2026; baseline logistic `y ~ 1 + logit(p_close)`, challenger adds train-standardized factor.
- Registered looks (`oa_hist_nfl_gamesnap_microstructure_wf_2024_2026`, closed; 2,000-draw game-cluster bootstrap seed 20261305+look; Holm across 3): `look1_market_move` n=522 ΔBrier +0.00305869 [−0.00029728, +0.00645177] (raw p 0.07596, Holm p 0.164918, null); `look2_cross_book_dispersion` n=522 ΔBrier +0.00286035 [−0.00006312, +0.00584746] (raw p 0.05497, Holm p 0.164918, null); `look3_sharp_consensus_gap` n=522 ΔBrier +0.00050009 [−0.00107879, +0.00203305] (raw p 0.54773, Holm p 0.547726, null).
- Descriptive: test hit 0.526820 vs mean `p_close` 0.544625; baseline Brier 0.211269 vs naive `p_close` 0.210223 (baseline slightly worse than naive); leakage |corr(factor,y)| 0.01697/0.06211/0.17140; 0 failed fits; 259/259 verification checks PASS.
- Counts: 1,566 exposed bookmaker-close-proxy test rows; 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions. Cost $0.00360183 Agent37.
- Interpretation guard: comparator is closing bookmaker consensus on NFL moneyline, not a Kalshi ask; exposed historical seasons plus 238 2026 games settled the day before PREREG; small moneyline-only 522-game test; `PREREG_CORRECTION.md` documents the one-row-per-game dedupe (2024_09_IND_MIN) after a join assertion.
- Lead for later: do not promote; do not rescore; NFL `game_snapshots` spreads/totals, NBA/NHL/NCAAB `game_snapshots`, and 2026-12 `event_odds` `kind=close`/`open` remain untested; wait for Dec 29+ settled QTL/tracker slices and only genuinely new tickers. Round folder `research/model_continuous/round_595/`.

## 2026-12-29 — Round 597 fresh NCAAB `game_snapshots` closing-spread walk-forward (market move, cross-book dispersion, sharp-consensus gap; all 3 looks null, 0 promotions)
- Cohort: `data/odds_api_historical/game_snapshots/sport=ncaab` (2,557 files → 8,780,060 tape rows → 3,097,204 spreads rows → 2,681,736 pregame spread rows / 6,182 events / 27 books → 1,340,776 book-snapshot rows → 6,157 events with a ≥3-book modal-line close [6,145 with ≥2 qualifying snapshots] → 6,143 matched to `data/cbb/games.parquet` → 7 duplicate-`match_gid` events dropped → 84 exact pushes dropped → 6,052 settled panel games: 2024-25 5,671, 2026-27 381; `y_ones` 3,012, mean 0.497687; PT dates 2024-11-04..2026-12-23; folds train pt<2025-01-01 (2,124) → test 2025 Jan–Jul (3,547) and train pt<2026-08-01 (5,671) → test Dec 2026 (381); baseline logistic `y ~ 1 + logit(p_close)`, challenger adds train-standardized factor.
- Registered looks (`oa_hist_ncaab_gamesnap_spreads_wf_2025_2027`, closed; 2,000-draw game-cluster bootstrap seed 20261307+look; Holm across 3): `look1_market_move` n=3,926 ΔBrier +0.000975 [+0.000306, +0.001651] (raw p 0.008996, Holm p 0.026987, challenger significantly WORSE; ΔLL +0.001973 [+0.000604, +0.003436]; folds +0.001078/+0.000014); `look2_cross_book_dispersion` n=3,928 ΔBrier +0.000110 [−0.000077, +0.000317] (raw p 0.293853, Holm p 0.587706; folds +0.000123/−0.000005); `look3_sharp_consensus_gap` n=2,409 ΔBrier −0.000088 [−0.000403, +0.000236] (raw p 0.604698, Holm p 0.604698; folds −0.000074/−0.000244). 0 shape criteria met, 0 promotions.
- Descriptive: baseline Brier 0.250044/0.250063/0.250830 vs naive `p_close` 0.250061/0.250060/0.249967; hit 0.495670/0.495418/0.492320 vs mean `p_close` ~0.5002; leakage |corr(factor,y)| 0.000196/0.004187/0.017863; 0 failed fits, max |grad| 9.65e-13; settlement mapper validated 1,504/1,504 covered prior NCAAB legs with 0 mismatches (r589 165/182, r591 293/309, r596 22/27 with 13 blank stored `stat_value`, r555 1,024/1,131; 145 uncovered team codes counted); 307/307 verification checks PASS; run 1 failed at validation (13 false stat_value mismatches) per `PREREG_CORRECTION.md`, run 2 succeeded.
- Counts: 10,263 exposed bookmaker-close-proxy test rows; 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions. Cost $0.00190685 (run 2) + $0.00042374 (verify) Agent37.
- Interpretation guard: comparator is closing bookmaker consensus on NCAAB spread, not a Kalshi ask; all outcomes settled before PREREG; spread-cover `p_close` sits at ~0.500 so baseline is a near-constant coin flip; the only significant look is harm; fold 2 has 381 games; 9 unmatched events include 3 2025-04-07 Final Four games; same three factors were null on rounds 594/595.
- Lead for later: do not promote; do not rescore; do not add `move_abs` / `disp_close` / `sharp_gap` to a closing spread-cover calibration on NCAAB; remaining unscored fresh `game_snapshots` panels: `sport=nba` (3,486 files), `sport=nhl` (3,607 files), `sport=ncaaf` (72 files); wait for Dec 29+ settled QTL/tracker slices. Round folder `research/model_continuous/round_597/`.

## 2026-12-29 — Round 598 fresh NHL `game_snapshots` closing-moneyline walk-forward (market-structure factors: close depth, close staleness, intrasample range; all 3 looks null, look 1 harm, 0 promotions)
- Cohort: `data/odds_api_historical/game_snapshots/sport=nhl` (3,607 files → 5,863,125 rows → 2,399,274 pregame h2h rows → 1,014,495 book-snapshot rows → 3,417 events with ≥3-book close [all with ≥2 qualifying snapshots and non-missing p_range; 40 books] → 3,235 matched to `research/runpod_gpu/batch14_build/data/nhl_games.parquet` → 0 duplicate-event drops → 206 exact ties dropped [all from `fs_nhl_playersum`] → 3,029 settled panel games: 2024 1,235, 2025 1,193, 2026 601; y ones 1,641, mean 0.541763; baseline Brier 0.239702 vs naive p_close 0.238559, hit 0.526198 vs mean p_close 0.535149).
- Registered looks (`oa_hist_nhl_gamesnap_structure_wf_2025_2027`, closed; 2,000-draw game-cluster bootstrap seed 20261307+look; Holm across 3): `look1_close_depth` n=1,794 ΔBrier +0.007689 [+0.004808, +0.010466] (raw p 0.0009995, Holm p 0.002999, significantly WORSE; confounded by season-level book-coverage shift 23.49 → 32.27/31.09); `look2_close_staleness` n=1,794 ΔBrier +0.00000061 [−0.00001027, +0.00001124] (Holm p 1.000; quote age near-constant median 0.073 h); `look3_intrasample_range` n=1,794 ΔBrier −0.0000630 [−0.0003270, +0.0002088] (Holm p 1.000; folds disagree −0.0001320/+0.0000740). 0 shape criteria met, 0 promotions.
- Counts: 5,382 exposed bookmaker-close-proxy test rows; 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions; 289/289 verification checks PASS (1e-6 numeric tolerance due to float32 odds extraction).
- Lead for later: do not promote or rescore; do not add depth/staleness/range to a closing NHL moneyline calibration on this panel; remaining unscored fresh `game_snapshots` panels: `sport=nba` (3,486 files), `sport=ncaaf` (72 files); check for season-level covariate shifts before using coverage-derived factors; wait for Dec 29+ settled QTL/tracker slices. Round folder `research/model_continuous/round_598/`.


## 2026-12-29 — Round 599 fresh multi-season NBA `game_snapshots` closing-moneyline walk-forward (consensus-path factors: signed move, book-count change, dispersion change; all 3 looks null, 0 promotions)
- Cohort: `data/odds_api_historical/game_snapshots/sport=nba` (3,486 files → 4,699,192 rows → 1,499,694 pregame h2h rows → 749,285 book-snapshot rows → 3,135 ≥3-book close events [3,105 with ≥2 qualifying snapshots] → 2,913 matched → 5 duplicate-`match_gid` events dropped → 0 ties → 2,908 settled games: 2024 1,220, 2025 1,212, 2026 476; y ones 1,574, mean 0.541265) → 23 single-snapshot events missing path factors (2,885 factor rows) → pooled test 1,673 rows/games per look across folds train 2024→test 2025 and train 2024+2025→test 2026; baseline logistic `y ~ 1 + logit(p_close)`, challenger adds train-standardized factor.
- Registered looks (`oa_hist_nba_gamesnap_path_wf_2024_2026`, closed; 2,000-draw game-cluster bootstrap seed 20261307+look; Holm across 3): `look1_move_signed` n=1,673 ΔBrier −0.000211 [−0.000755, +0.000349] (raw p 0.43578, Holm p 0.52574, null; folds −0.000417/+0.000322); `look2_nbooks_delta` n=1,673 ΔBrier +0.000140 [−0.000114, +0.000387] (raw p 0.26287, Holm p 0.52574, null; folds +0.0000465/+0.0003826); `look3_disp_change` n=1,673 ΔBrier +0.000139 [−0.0000464, +0.000320] (raw p 0.14293, Holm p 0.42879, null; folds +0.000218/−0.0000666). 0 shape criteria met, 0 promotions.
- Descriptive/quality: baseline Brier 0.198686 vs naive `p_close` 0.198730; hit 0.538553 vs mean `p_close` 0.545538; leakage |corr(factor,y)| 0.181151/0.003124/0.041920; 0 failed fits max |grad| 3.178e-14; 306/306 verification checks PASS; 5,019 exposed bookmaker-close-proxy test rows; 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions. Cost ≈ $0.003602 Agent37.
- Interpretation guard: comparator is closing bookmaker consensus on NBA moneyline, not a Kalshi ask; all outcomes settled before PREREG; season-level book-coverage shift persists (nbooks_close mean 24.64 in 2024 vs 32.09/32.98 in 2025/2026; nbooks_delta 15.92/17.54/12.06); 23 single-snapshot drops; 5 duplicate-`match_gid` drops; small effects, low power.
- Lead for later: do not promote or rescore; do not add `move_signed`/`nbooks_delta`/`disp_change` to a closing NBA moneyline calibration on this panel; remaining unscored fresh `game_snapshots` panel: `sport=ncaaf` (72 files); check for season-level covariate shifts before using coverage-derived factors; wait for Dec 29+ settled QTL/tracker slices and score only genuinely new tickers. Round folder `research/model_continuous/round_599/`.

## 2026-12-29 — Round 600 fresh NCAAB `game_snapshots` closing-moneyline walk-forward (closing overround, market move, cross-book dispersion; all 3 looks null, 0 promotions)
- Cohort: `data/odds_api_historical/game_snapshots/sport=ncaab` moneyline (`h2h`) market (2,557 files → 2,232,730 pregame h2h rows → 6,063 ≥3-book close events → 6,045 settled after join/dedupe, 6,051 matched, 162 reversed orientation aligned, 6 duplicate-`match_gid` dropped, 0 ties; 2024-25 5,663 + Dec 2026 382; `y` ones 3,876). Sample `oa_hist_ncaab_gamesnap_moneyline_wf_2025_2027` (3 looks, closed).
- Registered looks (2,000-draw game-cluster bootstrap seed 20261311+look; Holm across 3): `look1_close_overround` n=3,978 ΔBrier +0.00019473 [−0.00004378, +0.00041945] (raw p 0.08896, Holm p 0.17791, null); `look2_market_move_abs` n=3,974 ΔBrier +0.00004686 [−0.00004138, +0.00013308] (raw p 0.28586, Holm p 0.28586, null; round 597's spreads harm did not replicate); `look3_cross_book_dispersion` n=3,978 ΔBrier +0.00018543 [−0.00000442, +0.00037688] (raw p 0.05797, Holm p 0.17391, null). 0 shape criteria met, 0 promotions.
- Descriptive/quality: baseline Brier 0.179371184 vs naive `p_close` 0.180043281; hit 0.614882 vs mean `p_close` 0.606406; leakage |corr(factor,y)| 0.071355/0.044817/0.046756; 0 failed fits max |grad| 1.334e-13; settlement mapper validated 1,504/1,504 covered prior NCAAB legs with 0 mismatches; 308/308 verification checks PASS; 11,930 exposed bookmaker-close-proxy test rows; 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.
- Interpretation guard: comparator is closing bookmaker consensus on NCAAB moneyline, not a Kalshi ask; all outcomes settled before PREREG; all three challengers slightly worse with tiny effects; fold 2 only 382 Dec-2026 games; season shift in mean `p_close` (0.6242 vs 0.7197); same microstructure family null or worse on rounds 590/594/595/597/598/599.
- Lead for later: do not promote or rescore; do not add `overround_close`/`move_abs`/`disp_close` to a closing NCAAB moneyline calibration; remaining unscored fresh `game_snapshots` markets: `sport=ncaaf` (72 files), `sport=nfl` spreads/totals, `sport=ncaab` totals; orientation-align scores to the market's home team when team-name matching can swap home/away (162/6,051 here).

## 2026-12-29 — Round 601 lead: NCAAB `game_snapshots` totals microstructure (null)
- Fresh never-scored `odds_api_historical/game_snapshots/sport=ncaab` closing-total panel (6,094 settled games: 2024-25 5,713 + Dec 2026 381; bookmaker-close proxy, not Kalshi): all 3 looks null — `overround_close` ΔBrier +0.00040167 [−0.00007199, +0.00090105] (Holm p 0.33), `move_abs` +0.00002611 (Holm p 1.00), `disp_close` −0.00000738 (Holm p 1.00); 0 shape criteria, 0 promotions. Do not rescore this sample; do not add these factors as additive terms to a closing NCAAB total consensus. Remaining unscored fresh `game_snapshots` panels: `sport=nfl` spreads/totals, `sport=ncaaf` (72 files, small). See `research/model_continuous/round_601/REPORT.md`.

## 2026-12-29 — Round 603 lead: 2026-12-29 PT NCAAB real-ask shadow slice (GH-010 NCAAB confirmed vs model, still worse than ask; 0 promotions)
- Fresh never-scored settled 2026-12-29 PT NCAAB quote-time-log slice (1,707 settled binary YES legs / 53 games / 1 date; tracker 1,074 + residual 633; real Kalshi asks): `look1 gh010_ncaab_all_dBrier_vs_model` n=1,707 ΔBrier −0.014119 [−0.022075, −0.006882] (Holm p 0.000857, confirmed winner vs the live served model; shadow Brier 0.155473 vs model 0.169592 vs ask 0.141309), `look2 fbq029` null (Holm p 0.376704), `look3 fbq188 pooled p0.80–0.99` n=471 −0.010128 [−0.021424, −0.000141] misses Holm (0.12914); pooled model is +0.028283 Brier worse than the ask, ROI ceil −0.05665; 0 promotions. Do not promote or rescore `shadow_fixes_post_dec29_qtl_ncaab_yes_2026`; a promotion-grade GH-010 test needs a pre-registered held-out/multi-date real-ask cohort where GH-010 beats the ask, not just the weak model. See `research/model_continuous/round_603/REPORT.md`.

## 2026-12-29 — Round 602 lead: NFL `game_snapshots` spreads microstructure (null)
- Fresh never-scored `odds_api_historical/game_snapshots/sport=nfl` closing-spread panel (794 settled games: 2024 279 + 2025 285 + 2026 230; bookmaker-close proxy, not Kalshi): all 3 looks null — `move_abs` ΔBrier +0.00075215 [−0.00004204, +0.00155255] (Holm p 0.20), `disp_close` −0.00030946 [−0.00123554, +0.00054333] (Holm p 0.93), `sharp_gap` −0.00108653 [−0.00511805, +0.00272739] (Holm p 0.93), 0 shape criteria met, 0 promotions. Do not add these additive terms to a closing NFL spread consensus. Remaining unscored fresh `game_snapshots` markets: `sport=nfl` totals, `sport=nba` spreads/totals, `sport=nhl` spreads/totals, `sport=ncaaf` (small).

## 2026-12-29 — Round 604 lead: 2026-12-29 PT NBA+NHL real-ask shadow slice (all 3 null, 0 promotions)
- Fresh never-scored settled 2026-12-29 PT NBA+NHL quote-time-log slice (1,322 settled binary YES legs / 1,322 tickers / 12 games [5 NBA, 7 NHL] / 1 date; tracker 777 + residual 545; real Kalshi asks): `look1 fbq188_pooled_p080_099_dBrier_vs_model` n=119 ΔBrier −0.001537 [−0.004903, +0.001182] (raw p 0.307498, Holm p 0.907002; shadow Brier 0.103909 vs model 0.105445 vs ask 0.098669), `look2 fbq029_nba_all_dBrier_vs_model` n=1,016 ΔBrier +0.000434 [−0.000521, +0.001104] (Holm p 0.907002, slightly worse), `look3 fbq029_nhl_all_dBrier_vs_model` n=306 ΔBrier +0.000025 [−0.001020, +0.001168] (Holm p 0.965182); pooled model is +0.006197 Brier worse than the Kalshi ask, ROI ceil −0.074667 [−0.166736, +0.017306]; 0 promotions. Do not promote or rescore `shadow_fixes_post_dec29_qtl_nba_nhl_yes_2026`; a promotion-grade shadow test needs a pre-registered held-out/multi-date real-ask cohort where the shadow beats the ask, not just the weak model. See `research/model_continuous/round_604/REPORT.md`.


## 2026-12-30 — Round 605 NBA game_snapshots spreads walk-forward (all 3 looks null, 0 promotions)
- Fresh never-scored multi-season NBA `game_snapshots` closing-spread panel (3,486 files → 4,699,192 rows → 1,114,778 pregame spreads rows → 556,950 book-pair rows → 3,134 events with a ≥3-book modal spread close → 2,913 matched pre-dedupe → 5 duplicate-`gid` dropped → 32 exact pushes dropped → 2,876 settled games: 2024 1,202 / 2025 1,202 / 2026 472; y ones 1,442, mean 0.501391; baseline Brier 0.250344480 vs naive `p_close` 0.249945026).
- Registered looks on exposed bookmaker-close proxy (`oa_hist_nba_gamesnap_spreads_wf_2024_2026`, 3 looks closed): `look1_abs_line_close` n=1,674 ΔBrier +0.00008335 [−0.00075711, +0.00087497] (Holm p 0.9115); `look2_line_dispersion` n=1,674 ΔBrier +0.00050258 [−0.00042775, +0.00147691] (Holm p 0.9115); `look3_whole_line` n=1,674 ΔBrier +0.00027292 [−0.00026714, +0.00085949] (Holm p 0.9115). All null, 0 shape, 0 promotions; 264/264 verification checks PASS.
- Interpretation guard: comparator is closing bookmaker consensus on the NBA spread, not a Kalshi ask or executable price; all outcomes settled before PREREG; `p_close` is a near-constant coin flip (median 0.5, sd 0.00362); same microstructure family null on rounds 594/595/597/598/599/600/601/602.
- Lead for later: do not add `abs_line_close` / `line_disp_close` / `line_is_whole_close` to a closing NBA spread consensus; do not rescore the sample. Remaining unscored fresh `game_snapshots` panels: `sport=nfl` totals, `sport=nba` totals, `sport=nhl` spreads/totals, `sport=ncaaf` (small) — but after nine consecutive microstructure nulls prefer a different question. Round folder `research/model_continuous/round_605/`.


## 2026-12-30 — Round 606 lead: 2026-12-29 PT NCAAB forward-tracker-log-only game-line slice (all 3 shadow looks null, 0 promotions)
- Fresh never-scored settled 2026-12-29 PT NCAAB tracker-log-only slice (122 legs / 122 tickers / 16 games / 1 date; side yes 80 / no 42; total 78 / spread 41 / moneyline 3; real Kalshi asks 0.38–0.99; model_p 0.701–0.9993; y mean 0.877049): `look1 gh010_ncaab_all_dBrier_vs_model` n=122 ΔBrier +0.002040 [−0.019094, +0.018388] (Holm p 0.849887; ΔLL −0.026886), `look2 fbq029_ncaab_all_dBrier_vs_model` n=122 +0.006656 [−0.004769, +0.016582] (Holm p 0.726077), `look3 fbq188_pooled_p080_099_dBrier_vs_model` n=80 +0.004235 [−0.008009, +0.011851] (Holm p 0.849887); 0 winners; 141/141 verification checks PASS.
- Interpretation guard: exposed single-date 16-game selection subset of forward-tracker-log-only tickers (absent from QTL candidate files; 78 chalk-settled-overlap tickers excluded at the 06:22:31 PT freeze); all outcomes settled before PREREG; shadow rules worsen Brier vs the weak served model while GH-010 helps log-loss only; pooled descriptive hit 0.877049 vs mean ask 0.801885 with ROI ceil +0.073650 CI crossing zero; a null calibration fact, not an edge.
- Lead for later: do not promote or rescore; 46 newly settled r603-excluded NCAAB tickers and r604's remaining Dec 29 NBA game 401910219 (grading file now exists) are separate fresh-sample leads, not this sample; track forward-tracker-log-only tickers as a distinct selection subset on future dates.

## 2026-12-30 — Round 607 lead: 2026-12-29 PT leftover-settled real-Kalshi slice (NBA 401910219 + NCAAB SDSUUCLA/AFAUTAH; all 3 shadow looks null, 0 promotions)
- Fresh never-scored settled 2026-12-29 PT residual slice (186 NBA HOU@LAL player-prop tickers + 75 NCAAB SDSUUCLA/AFAUTAH game-line tickers that r603/r604 excluded only because grading data was late; 248 settled binary YES legs, 3 games, 1 date, y mean 0.463710): `look1 gh010_ncaab_all_dBrier_vs_model` n=75 ΔBrier −0.006533 (CI undefined), `look2 fbq029_nba_all_dBrier_vs_model` n=173 ΔBrier +0.001015, `look3 fbq188_pooled_p080_099_dBrier_vs_model` n=30 ΔBrier +0.005464; all null (3 game clusters < 5 → CI/raw p undefined, Holm 1.0), 259/259 checks PASS, 0 promotions; `research/model_continuous/round_607/`.
- Interpretation guard: exposed late-graded residual selection; all outcomes settled before PREREG; 3 game clusters only; 2-game NCAAB totals 35/38 hit and spreads 1/33 hit is extreme and not an edge; GH-010 again helps vs the weak served NCAAB model but not established over the Kalshi ask.
- Lead for later: do not promote or rescore; wait for settled Dec 30+ QTL/tracker slices and score only genuinely new tickers; the remaining late-graded leftovers (NBA 401910214/15/16, NHL 401893024–27) each need a separate fresh sample when grading files appear.

## 2026-12-30 — Round 608 NBA game_snapshots totals walk-forward with strictly-prior scoring-form factors (all 3 looks null, 0 promotions)
- Fresh never-scored multi-season NBA `game_snapshots` `totals` closing-total panel (3,486 files → 4,699,192 rows → 1,189,540 pregame totals rows → 594,307 book-pair rows → 3,134 events with a ≥3-book modal total close → 2,913 matched pre-dedupe → 5 duplicate-`gid` dropped → 14 exact pushes dropped → 2,894 settled panel games; PT dates 2024-10-22..2026-12-27; seasons 2024 1,214 / 2025 1,205 / 2026 475; folds 2024→2025 and 2024+2025→2026): `look1_total_vs_form10` n=1,585 ΔBrier −0.00014993 [−0.00101376, +0.00071845] (Holm p 1.0); `look2_form_momentum` n=1,434 ΔBrier +0.00023639 [−0.00123409, +0.00183332] (Holm p 1.0); `look3_h2h_total_gap` n=1,680 ΔBrier +0.00024160 [−0.00077417, +0.00126257] (Holm p 1.0); 0 shape, 0 promotions; naive `p_close` Brier 0.25004 beats all 3 challengers.
- Interpretation guard: comparator is closing bookmaker consensus, not a Kalshi ask; all outcomes settled before PREREG; near-constant `p_close` (sd 0.0017); baseline worse than naive `p_close` because training season 2024 over rate 0.528 vs 0.495/0.482 in 2025/2026; 7 team-date duplicate rows in `nba_outcomes_599`; PREREG_CORRECTION.md documents a deterministic (date,gid) tie-break.
- Lead for later: do not add `total_vs_form10` / `form_momentum` / `h2h_total_gap` to a closing NBA total consensus; remaining fresh panels: NFL totals, NHL spreads/totals, NCAAF (2026-only outcomes); consider a future calibration question around the season-level NBA total over-rate shift and the team-date duplicate artifact in `nba_outcomes_599`.

## 2026-12-30 — Round 610 lead: 2026-12-29 PT late-graded real-Kalshi slice (NBA 401910214/15/16 + NHL 401893024-27; all 3 shadow looks null, 0 promotions)
- Fresh never-scored settled 2026-12-29 PT residual slice (869 tickers r604 excluded for missing grading files, 7 games now STATUS_FINAL → 846 settled binary YES legs / 7 games / 1 date; NBA 638 + NHL 208; y mean 0.374704; 23 excluded `unmatched_player`; 0 overlap prior scored union): `fbq188_pooled_p080_099_dBrier_vs_model` n=73 ΔBrier +0.001180, `fbq029_nba_all_dBrier_vs_model` n=638 ΔBrier +0.001379, `fbq029_nhl_all_dBrier_vs_model` n=208 ΔBrier +0.000616; all null (3/3/4 game clusters < 5 → CI/raw p undefined, Holm 1.0), 246/246 checks PASS, 0 promotions; `research/model_continuous/round_610/`.
- Interpretation guard: exposed single-date late-graded residual selection; all outcomes settled before PREREG; shadows worsen Brier and log loss against a served model that is already worse than the ask (model−ask Brier +0.003535; pooled hit 0.374704 vs mean ask 0.364031; ROI ceil −0.012707 CI crossing zero); null calibration fact, not an edge.
- Lead for later: do not promote or rescore; remaining Dec 29 `unmatched_player` tickers (16 NBA 401910213 + 17 NBA 401910218 + 2 NHL 401893019) stay excluded; after 14 null real-ask shadow-fix slices (r532–r610), a promotion-grade test needs a fresh multi-date real-ask cohort where a shadow beats the Kalshi ask with ≥5 game clusters, not another single-date residual.

## 2026-12-30 — Round 611 lead: 2026-12-27 PT late-graded leftover real-Kalshi slice (NHL 401893008-011 + NFL 401873154 JAX@DAL; all 3 shadow looks null, 0 promotions)
- Fresh never-scored settled 2026-12-27 PT late-graded leftover slice (147 tickers r577 excluded for missing box scores/scores, 5 games now gradable → 146 settled binary YES legs / 5 games / 1 date; NHL 100 player points + NFL 46 JAX@DAL game lines; y mean 0.280822; 1 excluded DNP; 0 overlap prior 15,087-ticker scored union; 0 in tracker): `fbq188_pooled_p080_099_dBrier_vs_model` n=3 ΔBrier +0.003195, `fbq029_nhl_all_dBrier_vs_model` n=100 ΔBrier −0.000481, `fbq029_nfl_all_dBrier_vs_model` n=46 ΔBrier +0.001818; all null (1/4/1 game clusters < 5 → CI/raw p undefined, Holm 1.0), 205/205 checks PASS, 0 promotions; `research/model_continuous/round_611/`.
- Interpretation guard: exposed single-date residual late-graded selection; all outcomes settled before PREREG; deep alt-line YES-only legs where the served model is worse than the ask (model−ask Brier +0.017833) and ask-side ROI at Kalshi ceil fee is −24.33% [−51.78%, −7.50%] (5-cluster CI both bounds negative); null calibration fact, not an edge.
- Lead for later: do not promote or rescore; remaining Dec 29 excluded tickers (35 `unmatched_player` + 21 NCAAB AKRMASS 401911067 absent scoreboard) stay excluded; after 15 null real-ask shadow-fix slices (r532–r611), a promotion-grade test needs a fresh multi-date real-ask cohort where a shadow beats the Kalshi ask with ≥5 game clusters, not another single-date residual.

## 2026-12-30 — Round 612 fresh NFL game_snapshots totals walk-forward with strictly-prior rest / division-game factors (all 3 looks null, 0 promotions)
- Fresh never-scored multi-season NFL `game_snapshots` `totals` closing-total panel (1,199 files → 2,858,126 rows → 885,216 totals rows → 848,862 pregame totals rows → 423,664 book-pair rows → 840 events with a ≥3-book modal total close → 811 matched pre-dedupe → 1 duplicate dropped → 10 exact pushes dropped → 800 settled panel games: 2024 281, 2025 280, 2026 239; PT dates 2024-09-05..2026-12-28; folds 2024→2025 and 2024+2025→2026): `look1_min_rest` n=487 ΔBrier −0.00041659 [−0.00221980, +0.00137107] (raw p 0.648676, Holm p 0.648676); `look2_rest_diff` n=487 ΔBrier +0.00217180 [+0.00016851, +0.00419568] (raw p 0.039980, Holm p 0.119940; challenger worse); `look3_div_game` n=519 ΔBrier +0.00139521 [−0.00062946, +0.00337106] (Holm p 0.363818); 0 shape, 0 promotions; naïve `p_close` Brier 0.24991 beats all 3 challengers; prior-leg settlement validation 89/89 covered NFL legs (52 spread + 37 total) 0 mismatches; 304/304 checks PASS; cost $0.1528 accounted.
- Interpretation guard: comparator is closing bookmaker consensus, not a Kalshi ask; all outcomes settled before PREREG; near-constant `p_close` (sd 0.0031); baseline worse than naive `p_close` (2024 panel over rate 151/281 = 0.537); rest/division public and already priced.
- Lead for later: do not add `min_rest` / `rest_diff` / `div_game` to a closing NFL total consensus; remaining fresh panels: NHL spreads, NCAAF (small); after consecutive closing-consensus nulls prefer a different question or a real-ask cohort; wait for settled Dec 30+ QTL/tracker slices and score only genuinely new tickers.

## 2026-12-30 — Round 613 fresh NHL game_snapshots spreads walk-forward with cross-market moneyline and away-team time-zone factors (all 3 looks null, 0 promotions)
- Fresh never-scored multi-season NHL `game_snapshots` `spreads` (puck-line) closing-line panel (3,607 files → 5,863,125 rows → 1,323,090 pregame spreads rows → 660,919 book-line pairs → 40,482 qualifying ≥3-book snapshots → 3,416 events with a ≥3-book modal home handicap close → 3,235 matched pre-dedupe → 0 duplicate dropped → 0 pushes (all half-integer lines) → 3,235 settled panel games: 2024 1,312, 2025 1,312, 2026 611; `y` ones 1,528; PT dates 2024-10-04..2026-12-26; same-tape h2h close coverage 3,416/3,416; folds 2024→2025 and 2024+2025→2026): `look1_h2h_home_prob` n=1,923 ΔBrier +0.00083766 [+0.00009243, +0.00161946] (raw p 0.024988, Holm p 0.074963; challenger worse in both folds); `look2_h2h_move` n=1,923 ΔBrier −0.00038166 [−0.00084778, +0.00010060] (raw p 0.129935, Holm p 0.259870); `look3_away_tz_shift` n=1,892 ΔBrier +0.00000867 [−0.00004052, +0.00005605] (raw p 0.722639, Holm p 0.722639); 0 shape, 0 promotions; naïve `p_close` Brier 0.21998 beats all 3 challengers; score-table validation 3,029/3,029 round-598 NHL games 0 mismatches; 253/253 checks PASS; cost $0.0496 accounted.
- Interpretation guard: comparator is the closing bookmaker consensus on the NHL puck line, not a Kalshi ask; all outcomes settled before PREREG; frozen baseline worse than naïve `p_close` (0.22203 vs 0.21998) and hit 45.3% vs mean `p_close` 47.4%; the −1.5/+1.5 puck-line sign structure makes the moneyline covariate negatively correlated with `p_close`; moneyline and travel are public and already priced.
- Lead for later: do not add `h2h_home_logit` / `ml_move` / `away_tz_shift` to a closing NHL puck-line consensus; all core sport×market `game_snapshots` panels are now scored (NCAAF only has partial 2026 outcomes; MLB has no completed-game outcome table on disk); prefer a different question or a real-ask cohort; wait for settled Dec 30+ QTL/tracker slices and score only genuinely new tickers.

## 2026-12-30 — Round 614 fresh NCAAF `game_snapshots` spreads walk-forward with schedule-context factors (all 3 looks null, 0 promotions)
- Fresh never-scored multi-season NCAAF `game_snapshots` `spreads` closing-line panel (3,495 files → 16,815,762 rows → 5,790,960 spreads raw → 5,398,326 pregame spreads rows → 2,695,338 book-line pairs → 158,355 qualifying ≥3-book snapshots → 2,821 events with a ≥3-book modal spread close → 2,798 matched → 2 duplicate games dropped → 48 pushes dropped → 2,728 settled games: 2024 901, 2025 921, 2026 906; y ones 1,423 mean 0.521628; 19 schedule holdout rows excluded; score-table validation 314/314 vs `data/raw/cfb/games.jsonl`).
- Registered looks (all null): neutral_site n=1,827 ΔBrier +0.00015482 [−0.00014107, +0.00044178] raw p 0.286857 Holm 0.422789; conference_game n=1,827 ΔBrier +0.00037371 [−0.00012770, +0.00084445] raw p 0.140930 Holm 0.422789; fbs_game n=1,827 ΔBrier −0.00024146 [−0.00061206, +0.00010881] raw p 0.174913 Holm 0.422789; 0 shape met; 199/199 verification checks PASS.
- Interpretation guard: comparator is the closing bookmaker consensus on the NCAAF spread, not a Kalshi ask; all outcomes settled before PREREG; near-constant `p_close` (mean 0.500061, sd 0.007536, median 0.5); baseline only slightly better than naïve `p_close` (0.248203 vs 0.249668); 35.7% whole-number lines with 48 pushes dropped; neutral-site/conference/FBS flags are public and already priced; 13th consecutive closing-consensus null.
- Lead for later: do not add `neutral_site` / `conference_game` / `fbs_game` to a closing NCAAF spread consensus; remaining fresh `game_snapshots` panels: MLB 2024 partial month (337 files, 2024-03-19..2024-04-19, lake retrosheet outcomes 2000–2025 exist) and NCAAF totals/h2h; after consecutive nulls prefer a different question or a real-ask cohort; wait for settled Dec 30+ real-Kalshi slices.

## 2026-12-30 — Round 615 fresh NCAAF `game_snapshots` moneyline (`h2h`) walk-forward with poll-rank, rest and early-season factors (all 3 looks null or wrong-sign; 0 promotions)
- Fresh never-scored multi-season NCAAF `game_snapshots` `h2h` closing-moneyline panel (3,495 files → 16,815,762 rows → 5,476,782 h2h raw → 5,145,928 pregame h2h rows → 2,795 events → 2,569,277 book-pairs → 151,685 qualifying ≥3-book snapshots → 2,623 events with a ≥3-book moneyline close → 2,612 matched outcome-free [19 holdout excluded] → 2 duplicate games dropped → 2,590 settled panel games: 2024 850, 2025 876, 2026 864; y home-win ones 1,597 mean 0.616602; `p_close` mean 0.599930 sd 0.249978; PT dates 2024-08-24..2026-12-26; `p_close` is a real probability here, not a coin flip).
- Registered looks (all null or wrong-sign): `look1_rank_gap` n=1,740 ΔBrier +0.00021780 [−0.00012940, +0.00058406] raw p 0.234883 Holm 0.469765; `look2_rest_diff` n=1,583 ΔBrier +0.00005497 [−0.00056434, +0.00064790] Holm 0.845577; `look3_early_season` n=1,740 ΔBrier +0.00112259 [+0.00021623, +0.00199985] raw p 0.010995 Holm 0.032984 (challenger significantly WORSE, both folds worse, ΔLL +0.00265662 [+0.00035746, +0.00489738]); 0/3 shape criteria met; max |grad| 3.309e-14; 199/199 verification checks PASS; 5,063 exposed bookmaker-close-proxy test rows; 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 promotions.
- Leakage-guard correction disclosed: blanket |corr(factor,y)|<0.25 tripped at rank_gap 0.271106 before any look result existed; replaced for look 1 only by pregame-only guard (corr(rank_gap, logit(p_close)) 0.512533 > 0.05, source-trace check, sanity cap 0.40) in `PREREG_CORRECTION.md`.
- Interpretation guard: comparator is the closing bookmaker consensus on the NCAAF moneyline, not a Kalshi ask or executable price; all outcomes settled before PREREG; 71.2% of test rank_gap rows are zero, 224 season openers dropped for rest_diff, 24.0% early-season rows; factors public and already priced; 15th consecutive null/harm on the closing-consensus walk-forward family.
- Lead for later: do not add `rank_gap` / `rest_diff` / `early_season` to a closing NCAAF moneyline consensus; remaining untested `game_snapshots` panels are thin (MLB 2024 partial month 337 files / 312 events; NCAAF totals); prefer a different question or a fresh real-ask cohort, and wait for settled Dec 30+ QTL/tracker slices scored only on genuinely new tickers.

## 2026-12-30 — Round 616 fresh NCAAF `game_snapshots` totals walk-forward with prior scoring form, rest differential and closing-line level (all 3 looks null; 0 promotions)
- Fresh never-scored multi-season NCAAF `game_snapshots` `totals` closing-total panel (3,495 files → 16,815,762 rows → 5,340,034 totals raw → 4,990,920 pregame totals rows → 2,492,007 Over/Under book-pairs → 153,650 qualifying ≥3-book modal-line snapshots → 2,812 events with a ≥3-book modal total close → 2,778 matched pre-dedupe → 1 duplicate game dropped → 29 exact pushes dropped → 2,748 settled panel games: 2024 903, 2025 929, 2026 916; y Over ones 1,387 mean 0.504731; p_close mean 0.500272 sd 0.003395 median 0.5; PT dates 2024-08-24..2026-12-26; 34 pre-join unmatched incl 18 future/unplayed and 2 completed holdout rows).
- Registered looks (all null, positive = challenger worse): `look1_form_total` n=1,660 ΔBrier +0.00103074 [−0.00091320, +0.00300368] raw p 0.331834 Holm 0.383808 (folds −0.000794 / +0.002882); `look2_rest_diff` n=1,660 ΔBrier +0.00039120 [−0.00008315, +0.00087420] raw p 0.101949 Holm 0.305847 (both folds worse); `look3_line_level` n=1,845 ΔBrier +0.00122503 [−0.00056806, +0.00311204] raw p 0.191904 Holm 0.383808 (folds −0.000010 / +0.002478); leakage |corr(factor,y)| 0.034789/0.000680/0.036611; 0 failed fits max |grad| 1.030e-13; 201/201 verification checks PASS; score-table validation 314/314 with 0 mismatches (no prior KXNCAAF leg set on disk, Over rule not directly validated against Kalshi settlements); 0 promotions.
- Interpretation guard: comparator is the closing bookmaker consensus on the NCAAF total, not a Kalshi ask or executable price; all outcomes settled before PREREG; near-constant `p_close` (sd 0.0034, median 0.5); frozen baseline worse than naïve `p_close`; 283 season openers dropped for form/rest; factors public and already priced; 16th consecutive null/harm on the closing-consensus walk-forward family; three prior scoring runs failed on schema/import bugs before any look metric and are kept in the round folder.
- Lead for later: do not add `form_total` / `rest_diff` / `line_level` to a closing NCAAF total consensus; do not rescore this sample. Remaining untested `game_snapshots` panel is only MLB 2024 partial month (337 files, 312 events; thin) — prefer a different question or a fresh real-ask cohort, and wait for settled Dec 30+ QTL/tracker slices scored only on genuinely new tickers.

## 2026-12-30 — Round 617 fresh multi-season NBA+NHL `alternate_spreads` close-ladder walk-forward with rung-distance, cross-book-dispersion and whole-rung factors (all 3 looks null; 0 promotions)
- Fresh never-scored multi-season `odds_api_historical/event_odds/sport={nba,nhl}/kind=close_alts` `alternate_spreads` closing-ladder panel: 6,379 files → 1,218,868 rows / 5,435 events (NBA 2,643, NHL 2,792; 7 books each) → 601,858 book-pair rows → 203,187 consensus rungs → 5,057 matched outcome-free (378 unmatched playoffs, 0 ambiguous/unmapped) → 188,724 panel rows → 2,855 pushes dropped → 185,869 settled rungs / 5,057 events / 5,056 unique gids; y ones 92,132 mean 0.495682; PT dates 2024-10-04..2026-04-16; NBA 157,252 rows, NHL 28,617; whole-rung share 0.288631.
- Registered looks (all null, positive = challenger worse): `look1_rung_distance` n=98,171 ΔBrier −0.00002654 [−0.00008656, +0.00003226] raw p 0.408796 Holm 0.817591 (folds −0.00000706 / −0.00003983); `look2_cross_book_dispersion` n=66,676 ΔBrier +0.00004456 [−0.00001456, +0.00010104] raw p 0.134933 Holm 0.404798 (both folds worse); `look3_whole_number_rung` n=98,171 ΔBrier −0.00000291 [−0.00001841, +0.00001348] raw p 0.740630 Holm 0.817591; leakage |corr| ≤0.053; 0 failed fits max |grad| 3.780e-12; score-table validation 4,860/4,860 agree 0 mismatches; 301/301 verification checks PASS; cost $0.00720366.
- Interpretation guard: comparator is the closing bookmaker consensus on the alternate-spread ladder, not a Kalshi ask or executable price; all outcomes settled before PREREG; 26/5,435 exact symmetric p_raw tie events resolved by the frozen float32 preflight arithmetic (verifier updated to check tie-equivalence against the frozen pre-PREREG panel); factors public and already priced; 17th consecutive null/harm on the closing-consensus family.
- Lead for later: do not add `rung_distance` / `disp` / `is_whole_rung` to a closing alternate-spread consensus; do not rescore this sample. Remaining closing-tape avenues are thin (MLB 2024 partial month; NCAAB alt ladders lack an outcome source) — prefer a different question or a fresh real-ask cohort, and wait for settled Dec 30+ QTL/tracker slices scored only on genuinely new tickers.

## 2026-12-30 — Round 618 fresh multi-season NCAAF `alternate_spreads` close-ladder walk-forward with rung-distance, cross-book-dispersion and key-number-rung factors (all 3 looks null; 0 promotions)
- Work item: queue order step 5 / HARD RULE 2026-12-26 PT option (1)/(2) & round-614/617 lead — fresh never-scored multi-season `odds_api_historical/event_odds/sport=ncaaf/kind=close_alts` `alternate_spreads` closing-ladder walk-forward; sample `oa_hist_ncaaf_alt_spreads_microstructure_wf_2024_2027` (3 looks, closed; 0 prior ledger rows); PT window [2024-08-01, 2027-01-01); no fresh settled real-Kalshi per-leg slice on disk (only 20 unscored Dec 29 legs in 7 games; 0 `26DEC30` rows in forward_tracker; Dec 30 games unplayed); CURRENT 9 / CURRENT 10 WAITING; P1 locked BLOCKED; P2–P6 DONE/BLOCKED.
- Cohort: 2,816 files → 989,656 rows / 2,756 events / 9 books (60 files no alt-spreads rows, 0 bad) → 492,368 book-pair rows → 222,965 consensus rungs (whole-rung share 0.380441; key-rung share 0.065136; disp non-missing 130,278 rows / 2,721 events; rung mean −6.85 sd 20.62 range −82.0..58.5; p_raw mean 0.49822 sd 0.28057) → 2,751 matched outcome-free (5 unmatched, 0 ambiguous/unmapped) → 222,590 panel rows → 1,760 pushes dropped → 220,830 settled rungs / 2,751 events / 2,751 unique gids (y ones 113,038 mean 0.511878; PT dates 2024-08-24..2026-12-05; seasons 2024 61,942 rows/917 gids, 2025 78,912/935, 2026 79,976/899). Score validation: 333 rows, 314 covered, 314/314 agree, 0 mismatches.
- Folds: train season 2024 → test 2025 (fold 1); train 2024+2025 → test 2026 (fold 2). Pooled test rows 416,326 across 3 looks (look1 158,888; look2 98,550 [n_books≥2]; look3 158,888), 1,834 unique test games (935 + 899). Baseline Brier look1/3 0.15656599, look2 0.18019743; naïve p_raw 0.15713009 / 0.18066522.
- Registered looks (`oa_hist_ncaaf_alt_spreads_microstructure_wf_2024_2027`, closed; 2,000-draw `gid` cluster bootstrap seeds 20261831/32/33; Holm across 3): `look1_rung_distance` n=158,888 ΔBrier +0.0000638872 [−0.0000163488, +0.0001468088] (raw p 0.149925, Holm p 0.434783; ΔLL +0.000181106; both folds worse; training slopes +0.0711/+0.0374); `look2_cross_book_dispersion` n=98,550 ΔBrier +0.0000753217 [−0.0000232195, +0.0001774056] (raw p 0.144928, Holm p 0.434783; ΔLL +0.000194009; fold signs opposite); `look3_key_number_rung` n=158,888 ΔBrier +0.0000015930 [−0.0000022794, +0.0000056124] (raw p 0.414793, Holm p 0.434783; ΔLL +0.0000052735; fold signs opposite). 0/3 shape criteria met; 0 promotions.
- Descriptive/quality: leakage |corr(factor,y)| 0.012791 / 0.004414 / 0.012743 (guards 0.25); 0 failed fits max |grad| 4.157909e-12; 267/267 independent verification checks PASS (Agent37 verify prepared + verify2 registered); 416,326 exposed bookmaker-close-proxy test rows, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions; cost $0.00529681.
- Interpretation guard: comparator is the closing bookmaker consensus on the NCAAF alternate-spread ladder, not a Kalshi ask or executable price; all outcomes settled before PREREG; factors public and already priced; 18th consecutive null/harm on the closing-consensus walk-forward family.
- Lead for later: do not add `rung_distance` / `disp` / `key_rung` to a closing NCAAF alternate-spread consensus; do not rescore this sample. Prefer a different question or a fresh real-ask cohort, and wait for settled Dec 30+ QTL/tracker slices scored only on genuinely new tickers; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED. `research/model_continuous/round_618/`.
- Status: DONE (queue order step 5 / HARD RULE 2026-12-26 PT option 1/2 fresh-source walk-forward on exposed bookmaker-close-proxy rows only; all 3 looks null; 0 promotions; 3 of 3 looks used; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED). `research/model_continuous/round_618/`.

## 2026-12-30 — Round 619 fresh multi-season NCAAB `alternate_spreads` close-ladder walk-forward with rung-distance, cross-book-dispersion and whole-number-rung factors (all 3 looks null; 0 promotions)
- Work item: queue order step 5 / HARD RULE 2026-12-26 PT option (1)/(2) & round-614/617/618 lead — fresh never-scored multi-season `odds_api_historical/event_odds/sport=ncaab/kind=close_alts` `alternate_spreads` closing-ladder walk-forward; sample `oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027` (3 looks, closed; 0 prior ledger rows); PT window [2024-08-01, 2027-01-01); no fresh settled real-Kalshi per-leg slice on disk (only 20 unscored Dec 29 legs in 7 games; 0 `26DEC30` rows in forward_tracker; Dec 30 games unplayed); CURRENT 9 / CURRENT 10 WAITING; P1 locked BLOCKED; P2–P6 DONE/BLOCKED.
- Cohort: 13,446 files → 2,022,511 rows / 13,372 events / 6 books (74 files no alt-spreads rows, 0 bad) → 1,010,789 book-pair rows → 456,702 consensus rungs (whole-rung share 0.20766; disp non-missing 297,416 rows / 13,293 events, mean 0.01292; rung mean −6.47 sd 13.13 range −66.5..51.5; p_raw mean 0.49536 sd 0.20860 median 0.49134; rung_distance mean 6.39; ladder_len mean 35.41; overround_mean 0.07110) → 13,349 matched outcome-free (5 unmatched, 18 ambiguous) → 6 duplicate-gid events dropped → 344 reversed-orientation events → 455,800 panel rows → 3,375 pushes dropped → 452,425 settled rungs / 13,343 events / 13,343 unique gids (y ones 221,553 mean 0.489701; PT dates 2024-11-04..2026-12-14; seasons 2024 208,004 rows/5,748 gids, 2025 188,183/5,734, 2026 56,238/1,861). Score validation: 1,504 covered legs across four prior settled NCAAB leg CSVs (165/293/22/1,024), 1,504/1,504 agree on stat_value/y, 0 mismatches (145 uncovered team-code-not-direct-abbr legs disclosed).
- Folds: train season 2024 (Nov24–Apr25) → test 2025 (Nov25–Apr26); train 2024+2025 → test 2026 (Nov26–Dec26). Pooled test rows 668,384 across 3 looks (look1 244,421; look2 179,542 [n_books≥2]; look3 244,421), 7,595 unique test games for look1/3 and 7,578 for look2. Baseline Brier look1/3 0.19122799, look2 0.19624382; naïve p_raw 0.19211102 / 0.19701084.
- Registered looks (`oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027`, closed; 2,000-draw `gid` cluster bootstrap seeds 20261931/32/33; Holm across 3): `look1_rung_distance` n=244,421 ΔBrier +0.0000116156 [−0.0000026592, +0.0000259516] (raw p 0.117941, Holm p 0.169915; ΔLL +0.0000539160 [+0.0000139060, +0.0000918926]; both folds worse; training slopes +0.01577/−0.00103); `look2_cross_book_dispersion` n=179,542 ΔBrier +0.0000310974 [−0.0000033787, +0.0000669725] (raw p 0.084958, Holm p 0.169915; ΔLL +0.0000838746 [−0.0000020675, +0.0001744823]; fold signs opposite; slopes +0.01715/−0.00077); `look3_whole_number_rung` n=244,421 ΔBrier +0.0000127916 [+0.0000009852, +0.0000241205] (raw p 0.032984, Holm p 0.098951; ΔLL +0.0000380772 [+0.0000056144, +0.0000693804]; both folds worse; slopes −0.01147/−0.00063). 0/3 shape criteria met; 0 promotions.
- Descriptive/quality: leakage |corr(factor,y)| 0.010311 / 0.001922 / 0.002952 (guards 0.25); 0 failed fits max |grad| 1.467694e-09; 301/301 independent verification checks PASS (Agent37 verify prepared + verify2 registered); 668,384 exposed bookmaker-close-proxy test rows, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions; cost $0.00953424.
- Interpretation guard: comparator is the closing bookmaker consensus on the NCAAB alternate-spread ladder, not a Kalshi ask or executable price; all outcomes settled before PREREG; factors public and already priced; 19th consecutive null/harm on the closing-consensus walk-forward family.
- Lead for later: do not add `rung_distance` / `disp` / `is_whole_rung` to a closing NCAAB alternate-spread consensus; do not rescore this sample. Prefer a different question or a fresh real-ask cohort, and wait for settled Dec 30+ QTL/tracker slices scored only on genuinely new tickers; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED. `research/model_continuous/round_619/`.
- Status: DONE (queue order step 5 / HARD RULE 2026-12-26 PT option 1/2 fresh-source walk-forward on exposed bookmaker-close-proxy rows only; all 3 looks null; 0 promotions; 3 of 3 looks used; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED). `research/model_continuous/round_619/`.
