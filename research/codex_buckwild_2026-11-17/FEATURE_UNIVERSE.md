# Feature universe to test (Blaine, Nov 22 2026 9:06 PM PT: "think of literally everything, experiment and test")
Rule: preregister each, backtest with game-clustered CIs on real Kalshi/book prices after fees, forward-test, keep only OOS winners. Log every test (win or lose) in FEATURE_LOG.md so nothing is retested blindly. Prioritize features that move NO-rung (high-threshold) hit rates.

## Game environment
- Blowout probability from spread/total; starter minutes/snaps lost in garbage time; 4th-quarter benching
- Play-type mix by script: run rate when leading, pass rate when trailing, pace changes, timeouts/clock
- Weather (NFL): wind speed/gusts, precipitation, snow, temperature, dome vs outdoor, altitude (Denver)
- Pace/possessions (NBA), shot volume/Corsi environment (NHL), plays per game (NFL)
- Officiating crew tendencies (fouls/FTs, penalties, power plays)
- Venue: home/away splits, surface (turf/grass), arena effects

## Schedule & fatigue
- Rest days, back-to-backs, 3-in-4, road trip length, time-zone shifts, west-to-east early games
- Byes: off a bye / before a bye; short weeks (TNF), long rest after MNF
- Lookahead/letdown spots, rivalry games, playoff-race motivation, tanking/rest late season
- Travel distance and altitude

## Personnel
- Injuries: player status and minutes restrictions, return-from-injury ramp, teammates out (usage redistribution)
- Opponent injuries: missing CBs/edge rushers/rim protectors/goalies
- Starting goalie (NHL), starting QB, offensive line injuries, lineup/rotation changes, new coach/coordinator
- Depth-chart and snap-share trends, role changes, trades

## Matchup specifics
- Defense vs position, coverage scheme (man/zone), shadow corners, pressure rate vs OL pass block
- Pace-adjusted opponent allowed rates, recent defensive form vs season
- Player vs team history (small-sample, shrink hard)
- Target/usage share, air yards, red-zone share, TOI and PP unit, shot attempts

## Market & pricing
- Line movement and steam, opening vs current, stale Kalshi rungs after news
- Ladder coherence: rung vs main line vs neighbors (monotonicity, implied distribution shape)
- Kalshi vs sharp books divergence; favorite-longshot bias by price bucket
- Public bias on stars/overs; time-of-day quote quality; liquidity/spread
- Settlement quirks: DNP/void handling, OT, stat corrections

## Statistical/math methods
- Distribution choice per stat (Poisson, negative binomial, zero-inflated, skewed) for tail rungs
- Bayesian shrinkage, empirical-Bayes priors by role, recency weighting/half-life tuning
- Correlation modeling within games (copulas) for combo pricing
- Calibration: isotonic/beta/temperature, shrink-toward-market blends by sport/price
- Ensembles, gradient boosting, quantile regression for thresholds
- Kelly sizing variants, ticket construction optimization (leg count vs EV vs variance)

## Game-line markets (Blaine Nov 22 9:07 PM PT)
- Build/test models for moneylines, spreads (incl. alt spreads), game totals (incl. alt totals), team totals over/under, 1st-half/period lines, for NFL, NBA, NHL (our model has no NFL spreads/totals yet; top gap)
- Inputs: team ratings (Elo/efficiency), pace, injuries/rest/travel/weather, market lines and movement; compare to Kalshi game markets after fees
- Test cross-market consistency: team totals vs game total vs spread, player props vs team totals

