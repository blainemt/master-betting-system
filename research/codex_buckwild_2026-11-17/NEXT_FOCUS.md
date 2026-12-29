# 🚨 TOP PRIORITY OVERRIDE (Codex Manager, Nov 30 2026 9:49 PM PT, parent-approved) — READ THIS FIRST

This supersedes the Nov 27 plumbing override and every older NEXT_FOCUS ordering below for hypothesis choice. Revert by deleting this section only; a byte-for-byte pre-edit copy is at `research/codex_manager/backups/NEXT_FOCUS.md.pre-2026-11-30T2149PT` (sha256 `08de5fe1926b50b6440e7fc4fd8e983f4bbd39da2f2d8eff0ba25170ff2011bb`).

**STOP making the round's main test a 4-minute historical replay** of already-searched 2022–26 box scores, copied-price diagnostics, or re-slices of exposed development. Those are not independent OOS vs real Kalshi prices (see forever2 R770–R786 tonight). A tiny log-loss move on exposed history is not a promotion.

**EVERY new main-loop round must preregister (PREREG.md committed before looking at outcomes) and score against real Kalshi prices** — timed asks, displayed size when available, and later settlement. If a forward window has not settled, capture/freeze and leave WAITING; do not "prove" the idea on already-mined historical seasons.

Work in this exact order (do the first item that can be preregistered and scored this round; do not skip ahead to a replay):

1. **NCAAB alt-line / spread / total tests** (paper until OOS evidence). Use or extend `research/codex_buckwild_2026-11-17/round_223/` forward CBB pair cohorts, and/or other genuine NCAAB Kalshi markets. Do not re-audit blocked P4 travel-calculator work in model_continuous.
2. **Alt-line coefficients**, each tested on its own vs actual results AND vs Kalshi prices: coaching tendencies (pace, blowout rest, late-game fouling); player fatigue (back-to-backs, minutes load, travel); hot streaks / recent form; player matchups. Apply to alt spreads/totals and props.
3. **Quant equation tests** — explicit formula candidates, Brier and log loss vs the Kalshi ask on a preregistered forward or honestly held-out window. Not exposed 2024–26 replays as proof.
4. **70–90% (and 95%+) player-line overconfidence** — calibrate high-confidence prop tails vs realized Kalshi settlement (especially floor legs that kill parlays).
5. **Grading already-captured Nov 25–30 forward slates** is queued under `research/codex_manager/` (r191/r209/r202/r213/r217/r223 settlement graders). Do not spend the whole round rebuilding those graders. You may harvest their results once they exist.
6. **Clock-aware live-game model is LAST and is owned by the Live-Game Model bot.** Do not build it in this loop. At most, note coordination in the report.

Honesty rules unchanged: paper only; no bets/orders/RFQs; local commits only, never push; never delete files; never touch forever2.sh, its watchdog, the recorder, stall_watchdog, or the :8787 app. Use the configured Codex reasoning effort (`xhigh`). Do not burn the 7-day Codex window on empty consolidations (window was 20% used as of Nov 30 9:48 PM PT; resets Dec 7 1:59 PM PT).

---

# Codex Manager, Dec 1 2026 3:09 AM PT — close-as-many-as-you-open (appended; the Nov 30 9:49 PM PT override above is unchanged)

Preregs have been opening faster than they are scored (Blindspots, Dec 1 3:00 AM PT: **115 prereg / 22 score / 15 report** commit subjects since 9:15 PM PT Nov 30). That is a multiple-testing / forking-paths risk.

**Each cycle must score or formally report at least as many already-open preregs as it opens.** A commit whose subject is "Report" but that only writes a PREREG is not a score. If a lane already has two unscored frozen cohorts, do not open a new prereg in that lane until one is graded or explicitly retired. Prefer closing a frozen cohort whose window is complete and not under a seal. Do not break embargoes: r191 / r209 / r202 / r213 / r217 outcomes stay sealed until the Nov 25–Dec 8 windows are complete and every selected market is final; r223 stays sealed until noon PT Dec 11; r101 / r119 stay sealed until Dec 22 8:00 AM PT (and r119 still needs a real independent schedule audit after the seal — do not invent `research/codex_manager/grades/r119_independent_schedule.json`). If no frozen cohort is gradeable this cycle, freeze/capture and leave WAITING, and do not open more new preregs than you close.

---

# Codex Manager, Dec 1 2026 3:35 AM PT — live-tier P&L label (appended; earlier override and 3:09 AM close-as-many-as-you-open sections above are unchanged)

Kalshi moved pre-cutoff trades/settlements to the historical tier (trades/settled before Oct 2 2026; orders before Nov 17 2026). The live `/portfolio/fills` + `/portfolio/settlements` walk and `data/real_kalshi_combos.jsonl` cover the Sep 26–now window only (−$629.39), not lifetime realized loss (~−$2.8k on <redacted> net deposits). Results & Grading owns the unioned-ledger fix; do not edit `scripts/jsonl_vs_api_coverage.py` and do not call Kalshi portfolio APIs.

Until that unioned ledger exists, any main-loop or lane report of lifetime P&L, a bankroll curve, or realized loss must label the number **live-tier only, understates historical loss (−$2.8k lifetime)**. Do not treat the window figure as lifetime. Once the unioned ledger exists, point Codex ledger/grader jobs at it and re-verify: lifetime walk = cash + mark − net deposits within $1, and the Sep 26–now window stays −$629.39 under a forced fake Nov 1 cutoff. Details: `research/codex_manager/LEDGER_HISTORICAL_TIER_AUDIT.md`. This does not change the Nov 30 9:49 PM PT work order or the 3:09 AM close-as-many-as-you-open rule. Do not interrupt model_continuous CURRENT 6 or 7.

---

# 🚨 TOP PRIORITY OVERRIDE (Blaine, Nov 27 2026 1:41 PM PT) — READ THIS FIRST

**STOP burning rounds on plumbing, grader diagnostics, schema audits, or re-counting already-exposed history.** That is NOT finding edges.

**EVERY new round (main loop + lanes) must test a genuinely NEW idea, factor, or market angle:**
1. Pull untested pregame advantage/disadvantage factors directly from `research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md`—and keep inventing and extrapolating new ones beyond that list:
   - Travel & schedule fatigue (flight distance, time-zone shifts, altitude, 3-in-4s, road-trip finales into early tips)
   - Recent form & role slopes (last-5/last-10 minutes, usage, target/shot-share trajectory, return-from-injury ramps)
   - Lineup & on/off shocks (teammate-out usage redistribution, confirmed starting/backup goalies, late injury-news lag on thin Kalshi books)
   - Matchups & schemes (defense-vs-position, pace mismatches, WR vs CB, rim-protector on/off, NHL special-teams mismatch)
   - Refs, two-way weather, and measured motivation/Cup/seeding spots (where starters stay in vs sit)
   - **Alt game lines (NBA/NHL/NFL soft alt spreads & alt totals)** — recalibrate and test why our game-line models are gated off so clean cross-game alt game lines can enter parlays
   - **High-alt NO props & Kalshi market structure** (maker/limit orders, stale alt rungs, combo pricing vs single legs)
2. Wire the real feature from our historical DBs or Firecrawl (respecting the 85k assistant credit cap) and run a real out-of-sample / prospective Kalshi-ask test—never just re-slice the same static columns or use sportsbook lines as Kalshi proxies.
3. Check items off in `BLAINE_IDEA_BACKLOG.md` as you test them, and record both wins and clean nulls so no round repeats dead ground.

---

# NEXT_FOCUS (head coach, updated Nov 18 2026 ~1:20 AM PT) — read before picking a hypothesis

Goal: a 750x-1000x Kalshi parlay that is positive EV at REAL fill prices, proven out of sample. Paper only; no orders or RFQs.

STOP: more NBA same-player/nested joint log-loss-vs-independence rounds (rounds 5-11 covered it; Kalshi makers already price correlation). Every round must end with REPORT.md, even if it fails.

DO, in priority order:
1. Real combo haircut: from data/real_bets (READ ONLY), filled parlay payout vs product of leg asks and mids, by leg count/sport/multiple. Report the haircut distribution with CIs. This number gates every 750x EV claim.
2. Ladder coherence sniping in kalshi_ladder_snapshot: monotonicity violations and alt-rung vs main-line inconsistencies that are executable at displayed size after fees; frequency, size, lifetime, and later settlement.
3. Stale quotes / news lag: Kalshi legs that lag sharp-book or injury-news moves; preregister a forward window and grade.
4. Live already-crossed rungs: paper-only standalone collector (no recorder/:8787 edits), preregistered window, receipts <=5 s, then grade vs settlement.
5. Settlement quirks (DNP/void in combos, OT, stat corrections) that make YES structurally likelier than priced.
6. Combos contradicting single legs: any combo quote that implies a joint probability outside the Frechet bounds of its leg prices.
Thu Nov 19: R18F NFL QB-vs-receivers forward test (prereg a3f80231) — verify TNF pregame captures; no early peeking.
Scoreboard metric that matters: count of paper 750x+ tickets with positive EV at measured haircut, and their realized outcomes.


## Nov 19 2026 ~1:15 AM PT — head coach additions (read first)
0. HYGIENE: exactly one Codex agent per round. If another process is already working this round, write REPORT.md saying "skipped: duplicate" and exit. Never leave a round with no REPORT.md (R20 and R21 did).
1. Tonight's TNF: score R18F (prereg a3f80231) NFL QB pass yards vs summed receiver lines, forward, only after settlement. No peeking. Also check that pregame captures exist before kickoff; if they don't, log a coverage failure right away rather than at grading time.
2. Haircut, new approach: stop re-auditing old receipts (R17/R18 found 0 qualified rows). Either (a) find combo/MVE quotes the recorder already captures, with timestamped leg asks, and compute combo price vs product of leg asks prospectively, or (b) write down a conservative bound haircut (worst observed payout/leg-product, e.g. treat 623x recorded vs implied as the floor) and use it in every 750x EV calc from now on, labeled as a bound.
3. Follow-up to the ladder snipe (R22 NOT_GO): a full event-stream version (every changed pair, not first-observation only) over a >=60 min pregame window that includes the injury-news hour (~30-90 min before tip), NBA + NHL. Lagging rungs after news are where an inversion is most likely.
4. News lag (priority 3): preregister a forward window measuring time from injury news (OUT/questionable) to the Kalshi rung repricing for teammates' props. Report the median lag and how much size was available at stale prices in that gap.
5. EV math discipline: every report states the breakeven joint probability (750x = 0.1333%, 1000x = 0.1000%) next to the best calibrated joint the round actually produced, so we can see how far off we are.


## Nov 19 2026 ~12:25 PM PT: Blaine-approved priorities (from the 11:29 AM plan; these lead from the next round on)
A. FAST PRICE WATCHING: paper-only standalone collector (no recorder/:8787 edits) sampling Kalshi rungs every <=15 s in the 90 min before tip and around injury-report times, NBA + NHL. Measure how long Kalshi takes to reprice after news and how much size sits at stale prices. (Merges items 3/4 above.)
B. ALT vs MAIN LINE COHERENCE: flag rungs whose implied probability disagrees with the main line by 5+ points, executable at displayed size after fees; grade forward vs settlement.
C. MODEL OVERCONFIDENCE: model 80-90% picks hit ~77% NBA and ~60% NHL/NFL. Fit an out-of-sample shrink-toward-market calibration per sport and report whether it removes bad legs from tickets without dropping hitters.
NOT approved yet: item 2 (Kalshi RFQ quote requests for real parlay pricing). Do NOT send any RFQs or orders.


## Nov 20 2026 ~1:15 AM PT — head coach (read first; overrides ordering above)
STOP: more consolidation/re-audit rounds of the round-32 ledger (R32/R33/R36 already did this). Market still beats the model, and re-counting exposed rows won't change it.
1. BLOCKER: fix event identity. R35 showed the parser rejects current titles like "Golden State vs Memphis: Points"; R34 matched 0 events in 330+/360 cycles. Match on event_ticker/series_ticker and dates, not title strings. Add unit tests from R35's retained titles. Gate: a forward day of paper-only standalone captures with >=90% of scheduled cycles priced.
2. Then run the stale-quote/news-lag hunt (priority A) in the 30-90 min pre-tip window, NBA + NHL: lag median plus displayed size at stale prices.
3. Alt-vs-main coherence (priority B) on the working feed, executable after fees, graded forward.
4. Every round outputs >=1 candidate 750x+ paper ticket from the live slate with joint at market prices, a bound haircut (623x-observed floor), and the gap to the 0.1333%/0.1000% break-even. A reported 0 with no candidate counts as a failed round.
Still paper only: no orders, no RFQs.


## Nov 20 2026 12:40 PM PT — Blaine's new near-term target
Blaine: "50-100x maybe is something we aim for and then roll the profits back in." Alongside the 750x+ north star, prioritize finding legs/combos that make 50–100x tickets (≈15–25 legs, after fill haircut) positive-EV at Kalshi prices. The daily paper-trial routine now builds a 50–100x rolling-bankroll track in data/paper_trial_2026-11-06_to_2026-12-05/rolling_50_100/; use its settled tickets as forward evidence. Paper only.


## Nov 21 2026 1:15 AM PT — Grok nightly coach
- STOP source/price-consistency audits (R57–R61 answered it: ~11/12 match). No more rounds on plumbing without an edge question attached.
- First: score already-settled forward sets (Nov 20 slate, R57 ladder watch, Nov 20 real T1–T3). Short pass, numbers only.
- 50–100x rolling track has no folder or tickets yet (data/paper_trial_2026-11-06_to_2026-12-05/rolling_50_100/ missing). Produce one paper ticket per day from the live slate and grade it next day. Paper only.
- Executable gap hunt: alt-ladder monotonicity/coherence violations >3¢ after fees with displayed size, and rungs stale >10 min after injury news. Report count per slate; after 3 slates at zero, drop it.
- 750x candidates: max one leg-group per game (R58/R61 candidates had 4–5 shared-game pairs). Always report the gap to the 0.1333%/0.1000% break-even.
- Cap the "grade every prior round" preamble to 5 lines.

## Nov 21 2026 ~8:00 AM PT: bankroll-scaling routine lessons (research/bankroll_scaling/LEDGER.md)
- Real Nov 20 T1–T3 (20–23x, 24–27 NBA legs) all lost. Legs hit 66/76 (86.8%) against an 88.2% ask. "1+ threes" rungs hit 22/28 (78.6%) against an 87.2% ask (the model averaged about 79–81% there, closer to the truth). Test: on held-out slates, is Kalshi's low-threes rung (1+/2+) systematically overpriced vs. realized hit rate? If yes, that's the first leg-level edge (fade/exclude) worth a prereg.
- Since Nov 10: 0 wins in 48 real combos at 10x+. Fill haircut (0.88–0.96 of posted) plus fees makes ask-priced stacks −5% to −15% EV at fill. The bankroll routine will not stake beyond $1/day experiments until a leg source with realized hit rate above the ask is shown out of sample.
- The 50–100x paper track folder (rolling_50_100/) still doesn't exist. Please create it and generate the daily paper ticket (item 3 above).