## Correlation & "safer together" (Blaine Nov 22 9:11 PM PT)
Goal: find leg sets whose JOINT hit rate beats the price Kalshi's combo makers charge (they may over- or under-estimate correlation).
- Positively correlated NO legs in the same game script: e.g., blowout -> starters sit -> NO on both teams' star high rungs; low-total/bad weather -> NO on QB pass yds + WR rec yds + game over.
- Hedge-shaped combos: legs that cover each other's failure modes (QB NO high pass yds + RB rushing in a run-heavy script).
- Game-line + prop consistency: favorite covers + underdog QB high pass yds NO? (trailing teams pass more: measure).
- Measure realized pairwise/joint hit correlations from settled data by pair type (same team, same game, opposing players, prop vs game line), then compare to the combo price implied correlation (fill price vs product of legs). If makers price correlation as independent for some pair types where it's actually positive, the combo is underpriced: that's the edge.
- Copula/simulation-based joint pricing for tickets; choose leg sets maximizing joint hit prob per unit of payout.
- Same-game parlays that FILL well (not NHL unders): find which same-game pair types makers price near independent.

## Blind spots (things not yet modeled)
- Minutes/snap distribution tails (foul trouble, injury mid-game, ejection), coaching rotation habits
- Late scratches after placement; QB/goalie changes; pitch counts of usage after long OT games
- Stat-scoring quirks (official stat corrections, how Kalshi settles DNP/partial games)
- Market microstructure: when quotes are stale/thin (overnight, early morning), maker inventory skew
- Our own execution: fill haircut by time of day, RFQ quote count, leg ordering
- Regime changes: trades, new coordinators, mid-season role shifts; early-season data sparsity

## Weather/environment — test BOTH directions (Blaine, Nov 22)
- Never assume bad weather = under. For each stat type, estimate direction + size of weather effect (wind mph, precip, temp, dome/roof) on held-out games.
- Hypotheses to test: wind/rain -> pass yds/long rec/FG long DOWN; rush attempts, RB carries, RB/TE short receptions, time of possession, possibly kicker XP/FG attempts UP; snow games sometimes OVER (defenders slip, big plays); cold alone ~null; dome = control group.
- Market angle: books/Kalshi may over-adjust totals for forecast weather -> overs value when forecast overshoots realized conditions; check forecast vs actual at kickoff.
- Correlated scripts both ways: bad-weather run-heavy stack (QB pass NO + RB rush YES/floor) vs shootout stack.

## SCIENTIFIC METHOD RULE (Blaine, Nov 22 — applies to EVERY idea)
- Never assume a direction. Every hypothesis is stated two-sided (could push over OR under, up OR down) with the competing mechanisms written out.
- Preregister before testing: metric, direction-agnostic test, sample, held-out window, pass bar (lower bound > 0 after fees at real fill prices).
- Test on out-of-sample games only; report effect size + confidence interval, including nulls. Log every test (wins and nulls) in FEATURE_LOG.md.
- Control for confounders (game total, spread, pace, role, dome/home) and multiple testing (many ideas -> stricter bar / holdout replication).
- Only promote what replicates on new games; the market decides, not intuition.

## Blaine Nov 22 — recent form, volume, play tendencies, LINEUP MATCHUPS (likely underrated)
- Recent form: time-decayed weights (test half-lives 2/4/8 games) vs season mean; test whether form is signal or noise per stat (could mean-revert -> fade hot streaks). Two-sided.
- Opportunity/volume: projected team plays (pace, neutral-situation pace, script from spread), player snap/route share, target share, usage rate, minutes projections; changes when teammates are out.
- Play-type tendencies: pass rate over expected, play-action rate, screen rate, deep-shot rate, RPO, red-zone run/pass split, NBA pick-and-roll/iso/transition frequency; vs opponent defensive scheme (man/zone, blitz rate, drop coverage).
- LINEUP MATCHUPS (priority): WR vs likely CB (shadow coverage, CB injuries, slot vs outside), OL vs pass rush (pressure rate), TE vs LB/S coverage, NBA player vs primary defender / lineup on-off, NHL line matchups and D-pairings, opponent backups in for injured starters.
- Interactions: matchup x weather, matchup x script, volume x efficiency.