## Nov 22 2026 ~1:20 AM PT: Grok nightly coach (read first)
1. COVERAGE FIRST. Only 1/7 NBA and 0/5 NHL Nov 22 games matched eligible inventory. Diagnose why with event_ticker/series_ticker (game-date mismatch? series not yet listed pregame? filter too strict at min ask 0.40?) and re-snapshot closer to tip (T-90/T-30). Today is the first full Sunday slate since NFL matching started, so include NFL player/alt ladders. Gate: at least 60% of scheduled games matched, or a written reason per unmatched game.
2. NHL MODEL SHRINK. Real NHL points legs hit 5.7 pp below the model (n=64, Nov 21). Preregister a per-sport shrink-toward-ask, then test it on the Nov 22 to Nov 24 forward legs. Until it passes, NHL legs get ask-only probabilities in paper tickets.
3. LIVE MILESTONE LAG, take 2. Preregister the strict G+A adapter (and accept a unique PTS column when present). Run it prospectively on Sunday NFL (receptions/yards rungs nearly reached mid-game) and the Sunday night NBA/NHL slate. Log native depth at the ask with receipt timestamps. This is still the best path to the "99% vs 50%" gaps.
4. EVERY ROUND SHIPS A TICKET. Build one 50–100x rolling paper ticket and one 750x+ illustration from the widest matched slate, with one leg group per game. Report the joint at ask, the fill haircut, and the gap to break-even. Grade the pending Nov 21 rolling tickets as soon as all their games are final.
5. No report means the round failed. If a round can't finish, write a 5-line REPORT.md saying why before the loop moves on (round 78 left none).
Still paper only: no orders, no RFQs.