## GRANULAR MATCHUP FEATURES (Blaine Nov 22 — get super granular, all sports; test two-sided)
NBA: height/wingspan/weight differential vs primary defender; dominant hand (lefty drivers vs defenders' strong side, left-side shot charts vs opponent weak-side help); speed/age mismatch; defender foul rate (FT attempts); rim protector on/off (opp paint FG%, rebound chances); switch-heavy vs drop coverage vs PnR ball-handler; opponent 3PA allowed by zone (corner vs above-break) vs shooter's zones; rebounding: opp box-out rate, height of frontcourt, long-rebound rate from opp 3PA; back-to-back legs (late-game shooting decay); ref crew foul tendencies.
NFL: WR height/speed vs CB height/40 time; CB handedness/side (left vs right outside, slot); press vs off coverage vs WR release; route tree (slants/go/out) vs coverage shell (Cover 1/2/3/4); TE vs specific LB/S coverage grades; OL pass-block vs EDGE pass-rush win rate per side (LT vs RE); QB under pressure splits; RB vs run-defense gap (A/B/C gap tendencies); turf vs grass; kicker vs wind direction/stadium.
NHL: shooter handedness vs goalie glove/blocker side; goalie weakness zones; line matchups (last change at home); D-pair vs forward line speed; faceoff-man handedness vs opponent C (draw side); PP unit vs PK aggressiveness; rink effects (shot-count scorer bias by arena).
MLB (if added): batter/pitcher handedness platoon, pitch-mix vs batter whiff by pitch type, umpire zone, park + wind.
Tennis/other: surface, handedness, serve vs return matchup.
Method: build each as feature, shrink hierarchically (small samples!), test interaction effects OOS, multiple-testing control.


## Round 135 — additional testable blind spots (two-sided; novelty unverified)
- Flexed divisional schedules can change rest imbalance and price capture windows.
- Coaching turnover between division meetings can change tactical familiarity.
- Quarterback turnover between meetings can alter the value of defensive preparation.
- Time of publication of a roof decision can differ from the recorded game-time roof.
- Overtime rule changes can alter integer scoring tails and settlement comparability across seasons.


## Round 166 candidate blind spots

Status deletion, quote disappearance, slot catch-up bursts, team/name alias collisions, and news-source publication delay can manufacture apparent injury-price effects. See [R166 drill](round_166/PREREG.md).

## Round 183 additional testable blind spots

- Per-contract fee rounding may reverse the apparent rank of multi-leg opportunities; batching fee rules could reverse that effect.
- Native NO ask depth may be absent even when a complementary YES bid exists; venue schema changes can instead make one side appear missing.
- Player ticker token reuse across simultaneous events can create phantom nested pairs; strict event scoping may also reject valid renamed players.
- Different settlement treatment for voids or postgame corrections may break a nominal nested hedge; identical official rules may make it valid.
- Scheduled-tip changes between captured schedule and venue data can turn apparent pregame quotes live; early schedule padding can instead remove useful coverage.


## R189 potential blind spots (2026-11-24)

# Potential blind spots

- Positive-game weighting changes the implicit marginal population.
- Selected player pairs overrepresent high-leg-count games.
- Repeated orderbook indications are not simultaneous executions.
- Conditioning on graded, active players can change fair-value settlement.
- One nightly slate can share a pace or schedule shock across games.

These are testable concerns, not verified novel features.


## Round 227 blind spots — hypotheses only

- Risk of both legs losing in middle when apparent nested-rung price gap widens.
- Uncertainty in threshold rule revisions across adjacent ladders.
- Tournament neutral-floor crowd composition and pace, either direction.
- Successive quote observations that conceal intra-sequence book changes.
- Holiday travel delays affecting early and late game pace differently.

Each needs separate prospective controls and OOS validation; no feature is promoted.


## Round 228 — schema and settlement blind spots

# Five blind spots

- Scorer assignment revision timestamps.
- Player collisions after roster transactions.
- Empty-net goalie relief void semantics.
- Integer strike push-versus-void differences.
- Period boundary treatment for overtime shots.
- Correlated stat corrections across same-game legs.


## Round 243 blind spots, Nov 25 PT

# Candidate blind spots

- Score parity at combined total and margin thresholds.
- Exchange market cancellations that are asymmetric across game, spread, and team total.
- Inventory responses that individually finish within five seconds but include older server-side quote states.
- A late schedule revision changing event-to-series mapping.
- Multiple contract fee rounding rather than one combined fee.

These are proposed risks; novelty and economic impact are unverified.



## Round 246 candidate blind spots, logged after testing

Five candidate data-quality or mechanism gaps, novelty unverified: (1) team flights departing on a different local calendar date; (2) local tip-date versus Eastern provider date around midnight; (3) holiday-eve league schedule compression inducing cross-game outcome dependence; (4) venue parking or access restrictions changing arrival timing; (5) provider total odds transmitted without the timestamp of the underlying book. None measured or asserted predictive.


## Round 249 — prospective extensions


- Holiday host obligation load may change without travel; measure using a pregame proxy, not after-game interviews.
- Cross-midnight hotel checkout timing may create asymmetric pregame rest; obtain as-issued itinerary evidence.
- Referee travel into holiday hubs could affect whistles in either direction; require pregame crew assignment.
- Asynchronous market expiry during postponement can alter complementary side settlement; authenticate both rule books.
- Holiday maker-depth replenishment may differ by price side even at the same spread; capture sequential depth with clock bounds.

## Round 267 — candidate blind spots (novelty not verified; not model inputs)

1. The effective number of independent game-day shocks after expanding legs into pairs.
2. Share of all same-game pairs attributable to the single most concentrated slate.
3. Sensitivity of joint-edge diagnostics to a joint fee-grid discontinuity.
4. Difference between pair-weighted and unique-leg-weighted marginal calibration.
5. The fraction of same-game pairs with mechanically nested settlement events.

These were recorded after the analysis, contrary to the coach process; none informed selection. They are untested ideas, not established features or edges.



## Round 305 — proposed factors (unverified novelty)

Scorer correction time versus quote receipt; stadium-axis forecast error; referee substitution timing; combo fee rounding by contract count; quote restart/cancellation sequence after outages. Each needs a timestamped prospective input, competing direction, preregistered OOS test and multiplicity control before use.


## Round 482 candidate factors (untested beyond cited work)

- Persistent missing shooting share × prior bench scoring share: developmental winner replay in R482; not confirmed availability or a promoted input.
- Official crew travel burden × same-day foul discrepancy: two-sided, requires assigned-crew and travel timestamps.
- Linked weather systems × multi-game pass-floor miss dependence: two-sided, needs forecast vintages and actual combination prices.
- Returning-goalie layoff × penalty-kill workload: two-sided, requires confirmed lineups and shot markets.
- Native ladder timestamps × apparent rung inversion lifespan: two-sided, needs synchronized depth and settlement rules.

## R483 additional factor candidates — OPEN
- Prior within-state Q4 starter minutes with state-specific source coverage; test roster/coach stability as a moderator.
- Lopsided-game Q4 starter usage split into winning and trailing states; test whether signed script transfers to player floors.
- Player share of team Q4 minutes when the prior rotation pulls early, conditional on independently confirmed participation.
- Time since coaching change as a decay factor for historical rotation behavior.
- Difference in state-specific measurement coverage across seasons as an explicit transportability diagnostic.

Each needs an independent forward preregistration and exact venue price/settlement; none is a proven edge. [Round 483](round_483/REPORT.md).

### Round 488 additional hypotheses — unvalidated

- Missing-volume duration interacting with replacement-player opportunity volatility.
- Absence persistence interacting with different opponent defensive rebounding profiles.
- Pre-game crew-change announcement latency versus foul-sensitive props.
- Back-to-back eastward travel interacting with local tip time and lineup confirmation.
- No-entry settlement differences interacting with nested player ladder pricing.

All directions remain open; each needs its own prospectively frozen eligibility, native price, settlement and multiplicity plan.

### R504 blind spots for future forward tests

- Player perimeter role × opponent missed-three volume: test rebounding in both directions; R504 is exposed development only.
- Opponent missed-three concentration × player defensive location: distinguish shot share from actual rebound position.
- Whistle propensity × drive attempts × substitution habits: foul shots and early foul trouble may pull in opposite directions.
- Goalie rebound allowance × opponent rebound-shot share: opportunities and pull risk may offset.
- Prequote availability revision × unchanged book age: test lag against informed cancellation using timestamped receipts.
- Target-concentration × same-team floors: limited touches and shared game script may shift joint miss risk in either direction.

### R519 additional blind spots — future hypotheses, untested

- Signed lead versus deficit combined with player-specific substitution timing, distinct from final absolute margin.
- Coach change and midseason roster turnover as decay weights on old substitution tendencies.
- Garbage-time lineup continuity interacting with lineup-specific offensive possession share.
- A player's minute recovery after prior early foul trouble interacting with the next opponent's foul-drawing rate.
- Injury-news revision timing versus stale exact-rung displayed depth, with cancellations treated as unobserved fills.
- Unequal halftime or third-quarter lead reversal frequency as a source of error in full-game margin proxies.

Each needs pregame custody and a separate two-sided prospective test. These candidates were recorded after the R519 replay; they were not tested in it.

### Round 538 — additional testable factors

- Creator vacancy × rebound floors: potential missed-shot and pace channels; prior absence proxy tested in R538 and failed its developmental gate.
- Rebound-leader vacancy × remaining teammates' assists: transition opportunity versus weaker screening; untested here.
- Creator return × teammate rebound chances: shooting accuracy versus possession volume; untested here.
- Official stat-correction timing × quote repricing: asynchronous market adjustment versus no executable depth; untested here.
- Crosswind direction × kicker footedness: directional accuracy versus adaptation; untested here.
- Market quote grid rounding × per-contract fee near a price update: apparent spread versus executable cost; untested here.

### R570 additional blind-spot candidates (unvalidated; novelty unverified)

1. Transition-specific opponent three-point yield per turnover, with timestamped play types.
2. Change in late-game opponent intentional-foul policy against a high-free-throw team.
3. Backup center availability interacting with opposing interior pressure in short-week NFL.
4. NHL goalie pull policy interacting with opponent empty-net finishing.
5. Synchronized visible-depth evaporation before lineup-news publication.

Each requires point-in-time sources, both-direction preregistration and a native-price forward test; none is promoted.

### R571 — proposed follow-on factors (unvalidated)

1. Confirmed prequote crew replacements and time to native ask repricing.
2. Prior official-by-opponent foul-commitment interaction, controlled for schedule.
3. Crew foul dispersion × team foul-risk depth.
4. Official assignment changes × third-quarter foul-trouble minutes.
5. Defensive foul draw mismatch × scorer attribution and final settlement.

All are two-sided open hypotheses, not promoted factors. R571 tested only a crew mean × team-foul differential proxy; see [report](round_571/REPORT.md).


### Round 617 — additional factors for prospective work

- Arena sequence distance × B2B (tested-null on exposed historical scoring floors; see round_617).
- Quote halt duration after injury news × depth replenishment (unvalidated).
- Goalie-pull timing × opposing points joint (unvalidated).
- Live scoreboard correction delay × crossed milestone price (unvalidated).
- Common missed-shot shocks × teammates' rebound-floor dependence (unvalidated).
- Forecast wind revision × receiver route depth (unvalidated).


### Round 618 — additional research factors, not validated

Potential factors: gap between public publication and first recorder receipt; goalie-confirmation source corrections; native per-side depth loss at reopening; news arrival relative to scheduled puck drop; and cross-provider game-identity confidence. These may increase, decrease or leave price errors unchanged. They remain prospective ideas, with no measured market effect. See [round 618](round_618/REPORT.md).

### Round 685 — additional factors for future research

- Pregame wind-forecast revision × long-kick attempt history.
- Verified holder replacement × outdoor kicker distance profile.
- Clock-management choice × kicker long-range opportunity.
- Stadium-end direction × independently timestamped forecast gust shifts.
- Injury-news depth withdrawal × quote refresh.

All directions remain open; distinctiveness across the program is unverified. The archived-game wind proxy failed its fixed developmental gate; [report](round_685/REPORT.md).

### Round 734 — additional candidate factors (novelty versus full archive unverified)

- Adjacent-game top-five minute-rank continuity × non-top-five scoring share (tested in R734, null).
- Recency of top-five rotation replacement × opponent turnover pressure (unverified).
- Official assignment changes near tip × short-rotation foul exposure (unverified).
- Native quote age × depth imbalance immediately after clustered lineup news (unverified).
- Live milestone correction frequency × exact settlement-stat lag (unverified).
- Same-venue series × shooting-role turnover (unverified).


### Round 735 — candidate blind spots

- Altitude venue × away compressed recovery (arena proxy; not confirmed travel).
- Prior high-altitude acclimatization × current altitude.
- Postponement-driven rescheduling × quote persistence.
- Overtime tail × portfolio of same-game unders.
- Team floor aggregate × participation-rule mismatch.

Candidates are hypotheses, not verified edges.

### Round 739 — candidate blind spots (unverified)

Player steal attribution by venue; opponent turnover concentration by ballhandler; coach rotation after defensive fouls; late scorer corrections against live milestone depth; opponent substitutions during high-steal-player bench minutes. Each requires a separate timestamped two-sided protocol and is not an established edge. See [coaching prompts](round_739/COACH_PROMPTS.md).

### Round 743 — proposed blind spots (novelty unverified)

Substitution timing after whistles; disagreement among pregame wind forecasts; native depth cliffs and partial-fill risks; overtime-specific co-settlement; early listing followed by late injury disclosure. These are hypotheses, not tested edges. [Coaching board](round_743/COACH_PROMPTS.md).


### Round 763 — proposed feature variants (novelty unverified)
- P5: previous top-five minute concentration × next-day venue displacement (tested-null in exposed development; [report](round_763/REPORT.md)).
- P5: eastward time-zone jump × rotation concentration (unmeasured itinerary; untested).
- P12/P5: prior overtime × rotation concentration × compressed travel (untested).
- P3: goalie change × rebound-heavy shot quality (untested).
- P10: native quote-depth withdrawal after confirmed goalie announcement (untested).


### Round 765 — five blind spots to test prospectively
Scorekeeper shot-recording drift; score-state-dependent goalie hook thresholds; rebound direction × shooter handedness; time from actual goalie confirmation to quote; opponent shot-location mix × goalie strengths. All are unvalidated, two-sided hypotheses, not pipeline features. See [coaching notes](round_765/COACH_PROMPTS.md).


### Round 766 — further candidate factors

Scoring volatility × opponent turnovers; scoring regime × opponent lost possessions; overtime exposure × reserve depth; quote depth withdrawal × injury announcement; same-team floor × ceiling settlement compatibility. These are hypotheses, not verified effects. The first fixed test is NOT_GO on exposed history; see [report](round_766/REPORT.md).


### Round 782 — candidate factors for future timestamped testing

Candidate blind spots, with novelty unverified: last-game non-modal goalie start × opponent shot volume; rebound direction × shooter handedness; previous goalie hook history × score-dependent shooting; lineup news publication-to-depth disappearance; overtime rule compatibility for already-crossed totals. Only the first was tested here, as a historical proxy; none is certified.