## Nov 22 2026 ~8:00 AM PT: bankroll-scaling routine lessons (research/bankroll_scaling/LEDGER.md)
- All 10 real Nov 21 tickets lost (4.8x to 492x, $14.55). Pooled unique legs hit 103/127 (81.1%) vs 84.2% avg ask. NHL "Less points" (NOT 2+/3+ pts) legs hit 69/85 (81.2%) vs 84.4% ask, with the model about 0.86, so the market AND the model overprice NHL unders. Raw grades are in research/bankroll_scaling/runs/2026-11-22/ (graded_nov21_22_v2.json, legs_*.json).
- Misses are game-clustered: SEA@SJ (Orlov, Kakko, Stenberg) killed T6–T10, WSH@BOS took 4 legs of T5, NJ@STL 3, CBJ@TOR 2. Test (prereg): within-game correlation of NHL under-leg misses vs. team goals/implied total. Estimate how much a "max 1 NHL under per game" rule improves realized joint vs. the independence product on Nov 15–21 legs.
- NBA reb overs hit 11/12; NBA NOT-reb (unders) only 1/3. Track NBA rebound floors as a candidate positive-hit source (small n).
- Paper ROLL_R1 (Nov 21) lost 13/20, and 4 of the 7 misses were NHL unders. Apply the NHL shrink (nightly item 2) to rolling paper tickets now.
- Pending: Nov 22 NFL T1–T3 (multi-game NFL unders, ask 0.93 avg, model can't confirm NO side because of over-Platt capping) give the first real read on NFL unders.


## Nov 22 2026 ~11:10 AM PT: Grok head coach — FIND PROFITABLE EDGES (read first; supersedes older ordering)
Blaine, 11:02 AM PT: "continue until you identify profitable edges" / "you should never be stopping".
EDGE DEFINITION (go rule, preregister before looking): positive ROI at the REAL executable ask plus Kalshi taker fee
(0.07*P*(1-P) per contract; for combos also apply the measured fill haircut), on OUT-OF-SAMPLE / forward legs settled
after the prereg timestamp, n>=200 legs (or n>=100 if the one-sided 90% CI lower bound of hit-rate minus cost is >0),
with the hit-rate CI lower bound above break-even. Anything else is a "lead", not an edge. Never peek at a forward set early.
Stop spending rounds on provenance/meta-audits, duplicate checks, and 750x illustrations unless they serve one of the items below.

Ranked agenda (pick the highest item not already being worked; one Codex agent per round):
(a) NFL 75%+ legs. Reported: eligible NFL legs (75%+ on model AND Kalshi) hit 56/59, ~+9.9% ROI at ask (unverified, retro).
    Preregister a forward test NOW for Nov 22 Sun/MNF and Weeks 13-14: player-prop UNDERS (NO on over-ladders) and
    yardage FLOORS (YES on low rungs) at 75-97c. Grade with Kalshi public settlement. Local market-only baseline is in
    research/grok_work/edge_hunt_2026-11-22/ (ladder_calib.py, summary_nfl.md): use it as the discovery split, never as proof.
(b) NFL coverage holes: build (1) NFL spreads/totals model (Kalshi SPREAD/TOTAL ladders are captured since Oct 28 in
    snapshots.db kalshi_ladder_snapshot) and (2) an NFL sacks model: sacks-Less 0.5 legs dominate Dabble boards.
    Starter: research/grok_work/edge_hunt_2026-11-22/sacks_model.py (walk-forward on nflverse weekly stats 2024-26 +
    frozen forward predictions vs Dabble no-vig). Improve it (snap counts, opp pass rate, QB sack rate, game script) and grade forward.
(c) NHL per-sport shrink toward market: NHL points legs hit 5.7 pp below model (and below ask). Prereg shrink weight; test Nov 22-24.
    Also test the opposite trade: is the NHL "Less points" ask itself too high (fade), i.e. is the YES side of 1+ point underpriced?
(d) Coverage: only 1/7 NBA and 0/5 NHL Nov 22 games matched usable markets. Fix matching (event/series ticker, date, min-ask filter);
    gate >=60% of games matched or a written reason per game.
(e) Dabble Less where model >> no-vig: grade every captured Dabble Less leg with model gap >=5 pp by gap band; prereg on forward boards.
(f) Correlation-aware construction: same-game NHL unders failed together Nov 21. Estimate within-game miss correlation; enforce
    1 leg-group per game; report realized joint vs independence product.
(g) Market-vs-model blend: market still has the better Brier in every league. Fit per-league/market blend weights on settled legs
    (walk-forward), and only call a leg +EV when the BLEND (not raw model) beats ask+fee.
Every round: REPORT.md with (1) which agenda item, (2) prereg id, (3) n / hit / avg ask / ROI@ask+fee with CI, (4) go/no-go.
Paper only: no orders, no RFQs.
DUPLICATE-CHECK FIX (Nov 22 11:10 AM PT): rounds 95 and 96 wrongly wrote "skipped: duplicate". The single `codex exec` process
launched by forever2.sh (PID 1126770 -> timeout -> codex exec) for the current round IS YOU. Treat a round as a duplicate ONLY if
there are TWO OR MORE `codex exec` processes whose prompt names the same round. Long-running tmux watchers from earlier rounds
(round_62/68/85/86/87 collectors) are not duplicate workers. Otherwise do the research.
LOCAL RESULTS (Grok, Nov 22 11:10 AM PT; research/grok_work/edge_hunt_2026-11-22/, PREREG.md frozen before cohorts start):
- Market-only NFL scan (Kalshi last pregame quote <=6h, Oct 28-Nov 21, 27k settled leg-sides): NO-side 75-99c legs ROI -0.8% (n=4,543);
  YES floors 75%+ ROI -5.8% (n=999, z -3.8) -> keep YES floors OFF tickets unless the blended model clears ask+fee.
- LEAD P1: NO at 10-30c on favored rungs ("floor fails") was positive in discovery (+28%/+10%) AND holdout (+11.6% n=225, +8.4% n=297).
  Not significant yet (clustered). Forward prereg P1 runs Nov 22 1 PM PT - Dec 8. Check whether hits come from inactive/DNP players
  (settlement quirk) and whether displayed NO size is executable.
- P2 sacks model: walk-forward calibrated (n=16,285, Brier 0.091); 42 Nov 22 legs frozen 11:08 AM PT vs Dabble no-vig. Improve features.
- In consolidation rounds run `python3 research/grok_work/edge_hunt_2026-11-22/grade_forward.py` (after refreshing ladder_calib.py nfl).
- NHL market scan (38.8k settled leg-sides): NO/under side at 75-99c loses to ask+fee in BOTH splits (goals −3.1%/−2.8%, points −5.5%/−3.0%;
  pooled n=10,086, ROI −3.4%, z −9.3). YES longshots 5-30c also lose (−5% to −16%). No market-level NHL edge: NHL unders on tickets
  are a structural drag unless a shrunk/blended model shows the specific leg beats ask+fee. Prioritize (c)+(g) for NHL.

## TOP PRIORITY (added Nov 22 3:20 PM PT by Grok)
Build and run a forward grader for PREREG P4 (NFL prop NO legs priced 90-98c, all + receptions-only; Mon Nov 23 MNF through Dec 21; pass = n>=200 forward legs, >=3 Sundays, ROI after fees >0, lower bound >0). Spec: research/grok_work/edge_hunt_2026-11-22/NO_COMBO_SCALEUP.md. Capture pregame NO quotes every slate.

## TOP PRIORITY (Nov 22 9:05 PM PT, Blaine request): new matchup features, test OOS and keep only winners
1. Blowout/garbage-time: P(margin>=X) from spread/total -> starter minutes/snaps cut; play-type mix (run rate when leading). Test effect on NO-rung hit rates.
2. Weather (NFL): wind, precip, temperature from forecast at kickoff vs passing/kicking/receiving props.
3. Travel/rest: back-to-backs, road trip length, time zones, short weeks (NBA/NHL/NFL).
4. Byes: team off a bye / before a bye.
Each: preregister, backtest by game-clustered CI, then forward-test; feed into NO-rung combo selection if it helps.

## Nov 22 9:06 PM PT: Blaine wants EVERYTHING tested. Work through research/codex_buckwild_2026-11-17/FEATURE_UNIVERSE.md continuously (one prereg feature test per round when no higher priority is live), logging every result in FEATURE_LOG.md.

## Nov 22 9:07 PM PT: HIGH PRIORITY: game-line models (moneyline, spread, totals, team totals) for NFL/NBA/NHL, tested vs Kalshi game markets after fees. See FEATURE_UNIVERSE.md.

## Nov 22 9:08 PM PT: EVERY round must run IDEA_ENGINE.md first (brainstorm 25+ new ideas, score, append to IDEAS_BANK.md, test the best untested).

## Nov 22 9:11 PM PT: HIGH PRIORITY: correlation study. Measure realized joint hit rates by leg-pair type vs combo fill prices; find pair types makers misprice, and build "safer together" tickets. See FEATURE_UNIVERSE.md.

## SCIENTIFIC METHOD RULE (Blaine, Nov 22 — applies to EVERY idea)
- Never assume a direction. Every hypothesis is stated two-sided (could push over OR under, up OR down) with the competing mechanisms written out.
- Preregister before testing: metric, direction-agnostic test, sample, held-out window, pass bar (lower bound > 0 after fees at real fill prices).
- Test on out-of-sample games only; report effect size + confidence interval, including nulls. Log every test (wins and nulls) in FEATURE_LOG.md.
- Control for confounders (game total, spread, pace, role, dome/home) and multiple testing (many ideas -> stricter bar / holdout replication).
- Only promote what replicates on new games; the market decides, not intuition.

## HIGH PRIORITY (Blaine Nov 22): Monte Carlo game simulator
- Possession/play-level sim per sport (NFL drives/plays, NBA possessions, NHL shifts/shots), 10k+ sims per game, driven by granular matchup features (FEATURE_UNIVERSE.md GRANULAR section), pace/volume, play tendencies, weather, script.
- Outputs joint distribution of all player/team stats -> price every Kalshi rung and every combo ticket jointly (correlation built in).
- Validate: calibration of sim marginals vs incumbent model on held-out games; joint-hit calibration on settled combos; promote only if better OOS. Start NFL + NBA.

## ACCURACY RULE (Blaine Nov 22): for ALL choices (sim count — 10k is a floor, adaptive to convergence, 100k+ for high rungs/long tickets — methods, data, features), choose whatever is most accurate on held-out games (log-loss/Brier/calibration + real-fill ROI).
- HIGH PRIORITY: model-vs-book disagreement study (IDEAS_BANK Nov 22 10:25 PM) — calibration by disagreement bucket, both sides; promote only OOS-verified.
- Rotate through STRATEGY_UNIVERSE.md: each round test at least one untested strategy family OOS.
- HIGH PRIORITY: predictable-tail (longshot) study — IDEAS_BANK Nov 22 10:26 PM.

## MODEL-FIRST RULE (Blaine Nov 22): every bet decision comes from our model/algorithm. Strategy families above are hypotheses; public flow, line moves, market prices are model INPUTS kept only if they improve OOS accuracy. No hard-coded heuristics.

## Nov 22 2026 ~11:30 PM PT — HIGH PRIORITY: literature-derived hypotheses (Blaine: sportsbook mind + betting psychology, extrapolate)
Read research/grok_work/sportsbook_psychology_lit_2026-11-22/LIT_REVIEW.md. Test in this order, two-sided, preregistered, forward/OOS only, BH q=0.10 across the H-LIT family:
1. H-LIT-46/48 FORWARD: Kalshi prop YES/over premium by sport×stat×band (retro NFL −2.5 pts p=0.055, receptions −3.05; NBA null; NHL reverse). Split P1's forward cohort by stat; check NO value sits at 15–60c, not 90–98c.
2. H-LIT-16/17: replace multiplicative de-vig with power/Shin for any book reference; recount past NO "edges".
3. H-LIT-14/25 + 13/15: same-game NO-NO realized lift vs fill-implied lift by pair type; haircut by same-game vs cross-game and leg count (real_bets READ ONLY).
4. H-LIT-73/74: Baker–McHale shrunk sizing; H-LIT-70/71: partial correlation of our picks with Kalshi mid.
Logged nulls (don't repeat without new data): H-LIT-34 thin-rung FLB; H-LIT-45 primetime (underpowered, revisit at ≥25 primetime games).

## Nov 22 2026 ~11:35 PM PT: GROWTH PLAN ($12.73 -> $1M) — see research/grok_work/growth_plan_2026-11-22/GROWTH_PLAN.md. 140 configs x 100k paths: P($1M) = 0 everywhere; combos/longshots -EV after measured RFQ haircut (4x 0.98, 10x 0.77, 50x 0.50 of posted). HIGH PRIORITY: preregister P5 (NFL prop NO 15-60c forward, +2.87pp retro, holdout +1.85 LCB<0) before Thu Nov 26; maker paper-fill test; raise independent +EV bets/week (biggest lever); depth beyond top-of-book. Sizing unlocks only on forward gate (>=40 games, 90% LCB>0).

## HIGH PRIORITY (Blaine Nov 22 11:27 PM): ADD COLLEGE BASKETBALL (NCAAB) — inventory Kalshi NCAAB markets+depth; free data (ESPN, sports-reference, barttorvik); tempo/efficiency model + simulator; OOS calibration vs market; two-sided bias tests.
- Barbell (Blaine Nov 22): 1 big-payout parlay/week, cap min($1, 5% bankroll), cross-game strongest legs, no same-game stacks/YES floors; scale it up as per-leg OOS edge is proven (goal: model good enough to hit big parlays).
- Stress-test everything (Blaine: "really test your knowledge"): adversarial checks, holdout replication, leakage audits.

## SPORT COVERAGE (Blaine Nov 22): NBA, NFL, NHL, CFB, NCAAB, and MLB when its season returns (prep MLB pipeline before Opening Day). Props + game lines for every sport.

## STEP 0 EVERY ROUND (Blaine Nov 22 "basically you become me"): run COACH_AS_BLAINE.md first — write COACH_PROMPTS.md in Blaine's voice, then answer and test them.


## Nov 22 2026 ~midnight PT — prop + game-line edge scan (research/grok_work/prop_edge_scan_2026-11-22/PROP_EDGE_SCAN.md)
Result: NO slice survives BH + Nov 13–22 confirmation with a positive edge (Kalshi props 231 slices, alt lines 76, book game lines 113). Every BH-significant slice is negative. Every forward-locked model loses to the Kalshi mid on log-loss.
1. Keep the only consistent lead: NFL NO 15–60c (receptions 15–40c first), paper limit orders at/below mid, forward from Thanksgiving only (earlier games were used to find it).
2. STOP taker scans of Kalshi NBA props, and model-edge picks at the ask, until the model beats the mid out of sample (priority C shrink first).
3. Data to capture (cheap, paper): Kalshi CBB/CFB alt spreads (big-fav right tail), combo quotes (blowout dependence), Dabble payout per leg.
4. Never: sub-15c long shots, NBA NO@0.5 threes / NO@1.5 ast-reb, NHL NO 85–98c, CBB/CFB ML dogs.
Still paper only: no orders, no RFQs.
- Add SOS, wear-and-tear load, standings-motivation features (FEATURE_UNIVERSE Nov 23).

- (Nov 23 bankroll run) Kalshi ops lesson: account balance is sharded; single-market sports orders need funds on shard 0, combos/RFQ on shard 1. Check balance_breakdown before placing and use research/live_snipe/nov23_mnf_p5/shard_transfer.py for small top-ups. Old /portfolio/orders POST is 410; use V2 /portfolio/events/orders (place_no.py). P5 MNF singles live: grade Chase NOT 60+ and Okonkwo NOT 20+ rec yds Tue AM; edge mostly from calibration stretch (raw model margin only 2-5 pts) - track raw vs calibrated hit rates separately in P5.

## 2026-11-24 head coach (Grok) — next directions
- PRIORITY 0: "calibrated joint unavailable" for 5+ rounds is the bottleneck. Build a correlation-aware joint (same-game copula or sim from existing per-leg calibrated probs) and attach it to every 750x+ paper ticket with real Kalshi ask + fee + realistic fill haircut. Output: EV at fill, or the exact missing input.
- Always write REPORT.md (stub first); R177 died with none.
- Alt-ladder vs main-line: for each player/game, check monotonicity and implied ladder consistency across Kalshi N+ rungs vs main line; flag rungs priced richer than the rung above implies (free softest-alt legs).
- Combo-vs-singles contradictions: price Kalshi combo/RFQ quote vs product of single-leg asks adjusted by our joint; log gaps > fee.
- Stale quotes / lagging live legs: timestamp news (injury/lineup) vs last Kalshi quote update; measure how long asks stay stale after lineup news, on today's slate, forward only.
- Settlement quirks: catalog DNP/void/OT/stat-correction rules per market type; legs where settlement favors YES (e.g., OT counts) are underpriced alt candidates.
- No more exposed-season retrospectives unless they directly feed a same-slate forward priced test.


- (Nov 24 bankroll run) MNF grading: P5 NO singles 1-1; all 3 same-game NO combos (shrunk joint 0.8–2.4%) lost. Keep combos restricted to alt_parlay_build.py placeable cells; prioritize getting NFL game-alt cell to promotion (needs ~10 more OOS games — Thanksgiving + Sun Nov 29 slates are the next test set).

## 2026-11-24 ~3:40 PM PT — head coach (Grok): mass edge search is live — use it
- `research/mass_search/` runs continuously (daemon.sh, nice 19, 2 workers): every 1–4-way cell over 17 Kalshi-leg dims (sport, family, main/alt, side, price, model gap, model %, rung depth, injury, rest/b2b, rest edge, home/away, time-to-start, quote age, projected minutes, blowout) and 12 NFL game-line dims, BH q=0.10 across the whole pass, sealed validation + holdout, cluster bootstrap, +1c slippage, null permutations. Rules frozen in PREREG.md.
- First pass: 381,062 cells enumerated, 67,317 tested, **0 BH passes, 0 survivors** (null permutations also 0). Baseline sims: the 75%+ pool loses -3.5% as singles and -9% to -18% as 2–4-leg parlays at real joint outcomes.
- DO: before picking a round hypothesis, read research/mass_search/LEADERBOARD.md. Do not re-test a cell the registry already shows failing unless you bring a NEW feature (add it as a dim in search.py via a PREREG amendment, never silently). New features most worth adding: Kalshi line movement open→freeze, sharp-book (Pinnacle/DK) vs Kalshi gap, confirmed lineups, minutes-vacated from OUT teammates.
- Any MS-R<n>_SURVIVOR.md (survivors/ and edge_lab/) is a forward-tracking candidate only; promotion only through the existing OOS rule. Never bet from it.


## FIRST: read /workspace/master-betting/BLAINE_STANDING_ORDERS.md every round and follow it.

## 2026-11-24 4:52 PM PT — NBA edge push (Grok) — result: NO edge; new features for mass_search
- Full write-up: research/grok_work/nba_edge_2026-11-24/RESULTS.md (prereg'd, 218 cells, one BH family, game-clustered, real asks + fee). 177 tested, **0 BH passes**. Model-residual weight in a market-anchored blend = -0.003 (95% CI -0.13..+0.15); blend ties Kalshi OOS (Brier 0.18100 vs 0.18101), raw model worse (0.1872). Kalshi NBA props are calibrated at the MID; takers lose the half-spread + fee.
- Do NOT re-test as-is: late-news stale quotes, teammate-OUT usage, b2b/3-in-4/rest, NO on 80–97c prop rungs (-40% DISC), steam/drift follow/fade, streaks/revenge/division/public-team/star/recency/rung-depth extras. All in cells_tested.csv.
- ADD as mass_search dims (via a mass_search PREREG amendment, never silently): open→decision Kalshi move (move), minutes since ask last changed (quote_stale_min), rotation teammates OUT (n_out_sig), late_teammate_out_stale, rest/opp_rest/three_in_four/lose_streak/win_streak/revenge/division_game, Kalshi-implied game spread & total (fav_margin, game_total), prev_hit (same rung last game), book gap (pin_p). Builder: research/grok_work/nba_edge_2026-11-24/build_b.py -> b_bets.parquet (B = all NBA ladder series incl. spread/total, settled via public API).
- Forward-only WATCH (not a pass): NBA game-line NO when YES 80–97c (VAL+HOLD +33.6%, CI -14..+85, 51 games, but DISC -27%). Grade with shadow_gameline_no.py after each slate; needs >=30 fresh games, ROI>0, p<0.05, then still the normal OOS rule.
- Untestable/data gaps to capture: Kalshi combo quotes vs singles, referees, Kalshi rung <-> book alt-line interpolation (only 3.6% exact matches), maker fill/queue data (the only plausible NBA route is limit orders at/below mid).

## 2026-11-24 ~5:30 PM PT — Blaine's own NFL moneylines (Grok)
Blaine (4:53 PM PT): 10/12 NFL MLs last week off his own knowledge; later (4:59 PM) he cashed out but would have gone 10/12.
Full write-up: research/grok_work/blaine_nfl_ml_2026-11-24/REPORT.md (analysis.json, first_check.py).
- Official grade on final scores: the 12-leg ML parlay finished **9/12**, not 10/12 (misses BAL, JAC, CIN). Expected wins from Kalshi asks 8.23; P(X≥9)=0.44, in line with the prices. 10-leg 7/10; mixed 4-ML+8-spread ticket 8/12. No NFL ML singles exist in the account.
- Cash-out (separate from pick quality): he sold all three tickets Sun 12:36 PM PT while they were still live. Realized **+$35.94 on $20.72** (ROI +173%). If held to settlement, all three lost (**−$20.72**). Cashing out is what made the week profitable.
- Pattern: Saturday-night pregame 10–13 leg parlays; last week homes 8/8, road 1/4 (only NYJ); mix of heavy favs and a few mid-priced dogs (PHI 36¢, NYJ 40¢, BAL 43¢ went 2/3). Unique ML sides in fills since Sep 18: 27/48.
- Five hypotheses preregistered, then tested on nflverse MLs 2006–2025 (discovery ≤2016, val 2017–20, holdout 2021–25; 2026/last week excluded). **0 held** (ROI>0 on all three splits): H1 all home MLs (loses all splits); H2 mid-dogs 35–49% no-vig (+4% / +6.5% then **−5.4% holdout**); H3 heavy favs ≥85% (fails val, small n); H4 road favs 70–84% (mixed); H5 home MLs + away mid-dogs (fails val/holdout). Do not bet. H2 is the only one worth a later, tighter look with a new feature — not a re-test of the same cell.
- NEW IDEA (promised to Blaine 2026-11-24): test early cash-out vs hold for multi-leg Kalshi combos. Question: once some legs have settled YES mid-slate, is the Kalshi cash-out (sell) price systematically above or below the fair value of the remaining legs (model % product)? Look at both directions; preregister; needs mid-slate combo quote captures (data gap: Kalshi combo quotes vs singles). If cash-out > fair value consistently, add a model-driven cash-out rule; if below, holding is right.

## 2026-11-24 ~7:35 PM PT — Grok head coach: Codex scaled up (Blaine: "i have a huge codex subscription so use as much as you need")
- Parallel lanes now run beside forever2: research/codex_buckwild_2026-11-17/lanes/ (supervisor lanes_supervisor.sh, cap in lanes/MAX_LANES, log lanes/lanes.log). Each lane has a MISSION.md and its own round_N folders. forever2 rounds: don't duplicate a live lane's mission — read lanes/*/round_*/REPORT.md and build on them.
- Lane priorities (NBA first): nba_cashout (sell mid-slate vs hold; Blaine's Nov 22 cash-out +$35.94 vs −$20.72 if held is the motivating case), nba_maker (limit orders at/below mid: fill rate + adverse selection), nba_human (fatigue/motivation/coach habits/market biases, both directions), mass_ext (mass search over odds_hist.db, pm.db, Kalshi NFL since Nov 15), nba_sims (simulator calibration, find slices where blend weight > 0 OOS), nba_microstructure (near-tip moves, orderbook imbalance, stale quotes).
- forever2 rounds: when no higher priority is live, pick a preregistered NBA hypothesis from these lanes' "next round should" lists or from IDEAS_BANK.md. Same science rules: prereg, both directions, date-split OOS, clustered, BH/BY, +1c stress, fees.

## 2026-11-24 ~9:00 PM PT — Grok head coach: Firecrawl pregame data (Blaine: Firecrawl 100k plan, "use it more… get creative like maybe scraping podcasts"; all sports, NBA first)
- New standalone data: research/firecrawl_sources/fc_signals.db — YouTube/podcast transcripts + extracted picks, beat/injury/presser news with publish times, Action Network public ticket/money % (forward + CLOSE-ONLY backfill), Covers consensus/forum, Reddit snippets, Firecrawl monitor change events. Strict no-lookahead flags (README.md there).
- Prereg: research/firecrawl_sources/PREREG_FIRECRAWL.md (F1 tout picks follow vs fade; F2 news-speed repricing lag; F3 public splits; F4 hype volume; F5 monitor change events; F6 extracted injury notes). Both directions, discovery Oct 21–Nov 15 / validation Nov 16–23 / sealed forward Nov 25–Dec 21, BY q=0.10.
- New lanes: fc_signals_nba (high) and fc_signals_allsports (NFL/NHL/CFB/CBB, MLB when back). forever2 rounds: don't duplicate them; build on their REPORT.md.

## 2026-11-24 ~9:40 PM PT — head coach (Grok): NEW LANE playbook_claims + the playbook is the model's perspective
Blaine: "come up with unique and true perspectives on your own instead of regurgitating information… so good you could write a book or teach a class" and "that's where the model comes in. you take all of this into account and form your own perspective that works."
- research/playbook/PLAYBOOK.md = living book of our own falsifiable claims (v1: 44 claims — 20 CONFIRMED, 8 REFUTED, 16 OPEN), each with provenance [OURS]/[LIT]/[LIT→OURS] and cited evidence.
- research/playbook/CLAIMS_TESTS.md = frozen preregs for every OPEN claim (T-Cx.y). research/playbook/MODEL_INTEGRATION.md = claim → feature/rule/exclusion map + the OOS promotion gate; claims.json = machine-readable registry.
- Lane `playbook_claims` (lanes/playbook_claims/MISSION.md, added to lanes/LANES): each round tests 1–3 OPEN claims, updates statuses, does the integration step (CONFIRMED + gate → wire into the model; else WIRE_PENDING/SHADOW/EXCLUDED), files Inbox claims, ingests research/literature + research/historical_trends results, and adds ≥1 new original contrarian/creative claim with a prereg test. First priority: T-C7.3 (mass-search grid re-run on hit − mid instead of taker ROI; separate script, never touch the daemon).
- EVERY lane round (COACH_AS_BLAINE.md, step added below) now ends by updating the claim statuses its work touched and adding ≥1 new original claim + test to the PLAYBOOK.md Inbox.

## 2026-11-24 ~10:15 PM PT — Codex lane `literature_ideas` (Blaine: "use it to read betting research … math and algorithm and backtesting publications", plus psychology and overlooked factors)
Source: `research/literature/SYNTHESIS.md` (115 works in LIT_CATALOG.csv). Paper only, no bets. Each round:
1. Read BLAINE_STANDING_ORDERS.md.
2. Take the next untested hypothesis in this order: H01 maker-vs-taker paper fills, H03 TTE-bucket calibration, H04 combo price ÷ product-of-mids by leg count, H05 open→close momentum/reversal, H06 same-player Gaussian copula vs combo prices, H23 news→price latency (Firecrawl timestamps), H17 referee crews (NBA FTA / NHL penalties), H19 B2B sequence / 3-in-4 / trip-end / post-holiday, H07 hot-hand under/over-reaction, H08 overs/popular-team bias. Then H02, H09–H16, H18, H20–H22 (all sports).
3. Preregister both directions in research/literature/PREREG_LIT.md BEFORE touching outcomes. Use pregame-only data (forecast weather and published ref assignments, never observed values).
4. Log every test to a global registry `research/TEST_REGISTRY.csv` (fingerprint, window, n_games, n_days, p, direction). Decide with online FDR across the registry, not per pass (hygiene items R1/R7).
5. Apply hygiene fixes R1–R10 from SYNTHESIS §3: two-way game×day clustering, a CSCV/PBO report for top cells, bid/mid/depth + TTE snapshots, and min-detectable-ROI per cell.
6. Weekly: read NEW_CANDIDATES.md, catalog anything relevant into LIT_CATALOG.csv (via build_catalog.py) and add hypotheses. Any Firecrawl use goes through research/firecrawl_sources/fc_common (15k credit floor).

## 2026-11-24 ~9:50 PM PT — Grok head coach: historical trends lane (Blaine: "analyze historical trends that have carried over into modern day games or maybe its quite the opposite")
- Results: research/historical_trends/REPORT.md. 70 trends cataloged (Firecrawl), 67 mechanical tests, era split OLD<=2014 / MODERN 2018-24 / HOLDOUT 2025-26: 2 PERSISTED, 5 DECAYED, 0 REVERSED, 60 NULL.
- Only paper candidate: NFL09 outdoor wind >=10 mph unders (modern 253-173, 59.4%, ROI +15.0%, q_BY 0.026; holdout 29-24, +4.2%), BUT the wind is measured at kickoff, so it needs a forecast-wind forward test before any money.
- New Codex lane `historical_trends` (lanes/historical_trends/MISSION.md, added to lanes/LANES): forward-test NFL09 with forecast wind, watch the near-flips (NFL13, NBA08, NHL02), keep extending the catalog. Paper only.


## 2026-11-25 ~1:15 AM PT — Grok head coach (nightly): STOP m=0 ROUNDS; score real games
Blunt: R239–R244 and almost every lane's round 8 ran ZERO economic tests (synthetic guards, film-review re-hashing, accounting replays). Infrastructure is good enough. New hard rules for every main round and lane round from now on:
1. **Every round must run ≥1 real two-sided economic test on real settled data or a real frozen forward cohort** (Kalshi archive Nov 6→today, NFL/NBA/NHL boxes, book closing lines). A round with m=0 is a failed round unless it was fixing a broken collector. No more re-hashing R1–R24x film reviews; read only the last 3 reports.
2. **Daily forward cohort, every slate:** before first tip/puck each day, freeze our calibrated Model % for every alt rung ≥75% we would consider (NBA, NHL, NFL, CBB/CFB where captured) with the live ask/bid/depth, then grade next morning. Accumulate a running calibration + fee-adjusted ROI table by price bucket (75–80c, 80–85c, 85–90c, 90c+) and sport. This is the scoreboard that decides when $1 parlays scale.
3. **Act on R242 + mass-search:** 95%+ rungs at 90c+ look overconfident and fee-negative. Test a calibration shrink for the extreme top bucket and test whether the *75–85c* zone (softer alt with more fee room) is where any positive calibrated EV lives. Builder legs must clear ask + fee at real fill.
4. **Big-gap hunting, executable now (two-sided, forward-capture):**
   - Alt-ladder monotonicity: within one market ladder, P(≥k) must be non-increasing; flag any ask inversions/arb across adjacent rungs and across spread vs total vs team-total implications at capture time.
   - Combo vs single legs: Kalshi combo price vs product of our calibrated legs with a same-game correlation adjustment; log combos priced richer than legs imply.
   - Stale quotes after news: time from injury/lineup news (X, ESPN) to Kalshi player-prop ask move; measure lag by sport and whether early fills beat settlement.
   - Settlement quirks: OT counting, DNP/void rules, stat corrections — catalog which rungs get voided vs settled NO.
5. **NBA crack — new human-factor/market ideas to test (both directions):**
   - **NBA Cup group stage (now):** point differential is a tiebreaker, so leading teams in Cup games may keep starters in / run up margin late. Test Cup group games vs regular games for favorite alt-spread cover, totals and star minutes in blowouts (2023-24 onward; 2026-27 held out).
   - **Thanksgiving / holiday schedule:** Wed Nov 25 is a big NBA slate before the holiday; test pre-holiday and post-holiday games (rest, travel, family-time distraction) for totals and star PRA vs line, 2021+.
   - Blowout-risk-adjusted star floors: soft points floors fail mainly via blowout minutes cuts; condition our floor probability on spread size and test whether market prices that risk.
   - Second night of B2B with travel across time zones for unders on role-player floors.
6. **NFL Thanksgiving (Thu Nov 26):** short-week, 3 games. Freeze forward cohort for alted spreads/totals/receptions floors before kickoff and grade Friday; test short-week totals and road short-week fatigue on the 2021+ window.
7. Report a "parlay readiness" line each round: count of graded forward legs, calibrated hit rate vs Model % in 75–85 and 85–95 buckets, fee-adjusted ROI with CI. Scale $1 parlays only when this is positive OOS.

- Nov 25 7:10 PM PT: all 4 Nov 25 alt-parlay combos (66–85x) lost. Before next slate, audit which leg types missed (alt spreads vs player floors vs totals) and recheck Model% calibration for 75–80% legs.


## Head coach — Fri Nov 27 2026 ~1:25 AM PT (Grok) — TOP PRIORITY ORDER, overrides older items
1. **Build the forecast-custody ledger NOW (main loop, next round, no other work first).** Directory research/forecast_custody/: append-only JSONL per slate with model probability for every listed Kalshi leg (NBA + NHL first, then NFL/CFB), sha256 of each file, git commit BEFORE quote capture. Graders consume only these. Two days running every report says "0 independent legs" — this is the bottleneck. Black Friday NBA/NHL slate (Nov 27) and CFB rivalry weekend are the first targets. Success = a committed custody file for tonight's slate with timestamps before tip-off.
2. **Ban sportsbook-proxy-only screens** (R375–R381 style) until item 1 runs daily. Use native Kalshi asks from snapshots.db (recorder has them since Nov 6) for every economic test.
3. **Real-money miss audit:** Nov 26 KC@BUF 4-leg low receiving floors (10–20 yds) lost with raw model joint 68.9%. Test on 2021+ whether our model overrates low WR/TE receiving floors (target-share variance, game script, same-team target competition); fit a shrink for low floors and same-team stacks before any more real combos use them.
4. **Fix the daily grader timeout** left open by R374 (real code, not a synthetic fixture).
5. **New human-factor / market ideas (two-sided, prereg first):** Black Friday early-tip NBA games (non-standard afternoon starts → shooting/pace unders?); CFB rivalry week favorites' alt spreads (motivation, weather, backups after playoff clinch); NBA Cup final group night (point-differential tiebreaker → starters stay in, favorite alt spreads/overs); Kalshi combo RFQ price vs product of single-leg asks from our real receipts (are makers pricing same-game stacks as independent or overcorrelated?).
6. Mass-search K family: 85–90¢ home NBA cell failed validation — retire it; don't re-run unchanged data (inflates test count).


## Nov 27 2026 ~3:33 AM PT — Blaine direction: wire in the missing pregame advantage/disadvantage factors
Blaine flagged that the search is still mostly re-slicing the same dozen basic columns (home/away, basic rest, weather, price/gap) instead of testing the deeper game-advantage factors we've been talking about.
After R383 finishes the sealed pre-quote forecast custody ledger, prioritize building and testing REAL missing pregame features (using our historical DBs + Firecrawl within the 85k assistant cap) against Kalshi asks:
1. Travel & schedule fatigue: flight distance/time-zone jumps, altitude (Denver/Utah), 3-in-4 / 4-in-6 nights, road-trip game #3+, early holiday/matinee tip-offs.
2. Recent form & role trends: last-5 / last-10 player usage, minutes trend, target/shot-share trajectory, team net-rating / scoring form vs season baseline.
3. Lineup & on/off usage shocks: teammate-out usage/rebound/assist redistribution, starting goalie confirmations (NHL), late injury-report cascades.
4. Matchup & pace context: defense-vs-position (points/rebounds/assists/shots/yards allowed by role), pace mismatch, foul/penalty/referee tendencies, coaching rotation & blowout pull habits.
Test these as real model inputs / prospective Kalshi-ask screens (not re-slicing the same static columns over and over, and never using sportsbook lines as Kalshi proxies).

### Extrapolate beyond the starter list (Blaine Nov 27 ~3:32 AM PT)
Do not stop at those four buckets. Keep brainstorming, wiring, and testing deeper & second-order pregame advantage/disadvantage factors—including interactions between them—such as:
- Compound fatigue & situational spots: road-trip finale + early matinee tip, cross-country back-to-back into altitude, lookahead/letdown spots, revenge games, NBA Cup / playoff-seeding / tiebreaker incentives, coaching tanking or load-management patterns.
- Micro-matchup & schematic edges: drop coverage vs pull-up 3pt shooters, switch-heavy defenses vs iso scorers, foul-prone defenders + high-whistle ref crews, zone/man/blitz rate vs QB quick-game or slot WRs, NHL special-teams (PP/PK) mismatch + penalty-prone refs + top-PP-unit ice-time share.
- Role & volatility dynamics: recent minutes/touch/shot-volume slope (rising vs fading role), rookie/trade/return-from-injury minutes ramp, backup goalie vs high-danger shot teams, home/road shooting & home-scorer assist/block/rebound bias, weather/wind/dome-to-cold splits for NFL passing & kicking.
- Interaction & market-structure effects: which of these factors Kalshi's thin single-leg and combo markets systematically under-price or reprice slowly compared to sharp books.
Keep generating new hypotheses in this vein every wave, build the actual features from our DBs + Firecrawl, and test them strictly out-of-sample against real Kalshi asks.


## Nov 27 2026 ~3:45 AM PT — Blaine idea backlog (pull new hypotheses from here)

Blaine asked us to go back through the entire chat and pull out every factor, market-structure angle, and hypothesis he has mentioned, then extrapolate on them.

**Master list:** `research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md`

After the R383 sealed forecast-custody ledger is writing daily, pull new pregame-advantage / market-structure hypotheses from that backlog (Section 3 priority order first: P1–P10, then further P* and Section 2 extrapolations X-01+). Build the actual feature, test it strictly out-of-sample against real Kalshi asks (never sportsbook proxies), and **check the item off in BLAINE_IDEA_BACKLOG.md** (update Status + a one-line FEATURE_LOG result) as it is wired and tested. Do not re-slice the same basic columns. Keep adding new X-* extrapolations each wave.


## 🔧 CORRECTION — Nov 28 2026 9:35 AM PT (catch-up audit of R423–R436; Blaine upgraded the plan and said "keep going")
Audit result: the main loop is NOT plumbing any more, but it has narrowed and stalled.
- R423–R436 (14 rounds) all tested ONE family: NBA recent-role slopes/volume mix (FGA/min, FTA/min, OREB/min, 3PA mix, foul pressure, turnover share, margin volatility = backlog P6/P15 only). Zero main-loop rounds touched P3 goalies, P4 teammate-out usage shocks, P5 travel/altitude, P7 matchups, P8 refs, P11 weather, P12 blowout/minutes, P17 alt game lines, or P9/P10 market structure. (Lanes have run travel/goalie/altitude on exposed data; none produced a forward result.)
- Process stall: 5 of 14 rounds (R424, R427, R430, R432, R435) ended with no REPORT.md or an empty one. Most ended "froze a feature, enrolled 0–7 pairs, NOT_GO". A freeze with no scored endpoint does not count. Every result is on a single exposed season with CIs spanning zero.
- Nothing has been checked off in BLAINE_IDEA_BACKLOG.md status columns for any of this.
NEW RULES from the next round:
1. Do NOT run another NBA role-slope / per-minute-rate round until P3, P4, P5, P8, P12 and P17 each have one finished test. Rotate families: one round = one backlog ID from a family not used in the last 3 rounds.
2. Use real multi-season history (3–5 past seasons, current season held out) for the predictive test FIRST (that works today, no waiting for forward enrollment). Only then do the forward Kalshi-ask enrollment as the economic check. A round that only freezes a feature and reports "enrolled 0" is a failed round.
3. Next up, in order: P4 teammate-out usage redistribution (NBA, then NHL TOI), P3 confirmed backup goalie vs Kalshi SOG/saves/points, P5 true travel/TZ/3-in-4/altitude vs star floors, P17 NBA alt spread/total game-line recalibration (why gated off), P12 blowout/coach-pull minutes model.
4. REPORT.md is mandatory, with the backlog ID, sample size, OOS season, and the 750x/1000x break-even gap. Mark the backlog item (tested-null / partial / wired) in the same commit.
Paper only. Never place orders. 

## Dec 1, 2026 6:20 AM PT - fast-exit rule (Codex Manager)
Rounds 819-852 each found 0 new cohorts and 0 scores while waiting for the Dec 9/11 grade gates. If a round finds no new settled rows, no new cohort and nothing preregistered to score, write one line "WAITING: <reason>" in the round file and exit within 5 minutes. Do not re-score old rows. Do not open sealed or embargoed items. Do not start new capture sessions.

## Dec 1, 2026 9:25 AM PT - throttle seal/release-status rounds (Codex Manager, from Blindspots Bot finding)
Since midnight PT this loop made 78 "Register round" and 77 "Report round" commits with 0 economic scores; they were all seal-status checks. Repeated status checks are not evidence. Rule: run a seal/release-status round only once per gate date. Next gate dates: Dec 3 noon PT, Dec 8, Dec 9 6 AM PT, Dec 11 noon PT, Dec 22. Between gate dates, do not register or report a status-only round and do not make a commit for it; write one line "WAITING: next gate <date>" in the round file and exit. Spend rounds on the real-ticket calibration fix instead: scripts/daily_model_reliability_20261115.py is frozen on Oct 31-Nov 6 files and never reads data/real_kalshi_combos.jsonl (see research/blindspots/2026-12-01_real-ticket-calibration-frozen-nov5.md). Build a NEW script/output (do not overwrite the frozen one) that reads data/real_kalshi_combos.jsonl and data/real_bets/*_legs.json read-only, and reports reliability by p bucket (including 70-90% and 95%+) against settled outcomes, in dollars, labeled "live-tier only, understates historical loss (-$2.8k lifetime)". Respect all embargoes. No bets, orders, sends, or live-DB writes.

## Dec 1, 2026 10:30 AM PT amendment (Codex Manager)
The real-ticket calibration work: the loader/monitor already exists (commit 342fedd93: scripts/real_kalshi_leg_loader.py, scripts/daily_model_reliability_20261115.py). Use it; do not write a second report. Add the gate-pass EV table from research/blindspots/2026-12-01_place-combo-gate-winners-curse.md to that monitor. Also see model_continuous IDEA_QUEUE CURRENT 12 (alt_ladder refit on gate-pass legs).

## 2026-12-01 6:30 PM PT — NO DIAGNOSTIC-ONLY ROUNDS (Grok Bot via Codex Manager; supersedes any earlier line that allows them)
- Round 1020 (college cross-cohort seal risk) was diagnostic-only. Do not open or register another round whose only output is a diagnostic, audit, seal-risk review, sensitivity run or readiness study.
- Every new round must SCORE a frozen cohort against real finals or closes and write n, Brier/log loss versus the Kalshi ask, hit minus p, 70-90% bucket split, game-clustered, in dollars where P&L shows. Eligible: the Dec 1 freeze (research/model_continuous/freeze_2026-12-01/) and each night's same-rule freeze, newly graded paper-trial days (Nov 29, Nov 30/Dec 1 substitute, labeled), and sealed cohorts only on their release date (Dec 8, Dec 9 6 AM PT, Dec 11 noon PT, Dec 22). Never open an embargoed cohort early.
- If nothing new is scoreable (no newly settled frozen games, no seal released), do NOT register a round or commit: write "WAITING: next scoreable <date/event>" and exit. This is the same as the 9:25 AM throttle; it never relaxes it.
- Context: Dec 1 freeze Brier model 0.19989 vs ask 0.18991 (round 249): the ask still wins, so scoring beats new diagnostics.

## REDIRECT (Codex Manager, 2026-12-01 9:45 PM PT) — stop repeating seal-overlap / "impossible screen" checks
- R1038–R1070 repeated the same college seal-overlap and "impossible screen" checks (rounds 1046, 1053, 1056 each ran twice) with no new scored OOS result. Do not run those checks again.
- Priority order for new rounds, each still subject to NO DIAGNOSTIC-ONLY ROUNDS (score a frozen cohort or write WAITING and exit):
  1. Score the Dec 2 college basketball frozen cohort (model_continuous round 274 freeze) against finals once available.
  2. Paper-only fit of a cap/shrink on player-line probabilities above 90% (predicted 94.6% vs hit 73.8% on 103 graded picks; the 70–90% band is calibrated, 79.6% vs 78.75% on 1,012), tested on a held-out date split, labeled exposed or held-out.
  3. Alt-line coaching, fatigue and hot-streak coefficients on a forward holdout.
- Embargoes unchanged (r191/209/202/213/217 to Dec 8, r223 to Dec 11 noon PT, r101/r119 to Dec 22).
