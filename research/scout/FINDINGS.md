# Scout findings — 2026-11-28 (Saturday, first research sweep)

Logged ~7:15 PM PT (America/Los_Angeles). Scout only: no bets, no model-code edits, no live DB or daemon touches.

**Standard applied:** BLAINE_STANDING_ORDERS.md “Thinking & answer standard for ALL bots” (commit 5778f067e, Nov 28 6:59 PM PT). Every number and URL below was checked in a repo file or a page opened this sweep. If I did not independently verify a claim, that is stated. Confidence is high / moderate / low / unknown on each hypothesis.

**Do not re-test as “new”:** `research/historical_trends/` already ran 67 mechanical close-price tests. 60 were NULL. The only sports-betting PERSISTED result is NFL09 (outdoor wind ≥10 mph unders). Classic home-dog, short-week ATS, rivalry-ish November CFB unders, fade-road-B2B ATS, and most “situational” folklore are already dead at the close. New hypotheses below are either Kalshi-microstructure, props/timing versions of open backlog items, or a tight extension of NFL09 — not a rerun of those ATS tests.

## Weekend slate (verified)

### NFL Week 12 (ESPN schedule, https://www.espn.com/nfl/schedule/_/week/12/year/2026/seasontype/2)

Holiday games are already final. They are **not** on Sunday’s slate (this was checked, not assumed):

- Wed Nov 25: GB @ LAR, final LAR 26–13
- Thu Nov 26: CHI @ DET, final CHI 39–35; PHI @ DAL, final PHI 39–38; KC @ BUF, final BUF 13–10
- Fri Nov 27: DEN @ PIT, final PIT 27–5

Sunday Nov 29, 2026 (times ET; DraftKings lines as shown on that ESPN page at scrape time — not closes):

- 1:00 PM: NO @ CIN (Paycor, outdoor) CIN -9.5 / 48.5; NYG @ IND (Lucas Oil) NYG -5.5 / 41.5; NYJ @ MIA (Hard Rock, outdoor) NYJ -5.5 / 39.5; ATL @ MIN (U.S. Bank, dome) MIN -6.5 / 41.5; TEN @ JAX (EverBank, outdoor) JAX -14 / 48.5; BAL @ HOU (NRG/Reliant, retractable) HOU -6.5 / 47.5
- 4:05 PM: NE @ LAC (SoFi, indoor) NE -3 / 35.5
- 4:25 PM: WSH @ ARI (State Farm, retractable) WSH -6.5 / 41.5; SEA @ SF (Levi’s, outdoor) SEA -1.5 / 41.5
- 8:20 PM: LV @ CLE (Huntington Bank Field, outdoor) CLE -6 / 38.5

Monday Nov 30, 8:15 PM ET: CAR @ TB, TB -3 / 43.5

Injury notes from the ESPN injuries page excerpt (https://www.espn.com/nfl/injuries), not a full official IR PDF: Danielle Hunter (DE) and Brevin Jordan (TE) ruled out for Houston vs Baltimore; Derek Barnett (DE) ruled out for Cleveland vs Las Vegas (SNF); Austin Barber (OT) questionable for Cleveland. Yahoo Sports trending module on a page opened this sweep also headlined that the Falcons released Tua Tagovailoa; I did not open a standalone confirmation article. ATL plays at MIN on Sunday — treat as a possible instance of the already-logged NFL-QB-CHANGE idea, not a new hypothesis.

No kickoff wind forecasts were scraped. Outdoor Sunday sites where NFL09 *could* apply if forecast wind is ≥10 mph: Paycor, Hard Rock, EverBank, Levi’s, Huntington Bank Field. I do not know Sunday’s wind.

### NBA (Sat night / Sun)

PHI @ HOU, Saturday Nov 28, 7:30 PM CT (5:30 PM PT) at Toyota Center, NBA TV. As of this write-up (~7:15 PM PT) that tip is already ~1.75 hours in the past — do not treat it as an unstarted market.

Source: Laci Watson, Roundtable / Yahoo Sports, updated Sat Nov 28, 11:34 PM UTC, https://sports.yahoo.com/nba/articles/updated-rockets-vs-76ers-injury-233443268.html, citing the official NBA 6:00 PM ET injury report PDF `Injury-Report_2026-11-28_06_00PM.pdf`. Listed OUT: Houston — Steven Adams (right patellofemoral pain; downgraded from questionable Saturday). Philadelphia — LeBron James (low back/sciatica management), Joel Embiid (right foot plantar fascia management), Jaylen Brown (left hamstring management; second straight game missed), Dean Wade (left hamstring management), Dominick Barlow (low back management; started and scored 12 on Friday), Ariel Hukporti (right Achilles, season). KCP questionable (left hand). The article states, attributing NBA.com, that neither James nor Embiid has played both games of a back-to-back this season; I did not open that NBA.com article to re-check the season-long pattern. Scoring averages in the article: Brown 21.4, Embiid 20.0, James 17.4, Maxey 25.3. Frontcourt remark in the article: with Embiid, Barlow, and Hukporti out, Nurse is left with Adem Bona and Tacko Fall as his only true centers, “combined for under three points a game.” Houston 14-5 (9-1 at home per the article); Philadelphia 16-4.

A Celtics Wire snippet said both Boston and San Antonio would be on the back end of a back-to-back for a Celtics @ Spurs game, but the title dated it 11/29 in one listing and 11/28 in another. I did not confirm tip time or that both teams were actually on a B2B. Treat that game as unverified.

### NHL (Sat)

DailyFaceoff starting-goalies page for Nov 28 (https://www.dailyfaceoff.com/starting-goalies) excerpt said **25 of 26 confirmed**. Edgehalla’s Nov 28 page (https://www.edgehalla.com/nhl/starting-goalies/2026-11-28), in a different snapshot, said 13 games and only **5 of 26 confirmed**. Those two figures conflict; I did not take a clean, fully parsed dump of either page. Named starters that appeared in the DailyFaceoff excerpt: Jakub Dobes (MTL @ VGK), Dustin Wolf (CGY @ NYR), Joonas Korpisalo (NYR vs CGY), Connor Hellebuyck vs Winnipeg, Ilya Sorokin (NYI @ PHI), Lukas Dostal (ANA @ LAK). Edgehalla’s excerpt labeled Hellebuyck and Dostal “B2B Confirmed.” I did not independently verify the B2B flags against a schedule.

### CFB — Rivalry Week, Sat Nov 28

Final regular-season Saturday (SI, CBS Sports, FBSchedules). Lines below are DraftKings lines as printed in the SI rivalry-week schedule (https://www.si.com/fannation/college/cfb-hq/schedules/college-football-today-rivalry-week-scores-top-25-games-watch-now), all times ET.

Already final per CBS Sports live updates (https://www.cbssports.com/college-football/news/college-football-live-updates-scores-week-13-schedule-2026/live/): No. 4 Notre Dame 52, Syracuse 17 (line ND -25.5); No. 7 Miami 45, Boston College 11 (Miami -24.5). Yahoo trending on a page opened this sweep: Ohio State routed Michigan (line was OSU -10.5 on the SI list).

Later games on that SI list (some may already be in progress at 7:15 PM PT): Auburn @ No. 6 Alabama 7:30 (Alabama -14.5, Iron Bowl); No. 24 Washington @ No. 12 Oregon 7:30 (Oregon -13.5); Arizona State @ No. 16 Arizona 9:00 (Arizona -8.5, Territorial Cup); Baylor @ No. 18 Houston 9:30 (Houston -3.5). SI preview also said UCLA was playing a third-string quarterback vs No. 15 USC (USC -4.5, 3:30 PM); I did not independently verify the QB. FBSchedules listed Boise St at Colorado St, 6 PM ET on USA — likely already final by this hour.

### Kalshi combo quotes (repo, read-only)

`data/real_kalshi_combos.jsonl`: 141 lines. 25 have `fill_pct_of_posted`. In this file that field equals `(1/yes_price) / posted_mult`, not `multiplier/posted_mult` (the `multiplier` field is payout per dollar of all-in stake, after fees).

Among those 25: min 0.001, median 0.481, max 7.587. Dropping the single >1 outlier, max is 0.997 (n=24). Four tickets with `posted_mult` of 498.71, 91,106.48, 2,315,593.74, and 286,440.47 all had `fill_pct_of_posted` < 0.20. Four tickets with `posted_mult` ≤ 107.14 had `fill_pct_of_posted` ≥ 0.823.

Outlier: `kalshi_nov27_NBA2DPROT_10leg_20261127`, placed 2026-11-27T14:00:37-08:00. `prod_ask` 0.004552127024193745 (`posted_mult` 219.68), `yes_price` 0.0006, `fill_pct_of_posted` 7.587, `multiplier` 1557.53. The RFQ paid *far* more than the independent product of leg asks.

`kalshi_nov28_eve_BIG_47leg_20261128` (2:47 PM PT): 47 legs, `posted_mult` 1245.28, `yes_price` 0.0014, `fill_pct_of_posted` 0.574, `multiplier` 667.61, stake $0.699. `kalshi_nov28_safe47_20261128` (3:04 PM PT) is described in its note as a *safer-alt rebuild* of that ticket, not a one-leg add: 47 legs, min model % 0.884, `posted_mult` 119.77, `yes_price` 0.013, `fill_pct_of_posted` 0.642, `multiplier` 71.95, stake $1.4998.

`research/bankroll_scaling/safe_leg_requote_log.jsonl` exists and is empty (0 bytes, created today). Standing orders (Nov 28 3:08 PM PT) record an observation that adding Boise St ML at 92% / 1.07x to a 47-leg combo raised the quoted payout by more than 1.07x. I found Boise State legs in other Nov 28 tickets; I did **not** find a paired base-vs-variant RFQ in the combo file that verifies that specific jump.

## Hypotheses

### 01 — KALSHI-SAFE-LEG-REQUOTE (priority: high)

**Claim.** Kalshi multi-leg RFQ payouts are not a stable multiple of the product of leg asks. Adding one 90%+ “safe” leg from an unstarted, disjoint game can change the quoted payout by more than `1/p_leg` (or more than that leg’s decimal odds). Candidate mechanisms, to be decomposed, not assumed: a correlation haircut that shrinks when an uncorrelated sport is added; RFQ/market-maker quoting that is not a pure product; per-leg vig stacking; minimum-tick / rounding; a liquidity or price-band effect (very small `yes_price` tickets get crushed or, sometimes, quoted generously).

**Sport/market.** Cross-sport Kalshi combos (RFQ / MVE).

**Data.** Already in repo: `data/real_kalshi_combos.jsonl` (25 usable fill-vs-posted rows), `data/real_bets/*legs.json`, haircut notes in `data/iteration/kalshi_combo_haircut_v1.json`. Missing: paired base-vs-variant quotes. The standing-order log file is empty and is the right place to write them.

**Test (quote-only; no bets required).** For each candidate ticket, RFQ the base and 3–5 variants that add one 90%+ heavy-ML or soft-alt leg from an unstarted game (one per game). Record quoted payout, `yes_price`, `prod_ask`, added-leg ask, fees, n_legs, tick, timestamp. Residual = `(payout_variant / payout_base) / (1/p_leg_ask)`, also vs `1/p_model`. Stratify by same-sport vs cross-sport and by base `yes_price` band (near a minimum tick vs mid). Decompose residual into rounding, fee, and leftover.

**Expected effect.** Direction is two-sided and is the point of the test. Descriptive evidence already says deviation from the product is large: fill/posted from 0.001 to 7.587 on 25 placed tickets (selected, not a complete RFQ panel).

**Confidence.** High that quotes deviate from the independent product (repo data). Low that “add a 90%+ leg” is a repeatable +EV construction rule, because the paired log is empty and the Boise St example was not independently verified.

**Sources.** Repo files above; standing orders §3 (Nov 28 3:08 PM PT). Related backlog: B-MKT-02, B-MKT-05 (broader correlation/haircut work — this is a paired-RFQ residual test they do not already specify).

### 02 — NBA-B2B-LOAD-MGMT-PROPS (priority: high)

**Claim.** When two or more usage stars are officially OUT for rest / injury management on night 2 of a back-to-back, teammate props and opponent big-man props (and sometimes the total) lag between the day-before injury report and the official B2B report (due 1:00 PM local). This is not “fade the road team on a B2B ATS,” which already failed as NBA02 (modern 540-575-18, 48.4%, ROI -7.4%, NULL).

**Sport/market.** NBA player props and team totals on Kalshi.

**Data needed.** Official NBA injury-report PDFs (timestamps), lineup snapshots (`data/lineups.db` exists — do not write to it from this lane), Kalshi asks, outcomes. Historical participation / B2B rest can be built from NBA.com / basketball-reference style box scores, 2021–present, current season held out.

**Test.** Preregister: games with ≥2 rotation stars listed out for rest/management on night 2 of a B2B. Measure CLV of teammate overs and opponent center props from T-18h (before the B2B report) to T-3h, then hit rate vs close no-vig and vs Kalshi ask+fee. Hold out 2026-27 for confirmation.

**Expected effect.** Teammate usage overs and opponent-center overs should be the sides that move; size unknown. Prior late-Out work in the hypothesis ledger was mixed/NULL, so do not expect a free lunch.

**Confidence.** High on tonight’s listed outs (official report via Yahoo). Low-to-moderate that a tradable lag exists after fees (B-INJ-04 is still open; previous late-Out tests did not hold).

**Sources.** Yahoo / official report URL above; NBA.com injury-report policy page https://www.nba.com/players/injury-report; extends B-INJ-01/04 and B-PSY-04, does not replace them. PHI@HOU may already be live — use it as a retrospective case, not a live bet.

### 03 — NBA-OPP-CENTER-VACATED (priority: medium)

**Claim.** When the opponent’s starting center and primary backup are out, the remaining starting center’s rebound / points / PRA rungs are slow to move.

**Sport/market.** NBA center props (rebounds, points, PRA).

**Data needed.** Lineups and injury reports, role minutes, Kalshi center rungs. Repo has lineups snapshots (read-only). Extends B-INJ-01/03, still untested vs Kalshi asks.

**Test.** 2021–2025 with 2026-27 held out, then remaining 2026-27 as OOS. Eligibility: opponent starting C + main backup out (or three listed true centers out). Side: remaining starting-center overs vs close no-vig and Kalshi ask+fee, game-clustered.

**Expected effect.** Overs on the remaining center, modest CLV after the official report. Size unknown.

**Confidence.** Moderate on the mechanism. Low on beating Kalshi vig. Tonight’s HOU/PHI frontcourt (Adams out; Embiid, Barlow, Hukporti out; article’s Bona/Fall remark) is a case study only if used retrospectively — the game is not unstarted.

**Sources.** Same Yahoo injury article; B-INJ-01/03.

### 04 — NFL-WIND-PASS-PROPS (priority: high)

**Claim.** The one old trend that already survived the in-repo 67-test screen — NFL09, unders in outdoor games with wind ≥10 mph — should be tested on *passing-yard and completion* unders (QB and WR), not just game totals, using *forecast* wind captured ≥3 hours pre-kick, not kickoff-measured wind.

**Do not re-run NFL09 totals as a new idea.** `research/historical_trends/REPORT.md` already has modern 253-173-5 (59.4%, ROI +15.0%, q_BH 0.005, q_BY 0.026) and holdout 2025-26 29-24 (54.7%, ROI +4.2%), with positive CLV, and already flags the kickoff-vs-forecast caveat (5–10 mph band 46.0% unders; 20+ mph 44% on n=27). That report already preregisters a forecast-wind paper test on Kalshi *totals*. This hypothesis is the prop extension only.

**Sport/market.** NFL passing props (and only secondarily Kalshi game totals if the totals paper test is not already in flight).

**Data needed.** nflverse (already used by the trends lane), NWS/forecast captures ≥3h pre-kick (not yet a complete historical panel), Kalshi passing-yard / completion asks. Current-season 2026 held out; estimate on 2021–2025.

**Test.** Preregister outdoor games with forecast sustained wind ≥10 mph, vs a <10 mph outdoor control and a dome control. Unders on QB passing yards and WR receiving yards vs close no-vig and Kalshi ask+fee. One primary side per game (QB yards) to avoid clustering tricks; WR legs descriptive. N ≥ 40 eligible games before any money.

**Expected effect.** Same sign as NFL09 (unders), probably smaller after books learned the total. If forecast wind does not predict the total, do not expect the props to work either.

**Confidence.** High that NFL09 existed in the in-repo close-price study. Low-to-moderate that it transfers to forecast wind and to passing props. Unknown for Sunday’s actual wind (not scraped).

**Sources.** `research/historical_trends/REPORT.md`, `research/historical_trends/results/table.md`. Sunday outdoor sites listed above.

### 05 — NFL-HOLIDAY-SHORT-REST-PROPS (priority: low) — does **not** apply to Sunday Nov 29, 2026

**Claim (historical).** Skill-position rushing and passing volume is lower than the close implies for teams playing Sunday on three days’ rest after a Thanksgiving Thursday game.

**Blunt fact for this weekend:** that spot does not exist on Sunday’s slate. The holiday teams already played (see schedule). NFL05 (rest advantage 3+ days ATS) and NFL14 (short-week road ATS) were already NULL at the close. This is only worth running as a *prop* test on 2021–2025 with 2026 held out, and the prior should be skeptical.

**Confidence.** High that Sunday Nov 29 is not this spot. Low that the prop version works, given the ATS nulls.

**Sources.** ESPN Week 12 schedule; historical_trends NFL05/NFL14; B-TRAV-04/05 already cover short weeks and holiday tips at a coarser grain.

### 06 — NHL-GOALIE-CONFIRM-CLV (priority: medium)

**Claim.** Kalshi NHL moneylines, totals, and SOG/saves asks move after DailyFaceoff / team confirmation, and the move is not complete at the first confirmation timestamp. This is a measurement design for already-logged B-INJ-02 and B-INJ-04, not a new factor. Do not rerun NHL02 (fade road B2B ML, NULL) or NHL07 (B2B totals, NULL).

**Data needed.** Timestamped confirmation captures (DailyFaceoff, NHL.com), timestamped Kalshi asks. Forward only for the CLV test; starter quality history is already in the NHL design notes.

**Test.** Log confirmation time vs last Kalshi quote before and first quote ≥5 and ≥30 minutes after. Primary: signed mid/ask change and close-to-entry CLV when the confirmed starter differs from the pre-skate projection (backup vs #1). Secondary: hit vs ask+fee. Hold out remaining 2026-27.

**Expected effect.** Small CLV in the direction of the confirmation (better starter → favorite/under on opponent shots). Size unknown.

**Confidence.** Moderate that Saturday starters were largely confirmed (DailyFaceoff 25/26 in one excerpt) but the Edgehalla 5/26 excerpt conflicts, so I do not treat the confirmation counts as a single fact. Low-to-moderate that a residual lag is bettable.

**Sources.** DailyFaceoff and Edgehalla URLs above; B-INJ-02, B-INJ-04, TESTABLE_IDEAS NHL-OPP-GOALIE.

### 07 — CFB-RIVALRY-SPOILER-LEVERAGE (priority: low)

**Claim.** On the final regular-season Saturday, spreads and totals in designated rivalry or CFP-spoiler games are miscalibrated relative to close no-vig, after controlling for spread size.

**Blunt prior:** CFB05 (November unders) was NULL (modern 1110-1093-14, 50.4%, ROI -3.7%). CFB02 (big underdogs +21 ATS) was NULL and even ran the wrong way in the old era. A rivalry/spoiler subset is a fishing risk unless the definition is frozen before looking at 2021–2025 results, with 2026 held out. This is a tighter take on untested B-PSY-03 (playoff leverage), not a license to “fade big rivalry favorites.”

**Test.** Freeze a list of rivalry-week games (in-state / official trophy / final Saturday) and a leverage score (pre-week P(playoff or CCG | win) − P(| loss) if a published ranking proxy exists). 2021–2025 estimate, 2026 holdout. Sides: totals and ATS vs close, one bet per game, BH-corrected with other scout tests.

**Expected effect.** Unknown; if anything, tighter totals or residual on the dog in high-leverage spoiler spots. I will not pretend the already-final ND and Miami blowouts (both covered -25.5 and -24.5) tell you the direction.

**Confidence.** Low.

**Sources.** SI and CBS URLs above; historical_trends CFB05/CFB02; B-PSY-02/03.

### 08 — CBB-NOV-TEMPO-TOTALS (priority: low)

**Claim.** November (pre-conference) CBB totals are noisier than later-season totals because tempo and efficiency priors are still unsettled. The residual vs the close, and vs Kalshi ask+fee, should be tested *both directions* — not as a blanket under.

**Prior:** CBB05 December unders were NULL; CBB03 March neutral unders DECAYED. Early-season NBA unders (NBA12) were also NULL. That is a reason to be skeptical, not to skip a pre-registered November-only CBB test, which is not in the 67-test table.

**Data.** Historical CBB closes already used in `research/historical_trends/` (SBR + ESPN backfill; `data/cbb` closes from 2023-24). Today’s score snapshots exist under `research/cbb/`. Kalshi NCAAB asks if recorded.

**Test.** 2021–2025 November games, 2026-27 November held out (or used only as a pre-registered confirmation window). Close-residual of the total vs tempo-prior miss; then Kalshi ask+fee ROI, both sides, game-clustered.

**Expected effect.** Uncertain sign; the test is whether residuals are larger in November than in January, not that unders win.

**Confidence.** Low.

**Sources.** historical_trends REPORT.md (data inventory and CBB05/CBB03); B-PSY-08 is early-season *NBA*, not CBB.

### 09 — NBA-DUAL-B2B-TOTALS (priority: medium)

**Claim.** When *both* teams are on night 2 of a back-to-back, game totals and star minutes are high relative to what those teams actually produce.

**Distinct from NBA02** (fade the *road* team ATS on night 2, already NULL).

**Test.** 2021–2025, 2026-27 held out. Eligibility: both teams played the previous calendar day. Sides: under on the game total, and unders on stars with ≥28 min/g, vs close and Kalshi ask+fee.

**Expected effect.** Unders; size unknown and likely partly priced.

**Confidence.** Low-to-moderate on the mechanism. Unknown for any specific Saturday/Sunday game, including Celtics @ Spurs (unverified B2B status and date, as noted above).

**Sources.** No external study was opened for this exact both-teams cell this sweep. It is a tighter schedule cut, not a cited oddsmaker system.

### 10 — CFB-UNEXPECTED-QB-START (priority: medium)

**Claim.** A CFB team starting a quarterback who did not start the previous game has mispriced team passing totals and QB/WR props (two-sided: sometimes the market overreacts, sometimes it lags).

**Overlap.** IDEA_QUEUE P4 already lists “QB changes (CFB)” as a factor to build. TESTABLE_IDEAS item 5 is NFL-QB-CHANGE for receivers. Log this only as a concrete eligibility rule and OOS plan, not as a competing priority to P4.

**Test.** 2021–2025, 2026 held out. Eligibility: confirmed pregame starter ≠ previous game’s starter (injury, benching, or third-string). Sides: team passing total, starter passing yards, vs close and Kalshi. Two-sided residual test, then a signed rule only if one side clears a pre-registered bar.

**Expected effect.** Uncertain sign. SI’s UCLA third-string-QB remark vs USC was not independently verified and that 3:30 PM ET game is long over.

**Confidence.** Low-to-moderate (clear mechanism, no new measurement this sweep).

**Sources.** SI rivalry-week preview (UCLA remark only); IDEA_QUEUE P4; TESTABLE_IDEAS NFL-QB-CHANGE; B-INJ-06.

### 11 — OT-NEXT-GAME-FATIGUE (priority: low)

**Claim.** After a team plays overtime, its next game’s total and star minutes come in under the close.

**This is an original/quirky hypothesis.** I did not find a named paper, archive interview, or oddsmaker source for it this sweep. Do not cite one. CHI-DET and PHI-DAL were high-scoring Thursday games; those teams do not play Sunday, so this weekend is not a test window for them.

**Test.** NBA and NFL, 2021–2025, current season held out. Eligibility: previous game went to OT (NBA) or OT (NFL). Side: under on the next total; descriptive star-minute unders in NBA. vs close and Kalshi ask+fee.

**Expected effect.** Small unders if anything; probably priced, probably null.

**Confidence.** Low.

**Sources.** None this sweep. B-ENV-04 permits original quirky tests; that is the only reason it is logged.

## Firecrawl

Conversation `ef31a21a-d101-4fd9-aebd-a8912427c7c4`. Starting balance this sweep: 59,658 remaining of 100,000 (period 2026-11-10 to 2026-12-10). Floor 15,000. Calls: search×6 (4+4+2+2+2+4 credits) and scrape×2 (1+1). About 20 credits used. Recheck the live balance after logging.

## Merge note (same evening)

A scholarly papers worker committed 15 additional hypotheses as `SCH-P01`–`SCH-P15` plus `research/scout/papers_library.md` (commit 77fbc82ec) while this slate writeup was on disk. I briefly overwrote `hypotheses.jsonl` with only the slate IDs; that was restored and the unique slate items were appended.

**Do not treat `scout-2026-11-28-01` as a separate live ID.** The safe-leg / RFQ-product question is already specified, with a tighter mechanism, as SCH-P01 (tick quantization), SCH-P02 (price floor), SCH-P03 (quote-to-quote RFQ variance), and SCH-P04 (n-leg markup curve, Moshrefi 2026). The repo measurements in the Kalshi section above (25 `fill_pct_of_posted` values from 0.001 to 7.587; empty `safe_leg_requote_log.jsonl`; `kalshi_nov27_NBA2DPROT_10leg` at 7.587; eve_BIG vs safe47 is a rebuild, not a paired one-leg add) are evidence for those SCH-P tests, not a competing claim.

Slate IDs actually appended: scout-2026-11-28-02 through 11 (10 items).


## Late sweep — 2026-11-28 ~7:30 PM PT

New since the evening slate writeup. Web search only (no Firecrawl). Already logged and skipped: arXiv 2607.14430, 2603.22596, UCD WP2026_10, SSRN 7658058/5502658, and hot-hand Kalshi paper. Herbert out / Uiagalelei start has been known since Nov 27 and is covered by NFL-QB-CHANGE.

### 12 — KALSHI-CALIBRATION-WEDGE-BY-DEPTH (priority: medium)
Kalshi's gap between price and probability (calibration wedge) depends on book depth and spread width. With narrow spreads, midpoints are close to calibrated. With wide or thin books, the last trade or ask is biased toward longshots, and the bias is largest near 50c. So model value checks should use the narrow-book midpoint, and wide-book prices should be shrunk toward it. Yang (SSRN 6468338) finds no single tilt that fits all 291k contracts; the Polymarket wedge is largest near even odds and in thin, long-dated contracts. Shah (SSRN 7658058, already logged) adds that the last trade is the wrong reference price.
**Test.** Kalshi sports markets from 2025-05 to 2026-06 (post sports launch), with the 2026-27 season held out. Bucket by spread width (1c, 2-3c, 4c+) and price decile. Compare calibration (Brier score and Mincer-Zarnowitz slope) of last trade, ask and mid within each bucket. Then check whether our model's edge vs the mid in wide-spread buckets survives ask plus fee.
**Expected.** Mid is close to calibrated at 1c spread. Wide-spread books show a 1-3 point longshot overpricing. This could become a feature or filter that avoids buying wide-book longshots.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6468338 ; https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7658058

### 13 — KALSHI-COMPOSITION-SHIFT-GUARDRAIL (priority: low)
Kalshi bias estimates pooled over 2021-2026 are confounded by product mix. Sports went from 0.009% of volume in 2024 to 58.8% after May 2025, and Yurchyna (SSRN 7364100) attributes 41% of the shift in the Mincer-Zarnowitz slope to composition alone. The 2025 maker fee had a null effect (DiD -0.0016, SE 0.0064). Any favorite-longshot or calibration result we use must come from sports-only data from May 2025 on, stratified by series.
**Test.** Re-run existing Kalshi FLB and calibration checks (SCH-P series and anything in edge_lab) two ways: pooled, and sports-only from 2025-05 on by series. Report the difference.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7364100

### 14 — DEPLETED-HOME-TEAM-HFA (historical, priority: low)
Historical angle: pro bettor Lem Banker, LA Times 1987-11-20. During the 1987 NFL strike he bet every visiting team because replacement players on home teams would be 'intimidated', and went 10-4. Modern analogue: home-field advantage shrinks more than additively when the home team is heavily depleted (many starters out, backup QB). Markets subtract each player's value and then add a fixed home-field advantage, which may overstate a depleted home team. A current example is LAC hosting NE on Nov 29 with DJ Uiagalelei making his first start in place of Justin Herbert (concussion), as reported Nov 27.
**Test.** 2021-2025 with the current season held out. Regress the home team's ATS margin on a depletion index (starters out, or the AV/RAPM share missing), split by home and away. Check whether the depletion coefficient is larger at home than on the road, then evaluate vs close and Kalshi ask plus fee.
**Expected.** Small, maybe 0.5-1 point of extra home cover loss in the top depletion decile. Likely priced, so medium-low.
**Sources.** https://www.latimes.com/archives/la-xpm-1987-11-20-mn-15352-story.html ; https://www.espn.com/nfl/story/_/id/50615818/qb-dj-uiagalelei-start-chargers-justin-herbert-concussion-protocol


## Late sweep 2 — 2026-11-28 ~8:30 PM PT

### 15 — NFL-SMALL-SPREAD-DOG-ML (priority: medium)
NFL underdog moneylines are priced close to fair while favorites are not. Krieger & Shank (J. Prediction Markets, Feb 2026) find that flat $110 bets on every underdog moneyline lost under 1 cent per game, against -$3.11 on the underdog spread and about -$4.5 on favorites. Dog ML returned +2.17% when the closing spread was over 3 and at most 7, and +6.55% when it was 3 or less. If Kalshi winner prices follow the books, underdog winner legs in games with spreads of 7 or less may be our best-value NFL legs. This is distinct from SCH-P07, where the ML signal predicts spread covers.
**Test.** 2021-2025 with the 2026 season held out. Bucket by closing spread (<=3, 3-7, >7). Compute ROI of underdog ML at the closing book price, and of underdog Kalshi winner at ask plus fee where available. Bootstrap CIs. Also check whether our model's underdog probabilities beat the market in those buckets, and whether dog legs improve combo EV.
**Expected.** Book dog ML ROI around 0 to +3% for spreads of 7 or less. On Kalshi this is probably break-even after fees, but it could be a tilt toward small-spread underdog legs in parlays rather than favorites.
**Sources.** https://www.ubplj.org/index.php/jpm/article/view/2325

Also checked, nothing new: Kalshi fee schedule still the Jul 7 2026 version (no Nov combo change); NBA Nov 29 refs not posted yet (around 6 AM PT).


## Late sweep 4 — 2026-11-28 ~9:30 PM PT

### 16 — KALSHI-RFQ-OFFPEAK-NESTED (priority: medium)
Kalshi combo (RFQ) quotes are less efficient during off-peak hours and on nested or strongly correlated legs. Covers (Oct 27 2026, NEXTPredict panel) reports that 2 dominant makers carry most volume at peak hours, and that small specialist shops do well on niche RFQs. RFQ trades have no palpable-error void, so obvious errors stand. Rufus Peabody publicly said his desk was hit for $185k at 2 AM on parlayed golf Top 5/10/20 RFQs, which are nested legs. So quotes requested late at night or early morning PT, or combos with nested or same-player stacked legs, should show wider quote dispersion and more often beat our joint-probability model's fair price.
**Test.** Prospectively request quotes, without executing, for a fixed basket of 2-4 leg NBA/NHL combos (including nested pairs such as team win + win by 5+) at fixed PT hours (2 AM, 6 AM, 10 AM, 4 PM). Record the number of quoting makers, best-to-second-best gap, and best quote vs model fair value. Compare off-peak vs peak and nested vs independent legs with paired tests. Only after that, check realized results on any combos taken.
**Expected.** Fewer makers and wider gaps off-peak. Best quotes at times sit above model fair value on nested legs. The edge per quote is likely small and quickly closed.
**Sources.** https://www.covers.com/industry/prediction-market-parlays-market-makers-rfq-problems-profit-potential-october-2026

Other facts from the same article (Covers, Oct 27 2026): about $18B weekly parlay risk on US prediction markets (week ending Oct 20), with about $30B expected by year end. White Swan quotes about 120M parlays a day. Of roughly $75B notional combo volume in a month, about $6.7B was taker money. About 96% of combo legs are sports. On DKeX, combos were 78% of notional volume but 31% of dollar volume.


## Late sweep 5 — 2026-11-28 ~10 PM PT

### 17 — NBA-L2M-UNDERDOG-WHISTLE (priority: low)
NBA officials make fewer incorrect last-two-minute calls against underdogs than against favorites in close games: 23% fewer against road underdogs and 42% fewer against home underdogs (Belasen, Belasen & Olbrecht, J. Sports Economics 26(8), 2025; SSRN 5135514, using L2M reports). If that late whistle edge isn't priced, underdogs, especially home underdogs, should cover small closing spreads slightly more often in games that are close late.
**Test.** 2021-2025 with the 2026-27 season held out. (a) Replicate the call-grade asymmetry by underdog and favorite on 2021+ L2M data. (b) Pregame test: underdog ATS at close for spreads of 6.5 or less, split home and road; then the same restricted to games within 5 points at 2:00 left. Evaluate vs close and Kalshi ask plus fee.
**Expected.** Small, probably 0.2-0.5 point of cover margin for home underdogs in close-spread games. Likely mostly priced. Worth it as a model feature (home underdog with a small spread), not a standalone bet.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5135514 ; https://ideas.repec.org/a/sae/jospec/v26y2025i8p913-935.html

### 18 — CBB-FILL-RATIO-REF-BIAS (priority: medium)
College basketball home referee bias grows with attendance as a share of arena capacity, not just with being at home. Kemper (SSRN 5984428, rev. May 2026, 2.6M player-games) finds home bias in referee-dependent stats fell 40-45% without crowds and rises with the fill ratio even outside 2020-21. It is strongest at high-attendance, power-conference and postseason programs. A flat home-court value in the market should then underrate packed-arena hosts and overrate half-empty ones. This extends SCH-P09 (crowds' share of home advantage) to a continuous, game-level fill-ratio feature for CBB.
**Test.** 2021-22 to 2025-26 with the current season held out. Build fill = attendance/capacity using the prior game's fill as a pregame proxy. Regress home ATS margin and home FTA differential on fill, controlling for conference and rating gap. Bet test: home spread when expected fill is in the top quintile, fade in the bottom quintile, vs close.
**Expected.** About 0.5-1.0 point of home ATS margin between top and bottom fill quintiles if unpriced. Fill is partly known pregame through sellouts and rivalry games.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5984428

Historical note (library only): LV Sun, Apr 13 1996 (Dean Juipe): sharps beat NBA totals all season, focused on the Mirage's 9 AM openers ($2k limit) that "frequently move substantially". Roxborough hired an NSC math hire to run regressions on a decade of NBA totals. This supports the existing early-entry, opening-line testing; no new hypothesis.


### 19 — KALSHI-PARLAY-MARKUP-BY-LEGCOUNT (priority: high)
Kalshi cross-game parlays are priced above the product of their leg prices, with the markup growing in leg count, even when each leg is well calibrated (Moshrefi, Princeton, arXiv 2607.14430, 23M Kalshi moneyline trades). Weekly parlay curves win 2-10 pp below price: a 0.30 parlay wins about 24%, a 0.40 about 30%. Fitted as C(p)=p-delta*p(1-p). Second result: in the final 10 minutes before settlement single legs are step-like miscalibrated (10-40c contracts almost never win).
**Test.** Fit delta per leg count on our own logged combo quotes (safe_leg_requote_log.jsonl, LEDGER.md) vs leg-price product and vs our calibrated model product; realized hit rate vs quote by leg-count bucket. Paper-trade NO on combos quoted above our model product. Hold out the current season once data allows.
**Expected.** A few pp markup on short combos, rising with legs. Combo YES is +EV only if model edge beats delta*p(1-p); NO side of long combos may be +EV.
**Sources.** https://arxiv.org/abs/2607.14430

### 20 — NBA-SAME-PLAYER-COPULA (priority: medium)
A per-player Gaussian copula on PTS/REB/AST fit on prior games prices same-player multi-stat combos as well as independence at low thresholds and better at high joint thresholds (Watts, UVA, arXiv 2611.10152, ~22k player-games). Correlations are mildly positive, so independence underrates joint overs.
**Test.** 2021-22 to 2025-26 rolling, 2026-27 held out: Brier/log loss of copula vs independence vs empirical joint at our alt floors; then check if Kalshi combo quotes on same-player stacks sit near the independence product.
**Expected.** Small overall gain, real lift at high joint thresholds; bettable only if quotes assume independence.
**Sources.** https://arxiv.org/abs/2611.10152


### 21 — PROP-REVERSE-FLB-SHRINK (priority: high)
In de-vigged player-prop markets, longshots hit more often than priced and favourites less, by about +/-5 pp in the 30-40% and 60-70% bands. That is about twice the game-line tilt (Glush, SSRN 7530258, 18,238 settled two-outcome markets, Nov 2024-Jul 2026, 5 sports). Prop margin averages 7.93% vs 4.77% for match markets. Our 75%+ prop legs read off de-vigged prices may be overrated, and the error compounds across combos.
**Test.** 2021-22 to 2025-26, current season held out. Prop reliability curves by decile and sport for de-vigged price and for our Model %. Then test a prop-only shrink toward 50% for Brier/log-loss and combo hit-rate gains.
**Expected.** Favorite props realize 2-5 pp under price. A shrink improves calibration of our high-confidence legs.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7530258 ; https://betbetter.world/research/well-calibrated-unevenly-priced.pdf
Method caution (library): Shah, SSRN 7658058. Measuring Kalshi bias with the last trade fakes a huge favorite-longshot bias, because game markets stay open until the outcome is known. With pre-outcome prices the 2026 MLB underdog gap is 2.0 pp (p=0.24). Any Kalshi calibration test, #19 included, must use prices from before the outcome is known.


### 22 — NHL-REF-CREW-PP-TOTALS (priority: low-medium)
NHL crews ranged 2.4-3.3 PP opportunities per game in 2024-25 (league 2.7), with crew goals/game ranging 5.3-6.8. Assignments post on game day, usually after totals open. If crew PP rate persists and isn't priced, it shifts totals and PP-point props.
**Test.** 2021-25, current season held out. Shrunk prior-season crew PP rate. Check persistence first, then the residual of actual minus closing total, then top/bottom quintile over/under vs close and Kalshi ask plus fee.
**Expected.** About 0.1-0.2 goals between quintiles. Feature, not a standalone bet.
**Sources.** https://scoutingtherefs.com/2024-25-nhl-referee-stats/ ; https://pointspreads.com/news/nhl/power-play-handicapping-the-hidden-impact-of-nhl-referees-on-betting/

### 23 — CBB-TRAVEL-DISTANCE-COMPUTER-GROUP (priority: low; historical)
The Computer Group (SI, March 1986, Michael Kent's model) beat CBB spreads with power ratings from about 25,000 games. Travel distance and schedule strength were explicit inputs. Test whether road travel miles and time zones crossed still leave an ATS residual vs close.
**Test.** 2021-25, current season held out. ATS residual by travel bucket (1,500+ miles, or 2+ time zones east, early tips), split high-major vs low-major.
**Expected.** About 0.5-1 point if unpriced, more likely in low-major and non-conference games.
**Sources.** https://www.procomputergambler.com/computer-group-billy-walters/ ; https://www.boydsbets.com/the-computer-group/


### 24 — KALSHI-LINE-VS-BOOK-MODE-DEVIATION (priority: medium; historical)
"The Complete Book of Sports Betting" (archive.org full text) describes the "Blindfold Method": collect lines from several books, find the mode, and bet the book whose number deviates most from it. Thresholds: football totals 2+ points (2 units above 3), basketball sides 1.5+ (2 units at 2.5+), basketball totals 3+ (2 units at 4.5). The book notes the edge is biggest in lightly bet games (college football and obscure college basketball), where a few bets move one book. Modern version: Kalshi is the thin, volatile book. When the line Kalshi implies (its 50% strike or alt ladder) sits well off the modal sportsbook line, test whether the side toward the consensus wins more often than Kalshi's price says.
**Test.** 2021-22 to 2025-26, current season held out. For each game, record the modal line across 4+ major books and the Kalshi-implied line at the same timestamp. Bucket by deviation (sport-specific, using the thresholds above as priors). Measure hit rate vs Kalshi ask plus fee, split by liquidity (Kalshi volume, high-major vs low-major). Sub-test from the same text: for 17+ point favourites, check the correlation between favourite-cover and over (and dog-cover and under), and whether Kalshi combos price that pair as independent.
**Expected.** If it exists, about 2-4 pp on deviations at or above threshold, mostly in thin CBB/CFB markets. Use it as a feature or filter, not a fixed rule.
**Sources.** https://archive.org/stream/Complete_Book_of_Sports_Betting_The/Complete_Book_of_Sports_Betting_The_djvu.txt
Library note (not new hypotheses): Kagan & Baiocchi (Kalshi Research, SSRN 7355520). Calibration improves with volume and participation, and sports calibration is cleaner when event-time prices are used. This backs #12 and the Shah caution in #21. Lee, Lee & Lee (SSRN 6964226 / JBEF 2026): in-play Kalshi NBA/NFL prices underreact to scores, but mean-reversion rules net zero. A negative result for in-play; we stay pregame.



### 25 — NFL-4TH-DOWN-AGGRESSION-OVER (priority: medium)
Lawson Rubenstein, Ehrlich, Paul, Sanders & Weinbach (SSRN 7442632, Sep 2026) model 4th-down play-calling as a two-coach game. When one team breaks first and goes aggressive on 4th down, the game is 81% more likely to go over its closing total, while results vs the closing spread don't change. Aggression adds possessions and variance to scoring, and that seems to show up in totals, not sides. We bet pregame, so test a pregame proxy: each coach's rolling 4th-down go-rate over expected (nflfastR/nflverse decision model), especially pairings where at least one coach is aggressive.
**Test.** 2021-22 to 2025-26 NFL, current season held out. Feature: each head coach's go-over-expected from the prior 8-16 games, with play-callers as of game week. Outcome: (actual total minus closing total) and over hit rate vs close and vs Kalshi ask plus fee. Look at aggression quintiles and pairings (both aggressive, one aggressive, both conservative). Control for spread size and weather (NFL09 wind is already persisted). Also check team-total and QB-rush props.
**Expected.** Small but real: about +0.5-1.5 points vs close for top-quintile pairings, or a 1-3 pp over lean. Treat it as a totals feature and as a correlation input for combos (aggressive coach plus over legs).
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7442632
Library caution: Zenodo 10.5281/zenodo.19077986 (OSF 28zud), an NBA prop ML preprint claiming 16-28% monthly ROI. It isn't peer reviewed, and losing markets were dropped after the fact. Treat it as selection-biased, not evidence.



### 26 — CBB-REF-FAA-CREW-TOTALS (priority: low)
Ken Pomeroy (Jan 2025) uses a ridge regression over three seasons to estimate each D-I official's "Fouls Above Average" (FAA). It controls for crewmates, team foul tendencies, final margin and overtime. The extremes are about +/-1.9 fouls per game per official, and they persist for years: refs who were extreme 11 years ago still are. KenPom calls a single official's effect real but small. A whole crew stacked at one extreme could reach about +/-3-5 fouls, roughly 2-4 extra free-throw attempts and 1.5-3 points. That only matters if CBB totals don't price crew assignments, which are mostly known only near tip. Ref Watch (refwatch.ca/cbb) has 9,885 games for 2020-26, averaging 34.9 fouls per game.
**Test.** 2021-22 to 2025-26, current season held out. Build crew FAA with ridge regression using only prior seasons (no leakage). Outcome: actual total minus closing total, plus FT-attempt residual. Compare crew-sum quintiles. Split by tempo and by close-game expectation (small spread), and check whether the effect survives the closing line.
**Expected.** About 1-2 points between crew quintiles before the close, likely mostly priced at the close where assignments leak. Use it as a feature for late or near-tip entries and for alt totals in thin low-major games. Same family as #22 (NHL crews).
**Sources.** https://kenpom.substack.com/p/a-path-to-slightly-more-consistent ; https://refwatch.ca/cbb/research/findings



### 27 — NFL-MEASURED-RAIN-UNDERS (priority: medium-high)
Our historical_trends tests confirmed only wind (NFL09, outdoor wind of 10+ mph: unders 59.4% in 2021+, holdout +4.2% ROI). Rain was never tested. Pigskin Nightly's Weather Ledger matched 5,180 outdoor games since 2000 to the nearest of 57 NOAA stations, averaged over the hours of play. It reports 60% of rain games going under the closing total, and 68% in heavy rain. That source summary separately says games with 0.25+ in averaged 36 points against a 42.3 closing total; that figure comes from a search summary, and I didn't verify it on the page. Snow games lean over. Rain forecasts are noisier than wind forecasts, so the market may under-adjust until rain is confirmed near kickoff. Older literature on weather biases in NFL totals: Applied Financial Economics 18(12), 2008.
**Test.** 2021-22 to 2025-26, current season held out. Join NOAA/ASOS hourly precipitation and wind over the game window to nflverse games and closing totals. Bucket by measured rain (none, light, 0.1+ in, 0.25+ in), crossed with wind and NFL09. Outcome: under vs close and vs Kalshi ask plus fee. Make it tradeable: use the forecast precipitation probability at T-3h and at the close, not the measured value, and check that the forecast signal still survives the close. Check overlap with NFL09 so the two signals aren't double-counted.
**Expected.** About 3-6 pp under lean in measured heavy rain. Smaller and noisier on forecasts, with the most edge when rain plus wind combine. Use it as a totals feature and for combo under legs.
**Today (forecasts, not results):** Parent checked NWS hourly at the stadiums at 7:25 AM PT Nov 29. NO@CIN 1:00 PM ET: 10 mph at kickoff, 12 mph later; rain 83% at kickoff, 94-100% later; totals seen 47.5 and 48.5. Borderline for 10+ mph. SEA@SF 4:25 PM ET: 16-17 mph SSE through the window; rain 33% at the 4 PM ET hour, 52% at 5 PM ET, 88% by 7 PM ET; totals seen 41.5 and 42.5. Only clear 10+ mph forecast. LV@CLE 8:20 PM ET: NWS 8-9 mph S the whole window, rain 99-100%, total 38.5. Does **not** meet the 10 mph NFL09/W1 threshold. The 13 mph / gusts 28 / 14 mph figures below came from Pigskin Nightly's Open-Meteo card and do not match NWS; NFL09/W1 uses sustained wind, not gusts. W1 remains SHADOW/paper. Rain is untested.
**Sources.** https://pigskinnightly.com/lab/weather-ledger ; https://stevopotpie.github.io/gridline/research/does-rain-affect-nfl-over-under.html ; https://www.tandfonline.com/doi/abs/10.1080/09603100701335432 ; https://mysportsweather.com/nfl/2026-11-29/no-cin




### 28 — EVAL-OPEN-VS-CLOSE-LADDER (priority: medium; evaluation method, all sports)
Rudd (SSRN 7113721) proposes grading a fixed set of model decisions against three benchmarks in order of power: profit vs the opening line, profit vs the closing line, and squared error to the close. That gives a 2x2 taxonomy: a model can profit without having information the close lacks (it was just early to the same info), or have real information without profit. This fits our open questions directly: the Nov 25 early-entry order asks whether early entry helps, and the Nov 29 coaching says research rounds on seen data aren't proof. (Abstract only, from a search summary; I didn't read the full paper.)
**Test.** For every logged Kalshi entry and paper pick since Nov 20 (and backtest picks 2021+, current season held out), record entry price, the matching sportsbook opening no-vig price, and the closing no-vig price. Compute per sport/market: (a) ROI vs entry, (b) CLV vs close, (c) model prob vs closing prob Brier/log-loss gap, (d) model prob vs opening prob gap. Classify each model/market into the 2x2: informed+priced, informed+unpriced, uninformed+timing-profit, neither.
**Expected.** Most NBA/NFL side and total picks land in "timing only" (value mostly from early entry, none left by the close), consistent with the Fourth & Value FV-2026-05 negative result; any market showing model information beyond the close (likely props and combos) is where to put stake. Decision use: scale only cells that beat the close, and treat open-only profit as an entry-timing edge rather than model skill.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7113721 ; related context: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7577578 (Balthrop: books screen out bettors who beat the close, which makes the close a sharper benchmark)




### 29 — KALSHI-OFI-ENTRY-TIMING (priority: low-medium)
Malék (SSRN 7520438) applies the Cont et al. order-flow-imbalance (OFI) measure to Kalshi: 143,297 order-book snapshots over 13 days. OFI explains the same-period mid-price change, with R² 0.29 for sports championship contracts, 0.13 weather and 0.02 macro (pooled standardized beta 0.45). That result is contemporaneous only, and I read just the abstract summary. The untested question for us: does *lagged* OFI on Kalshi game and prop legs predict the next few minutes or hours of price drift? If it does, the early-entry order could time fills by waiting when OFI runs against our side and buying when it turns toward us.
**Test.** Use the repo's read-only Kalshi order-book/quote snapshots (whatever the recorder already saved; don't touch the recorder). Compute OFI per market in 5/15/60-minute windows and regress the next window's mid change on lagged OFI, by sport and market type, with the last 2 weeks held out. Then simulate entry rules (enter now vs. wait one window when lagged OFI is adverse) against the actual entry and closing prices. PredictionMarketBench (arXiv 2602.00133) offers a deterministic LOB replay harness, including Kalshi NFL/CFB episodes, that can sanity-check the fill simulation.
**Expected.** Most of the effect is contemporaneous; lagged predictability is small, maybe 0.5-1c on thin prop legs, and mostly gone in liquid game lines. Worth it only if it's cheap on data we already have.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7520438 ; https://arxiv.org/html/2602.00133




### 30 — NBA-EARLY-SEASON-TOTALS-MOVE-UNDERREACTION (historical, priority: low)
Baryla, Borghesi, Dare & Dennis (2007, Finance Research Letters 4(3):155-164) report that NBA totals lines are significantly biased early in each season and sides are not. Bettors move totals in the right direction from open to close but don't remove the whole bias, and a simple strategy hit 56.72% against the closing total. I've read only the abstract, so the bias direction and the exact rule are unverified. Our NBA12 plain early-season unders test came back NULL (2021+ 52.1%, holdout 45.1%). This variant is different: it bets in the direction of the open-to-close move, or of the model-vs-close gap, only in the first ~30 days, on the idea that early-season learning is slow.
**Test.** 2021-22 to 2025-26 (current season held out). Games in the first 30 days of each season: (a) bet the close in the direction of the open-to-close total move, bucketed by move size; (b) compare residuals (actual minus close) early vs late season, conditioned on the sign of the move; (c) check whether last season's pace/efficiency priors, regressed toward the mean, beat the early close. Get the paper first to copy its exact rule.
**Expected.** Probably decayed: modern markets learn faster and NBA12 was null. A surviving 1-2 pp lean on big early moves is possible. It's cheap to check on data we already have. Historical-trends lane.
**Sources.** https://oaks.kent.edu/finpubs/4 ; https://doi.org/10.1016/j.frl.2007.04.002




### 31 — KALSHI-SUB-2C-COMBO-HAIRCUT (priority: high)
The Predicted newsletter (El Safy & Berisha, Nov 19 2026, using InGame data) matched 3.56M real Kalshi trades from 342 random minutes, Sep 20 to Nov 15 2026, to how each bet finished. Parlays priced **under 2c** (50x+) paid back about $0.85 per $1 *before fees*, 14.9% short of fair. Every other price range landed within about 3% of fair. On top of that, the fee is a bigger slice of a cheap ticket: 6.8% of stake at 5c vs 3.6% at 50c. Customers have lost about $1B since launch, about 14c per $1 of handle ($608.9M to market makers through price, $400M in fees). The average parlay price fell from 8.9c to 4.0c in a year. Our big 100x-1000x tickets all sit in the worst bucket. This is the price-level version of #19 (markup by leg count) and #21 (reverse FLB).
**Test.** Use our own RFQ quotes (research/bankroll_scaling/safe_leg_requote_log.jsonl plus ledger fills) and model fair joint probabilities. Compute quoted price divided by model-fair price, bucketed by quoted price (<0.5c, 0.5-2c, 2-5c, 5-20c, 20c+), plus realized return on settled tickets and fee as a percent of stake by bucket. Is our markup under 2c also about 15% worse? Then simulate the alternative: split the same $ into several 2-10c combos built from the same legs, and compare expected log growth after fees. Forward only, preregistered.
**Expected.** Sub-2c tickets carry about 15% extra price haircut plus a larger fee share. Unless the model edge per leg compounds beyond that, 2-10c combos (10-50x) give better EV per dollar. Decision use: set a minimum model-edge hurdle that scales with 1/price for sub-2c tickets. The safe-leg-variant rule (#01) may partly be a way to buy back into a better price bucket.
**Sources.** https://newsletter.predicted.co/p/why-did-kalshi-parlay-customers-lose-1-billion

### 32 — CBB-EARLY-RETURNING-STARTERS-DOG (historical, priority: low-medium)
In a Las Vegas Sun column (Jeff Haney, Dec 8 1999), Don Best's Mark "Shark" Simons said that early in the college basketball season, "any team with four or more starters back as an underdog is a pretty big percentage play", provided the team was .500+ the prior year. He also flagged a home-return emotion spot: a team coming home after 2-3 road games. The modern version: preseason ratings may under-weight returning-minutes continuity in November and December.
**Test.** 2021-22 to 2025-26 D-I (current season held out). Barttorvik returning-minutes % and prior-season record/adjEM, closing spreads, results. Underdogs with high returning minutes (top quintile, or 4+ returning starters) and prior record .500+, in games before Jan 1: ATS vs close, plus a model-residual check (does returning minutes add over KenPom/Torvik preseason ratings?). Secondary: first home game after 2+ straight road games, ATS.
**Expected.** Probably mostly priced now, since Torvik and KenPom priors include returning minutes. In the transfer-portal era, continuity may be rarer and so under-priced; maybe 1-3 pp ATS in November. Cheap test.
**Sources.** https://lasvegassun.com/news/1999/dec/08/columnist-jeff-haney-college-basketball-bettors-ca/




### 33 — SIZING-EVIDENCE-SCORE-KELLY (priority: medium; bankroll sizing)
Poluri (SSRN 7549165) derives the fraction of Kelly to bet when the edge is estimated from a backtest. It depends on an evidence score S = N·k², where N is the number of trades and k is the full-Kelly fraction. The optimal multiplier is about S/(S+1), so half Kelly is justified only after about 1/k² trades (the search summary said about 0.7/k²; I read only the abstract summary). For our tickets: a big parlay with full-Kelly k = 0.2% would need about 250,000 trades before half Kelly is justified, so those stay at the $1 minimum. A bankroll-builder leg with k = 5% needs about 400 trades. This gives a principled answer to "scale once the model is dialed in" (Blaine's Nov 22 goal) in place of an arbitrary trigger.
**Test.** Simulation plus our ledger. For each strategy lane (NFL NO-rung combos, NHL props, alt-line builders, big parlays), estimate k from preregistered forward results only, count N, and compute the recommended multiplier S/(S+1). Simulate bankroll paths with bootstrapped forward outcomes under fixed $1, the S/(S+1) rule, and flat half Kelly, and compare median log growth and drawdown. Check robustness to the model's edge being overstated by 50%.
**Expected.** The rule keeps big parlays at the minimum stake essentially forever, and lets high-hit-rate lanes scale after a few hundred settled forward legs. Use it as the default scaling trigger in the bankroll-scaling notes.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7549165




### 34 — NHL-PROPS-TOI-X-RATE-NEGBIN (priority: medium)
Fourth & Value FV-2026-02 (Sep 2026, not peer reviewed) covers 5,248 NHL games and 188,883 skater appearances, 2022-23 to 2025-26, validated chronologically. Splitting each player's **expected ice time** from his **production per minute**, with negative-binomial counts, beat historical per-game rates in all four prop markets: shots, goals, assists, points. The biggest gain was in shots (-0.0121 nats per appearance). Extra team context and a flexible ML model didn't help consistently. Their 130-game sportsbook comparison found no edge (every CI includes 0; three shadow picks lost 1.52u), and it lacked timestamped starters, line combinations, PP units and scratches. Those news inputs are exactly where we can add value. This is the same pattern as their NBA report: minutes models win, and team features don't.
**Test.** On our NHL props lane: compare the current per-game-rate (or whatever R_prod uses) shots/points model against a TOI x rate negbin model. TOI forecast inputs: last-10 TOI, PP-unit membership, line-combo position from same-day DailyFaceoff, back-to-back. Rate: shrunk per-60 shots and points. Train 2022-23 to 2024-25, validate 2025-26, then score forward 2026-27 nights only after preregistration. Metrics: log loss vs Kalshi ask, calibration by line, and hit minus ask on the top bucket. Key extension: the uplift when same-day line/PP changes move TOI (promotions or demotions).
**Expected.** Small log-loss gain overall, about 0.01 nats on shots. Larger value on nights with lineup changes, where the market is slow to move a promoted player's SOG line. Fits the NHL prop paper-trial gate (≥10 forward nights, ≥300 top-bucket legs).
**Sources.** https://fourthandvalue.com/research/nhl-forecasting-and-market-pricing.pdf




### 35 — NBA-PROP-UNDER-LEAN-3PM (priority: medium)
Oddsloft graded 147,660 NBA player props from 2025-26 against the consensus closing line. Unders won 51.5% overall and won more than half the time in every stat. 3-pointers lean the most: 53.8% unders on 17,577 props, against 53.5% break-even. Rebounds come next at 51.7%, then assists at 51.5%. Their explanation: streaky shooting makes the over harder to hit than the mean implies, so the distribution is right-skewed. Early 2026 NFL (6,481 props, small sample): rush attempts 55.8% unders, rushing yards 54.9%, but passing yards 54.1% overs. Kalshi player props are mostly "X+" thresholds (YES = the over). If our model or the de-vig price takes means from book lines, the YES side on 3PM ladders, and on rebound and assist ladders, may be priced too high, and that error multiplies across combo legs. This differs from #21, which is about the price band (favorite vs longshot). This one is about stat type and the direction of the line.
**Test.** Kalshi NBA prop settlements 2021+ (or as far back as our recorder goes), current season held out. Compare YES hit rate minus YES ask by stat (3PM, REB, AST, PTS, combos) and by threshold rung. Then test a per-stat downward shift (or a negbin / zero-inflated 3PM distribution in place of a normal around the line) for our Model % on log loss and Brier. Book side: use historical consensus closes where we have them, 2021-22 to 2024-25, validated on 2025-26.
**Expected.** 3PM YES legs come in about 1-3 pp below ask, worse at higher rungs. REB and AST about 1 pp. Improves calibration of the 3PM legs in combos, and may make NO / lower-rung substitutions on 3PM legs better value.
**Sources.** https://oddsloft.com/research/prop-results



### 36 — KALSHI-HORIZON-CALIBRATION (priority: low-medium; supports the Nov 25 early-entry order)
Glasson (SSRN 7683871, Nov 2026) took random samples of 1,500 Polymarket sports markets (166,657 eligible, Oct 2023-Sep 2026) and 1,500 politics markets. He priced them at 7 days, 1 day and 1 hour before resolution, clustering margins of error by event. Sports showed no favorite-longshot bias at any horizon, and only 3 of 28 buckets were off. The one miscalibration was politics at 7 days, where both tails won more often than priced, so prices were underconfident. That edge vanished at a 1c/share cost. For us: early-listed Kalshi markets (NFL/NCAAF days out, NBA props the night before) are where our early-entry rule bets. Polymarket sports looks efficient at 1d and 1h. The open question is whether Kalshi's thinner early books are underconfident at long horizons, as Polymarket politics was at 7d. That would favor entering favorites early and longshots late.
**Test.** Recorder price paths (research/listing_times/price_paths.json plus the historical Kalshi API), current season held out. For each market, take the mid/ask at listing, 72h, 24h, 6h and 1h before start. Reliability curves and the slope a of logit(outcome) on logit(price), by horizon and sport, with CIs clustered by game. Also hit minus ask for favorites (≥70%) and longshots (≤20%) at each horizon after the real fees and spread.
**Expected.** Probably near-calibrated at ≤24h (matches Glasson). If the slope is >1 at listing/72h (underconfident), early YES on favorites has positive hit minus ask. If not, the early-entry order has no calibration basis, and any early value has to come from model information (see #28, Rudd ladder).
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7683871



### 37 — ALT-SPREAD-LADDER-MOV-ELO (priority: low-medium; method)
Margin-of-victory Elo (arXiv 1802.00527, "Predicting outcomes for games of skill by redefining what it means to win", NFL): fit a separate Elo rating for every margin threshold k ("team beat the opponent by more than k"). Together, the per-k win probabilities give the full point-spread distribution for an unplayed game. The authors compare it with Vegas lines. Kalshi prices whole alt-spread and total ladders (wins by 3.5+, 7.5+, 10.5+, ...). Most single-number models assume a normal or Skellam shape around one mean, which misprices key numbers (NFL 3/7/10) and fat tails. Per-rung ratings learn each rung directly, so they could find ladder rungs where Kalshi's ask breaks from a consistent distribution, which complements #24.
**Test.** NFL and NCAAF 2021+ (NBA too, with smaller margins), current season held out. Fit margin-threshold Elo for k = 0.5 to 21.5 (NFL) with tuned K per rung and a monotonicity fix (isotonic across k). Compare against our current spread model (mean + normal/empirical residual) on rung log loss, rung by rung, and against Kalshi asks where we have alt-spread history (hit minus ask by rung). Also try blending: the margin-Elo shape centered on the market mean.
**Expected.** Little gain at the main line. Better calibration at key-number rungs and deep rungs (≥10.5), where a normal shape is worst. Bettable only if Kalshi rung asks come from a smooth shape.
**Sources.** https://arxiv.org/abs/1802.00527



### 38 — CBB-20PT-FAVORITE-SPLIT (historical, priority: low-medium)
Paul & Weinbach (2005, J. Economics & Finance 29(3):403-408), NCAA basketball spreads 1996-97 to 2003-04: the market was efficient overall, but underdogs of 20+ points covered more than a fair bet allows. The home-team split runs the opposite way to other sports: big *home* favorites won more than implied. So the 20+ dog edge is concentrated in road favorites, and big home favorites keep covering. November is full of 20+ buy-game spreads (power conference at home vs low-majors), so it matters now. In the transfer-portal and tempo era it may have decayed, flipped, or grown. Kalshi CBB spreads and alt rungs let us bet both sides.
**Test.** CBB closing spreads 2021-22 to 2025-26, current season held out. Bucket |spread| ≥20, ≥15 to <20, 10 to <15, and split by home/away/neutral favorite. Cover rate minus 50% with game-level CIs, plus BH correction alongside the other historical-trends tests. On Kalshi, hit minus ask on equivalent rungs (fav -19.5 and deeper) for 2026-27 forward only after preregistration.
**Expected.** Most likely near efficient now. If any edge survives, it is road 20+ dogs (garbage-time margin compression) and maybe home 20+ favorites in November buy games (bench depth vs low-majors). Log it in the historical-trends catalog either way: held, decayed or flipped.
**Sources.** https://ideas.repec.org/a/spr/jecfin/v29y2005i3p403-408.html

### 39 — NFL-LOOKAHEAD-TO-REOPEN-OVERREACTION (priority: medium)
NFL lookahead lines are posted a week early and reopen Sunday night after that week's games. Big lookahead-to-reopen moves are mostly recency: the 4for4 Week 13 table (Nov 25 2026) has SF@NYG +3 to +6.5, KC@LAR -3.5 to -1.5, DAL@SEA -4.5 to -6. The claim: when a reopen move of ≥2 points (or one crossing a key number 3/7) comes from one game's result rather than injury news, the market has overreacted, and the side the move went against beats the close or covers more than 50%. Kalshi NFL spreads list days early, so we can take the "fade the reopen move" side early, and this also tests our early-entry rule.
**Data.** Lookahead and Sunday-night reopen lines 2021+ (4for4 weekly lookahead reports and other archives; Firecrawl within budget), closing lines, results, and an injury flag (a starting QB or 2+ starters newly out in the week's injury news).
**Test.** 2021-2025 seasons, 2026 held out. For |reopen - lookahead| ≥2 with no injury flag: the share of games where the close moves back toward the lookahead line, and the ATS cover of the side the move went against. Split by key-number crossings. Compare with injury-driven moves as a control, since those should stick.
**Expected.** Partial reversion: maybe 55% of non-injury moves give back ≥0.5 point by the close, and the side the move went against covers about 52-53% (weak). Usable mainly as an entry-timing filter on Kalshi spreads, not a standalone bet.
**Sources.** https://www.4for4.com/2026/w12/week-13-nfl-odds-lookahead-lines-report



### 40 — KALSHI-YES-OPTIMISM-TAX-SPORTS (priority: high)
Becker (SSRN 7217640, posted Aug 2026) studied 72.1M Kalshi trades, Jun 2021-Nov 2025. Aggregate prices are calibrated, but YES contracts underperform NO contracts bought at the *same cost basis* by up to 64 pp, concentrated at longshot prices. That's an "optimism tax" on the affirmative framing. Takers average -1.12% excess return per trade and makers +1.12%. Makers' returns are the same in both directions, so they're absorbing biased flow, not forecasting better. About three-quarters of taker losses come from execution within price-direction cells, and almost none from longshot bias proper. The transfer runs from 0.17 pp (financial) to 7+ pp (media/geopolitical); the sports figure has to be read from the paper. For us: our props and combos are almost all YES-taker. Two levers follow. (a) Where the same view can be expressed as NO (e.g. NO on "X+" instead of YES on a lower rung, or NO on the other team's ML or spread), it may be cheaper. (b) Resting limit orders (maker) instead of crossing the spread collects the transfer rather than paying it, but only away from news times (Mace-Johnson, library).
**Test.** Recorder trade/price history for Kalshi sports singles 2021+ (whatever we hold), current season held out. Realized return of YES vs NO at equal cost-basis buckets (1-10c, 10-30c, 30-70c, 70-90c, 90-99c) by sport and market type (ML, spread, total, props). Then on our own ledger: our fills split maker vs taker, and the counterfactual using the equivalent NO leg for each YES leg we took. Prereg: we switch only if the NO/maker version has better forward hit minus price over ≥200 legs.
**Expected.** A sports transfer smaller than media's but positive, likely 1-3 pp at <30c, so YES longshot legs in big parlays carry an extra tax. A maker fill policy with cancel-before-news should add about +1% per single leg. Combos are RFQ, so the maker route there is the IDEA-27 "be the house" question.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7217640 ; tooling: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6583921



### 41 — NBA-HOME-B2B-EAST-DISADVANTAGE (historical, priority: low-medium)
Ashman, Bowman & Lambrinos (2010, J. Sports Economics 11(6):602-613), 19 NBA seasons: the home team on the 2nd night of a back-to-back, facing a visitor on 1-2 days' rest, did poorly against the spread. It was worse when the home team had travelled 1-2 time zones *east* between the games, e.g. back home from a road game out west. This is the inverse of the catalog's NBA02 (fade road B2B) and differs from NBA16 (generic eastward travel). The market may have learned to discount road B2Bs but still gives home teams full home court. Caution: a 2022 JSE paper (doi 10.1177/15270025221100202) finds post-2017-CBA schedule changes (fewer B2Bs, no 4-in-5s) largely erased the old eastward-travel scoring effect, so this may have decayed. Today's version runs through star rest, which the closing line partly prices (#02).
**Test.** NBA 2021-22 to 2025-26 closing spreads, current season held out. Home team on the 2nd night of a B2B vs visitor with ≥1 day rest: ATS cover rate and margin residual vs close. Split by home team's travel between games (east 1-2 TZ / same TZ / west) and by whether a top-2 usage player sat. Also Kalshi game-line and team-total hit minus ask, forward only. Add as NBA-new to the historical-trends catalog with held/decayed/flipped.
**Expected.** Likely mostly priced now. A residual of maybe 1 point vs the close in the east-travel subset if anything survives. Totals may show it better (tired home defense means the visitor's team total goes over).
**Sources.** https://ideas.repec.org/a/sae/jospec/v11y2010i6p602-613.html ; https://journals.sagepub.com/doi/full/10.1177/15270025221100202



### 42 — NBA-LINE-SHARE-ROLE-SIGNAL (priority: medium)
Propsguru (Oct 2026 method post, no results yet) builds NBA minutes as an EWMA baseline adjusted by a market signal. The signal is a player's current points line as a share of his team's implied total, vs his historical share. An unusual jump means the book expects a bigger role (a teammate out, a rotation change). Only part of the shift is credited to minutes, since some of it is usage. Their split is train 2023-24, validate 2024-25, test 2025-26, forward 2026-27, against last-game, last-5 and season-average baselines. Our angle: books move a player's *points* line fast on news, but Kalshi's REB, AST, 3PM and combo ladders for the same player, and his teammates' ladders, may lag. A sudden line-share jump is a cheap, timestamped role-change detector that needs no injury parsing, and it feeds the TOI/minutes x rate structure (#34 is the NHL analog).
**Data.** Timestamped book points lines and spreads/totals (team implied totals) 2021+, our Kalshi ladder asks with timestamps, box-score minutes.
**Test.** Train 2021-22 to 2023-24, validate 2024-25 and 2025-26, current season held out. (1) Minutes MAE: EWMA vs EWMA + line-share adjustment (fraction credited to minutes tuned on train). (2) Event study: when share z ≥ 2 vs the player's EWMA share, compute Kalshi hit minus ask for that player's non-points ladders and his teammates' ladders, in the window between the book move and the Kalshi reprice. Prereg the threshold.
**Expected.** Minutes MAE gain of about 0.3-0.6 minutes on role-change nights only. Kalshi non-points ladders lag for 15-60 minutes after a book points move, worth 2-5 pp hit minus ask in that window, at low volume (a few legs per night).
**Sources.** https://www.propsguru.com/blog/inside-propsguru-how-we-build-and-evaluate-nba-player-prop-prediction-models



### 43 — NHL-SURPRISE-BACKUP-UNDERREACTION (priority: medium; extends #06)
Mysports.AI (preliminary, preregistered Oct 20 2026) studied 1,801 DailyFaceoff goalie confirmations from 2025-26 against Polymarket NHL odds. A confirmation moves implied win probability only about 0.15 pp on average over 3 hours, with a half-life of about 1 hour (range 30 min-2 h). An *unexpected backup* start (as defined in the study) moves the team only about 0.5 pp in total, from 6 h before confirmation to puck drop, and only 12.6% of those moves reach 3 pp. Industry lore puts the goalie gap at up to 3-5 pp. 49% of starters are confirmed more than 3 h before puck drop, and 36% only at warm-ups (about 35 min before). Either the market had already priced the projection, which the study's surprise definition misses, or it underreacts to real goalie gaps. Their takeaway: estimate the goalie gap early rather than race the tweet. For us: when our goalie-gap model says the confirmed surprise starter is worth ≥2 pp but Kalshi moved <1 pp, fade the team with the surprise backup.
**Test.** NHL 2021-22 to 2025-26, current season held out. Label surprise starts with their rule (team played yesterday and #1 played → backup expected; else the season-starts leader). Model gap = GSAx/60 (or our goalie rating) difference x expected shots. Compare closing ML implied vs realized win rate for the surprise-backup team, bucketed by model gap. Then Kalshi forward: hit minus ask on the opponent ML, puck line and opponent team-total over, entered in the window after confirmation, preregistered.
**Expected.** If underreaction is real, about 1-3 pp of realized win rate below the close for surprise-backup teams in the top model-gap tercile. If the close already prices it, the result is null, and #06 becomes a timing-only measure.
**Sources.** https://mysports.ai/en/research/nhl-starting-goalie-odds/ ; https://www.dailyfaceoff.com/starting-goalies/


### 44 — KALSHI-WHALE-FLOW-NOT-INFORMED (priority: low-medium)
Deleep, Lee, Bai, Suresh & Dhawan (SSRN 6322678, 2026) find that prediction-market prices carry structural biases rather than one universal favorite-longshot effect. They report a "Yes Bias" in mention markets once contract timing is controlled for, and that large "whale" traders are often not informed: they trade on conviction and lose expected value to smaller traders. Commentary sentiment showed no link to edge. (Abstract-level summary only; the full text did not load this run.) For us: big prints on Kalshi sports ladders and combos should not be treated as sharp signals, and might be worth fading when they push price away from our model.
**Test.** Kalshi public trade history for NBA/NHL/NFL game and prop markets, 2024+ (where available), current season held out. Flag trades in the top 1% by contract count per market. Measure the price path 5/30/120 min after vs the settled outcome: does the flagged side's direction predict settlement better than the pre-trade mid? Split by trade direction (YES taker vs NO taker) to check the Yes Bias in sports. Preregister: model-vs-market disagreement after a whale print → hit minus ask on the side opposite the whale.
**Expected.** Whale prints have ~zero predictive value beyond the pre-trade mid. Any post-print overshoot reverts, worth maybe 1-2 pp on the opposite side in thin markets, and only rarely.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6322678 ; https://zenodo.org/records/18821864 ; https://vvv.quantpedia.com/how-wise-is-the-crowd-in-prediction-markets/


### 45 — PROP-OVER-TAX-BOOK-BENCHMARK (priority: high)
Two independent 2026 studies say de-vigged sportsbook prop prices overprice the over. Upside.tools (Matt Downs, Oct 27 2026; 252k+ graded props) found overs hit less often than their no-vig price at every book: Caesars −2.3 pp, DK −1.4, BetRivers −1.3, Hard Rock −1.2, FD −1.1, bet365 −0.8. On the same props, Kalshi was −0.3 and Novig −0.3. At DK the tax was 1.7 pp in the NBA, 1.9 in the NFL, 2.1 in MLB and about 0.3 in the NHL. It was worst on NFL rush attempts (−3.7), NFL rush yards (−3.3), NBA threes (−2.5), NBA PRA (−1.8) and NBA rebounds (−1.7). NHL points and assists showed none. When a price beat DK's close by 2+ pp, about 95% of that edge was real on unders but only about 33% on overs. Calibrated Sports (Study 01, NFL props 2023-25, n=44,198, game-block bootstrap; not preregistered) found the de-vigged DK/FD/MGM close priced overs at 0.488, and they cleared 0.4637 of the time (−2.43 pp, CI −3.13 to −1.72).
For us: (a) any feature or fair-value check that uses de-vigged book prop prices should shrink overs by a stat-specific amount (or use the multiplicative/power de-vig, then an over offset) before comparing to Kalshi; (b) Kalshi over legs that look +EV against book fair are partly illusory, while Kalshi under legs that look +EV are mostly real; (c) grade our CLV against the Kalshi close, not a book close.
**Test.** Our stored book prop closes (NBA and NFL; 2021+ where available, current season held out). Realized minus de-vigged over rate by sport x stat x book, with a game-block bootstrap. Fit a per-stat over offset on training seasons and apply it to the holdout. Compare model log-loss and Kalshi hit minus ask for legs chosen with vs without the offset. Also check whether Kalshi's own prop ladders show any residual over tax (the study says about 0.3 pp).
**Expected.** A 1-2.5 pp over-side correction in the NBA/NFL (about 0 in the NHL), which should improve calibration of book-derived features. Fewer false-positive over legs in combos. Existing over-heavy combo edges shrink by roughly two-thirds.
**Sources.** https://upside.tools/research/beat-closing-line-still-losing ; https://www.calibratedsports.com/studies/market-calibration


### 46 — PREGAME-ML-MOVE-OVERREACTION-AND-NBA-WEEKEND (priority: medium-high)
Simon, J. (2025, Int. J. Sport Finance 20(4), doi 10.1177/15586235251394815) found that pregame moneyline prices in the NFL, NBA and NHL show significant *negative autocorrelation*: an earlier move tends to partly reverse, so books overreact to information. This generalizes his earlier MLB result. He also found an NBA *weekend effect*: prices get more accurate in the hours before weekday games than before weekend games. Individual closing moneylines are still mostly accurate. (Abstract-level; the full text is paywalled.) This bears directly on our standing order to bet early at the earliest good price. If moves overshoot, entering right after a sharp move is worse than waiting, while fading the move (or entering in the opposite direction) may capture the reversal. On Kalshi, which often follows books, the same overshoot may show up in game markets and correlated prop ladders.
**Test.** Book ML snapshots (open, then hourly to close) for NBA/NHL/NFL 2021+, current season held out. Regress each move from t to t+1 on the prior move from t-1 to t; then the prior move on (close minus price at t) and on realized win rate vs the price at t. Split NBA by weekday vs weekend. For Kalshi: the same on game-market mid snapshots where logged, and the outcome is hit minus ask for entries 1-3 h after a ≥3 pp move, in the move's direction vs against it. Preregister the move threshold and window.
**Expected.** About 10-25% of a large early move reverses by close. Fading 3+ pp moves is worth about 0.5-1.5 pp vs entering with them. Weekend NBA lines are noisier near tip, so there is more model edge on weekend slates. This also tells us whether "earliest good price" should wait out fresh steam.
**Sources.** https://doi.org/10.1177/15586235251394815 ; https://aura.american.edu/articles/journal_contribution/Autocorrelation_and_Weekend_Effects_Inefficiencies_in_Moneyline_Movement_for_Three_Major_Sports/30546263


### 47 — CBB-SINGLE-MEETING-REVENGE-FAVORITES (historical, priority: low-medium)
Old Gold Sheet trend, quoted in Card Player columns (Men Nguyen, Vol. 17 No. 6; Layne Flack, Vol. 18 No. 5; early-to-mid 2000s). In college basketball conference-tournament games, *favorites* that lost the only regular-season meeting with that opponent went 61-38-1 ATS (61.2%). A later Gold Sheet update had them at 91-66-2 (58%). Revenge-seeking *underdogs* were 71-86-5, later 198-218-8 (47.6%). So the read is: the better team bounces back after a fluke loss, and the public overrates "revenge" for the weaker team. These are small, old, data-mined samples. Worth a cheap retest because conference tournaments come every March, and the same logic may extend to regular-season second meetings (favorite that lost the first meeting by a small margin or as a favorite).
**Test.** CBB 2021-22 to 2025-26 (current season held out). Conference tournament games where the teams met exactly once in the regular season. Split by the current favorite having lost vs won that meeting. ATS cover rate vs the 52.4% break-even, plus model residual (our margin prediction minus result) to see whether our model already captures it. Extension: regular-season rematches where the favorite lost meeting 1 as a favorite. Bootstrap by game.
**Expected.** Most likely decayed toward 50-52% in the modern market. If it holds, about 54-56% ATS for revenge favorites on a few dozen games a year, with spread and team-total overs on Kalshi as the vehicle. Mainly useful as a "don't back revenge dogs" filter for March combos.
**Sources.** https://www.cardplayer.com/cardplayer-poker-magazines/87-men-nguyen-17-6/articles/13872-revenge-in-conference-tourney-games ; https://www.cardplayer.com/cardplayer-poker-magazines/65557-layne-flack-18-5/articles/14598-some-myths-in-conference-tournaments


Addendum to #44 (counter-evidence): Jha, Kemper, Abarca & Papazyan (SSRN 6642738, 2026) studied every Polymarket NFL moneyline trade in 2025-26 (285 games, 1.42M trades, 99,891 wallets). The top 1% of wallets made 91% of volume and profit, entered faster after unexpected plays, and drove price moves; small wallets lost by taking their prices. So in *live* NFL game markets the big players look informed, unlike the Deleep et al. mention-market result. #44's test should split pregame vs live, and by sport, and should not assume big prints are uninformed. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6642738

### 48 — NHL-TRAVEL-TIMEZONE-GOALIE-TOTALS (priority: medium)
A retrospective study of 2013-2020 NHL data (J. Science and Medicine in Sport, 2022, S1440-2440(22)00439-X) links time-zone changes and travel distance to worse team performance, including goal differential and save-percentage measures (abstract-level). A 2026 betting blog (myhockeybet, unverified) claims road goalies after 1,200+ miles between consecutive games averaged .898 SV% vs .912 on 3+ days' rest. Our log has NBA travel and rest items but no NHL travel or time-zone hypothesis. For us: the team-total over against a traveled, tired road goalie, plus the game total and the opponent ML.
**Test.** NHL 2021-22 to 2025-26 (current season held out). For each road start: miles since the previous game (arena coordinates), time zones crossed and direction, days of rest, and the starting goalie's prior GSAx. Outcomes: goalie GSAx/60 and SV% in that game, opponent goals vs closing team total, game goals vs closing total. Regress on travel and rest controlling for goalie quality and opponent xGF. Check whether the closing total already moves with travel.
**Expected.** About 0.005-0.01 SV% drop for 1,200+ mile, 0-1 rest-day road starts (about 0.15-0.3 goals), mostly priced into the close. Edge, if any, is 1-2 pp on opponent team-total overs in the subset with eastward travel and back-to-backs.
**Sources.** https://www.jsams.org/article/S1440-2440(22)00439-X/abstract ; https://myhockeybet.com/articles/how-back-to-back-road-trips-alter-goalie-save-percentages-and-shift-nhl-totals-markets/


### 49 — KALSHI-COMBO-SUBSET-CONSISTENCY (priority: medium)
Moshrefi, Rana & Viswanath, "LOPMM: A Low-Order Parlay Market Maker" (arXiv 2607.18299, 2026) report from 7 days of Kalshi parlay trades that "87.03% of the trades have at most 13 legs and 95.13% have at most 20", and argue that parlays sharing legs are structurally correlated, so pricing each leg combination in its own independent book wastes information. On a replay of 83 Kalshi NBA games, independent parlay books "lose $174,050 in aggregate while LOPMM earns $31". It is not stated that Kalshi prices combos this way today; that is my hunch to check. If Kalshi's quotes for a combo and its sub-combos are set separately, they can disagree with each other: an N-leg quote can be cheaper than its (N-1)-leg sub-combo times the remaining leg's price. That is a direct value screen that needs no model. It is different from #19 and #31 (markup vs the product of the legs). This compares combos with each other.
**Test.** From the read-only combo RFQ/quote logs, take every pair where combo B = combo A plus one leg L, quoted within about 5 minutes. Compute the ratio r = ask(B) / (ask(A) * mid(L)), and model-adjust for correlation between L and A using our copula (#20). Log the rate of r < 1, and r by leg count and sport. Then check whether low-r combos win more than their price implies on settled 2025-26 combos (hold out the current season if the logs reach back that far; otherwise go forward-only paper).
**Expected.** My guess, not a measured number: r falls below about 0.95 in some 5-15% of pairs with 5+ legs. A low-r pick is worth a few pp of EV per combo before any model edge.
**Sources.** https://arxiv.org/abs/2607.18299

### 50 — NBA-ROLE-SIMILAR-VACANCY-MINUTES (priority: low-medium; outside evidence for our open round-72 idea)
Guan & Zhou, "Who Fills the Gap? Role Similarity and Teammates' Minutes When NBA Players Are Ruled Out" (arXiv 2611.34688, Nov 25 2026). Data: 2,441 team-games from 2023-24 to 2025-26 where a core player was ruled out (injury reports stamped 6+ hours before tip). Abstract: "one within-case standard deviation more similarity in role profile (three-point attempts, assists and rebounds per minute) goes with about 0.63 more minutes", but the association "is small and yielded no statistically detectable reduction in the error of the retrospective minute forecasts we tested." Our nba_sims round 72 left open the idea that "a pregame-known teammate's absence may improve workload prediction only when the candidate and absent player share a substitutable role". This paper gives that idea a prior: the effect is real but probably too small to beat the minutes gate. Use it to decide compute priority, not as a reason to build a feature now.
**Test.** Add the paper's role vector (3PA, AST, REB per minute; similarity to the combined profile of all ruled-out rotation players) to the round-71/72 minutes hurdle. Train on 2021-22 to 2024-25 and hold out 2025-26 plus the current season. Pass only if log loss improves and the prop-over hit rate improves vs closing lines on the replacement players' minutes and PRA props.
**Expected.** About +0.6 min per SD (from the paper). Likely no significant log-loss gain, so drop it if it fails once. Possible pocket: the most-similar backup when the line moved less than 1 point on news.
**Sources.** https://arxiv.org/abs/2611.34688 ; internal: research/codex_buckwild_2026-11-17/lanes/nba_sims/round_72/REPORT.md

Library notes (not new hypotheses): Angelini & De Angelis (arXiv 2606.07811, 2026), on real-time prediction markets: a one-minute change in benchmark probability goes with "only about a 0.64-for-one contemporaneous change in market prices"; the missing part predicts drift, and underreaction is larger when liquidity is low. This is in-game evidence for the Kalshi-lag idea already logged (#42 / STRATEGY_CONCLUSIONS). Historical: Gandar, Zuber, O'Brien & Russo (J. Finance 1988), NFL point spreads: "statistical tests cannot reject market rationality while the economic tests do reject market rationality". The lesson is to gate models on simulated betting P&L after hold, not only on calibration or efficiency regressions. That supports #28.


### 51 — NBA-PARTY-CITY-B2B-ATS (historical, priority: low-medium)
Santucci & Lax, "Causal Hangover Effects" (arXiv 2412.21181, econ.EM, Dec 2024). They use NBA data for 2010-11 to 2016-17, plus MLB, and look only at games played back-to-back within 24 hours. Abstract: "visiting a city with active nightlife the day prior to a game does have a statistically significant negative effect on a team's likelihood of meeting bookmakers' expectations for both NBA and MLB". The intro adds that NBA points allowed are hurt too, that "we realize a profitable betting scheme for MLB", and that "if players rest more than 24 hours after visiting a 'party city', the hangover effect dissipates." Our B2B items (#02, #09, #41) use rest and travel only, not where night 1 was played. I haven't checked the paper's city list, so don't assume it; build our own nightlife index and set it before looking at results.
**Test.** NBA 2021-22 to 2025-26, holding out the current season. Road and home teams on night 2 of a back-to-back. Flag night 1 played in a preregistered set of nightlife cities (fix the list before testing, e.g. by a published nightlife ranking). Outcomes: ATS vs closing spread, opponent points vs closing team total, and the team's star minutes/points vs prop close. Control for travel miles, time zones, and home/away. Placebo: same cities with 2+ rest days.
**Expected.** My guess: 1-3 pp ATS and a small opponent-team-total over lean in the flagged subset, possibly priced in since 2017. Small sample (a few hundred games a season), so treat it as a model feature, not a standalone rule.
**Sources.** https://arxiv.org/abs/2412.21181


### 52 — NFL-CLIMATE-MISMATCH-TEMP-SPREAD (historical + 2025 paper, priority: medium; game side, separate from library idea 15 NFL-DOME-COLD receiving props)
Borghesi (J. Econ. & Business 2007, doi 10.1016/j.jeconbus.2006.09.001) used 5,463 NFL games from 1981-2004. Abstract: "identification of a mispriced acclimatization advantage associated with games played in extreme temperature conditions ... this information is not efficiently incorporated into bet prices." Roberts et al. (PMC12962687, 2025) used official gamebook temperatures for 2017-25, in games between a cool-climate team (>39° N) and a warm-climate team (<39° N): "North team win probability declined as game-day temperature increased (OR = 0.974 ...)" and "point differential was negatively associated with temperature (β = -0.175 ...)", which is per °C. The effect is strongest for games played in the South (β = -0.152). The 2025 paper does not control for the spread, so whether it's priced is open. Borghesi says it wasn't through 2004. Our library has only the dome-cold receiving-prop idea (#15, flagged underpowered). This tests the ATS/ML side, which has far more games. December-January slates with big temperature gaps are coming now.
**Test.** NFL 2017-2025 regular season, with the current season held out. Games between North and South teams (indoor games coded as about 21°C or dropped). Regress the cover margin vs the closing spread (North perspective) on gamebook kickoff temperature, a location dummy, and their interaction. Also check the ML vs de-vigged close, and a split for dome-based South teams. Run Borghesi's extreme-bucket version too (≤ 0°C, ≥ 27°C).
**Expected.** If unpriced, about 0.15 pts per °C (from the paper) means a 15°C gap moves about 2 pts, roughly 5-6 pp ATS. My guess is that most of that is now priced, leaving 1-3 pp in the extreme buckets. Use it as a model feature for spread and ML legs.
**Sources.** https://pmc.ncbi.nlm.nih.gov/articles/PMC12962687/ ; https://doi.org/10.1016/j.jeconbus.2006.09.001


### 53 — NBA-CUP-POINT-DIFF-INCENTIVE-MARGIN (priority: low-medium; for next November, since 2026 group play is over)
NBA Cup group-stage ties are broken by point differential, so final-night games can come with explicit margin targets. SI's 2026 live tracker: "A win by 14 or more points combined with a Pistons loss, Hawks loss, Heat loss, and the Nets win the tiebreaker in East Group A". TSN's final group-slate betting preview: "Toronto's point differential must finish above them to advance." CBS says Boston "fattened up against the rest of their group". Our library lists the NBA Cup only as a stub with no evidence ("No dedicated NBA Cup feature found"). Claim: when a team still in the race needs a margin, it keeps starters in and presses late. That widens the final margin past the close, so the favorite with the margin need covers more, and the team total and game total go over through late fouling and pressing.
**Test.** NBA Cup group games 2023-2025 (hold out 2026). Hand-code, from that day's clinching-scenario articles, whether each team entered its game needing a margin, and what margin. Outcomes: cover margin vs closing spread, team points vs closing team total, starters' 4th-quarter minutes, and the share of garbage time. Compare with matched regular-season games of the same spread size. N is small (about 60 group games a year), so treat any result as a prior for a model flag, not a rule.
**Expected.** My guess, not measured: in qualifying games, the team needing the margin covers 55-60% vs a 50% base, and starters play 2-4 more minutes in the 4th quarter. Books may already shade these games by 1-2 points.
**Sources.** https://www.si.com/nba/nba-cup-bracket-live-updates-tracking-tiebreakers-clinching-scenarios-schedule ; https://www.tsn.ca/betting/article/setting-the-pick-nba-cup-final-group-stage-slate/ ; https://www.cbssports.com/nba/news/2026-nba-cup-bracket-schedule-group-stage-winners-and-losers/


### 54 — MIDSEASON-COACH-CHANGE-MARKET-LAG (priority: medium; live case: Wizards, Keefe fired Nov 28 2026)
Logged Nov 30 2026 ~12:10 AM PT. Our library only has a null lead on interim coaches in CFB bowl games; nothing on in-season firings vs the line. Outside evidence, quoted from abstracts:
- Brazil Serie A, 2010-2020, "4,180 official league games and 379 within-season coaching replacements": "significant positive effects on ROI for bets to win for games 5, 7, and 8 following a dismissal, as well as for games 4‒6 following a resignation."
- Bernardo et al. (QREF, 2019; big-4 European soccer leagues): "Sports betting market is inefficient in its semi-strong form" and "The effect of head coach replacement under certain conditions is positive."
- Soebbing, Wicker & Weimar (J. Sport Mgmt 2015; 13 Bundesliga seasons, betting lines as expectations): "positive effects are evident 8 weeks after the leadership change". That means the market is slow to credit the new coach.
- Opposite signs. Audas, Dobson & Goddard (2002, English football, historical): teams that changed manager in-season "under-perform over the following 3 months" and show higher variance. Lundkvist et al. (2026, "The sacking illusion", 331 changes) asks whether bounces are just regression to the mean. NBA: the new coach had the better win% in "about sixty-one percent" of all midseason changes in NBA history (raw win%, not vs the line).
**Claim.** After a midseason firing, the market is slow to update. Lines keep pricing the team on its season-to-date record, and the bounce (regression plus the new coach) shows up vs the close a few games in (games about 3-10), not in game 1.
**Test.** NBA and NHL 2021-22 to 2025-26 midseason firings (hold out 2026-27; Wizards/Keefe is the first forward case), plus CFB interim coaches after midseason firings. Outcome: cover margin and ML result vs the de-vigged closing line, for games 1-2, 3-10 and 11-20 after the change. Control: same-team pre-change residuals, and matched teams with equally bad records that did not fire their coach (that isolates mean reversion). Also check team totals, and the new coach's pace change vs the closing total.
**Expected.** My guess, not measured: +1 to +2 pts ATS in games 3-10 (roughly 53-55% covers). N is small (about 3-6 NBA firings a year), so use it as a model prior or flag, not a rule. Read a null result as the market already pricing it.
**Sources.** https://www.researchgate.net/publication/391525117_Betting_inefficiency_after_football_coaching_replacements_in_Brazil ; https://www.sciencedirect.com/science/article/abs/pii/S1062976917304167 ; https://doi.org/10.1123/jsm.2014-0089 ; https://doi.org/10.1016/S0148-6195(02)00120-0 ; https://doi.org/10.1080/02640414.2026.2698238 ; https://www.researchgate.net/publication/285924524_Does_Midseason_Change_of_Coach_Improve_Team_Performance_Evidence_From_the_NBA ; live case https://www.nba.com/news/wizards-relieve-brian-keefe-of-coaching-duties


### 55 — NHL-LOSER-POINT-TIED-LATE-PASSIVITY (priority: medium; historical + 2024 model; for 60-minute 3-way and totals)
Logged Nov 30 2026 ~12:40 AM PT. Our library has nothing on the NHL loser point or 3-point games. (The repo has shootout/OT items, but none on incentive-driven play when tied late.)
- Santos (2024, Atlantic Economic Journal, doi 10.1007/s11293-024-09800-4) uses a dynamic offense/defense model applied to the NHL. It found that "removing the overtime period, disproportionally increasing the rewards for a win, or removing the point that is currently awarded to the team that loses the shootout at the end of overtime, would all lead to the adoption of more offensive strategies during the game." So the current system pushes teams toward defense when tied.
- Easton & Rockerbie (2005, J. Sports Economics 6(2):178-202, historical) predict incentives differ "depending on the relative quality of the contestants and whether the contestants compete in the same conference", with "more effort ... devoted to conference contests". The abstract says the empirical data support this.
- Cisyk (2026, Sports Innovation Journal, doi 10.18060/28909) shows by simulation that a 3-point (IIHF) system would change game importance vs the current shootout system. That's a supporting mechanism only, with no scoring data.
**Claim.** When an NHL game is tied late in the 3rd, both teams take the guaranteed point. Scoring in the last ~10 min of tied games drops below the pace of non-tied states, so 60-minute ties happen more often than a constant-rate Poisson/Skellam model implies. If books and Kalshi price the 3-way "tie after regulation" leg and regulation totals off a constant-rate model, the draw leg is underpriced and late overs are overpriced. The effect should be stronger for non-conference games (the loser point costs a same-conference rival nothing extra) and weaker for teams chasing playoff spots late in the season.
**Test.** NHL 2021-22 to 2025-26 play-by-play (hold out 2026-27). (1) Goal rate per 60 at 5v5 by score state and minute bucket of the 3rd; compare tied in minutes 50-60 vs tied in minutes 40-50, and vs 1-goal states, with team strength controlled. (2) Actual rate of games tied after 60 vs the 3-way closing draw price (de-vigged) and vs our Poisson model's implied draw rate. (3) Splits: same division, same conference vs cross-conference, and standings leverage. Also check Kalshi's regulation-result markets, if they're listed, for the same gap.
**Expected.** My guess, not measured: the tied late-3rd goal rate is 10-20% below early-3rd tied play, and the actual draw rate is 1-2 pp above a constant-rate model's. If the 3-way close already prices this, it's a modeling fix only (feed it into our NHL total/ML model), not a bet signal.
**Sources.** https://link.springer.com/article/10.1007/s11293-024-09800-4 ; https://doi.org/10.1177/1527002504264424 (https://www.researchgate.net/publication/247739034_Overtime_Rules_and_Incentives_in_the_National_Hockey_League) ; https://doi.org/10.18060/28909


### 56 — NFL-SCORE-STATE-PENALTY-ASYMMETRY (priority: low-medium; 2nd-half totals, backdoor covers, live lines)
Logged Nov 30 2026 ~1:10 AM PT. Our library says "No verified causal crew-to-total/prop effect size" for NFL penalties and has nothing on penalties by score state.
- Polman, et al. (Judgment and Decision Making 15(3):353-370, doi 10.1017/S1930297500007166), a field study with "332,239 observations including 27,350 transgressions" in NFL games: "offensive players fouling more when their team is losing (vs. winning) and defensive players fouling more when their team is winning (vs. losing)."
**Claim.** Penalties tilt toward the trailing team on both sides of the ball. When the leading team is on defense, it commits more fouls, which hands the trailing offense yards and automatic first downs. The trailing team's own offensive fouls kill some drives, but defensive fouls (DPI, defensive holding) move the ball much more. Net, the trailing side gets extra yardage late. That would mean more late scoring by underdogs that fall behind, and so (a) more backdoor covers by trailing dogs, (b) 2nd-half and live overs in games with a clear leader, and (c) more underdog receiving yards when trailing. These hold only if spread/total models use score-neutral penalty rates.
**Test.** nflfastR play-by-play 2021-2025 (hold out 2026). (1) Accepted penalty yards and automatic first downs per drive, split by side of ball (offense/defense) and score state (leading/trailing/tied), controlling for WP, quarter and pass rate. That checks whether Polman's result holds in recent seasons and what it's worth in yards. (2) The net penalty-yard edge to the trailing team in Q3-Q4, and whether it predicts 2nd-half points over the closing 2H total and ATS results when the favorite leads at halftime. (3) Interaction with the referee crew (nflreadr officials) to see whether some crews amplify it.
**Expected.** My guess, not measured: a net 3-8 penalty yards per 2nd half to the trailing team, worth maybe 0.3-0.8 points. It's small, so mostly a 2H-total and live-line model term, not a standalone bet. If (1) doesn't replicate, drop it.
**Sources.** https://doi.org/10.1017/S1930297500007166 ; https://www.researchgate.net/publication/341910593_Harbingers_of_foul_play_A_field_study_of_gainloss_frames_and_regulatory_fit_in_the_NFL


### 57 — NBA-ROUND-NUMBER-STAT-HEAPING (priority: medium; props and Kalshi floors at 9.5/10+, 19.5/20+)
Logged Nov 30 2026 ~1:40 AM PT. Our library lists double-doubles as "No quantified evidence found" and has nothing on round-number goal-chasing.
- Pope & Simonsohn (2011, Psychological Science 22(1):71-79, doi 10.1177/0956797610391098), historical MLB evidence. The abstract says "round numbers in performance scales act as reference points and that individuals exert effort to perform just above rather than just below such numbers", and that MLB players change their behavior late in the season "seeking to finish with a batting average just above rather than below .300". Birnbaum's summary quotes them: batters are "nearly 4 times as likely to end the season with a .300 batting average as they are to end" just below it (http://www.philbirnbaum.com/btn2010-02.pdf).
- Players openly chase double- and triple-doubles late in games (e.g., a Gil's Arena episode on stat padders, https://metapodcast.ai/podcasts/gils-arena/wemby-called-out-stat-padders-draymond-vs-eddie-johnson-harden-passed-kobe-part-1-1523a0). That's anecdotal, not evidence.
**Claim.** NBA single-game rebounds, assists and points heap just at or above round numbers (10 REB/AST, especially when the player has 10+ in another category; 20/30/40 PTS) and thin out just below them, because players at 8-9 late in a game hunt the last one or two. Smooth Poisson/NegBin prop models and book lines at 9.5 therefore underprice the over (and the Kalshi "10+" floor). The 11+ and 10.5 lines may be slightly overpriced, because effort drops once the player reaches 10.
**Test.** NBA box scores 2021-22 to 2025-26 (hold out 2026-27). (1) Bunching: for REB, AST and PTS, compare the count at k=10 (and 20/30) with a smooth fit (player-season NegBin, or a local polynomial over neighboring counts, as in a bunching estimator). Compute excess mass at 10 and the missing mass at 9 and 8. Split by whether the player had 10+ in another stat (double-double or triple-double chase) and by game margin (blowouts give the most room to pad). (2) Play-by-play: rebound and assist rate in the 4th quarter for players sitting at 8-9 vs 10-11, controlling for minutes and lineup. (3) Market: hit rate of over 9.5 REB/AST vs the de-vigged close, against the same comparison at 7.5/8.5/10.5/11.5 lines. Then fold the excess mass into our prop distribution.
**Expected.** My guess, not measured: 5-15% more games at exactly 10 than the smooth fit predicts for double-double-capable players, and over 9.5 hits 1-3 pp above a smooth model. If the books' 9.5 lines already shade for this, it's a fix to our own probability model, not a separate bet.
**Sources.** https://devingpope.com/assets/files/Website_Round%20Numbers.pdf ; https://doi.org/10.1177/0956797610391098 ; http://www.philbirnbaum.com/btn2010-02.pdf


### 58 — LOW-VISIBILITY-GAMES-BIGGER-LINE-MOVES (priority: medium; early-entry and Kalshi-lag targeting across NFL/CFB/CBB/NHL)
Logged Nov 30 2026 ~2:05 AM PT. Not in the library. (L019 covers team-popularity spreads in the NBA, not attention or visibility vs line movement.)
- Journal of Economics and Finance 48(2):263-279 (2023), doi 10.1007/s12197-023-09656-5, "Examining the impact of visibility on market efficiency: lessons from movement in NFL betting lines". From the abstract: games with "smaller television audiences, with kickoff times shared with other contests, and between teams with smaller fanbases" were treated as less visible. In "3,756 games" (2007-2021) they found "more frequent and larger line movements in games with indications of less widespread attention". The authors conjecture "the limited resources of oddsmakers being disproportionately focused on games with the most visibility."
- Related: Applied Economics 52 (2020), doi 10.1080/00036846.2020.1776833, NBA/NFL 2012-13 to 2016-17, found "patterns consistent with the presence of bettors with sentiment bias in the markets for betting on games in the NFL but not in the NBA, and the presence of more such bettors for NFL games played on weekends."
**Claim.** Opening lines in low-attention games (shared early Sunday NFL windows, small-market teams, non-TV CFB/CBB, mid-week NHL) are noisier. So when our model disagrees with the open in a low-visibility game, the close moves toward our number more often than in marquee games. Kalshi books in those games are also thinner and may lag the sportsbook close. That tells the Nov 25 early-entry rule where to focus: bet early only where visibility is low and our model disagrees, and wait for the close in marquee games.
**Test.** NFL/CFB 2021-2025 and CBB 2021-22 to 2025-26 (hold out the current season). Visibility proxies: national TV vs regional/streaming slot, number of games sharing the kickoff window, team market size or social following, and for CBB a power-conference flag. Outcomes: |open-to-close move|, and the share of model-vs-open disagreements where the close moves our way (that's CLV), by visibility tercile. For Kalshi: gap between Kalshi mid and the de-vigged book close by visibility, from our own snapshots.
**Expected.** Direction is from the paper; size is my guess, not measured: low-visibility games show 20-40% larger mean line moves, and our model's open-to-close CLV hit rate is a few pp higher there. If CLV doesn't differ by visibility, the early-entry timing rule stays the same for all games.
**Sources.** https://doi.org/10.1007/s12197-023-09656-5 (https://www.researchgate.net/publication/376440442_Examining_the_impact_of_visibility_on_market_efficiency_lessons_from_movement_in_NFL_betting_lines) ; https://doi.org/10.1080/00036846.2020.1776833 (https://www.researchgate.net/publication/342245895_Casual_bettors_and_sentiment_bias_in_NBA_and_NFL_betting)


### 59 — CBB-FINALS-WEEK-SHOOTING-UNDERS (priority: low-medium; timely: most D-I finals weeks fall Dec 7-19)
Logged Nov 30 2026 ~2:50 AM PT. The repo cites the Daub mental-fatigue paper only as a source link in a quirky-edges lane. Nothing tests academic exam weeks against lines.
- Daub et al. (J Strength Cond Res 38(2):334-341, 2024, PMID 38090974) studied "Fifteen elite male NCAA Division I collegiate basketball players". In the high-academic-load week: "Lower shooting performance was observed during the ACADEMIC week from Pre to Post (p = 0.009, d = 0.35)" and "an increase in sport-specific training or games had no effect". Small N, practice shooting only.
- Mann et al. (J Strength Cond Res, PMID 26049791), 101 D-I college football players. "High academic stress" weeks were defined as "midterms, finals, and week before Thanksgiving break". Result: "the odds of an injury restriction during weeks of HAS were nearly twice as high as during weeks of LAS (OR = 1.78, p = 0.0088)", and the effect was larger among regular players.
**Claim.** College teams play worse during their own school's final-exam weeks: worse shooting, more late injury and illness designations, flatter effort. Markets set December CBB totals and spreads off season form, with no academic-calendar input. So when one or both teams are in finals week, team totals and game totals go under (shooting) and that team underperforms the spread. For CFB, more injury restrictions in exam weeks means late scratches (conference title games, early bowls).
**Test.** CBB 2021-22 to 2025-26 (hold out 2026-27). Build a finals-week flag per school from published academic calendars; scrape the registrar pages, which is a one-time job. Outcomes: team points minus the closing team total, 3P% and FT% vs season baseline, ATS margin vs the close, and the game total residual when both teams are in finals. Controls: home/away, rest, early-December schedule density, and conference vs non-conference. Also compare quarter-system schools (finals in mid-December) with semester schools. CFB extension: injury-report changes in exam weeks.
**Expected.** My guess, not measured: -1 to -2 points on team totals for teams in finals week, a smaller ATS effect (about 0.5-1 pt), and the biggest effect when both teams are in exams (game total under by 2+). Daub's d=0.35 is a practice-shooting effect on 15 players, so the in-game effect could be much smaller or zero.
**Sources.** https://pubmed.ncbi.nlm.nih.gov/38090974/ (doi 10.1519/JSC.0000000000004624) ; https://pubmed.ncbi.nlm.nih.gov/26049791/ (doi 10.1519/JSC.0000000000001055)


### 60 — KALSHI-COMBO-PROTECTION-OPTION-VALUE (priority: medium-high; directly affects how combos are built and settled)
Logged Nov 30 2026 ~3:15 AM PT. Nothing in the repo or standing orders covers Kalshi's combo "protection" toggle or fair-price settlement of DNP legs. Source: Action Network, "Does Kalshi Void Injuries? How Player Props and Combos Settle" (Logan Martinez, updated Nov 23 2026). Quotes from the page:
- Standard legs: "If the player participates in at least one play, the Kalshi market settles on his final stats". If he's ruled out before the game, it "resolves to the last fair price, a partial payout". If he's "active but never plays", it "settles at the fair market price before game start".
- Combos: "the combo isn't simply refunded. The payout is the product of all the individual position values" (their example: two legs at $1.00 and one at $0.70 pays $0.70).
- Protection: "Kalshi offers protection on select NFL and NBA player picks in combos", via the "shield toggle in the Combo builder in the Kalshi mobile app, before the game starts", only on "Yes picks with a minimum target". "If the player takes part in the first half but not after halftime, and hasn't reached the target, the pick settles at the fair price before the game started. No injury or injury designation is required, so a coach's decision or foul trouble counts too."
- Cost: "Protected markets are separate markets with their own prices, usually higher than the standard version", and "The fair price isn't based on what you paid".
**Claim (two parts).** (A) Operational: a pregame scratch doesn't void a combo leg, it multiplies the payout by that leg's last fair price. So a late scratch of a heavy-favorite leg (e.g., a 0.92 leg) shrinks the payout by about 8%, while a scratch of a longer leg cuts it a lot. That makes our injury recheck and exit-before-start rule worth more for combos than for singles. (B) Pricing: protection is an option that pays when a player plays in the 1st half, is out after halftime, and is under the target. If Kalshi's protection premium is priced off a flat injury rate, it's mispriced for high-risk profiles (players on minutes restrictions, recent returns from injury, foul-prone bigs, heavy-favorite blowout games where stars sit the 4th quarter. Note the trigger needs no 2nd-half minutes at all, so check how often that happens) vs low-risk players.
**Test.** (1) Pull Kalshi quotes for protected vs standard versions of the same NBA/NFL Yes-floor legs (read-only API or RFQ quotes already in our logs). Record the premium. (2) Estimate the trigger probability from 2021-2025 play-by-play: P(played 1H, 0 2H minutes or snaps, below the target at the half), by player type (minutes restriction, return game, foul trouble, spread size). Hold out 2026-27. (3) Protection is +EV when trigger P × E[fair price | trigger] beats the premium in combo-payout terms. Rank which legs to protect. (4) Audit our settled combos for legs that settled at a fair price (partial payouts) to measure how much partials actually cost us.
**Expected.** My guess, not measured: the NBA trigger rate is about 1-3% for typical starters and higher (maybe 4-8%) for minutes-restricted or just-returned players. If the premium is roughly flat across players, protecting only the high-risk legs should be +EV and lower the variance of big combos. Confirm with real quotes before changing any construction. This note doesn't change live sizing or fills.
**Sources.** https://www.actionnetwork.com/education/does-kalshi-void-injuries ; also https://wtop.com/prediction-markets/kalshi-combos/ (Combos feature explainer, ~Nov 25 2026)

## #61 KALSHI-NEAR-CERTAIN-LEG-SETTLEMENT-WEDGE (low-medium) — 2026-11-30
**Source (verified abstract):** Gebele & Matthes, "When Certainty Is Not Worth It: Capital Lock-Up and Settlement Discounting in Prediction Markets", arXiv 2605.31431 (May 2026). https://arxiv.org/abs/2605.31431
Quote: "When collateral remains locked until oracle settlement, a near-certain dollar is a delayed dollar, so prices embed a maturity-dependent settlement discount in addition to beliefs about outcomes." Adjusting by the recovered wedge "reduces the near-certainty horizon gradient by roughly 48-88%"; "yield-bearing collateral flattens the term structure". (Polymarket data, not Kalshi.)
**Why it matters here:** standing orders favor 75%+ alt-line legs and early entry at listing. If Kalshi near-certain legs listed days ahead carry a time-to-settlement discount, buying them early earns part of it; same-day legs should show almost none. Also tells us not to read a 96c price on a 3-day-out leg as a 4% upset risk.
**Hypothesis:** for Kalshi sports legs with devigged fair prob >= 0.90, (fair - Kalshi ask) grows with hours to settlement, separate from forecast error.
**Data needed:** Kalshi price snapshots by hours-to-start for game/alt-line markets, matched devigged sharp-book prob, settlement times, Kalshi balance interest rate.
**Test:** 2021+ (or all available Kalshi history), hold out 2026-27. Regress gap on log(hours to settle) within prob buckets; check realized hit rate vs Kalshi price by horizon bucket.
**Expected effect (guess):** small, about 0.2-1c on 90%+ legs at 2-5 days out; near zero same day. Only useful for leg selection/timing, not a standalone bet.
**Also seen, not logged (no new info):** arXiv 2610.29578 (Polymarket listing-time features predict volume, out-of-sample R² 0.747; dispute AUC 0.78) is market-level, not price edge.

## #62 SCORE-DRIVEN-RATING-UPDATE (method, low-medium) — 2026-11-30
**Source (verified abstract):** Holý & Černý, "Score-Driven Rating System for Sports", arXiv 2604.09143 (Apr 2026). https://arxiv.org/abs/2604.09143
Quote: "a generalization of the classical Elo rating system that employs the score, i.e. the gradient of the log-likelihood, as the updating mechanism"; it "accommodates a wide range of game results, such as point differences, win/draw/loss outcomes, or complete rankings" and "exhibits a reversion property, meaning that ratings tend to follow the underlying unobserved true skills over time."
**Why it matters here:** our team ratings use Elo-style or ad hoc margin updates. A score-driven update gives a principled step size for each outcome type (NBA/CFB margin via a Normal or Skellam likelihood, NHL goals via Poisson/Skellam with OT handled as a draw-like state) without hand-tuned MOV multipliers. It is a model input, not a market edge by itself.
**Hypothesis:** score-driven ratings using margin likelihoods (NBA, CBB, NFL/CFB: Normal on margin; NHL: Skellam on goals) beat our current Elo/MOV ratings on out-of-sample game log loss and spread/total calibration, and add value as a feature on top of market-implied probabilities.
**Data needed:** game results 2021+ per sport (have), current rating features, closing lines.
**Test:** fit a static learning rate on 2021-2024, validate 2025-26, hold out 2026-27. Compare log loss/Brier against current ratings, alone and as residual features next to the devigged close. Pass only if the gain against the close is positive and stable by month.
**Expected effect (guess):** small log-loss gain vs Elo (about 0.002-0.01 nats); likely little or none against the close. Worth doing only because it's cheap.
**Side note (supports #46, not new):** Chachad, Pradhan & Medina 2024, Front Sports Act Living (doi 10.3389/fspor.2023.1241014): 285 NHL blowouts (~6+ goals), 2005-06 to 2018-19, "no significant over or under performance" in the next game. If lines move after blowouts, that move is unsupported by performance; test as part of the #46 overreaction work.

## #63 CBB-CFB-HFA-SCHEDULE-BIAS (method + historical, medium) — 2026-11-30
Logged Nov 30 2026 ~4:45 AM PT. Repo grep: no Karl, Harville, or mixed-model HFA bias anywhere. Only existing HFA work: NFL dynamic HFA (STRATEGY_CONCLUSIONS doc 02) and #14 depleted-home-team. Our CBB side uses a fixed home constant (models/gamelines_certified.py `hca = .08` for non-NBA) and the v2 Elo uses one tuned `ha` fit on all games.
**Sources (verified).**
- Karl, "Avoiding Bias Due to Nonrandom Scheduling When Modeling Trends in Home-Field Advantage", arXiv 1806.08059 (full text read via Firecrawl). Quote: "only the fixed effect model provides unbiased estimates ... in the college sports: the mixed effect model shows upward bias in its estimate of the college HFAs along with poor coverage probabilities", because "stronger college teams are often able to schedule more home than away games. The use of random effects to condition on team abilities ameliorates, but does not eliminate, the bias". Table 2 (true simulated HFA = 3.0, schedule held fixed): random-team-effects mean estimate 3.37 CFB, 3.26 CBB-M, 3.13 CBB-W, coverage 0.89 / 0.62 / 0.87; NBA 3.00 and NFL 3.02. Restricting to intraconference games mostly removes it (CBB-M 3.01). The paper notes it is superseded on the bias diagnostic by Karl & Zimmerman, arXiv 2003.08087 (J. Stat. Plan. Inference, doi 10.1016/j.jspi.2020.06.004). That abstract says estimators are unbiased "if the random effects of the original mixed model are instead also treated as fixed effects".
- Historical: Harville (1977), "The use of linear-model methodology to rate high school or college football teams", JASA 72(358):278-289. As quoted in Karl (I did not open Harville's paper itself), the naive mean home margin is "'biased' upwards because, for financial reasons, the better teams are more generally able to arrange schedules with more games at home than away."
**Claim.** Any shrunk/regularized team-rating model (mixed model, ridge, Elo with a tuned home constant) fit on full college seasons overstates home-court advantage, because strong teams host more (buy games). Our CBB/CFB models probably inherit an inflated home edge. That makes them lean to home sides, mostly in November-December non-conference home-favorite games, and adds a home-side bias to alt-spread ladders and the home legs in combos. Books likely already correct for this, so the edge is in removing a bias from our model, not a market inefficiency.
**Test.** CBB 2021-22 to 2025-26 (hold out 2026-27); CFB 2021-2025 (hold out 2026). (1) Estimate HFA four ways per season: raw mean home margin, ridge/mixed team effects + HFA, our Elo-tuned `ha`, and OLS with fixed team effects. Also run an intraconference-only fixed-effects fit. Run Karl's resampling check (fixed schedule, HFA set to a known value) to measure each estimator's bias on our own schedules. (2) Out-of-sample: residual of (actual home margin - model home margin) split by conference vs non-conference and by home-team-stronger vs weaker, compared against the same residual for closing spreads. (3) Swap in the fixed-effects HFA and compare ATS/ML log loss, alt-spread calibration and model-vs-close disagreement on home legs.
**Expected (guess, not measured).** Our CBB home edge is about 0.2-0.4 pts too high on non-conference games (in line with Karl's 3.26 vs 3.0 simulation), with the error concentrated in home favorites against weak visitors. Near zero for NBA/NFL/NHL. Small, but it hits every home leg in college alt ladders and combos, and the fix is cheap.
**Sources.** https://arxiv.org/abs/1806.08059 ; https://arxiv.org/abs/2003.08087 ; Harville 1977 JASA 72(358):278-289 (cited via Karl).

## #64 KALSHI-PLAYER-LADDER-VS-TEAM-TOTAL-RECONCILIATION (method, low-medium; concrete method for library idea 17 TEAM-SUM-CONSISTENCY) — 2026-11-30
Logged Nov 30 2026 ~4:50 AM PT. Library idea 17 (research/library/TESTABLE_IDEAS.md) proposes comparing summed player medians with team totals, but it has no fitting method and no Kalshi angle. This entry adds a published, Kalshi-tested reconciliation method. It is not a new market edge claim.
**Source (verified abstract).** Tan & Xiao, "Reconciling District Prediction Markets and Seat-Count Buckets in U.S. Midterm Elections", arXiv 2611.13427 (Nov 2026). Quote: Kalshi offers "individual markets for the winner in each U.S. congressional district and an aggregate market for the total number of Democratic House seats". The framework "combines a latent-Gaussian dependence structure with a log-odds adjustment to district probabilities and a power adjustment to aggregate seat-count probabilities, with parameters estimated by divergence minimization". The fit "yield[s] a positive latent national correlation, a negative district log-odds shift, and flattening of the aggregate target distribution"; daily fits show "two relatively stable periods separated by a spring transition period".
**Claim.** Kalshi lists the same two layers for basketball and hockey: component ladders (player points 10+/15+/20+..., player SOG) and aggregate ladders (team total, game total). Use the same three-parameter fit (shared latent game-pace/script correlation, a log-odds shift on the player layer, a power/flattening adjustment on the aggregate layer). When a game's fitted divergence is large, it shows which layer is out of line, and buying that layer's cheap side should beat its price. A fitted negative log-odds shift on player ladders would be a market-implied measure of the prop over-tax (see #35/#45). A flattening of the team-total ladder would point to longshot pricing in the team-total tails.
**Test.** Read-only Kalshi snapshots (2025-26 where logged; otherwise forward-only from now), per NBA/NHL game: all player-points or SOG ladders for a team plus that team's total ladder. Fit the three parameters by KL minimization per slate. Outcome: realized hit rate vs Kalshi price for the side the reconciliation favors, by divergence decile. Compare with library idea 17's simple median-sum gap. Hold out the current season's final 6 weeks if there is enough history; otherwise use paper only.
**Expected (guess).** Most games reconcile closely. A top-decile-divergence subset (guess: 5-10% of games) where the favored layer beats its price by 2-4 pp. The player-layer log-odds shift is likely negative, in line with an over tax. Needs reliable ladder snapshots first; no live construction or sizing changes.
**Sources.** https://arxiv.org/abs/2611.13427 ; repo research/library/TESTABLE_IDEAS.md idea 17.

## #65 FORMER-CLUB-VOLUME-PROPS (NBA/NHL player props, medium) — 2026-11-30
Logged Nov 30 2026 ~5:10 AM PT. Repo grep (scout, library, model_continuous, grok_work, literature, STRATEGY_CONCLUSIONS, RESEARCH_NOTES, urls.txt) found no "former team/former club" feature or paper; only incidental news text in data files.
**Sources (verified abstracts).**
- Assanskiy, Shaposhnikov, Tylkin & Vasiliev (2022), "Prove them wrong: Do professional athletes perform better when facing their former clubs?", Journal of Behavioral and Experimental Economics 98, 101879. Abstract: "Professional athletes executed more offensive actions against their former teams. Basketball players scored more points by making more shots but did not improve their accuracy. Ice hockey players, along with footballers in the English Premier League, also shot more. The effect strengthens in the away matches. In addition, the performance improvement is particularly apparent when athletes accumulated insufficient playing time in the former team, or accepted a wage reduction when transferring, or were waived." Highlights: "The time spent in the former club, the time elapsed since the transfer, and the moment of the transfer influence the magnitude"; conclusion: "The effect increased with time spent in the former club and decreased with the time since leaving the club." Discussion: players "acted more selfishly, choosing a throw or a shot rather than a pass."
- Wanic, Goldschmied & Nolan (2018), "'I'll Show Them': Assessing Performance in Recently Traded NBA Players Facing Their Former Team", Motivation Science 5(4):357-364 (traded players, 2012-13 to 2015-16): results consistent with "higher performance in offensive efficiency for those players traded during the season and facing their former team at the old arena." (Note: conflicts with Assanskiy on efficiency; Assanskiy finds volume, not accuracy.)
- Grohsjean, Kober & Zucchini (2016), "Coming Back to Edmonton", Academy of Management Journal 59(2):394-413 (NHL): individuals compete "harder against the former organization" but behave "less competitively towards former colleagues"; "strong support" in NHL data.
**Claim.** Volume props (NBA FGA-driven points/3PA/PRA overs; NHL player SOG overs) for a player facing a former team, especially away (at the old arena), soon after leaving, after a long tenure, or after being waived/low minutes there, are underpriced versus our baseline projection; assists overs may be slightly overpriced (more shots, fewer passes). Books may already shade marquee "revenge games"; the edge, if any, is likely in non-star role players nobody narrates.
**Data needed.** 2021+ NBA and NHL player game logs; roster/transaction history (trade/waiver/FA dates, games and minutes with prior team); our pre-game projections and closing prop lines/Kalshi ladder prices where logged.
**Test.** Flag player-games vs any former team (tenure ≥ 20 games there). Outcome: residual (actual − our projection) for FGA, points, 3PA, assists, SOG; and over hit rate vs devigged close. Interactions: away (old arena), days since leaving (<1 yr vs older), tenure, waived/low-minutes exit, star vs role player. Train 2021-2024, validate 2024-25, hold out 2025-26 and 2026-27. Require the effect to survive player fixed effects and minutes control.
**Expected (guess).** Small: guess +0.5 to +1 FGA and +1 to +2 pp over hit rate on points/SOG, concentrated in recent, away, low-minutes/waived exits; near zero for stars where markets price narratives. Feature-only first; no live construction or sizing changes.
**Sources.** https://www.sciencedirect.com/science/article/abs/pii/S2214804322000532 ; https://www.researchgate.net/publication/328521708_I'll_show_them_Assessing_performance_in_recently_traded_NBA_players_facing_their_former_team (doi:10.1037/mot0000120) ; https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3532307

## #66 MIDSEASON-TRADE-FRESH-START (historical, low; for NBA/NHL trade windows, mainly Jan-Mar) — 2026-11-30
Logged Nov 30 2026 ~5:10 AM PT. Historical source; supports splitting #65 and any traded-player prop baseline by in-season vs offseason move.
**Source (verified abstract).** Bateman, Karwan & Kazee (1983), "Getting a fresh start: A natural quasi-experimental test of the performance effects of moving to a new job", Journal of Applied Psychology 68(3):517-524. Abstract: "Examined the effects of being traded to a new team on the job performance of 97 major league baseball players... As predicted, Ss traded during the season showed significant increases in batting performance when compared to those traded between seasons. No differences existed for the same-league vs other-league comparison." Wanic et al. 2018 (#65) likewise found effects for players "traded during the season".
**Claim.** Right after an in-season trade, prop lines anchor on the player's pre-trade season averages (and role guesses), but in-season-traded players outperform offseason movers; their first ~10 games' volume props on the new team are underpriced, separate from role/vacancy effects (#50).
**Data needed.** 2021+ NBA/NHL transactions with dates; player logs; our projections; closing prop lines.
**Test.** Compare residuals (actual − projection) for games 1-10 after in-season trades vs offseason movers' first 10 games, controlling minutes/role change and vacated usage. Train 2021-2024, hold out 2025-26 deadline and later. Sample will be small (guess: a few dozen relevant NBA trades per season).
**Expected (guess).** Weak, guess +0.5-1 pp over hit rate at most; mainly a diagnostic so projections don't over-anchor on pre-trade averages. Low priority; revisit before the Feb trade deadline.
**Sources.** https://psycnet.apa.org/record/1983-33724-001 (doi:10.1037/0021-9010.68.3.517)

## #67 KL-DOUBT-NO-TRADE-THRESHOLD (method + historical, medium; sizing/selection filter, all sports) — 2026-11-30
Logged Nov 30 2026 ~5:40 AM PT. Distinct from #33 (Kelly fraction S/(S+1)): this is a go/no-go rule per leg/combo, not a fraction.
**Source 1 (verified abstract).** Aboussalah (2026), "Model Doubt, Risk Aversion, and the Threshold for Trading: A Geometry of Pricing Measures", arXiv 2611.28288 (submitted 20 Nov 2026). Abstract: "Our investor treats every model within a given Kullback-Leibler divergence of their reference model as plausible. In a finite one-period market, they hold no risky asset exactly when this doubt reaches the smallest divergence of a pricing measure from their model"; "Below this threshold, for log utility and in a given market, doubt acts exactly like higher constant relative risk aversion". Example in abstract: a log investor doubting the mean over its 95% CI "acts like a fully trusting investor with relative risk aversion of about 1.8 instead of 1."
**Source 2 (historical).** Chopra & Ziemba (1993), "The Effect of Errors in Means, Variances, and Covariances on Optimal Portfolio Choice", J. Portfolio Management 19(2):6-11 (doi:10.3905/jpm.1993.409440); reprinted in MacLean, Thorp & Ziemba (eds.), The Kelly Capital Growth Investment Criterion (2011), ch. 18. Original abstract not shown on the pages scraped. Secondary summary (Quant Memo, Jul 13 2026, not verified against the original): "Errors in means are roughly ten times as damaging as errors in variances, and roughly twenty times as damaging as errors in covariances", and the relative damage is larger at higher risk tolerance.
**Claim.** For a binary Kalshi leg, the "pricing measure" is the ask-implied probability q and our model gives p. A rule that bets only when KL(p || q) is larger than a doubt radius r (estimated from our own held-out calibration error in that segment) should beat a rule that bets on any p > q + fee. Below the threshold, doubt should act as extra risk aversion (smaller stakes); for combos, KL is on the joint probability, so errors in leg means (Chopra-Ziemba) compound, which argues for a larger r on long combos.
**Data needed.** Our frozen pregame model probabilities and timestamped Kalshi asks (singles and RFQ combo quotes, research/bankroll_scaling/safe_leg_requote_log.jsonl), settlements, segment labels (sport/market/price bucket).
**Test.** Per segment, estimate r as a quantile (e.g. 80th pct, guess) of per-bet KL(p_model || p_outcome-calibrated) from 2021-2024 (or the earliest logged Kalshi period); on later data compare (a) all p>q+fee bets vs (b) only KL(p||q) > r, flat $1 and Kelly-scaled. Metrics: ROI with game-clustered CI, log-growth, count of bets kept. Hold out the current 2026-27 season; preregister r before scoring.
**Expected (guess).** Removes many marginal legs; guess it turns small negative-ROI marginal sets roughly flat and cuts drawdown, without creating edge where none exists. Priority medium because it is cheap to run on logged data and directly affects selection. No live sizing change until it passes a preregistered forward test.
**Sources.** https://arxiv.org/abs/2611.28288 ; https://www.pm-research.com/content/iijpormgmt/19/2/6 ; https://ideas.repec.org/h/wsi/wschap/9789814293501_0018.html ; https://quantmemo.com/writing/paper-chopra-ziemba-estimation-errors (secondary)

## #68 MARKET-INITIALISED-MODEL-NEWS-RESIDUAL (method, low-medium; NBA/NHL game lines and props) — 2026-11-30
Logged Nov 30 2026 ~5:40 AM PT. Concrete version of "the edge has to come from news and minutes" (papers_library Fourth & Value note).
**Source (verified abstract).** Clegg, Song & Cartlidge (2026, v2 11 Nov 2026), "A market-initialised accelerated failure time model for in-play football forecasting", arXiv 2605.16066. Team-strength parameters are initialised "from Betfair Exchange prices at kick-off", fit "to 1X2 and over/under prices by squared-error minimisation", which "applies to any intensity-based goal arrival model". Over 280 EPL matches the model "remains measurably weaker than Betfair in-play prices (classification accuracy 68.5% versus 69.5%, ranked probability score 0.1325 versus 0.1281)"; comparisons "confirms that market initialisation is the dominant driver of predictive accuracy"; betting simulation "1.0% return on investment over 37,467 bets (95% interval -3.8% to 5.9%)", called "preliminary".
**Claim.** Rather than fitting our own team strengths, back out implied team means from the market (book or Kalshi spread + total ladders, fit by squared error) at a snapshot time, then add only information that arrived after the snapshot (official injury report changes, goalie confirmations, lineup news). Any edge should sit in the post-snapshot-news residual; with no new news our probability should equal the market's.
**Data needed.** Timestamped spread/total ladders (Kalshi and/or book), official NBA injury PDFs with timestamps, Daily Faceoff goalie confirmation times, our player-minute projections, outcomes, 2021+.
**Test.** For each game, fit implied team means at snapshot T; compute the probability for each leg (alt spreads, totals, team totals, player floors via our minutes model) under (a) market-only and (b) market + post-T news shift. Score on ask prices at T+delta (before the market fully moves) vs settlement: Brier/log-loss and ROI by news type. Train 2021-2024, validate 2024-25, hold out 2025-26 and 2026-27.
**Expected (guess).** Near-zero edge on no-news games (by construction); guess small positive edge only on late injury/goalie news games where Kalshi lags. Low-medium: the paper's own betting result is not significant.
**Sources.** https://arxiv.org/abs/2605.16066

## #69 IMPLIED-TEAM-TOTAL-CHARACTERISTIC-BIAS (historical method, medium; Kalshi team totals and alt spreads, NFL/CFB/NBA/CBB) — 2026-11-30
Logged Nov 30 2026 ~6:15 AM PT. Different from #64 (player-ladder vs team-total consistency) and #63 (HFA schedule bias): this splits a game-level bias into the side that actually carries it.
**Source (historical, verified abstract + author full text on ResearchGate).** Dare, W.H. & Dennis, S.A. (2011), "A Test for Bias of Inherent Characteristics in Betting Markets", Journal of Sports Economics 12(6):660-665, doi:10.1177/1527002510395864. Method: implied scores from closing lines, E(S_B) = (CTL - CSL)/2 and E(S_A) = E(S_B) + CSL; forecast error = actual score minus implied score, tested per characteristic (home/away, favorite/underdog and combinations). Data: "5,705 NFL games from the 1981-1982 through 2004-2005 seasons with closing lines obtained from the Stardust Race and Sports Book". Quotes: "Bettors underestimate the scores of home teams (0.571) but have no bias for the scores of away teams"; home-underdog error 0.900 points while "there is no bias for the opposing away-favorites (AF)"; away-underdog slope "-0.145" (undervalued at low implied scores, overvalued at high ones). The authors say the method fits "any sports betting market that has both sides and totals lines ... football and basketball".
**Claim.** A game-level bias (home dog covers) can live in one team's scoring only. If that is still true in 2021+ markets, the right Kalshi instrument is that team's team-total Over / alt-total, not the spread, and the away-underdog slope implies high implied team totals for road dogs are too high (team-total Under).
**Data needed.** Closing (and opening) spread + total per game 2021+ for NFL, CFB, NBA, CBB (odds_hist / book closes), final scores, home/fav labels; Kalshi team-total and alt-spread asks where logged.
**Test.** Compute implied team scores from closing lines; mean forecast error by the 8 characteristics plus regression error ~ implied score (Dare-Dennis eq. 5), game-clustered SEs, Holm correction across 8 x 4 sports. Train 2021-22 to 2024-25, hold out 2025-26 and 2026-27. Only if an error survives: convert to P(team total over k) with our score distribution and compare to Kalshi team-total asks + fee (ROI, CLV). Also compare 1981-2005 sign vs 2021+ (decay/flip, per the historical-trends order).
**Expected (guess).** Likely decayed to near zero in NFL closing lines; guess a residual 0.3-0.8 point home-dog team-score underestimate may remain in CBB/CFB lower-profile games, and our road-dog high-team-total Under may show up in NBA. Priority medium: cheap, uses data we already have, and directly picks the instrument.
**Sources.** https://www.researchgate.net/publication/227574468_A_Test_for_Bias_of_Inherent_Characteristics_in_Betting_Markets ; https://doi.org/10.1177/1527002510395864

## #70 PARLAY-ACTIVE-LEG-CRITERION (method + historical, medium-high; Kalshi combos and the Nov 28 safe-leg requote rule) — 2026-11-30
Logged Nov 30 2026 ~6:15 AM PT. Gives a theory test for order §3 (RFQ base + 3-5 safe-leg variants) and for #19/#31 parlay markup.
**Source (verified abstract).** Long, C.D. (2026), "Optimal Parlay Wagering and Whitrow Asymptotics: A State-Price and Implicit-Cash Treatment", arXiv 2603.26620 (math.OC, q-fin.PM). "For independent multi-outcome events under multiplicative parlay pricing ... The full simultaneous optimizer over the entire menu of singles, doubles, triples, and higher parlays is then obtained by taking the outer product of the one-event Kelly strategies"; "a parlay is active if and only if each of its legs is active in the corresponding one-event problem"; growth-rate loss from forbidding parlays is fourth order in a low-edge regime.
**Historical.** Whitrow, C. (2007), "Algorithms for optimal allocation of bets on many simultaneous events", JRSS Series C 56(5):607 (already in research/PAPERS_REVIEW.md C7; Long says the paper explains "Whitrow's empirical near-proportionality phenomenon").
**Claim.** Under multiplicative pricing, adding a leg to a combo raises log-growth only if that leg alone is +EV at its implied marginal price. On Kalshi RFQ the marginal price of a leg is not the leg's own ask: it is quote(with leg) / quote(without leg). So a "safe" 90%+ leg belongs in the variant only if p_model(leg) x [quote_with / quote_without] > 1 (after fee); legs failing that should be dropped even if the total payout looks bigger. The Nov 28 Boise St case (quote rose far more than 1.07x) is exactly a leg whose RFQ marginal multiplier made it active; the rule says when that is repeatable and when it is not.
**Data needed.** research/bankroll_scaling/safe_leg_requote_log.jsonl (base vs variant quotes), our calibrated leg probabilities at quote time, settlements; Kalshi single-leg asks for the same legs at the same time.
**Test.** For each variant, compute the added leg's marginal multiplier m = quote_var/quote_base and the active flag p_model*m > 1 + fee. Compare realized log-growth / ROI (flat $1 and Kelly-scaled) of (a) best-quote variant (current rule) vs (b) base + only active added legs. Also measure how often m > 1/ask_single (RFQ more generous than the single market). Preregister; game-clustered bootstrap; evaluate on the forward log only (no pre-2026 combo quotes exist), current season = forward period.
**Expected (guess).** Guess most 90%+ safe legs have m near or below 1/p_model (inactive) and a minority with RFQ-generous m carry the gain; filter should cut variants without lowering hit-adjusted payout. Priority medium-high because it directly governs how every combo is built, but no live construction change until it passes the preregistered forward test.
**Sources.** https://arxiv.org/abs/2603.26620 ; https://academic.oup.com/jrsssc/article/56/5/607/7113514

## #71 KALSHI-STRUCTURAL-VOL-ENTRY-TIMING (method, medium; all Kalshi pregame singles/legs, early-entry rule and limit-order pricing) — 2026-11-30
Logged Nov 30 2026 ~6:45 AM PT. Nothing in the repo models Kalshi price volatility. It is a test tool for the Nov 25 early-entry order ("record entry versus closing price and test whether early entry helps"), not a new edge.
**Source (verified abstract + arXiv HTML full text).** Xi, W., Moallemi, C.C., Pai, M. & Wang, S. (2026), "Volatility in Prediction Markets: A Structural Approach", arXiv 2607.08199 (q-fin.TR). Model: h_t^2 = p_t(1-p_t)/tau_t ("deadline-resolution channel") + K·nu(V_t)·s_t^2/4 ("adverse-selection channel"; s = bid-ask spread, V = volume). Data: "an hourly panel of Kalshi binary contracts from August 2021 through April 2026 ... roughly 880,000 out-of-sample forecasts" scored with the Winkler interval score. Quotes: "the one-parameter closed-form structural specification outperforms a plain GARCH(1,1) by 34%"; adding the order-flow term improves VW-IS "from 0.5829 to 0.5085, a 13% reduction"; "volatility is highest near fifty-fifty prices, rises near resolution"; "sports contracts exhibit more event-concentrated, jump-like behavior"; "Only 7.3% of Sports hours fall in the large-move tail, but those hours carry 48.7% of Sports volume"; they suggest adding "a jump or event-clock component, especially around scheduled announcements".
**Claim.** For pregame Kalshi legs, the expected size of the entry-to-close move is predictable from p(1-p)/tau + spread^2·f(volume), plus an event clock (hours until the next official NBA injury-report wave / NHL goalie confirmation / NFL inactives). That gives two rules to test: (a) take now only when model edge > c·h_pred (otherwise rest a limit order at ask − c·h_pred, since the price is likely to wander through it); (b) early entry helps only for legs whose model edge is not about the scheduled news (pure-stats edges), and hurts for injury-sensitive legs right before a report wave.
**Data needed.** Recorder price/spread/volume snapshot history for settled pregame contracts (read-only copy), our entry log (LEDGER.md, safe_leg_requote_log.jsonl), NBA injury-report timestamps (ak-static PDFs), Daily Faceoff confirmation times, closes and settlements.
**Test.** Fit DR-AS (+ event-clock dummy) on hourly pregame snapshots of sports contracts from before 2026-10-01; score next-hour and to-close interval forecasts by Winkler score vs plain realized-vol. Then on our own 2026-27 entries (forward only; current season held out from fitting), check whether |close − entry| / h_pred is ~N(0,1) and simulate rule (a) vs take-at-ask: fill rate, CLV and ROI after fees. Preregister c in {0.5, 1, 1.5}; game-clustered bootstrap.
**Expected (guess).** Guess the deadline term alone explains most pregame move size; the event-clock term matters most in NBA props within ~2 h of report waves. A limit-at-ask−0.5·h rule may improve average entry by about 0.5-1.5 cents on liquid legs while missing some fills. Priority medium: cheap with our own snapshots, sharpens the early-entry test; no live sizing or construction change until it passes.
**Sources.** https://arxiv.org/abs/2607.08199 ; https://arxiv.org/html/2607.08199v2

## #72 LINE-MOVE-HAZARD-NOT-FLOW (historical method, low-medium; CBB/NBA Kalshi spreads and totals) — 2026-11-30
Logged Nov 30 2026 ~6:45 AM PT. Historical companion to #71. The repo has Levitt-style "books shade toward bettor bias" claims and betting-% features, but not this hazard-model test of when and why lines move.
**Source (historical, verified abstract + author full text on ResearchGate).** Humphreys, B.R., Paul, R.J. & Weinbach, A.P. (2013), "Understanding Price Movements in Point-Spread Betting Markets: Evidence from NCAA Basketball", Eastern Economic Journal 40(4):518-534, doi:10.1057/eej.2013.10. Abstract: "Estimates based on point spread changes from 2,548 games at the Hilton sports book and 1,681 games at the Mirage sports book in the 2007 season indicate that observed changes in point spreads are not related to imbalances in bet volumes. Sports books do not appear to change point spreads to induce equal volumes of bets on either side"; the "balanced book" model "does not describe observed point spread changes in this market". Method: survival/hazard models of time to the next spread change, with betting percentages from Sports Insights (BetUS, Carib Sports, Sportbet, Sportsbook.com).
**Claim.** Pregame line/price moves in CBB come from information (and sharp-book copying), not from the public ticket split. If that still holds in 2021+ books and on Kalshi, then (i) ticket/handle-imbalance features should add nothing to predicting the open-to-close move or the result once book-consensus moves are in, and (ii) the hazard of a Kalshi move should jump right after sharp-book moves (a lag we can measure), which is the actionable part.
**Data needed.** 2021+ CBB (and NBA) opening/closing and timestamped book lines (odds_hist), any betting-split history we hold, Kalshi CBB/NBA spread/total snapshot history, final scores.
**Test.** Cox model of time-to-next Kalshi price move (>= 2 cents) with time-varying covariates: split imbalance |tickets% − 50|, money-vs-tickets gap, minutes since last sharp-book line move, hours to tip. Fit 2021-22 to 2024-25, hold out 2025-26 and 2026-27. Report hazard ratios and whether the post-sharp-move lag gives Kalshi entries with positive CLV / ROI vs ask + fee. Also check whether split imbalance predicts ATS outcome (Levitt sign) out of sample; Holm across features.
**Expected (guess).** Guess the split-imbalance hazard ratio is near 1 (replicating the 2007 result) and the sharp-move hazard ratio is large, with a Kalshi lag of minutes, not hours, in CBB. Edge is small and needs fast checks; the useful by-product is dropping split features that only add noise. Priority low-medium.
**Sources.** https://www.researchgate.net/publication/228934319_Understanding_Price_Movements_in_Point_Spread_Betting_Markets_Evidence_from_NCAA_Basketball ; https://doi.org/10.1057/eej.2013.10

## #73 CBB-INFO-TIER-RESIDUAL-SIGMA (historical, medium; CBB Kalshi alt spreads, ML ladders, combo legs) — 2026-11-30
Logged Nov 30 2026 ~7:20 AM PT. Not in the repo before this (grep for Colquitt / 1468-5957 found nothing). Berkowitz/Depken/Gandar showed up once only as a raw search hit in research/book_evolution/out1.txt, never as a finding. Related but different: #08 (November CBB totals noisier by *time of season*); this one is about noise by *information tier*.
**Source (historical, verified abstract on Semantic Scholar, scraped with Firecrawl).** Colquitt, L.L., Godwin, N.H. & Caudill, S.B. (2001), "Testing Efficiency Across Markets: Evidence from the NCAA Basketball Betting Market", Journal of Business Finance & Accounting 28:231-248, doi:10.1111/1468-5957.00372. Abstract: "Using intra-conference games of various conferences as clearly defined markets, we show that these markets are efficient given the information available in those markets. However, we also show that regression error variances are significantly smaller (greater) for those conferences with greater (lesser) information availability." Supporting (verified SSRN abstract): Berkowitz, Depken & Gandar, "Information and Accuracy in Pricing: Evidence from the NCAA Men's Basketball Betting Market" (SSRN 2024252, 2014): "when additional betting lines are available for a given game the sides line's accuracy improves."
**Claim.** In CBB the closing spread is unbiased on the mean in every tier, but the margin's spread around it (sigma) is larger in low-information games (low-major conferences, few books posting, no totals/props posted, no TV). Any Kalshi price that comes from one league-wide sigma (alt-spread ladders, ML vs spread, our own combo leg probabilities) is then too confident in low-info games: big favorites' ML and -alt lines are overpriced and dogs' +alt lines / ML longshots are underpriced there; the opposite holds in high-major TV games.
**Data needed.** 2021-22+ CBB closing spreads and final margins (historical_trends SBR/ESPN backfill, data/cbb), conference tier, number of books posting a line per game (odds_hist), totals-posted flag, TV flag if available; Kalshi CBB ML/alt-spread snapshot history and settlements.
**Test.** Fit residual = margin − (−closing spread) on 2021-22 to 2024-25. Model log|residual| (or a heteroskedastic normal/t) on info tier (books posting, conference tier, totals posted), controlling for |spread| and month. Hold out 2025-26 and 2026-27. Then (a) check calibration of tier-specific sigma vs a single sigma by log score on alt-spread and ML outcomes; (b) for Kalshi legs, compare implied prob vs tier-sigma prob and grade flat $1 at ask + fee, split by tier and favorite/dog side; Holm across tiers. Use the same OOS promotion gate as every other feature.
**Expected (guess).** Guess low-info sigma is 5-15% above high-major sigma for the same spread (unverified; the paper's sizes were not visible in the abstract). The main use is better leg probabilities for combos: heavy low-major ML favorites are less "safe" than they look (relevant to the Nov 28 safe-leg requote rule). A direct betting edge exists only if Kalshi uses one sigma; priority medium because it is cheap to test on data we already hold.
**Sources.** https://www.semanticscholar.org/paper/Testing-Efficiency-Across-Markets%3A-Evidence-from-Colquitt-Godwin/14f048c4969eb4a688c81fc80e25bd336828f4d7 ; https://doi.org/10.1111/1468-5957.00372 ; https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2024252

## #74 WEAK-VS-STRONG-NEWS-REACTION (method + behavioral, medium; NBA/NHL Kalshi pregame legs around injury/goalie news) — 2026-11-30
Logged Nov 30 2026 ~7:20 AM PT. Not in the repo (grep for Augenblick / Lazarus / qjae032 / 2109.09871 found nothing). It applies to the Nov 25 early-entry rule and its injury rechecks.
**Source (verified arXiv abstract via Firecrawl paper index + QJE page metadata + Berkeley Haas/EurekAlert release).** Augenblick, N., Lazarus, E. & Thaler, M. (2025), "Overinference from Weak Signals and Underinference from Strong Signals", Quarterly Journal of Economics 140(1):335-401, doi:10.1093/qje/qjae032 (arXiv 2109.09871). Abstract: "we hypothesize that people will overinfer from weak signals and underinfer from strong signals ... test this hypothesis across four different environments: abstract experiments, a naturalistic experiment, sports betting markets, and financial markets. In each environment, our consistent and robust finding is overinference from weak signals and underinference from strong signals." From the release: Betfair data were "over 5 million betting transactions across 260,000 basketball, soccer, football, and ice hockey games"; in the NBA-fan experiment people gave first-quarter baskets "60% more importance than they should" and "underweighted fourth-quarter baskets by 33%". (Those are in-play results; the pregame version below is our extension.)
**Claim (pregame translation, ours).** Kalshi pregame prices overreact to weak news and underreact to strong news. Weak: a "questionable"/GTD tag, "probable" upgrades, unconfirmed goalie projections, one big previous game. Strong: an official OUT for a starter or star, confirmed goalie switch to a backup. So after weak news the price overshoots and partly reverts by the close; after strong news it moves too little at first and keeps drifting the same way until the close.
**Data needed.** Timestamped NBA injury-report PDFs (ak-static, every 15 min) and status changes, Daily Faceoff confirmation times, Kalshi snapshot history for affected game lines and player props, closes, settlements. A signal-strength proxy: the size of the model's own fair-value change caused by the news (|Δp_model|), plus the status class (Q/GTD vs OUT).
**Test.** Event study on 2024-25 and 2025-26 Kalshi snapshots (2026-27 held out as forward check): for each news event, compute the Kalshi move in the first 15-30 min (m1) and the further move from there to close (m2). Regress m2 on m1 interacted with strength (|Δp_model| buckets or status class). Prediction: negative slope (reversal) for weak news, positive slope (drift) for strong news. Trading test: fade the first move after weak news, follow it after strong news, entry at ask + fee, graded vs close (CLV) and settlement; game-clustered bootstrap; preregister buckets.
**Expected (guess).** Guess drift after official OUTs on star players is 1-3 cents on Kalshi game lines/props in the first 30 min (bigger on thin props), and reversal after Q tags is smaller (~1 cent). Low confidence: books may already react fully. Priority medium: if drift after strong news is real, it supports immediate placement after OUT news (already the house rule) and argues against rushing in on Q tags.
**Sources.** https://arxiv.org/abs/2109.09871 ; https://academic.oup.com/qje/article/140/1/335/7821262 ; https://www.eurekalert.org/news-releases/1066125

## #75 NFL-LATE-SEASON-AWAY-FAVOURITE (historical + prediction-market, low-medium; NFL Kalshi spreads/ML, weeks 15-18 + playoffs, starts in ~2 weeks) — 2026-11-30
Logged Nov 30 2026 ~7:40 AM PT. Not in the repo: grep for Borghesi found only his weather papers (#52, library idea 15) and the 2026 parlay-promotions paper; nothing on the late-season split, "late home underdog", or the 330,857-trade TradeSports paper. **Blunt prior:** historical_trends NFL02 (home dogs +7 or more, all weeks) is DECAYED (old 57.1% → modern 55.0%, +4.5%), and "home dogs in all sports" was never real. This entry is narrower: does the bias concentrate in the final weeks, and does it show up on a prediction-market price (Kalshi), not just a book spread?
**Sources (verified abstracts via Firecrawl).**
- Borghesi, R. (2007), "The late-season bias: explaining the NFL's home-underdog effect", Applied Economics 39(15):1889-1903, doi:10.1080/00036840600690314. Abstract (RePEc): "Our main contribution to the existing literature is the identification of a persistent increase in bias magnitude during the final few weeks of each season. We demonstrate that this anomaly causes the much-documented home-underdog effect. We also offer evidence that the limits of arbitrage have enabled this phenomenon to persist for decades." Table caption (ResearchGate): "Late home underdogs exclude games played before week 14." A citing paper's summary on the same RG page says the overpricing of favourites is "driven almost exclusively by late-season home underdog over-performance (regular-season week 15 through the end of the playoffs)" (secondary wording, not the abstract).
- Borghesi, R. (2012), "The Implications of a Reverse Favourite-Longshot Bias in a Prediction Market", Journal of Prediction Markets 6(2):12-21 (SSRN 2151538). Abstract: "We examine 330,857 trades of prediction market contracts, the values of which are based on against-the-spread outcomes of NFL games ... late-season away favourites so profoundly underperform expectations that the set of all favourites underperforms on average ... observed win rates for contracts on late-season away favourites are below expectations across all prices." It also says this is "evidence against the theories that this bias is caused by line shading or due to the effects of unpredicted weather variables". Sample years are not in the abstract (TradeSports era, so pre-2009 by our guess).
**Claim.** On NFL weeks 15-18 and playoffs, Kalshi prices for away favourites (spread YES and ML YES) are too high relative to outcome, at all price levels, more than in weeks 1-14. Mechanism is unproven: the paper rules out shading and weather; candidates are late-season motivation/rest (clinched or eliminated teams), cold-climate home teams, and public money on good road teams.
**Data needed.** NFL closing spreads/ML 2021-2025 (already used by historical_trends NFL02), week number, home/away, favourite flag; Kalshi NFL game-line snapshots and settlements where we have them (2024-25 onward); playoff-status flags as known before kickoff (clinched / eliminated / alive) from standings, not from future results.
**Test.** (1) Book-close replication 2021-2024, 2025 held out: away-favourite ATS cover rate and no-vig ML calibration for weeks 15+ vs weeks 1-14, with a week≥15 × away-fav interaction in a logistic model of cover on close spread; season-clustered errors. (2) Kalshi: Brier/log-loss of the ask for away-favourite contracts weeks 15+ vs 1-14, and the gap in hit-minus-ask; 2026-27 weeks 15-18 are the forward holdout (preregister now, before Dec 13-14). (3) Split by motivation flags to see whether eliminated/clinched teams explain it. Kill if week≥15 interaction is not in the same direction in at least 3 of 4 seasons.
**Expected (guess).** Guess: at most 1-2 points of ATS margin / 2-4 pp hit-rate shortfall for late away favourites at the book close, likely smaller now (NFL02 shows decay). On Kalshi the gap could be larger because of retail favourite flow. Low confidence; n is small (~30-40 late-season away favourites per season), so the Kalshi forward sample alone will not be decisive this year.
**Sources.** https://ideas.repec.org/a/taf/applec/v39y2007i15p1889-1903.html ; https://www.researchgate.net/figure/postseason-Win-is-the-proportion-of-home-underdogs-that-cover-the-spread-Home_tbl1_24075972 ; https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2151538

## #76 ANYTIME-VALID-MODEL-VS-KALSHI-GATE (method + historical, medium-high; promotion/sizing gate for every Kalshi edge claim, all sports) — 2026-11-30
Logged Nov 30 2026 ~8:10 AM PT. Repo check: library/STRATEGY_AND_MATH.md row "Optional stopping" says repeated dashboards/rolling windows need a "Fixed-horizon test or prespecified sequential method" and marks "general anytime-valid inference: No"; overnight_nov3/coach_round_55 built an e-process-style *degradation warning* (Shin-Ramdas-Rinaldo), not a test that the model beats the market. Choe & Ramdas, Arnold et al. and Wald 1945 appear nowhere outside raw catalog dumps (literature/raw/oa.json lists Shafer's "Testing by Betting" title only). The current forward sizing gate (playbook/MODEL_INTEGRATION.md: "≥40 games, 90% LCB > 0") and the alt_ladder cell test are fixed-n tests that get re-read every round, which is exactly the peeking problem.
**Sources (verified via Firecrawl).**
- Choe, Y.J. & Ramdas, A., "Comparing Sequential Forecasters", Operations Research (doi 10.1287/opre.2021.0792), arXiv:2110.00115. Abstract: "we employ confidence sequences (CS), which are sequences of confidence intervals that can be continuously monitored and are valid at arbitrary data-dependent stopping times ("anytime-valid")... we further identify e-processes and p-processes for sequentially testing a weak null hypothesis -- whether one forecaster outperforms another on average (rather than always). Our methods do not make distributional assumptions on the forecasts or outcomes; our main theorems apply to any bounded scores... We empirically validate our approaches by comparing real-world baseball and weather forecasters." Body (HTML v6): FiveThirtyEight 2019 MLB game forecasts are one of the compared forecasters; "The first two forecasters publish their forecasts online in the form of probabilities or betting odds"; "The e-processes (thresholded at 20) lead to the same conclusions". Code: https://github.com/yjchoe/ComparingForecasters
- Arnold, S., Choe, Y.J., Scarsini, M., Tsetlin, I. (2026), "Betting on Bets: Anytime-Valid Tests for Stochastic Dominance", arXiv:2604.21851 (v3 Aug 1 2026). Abstract: "How can we monitor, in real time, whether one uncertain prospect has any upside over another? ... nonparametric e-processes ... yielding a test of power one that retains validity under continuous monitoring ... competitive in power with classical, non-anytime-valid SD tests." Code: https://github.com/yjchoe/BettingOnBets
- Historical: Wald, A. (1945), "Sequential Tests of Statistical Hypotheses", Ann. Math. Statist. 16(2):117-186, doi 10.1214/aoms/1177731118 (Project Euclid page verified for title/volume/pages only; abstract not shown). The SPRT is the ancestor of these methods; the details of Wald's boundaries here come from general knowledge, not quoted from the page.
**Claim.** Treat "our model" and "the Kalshi price at entry" as two sequential forecasters on the same legs. A Choe-Ramdas confidence sequence on the running mean of (log-loss_market − log-loss_model) — and a second CS on per-$ PnL net of fee/spread — can be checked after every settled slate without inflating false positives. Promote/size up only when the CS lower bound clears 0 (equivalently e-process ≥ 20 for α=0.05, or ≥10 for α=0.10). Prediction: the current fixed-n gates, re-read every round, would have "passed" spuriously on some of our already-refuted cells, while the CS gate would not; and the CS gate needs fewer games than a Bonferroni-corrected fixed test to confirm a true edge of the size we care about (guess).
**Data needed.** Our frozen-forecast logs with receipt timestamps (model prob, Kalshi ask/mid at decision time, fee, settlement) for every scored leg since logging started; the historical alt_ladder / mass_search cell results including which cells were later REFUTED; 2021+ book-close archives for a replay.
**Test.** (1) Replay: on 2021-22 to 2024-25 book-close data (current season held out), build pseudo-"model" forecasts from each previously tested cell/feature, run (a) the fixed gate re-checked weekly and (b) the CS/e-process gate; count how many cells each declares as edges, and how many of those survive on the 2025-26 holdout. (2) Simulation: inject a known true edge (e.g. +1, +2, +3 pp over the ask) and zero-edge nulls into resampled slates with game clustering; report false-alarm rate under weekly peeking and median games-to-detection for each gate. (3) Live, shadow only: run the CS daily on the current forward log and report LCB, e-value and n for each live cell; no change to live construction or sizing until reviewed.
**Expected (guess).** Guess: weekly-peeked fixed 90% LCB gates have a 20-40% false-alarm rate over a season on zero-edge cells; the CS gate stays ≤10% by construction. Detection of a true +2 pp edge on ~50¢ legs probably needs several hundred legs, so the main payoff is fewer false promotions (protecting the $1-$12 bankroll), not faster scaling. Stochastic-dominance version (Arnold et al.) is the right tool for comparing two *ticket-construction rules* whose payout distributions differ (big-multiplier parlays vs safe-leg combos), where mean-only tests are weak.
**Priority.** Medium-high (process rule; applies to every promotion decision and to Blaine's "prove a real OOS edge" goal).
**Sources.** https://arxiv.org/abs/2110.00115 ; https://arxiv.org/html/2110.00115v6 ; https://arxiv.org/abs/2604.21851 ; https://projecteuclid.org/journals/annals-of-mathematical-statistics/volume-16/issue-2/Sequential-Tests-of-Statistical-Hypotheses/10.1214/aoms/1177731118.full

## #77 NFL-YL35-FIELD-GOAL-RANGE (historical + behavioral, low-medium; NFL kicker points / FG-made props, team totals, drive-sim inputs) — 2026-11-30
**Source (verified abstract).** Pina, G. & Sharma, H. (2026). "Field Goal Range: How a Cultural Reference Point Distorts Performance and Decision-Making." Managerial and Decision Economics 47(8), doi 10.1002/mde.70155. Abstract: "Using all field goal attempts from 1999 to 2025, we find that kickers exhibited an anomalous success spike at the 35-yard line, together with a decrease at the 34-yard line (YL34)... on fourth down, coaches attempt field goals about 10 percentage points less often at YL35 than at YL34, even though YL35 has a higher probability of being converted." Not previously logged (repo grep for field goal range / YL35 / 35-yard: only an unrelated long-snapper idea in codex round_322).
**Claim.** Our NFL drive/score simulator (and any kicker-points or FG-made prop model) uses smooth-in-distance FG make and FG-attempt curves. If the YL34/YL35 discontinuity is real, a curve with a reference-point bump (make prob up at YL35, attempt prob down at YL35 vs YL34; i.e. ~52-53 yd attempts) changes kicker-points and team-total distributions, most for teams that often stall at the opponent 33-37 and for coaches with conservative 4th-down tendencies.
**Data needed.** nflfastR play-by-play 2021-2025 (current 2026 season held out): FG attempts with yardline_100, kicker, weather/roof, result; 4th-down decisions at yardline 30-40 by coach; book/Kalshi kicker-points and team-total closes where we have them.
**Test.** (1) Replicate on 2021-2025 only: logistic make prob on distance with a YL35 dummy and kicker/roof/wind controls; same for FG-attempt-vs-go/punt at 4th down by yardline. (2) If the bump holds, refit the sim's FG curves with it and compare log-loss/CRPS of kicker points and team totals vs the smooth curve on 2025 holdout, then shadow on 2026. (3) Stratify by coach aggressiveness.
**Expected (guess).** Guess: tiny. The bump affects a few attempts per team-season, so expect <0.5% log-loss gain on kicker props; the value is mainly a correct, free sim tweak. Kill if the YL35 dummy is not significant on 2021-2025 data.
**Priority.** Low-medium.
**Sources.** https://doi.org/10.1002/mde.70155 ; https://www.researchgate.net/publication/414166895_Field_Goal_Range_How_a_Cultural_Reference_Point_Distorts_Performance_and_Decision-Making

## #78 NBA-CONTRACT-YEAR-PROPS (historical, low; NBA player PTS/PRA props, early season) — 2026-11-30
**Source (verified abstract/snippet).** Stiroh, K. (2007). "Playing for Keeps: Pay and Performance in the NBA." Economic Inquiry, doi 10.1111/j.1465-7295.2006.00004.x. Page text: "performance improves in a player's contract year and falls afterward." Contract-year angle not in scout/IDEA_QUEUE/library (only in old codex_100ideas and matchup audit loop files, never tested as a prop residual).
**Claim.** Prop lines lean on prior-season and season-to-date form; in the first ~20 games, players in a contract year (expiring deal, no extension) beat their PTS/PRA lines slightly and players in year 1 of a new multi-year deal fall short.
**Data needed.** NBA contract status by player-season (expiring vs first year of new multi-year deal) 2021-22 to 2025-26; player prop closes and box scores; current season held out.
**Test.** Prop residual (actual - close line) and over-rate by contract group, games 1-20 vs 21+, controlling for minutes changes and role; cluster by player.
**Expected (guess).** Guess: <1 pt residual and likely absorbed once season-to-date data accumulate; kill if early-season over-rate difference is not significant.
**Priority.** Low.
**Sources.** https://onlinelibrary.wiley.com/doi/10.1111/j.1465-7295.2006.00004.x ; https://www.researchgate.net/publication/4755154_Playing_for_Keeps_Pay_and_Performance_in_the_NBA

## #79 REF-PLAYER-HEIGHT-FOUL-BIAS (behavioral, low; NBA/CBB player FTA, PTS and foul-out-sensitive props, crew-level totals) — 2026-11-30
**Source (verified abstract).** Koop, L. et al. (2025). "Height bias in basketball refereeing: The influence of player and referee height on foul decisions." International Journal of Sports Science & Coaching 21(1):341-349, doi 10.1177/17479541251362686. Abstract: "Analyzing 8641 foul calls from 219 games in the 2020/21 Men's German Basketball-Bundesliga season, we found that mean height differences between referees and players modestly affected foul calls: Referees called more fouls as the height difference with the fouling players increased, and fewer as the height of fouled players increased." Not in repo (grep of scout, IDEA_QUEUE, library, grok_work, literature).
**Claim.** Crew composition (mean referee height) shifts foul-call rates by player height: crews whose height differs more from a team's big men call more fouls on those bigs, and tall players draw fewer calls. Our ref features use crew identity/foul-rate only; a referee-height x player-height interaction may add signal for big-man foul trouble (minutes/PRA unders) and guard FTA overs.
**Data needed.** NBA play-by-play 2021-22 to 2025-26 (current season held out) with fouler, fouled player, crew; player heights (NBA API); referee heights (public bios — availability unverified, may be the blocker); FTA/PTS prop closes.
**Test.** Mixed logistic model of personal-foul calls per possession on |ref height - fouler height| and fouled height, with player and crew random effects; if significant, add crew-height interaction to the minutes/FTA prop model and compare log-loss on 2025-26 holdout.
**Expected (guess).** Guess: very small (the paper calls it "modest"), likely swamped by crew foul-rate fixed effects; kill if not significant on NBA data. Low priority.
**Sources.** https://doi.org/10.1177/17479541251362686 ; https://www.researchgate.net/publication/394265243_Height_bias_in_basketball_refereeing_The_influence_of_player_and_referee_height_on_foul_decisions

## #80 PROPER-BETTING-ALLOCATION-VS-KELLY (method, medium; stake allocation across Kalshi legs/singles, all sports) — 2026-11-30
**Source (verified abstract + passages).** Gu, A., Kagan, N., Sun, A., Wu, J. & Xu, H. (2026). "When do prophets profit in prediction markets?" arXiv:2607.06166. Abstract: "For any prediction market and any proper scoring rule S, we exhibit a 'proper' betting strategy that depends only on the forecaster's prediction p and the market price q, and earns positive expected profit whenever p outperforms q under S and the market has sufficient liquidity." Section 4.1 uses "forecasts on 2,418 Kalshi markets ... collected through Prophet Arena"; text: "for stronger models, Brier-weighted allocation is the only strategy that reliably produces positive ROI" and "The Kelly criterion performs particularly poorly because it is highly sensitive to miscalibrated probabilities." Formulas on the page: logarithmic w_i ∝ log p_i − log q_i; spherical w_i ∝ p_i/||p|| − q_i/||q||; Kelly-Alike baseline w_i ∝ (p_i − q_i)/(1 − q_i). (Brier rule formula is in their Table 1 — I did not see it verbatim; my reading is it is linear in p − q, verify.) Note: Kagan is a Kalshi-affiliated author (interested source). Not in repo (grep for 2607.06166 / prophets / proper betting: none).
**Claim.** For allocating a fixed daily budget across many candidate Kalshi singles/legs, a proper-scoring-rule allocation matched to the rule our model is best on (Brier vs log) converts our model-vs-ask edge into profit more reliably than Kelly/Kelly-like or max-margin sizing, because our probabilities are miscalibrated at the extremes (known NBA 95%+ overconfidence).
**Data needed.** Our frozen forecast log (model p, Kalshi bid/ask at decision, fee, settlement) since logging began; 2021+ book-close replay with pseudo-forecasts; per-model Brier and log score vs market.
**Test.** Offline: for each settled slate, allocate a fixed budget with (a) Brier-proper, (b) log-proper, (c) Kelly / fractional Kelly, (d) max-margin, (e) current rule; buy at ask, include Kalshi fees; report ROI with game-clustered bootstrap CIs and drawdown. First check which score our model beats the market on (if neither, expect all to lose). Hold out the current season; shadow-only live, no sizing change until reviewed ($1 minimum stake per ticket constrains practical weights — round to $1 units).
**Expected (guess).** Guess: if our model beats the ask on Brier but not log (likely given extreme-tail overconfidence), Brier-proper beats Kelly on ROI and drawdown; magnitude unknown. Paper's ROI numbers are LLM forecasters on mixed-domain markets and do not transfer.
**Priority.** Medium (sizing/allocation rule; complements #76 anytime-valid gate).
**Sources.** https://arxiv.org/abs/2607.06166 ; https://arxiv.org/html/2607.06166

## #81 LINEUP-RAPM-INJURY-ADJUSTMENT (method, medium; NBA spreads/totals/ML after late absences, Kalshi game lines + combo legs) — 2026-11-30
**Sources (verified abstracts).** (1) Petridis, C. & Pelechrinis, K. (2026). "Lineup Regularized Adjusted Plus-Minus (L-RAPM): Basketball Lineup Ratings with Informed Priors." arXiv:2601.15000. Abstract: an NBA team "will use more than 600 lineups during a season ... an average lineup having seen the court in approximately 25-30 possessions"; L-RAPM "controls for the opposition faced by each lineup, while it also utilizes information about the players making up the lineups ... improvement increases as the sample size for the lineups gets smaller." (2) Watts, K., Pipping-Gamón, J. & Wyner, A.J. (2026). "Dummy RAPM: Representing Low-Minute Players in Regularized Adjusted Plus-Minus." arXiv:2608.19454. Abstract: "Across 16 NBA seasons ... On held-out March-April games, Dummy RAPM reduces mean season game-margin RMSE from 12.897 to 12.856 and achieves lower RMSE in 13 of 16 seasons. The average reduction is 0.042 points, or 0.30%." Neither in repo; RAPM appears only as one candidate depletion index in an earlier home/away ATS test (FINDINGS line ~258), no lineup-prior model.
**Claim.** When stars are ruled out late, the market moves the line by a roughly player-level value; the lineup actually used (often rarely-seen combinations, small samples) is where L-RAPM's informed priors help most. A projected-lineup margin from L-RAPM (with Dummy-RAPM handling of low-minute fill-ins) beats the close on games with 1+ rotation player newly OUT inside ~3 hours of tip.
**Data needed.** NBA stint-level pbp 2021-22 to 2025-26 (current season held out); injury-report timestamps; projected starting/rotation lineups at decision time; closing and Kalshi decision-time lines.
**Test.** Fit RAPM, L-RAPM and Dummy RAPM on rolling prior data only; for late-absence games compute projected margin from the expected rotation; regress (actual margin − close) on (projected margin − close). Compare to our current injury adjustment by log-loss/ATS on holdout; game-clustered CIs.
**Expected (guess).** Guess: small; the Dummy-RAPM gain in the paper is only 0.30% RMSE overall. Any edge would be concentrated in late-absence games with unusual lineups; kill if the residual slope is not significant there.
**Priority.** Medium (NBA is priority one; feeds injury/lineup features).
**Sources.** https://arxiv.org/abs/2601.15000 ; https://arxiv.org/abs/2608.19454

## #82 LATE-PRICE-PATH-DEPENDENCE (method + historical, medium; Kalshi game lines and props, all sports; entry-vs-close study) — 2026-11-30
**Source (verified abstract).** Hanyu, H., Ishii, S., Otani, S. & Teramoto, K. (2026). "Are Final Market Prices Sufficient for Information Aggregation? Evidence from Last-Minute Dynamics in Parimutuel Betting." arXiv:2509.14645. Abstract: "expected returns depend not only on final odds but also on the path through which they are reached: horses with final-five-minute odds declines earn higher realized returns than horses with similar final odds ... final-stage odds declines arise from informed bettors' late wagers based on private signals." Horse racing (parimutuel), not US sports. Not in repo (grep for title/path dependence; nearest are scout-11-29-36 calibration-by-horizon and scout-11-29-44 whale trades, which test level/size, not late path).
**Claim.** At equal pregame Kalshi price, a contract whose ask rose in the final ~30-60 minutes before start (late informed money; e.g. lineup/goalie news we may not have parsed) settles YES more often than its final price implies, and a contract that faded late settles YES less often. Practical use: (a) a late-path feature in the model, (b) the 1-2 hour pre-start recheck — a late adverse move on an already-placed leg is information, not noise (no auto-exit change until reviewed).
**Data needed.** Our recorder's Kalshi price snapshots (bid/ask/last with timestamps) for settled sports markets; settlement; start times; book-close archives 2021+ for a sportsbook replay of the same path effect (open/T-60/close lines).
**Test.** Bucket by final pre-start price; within bucket, compare realized YES rate for late risers vs faders (Δ ask over T-60→T-0 above/below thresholds), game-clustered bootstrap; control for news timestamps where available. Sportsbook replay: within closing-line bucket, compare cover rate by late line-move direction on 2021-2025, current season held out.
**Expected (guess).** Guess: positive but small in liquid NBA/NFL sides (books absorb late moves) and larger in thin Kalshi prop markets. Kill if the riser-minus-fader YES gap within price bucket is not significant.
**Priority.** Medium (directly informs the early-entry study and pre-start recheck in standing orders).
**Sources.** https://arxiv.org/abs/2509.14645


## #83 BELIEF-NOISE-SCALED-FLB (method/theory + historical, low-medium; Kalshi legs all sports; calibration conditioning) — 2026-11-30
**Source (verified abstract).** Nash, U. W. (2018). "Fair Odds for Noisy Probabilities." arXiv:1811.12516 (econ.TH). Abstract: "the buyer and the seller agree to odds that are higher (lower) than the reciprocal of their averaged unbiased probabilities when this average indicates the outcome is more (less) likely to occur than chance. The favorite-longshot bias thereby emerges to establish the foundation of an equitable market." Theory only, no data. Contrast (verified abstract, weather markets, not sports): Qiu & Qiu (2026), "Time-Varying Favorite-Longshot Bias in Polymarket Weather Markets," arXiv:2610.13593: "Longshot overpricing mainly occurs at distant horizons, whereas favorite overpricing becomes much stronger during the final 1-12 hours and is nearly one order of magnitude larger." Repo check: neither arXiv id nor title appears in research/ (rg). Nearest logged: #36 horizon calibration (Glasson: no sports FLB on Polymarket), 2607.14430 (Kalshi near-expiry Prelec >1, parlay markup), IDEA_QUEUE 2026-11-29 marginal-disagreement joint dependence (a joint-model idea, not price calibration).
**Claim.** Miscalibration at a given Kalshi price is not a function of price alone; it scales with how noisy the crowd's belief is. Per Nash, more belief noise → favorites priced below true frequency and longshots above (classic FLB, bigger when noise is bigger). Qiu & Qiu show the sign can flip to favorite overpricing in the last hours. For us this matters because our combos are built from 75%+ legs and 90%+ "safe" legs: if heavy favorites are overpriced in low-noise, late-horizon conditions and underpriced in high-noise ones, the safe-leg add-on should be chosen by noise/horizon, not by price.
**Data needed.** Recorder Kalshi snapshots (bid/ask/last, timestamps) for settled sports markets; noise proxies per market: Kalshi bid-ask spread and depth, cross-book dispersion of the same line (consensus-feed per-book prices, open→close), and our model-vs-market gap; settlement; start time. Sportsbook replay: 2021+ per-book closing lines.
**Test.** Current season held out. Logistic recalibration logit(y) ~ a + b·logit(p) + c·noise + d·logit(p)·noise, with horizon buckets (≥24h, 6-24h, 1-6h, <1h) and game-clustered SEs. Key coefficient d (slope change with noise). Practical check: realized YES minus ask for legs ≥0.85 split by low/high noise tercile and horizon, after fees. Sportsbook replay: within de-vigged close bucket, cover/win rate vs cross-book dispersion tercile.
**Expected (guess).** Guess: small; most likely visible only in thin markets (CBB, props, NHL) and in the ≥0.85 tail we lean on for safe legs. Kill if d is not significant and the ≥0.85 hit-minus-ask gap does not differ by noise tercile.
**Priority.** Low-medium (cheap add-on to #36 using the same price-path data; directly bears on the Nov 28 safe-leg requote rule).
**Sources.** https://arxiv.org/abs/1811.12516 ; https://arxiv.org/abs/2610.13593


## #84 NBA-3PM-SHOT-QUALITY-SHRINK (method + historical, medium; NBA 3PM/PTS props, Kalshi 3PM ladders) — 2026-11-30
**Source (verified abstract).** Daly-Grafstein, D. & Bornn, L. (2018). "Rao-Blackwellizing Field Goal Percentage." arXiv:1808.04871. Abstract: "we propose a shot-make probability model that conditions probability estimates on shot trajectory information, thereby reducing the variance of the new estimator relative to standard FG% ... RB-FG% is better than raw FG% at predicting 3-point shooting and true-shooting percentages ... creating the potential to estimate shooting statistics earlier in a season than was previously possible." Uses 2014-15 optical tracking (entry angle, depth, left-right), which is not public. Repo check: arXiv id and title not in research/ (rg). Related but different: #35 NBA-PROP-UNDER-LEAN-3PM (a flat under lean by stat, not player-specific luck); FACTORS_NBA_EFFECTS "KOBE shot quality" reliability row (descriptive, "no line test").
**Claim.** Short-run 3P% is mostly noise. A shooting estimate that conditions on shot quality has lower variance than raw makes. If 3PM prop lines (and Kalshi 3PM ladder prices) move with a player's recent raw 3P% hot or cold run more than his shot-quality-expected 3P% supports, then after hot runs the over is overpriced, and after cold runs it is underpriced. Lean NO / lower rung after hot runs, and YES after cold runs, when 3PA volume is stable.
**Data needed.** Public proxy for trajectory data: NBA shot-chart locations plus closest-defender/catch-and-shoot vs pull-up tracking splits by game (nba_api), to fit an expected-3P% model; our data/odds_hist.db prop_lines 3PM (2023-10→2026-04 per TESTABLE_IDEAS) plus Kalshi 3PM settlements; box scores for 3PA/3PM; minutes/injury context.
**Test.** Train the expected-3P% model on 2021-22 to 2024-25 and hold out 2025-26 plus the current season. Per player-game: luck = (last-10 3PM − last-10 x3PM) / sqrt(3PA). Regress (actual 3PM − line-implied median) and over-hit-rate vs the de-vigged close on luck, controlling for projected 3PA and minutes, with player-clustered SEs. Also check whether the line moved with raw 3P% (line change ~ luck) and whether that move came back. Compare to a plain shrink of raw 3P% toward the career average, so the gain from shot quality is measured separately.
**Expected (guess).** Guess: small; books likely already shrink 3P%. Any edge is likely at higher rungs (3+/4+ 3PM) and early in the season, when samples are small. Kill if the luck coefficient on the residual vs close is not significant, or if a plain shrink to the career average does as well.
**Priority.** Medium (NBA is priority one; 3PM legs show up in our combos).
**Sources.** https://arxiv.org/abs/1808.04871


## #85 COACH-ROTATION-SIGNATURE-MINUTES (method + historical, medium; NBA/CBB player props, esp. in expected blowouts) — 2026-11-30
**Source (verified abstract).** Sampaio, J., Gómez, M. Á., Cuzzolin, F. & Calleja-González, J. (2026). "Beyond minutes played: Rotation architecture as a persistent club-level signature in elite basketball." PLOS ONE, doi 10.1371/journal.pone.0360790 (PMC13712522). Abstract: "We reconstructed 65,657 on-court stints from two complete EuroLeague regular seasons ... matched clubs remained closer to their own previous signature than to randomly paired club-season profiles (mean distance 1.68 vs. 2.62; p < .001). Game state affected rotation depth far more than the signature: a 20-point margin explained 14.33% of within-club variance in effective rotation but 0.80% in signature deviation." EuroLeague, not NBA. Repo check: DOI/PMC id/title not in research/ (rg); nearest are TESTABLE_IDEAS #10 NBA-BLOWOUT-BENCH (a league-wide bench-over idea) and the FACTORS_NBA first-half props row ("coach rotation", no quantified evidence).
**Claim.** How each team spreads minutes is a stable, team/coach-level trait that carries over between seasons, and game margin moves rotation depth a lot. So a minutes model that adds a team's rotation signature (how far down the bench it goes, how fragmented its stints are, how it handles margin, and how much 4th-quarter exposure goes to starters) should project starter and bench minutes better than a league-wide blowout haircut. That matters most in expected-blowout games (big spreads, like the heavy-favorite legs we use). Props tied to minutes (PTS/REB/AST, and low-rung Kalshi ladders) are then mispriced where a coach's blowout habits differ from the league average.
**Data needed.** NBA play-by-play/stint data (nba_api PBP or pbpstats) 2021-22+, to build per-team-season signature features from the prior season and rolling current-season data; pregame spread/total; player minutes; odds_hist.db prop_lines (PTS/REB/AST 2023-10→2026-04) plus Kalshi prop settlements. CBB optional (thinner PBP).
**Test.** Train on 2021-22 to 2024-25 and hold out 2025-26 plus the current season. (1) Minutes: predict player minutes with the baseline model vs baseline + team signature × |spread| interactions. Report out-of-sample MAE overall and in |spread| ≥ 10 games. (2) Market: in |spread| ≥ 10 games, regress (actual stat − line median) on (signature-projected minutes − baseline minutes), clustered by game. Also check the over hit rate vs the de-vigged close for starters on deep-rotation, early-pull teams vs teams that ride their starters.
**Expected (guess).** Guess: modest minutes-MAE gain, concentrated in blowout-prone games. Any price edge is likely on starter unders and bench overs for early-pull coaches. Kill if the signature doesn't beat a plain team fixed effect on out-of-sample minutes MAE.
**Priority.** Medium (NBA priority; also improves the injury-recheck and minutes inputs for combo legs).
**Sources.** https://pmc.ncbi.nlm.nih.gov/articles/PMC13712522/ ; https://doi.org/10.1371/journal.pone.0360790

**Side note (supports #62 SCORE-DRIVEN-RATING-UPDATE, not new):** Shorewala & Yang 2025, "Beyond Winning: Margin of Victory Relative to Expectation Unlocks Accurate Skill Ratings" (arXiv:2506.00348). Abstract: MOVDA updates ratings on the gap between true MOV and a learned "scaled hyperbolic tangent" expected MOV; on "13,619 games" of NBA 2013-2023 it "reduces Brier score prediction error by 1.54% compared to TrueSkill". Add it as a benchmark in the #62 rating-update comparison.


## #86 NBA-FAT-TAIL-PATHS-SAFE-LEGS (method + 2018-2024 data, medium; NBA >=0.90 ML/alt-spread legs) — 2026-11-30
**Source (verified, arXiv HTML).** "The Blown Lead Paradox: A Pathwise Calibration Benchmark for Win Probability Forecasts" (arXiv:2601.18774; HTML title "Extreme-Path Benchmarks for Sequential Probability Forecasts..."). Abstract: "We detect no global departure in the NFL and a systematic excess of extreme losing-team peaks in the NBA. In the upper 5% benchmark tail, the NBA excess is 1.3% (95% interval 0.4% to 2.3%); first crossings of a published win probability of 0.95 show the same positive gap between observed and implied loss rates." Data: ESPN feeds, n=1832 NFL and n=8261 NBA games.
**Claim.** NBA game paths are more volatile than standard calibrated models assume, so our NBA margin distribution may be too thin-tailed and our >=0.90 NBA safe legs lose more than the model says.
**Data needed.** NBA PBP score paths 2021-22+; our model's pregame probs and margin sd; Kalshi settled NBA legs with entry price; de-vigged closes.
**Test.** Current season held out. Paper's PIT diagnostic on our model and ESPN 2021+; realized vs model loss rate for >=0.90 NBA legs (NFL as control), game-clustered bootstrap; fatter-tailed margin distribution vs normal on alt-spread log loss.
**Expected (guess).** Small, about 1 pt of loss rate at 0.90-0.95, but it compounds across combo legs. Kill if calibrated.
**Priority.** Medium.
**Sources.** https://arxiv.org/abs/2601.18774

## #87 CFB-JETLAG-CAUSAL-NULL (historical 2013-2022, low; CFB/NFL spread travel features) — 2026-11-30
**Source (verified abstract).** PubMed 40481637, "A causal and replication analysis of claims that jet lag affects team sport performance." Abstract: "Nine collegiate football seasons (2013-2022, omitting 2020), for a total of 6245 games were analyzed... Jet lag's effects were compatible with the null hypothesis in both the causal analysis (P = .133) and noncausal replications." Outcome was away teams beating the Las Vegas spread; it also replicated two NFL jet-lag studies.
**Claim.** Time-zone/jet-lag features likely add no ATS value in CFB (and NFL) once the spread is known. Use as a pruning prior.
**Data needed.** CFB/NFL schedules, venue time zones, kickoff body-clock times, closing spreads 2021+, results.
**Test.** Current season held out. ATS ~ hours shifted x body-clock kickoff (spline, team/season controls) on 2021-22 to 2025-26; OOS log loss of our spread model with vs without travel features. Cross-check QO25 and historical_trends NFL13 (already null).
**Expected (guess).** Null. Drop travel features if no OOS gain.
**Priority.** Low.
**Sources.** https://pubmed.ncbi.nlm.nih.gov/40481637/


## #88 NFL-WESTWARD-NIGHT-4TH-DOWN-AGGRESSION (historical 2000-2020, low; NFL evening totals/visitor props) — 2026-11-30
**Source (verified abstract).** PubMed 39419509, "Circadian variation in coaches' decision-making in the National Football League's evening games." 5360 visiting-team games, 2000-2020. Abstract: "in evening games, coaches in teams traveling westward called more offensive plays on fourth down, compared to when they traveled in any other direction... only in evening games, further westward longitudinal degrees traveled predict more fourth downs."
**Claim.** Westward visitors in night games are more aggressive on 4th down than expected, which means more variance, more visitor pass attempts, and maybe totals/alt-spread tails the market doesn't price.
**Data needed.** nflfastR PBP 2021+ (go decisions, expected go rate), kickoff times, venue longitudes, closing spreads/totals, visitor QB props.
**Test.** Current season held out. Replicate go-rate minus expected for evening westward visitors on 2021-22 to 2025-26; if it holds, test over rate, margin dispersion vs spread, visitor pass-attempt overs vs controls, game-clustered bootstrap.
**Expected (guess).** Weak/null (small sample; league-wide aggressiveness rose after 2020). Kill if replication fails.
**Priority.** Low.
**Sources.** https://pubmed.ncbi.nlm.nih.gov/39419509/


## #89 KALSHI-COMBO-NO-EXIT-EARLY-ENTRY-RISK (2026 microstructure, medium-high; Kalshi combos, entry timing) — 2026-11-30
**Source (verified SSRN abstract).** Mahalingham, A. (2026). "Entry Without Exit: Secondary Liquidity in Regulated Prediction Market Parlays." SSRN 7626500. Abstract: "I build an order-book panel of 1,793 Kalshi combination contracts... Only 5 (0.3%) ever showed a resting bid, and only 48 (2.7%) ever showed a closing trade... Exit gets rarer as tickets get longer, falling from 12.1% of two-leg contracts to 0.5% of contracts with eleven or more... The exchange is much cheaper to enter than a sportsbook and, on this evidence, close to impossible to exit."
**Claim.** The standing-order exit step (exit if a key player is ruled out) mostly can't happen on combos. Early-entered combos carry news risk we can't exit, so early entry helps a combo only if the price gain beats expected scratch/downgrade loss. Hedge via the two-sided single-game legs instead.
**Data needed.** Our combo tickets (entry time, legs, quotes), RFQ/requote logs, sell attempts, news timestamps, single-leg prices.
**Test.** Measure our own combo exit availability by leg count; compare entry quote vs T-60 quote for the same legs; news-adjusted EV of early vs late entry by leg count and lead time; hedge cost through single legs.
**Expected (guess).** Early-entry edge shrinks as legs are added; night-before many-prop combos likely net negative after scratches. Kill if not.
**Priority.** Medium-high (bears on live early-entry practice; study only, no live change off this note).
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7626500

## #90 NBA-BRAND-UNDERDOG-OVERPRICING (historical 2008-2020, low-medium; NBA ML, playoffs + regular-season extension) — 2026-11-30
**Source (verified SSRN abstract).** Vaze, A. (2026). "The 'Sleeping Giant': A Behavioral Anomaly in Prediction Markets." SSRN 6216478. Abstract: "Using 12 seasons of NBA betting data (2008-2020) with Elo-based benchmarks, this study found betting markets tend to overprice dynasty underdogs by a mean bias of +10.43 percentage points (p < 0.0001), while non-dynasty underdogs show no statistically significant bias (+0.08pp, p = 0.82)... +15.81% gross ROI (62.9% win rate)."
**Claim.** Famous-brand underdogs may still be overpriced on Kalshi/books, so the favorite against them is underpriced.
**Data needed.** NBA closing ML 2021+, our model and an Elo, a brand list fixed in advance, Kalshi settled NBA ML.
**Test.** Current season held out. Market minus model prob for brand vs non-brand underdogs, regular season and playoffs; ROI fading brand dogs at close; game-clustered bootstrap; also benchmark vs sharp closes (the paper's Elo benchmark may be weak).
**Expected (guess).** Far smaller than +10pp in 2021+ regular season. Kill if not significant vs our model.
**Priority.** Low-medium.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6216478


## #91 CFB-OFF-KEY-NUMBER-SPREAD-ACCURACY (historical 2011, low; CFB spreads, bowls) — 2026-11-30
**Source (verified SSRN abstract).** Schwartz, A., Van Ness, B. F. & Van Ness, R. A. (2011). "Clustering of College Football Spreads." SSRN 1941008. Abstract: "the betting spread is a good predictor of outcome for college football games during the regular season, but not for bowl games... spreads cluster around 3 points (field goal) and 7 points (touchdown/extra point). Also, the accuracy of the betting line spread improves when the spread clusters on a field goal or touchdown."
**Claim.** Off-key-number CFB closes (and bowl lines) are less accurate, so our model's disagreements there should hit more often per point of gap.
**Data needed.** CFB closing spreads/results 2021+, bowl flag, our model margins.
**Test.** Current season held out. Replicate accuracy on vs off key numbers and bowls vs regular season; then ATS hit rate of model side vs gap × on/off-key × bowl, controlling for |spread|, game-clustered bootstrap.
**Expected (guess).** Small; kill if the interaction is not significant.
**Priority.** Low (bowl season starts mid-December, so a quick test is timely).
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1941008

**Support note for #83 (not a new hypothesis).** Walther et al., SSRN 7552098, "When Can Prediction Market Prices Be Trusted?" (1.5 billion trades, 779,000 Polymarket markets): "We also find no general market-level longshot bias. Instead, low-probability outcomes are initially underpriced before reversing late in the lifecycle. Default outcomes are persistently overpriced. In sports markets, Polymarket matches professional bookmakers' accuracy." This supports adding horizon buckets to the #83 FLB recalibration. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7552098


## #92 NBA-CONTEST-THEORY-STAR-REST-RISK (2023-24 economics paper, medium; NBA star props, combo legs) — 2026-11-30
**Source (verified SSRN abstract).** "Managing the Spotlight: Strategic Labor Allocation in the NBA." SSRN 6962380. Abstract: "Using complete team-game data from the 2023–24 National Basketball Association (NBA) season... team labor allocations fit contest theory's predicted comparative static effects of prize value, costs, and ability asymmetries on effort and outcomes... total effort is highest when teams are evenly matched. The estimated CSF also rationalizes randomness in star-player availability."
**Claim.** Star rest and limited-minutes risk follow game stakes and matchup gap: higher in lopsided, low-leverage games. Star-dependent legs there are overpriced or carry hidden scratch risk, which matters for early-entered combos that can't be exited (#89).
**Data needed.** NBA 2021-22+ availability (DNP-rest, late scratches) and minutes for top-usage players; spread, leverage, national-TV, rest; prop closes; Kalshi settlements.
**Test.** Current season held out. DNP/late-scratch logit and minutes residual on stakes/gap features; star over hit rate and model edge by predicted rest risk; game-clustered bootstrap.
**Expected (guess).** Rest risk is measurably higher in lopsided, low-leverage games; the price edge is small. Kill if there's no held-out log-loss gain.
**Priority.** Medium.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6962380

**Support note for NFL09 / offfeed W1 wind unders (not new).** Borghesi (2013), "Can Prediction Markets Mitigate Price Biases?", J. Prediction Markets 7(1), SSRN 2192492: on Tradesports NFL totals, "while price biases disappear quickly after kickoff, prior to this point they remain largely intact suggesting that casino-style markets and prediction markets may have similar informational limitations" (weather not fully priced). This is a historical precedent that the wind-under bias can persist on an exchange pregame, consistent with the Kalshi W1 paper test. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2192492


### #93 NFL-KALSHI-GAMEDAY-ACCURACY-DECAY (low) — 2026-11-30
**Source (verified, thesis PDF).** Cotti, D. (2026). "Prediction Markets vs. Sportsbooks: A Comparison of NFL Forecast Accuracy." CMC Senior Thesis 4214, Claremont McKenna. Abstract: "using data from 285 NFL games in the 2025-26 season ... Kalshi produces slightly more accurate predictions than DraftKings, but the gap is small and marginally significant. More surprisingly, both platforms become less accurate as the game approaches rather than more accurate." Table 2: Game day coefficient +0.0047* (base), +0.0067** (with probability terms); Kalshi avg Brier 0.209 (5d), 0.2108 (3d), 0.2137 (game day); DraftKings 0.2147, 0.2283, 0.2268. Once probability distribution is controlled, the Kalshi-vs-DK gap "largely disappears."
**Claim.** If real, game-day NFL moneylines are not sharper than 5-day-out prices, which bears on the Kalshi early-entry rule. Probably one-season noise.
**Data.** NFL moneyline snapshots T-5d / T-3d / close, 2021+; Kalshi NFL prices from 2025; results.
**Test.** Brier/log loss by snapshot time, game-clustered bootstrap, 2021-22 to 2025-26; hold out 2026-27; split by games with key news between T-5d and close.
**Expected effect.** My guess: no effect on multi-season data (close at least as good). Do not change early entry off this.
**Related.** Kalshi early-entry standing order; #89; Moshrefi 2607.14430 (already logged, L002).
**Sources.** https://scholarship.claremont.edu/cmc_theses/4214


### #94 NBA-LIVE-TOTALS-DISPOSITION-EFFECT (low-medium) — 2026-11-30
**Source (verified abstract).** Borghesi, R. (2014). "The Impact of the Disposition Effect on Asset Prices: Insight from the NBA." Journal of Economics and Finance 38(4), 698-711; SSRN 2152558. Abstract: "contracts which have fallen off pace to exceed the stated contract total become overpriced and experience negative future returns. Likewise, ... contracts on games in which teams are on pace to exceed the stated total become underpriced and experience significantly positive future returns." Data: Tradesports NBA totals contracts. The abstract gives no effect size.
**Claim.** The same off-pace/on-pace mispricing may exist in Kalshi in-game NBA totals. It's the same family as the near-expiry insurance demand in Moshrefi (already logged, L002) but uses a pace signal you can compute live.
**Data.** Kalshi NBA totals trade/quote history 2025-26+, play-by-play score/clock, pregame total, final total.
**Test.** At checkpoints (end Q1, half, end Q3, 6:00 Q4) bucket by projected-final-minus-line gap; compare price vs realized frequency; ROI at executable asks after fees; 2025-26 discovery, 2026-27 held out.
**Expected effect.** Direction from the paper. Size after fees unknown (my guess: small, late-game). Research only: no live tickets off this.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2152558

*Checked and skipped this pass:* PMC11569641 (NHL goalie regular-season load vs playoff save%, null, n=111 goalie-seasons; goalie workload already tested null in round 732). SSRN 7551758 (KHL rink narrowing makes games closer, not applicable since NHL rinks are uniform).


### #95 CFB-ALT-SPREAD-MARGIN-MULTIPLIERS (low) — 2026-11-30
**Source (verified, arXiv HTML).** Sides, R. & Harvill, J. L. (2022). "Converting College Football Point Spread Differentials to Probabilities." arXiv 2212.08116. Method: fit a zero-mean normal (they use SD 22; "a standard deviation of 21, the actual standard deviation of the games in the 2021 season ... fits the historical data well. However, a standard deviation of 22 ... resulted in a closer match"), then scale each exact margin by a historical multiplier from Boyd (2015) data spanning 1980-2014. Table 3 multipliers: margin 0 → 0, 1 → 0.9, 2 → 0.7, 3 → 2.7, 4 → 1.1, 5 → 0.7, 6 → 0.8, 7 → 2.1, 8 → 0.7, 9 → 0.4, 10 → 1.3, 11 → 0.7. Example on the page: normal area 2.5-3.5 is 0.036, historical 0.096.
**Claim.** If Kalshi CFB alt-spread rungs (and combo legs built from them) are priced off a smooth shape around the main line, rungs that straddle 3 and 7 are mispriced: e.g. +2.5/+3.5 and +6.5/+7.5 rungs should differ by more than a smooth curve implies. Conference-title week and bowls give a short sample now.
**Data.** CFB closing spreads + final margins 2021+ (no CFB closes on disk per Exp 30, so this needs a closes source first); Kalshi CFB alt-spread rung asks 2025+.
**Test.** Refit the multipliers on 2021-2025 FBS games (check whether 1980-2014 values still hold after OT/clock rule changes, which also tests decay of a historical pattern). Build rung probabilities = normal(SD fit) × refit multipliers, compare with Kalshi rung asks; log loss/Brier vs smooth-normal baseline and ROI at executable asks for rungs adjacent to 3/7/10. Hold out 2026 season.
**Expected effect.** Calibration gain only at rungs next to 3/7/10 (my guess: small). Bettable only if Kalshi rungs come from a smooth shape.
**Related.** #91 (off-key-number CFB accuracy, parked for no closes); margin-of-victory Elo ladder entry (arXiv 1802.00527, NFL). Not a repeat: this adds a CFB-specific, published margin multiplier table that plugs straight into rung pricing.
**Sources.** https://arxiv.org/abs/2212.08116

*Checked and skipped this pass:* arXiv 2611.19289 (rival market-maker spreads, RL simulation, no sports data). arXiv 1701.02814 (Kelly with probability-estimation error; Kelly shrinkage already covered in library/STRATEGY_AND_MATH.md). arXiv 1910.08858 and 1710.06551 (abstracts give no testable specifics). Already logged: 2611.34688, 2611.10152, 2605.16066.


## #96 CBB-ML-FLB-HEAVY-FAVORITE (historical, medium; CBB Kalshi moneylines / KXNCAAMBGAME, especially heavy favorites) — 2026-11-30
Logged Nov 30 2026 ~9:00 PM PT. Full-repo dup check: not in FINDINGS, hypotheses.jsonl, or papers_library. Related but different: #38 is a *spread* 20-point favorite/dog split (Paul & Weinbach 2005); #83 is a general belief-noise FLB method; #73 cites a different Berkowitz/Depken/Gandar paper (SSRN 2024252, number of books and sides-line accuracy). This is moneyline FLB in college hoops.

**Source (verified IDEAS abstract + ScienceDirect publisher-page excerpts this pass).** Berkowitz, J.P., Depken, C.A. & Gandar, J.M. (2017). "A favorite-longshot bias in fixed-odds betting markets: Evidence from college basketball and college football." The Quarterly Review of Economics and Finance 63:233-239. DOI 10.1016/j.qref.2015.11.011. Abstract: "the favorite-longshot bias persists in money-line betting markets of both college basketball and college football. This is the first clear evidence of the favorite-longshot bias existing in fixed-odds money-line betting markets in the US... betting on heavy favorites in both of these markets yields an average return close to zero, suggesting this strategy removes the negative expected return created by the bookmaker's commission. This 'break even' betting strategy persisted in both sports over the sample period. Thus, the evidence suggests that these two betting markets are efficient within transaction costs." ScienceDirect page (S1062976916000041): Sportsbook Reviews data, 2007-08 to 2012-13; 22,222 NCAA basketball games and 4,662 NCAA FBS games, 21,888 / 4,423 after dropping games with no closing money line.

**Claim.** In CBB moneylines, longshots are worse than heavy favorites after the vig. At sportsbooks the heavy-favorite side only got back to about break-even in 2007-13, so this is a calibration/cost fact, not a proven +EV rule. On Kalshi the fee and spread are different, and the board now includes many 99-cent buy-game favorites (including some non-D-I visitors), so the same pattern should be retested as: heavy-favorite YES contracts are better calibrated than longshot YES, and may be closer to usable after fees than longshots.

**Data needed.** CBB closing moneylines and results 2021-22+ (historical_trends / odds_hist / data/cbb); Kalshi KXNCAAMBGAME snapshots and settlements (ask, fee, mid).

**Test.** Fit 2021-22 to 2025-26; hold out 2026-27 only. Bucket de-vigged favorite win probability; report hit rate vs implied prob and ROI at Kalshi ask+fee by bucket (especially p>=0.85 and p>=0.95). Game-clustered CIs; Holm vs a single "all moneylines are calibrated" null. Kill if heavy-favorite Kalshi ROI is not better than longshot ROI, or if neither beats fees.

**Expected (guess).** Pattern of relative FLB still there; heavy favorites near break-even or small negative after Kalshi fees, longshots clearly worse. Not a standalone auto-bet. Useful for combo-leg screening: do not treat 99-cent CBB dogs as cheap lottery tickets, and do not treat 99-cent favorites as automatically "safe" without the sigma check in #73.

**Priority.** Medium.
**Confidence.** Medium on the historical moneyline FLB (abstract is clear); low-medium that it is still +EV on Kalshi after fees.
**Sources.** https://ideas.repec.org/a/eee/quaeco/v63y2017ic/p233-239.html ; https://www.sciencedirect.com/science/article/abs/pii/S1062976916000041 ; https://doi.org/10.1016/j.qref.2015.11.011


## #97 CBB-WDNC-SPREAD-ML-PORTFOLIO (historical method, low-medium; CBB Kalshi spread + moneyline on the same heavy-favorite game) — 2026-11-30
Logged Nov 30 2026 ~9:00 PM PT. Not previously logged. Related to #38 (big dogs covering) and #96 (moneyline FLB), but this is the *joint* spread-vs-ML claim.

**Source (verified working-paper PDF, first 8 of 31 pages).** Berkowitz, J.P., Depken, C.A., II & Gandar, J.M. (August 2016). "Exploiting the 'Win but Does Not Cover' Phenomenon in College Basketball." UNC Charlotte Economics Working Paper 2016-007. Not peer-reviewed; circulated for discussion. Abstract: "Wolfers (2006) was the first to document that heavy favorites in college basketball win but fail to cover the pre-game point spread at a statistically higher rate than expected. We generate a strategy to exploit this 'win but does not cover' (WDNC) phenomenon using two wagers: bet the underdog (favorite) on the sides-line (money-line). Both bets win if the favorite WDNC the spread and one bet wins otherwise. The minimum-variance portfolio best exploits this anomaly, yielding an average return of 0.34% per game with a positive return in five of the seven seasons of college basketball analyzed." They define heavy favorites as 12+ points (Wolfers). Data section: SportsInsight, 26,751 NCAA D-I men's games, 2005-06 through 2012-13. Naive 50/50 averaged 0.02% per game; mean-variance "optimal" averaged -0.41% per game. They also note the point-shaving interpretation of Wolfers is disputed (Barnhardt and Heston 2010; Borghesi 2008) but say the WDNC frequency finding itself had not been disputed.

**Claim.** For heavy CBB favorites, P(win) and P(cover) can be jointly misaligned: the favorite still wins often enough that the moneyline is fair-to-cheap, while the favorite covers less often than the spread implies, so the dog ATS has value. On Kalshi we can test the same two-leg book (dog on KXNCAAMBSPREAD at the listed rung, favorite on KXNCAAMBGAME) without needing a sportsbook parlay.

**Data needed.** 2021-22+ CBB closing spreads, moneylines, and final margins; Kalshi same-game KXNCAAMBSPREAD and KXNCAAMBGAME quotes/settlements.

**Test.** 2021-22 to 2025-26, hold out 2026-27 only. In games with closing spread >=12 (and a 15/20 sensitivity), measure P(win but not cover) vs the product implied by de-vigged ML and spread. Then grade three portfolios at closing sportsbook prices and at Kalshi ask+fee: dog ATS only, favorite ML only, and a min-variance mix. Kill if WDNC is no more frequent than the joint implied probability, or if the mixed book loses after Kalshi fees.

**Expected (guess).** WDNC still shows up in buy games, but 0.34% per game will not survive Kalshi fees and spreads. The useful result is a consistency check between our ML and alt-spread ladders, not a live ticket. Working-paper status is a reason to keep priority low-medium.

**Priority.** Low-medium.
**Confidence.** Low-medium (clear PDF numbers, but not peer-reviewed and sample ends 2012-13).
**Sources.** https://belkcollegeofbusiness.charlotte.edu/economic-working-papers/wp-content/uploads/sites/850/2012/10/wp2016-007.pdf


## #98 CBB-NCAAT-ACC-OPENING-ROUND-COVER (historical, low; NCAA tournament Kalshi spreads, mainly March) — 2026-11-30
Logged Nov 30 2026 ~9:00 PM PT. Not in the repo as a finding. Hickman & Metz (2025) on early-season *regular-season* line accuracy is already in papers_library as support for #32; this is a different Hickman paper on the tournament.

**Source (verified IDEAS abstract).** Hickman, D.C. (2020). "Efficiency in the madness? examining the betting market for the ncaa men's basketball tournament." Journal of Economics and Finance 44(3):611-626. DOI 10.1007/s12197-020-09507-7. Abstract: "This study uses data from 1996 to 2019 to examine efficiency in this market and to analyze whether bettors display any significant biases with respect to tournament seeding or conference affiliation of participants. The results indicate the market operates at an efficient level, with very little in the way of detectable bias based on seeding. The most noticeable anomaly is a tendency for teams from the Atlantic Coast Conference (ACC) to cover the spread less than would be expected in an efficient market, particularly in the opening round." No effect size in the abstract.

**Claim.** Tournament CBB spreads are mostly efficient by seed, but ACC teams, especially in the Round of 64, may cover less than a fair bet. Test it as a pre-registered March hypothesis, not a live rule now.

**Data needed.** NCAA tournament games 2021+, closing spreads and results, conference of each team, round; later Kalshi tournament spread settlements.

**Test.** Discovery on 2021-25 tournaments (and a 1996-2019 replication if we can get the older lines); hold out 2026-27 only (the 2027 tournament). ACC vs other power conferences, split by opening round vs later rounds, cover rate minus 50% with game-level CIs and a multiple-testing correction across conferences. Kill if the ACC opening-round gap is not negative and significant after the correction.

**Expected (guess).** Likely decayed or one-conference data-mining; abstract already says the market is efficient overall. Log held, decayed, or confirmed in March. No live change now.

**Priority.** Low (seasonal).
**Confidence.** Low-medium on the historical ACC note; low that it still exists.
**Sources.** https://ideas.repec.org/a/spr/jecfin/v44y2020i3d10.1007_s12197-020-09507-7.html ; https://doi.org/10.1007/s12197-020-09507-7


## #99 KALSHI-NCAAB-MARKET-STRUCTURE (microstructure, medium; all Kalshi men's CBB series) — 2026-11-30
Logged Nov 30 2026 ~9:00 PM PT. Not previously logged as a market-structure finding. Listing-time facts below already appear in research/listing_times/REPORT.md (public API, Nov 25 2026); this pass adds official category structure, series tickers, and a third-party volume snapshot. Our recorder still does not include NCAAB (same report).

**Sources (verified this pass).** Official Kalshi category https://kalshi.com/category/sports/basketball/college-basketball-m and KenPom tab, fetched the evening of Nov 30 2026. At that snapshot the category listed 419 College Basketball (M) markets vs 328 NBA, with a "3 of 47" game carousel. Visible series/tabs: Games (KXNCAAMBGAME moneylines, including D-I vs D-I and some non-D-I visitors), Win Totals (32), Awards (28), AP Poll (95), AP Poll Futures (3), Championship Qualifiers (5), Coaches (2), Conference Champion (31), Early-Season Tournaments (1), KenPom (11; series KXNCAAMBKENPOMTOP and KXNCAAMBKENPOMRANK for top 5/10/25 and #1 on Mar 8, Mar 15, and Apr 7 2027), Reg Season Futures (21), Stat Leaders (9), Tournament Seeds (5), Tournament Specials (2), Events (1). Combos are offered on game pages. Example game-page volumes on the Dec 1 slate were uneven: Vassar vs Bryant $610,564; Champion Christian vs Southern $203,927; several high-major games under $20k or listed as NEW with no volume. Several listed moneylines were 99% / 1%. Spreads are a separate series, KXNCAAMBSPREAD (alt rungs such as "Team wins by over X.5"), confirmed on official market URLs and on TickerTracker. TickerTracker (third-party, not Kalshi official) reported $316,428,114 in KXNCAAMBSPREAD volume over the last 30 days, 1,304 active events, 6,205 events tracked, with the largest event Houston vs Kansas (Nov 19) at $5,361,000. Internal listing study (Kalshi public API, Nov 25): NCAAB moneylines list ~4 days early (median ~98h), often 6 PM or noon PT; spreads/totals the day before (median ~27h), commonly noon-6 PM PT; books often wide and thin at open (0% met "spread <=6c and size >=10" in the first hour; ~25% after 6-12 hours). I did not open an official game-totals series page this pass, so I am not naming a totals ticker.

**Claim.** Kalshi NCAAB is a large, broad board (more listed CBB markets than NBA at this snapshot), but liquidity is concentrated in a few featured spread rungs while many low-major and 99-cent moneyline games stay thin. That is a plausible place for the bigger gaps Blaine expects, and it is also where #73's larger residual sigma would hurt "safe" heavy favorites. KenPom-rank contracts are a separate, currently thin, market that can be checked against the live kenpom.com board.

**Data needed.** Kalshi public API history for KXNCAAMBGAME, KXNCAAMBSPREAD, and KenPom series (quotes, volume, spread, size, created/open times); settlements; conference / D-I flag.

**Test.** 2025-26 discovery, hold out 2026-27 only. (1) Calibration and ask+fee ROI by volume quintile, conference tier, and implied probability bucket (especially 95%+ favorites). (2) Time-to-usable-book from official open, replicating the Nov 25 listing study on a longer window. (3) KenPom-contract mid vs actual KenPom rank/top-N on the settlement date, once those contracts have real volume. Kill the "bigger gaps than NBA" claim if, after fees, CBB calibration is not worse than NBA in the same probability and volume buckets.

**Expected (guess).** High-volume featured spreads are fairly tight; the edge, if any, is in thin low-major games and in 99-cent rungs that a single league-wide sigma would misprice. KenPom contracts are too thin to trade now.

**Priority.** Medium.
**Confidence.** High on the market map (official pages); medium on the volume numbers (third-party tracker); low-medium on a persistent Kalshi pricing gap until we measure it.
**Sources.** https://kalshi.com/category/sports/basketball/college-basketball-m ; https://kalshi.com/category/sports/basketball/college-basketball-m/kenpom ; https://ticker-tracker.com/m/kxncaambspread ; research/listing_times/REPORT.md


## #100 KENPOM-NO-INJURY-ADJ-AND-EARLY-WARTS (method, medium; CBB Kalshi game lines when a rotation regular is out, and early-season rating error) — 2026-11-30
Logged Nov 30 2026 ~9:00 PM PT. Not logged before as a KenPom-construction finding. #32 is about returning-minutes *dogs* early in the year (Las Vegas Sun / Shark Simons) and already points at KenPom/Torvik priors; Hickman & Metz (2025) on early-season line accuracy is already in papers_library as support for that. This is Pomeroy's own statement that the published rating ignores injuries, plus his early-season "warts" warning.

**Source (verified KenPom blog page this pass).** Pomeroy, K. (Nov 29, 2006, with later update notes on the same page). "Ratings Explanation." https://kenpom.com/blog/ratings-explanation/ . Direct quotes: "The purpose of this system is to show how strong a team would be if it played tonight, independent of injuries or emotional factors." Adjusted efficiencies "refer to how a team would perform against average competition at a neutral site." "The adjusted game efficiencies are then averaged (with more weighting to recent games) to produce the final adjusted offensive efficiency." Pythagorean exponent updated to 10.25 beginning with the 2012 season. On weaknesses: early in the post there was no margin cap (a later note says this is "no longer true, exactly" and points to a 2014 methodology tweak); "The warts tend to decrease as more games are played." Consistency is reported but "not included in the ratings calculation," and "Highly rated teams that are inconsistent tend to look beatable more often." A 2006 home-court tweak of +1.4% to home OE / visitor DE is on this page but may have changed in later updates, so I am not treating 1.4% as the current constant. Official site also sells a 12-month subscription and API access (kenpom.com/register-api.php).

**Claim.** A raw KenPom (or similarly constructed tempo-free) preview will be too strong when a team's usual minutes are out, because the rating is defined to ignore injuries. The same ratings are noisier early, before the warts shrink. If Kalshi CBB prices track the public computer number, games with a known absence — and early-season games for high-turnover rosters — are where an injury- or continuity-adjusted preview can beat both the computer and the market. This is the injury-adjustment analog of #81 (NBA RAPM), not a rerun of #32's returning-dog rule.

**Data needed.** Daily or pregame KenPom/Torvik AdjEM (subscriber export or scraped public tables); player minutes and DNPs; a pregame out/probable flag where we can build one; closing spreads/totals and Kalshi KXNCAAMBGAME / KXNCAAMBSPREAD prices, 2021-22+.

**Test.** 2021-22 to 2025-26, hold out 2026-27 only. Build a simple absence adjustment (remove the out player's recent per-100 or minutes-weighted production, shrink toward team bench). Compare log loss / MAE of raw rating, absence-adjusted rating, and the close, split by (a) games with a top-3 minutes man out vs not, and (b) November vs January-plus. Then ask+fee ROI on Kalshi when the adjusted preview disagrees with the close or with Kalshi mid. Kill if the adjustment does not improve OOS log loss in absence games, or if early-season rating error is no larger than midseason error.

**Expected (guess).** Absence adjustment helps more than a generic early-season bump; early-season extra error is real but partly already in #08/#32 and may be priced by late November (Hickman & Metz). Medium priority because it is a model feature, not a bet rule.

**Priority.** Medium.
**Confidence.** High that official KenPom ignores injuries (his words); medium that an absence adjustment will beat the close OOS.
**Sources.** https://kenpom.com/blog/ratings-explanation/ ; https://kenpom.com/register-api.php


## #101 CBB-FREE-SOURCES-AND-INJURY-GAPS (sources + method, medium; data build for all CBB Kalshi work) — 2026-11-30
Logged Nov 30 2026 ~9:00 PM PT. Catalog and a test, not a bet. I only list sources I opened or that are already documented in-repo this pass.

**Free / public sources verified this pass (name, URL, what it gives, scrapeable, reliability).**
- Bart Torvik T-Rank, https://barttorvik.com/ — free public tempo-free team tables (AdjO, AdjD, AdjT, date filters). HTML tables, practically scrapeable. Good for daily ratings; I did not independently verify his exact recency weights (a Covers.com explainer from Jul 28 2026 describes them, but that is secondary).
- KenPom, https://kenpom.com/ — front-end ratings; full history, exports, and API are paid ($24.95 for 12 months; API signup at https://kenpom.com/register-api.php). Most useful fields sit behind the sub. Methodology: see #100.
- ESPN NCAAM odds, https://www.espn.com/mens-college-basketball/odds — free opening and current spread, moneyline, and totals. Scoreboard and stats pages are also live for 2026-27. HTML/JSON, commonly scraped; lines are a public book consensus, not a close.
- ESPN mens-college-basketball/injuries (https://www.espn.com/mens-college-basketball/injuries) returned 404 when fetched this pass. Do not treat it as a working programmatic injury feed.
- RotoWire CBB injury report, https://www.rotowire.com/cbasketball/injury-report.php — a dedicated NCAAB injury report exists, but the page says the full report requires a login. Not a free firehose.
- Kalshi public API, https://api.elections.kalshi.com/trade-api/v2/events — official created/open times, bid/ask/size. Already used in research/listing_times/REPORT.md. This is the programmatic source for Kalshi CBB prices. Our own recorder still does not capture NCAAB.
- TickerTracker KXNCAAMBSPREAD, https://ticker-tracker.com/m/kxncaambspread — free third-party volume totals, not official Kalshi stats.

**Claim.** Unlike the NBA, men's college basketball has no reliable, free, league-wide official injury report we could open this pass. Computer ratings that ignore injuries (#100) plus thin Kalshi books (#99) mean a homegrown absence flag (box-score DNP of a minutes regular, plus beat-writer / team notes when we have them) is a first-class CBB feature. The test is whether that flag has pregame residual vs the close and vs Kalshi.

**Data needed.** Box scores with minutes and DNP 2021-22+; pregame injury notes we can time-stamp when available; closing lines; Kalshi quotes.

**Test.** Define "regular out" as a player with a prior-10-game minutes share above a set threshold who is not in the next official lineup / records a DNP. Using only information available before tip (prior-game DNPs and any pregame note with a timestamp before open or before T-60), regress margin-minus-spread and Kalshi residual on the missing minutes, 2021-22 to 2025-26, hold out 2026-27 only. Kill if the coefficient is not negative for the affected team, or if it adds nothing once the close is in the model (i.e., the market already prices it).

**Expected (guess).** Late-breaking CBB absences are under-priced more often than NBA absences, especially in mid/low-majors, but many "outs" are known only after tip or not at all, so recall will be low. Still worth building.

**Priority.** Medium (blocks a real CBB model).
**Confidence.** High that a clean free IR is missing; medium that a DNP-based flag will beat the close.
**Sources.** https://barttorvik.com/ ; https://kenpom.com/ ; https://www.espn.com/mens-college-basketball/odds ; https://www.espn.com/mens-college-basketball/injuries ; https://www.rotowire.com/cbasketball/injury-report.php ; https://api.elections.kalshi.com/trade-api/v2/events ; https://ticker-tracker.com/m/kxncaambspread ; research/listing_times/REPORT.md



### #102 NFL-PM25-AIR-QUALITY-TOTALS (low; quirky) — 2026-11-30
**Source (verified, PubMed abstract).** Humphreys, B. R. & Ruseski, J. E. (2023). "Air quality and employee performance in teams: Evidence from the NFL." Elsevier, PMID 37832258. Abstract: "Results using data from about 90,000 offensive plays in 900 NFL games indicate that yards gained per offensive play increase with PM2.5 concentration. Defensive players are relatively more affected by air quality than offensive players." The abstract gives no effect size.
**Claim.** If defenses suffer more in bad air, high-PM2.5 games (wildfire smoke, mostly West Coast Aug-Oct; also CFB) should go over the closing total more often, unless books already shade totals for smoke. Same idea could carry to outdoor CFB.
**Data.** EPA AirNow/AQS hourly PM2.5 at the monitor nearest each outdoor stadium at kickoff, 2021+; NFL/CFB closing totals and finals; roof status.
**Test.** Outdoor games only. Regress (final total - closing total) on kickoff PM2.5 (and a PM2.5 ≥ 35 µg/m³ dummy), controlling for wind/temp/precip; over rate and ROI at -110 in the top PM2.5 decile. 2021-2025 discovery, 2026 held out. Game-clustered bootstrap.
**Expected effect.** Direction from the paper: more yards per play, so overs. My guess: tiny and rare (few high-smoke games a season), so mainly a filter for early-season West Coast totals.
**Related.** Weather/wind entries (e.g. the wind-under bias exchange precedent); no air-quality idea logged before (only an EPA ice-arena link in offfeed_edges/out_catalog.txt).
**Sources.** https://pubmed.ncbi.nlm.nih.gov/37832258/

*Checked and skipped this pass:* Smith & Capron "Overreaction in Football Wagers" (PMID 30427702; regression-to-mean overreaction already covered in FINDINGS). arXiv 2604.20421 (Polymarket full-lifecycle dataset; on-chain, not Kalshi; possible cross-market data source only). arXiv 1701.07316 (NCAAB margin from rankings; our models are stronger than rank-only).


## #103-#112 DEEP FIRECRAWL DIG (Nov 30 2026, ~9:20-9:55 PM PT) - TOP 10 by testability
Brief: Blaine via Grok Bot, Nov 30 9:20 PM: deep dig for testable edges. Full-repo dup check done first (a text corpus of research/ md/jsonl/csv/txt, plus FINDINGS #1-#102, hypotheses.jsonl, IDEA_QUEUE, papers_library, literature/LIT_CATALOG+SYNTHESIS, playbook, REGIME_CHANGES, nba_factors). Most 2023-2026 arXiv/SSRN prediction-market and sports-betting papers surfaced by search are already in the repo; only items with no prior entry are logged below. Every source was fetched this pass (abstract or page), no WebSearch synthesis. Primary window 2021+, holdout 2026-27 only. Firecrawl spend this pass: about 110 credits.

| Rank | # | Idea | Why testable | Confidence |
|---|---|---|---|---|
| 1 | #105 | TEAM-PLAY-UP-DOWN-COEFFICIENT | Data already in repo; one coefficient | Medium that the variable exists in a published model (verified) |
| 2 | #107 | NBA-DEFENDER-MATCHUP-PAIR-PROPS | Free release, 2017+; plugs into prop model | High on data existence/schema |
| 3 | #108 | NBA-SELF-EXCITING-COUNTS-HOT-HAND | Game logs in repo; model swap | High that the methods exist (abstracts) |
| 4 | #104 | CBB-EVANMIYA-INJURY-ADJ-PREDICTIONS | Needs daily snapshots, forward only | High on what the page says |
| 5 | #106 | NHL-OT-HOME-CHOKE-3ON3 | Results+OT flags in repo | Medium on the paper's finding (abstract clear) |
| 6 | #109 | KALSHI-MAKER-LEG-ON-MIRROR-CONTRACTS | Read-only replay of archived books | High on the abstract |
| 7 | #103 | NBA-321-LOTTERY-TANK-INCENTIVE-SHIFT | Forward-only, small n | High on the rule facts (official release) |
| 8 | #112 | NBA-GARBAGE-TIME-PRODUCTION-SPLIT | PBP rebuild; few Kalshi listings | Medium on source existence |
| 9 | #110 | POLYMARKET-EXPERT-WALLET-CONSENSUS-SIGNAL | Needs Polymarket wallet build | High on abstract |
| 10 | #111 | KALSHI-COMBO-SETTLEMENT-SPEED | Ops log only | High on numbers (abstract). |

*Checked and skipped (already logged, refuted, or not testable):* Harrop (2025 UBC thesis, NBA recency bias, 2007-2023) - team streak/recency rules already refuted on Kalshi (PLAYBOOK C5.2). Cao (SSRN 7049119, retail-adjusted EV) - politics-only slopes; FLB already covered (#40, #83, #96). Valentin (SSRN 7234098) - stocks, not sports. Borghesi/Salaga/Mondello 2026 promotions and parlays (PMID 42832005) - abstract truncated, no testable claim. Moshrefi 2607.14430, Cardozo 2609.12878, Le 2602.19520, Shi & Zhai 2610.23517, Watts 2611.10152 copula, Goto 2604.17194, Dmochowski - already in repo. NCAA 2025-26/2026-27 men's basketball rule changes PDF (coach's challenge, continuous motion, throw-in spots) - no clear scoring-level effect. 2026 CFB rule changes (targeting carryover removed, replay play clock) - small. Calvo et al. 2608.09824 (Bayesian networks, one 2005-06 team) - not testable at scale. SSRN 7296521 - removed from SSRN.


## #103 NBA-321-LOTTERY-TANK-INCENTIVE-SHIFT (regime change, medium; NBA Kalshi ML/spreads/props for bottom teams and play-in bubble, Feb-Apr 2027) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: LIT-H14 tanking (generic) in literature/SYNTHESIS.md; REGIME_CHANGES RC6 (play-in tanking, old rule).

**Source (verified this pass).** NBA.com official release, May 28 2026, "NBA Board of Governors approves new Draft Lottery system to address tanking" (fetched this pass). The "3-2-1 Lottery" expands the lottery from 14 to 16 teams, effective with the 2027 Draft (so it governs the 2026-27 season). Non-playoff, non-play-in teams get three balls each, except the three worst records are "draft relegated" to two balls (pick floor No. 12). No. 9/10 play-in seeds get two balls; losers of the 7-vs-8 play-in games get one. League gets expanded discipline power over tanking. In effect for 2027-2029 drafts.

**Claim.** 2021-26 late-season pricing learned under the old 14/14/14% bottom-three odds (tank teams rest starters and lose late) may now be stale. Being bottom-three now costs a ball, and teams 4th-worst through ~11th seed are flat at three balls, so the tank payoff largely disappears. My inference (not stated by the NBA): an 11th seed (three balls) beats a 9/10 play-in seed (two balls) in the lottery, so bubble teams may have a reason to *miss* the play-in.

**Data needed.** NBA standings by date, game results, player minutes/DNP-rest tags 2021-22 to 2026-27; Kalshi KXNBAGAME/SPREAD and player-prop asks (repo snapshots); closing book lines.

**Test (OOS vs real Kalshi prices).** Prereg now, score forward only (2026-27 is the holdout; no in-sample data exists under the new rule). Define the cohorts each day after the All-Star break: (a) bottom-3 by record, (b) 4th-10th worst, (c) 9th-12th seed bubble. Compare cover rate, ML hit rate vs Kalshi ask+fee, and starter rest-DNP rates against the same cohorts in 2021-22 to 2025-26. Main test: did bottom-3 teams' ATS/ML residual vs market improve relative to the old-rule baseline? Second: do 11th-seed-race teams underperform the market in the last 10 games?

**Strongest counter.** Market makers read the same NBA.com release, so lines may already price "less tanking". Also, n is tiny (about 3-6 teams x 20 games) and front offices may still prefer to lose for development reasons; the league's new discipline power could matter more than the ball counts.

**Expected (guess).** Guess: bottom-3 teams play harder than the old baseline and the market lags early (late Feb-March). Effect size unknown.

**Priority.** Medium.
**Confidence.** High on the rule facts (official release); low on any price effect (untested, forward-only).
**Sources.** https://www.nba.com/news/nba-board-governors-approve-new-draft-lottery-system


## #104 CBB-EVANMIYA-INJURY-ADJ-PREDICTIONS (source + method, medium; CBB Kalshi spreads/totals/ML when rotation players are out) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: #100 KenPom no injury adjustment; #101 free sources.

**Source (verified this pass).** EvanMiya blog, "EvanMiya.com Game Predictions Strategy" (fetched this pass): predictions use team offense/defense ratings, home court, expected possessions, uncertainty, "and, for all games occurring in the near future, adjustments for current injured players." Game Predictions page is updated daily, typically before 7 AM EST with current Vegas lines, and refreshed during the day "based on significant injury report updates." Their 2020-21+ backtest had *no* injury adjustments. evanmiya.com/how-it-works (fetched) lists BPR player ratings, lineup ratings and an injury report in matchup previews. Free vs paid access for the predictions: unknown.

**Claim.** #100 found KenPom ignores injuries. EvanMiya publishes an injury-adjusted line each morning, so the gap (EvanMiya line minus a non-injury rating line, e.g. our ratings.csv or Torvik) is a ready-made, dated injury signal for CBB games. A repo search found zero EvanMiya files (ideas IDEAS.md notes 0 hits).

**Data needed.** Daily dated snapshot of EvanMiya game predictions (spread, total, win prob) before 7 AM ET plus a second snapshot after the afternoon refresh; Kalshi KXNCAAMBGAME/SPREAD/TOTAL asks at the same timestamps; finals.

**Test (OOS vs real Kalshi prices).** Start snapshots now (cost about 1-2 Firecrawl credits per page per day if the page renders; check access first). 2026-27 holdout only, so this is forward-only: after ~300 games, regress (Kalshi-implied margin minus final margin) on (EvanMiya injury-adjusted margin minus our no-injury margin). Grade model-vs-ask Brier/LL with game-clustered CIs, and ROI at ask+fee when |gap| >= 2 points.

**Strongest counter.** The market already reacts to the same injury news, often faster than a once-a-morning model; EvanMiya's own backtest never tested the injury piece; access may be paywalled or the Shiny/JS page may not scrape.

**Expected (guess).** Guess: small gain on games with a late-known absence of a top-2 BPR player; near zero otherwise.

**Priority.** Medium.
**Confidence.** High on what the page says; unknown on access; low-medium on edge.
**Sources.** https://blog.evanmiya.com/p/evanmiyacom-game-predictions-strategy ; https://evanmiya.com/how-it-works


## #105 TEAM-PLAY-UP-DOWN-COEFFICIENT (method, medium-high testability with repo data; CBB heavy-favorite alt spreads, NBA alt spreads) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: #97 WDNC; #96 FLB; #85 coach rotation; #37 alt-spread ladder.

**Source (verified this pass).** Same EvanMiya methodology post (fetched): since 2023-24 their model gives each team an "opponent competition adjustment" ("how well each team performs above or below expectation based on if they are playing a really good opponent or a really bad opponent ... 'playing up/down to competition'") and an "opponent tempo adjustment" (performance vs expected pace), plus recent form and a consistency/variance term. No effect sizes published in the text I read (backtest table is an image).

**Claim.** Teams differ in how their margin residual scales with opponent strength. Heavy favorites that "play down" are where WDNC (#97) and blowout alt-spread legs fail; teams that "play up" are live underdogs. The repo has no team-specific play-up/down slope (0 hits for the phrases).

**Data needed.** Our CBB and NBA game results and pregame ratings 2021-22+, closing spreads; Kalshi alt-spread ladders (KXNCAAMBSPREAD, KXNBASPREAD) and settlements.

**Test (OOS vs real Kalshi prices).** For each team-season, fit residual margin = a + b*(opponent rating - league mean) using only games before date t (shrink b toward 0 with a hierarchical prior). Fit years 2021-22 to 2025-26, hold out 2026-27. Test whether lagged b predicts cover/alt-ladder outcomes beyond the closing line: favorites with b in the bottom tercile (play down) vs top tercile, at spreads >= 10 (CBB) and >= 8 (NBA). Score vs Kalshi ask+fee; game-clustered bootstrap; Holm across the two sports.

**Strongest counter.** Playing down may be mostly noise or garbage-time bench minutes that the line already prices; b is estimated from few games against extreme opponents per season, so it may not be stable year to year (check split-half reliability first).

**Expected (guess).** Guess: weak but real in CBB buy games; near zero in NBA.

**Priority.** Medium-high (cheap, data in repo).
**Confidence.** Medium that the variable exists in a published model (verified); low-medium on edge.
**Sources.** https://blog.evanmiya.com/p/evanmiyacom-game-predictions-strategy


## #106 NHL-OT-HOME-CHOKE-3ON3 (historical, low-medium; NHL Kalshi moneylines in evenly matched games) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: #55 NHL loser-point late passivity (different: tied-late behavior, not OT home edge).

**Source (verified this pass).** Hoffmann, McEwan, Baumeister, Barnes & Guerrero (2021), "Home Team (Dis)Advantage Patterns in the National Hockey League: Changes Through Increased Emphasis on Individual Performance With the 3-on-3 Overtime Rule," Perceptual and Motor Skills, doi 10.1177/0031512520966138, PMID 33086910 (PubMed abstract fetched). 2015-16 to 2018-19, N=5,002 games: "Evenly matched home teams were 1.66 times more likely to win than inferior home teams when games concluded in regulation versus overtime. Superior home teams were 4.24 times more likely ... in regulation rather than overtime ... more difficult for superior and evenly matched home teams to win in overtime than during regulation." Unlike the 4-on-4 era, no extra shootout disadvantage.

**Claim.** Home ice helps in regulation but not in 3-on-3 OT. A Kalshi NHL game-winner price that applies a full-game home edge to the OT share (about a quarter of games reach OT) slightly overprices home teams in close matchups. Need to confirm KXNHLGAME includes OT/shootout (team-total and total series do, per repo market JSON).

**Data needed.** NHL results with OT/SO flags 2021-22+, pregame ML; Kalshi KXNHLGAME asks/settlements; our P(OT) model.

**Test (OOS vs real Kalshi prices).** Fit 2021-22 to 2025-26, hold out 2026-27. Estimate home win rate in OT/SO vs regulation-decided games, by home-favorite bucket. Then build P(home) = P(reg)*P(home|reg) + P(OT)*P(home|OT) with OT home edge set to the estimate, and compare Brier/LL vs Kalshi ask on games with |p-0.5| < 0.1. Kill if OT home edge is not below regulation home edge in 2021-26.

**Strongest counter.** Markets may already price OT as near coin-flip; the effect is in odds ratios across team-quality groups, not a raw home OT win rate; 2015-19 sample predates rule tweaks; small effect after fees.

**Expected (guess).** Guess: 1-2 pp on home-ML fair value in close games; probably below Kalshi fees alone, useful as a model correction.

**Priority.** Low-medium.
**Confidence.** Medium on the paper's finding (abstract clear); low on Kalshi edge.
**Sources.** https://pubmed.ncbi.nlm.nih.gov/33086910/


## #107 NBA-DEFENDER-MATCHUP-PAIR-PROPS (source + method, medium; NBA player PTS/3PM/AST props) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: #03 opp center vacated; #50 role-similar vacancy; #81 lineup RAPM.

**Source (verified this pass).** hoopR reference page for load_nba_stats_game_matchups (fetched this pass): loads the nba_stats_game_matchups release built from stats.nba.com boxscorematchupsv3, "one row per (offensive player, defensive player) pair per game, with matchup time, partial possessions, switches and the points, assists, turnovers, blocks and shooting the defender allowed." Coverage starts 2017-18. Free GitHub release (sportsdataverse-data, tag nba_stats_game_matchups). nba_api documents the same endpoint (BoxScoreMatchupsV3); nba_api issue #451 reports some games differ from nba.com's matchup box scores.

**Claim.** Blaine wants player-matchup coefficients. We use team-level opponent defense; the pair-level file lets us build each scorer's expected primary defenders (from that defender's recent share of partial possessions on similar-position players) and a matchup-weighted defender quality. Repo has no boxscorematchups data (0 hits).

**Data needed.** Release files 2021-22 to 2026-27; our prop model features; Kalshi player-prop ladders and settlements; injury reports (defender out changes the expected matchup).

**Test (OOS vs real Kalshi prices).** Build a pregame feature: expected-defender quality = sum over likely defenders (weights = lagged partial-possession shares vs the player's archetype) of defender points-allowed-per-partial-possession, shrunk. Fit 2021-22 to 2025-26, hold out 2026-27. Add as a coefficient in the prop model; score model-vs-Kalshi-ask Brier/LL by stat; special case: when the opponent's usual primary defender is ruled out late.

**Strongest counter.** Matchup assignments are endogenous (coaches switch, scheme), points allowed per matchup is noisy and partly the shooter's luck, and books already shade for elite wing defenders; data quality issue #451.

**Expected (guess).** Guess: small gain for wing scorers' PTS/3PM; bigger only in late defender-out cases.

**Priority.** Medium.
**Confidence.** High on data existence/schema; low-medium on edge.
**Sources.** https://hoopr.sportsdataverse.org/reference/load_nba_stats_game_matchups.md ; https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/nba_stats_game_matchups ; https://github.com/swar/nba_api/issues/451


## #108 NBA-SELF-EXCITING-COUNTS-HOT-HAND (method, medium; NBA player FGM/PTS/3PM props and team totals) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: PLAYBOOK C5.2 (refuted streak rules); nba_factors S15/S16; #84 3PM shot-quality shrink.

**Source (verified this pass).** Briz-Redon, A. (2023), "A doubly self-exciting Poisson model for describing scoring levels in NBA basketball," arXiv 2304.01538 (abstract fetched via Firecrawl paper tool): Poisson time-series (INGARCH(1,1)) models for field goals made by a team or player at the game (within-season) level, to handle temporal autocorrelation; 2018-19 teams/players. Supporting nuance: Pelechrinis & Winston (2022), "The hot hand in the wild," PLOS ONE, doi 10.1371/journal.pone.0261890: individual players "exhibit the hot hand in varying degrees" but "the average player exhibits shooting regression" after consecutive makes.

**Claim.** Blaine wants hot streaks as explicit coefficients. Instead of a global fade/back rule (refuted: PLAYBOOK C5.2 streaks, nba_factors S15/S16 3P luck), fit a per-player INGARCH feedback term: lambda_t = w + a*y_(t-1) + b*lambda_(t-1). Players with a significantly positive a get form persistence; players with a near 0 or negative get shrunk to their mean. No INGARCH/self-exciting count model in the repo (0 hits for the paper).

**Data needed.** Player game logs 2021-22+ (FGM, 3PM, PTS, minutes), minutes projections; Kalshi prop ladders.

**Test (OOS vs real Kalshi prices).** Fit 2021-22 to 2025-26 per player with hierarchical shrinkage on a; hold out 2026-27. Compare against our current static NB / EWMA mean on log loss of P(stat >= ladder rung), per-minute version to avoid minutes confounding. Then grade only props where the INGARCH and static means disagree by >= 1 unit vs Kalshi ask+fee. Kill if the pooled a is not > 0 after minutes control or if heterogeneous a does not beat a single shared decay.

**Strongest counter.** Most game-to-game autocorrelation is minutes/role, already in lines; Pelechrinis-Winston is within-game shot data, not across games; earlier repo streak tests were negative, so prior is low.

**Expected (guess).** Guess: tiny gain from a few genuinely streaky role players; mainly better calibrated tails for ladder legs.

**Priority.** Medium.
**Confidence.** High that the methods exist (abstracts); low on edge.
**Sources.** https://arxiv.org/abs/2304.01538 ; https://doi.org/10.1371/journal.pone.0261890


## #109 KALSHI-MAKER-LEG-ON-MIRROR-CONTRACTS (microstructure, medium; any Kalshi two-team game market and combo legs) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: nba_maker lane; #29 OFI entry timing; #71 structural vol entry timing.

**Source (verified this pass).** Gortan, M. & Ranaldo, A. (Aug 7 2026), "Taker vs. Maker Arbitrage," SSRN 7269858 (abstract page fetched). Over eight million arbitrage transactions on "a leading prediction market" (not named in the abstract): more than half of arbitrage bundles are maker arbitrage (rest one leg, take the other), done by more sophisticated traders with limited execution risk; after a taker fee was introduced, the price gap needed for profitable taker arbitrage rose much more than for maker arbitrage (the fee burdened taker arbitrage more than twice as heavily).

**Claim.** On Kalshi, the same exposure often exists two ways (YES Team A vs NO Team B in the two team tickers of one game; or a rung's YES vs the complementary rung's NO). Taking both sides costs two taker fees; resting the cheaper route and taking the other is the low-cost way to get the same payoff. For us: before any taker entry, check the mirror route, and consider resting a limit on it.

**Data needed.** Repo Kalshi orderbook snapshots (read-only exports, never the live data/snapshots.db) for KXNBAGAME/KXNHLGAME/KXNCAAMBGAME pairs; Kalshi fee schedule; our fills log.

**Test (OOS vs real Kalshi prices).** Read-only replay on archived snapshots: for each game pair, compute cost of exposure via route 1 (YES A ask) vs route 2 (1 - NO B equivalent) after fees, and how often a resting bid on the cheaper route would have filled before tip (proxy: later trades through that price). Report median savings in cents per contract and fill probability. 2025-26 snapshots for fitting the fill model, 2026-27 forward. Kill if savings < 0.5 cent median or fills < 30%.

**Strongest counter.** The paper's venue is unnamed (may be Polymarket, which has a different fee model); Kalshi's matching may already net mirror orders; resting orders carry adverse selection (#44, Johnson 2026 on adverse selection already in papers_library).

**Expected (guess).** Guess: savings of a cent or two per contract on some legs; no standalone edge, but compounding on volume.

**Priority.** Medium.
**Confidence.** High on the abstract; unknown that it carries over to Kalshi.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7269858


## #110 POLYMARKET-EXPERT-WALLET-CONSENSUS-SIGNAL (odd data source, low-medium; Kalshi sports legs that also list on Polymarket) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: #44 whale flow not informed; cross-venue entries.

**Source (verified this pass).** Lei, S. & Huang, Q. (Sep 19 2026), "Semantic Expert Following in Prediction Markets: Consensus, Exposure, and Execution Capacity on Polymarket," SSRN 7420398 (abstract fetched). Uses public wallet histories; text-embeds market questions and weights each wallet by its record on similar settled markets; requires several distinct addresses and volume/price/horizon conditions; no model trained on outcomes. On 41,891 markets / 183.74M trades, a delayed, quantity-unconstrained price replay returned 257.25% (13.64% max daily drawdown). No sports-only breakdown in the abstract.

**Claim.** Kalshi hides identities, but Polymarket wallets are public and many NBA/NFL/CBB games list on both. A consensus of wallets with good records on similar sports markets could be an outside signal for Kalshi prices before they move.

**Data needed.** Polymarket public trade/wallet data (free API or the Polymarket-v1 database, arXiv 2606.04217, already noted in repo raw lit); matching Kalshi snapshots; outcomes.

**Test (OOS vs real Kalshi prices).** Build sports-only wallet skill scores on 2024-25 to 2025-26 settled Polymarket sports markets; signal = net expert-weighted flow in the 6h before tip. Hold out 2026-27. Test (a) does the signal predict outcome beyond the Kalshi mid at signal time, and (b) does Kalshi's price move toward it (lead-lag). ROI at Kalshi ask+fee.

**Strongest counter.** Replay was delayed but quantity-unconstrained (ignores capacity); returns likely concentrated outside sports (#44 found whale flow on Kalshi not informed); Polymarket sports FLB was absent per Cardozo & Rivero-Wildemauwe (2026), suggesting sports is the efficient category.

**Expected (guess).** Guess: weak signal in thin markets (CBB, props), nothing in NBA/NFL sides.

**Priority.** Low-medium.
**Confidence.** High on abstract; low on transfer to sports/Kalshi.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7420398


## #111 KALSHI-COMBO-SETTLEMENT-SPEED (microstructure, low; bankroll turnover for combos vs singles) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: #61 near-certain leg settlement wedge (pricing, not timing); #89 combo no-exit.

**Source (verified this pass).** Nechepurenko, M. (2026), "Outcome Determination and Settlement Finality on Kalshi: Public State Paths, Prospective Measurement, and Empirical Identification," arXiv 2610.00165 (abstract fetched). Seven-day enrollment: 7,611,594 MVE (combo) tickers created; exact determination-to-endpoint pairs show mean durations of 9.676 s for MVE vs 322.50 s for ordinary tickers (max 15 s vs 7,133 s). Descriptive, not causal.

**Claim.** Combo payouts finalize within seconds of determination, while ordinary single markets can take minutes to about two hours. For a bankroll that recycles winnings into later same-night games (Nov 25 early-entry order), late-settling singles can tie up cash for the next wave.

**Data needed.** Our fills/settlement log (placement, game end, cash available timestamps).

**Test (OOS vs real Kalshi prices).** From our own logs 2026-27 forward: measure game-end to cash-available lag by product (single vs combo, by series). If singles often settle after the next listing/entry window, model the cost of missed entries. No price test; this is an ops fact.

**Strongest counter.** Mean seconds hide the long tail that matters; settlement timers vary by series (repo JSON shows settlement_timer_seconds 45 vs 180); one-week sample.

**Expected (guess).** Guess: matters only on dense nights; no edge, small ops gain.

**Priority.** Low.
**Confidence.** High on numbers (abstract).
**Sources.** https://arxiv.org/abs/2610.00165


## #112 NBA-GARBAGE-TIME-PRODUCTION-SPLIT (source + method, low-medium; NBA bench/role player props in expected blowouts) — 2026-11-30
Logged Nov 30 2026 ~9:55 PM PT. Dup check: no prior entry for this source/idea. Related: #85 coach rotation signature; #38 20-pt favorites.

**Source (verified this pass).** HoopsMatic garbage-time leaderboards (fetched this pass): players ranked by production "accrued once the game was already decided," seasons 2017-18 through 2025-26 plus career, for PTS/REB/AST/STL/BLK, with "Biggest Droppers" and "Stars in Garbage Time" pages; 2025-26 REB page lists Ariel Hukporti first at 1.35 garbage rebounds per game (77 total, min 30 games). Methodology for "decided" is not shown on the page I read: unknown.

**Claim.** Some deep-bench players get a large share of their counting stats in garbage time. When the spread is large, their over rungs should be priced off the blowout probability, and starters' unders more likely (#85 covers coach rotation minutes; this adds a per-player garbage-production rate).

**Data needed.** HoopsMatic leaderboards (or rebuild from PBP: score margin/time thresholds) 2021-22+; closing spreads; Kalshi bench-player prop ladders.

**Test (OOS vs real Kalshi prices).** Rebuild garbage-time share from PBP ourselves (do not rely on an unknown definition). Feature: P(blowout | spread) x player garbage rate. Fit 2021-22 to 2025-26, hold out 2026-27. Score ladder-rung Brier/LL vs Kalshi ask on players with garbage share >= 25%.

**Strongest counter.** Kalshi rarely lists deep-bench props; books may already price blowout risk via spread; small samples per player.

**Expected (guess).** Guess: useful mostly for combo-leg screening (avoid starter overs in 15+ point spreads).

**Priority.** Low-medium.
**Confidence.** Medium on source existence; unknown method; low on edge.
**Sources.** https://hoopsmatic.com/garbage-time/leaderboards/garbage-reb-2025-26.html


### #97 KALSHI-COMBO-LEG-POPULARITY-QUOTE-EDGE (medium) — 2026-11-30
**Source (verified, arXiv abstract).** Nechepurenko, M. (2026). "On-Demand Combinatorial Event Markets on Kalshi: Instantiation, Concentration, and Effective Market Breadth." arXiv 2609.17610. Abstract: "Kalshi's multivariate-event architecture produces market objects on demand from exact selected legs." Over a seven-day window: "7,611,594 unique REST MVE market tickers ... 83,701 selected-leg primitives, and 66,344,938 selected-leg occurrences. The largest collection accounts for 7,217,085 objects (94.82 percent) ... the effective primitive count is approximately 720." Also: "2,692,787 objects (35.38 percent) have positive cumulative volume or open interest." And: "REST and WebSocket are distinct observation surfaces."
**Claim (my hypothesis, not the paper's).** Combo flow is concentrated on a small set of popular legs (about 720 effective primitives), so market makers quoting RFQs probably see the most flow, and price most tightly, on popular legs. Combos built from rare legs, or adding a rare leg, may get quotes further from fair, in either direction. That could explain part of the observed safe-leg requote jump (Boise St ML raised a 47-leg quote far more than its 1.07x), and would tell us which extra legs to try first.
**Data.** research/bankroll_scaling/safe_leg_requote_log.jsonl (base vs variant quotes and model fair); leg-popularity counts from Kalshi's public MVE market listings (REST market list for the combo collections, counting how often each selected leg appears), collected read-only; our model leg probabilities.
**Test.** For each quote, quote edge = log(quoted payout / model-fair payout). Regress the variant-minus-base change in quote edge on the added leg's popularity rank (and on the base combo's mean leg popularity), controlling for leg count, model leg probability, sport and minutes to start. Also check whether REST-only and WebSocket-only tickers differ. Discovery on logs to date; hold out quotes from a later date block (the log only starts Nov 28 2026, so this is a forward test).
**Expected effect.** Unknown sign (my guess: rare-leg additions move quotes more). Research only: don't change live combo construction off this.
**Related.** Blaine's Nov 28 safe-leg requote order; same-game dependence/joint-simulation orders.
**Sources.** https://arxiv.org/abs/2609.17610

*Checked and skipped this pass:* arXiv 2611.39689 (NBA Last Two Minute missed fouls, 2015-16 only, no betting angle). PMC10800907 (NHL blowout carryover, null on 285 games 2005-19; consistent with no-hot-hand priors).


## #113 SELECTION-AWARE-LEG-RECALIBRATION (method, medium-high; every combo leg that passes our filters) — 2026-12-01
**Source (verified, arXiv abstract via Firecrawl research).** Somani, Ragesh, Joshi, Singh (2026). "Lost in the Funnel: Selection-Induced Miscalibration in Ranking and Decision Systems." arXiv 2611.22595. Abstract: scores "calibrated at the model boundary are used as calibrated probabilities throughout the funnel"; they trace decision-time degradation "to selection rather than model error" and propose "Funnel-Aware Recalibration (FAR): post-hoc, selection-policy-aware recalibration at the boundary where scores drive decisions." In a live A/B test "FAR cuts decision-time expected calibration error (ECE) by 60-80%" (ad/ranking setting, not betting).
Companion method: Shahroudi & Kull (2026). "Post-Hoc Tail Calibration of Probabilistic Predictions Above an Operational Threshold." arXiv 2611.38213. Abstract: it "separately recalibrates threshold exceedance probabilities and excess-PIT values" for a threshold known in advance (fits our fixed prop/ladder lines).
**Why not a repeat.** Library already warns about adverse selection / winner's curse in general (MODELING_METHODS.md, STRATEGY_AND_MATH.md) and #895-area notes on thin NBA tails. Nothing logged recalibrates on the *selected* set itself, conditioned on our actual scanner/combo selection rule.
**Claim (my hypothesis).** Our leg probabilities are calibrated on all candidate legs, but combos only use legs that pass the scanner (high model p, positive model-minus-price edge). Selection on edge makes those legs overconfident, and with 10-90 legs the error compounds into big combo overpricing. A recalibrator fit only on legs that would have passed the selection rule (replayed historically) should cut selected-leg ECE and log loss versus the global calibrator.
**Data.** Historical model predictions + Kalshi/book prices + outcomes 2021+ (current season held out); the current scanner selection rule replayed on that history; settled legs from LEDGER.md and data/real_kalshi_combos.jsonl for a forward check.
**Test.** (1) Replay selection on 2021-2024; compare ECE/log loss of selected legs under the global calibrator vs a calibrator fit only on selected legs (Platt/isotonic on logit p plus model-minus-market edge as a feature). (2) For ladder legs, try PostTail-style threshold-specific recalibration at the exact line. (3) Score on the held-out season: selected-leg ECE, combo hit rate predicted vs realized, and CLV-free ROI at actual Kalshi prices.
**Expected effect.** Guess: selected legs run a few points overconfident, so combo hit chances are overstated; fix shrinks combo EV estimates and changes which legs make the cut. Research only, don't change live construction off this note.
**Sources.** https://arxiv.org/abs/2611.22595 , https://arxiv.org/abs/2611.38213

*Checked and skipped this pass:* arXiv 2608.00666 (Polymarket neg-risk executable arbitrage; ladder-consistency idea already SCH-P05), 2604.24723 and 2603.24064 (simultaneous/multivariate Kelly; already in PARLAY_MATH_DEEP), PMC12962687 (NFL temperature, already #52), 1606.02825 (Kroer 2016 arbitrage-free combinatorial market making; market-maker side, no direct test). Slate news: Wizards fired Brian Keefe, LaMelo Ball out Tue vs Blazers (both already logged); coach-firing hypothesis exists.



## #114 NFL-RETURN-FROM-INJURY-PROP-UNDERS (props, medium; NFL skill players back from time-loss injury, NBA/NHL analog later) — 2026-12-01
**Source (verified, PMC abstract via Firecrawl research).** Angileri et al. (2025). "The Use of Fantasy Points to Evaluate Return-to-Play Performance After Time-Loss Injuries in the National Football League." Cureus, PMC12804431. Abstract: offensive skill-position injuries 2017-2022 with at least one missed game; "Reported injuries resulted in a change of -0.50 (CI: -0.67, -0.33) PPG. Quarterbacks (QBs) had the greatest decrease in PPG at -1.95 PPG"; "No association between the number of games missed and difference in PPG was found"; "injury after a bye week lead to increased loss of -1.22 PPG". Note: their measure is injury season vs following season, not the first games back.
Supporting review: Gadbois, Cohn, Vaidya (2025), PMC12498200: fantasy metrics and WAR "consistently reflected post-injury performance declines in 14 of 15 cohorts" across NFL, NBA, NHL and MLB (6 studies, 785 athletes).
**Why not a repeat.** Repo has only "first game back" after a road trip (quirky Q5) and off-court leave (LIT-H16). Nothing on props for players coming back from injury.
**Claim (my hypothesis).** In the first 1-3 games after a time-loss injury, NFL skill players fall short of their pre-injury prop baseline (yards, receptions, attempts) because of snap limits and lingering effects. Books and Kalshi prop lines anchor on season-to-date averages, so unders on these players are underpriced. Biggest for QBs and for injuries with longer absences or a bye-week return (the paper links injury after a bye week to a bigger PPG drop).
**Data.** nflverse weekly player stats and injury reports/game status 2021+ (current season held out); snap counts; historical prop lines where we have them (Odds API archive or our Kalshi prop records); otherwise a pre-injury rolling average as the proxy line.
**Test.** Flag player-games 1-3 after at least one missed game for injury. Residual = actual minus pre-injury rolling mean (and minus closing prop line where available). Compare to matched non-returning player-games with the same position, team implied total and spread. Report under hit rate vs line and ROI at the posted price, split by position, games missed, bye-week return. Also add a "games since return" feature to the prop model and check held-out log loss.
**Expected effect.** Guess: small negative residual in game 1 back, fading by game 3. Fantasy-point studies are season-level, so the in-season size is unknown. Research only.
**Sources.** https://pmc.ncbi.nlm.nih.gov/articles/PMC12804431/ , https://pmc.ncbi.nlm.nih.gov/articles/PMC12498200/

*Checked and skipped this pass (Dec 1 ~1:25 AM PT):* 2412.14427 (Elo intransitivity, little betting use), PMC6006545 (late-game free throws, already in literature raw pages), 2608.07168 (EPL bivariate Poisson), 1903.10889 (hockey scoring time, 2019).



## #115 NFL-GAME-DAY-AIR-QUALITY-QB-ERRORS (quirky factor, low; NFL QB INT/passing props and totals, mostly West Coast smoke weeks)
**Source (verified, PMC abstract via Firecrawl research).** Heintz, Scott, Simms, Foreman (2022). "Air Quality Is Predictive of Mistakes in Professional Baseball and American Football." IJERPH, PMC9819793. Abstract: regression of "the median air quality index (AQI) of counties with MLB and NFL teams on errors, interceptions, and overall quarterback performance"; "AQI was a significant positive predictor of errors and interceptions" and "quarterback performance was significantly reduced for quarterbacks from teams in counties with worse air quality."
**Why not a repeat.** No air-quality / AQI / smoke factor anywhere in research/ (grep checked). Caveat: the paper uses county medians (team-level), which are confounded with team quality; it says nothing about game-day AQI or betting lines.
**Claim (my hypothesis).** Game-day AQI at outdoor NFL/CFB venues (wildfire smoke days especially) raises QB interceptions and lowers passing efficiency beyond what lines price, favoring INT overs, passing-yard unders and slightly lower totals.
**Data.** EPA AirNow/AQS daily AQI by county or nearest monitor (free) matched to outdoor venue and kickoff date, 2021+ (current season held out); nflverse play-by-play (INT, EPA/dropback); closing totals and QB prop lines where we have them.
**Test.** Within-team design: QB INT rate and EPA/dropback on game days with AQI > 100 vs same QB's other games, controlling for opponent defense, wind, temperature, dome. Then totals residual (score minus closing total) by AQI bucket. Expect very few high-AQI games; report power honestly.
**Expected effect.** Guess: small and underpowered outside smoke weeks; mostly a flag for rare events (also a cheap MLB feature next season). Research only.
**Sources.** https://pmc.ncbi.nlm.nih.gov/articles/PMC9819793/

*Checked and skipped (Dec 1 ~2:00 AM PT):* arXiv 2611.10152 (Watts per-player Gaussian copula, already #20); 2609.06739 (Dmochowski profit-bias identity, MLB 1,139 games, finds public leans favorites but no book shading; consistent with our "public % only as model input" rule, no new test); 2511.07703 (skill-adjusted NHL xG, 2025); 2607.17991 / 2510.15205 (prediction-market market-making theory, maker side).



## #116 NBA-VACATED-MINUTES-ROLE-SIMILARITY-PRIOR (method tweak, low; NBA props when a rotation player is ruled out)
**Source (verified, arXiv abstract via Firecrawl research).** Guan & Zhou (2026). "Who Fills the Gap? Role Similarity and Teammates' Minutes When NBA Players Are Ruled Out." arXiv 2611.34688. Abstract: "2,441 team-games from 2023-24 to 2025-26" using "injury reports stamped at least six hours before tip-off"; "one within-case standard deviation more similarity in role profile (three-point attempts, assists and rebounds per minute) goes with about 0.63 more minutes"; but "The association is small and yielded no statistically detectable reduction in the error of the retrospective minute forecasts we tested."
**Why not a repeat.** research/VACATED_USAGE_RESULTS.md shrinks toward *position-overlap* workload priors and treats box-score absences as known pregame (its stated PROXY ASSUMPTION). Neither role-profile similarity nor timestamped-report outs is used there.
**Claim (my hypothesis).** Swapping position overlap for role-profile similarity (3PA/AST/REB per minute) in the EB prior, and restricting training to outs listed on official reports at least 6 hours pre-tip, gives a slightly better minutes/PRA forecast for the beneficiaries of a scratch. The paper itself found no forecast gain, so expect a null.
**Data.** Existing vacated-usage pipeline inputs; official NBA injury report PDFs/timestamps 2023-24+ (current season held out).
**Test.** Same expanding folds as VACATED_USAGE_RESULTS; compare minutes MAE and PRA log loss for teammates of ruled-out players: position-overlap prior vs role-similarity prior vs both; and box-score-absence vs report-timestamped-absence training.
**Expected effect.** Guess: near zero; worth it mainly as a cheap check and for the cleaner absence labels. Research only.
**Sources.** https://arxiv.org/abs/2611.34688

*Checked and skipped (Dec 1 ~2:30 AM PT):* PMC8378689 (NHL penalty home advantage gone without fans, 2021; crowd-era result, nothing new to test with fans back), 2604.01491 (opponent-adjusted NFL pass protection; tracking data we lack), altitude/DST circadian reviews (physiology only), 2603.20097 / 2602.02487 (draft-lottery design, no betting test).



## #117 CFB-TEAM-TOTAL-CENSORING-BIAS (historical SSRN, medium-high; CFB team totals, timely for conference championships Dec 5-6 and bowls)
**Source (verified, ResearchGate abstract page scraped with Firecrawl).** Arscott, R. (2022). "Market efficiency and censoring bias in college football gambling." SSRN, doi 10.2139/ssrn.4197428. Abstract: "The team totals and point spread betting lines jointly predict team scores in college football games. The gambling market's score predictions are shown to be biased due to censoring at zero points. This presents arbitrage opportunities for gamblers who place wagers on the team totals line in cases for which expected bias is high. A naive betting strategy that exploits this bias using only information contained within the two betting lines themselves yields a win percentage of over 55% over the past two decades." Full text not available on that page, so the exact rule and the direction of the bet are not verified.
**Why not a repeat.** No hit for Arscott, 4197428 or a censoring idea in scout/library/conclusions (grep checked).
**Claim (my hypothesis, rule reconstructed, not the paper's verified rule).** Team scores can't go below 0, so when the spread is large relative to the total the implied low score of the underdog, (total - spread)/2, sits near the floor. Lines that treat scores as roughly symmetric then misprice the underdog's team total (and the favourite's, by consistency). The gap between the posted team total and the censored-model expectation should predict team-total results. I can't tell the sign from the abstract; let the data set it.
**Data.** research/historical_trends/data/games_cfb.parquet and espn_cfb.csv (scores, spreads, totals); historical CFB team-total lines if we have them (else proxy with implied team totals from spread and total); Kalshi CFB team-total ladders for the forward check. 2021+ with the current season held out (and longer history to replicate the paper's "two decades" if available).
**Test.** Fit a censored (Tobit-style or zero-floored count) model of each team's score from spread and total alone. Bias = censored-model mean minus naive implied team total (and versus the posted team total). Bucket by bias; report over/under hit rate and ROI at -110 (or Kalshi prices), with a pre-registered threshold picked on 2021-2024 and applied to the held-out season. Check whether the effect concentrates in big-spread games (FCS opponents, blowouts).
**Expected effect.** Guess: real but limited to games with big spreads and low totals. The paper's ">55%" is on its own sample and rule, not ours. Research only.
**Sources.** https://www.researchgate.net/publication/363410937_Market_efficiency_and_censoring_bias_in_college_football_gambling , https://doi.org/10.2139/ssrn.4197428

*Checked and skipped (Dec 1 ~3:00 AM PT):* PMC9622780 (NBA DNP-Rest and postseason, null, playoffs only); pmid 33086910 (NHL 3-on-3 OT home edge, already #106); pmid 30427702 (Overreaction in Football Wagers, abstract not retrieved, recency/overreaction rules already refuted per earlier notes); PMC9553133 (handball 7v6, not NHL).



## #118 CBB-NEUTRAL-SITE-RELATIVE-HOME-DISTANCE (historical journal, medium; CBB neutral-site games: December events, conference tournaments, March)
**Source (verified, ResearchGate abstract page scraped with Firecrawl).** Carter, K.E. (2015/2017). "Relative Home-Court Advantage: The Impact of Travel on Team Production When One Team is Closer than its Opponent to a Neutral Game Site." Managerial and Decision Economics 38(1), doi 10.1002/mde.2742. Abstract: NCAA men's tournament data; "the closer team, or relative home team, has a relative home-court advantage that helps it to out-produce its opponent. When the relative home team travels a much shorter distance than its opponent to a neutral site, binary logistic and ordinary least squares regressions indicate a positive relationship between relative home-court advantage and, respectfully, winning and margin of victory." No betting-line test in the abstract; full text not available.
**Why not a repeat.** Repo has CBB03 March neutral unders (decayed) and NFL London unders, but nothing on travel-distance differential to a neutral site (grep for proximity/distance-to-site/pseudo-home found only NBA bench-side items).
**Claim (my hypothesis).** At neutral sites, closing spreads only partly price the distance gap (and the crowd it brings). The team much closer to the venue covers more than 50% once the gap is large.
**Data.** research/historical_trends/data/games_cbb.parquet (neutral flag, scores, closing spreads/totals), 2021+ with the current season held out; venue city and team campus coordinates (free geocoding of arena/campus lists), haversine distance; KenPom-style ratings already in the model.
**Test.** Neutral-site games only. Feature = log(distance of farther team / distance of closer team), plus absolute distance of the closer team (< ~150 miles as a pseudo-home flag). (1) ATS cover rate of the closer team by distance-ratio bucket. (2) Add the feature to our CBB margin model and compare held-out log loss/MAE on spreads. Pre-register buckets on 2021-2024; check the held-out season.
**Expected effect.** Guess: a point or so of margin when one team is near-home, mostly already in the close; any residual likely in early-season MTEs and conference tournaments held in one team's city. Research only.
**Sources.** https://www.researchgate.net/publication/277604086_Relative_Home-Court_Advantage_The_Impact_of_Travel_on_Team_Production_When_One_Team_is_Closer_than_its_Opponent_to_a_Neutral_Game_Site , https://doi.org/10.1002/mde.2742

*Checked and skipped (Dec 1 ~3:55 AM PT):* arXiv 2605.17845 (NBA Ref Impact Metric, 2021-25; authors call results "observational screening signals", no betting test); PMC10929675 (stochastic NFL point-spread model, 2022, general method); pmid 9381059 (1997 NFL circadian, West Coast night games already in FACTORS_NFL/catalog); 2104.14012 / 2607.01722 (Kalman/Glicko ratings, soccer, rating methods already covered by SCH-P13); Subperfect Game / L2M referee papers (referee items already logged).


## #119 CFB-BOWL-NEGATIVE-MOMENTUM (literature 2020, medium; CFB spreads, bowls) — 2026-12-01
**Source (verified ResearchGate abstract via Firecrawl).** "The Predictive Power of College Football Spreads: Regular Season Versus Bowl Games," Journal of Sports Economics 22(3):251-273 (Nov 2020), DOI 10.1177/1527002520975837. ResearchGate lists Justin Cox, Adam L. Schwartz, Mark W. Nichols (full author list not checked). Abstract: "the betting line spread is more accurate as a predictor of the eventual winner for college football games during the regular season than for the bowl games... we do find several inefficiencies in the betting market for regular and bowl games within transaction costs. Specifically, we find the betting market to be an inefficient processor of momentum effects, particularly negative momentum."
**Claim.** CFB lines overreact to recent form, especially recent losses. Teams coming off a loss, or a late-season skid into a bowl, get lines that are too short and cover more than the line implies. Bowl gaps (3-5 weeks off) may make it worse. The abstract does not give effect sizes or the exact momentum definition, so the direction is from the abstract and the rest is a guess.
**Data needed.** CFB closing spreads/results 2021+ (games_cfb.parquet), each team's last-1/last-3 SU and ATS results, bowl flag, days of rest.
**Test.** Hold out the current season. Regress ATS margin on prior-game loss, last-3 SU and ATS record, and an ATS streak of 2 or more losses, with bowl interaction terms. Control for |spread| and conference. Use game-clustered bootstrap. Then check whether adding a negative-momentum term to our margin model improves out-of-sample CLV and ATS accuracy. Bowls give only about 40 games a year, so pool regular season and bowls with an interaction.
**Expected effect.** Small positive ATS edge for teams coming off losses (a guess: 1-3 points of cover margin). It may be larger in bowls.
**Priority.** Medium. It is timely because conference title week and bowls (mid-Dec to Jan) are next. It builds on #91, the same research group's bowl-accuracy result.
**Checked and skipped.** NFL intra-week bookie lines (Int'l Rev. Econ & Fin., S0927539813000509: "pricing inefficiencies relating to sentiment"; illegal NYC line data we can't get, and it overlaps existing public-sentiment work). CFB team travel, kickoff/clock rule change, and NBA two-for-one (2412.08840, in-game only) were not pursued this pass.


## #120 NBA-TEAMMATE-ROLE-SHOT-MIX-PROPS (method, medium-low; NBA 3PM/points/rebound props when a creator, playmaker or rim big is out) — 2026-12-01
**Source (verified, arXiv full text via Firecrawl research).** Yu, Zhang, Crandall, Hu (2026). "Shooting for Fit: Risk-Averse Stochastic Roster Construction from Bayesian Shot-Pattern Models." arXiv 2611.33820 (Nov 25 2026), https://arxiv.org/abs/2611.33820 . Quoted: "When a primary creator joins a lineup in place of an average teammate, a player's above-the-break pull-ups fall by almost a third, because the new creator takes those shots himself. When a playmaker joins, the player's cuts to the rim rise by a quarter... A rim big shifts the player's shot distribution away from the basket, reducing cuts and post-ups while increasing drives and pull-ups." Also: "for corner spot-ups, the spacing roles (spot-up connector, two-way forward, shooter) cut a player's corner threes and the other four raise them." Out-of-sample (fit on season t, scored on t+1, eight season pairs): "Knowing a player's teammates improves the forecast of his shots substantially, in every season, and teammates' roles bring by far the largest gain." Paper is about roster construction, not betting.
**Why not a repeat.** #116 (2611.34688) and research/VACATED_USAGE_RESULTS.md redistribute *minutes/usage* totals by position or role similarity. Nothing in the repo models the *shot-type mix* (pull-up 3 vs corner 3 vs rim) shifting with which teammate role is absent. 2611.33820 was not in the repo.
**Claim (my hypothesis).** When a primary creator is ruled out, the remaining secondary creators' pull-up 3PA (and 3PM) rise more than a flat usage bump implies; when a playmaker is out, cutters/bigs lose rim attempts (points/FG unders); when a rim big is out, teammates' rim attempts rise and 3PA falls slightly. Prop lines adjust volume roughly by usage but may miss the 3PA-vs-2PA mix, so 3PM props are where any gap should show.
**Data needed.** NBA play-by-play/shot data with shot zone and assisted/unassisted flag (nba_api shotchartdetail + PBP, 2021-22+), a role label per player (cluster on shot-zone and assist rates), official injury reports (timestamped, ≥ several hours pre-tip), historical 3PM/points prop lines and closes.
**Test.** Current season held out. Build per-player expected 3PA by zone given the active lineup's role composition (simple version: multiplicative role-absence factors fit on 2021-24, validated on 2024-26). For games where a creator/playmaker/rim big is ruled out pregame, compare (a) our current vacated-usage 3PA/3PM projection vs (b) role-mix projection on 3PA MAE and 3PM over/under log loss, then check over/under hit rate and CLV vs closing prop lines. Game-clustered bootstrap.
**Expected effect.** Guess: small, maybe 0.2-0.5 3PA per affected player; useful mainly for 3PM legs in games with a creator scratch. The paper reports forecast gains on shots, not betting results.
**Priority.** Medium-low. Research only; no live changes.
**Checked and skipped (Dec 1 ~5:15 AM PT).** Sports Health 2024 PMC11569641 (NHL goalie regular-season workload vs postseason: "explained only 6.8% of the variance... not significant", playoff-only, null); arXiv 1805.04225 (pari-mutuel horse FLB simulation); 2611.30563 (risk-averse scoring rules, theory). Polymarket FLB 2609.12878, Karl HFA 1806.08059-type bias and Kalshi parlay markup 2607.14430 already logged. Early-morning NBA/NHL injury search found only unofficial items; official reports and Daily Faceoff confirmations come later in the day.

**Counter note for #114 (not a new hypothesis) — 2026-12-01 ~6:30 AM PT.** Gadbois, Cohn, Elmenini, Zadeh, Vaidya (2026), "Assessing Return to Performance After Surgery in National Football League Quarterbacks," PMC13584617 (abstract verified via Firecrawl research). 73 QBs with a first surgical injury 2006-2022. Return was measured as peak post-injury season vs peak pre-injury season: "Mean RPIP was approximately 94% for Fantasy Points, 107% for QBR, 97% for Passer Rating, and 91% for Passing Attempts. No statistically significant differences were observed between pre- and post-injury peak performance for any metric" (Cohen's d -0.19 to 0.10). This is season-level and peak-based, so it does not test the first 1-3 games back that #114 targets, but it argues against any long-lasting QB discount. When testing #114, limit the QB under signal to the first few games back and check that it decays to zero.

## #121 NHL-HAND-FRACTURE-RETURN-SOG-UNDERS (props, low-medium; NHL skaters back from hand/wrist fractures; extends #114 to NHL) — 2026-12-01
**Source (verified, PMC full text via Firecrawl research).** Heiting, Duvvuri, Economou, Katakam et al. (2026). "Impact of Hand Fractures on Return to Skate, Performance, Time on Ice, and Physicality in the National Hockey League." PMC13061279. 170 hand fractures 2000-01 to 2024-25 (Pro Sports Transactions). "The average RTS was 34.1 days, with players missing an average of 12.1 games." "Corsi decreased by 1.90, and Fenwick decreased by 1.98" (n=97, p=0.004 each; season before vs season after), "whereas hits and short- and long-term TOI were not significantly affected" (short-term TOI = 5 games before vs after: total change +0.02 min, n=85). No significant PDO change.
**Why not a repeat.** #114 covers NFL skill players only; repo has no NHL return-from-injury prop item and PMC13061279 was not in the repo.
**Claim (my hypothesis).** A skater coming back from a hand/wrist fracture gets his usual minutes, so books and Kalshi likely set SOG/points lines off his normal TOI and season rate. Shot generation (and grip-dependent shooting) may lag, so SOG and points unders are underpriced in the first ~5-10 games back. Caveat: the paper's Corsi/Fenwick are on-ice shot *shares* measured season-to-season, not individual shots in the first games back, and a season-level drop can be regression or aging. The prop link is my guess.
**Data needed.** NHL injury/transaction logs 2021-22+ with injury type (Pro Sports Transactions, team reports; "upper-body" labels limit this), player game logs (SOG, iCF, TOI, points via api-web.nhle.com / MoneyPuck), historical SOG/points prop lines and closes.
**Test.** Current season held out. For skaters returning from hand/wrist/finger fractures (and, as a wider net, "upper-body" injuries of 2+ weeks), compare individual shot attempts per 60 and SOG in games 1-10 back vs the same player's pre-injury 20-game rate, controlling for TOI, PP time, opponent and team. Then check SOG under hit rate and CLV vs closing lines in those games against matched non-injured controls. Expect few cases (roughly 7 hand fractures a season per the paper's count), so pool with other upper-body returns and treat as low power.
**Expected effect.** Guess: small, maybe -5% to -10% shot attempts per 60 in the first games back; may be zero once TOI and PP role are controlled.
**Priority.** Low-medium. Research only; no live changes.
**Checked and skipped (~7:00 AM PT).** 2506.03057 (FBS/NFL complementary-unit ordinal regression, SoS method; general rating method); PMC6602367 (NHL concussion performance, 2019, abstract truncated); market-making RL papers (equities/dealer markets); NCAA bracket ML papers.

**Null-result note for #91 and key-number work (not a new hypothesis) — 2026-12-01 ~8:05 AM PT.** "Do economically meaningful quote differences convey private information?" (2026, ScienceDirect pii S154461232600721X, https://www.sciencedirect.com/science/article/abs/pii/S154461232600721X ; abstract verified via Firecrawl, authors not checked). Covers.com King of Covers bettor-level NFL + NCAA football contracts 2020-2024, "over 5.5 million contracts from 14,933 bettors across 4140 games," regression discontinuity at the 3 and 7 key numbers: "large, statistically significant discontinuous shifts in wagering demand when spreads cross key numbers. However, these economically meaningful quote differences do not predict realized returns. BIC-based Bayes factors exceeding 1270 provide support for the null of zero return predictability." Use: do not expect the on-vs-off key number side alone (e.g., +3 vs +2.5) to beat -110. Keep key-number value in the push/alt-ladder probability math (where margins of 3 and 7 occur in "11.11% and 8.26% of games" in their sample), not as a standalone directional rule. #91 (spread accuracy off key numbers) is about forecast error, not returns, so it is not contradicted, but any ATS test of it should check this null.

## #122 KALSHI-MILESTONE-NARRATIVE-YES-OVERPRICING (behavioral, low-medium; Kalshi player milestone / record-chase / "will X reach N" legs) — 2026-12-01
Logged Dec 1 2026 ~9:15 AM PT. Dup check: arXiv 2610.40324 and "self-market"/"planning fallacy" not found in research/ (.md/.jsonl/.txt). Related: FLB entries on 2609.12878 (Polymarket FLB, already logged); #113 selection-aware recalibration.

**Source (verified via Firecrawl paper inspect).** Chen, Zheng & Zhu, "Crowds Believe in You: Online Prediction Markets Overestimate How Often People Achieve Their Own Goals," arXiv 2610.40324 (Oct 29 2026). Abstract: 6,150 Manifold markets where users asked about their own futures; "Self-markets resolved YES 4.4 percentage points less often than their final prices implied, whereas external markets were nearly calibrated (0.9 points)"; the overstatement "emerged within a day of trading" and "peaked in the week before close"; markets naming an outcome the person would not want "were not overpriced."
**Claim (transfer is my guess).** Crowds overprice YES on outcomes framed as a person achieving a goal they want. Sports analog: Kalshi legs framed around a player chasing a milestone or record (career-point milestones, triple-double/"reach N" thresholds hyped pregame, a QB/RB needing X yards for a season mark) may be overpriced on YES relative to the same player's ordinary prop at a similar threshold, and the gap may widen as start time nears.
**Data needed.** Kalshi trade/close history for player threshold markets 2024+ (read-only exports), a hand/LLM-tagged flag for "publicized milestone in reach" from pregame news (NBA.com/ESPN previews), player game logs for outcomes, and book prop closes for the same threshold.
**Test.** Current season held out. Among player threshold legs, compare realized YES rate minus Kalshi close-implied prob for milestone-flagged vs matched unflagged legs (same player-type, threshold percentile, price bucket). Also check price drift from listing to close on flagged legs. Kill if the flagged-minus-unflagged calibration gap is under 1 pp or not significant with clustered bootstrap.
**Expected (guess).** Guess: 1-4 pp YES overpricing on flagged legs; sample likely small, so pool sports.
**Strongest counter.** Manifold is play-money and the paper's subject is self-forecasting by non-athletes; sports milestones are public and widely priced by sharp books. Kalshi player markets may track book props closely.
**Priority.** Low-medium. Research only; no live construction/sizing changes. Use for combos: lean NO / avoid YES on hyped milestone legs only if the test passes.
**Sources.** https://arxiv.org/abs/2610.40324

**Supporting note for #109 / FLB (not a new hypothesis) — 2026-12-01 ~9:15 AM PT.** Zang, Andrade & Nakajima, "Who Aggregates Information? Screening, Rent, and the Coexistence of CLOB and AMM Prediction Markets," arXiv 2609.20017 (Sep 2026), abstract verified via Firecrawl: "Transaction-level evidence from a major prediction-market CLOB platform shows makers profiting not from spread but from carrying an under-priced side to settlement --- the empirical signature of behavioral tail demand." Use: when testing #109 resting/maker legs, measure maker P&L by holding to settlement on the favorite/under-priced side, not by spread capture; consistent with the logged Polymarket FLB result (2609.12878).
**Checked and skipped (~9:10 AM PT).** 2609.28965 (Polymarket comment toxicity/attention vs buying direction; 79 non-political markets, no sports-specific signal); 2610.24558 (optimal trading filters with transient price impact; equities); 2611.10152, 2610.23517, 2610.13593, PMID 42832005, 1412.1035 rink effects (all already in repo). Slates: Dec 1 NBA ref assignments and Daily Faceoff goalies page exist; no new time-sensitive item found this pass.

**Supporting source for the open arrival-to-tip idea (not a new hypothesis) — 2026-12-01 ~9:45 AM PT.** The repo already lists "[OURS, OPEN] actual arrival time vs local tip" (codex_buckwild_2026-11-17 notes). New source: Zhang, Qiu, Dong, Wei & Zhang, "The interaction effects of flight distance, scheduling and contextual factors on basketball performance," J Sports Sci 2026, doi:10.1080/02640414.2026.2698222, PMID 42402083 (PubMed abstract scraped via Firecrawl). 520 Chinese Basketball Association games. Abstract: "Under medium-haul travel, home-to-away transitions were associated with reduced defensive control (β = -1.303, p = 0.031), an effect attenuated by longer landing-to-game intervals (β = 0.040, p = 0.013). Under long-haul conditions, consecutive away games and shorter preparation intervals were linked to poorer rhythm and free-throw performance." Use: when building the NBA arrival-to-tip test, add a home-to-away-transition x landing-to-tip interaction (opponent scoring / totals) and a long-trip FT% check (FT-heavy player points props). CBA, not NBA; transfer unproven.
**Checked and skipped (~9:40 AM PT).** PMID 42552586 (NFL transitivity 1970-2025, abstract has no betting-relevant effect size); 2406.04062 (bookmaker online pricing theory, no test for bettors); 2611.39689, 2601.18774, 2604.01491, 2608.09824, 1806.08059, 2607.18009 and the betting-efficiency set (1710.02824, 2306.01740, 2607.14430, 2606.07811, etc.) already in repo.

**Method companion for #113 (not a new hypothesis) — 2026-12-01 ~10:05 AM PT.** Jin & Ren, "Confidence on the Focal: Conformal Prediction with Selection-Conditional Coverage," arXiv 2403.03868 (abstract verified via Firecrawl inspect). Abstract: marginally valid conformal intervals "may fail to provide valid coverage for the focal unit(s) due to selection bias"; gives "finite-sample exact coverage, conditional on the unit being selected," with implementations for "top-K selection, optimization-based selection, selection based on conformal p-values." Use: in the #113 replay, add a selection-conditional (Mondrian-style, calibrated only on units the scanner rule would pick) interval/p-value for each selected leg's outcome, as a check on the Platt/isotonic selected-set recalibrator. Note MODELING_METHODS.md already found plain conformal *selective betting* NO-GO on ROI (row 152), so use this for calibration of selected legs, not as a bet filter.
**Checked and skipped (~10:00 AM PT).** PMC5809017 (NBA hot shooting 2015-16, hot hand already covered), PMID 39356869 (Euroleague schedule/travel 2020-21, abstract truncated; travel covered by the arrival-to-tip note), 2607.02933 (NBA shot-selection MRP, team strategy not props), 2610.26789 (MARL market making), physics/0606016 (soccer goal distributions).

## #123 BETA-TRANSFORMED-POOL-FOR-MODEL-MARKET-BLEND (method, low-medium; every leg probability that blends our model with Kalshi/book prices) — 2026-12-01
Logged Dec 1 2026 ~10:45 AM PT. Dup check: "linear pool", "beta-transformed" and arXiv 1106.1638 not found in research/ (.md/.jsonl/.txt). Repo already uses a logit blend / market blend (library + IDEA_QUEUE mentions) and stacking; this is a different, older combiner to test against it.
**Source (historical, 2011; abstract verified via Firecrawl inspect).** Gneiting & Ranjan, "Combining Predictive Distributions," arXiv 1106.1638. Abstract: studies "combination formulas for cumulative distribution functions from the perspectives of coherence, probabilistic and conditional calibration, and dispersion. Both linear and non-linear aggregation methods are investigated, including generalized, spread-adjusted and beta-transformed linear pools."
**Claim (my hypothesis).** Our leg probability comes from combining a model and a de-vigged market price. A beta-transformed linear pool (weighted average of the two probabilities, then passed through a fitted Beta CDF) can fix both weighting and dispersion in one step, so it may beat the current logit blend on held-out log loss, especially in the tails (90%+ safe legs, longshot rungs) that drive combo pricing.
**Data needed.** Existing historical leg table: model p, de-vigged book/Kalshi close p, outcome, 2021+; current scanner-selected subset (ties to #113).
**Test.** Current season held out. Fit on 2021-2024 per sport/market: (a) current logit blend, (b) linear pool, (c) beta-transformed linear pool (2 Beta params + weight, by max likelihood). Compare held-out log loss, Brier, ECE by decile, and reliability for p > 0.85 and p < 0.15; then recompute combo hit-rate predictions vs actual on settled combos. Kill if (c) beats (a) by < 0.001 log loss and shows no tail-calibration gain.
**Expected (guess).** Guess: small overall gain; any real gain in the tails.
**Strongest counter.** The logit blend with a fitted slope is already close to a beta-calibrated pool; may be a wash.
**Priority.** Low-medium. Research only; no live changes.
**Sources.** https://arxiv.org/abs/1106.1638
**Checked and skipped (~10:35 AM PT).** PMID 42421473 (soccer coach-sacking counterfactual, 331 changes; coaching-change angle already heavily in repo), PMC3843738 (AFL tanking simulation), 1704.00197 / 1802.00998 / PMC9173601 (NFL WP, nflWAR, momentum; general), 2505.21275 (Bundesliga in-play), EMOS wind-speed papers.

## #124 NBA-WORKLOAD-INJURY-SURVIVOR-BIAS (method + props, low-medium; NBA player overs and combo legs on heavy-minutes players, and our availability model) — 2026-12-01
Logged Dec 1 2026 ~11:40 AM PT. Dup check: arXiv 2603.26935, "healthy-worker" and survivor-bias-in-workload not found in research/; FACTORS_NBA.md row "Load management / strategic rest" says effect size not quantified. Related: #114/#121 return-from-injury, vacated-minutes notes.
**Source (abstract verified via Firecrawl inspect).** Yu & Hu, "The Load Management Paradox: Correcting the Healthy-Worker Survivor Effect in NBA Injury Modeling," arXiv 2603.26935 (Mar 2026). Abstract: "naive survival models applied to NBA game-log data consistently yield a paradox: players who recently logged heavy minutes appear less likely to sustain an injury"; this is "an artifact of the healthy-worker survivor effect"; 78,594 player-games, three seasons, 771 players, 2,439 injury events; correction size depends on regularization ("1% to 2%" to "63% to 78%"), but "the positive direction of the causal correction is highly robust"; game-log models "will systematically underestimate the true risk of heavy workloads."
**Claim (prop/combo link is my guess).** Any injury/availability or in-game-exit risk we fit on game logs (or that a market implies) understates risk for players on heavy recent minutes. For overs and combo legs, an in-game injury exit is a near-certain loss, so heavy-workload players' overs may be slightly overpriced and their unders slightly underpriced, and our combo hit chances overstated for legs stacked on them.
**Data needed.** NBA game logs 2021-22+ (minutes, games in last 7/14 days), injury/absence events from injury reports and in-game exits (PBP: player's last stint ends early with injury note), prop closes and outcomes.
**Test.** Current season held out. (1) Fit next-game absence and in-game-exit hazard on rolling weighted minutes, naive vs IPTW-weighted (propensity of playing given prior status), and check if the weighted model gives better held-out log loss. (2) Among props, check over hit rate and CLV vs close by top-decile weighted workload vs matched controls. Kill if no held-out log-loss gain and prop residuals by workload decile are flat.
**Expected (guess).** Guess: tiny per leg (in-game exits are rare, roughly a few percent of games at most), but compounding across many-leg combos.
**Strongest counter.** The paper itself says magnitude is fragile; teams already rest high-load stars, and books may shade for it.
**Priority.** Low-medium. Research only; no live changes.
**Sources.** https://arxiv.org/abs/2603.26935
**Checked and skipped (~11:30 AM PT).** 2112.01267 (Bradley-Terry with regulation/OT/shootout outcomes, college hockey; rating method, no market test; could inform NHL 3-way/regulation pricing later), PMID 21667767 (hockey home disadvantage, 2011), Skellam/count-difference methods (already in modeling notes), social-media sentiment finance papers.

## #125 RISK-PARITY-VS-KELLY-UNDER-DAILY-CAP (sizing research, low-medium; how we split a daily $ budget across singles and combos) — 2026-12-01
Logged Dec 1 2026 ~12:40 PM PT. Dup check: SSRN 7597549 and "risk parity" not found in research/ (.md/.jsonl). Related: Kelly/multivariate Kelly notes in PARLAY_MATH_DEEP (2604.24723, 2603.24064).
**Source (SSRN abstract scraped via Firecrawl; preprint, not peer reviewed; authors not checked).** "Capital Preservation in Sports-Betting Portfolios," SSRN 7597549, https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7597549 . Abstract: two-stage framework on "5,329 European football matches across six markets"; "isotonic recalibration reduces the Expected Calibration Error by 62.5%"; "an uncertainty-weighted score selects high-confidence value bets; ablating this filter roughly halves the selective yield"; "under realistic caps, the staking rule is statistically indistinguishable on return but differs markedly in tail risk: Risk Parity delivers the lowest drawdown"; figures framed "as a frictionless upper bound" with closing-line efficiency eroding them.
**Claim (transfer to us is my guess).** With a daily dollar cap and a small bankroll, the choice among Kelly-type rules mostly changes drawdown, not return. A risk-parity split (equal risk contribution per ticket, using each ticket's payout variance) may give similar growth with smaller drawdowns than our current per-ticket sizing, which matters for survival at a ~$6 bankroll.
**Data needed.** Our settled tickets (LEDGER.md, data/real_kalshi_combos.jsonl, paper-trade logs) with model p at entry, price, stake, outcome; historical replay set of model-selected legs/combos 2021+ with prices.
**Test.** Current season held out. Replay the same selected bets daily under: current rule, fractional Kelly (1/4, 1/8), flat $, and risk parity, each with the same daily $ cap and the $1 minimum ticket. Report log growth, max drawdown, ruin probability (bankroll < $1), with block bootstrap by day. Kill if risk parity does not cut max drawdown by a clear margin at equal or near-equal growth.
**Expected (guess).** Guess: similar growth, lower drawdown; the $1 minimum may dominate at today's bankroll, making differences small until it grows.
**Strongest counter.** Soccer 1X2 markets, frictionless; our combos have very skewed payoffs where variance-based parity can over-allocate to near-certain legs.
**Priority.** Low-medium. Research only. Do not change live sizing off this note (standing orders).
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7597549
**Checked and skipped (~12:30 PM PT).** SSRN 7118579 (Baker et al. 2026 "Retail Betting Markets," review, no test); SSRN 4540820 (NBA first-scorer odds replication, 5 games of data); SSRN 2635517 Moskowitz (already in repo); SSRN 7626500, 6964226, 7520438, 7296521, 6624718, 881514, 366459 (already in repo).

## #126 NFL-LEAGUEWIDE-UNDER-STREAK-TOTALS (historical SSRN, low; NFL game totals, weekly) — 2026-12-01
Logged Dec 1 2026 ~1:10 PM PT. Dup check: SSRN 4454140 and a league-wide prior-week under-rate signal not found in research/; divisional unders already tested and rejected (FACTORS_NFL_EFFECTS.md L02), so that part of the same authors' work is skipped.
**Source (SSRN abstract scraped via Firecrawl).** Nofsinger & Shank, "Momentum Trading in the NFL Gambling Market," SSRN 4454140 (May 20 2023), https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4454140 . Abstract: "Bettors prefer to bet on momentum rather than mean reversion in the totals market. The effect is strongest when they bet that the total points scored by both teams will be under the betting line ... especially when the under bet won 60% or more of the games in the previous 1, 2, and 3 weeks. Momentum trading by betting the score will be over the betting line loses money, while trading in the under makes a profit." (No sample size or win rate in the abstract.)
**Claim (my framing).** When unders hit 60%+ league-wide over the prior 1-3 weeks, books may not lower totals enough (or the public keeps pushing overs), so unders keep beating closes next week. It's a regime/market-level feature, not a team one.
**Data needed.** NFL closing totals and finals 2021+ (games parquet / The Odds API history already in repo), week index.
**Test.** Current season held out. Compute league-wide under rate over the prior 1/2/3 weeks; regress next-week (final total − closing total) and under hit rate on it, with week-clustered SEs; also check if closing totals themselves drift down after under-heavy weeks (books adjusting). Kill if under rate after 60%+ weeks is not above ~52.4% with a CI clear of it, or vanishes 2021+.
**Expected (guess).** Guess: small or zero in 2021+ (sample is ~17-18 weeks a season, so very low power); report as underpowered.
**Strongest counter.** Weekly aggregates give few independent observations; scoring-environment shifts (rule changes, weather by month) can create autocorrelated under rates that books already track.
**Priority.** Low. Feature idea only; no live changes.
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4454140

**Supporting source for scout-2026-11-30-94 (disposition effect in live totals), not a new hypothesis.** Hartzmark & Solomon, "Efficiency and the Disposition Effect in NFL Prediction Markets," Quarterly Journal of Finance 2(3) 2012, SSRN 1540313 (abstract scraped via Firecrawl): on TradeSports NFL contracts, "Prices are too low when teams are ahead and too high when teams are behind. Returns following news events exhibit short-term reversals and longer-term momentum." Use: extends #94 from NBA live totals to NFL live game-winner contracts on Kalshi (buy the leader in-game); same test design.
**Checked and skipped (~1:00 PM PT).** SSRN 3385529 (Shank 2019 NFL divisional rivals, "win rate of nearly 57%" OOS 2003-2016; divisional rule already tested and rejected locally), SSRN 5450732 (Cox, CFB rivalry spreads: "closing spreads appear to largely incorporate rivalry dynamics"), 3289715, 3022567, 2149601, 1029937 (older NFL/CFB efficiency, general).


### Scout pass 2026-12-01 ~1:45 PM PT (Firecrawl paper search + scrape; credits 49,872 at start)

**scout-2026-12-01-127 — Prediction-market NHL moneylines barely react to surprise backup goalies.** Source scraped via Firecrawl: mysports.ai research note, "NHL Starting Goalies and Odds" (1,801 goalie confirmations, 2025-26 NHL, Polymarket odds sampled every 5 minutes). On-page quotes: "over 3 hours, the win chance implied by the odds moves only about 0.15 percentage points on average"; for a backup starting unexpectedly, "about 0.5 percentage points in total from 6 hours before confirmation to the start of the game"; "the industry often says a goalie is worth up to 3–5 percentage points ... even when a backup started unexpectedly and the gap between the two goalies was largest, we saw an average move of only about 0.5 percentage points ... a little over 10% (12.6%) reaching 3 percentage points." Also: "About half (49%) are confirmed more than 3 hours before the game, and about 36% only during warm-ups." Caveat on page: the surprise-backup part "was added after seeing the results and is for reference only"; trading costs not counted.
**Claim (my framing).** Either goalies matter far less than folklore says, or prediction-market NHL prices underreact to surprise starters. If Kalshi behaves like Polymarket here, a model with a real goalie-quality gap (e.g. GSAx-based) should find value against the team whose surprise backup is confirmed, mostly in the window after the confirmation.
**Data needed.** Daily Faceoff confirmed-starter history with timestamps (or our own goalie snapshots), our Kalshi NHL price snapshots 2024+, goalie GSAx/save% priors, finals.
**Test.** Current season held out. Label surprise starts (page's rule: backup expected only on the second night of a back-to-back when the No.1 played; otherwise most-starts goalie expected). Compare our model's win prob with vs without the goalie term against the Kalshi price 15 min / 60 min after confirmation; measure log loss and ROI of fading surprise-backup teams vs closing price. Kill if model-minus-market goalie gap does not predict outcome beyond close (CI includes 0).
**Expected (guess).** Guess: a small edge only on large goalie-gap surprises (a handful of games a week); could equally show goalies are already priced in the morning line.
**Priority.** Medium (directly feeds NHL ML legs). No live changes.
**Sources.** https://mysports.ai/en/research/nhl-starting-goalie-odds/ ; https://www.dailyfaceoff.com/starting-goalies

**scout-2026-12-01-128 — Decouple Elo's ranking scale/home edge from its prediction scale.** Szczecinski, "New insights into Elo algorithm for practitioners and statisticians," arXiv 2604.03840 (abstract via Firecrawl paper inspect): "estimation noise forces a principled decoupling between the model used for ranking and the model used for prediction: the effective scale and home-field advantage parameter must be adjusted to account for the noise ... The decoupled approach substantially outperforms the conventional one that reuses the ranking model for prediction, and serves as a diagnostic of convergence status." Supporting: Tang, Wang, Jin, "Is Elo Rating Reliable? A Study Under Model Misspecification," arXiv 2502.10985: Elo "frequently outperforms more complex rating systems" and data "sparsity" is a key reason.
**Claim (my framing).** Any Elo/rating feature we feed the model (especially college basketball/football early season, where ratings haven't converged) is overconfident if its rating-update scale and HFA are reused for prediction; refitting a separate prediction scale + HFA should improve calibration.
**Data needed.** Existing Elo-style ratings in the repo per sport, games 2021+.
**Test.** Current season held out. Fit prediction-side scale and HFA on 2021–last season (closed-form per paper, or a 2-parameter logistic recalibration of the rating difference), keep the update rule unchanged; compare log loss/Brier vs reused-scale baseline, split by games-into-season. Kill if no log-loss gain with CI clear of 0.
**Expected (guess).** Guess: biggest gain in early-season NCAAB/NCAAF; near zero in NBA late season.
**Priority.** Medium-low (cheap calibration fix). No live changes.
**Sources.** https://arxiv.org/abs/2604.03840 ; https://arxiv.org/abs/2502.10985

**Checked and skipped.** arXiv 2511.00615 (NHL momentum/xG, coaching-tactics, no market link), 2605.24056 (1984-96 NBA RAPM database; historical data only, no betting use now), 2406.09895, 2502.16859, 2603.19551, 2609.07617 (tennis). Many others in today's searches already logged (2607.14430, 2611.10152, 2609.06739, 2604.17194, 2306.01740, 2604.09143, 2506.00348).


### Scout pass 2026-12-01 ~2:30 PM PT (Firecrawl paper search + PubMed abstract scrapes; credits 49,744 at start)

**scout-2026-12-01-129 — NHL circadian-alignment gap predicts penalties (power-play chances).** Bourgon, Fournier, Duval, Forest, "Travel-induced circadian shift between teams influences penalties in the National Hockey League," Chronobiol Int 2026;43(5):676-680, PMID 41612815 (abstract scraped via Firecrawl). Abstract: NHL games 2009-2021 ("n = 27,642"); a travel-adjusted time zone gave each team's alignment vs the opponent (ahead / same / behind); "teams behind received significantly fewer penalties (p < 0.001) than teams ahead or in the same time zone as their opponents ... teams playing at a later point in their circadian cycle than their opponents were given more penalties." No effect size in the abstract.
**Claim (my framing).** The circadian-alignment gap shifts power-play opportunities toward the team that is "behind", which should show up in team totals, PP points / SOG props and maybe game totals. Books likely don't model travel-adjusted circadian alignment directly.
**Data needed.** NHL schedule with venues and team travel history (to compute the travel-adjusted time zone, about 1 hour/day adaptation), penalties/PP opportunities per team-game, closing team totals and prop lines 2021+.
**Test.** Current season held out. Build the alignment variable per the paper; regress the difference in PP opportunities on it with team and referee controls; then test whether it improves our team-total / PPP prop model log loss or beats closes. Kill if the PP-opportunity difference is under ~0.1 per game or adds no predictive value OOS.
**Expected (guess).** Guess: a small PP-opportunity shift; tradable only stacked with other features.
**Priority.** Medium-low.
**Sources.** https://pubmed.ncbi.nlm.nih.gov/41612815/

**scout-2026-12-01-130 — NFL West Coast teams in evening games vs East Coast opponents (historical ATS + coaching).** (a) Smith, Efron, Mah, Malhotra, "The impact of circadian misalignment on athletic performance in professional football players," Sleep 2013;36(12):1999-2001, PMID 24293776 (abstract via Firecrawl): 40 years of evening and day games between west and east coast teams, compared to the point spread; "west coast teams beating the point spread about twice as often (t = 3.95, P < 0.0001) as east coast teams. For similar daytime game match-ups, we observed no such advantage." (b) Bourgon, Duval, Forest, Chronobiol Int 2024, PMID 39419509: visiting teams 2000-2020 ("n = 5360 games"); "in evening games, coaches in teams traveling westward called more offensive plays on fourth down ... only in evening games, further westward longitudinal degrees traveled predict more fourth downs."
**Claim (my framing).** A classic, well-known angle, so the market may have closed it; worth a cheap 2021+ check of West Coast vs East Coast evening (prime-time) games ATS, plus a fourth-down aggression feature for visiting westward teams at night (more variance, possibly overs).
**Data needed.** NFL schedule with kickoff times (ET) and team time zones, closing spreads/totals and finals 2021+, play-by-play fourth-down attempts (nflverse).
**Test.** Current season held out. Filter games with kickoff 8 PM ET or later between Pacific and Eastern time-zone teams; ATS cover rate of the West Coast team vs closing spread with a binomial CI; compare to day games as control. Separately check whether westward-travel evening visitors go for it on fourth down more and whether totals go over more. Kill if ATS cover is not clear of 52.4% (it likely won't be, sample is small).
**Expected (guess).** Guess: near zero edge in 2021+ (published 2013, widely known); small sample (maybe ~10-15 qualifying games a season, my guess).
**Priority.** Low. Historical check only.
**Sources.** https://pubmed.ncbi.nlm.nih.gov/24293776/ ; https://pubmed.ncbi.nlm.nih.gov/39419509/

**Checked and skipped.** PMC6006545 (late-game FT efficiency drops in close games, in-game only), PMID 37665915 (icing the shooter with timeouts, in-game only), arXiv 2202.10085 (soccer in-game stakes behavior), PMC7925613 (NBA congestion; home back-to-back already covered).


**Counter note for scout-2026-12-01-130 (West Coast evening circadian ATS), not a new hypothesis — 2026-12-01 ~3:00 PM PT.** Tenan, Rezai, Vigotsky, "Jet Lag Does Not Impact Football Performance: Using Randomization Inference to Handle Complexity," medRxiv 10.1101/2023.10.19.23296960 (abstract scraped via Firecrawl). College football 2013-2022 (PFF data, collegefootballdata.com spreads, gridMET weather), GAM propensity weighting and 5,000 randomization-inference simulations: "The real data were highly compatible with the null hypothesis of no effect for hours lost/gained in travel and game time (p = 0.471)." They criticize Smith et al. (the Sleep 2013 source of #130) for using "primarily ... t-tests" and omitting non-coastal teams. Use: lowers the prior on #130 and on any CFB time-zone/kickoff-time ATS feature; if #130 is tested, use continuous hours-shifted × kickoff-time with randomization inference, not a coastal t-test.
**Checked and skipped.** PMC11126319 and PMC9802060 (NBA post-injury performance; return-from-injury already covered by #114 and its counter notes), altitude sports-science reviews (no market link), PMC7861217 (CFB overtime, in-game).


**Supporting note for scout-2026-12-01-123 (model-market blending), not a new hypothesis — 2026-12-01 ~3:35 PM PT.** Sethi, Seager, Cai, Benjamin, Morstatter, "Models, Markets, and the Forecasting of Elections," arXiv 2102.04936 (abstract via Firecrawl paper inspect): Economist model vs PredictIt over seven months showed "markets performing better several months before the election, and the model performing better as the election approached. A simple average of the two forecasts performs better than either one of them overall ... the model was confidently wrong in some cases, while the market was excessively uncertain in others." Use for #123: let the blend weight depend on time to start (early-listing price vs near-close price), since we enter early. Fit a weight by hours-before-start bucket on 2021+ data with the current season held out, rather than one global weight. Elections are not sports, so the direction may not carry over.
**Checked and skipped.** arXiv 2605.00493 (Polymarket insider leakage score; its pilot data was all election/deadline markets), 2510.16008 (exchange deep learning), basketball trend reviews (PMC6779240, PMC7712598), and generic count-model and quantile-regression stats papers.


### Scout pass 2026-12-01 ~5:35 PM PT (Firecrawl paper search + PubMed scrape; credits 49,505 at start)

**scout-2026-12-01-131 — Treat NHL shootouts as near coin flips; don't credit past shootout records.** Lopez & Schuckers, "Predicting coin flips: using resampling and hierarchical models to help untangle the NHL's shoot-out," J Sports Sci 2016, doi 10.1080/02640414.2016.1198046, PMID 27373723 (abstract scraped via Firecrawl): "Roughly 14% of regular season National Hockey League games since the 2005-06 season have been decided by a shoot-out"; their models suggest "(i) small but statistically significant talent gaps between shooters, (ii) marginal differences in performance among netminders and (iii) few, if any, predictors of player success after accounting for individual talent." They also flag selection bias because coaches pick their best shooters first. Data and code are public per the abstract.
**Claim (my framing).** Kalshi NHL game-winner contracts settle on the shootout, so about 14% of results (abstract figure, 2005-06 onward) hinge on something close to random. If our model, or the market, uses team win% or standings points that include shootout results, it gives credit for luck. Use regulation/OT-only strength, plus a shootout win probability shrunk heavily toward 50%.
**Data needed.** NHL results 2021+ with decision type (REG/OT/SO), team shootout records, Kalshi/closing ML prices, finals.
**Test.** Current season held out. (1) Check year-over-year and split-half reliability of team shootout win% (expect near zero). (2) Compare model log loss using full-result team strength vs strength excluding shootout results, with SO win prob = 0.5 or lightly shrunk. (3) Check whether teams with extreme prior shootout records are mispriced vs close in later games that go to a shootout. Kill if no log-loss gain and no price bias (CI includes 0).
**Expected (guess).** Guess: tiny log-loss gain. Market bias is plausible only for teams with extreme shootout records early in the season.
**Priority.** Low (cheap feature hygiene).
**Sources.** https://pubmed.ncbi.nlm.nih.gov/27373723/

**Checked and skipped.** arXiv 1503.03509 (safe leads, live only), 2010.00781 (evaluating real-time NBA forecasts), 1807.09236 (empirical-Bayes pairwise shrinkage, generic), tick-size and order-book finance papers (2410.08744, 2005.14126; no sports-market data).


### Scout pass 2026-12-01 ~6:10 PM PT (Firecrawl paper search, date-sorted since 2026-09-15 + inspect; credits 49,492 at start)

**scout-2026-12-01-132 — Shrink projections for NBA players in their first two seasons back from Achilles repair.** "Return to play and performance following surgical repair of achilles tendon rupture in National Basketball Association (NBA) players: a 25-year incidence analysis and matched cohort study," BMC Sports Sci Med Rehabil 2026, doi 10.1186/s13102-026-02180-z, PMID 43114395 (abstract via Firecrawl): 51 injuries 2000-01 to 2024-25; "33 (80.4%) returned to play at a mean of 11.9 ± 4.4 months"; first post-injury season (n = 32) "MPG from 26.5 to 20.0 min, PER from 16.6 to 13.4, and PPG from 13.0 to 9.0 points (all p < 0.001)"; "Second-season metrics (n = 24) remained below pre-injury levels"; vs matched controls PPG decline "- 4.07 ± 4.62 vs. - 1.97 ± 3.52; p < 0.05". Companion NFL paper (Arthrosc Sports Med Rehabil 2026, doi 10.1002/ars2.70147, PMID 43042073): 67 players 2017-2023, "77.6% (n = 52) returned to play"; "only one-half of these players regained ≥90% of their preinjury performance"; "Higher index PAR predicted lower odds"; "Pass-rush PAR declined at year 2".
**Claim (my framing).** Projections and prop lines that lean on a player's pre-injury career baseline (or on reputation) overrate players in their first and second seasons after Achilles repair. Points/minutes props and team ratings that assume pre-injury level should run high for these players. For the NFL, edge rushers coming off Achilles repair may be overrated in year 2 (sack props, team pass-rush ratings).
**Data needed.** List of NBA Achilles ruptures 2015+ with return dates (Spotrac / Pro Sports Transactions / news), player game logs, closing prop lines (Odds API historical props where we have them) and our model projections. NFL: Achilles list 2017+, sack props, PFF/SIS-style pass-rush stats if free.
**Test.** Current season held out. (1) For returning players, compare actual minutes/points vs (a) our projection and (b) closing prop line, by games since return, season 1 vs season 2. (2) Check residual mean and over/under hit rate against matched non-injured players with similar pre-injury baseline. (3) If our model uses career or prior-season priors, add an "Achilles-return" flag/shrink and check log loss / MAE on 2021-2025. Kill if residuals vs closing line are ~0 (books already price it) or n too small (likely: only a handful of returners per season).
**Expected (guess).** Guess: our own model probably over-projects these players if it uses pre-injury priors; the closing line likely already prices most of it, so the realistic gain is model hygiene, with any market edge limited to early-season prop lines. Small n is the main risk.
**Priority.** Medium-low (cheap flag; relevant to players currently in their first or second season back).
**Sources.** https://pubmed.ncbi.nlm.nih.gov/43114395/ ; https://doi.org/10.1186/s13102-026-02180-z ; https://pubmed.ncbi.nlm.nih.gov/43042073/

**Checked and skipped.** Date-sorted Firecrawl paper search (Sep 15 - Dec 1, 2026) on betting efficiency, prediction-market pricing, NBA/NHL/NFL analytics, Kelly, and parlay correlation turned up nothing else new and usable: prediction-market settlement/oracle security (arXiv 2611.31866), sequential testing by betting (2611.15456, 2611.19062), regime-switching log-optimal portfolios (2611.20163; generic), gambling-behavior surveys, injury biomechanics. Already logged: 2607.14430, 2609.06739, 2605.00864, PMC13712522, PMC10800907.


### Scout pass 2026-12-01 ~7:05 PM PT (Firecrawl paper search, 8 queries + inspect; credits 49,415 at start)

**scout-2026-12-01-133 — Don't extrapolate league pace trends in NBA totals priors; use a flat (or recent-mean) league pace.** Cui et al., "Shot-location polarization and post-2018 pace stabilization in the NBA: Evidence from 21 seasons of team and shot-coordinate data (2004-2025)," PLoS One 2026, doi 10.1371/journal.pone.0358360, PMID 42758804 (abstract via Firecrawl): "> 420,000 field-goal attempts"; "Segmented regression identified a marked change around 2018-19, with an immediate increase in Pace and a post-2018 trend that flattened and became slightly negative (pre-2018 slope ≈ 0.44 possessions/season; post-2018 net slope ≈ -0.26)"; "Turnover percentage declined despite higher tempo (p < 0.001)"; "subsequent seasons show consolidation rather than continued acceleration."
**Claim (my framing).** Any part of our NBA totals or team-pace model that carries a multi-season upward trend in league pace (or scoring) into the new season will overshoot, mostly early in the season when priors dominate. A flat league-pace prior (recent-season mean), updated in-season, should be better calibrated. The same check applies to books: if early-season closing totals reflect last year's trend, early overs/unders may lean one way.
**Data needed.** NBA team-game possessions and totals 2015+ (nba_api / our DB copy, not live), closing totals (Odds API historical), our model's pace prior settings.
**Test.** Current season held out. (1) Compare league-pace priors in a backtest for weeks 1-6 of each 2021-2025 season: trend-extrapolated vs flat recent mean vs last season only; score possessions MAE and totals MAE. (2) Check whether early-season closing totals have a mean signed error (actual minus close) different from zero, and whether it is tied to the prior season's league pace change. Kill if all priors tie within noise and early closing-total error is ~0.
**Expected (guess).** Guess: small MAE gain only if our model currently uses a trend; market edge unlikely beyond the first few weeks.
**Priority.** Low (model hygiene for totals priors).
**Sources.** https://pubmed.ncbi.nlm.nih.gov/42758804/ ; https://doi.org/10.1371/journal.pone.0358360

**Checked and skipped.** arXiv 2311.03490 (fourth-down decision uncertainty; coaching analysis, not pricing), 2309.00756 (4th-down risk preferences), 1601.04302, 1706.02447, PMC5969004 (NFL turnover prediction, 2016; turnover-luck regression already in repo), free-throw pressure and clutch psych papers, QB injury return papers (overlap with 132 and earlier QB note), soccer and load-management papers.


### Scout pass 2026-12-01 ~8:35 PM PT (Firecrawl paper search, 8 queries + inspect + PubMed scrape; credits 49,313 at start)

**scout-2026-12-01-134 — NFL skill players back from concussion play at baseline; check whether props and lines still discount them.** Reams, Hayward, Kutcher, Burke, "Effect of Concussion on Performance of National Football League Players," Int J Sports Physiol Perform 2017, doi 10.1123/ijspp.2016-0508, PMID 28095082 (abstract scraped via Firecrawl): "Retrospective cohort study on 1882 skill-position players who played in the National Football League (NFL) during 2007-2010"; performance measured with Football Outsiders' DYAR in fixed-effects models; "The study included 140 concussed players and 57 controls. Players with concussion performed no better or worse than their baseline on return to play. However, a decline in DYAR relative to their prior performance was noted 2 wk and 1 wk before appearing on the injury report."
**Claim (my framing).** (a) Once cleared, returning skill players (QB/RB/WR/TE) should be projected at their pre-concussion baseline. If books or Kalshi shade their yardage/TD props, or the team's total, for "rust" or a first game back, the under side is overpriced. (b) A player whose efficiency drops for 1-2 weeks with no injury listed may carry a hidden-injury risk (weaker, noisier signal).
**Data needed.** NFL weekly injury reports 2021+ with "Concussion" designation (nflverse injuries data), player game logs / EPA per play, closing player props (Odds API historical where available) and closing team totals.
**Test.** Current season held out. (1) For first and second games back from concussion, compare actual yards/receptions against the closing prop line and against the player's prior-8-game baseline; report over hit rate and mean residual with bootstrap CI. (2) Same against our model's projection. (3) Secondary: check whether a 2-week efficiency drop (EPA/play or yards per route vs baseline) predicts an injury designation the next week. Kill (a) if the over rate is about 50% / residual CI includes 0.
**Expected (guess).** Guess: small; n is limited (maybe dozens of returns per season). Any edge is most likely on receiving yardage props in the first game back.
**Priority.** Low-medium (cheap to check with nflverse data).
**Sources.** https://pubmed.ncbi.nlm.nih.gov/28095082/ ; https://doi.org/10.1123/ijspp.2016-0508

**Checked and skipped.** Pollard 2002 new-stadium home-advantage loss (PMID 12477006; new-stadium effect already in repo), G-Elo margin Elo (2010.11187; already in repo), Jones fracture NBA returns (already in repo), Bayesian EPAA player metric (2405.10453), calibration/ML-vs-logistic papers from medicine, soccer Bayesian forecasting, NFL injury-rate epidemiology.


### Scout pass 2026-12-01 ~9:05 PM PT (Firecrawl paper search, 8 queries + inspect + PubMed scrape; credits 49,313 at start)

**scout-2026-12-01-135 — Extends 134 to the NHL: skaters back from concussion score at their pre-injury level.** Neustadtl, Bukowski, Neustadtl, Milzman, "Performance After Concussion in National Hockey League Players," J Athl Train 2021, doi 10.4085/1062-6050-126.20, PMID 33878175 (abstract scraped via Firecrawl): NHL players with concussions 2013-2019; "When goals, assists, points, plus-minus, TOI, and hits were examined, only TOI was different after the players returned from injury, and this TOI difference was not substantively important." Conclusion: "After concussion, NHL player performance did not change." (Related, not yet read: Kuhn et al. Am J Sports Med 2016, PMID 27159319.)
**Claim (my framing).** Same as 134: NHL points/shots props, anytime-goal prices, or team totals that discount a returning skater for "rust" in his first games back give value on the over/yes side.
**Data needed.** NHL injury/transaction data 2021+ flagged concussion or "upper body" (with the caveat that teams often hide concussions as upper-body), skater game logs (shots, points, TOI), closing player props and anytime-goal prices where available.
**Test.** Current season held out. Games 1-3 after return: actual shots/points vs closing prop line and vs prior-20-game baseline; over rate and residual with bootstrap CI; pool with the NFL test from 134 for power. Kill if the over rate is about 50% / CI includes 0.
**Expected (guess).** Guess: small, low n; the "upper body" labeling noise will dilute it.
**Priority.** Low (bundle with 134).
**Sources.** https://pubmed.ncbi.nlm.nih.gov/33878175/ ; https://doi.org/10.4085/1062-6050-126.20

**Checked and skipped.** Boldness-recalibration (arXiv 2305.03780; recalibration ideas already queued), NBA hamstring epidemiology (PMC13366562; hamstring covered widely in repo), ankle-sprain RTP, basketball momentum/timeout papers, heat/humidity soccer papers.


### Scout pass 2026-12-01 ~10:05 PM PT (Firecrawl paper search, 9 queries incl. one pre-2000 archive query + 4 inspects; credits 49,242 at start)

**scout-2026-12-01-136 — Kalshi resting orders: the fills you get easily are the ones that lose (maker fill vs post-fill return trade-off).** Albers, Cucuringu, Howison, Shestopaloff, "The Market Maker's Dilemma: Navigating the Fill Probability vs. Post-Fill Returns Trade-Off," arXiv 2502.18625 (q-fin.TR, v. Nov 2025; abstract read via Firecrawl inspect). Live trading experiment on the Binance Bitcoin perpetual: "We document a fundamental trade-off: a negative correlation between maker fill likelihood and post-fill returns. This dictates that viable maker strategies often require a contrarian approach, counter-trading the prevailing order book imbalance." Crypto venue, not sports; the transfer to Kalshi is my hypothesis.
**Claim (my framing).** On Kalshi sports markets, our resting limit orders that fill fast (or fill when the book is lopsided on our side) have worse entry-to-close CLV than those that fill slowly or against the imbalance. If so, a resting order should only be posted when it leans against the current book imbalance, or its limit price should be shaded by an adverse-selection discount that grows with same-side imbalance.
**Data needed.** Our own Kalshi order/fill history (post time, fill time, price, side) from LEDGER.md / run logs, archived Kalshi order-book snapshots around each post (top-of-book sizes both sides), and closing prices / settlement.
**Test.** Read-only. 2021+ (in practice whatever fill history exists), current season held out if n allows. Per filled resting order: time-to-fill, order-book imbalance at post ((bid size - ask size)/(sum)), and CLV = close price minus fill price (plus settlement P&L as secondary). Regress CLV on time-to-fill and imbalance sign; bootstrap CI. Also compare with unfilled orders' would-have CLV (selection check). Kill if slope CI includes 0 or n < ~100 fills.
**Expected (guess).** Guess: fast/with-imbalance fills show negative CLV versus slow/contrarian fills; size unknown. Likely data-limited now, so first step is just making sure post time, fill time and book snapshot get logged.
**Priority.** Medium-low (execution research, no live change off this note). Related repo notes: Becker SSRN 7217640 maker/taker (FINDINGS ~line 472), Mace and Johnson SSRN 7546718, #109 two-route entry; none tests fill speed vs CLV.
**Sources.** https://arxiv.org/abs/2502.18625

**Checked and skipped.** Hakobyan and Lototsky arXiv 2503.17927 (Kelly growth variance risk measures; sizing theory already deep in repo), NHL blowout carryover (PMC10800907, already logged), NHL goalie load (PMC11569641, already skipped twice), Smith et al. 1997 NFL circadian (PMID 9381059, in FACTORS_NFL), Gambling on Momentum 2211.06052 (in historical_trends), Polymarket FLB/microstructure and parlay market-maker papers (already in repo). Slate: X news for Wed Dec 2 (Cade Cunningham upgraded to questionable vs MEM; OKC's Mara and Topić cleared vs BKN; Thybulle questionable) is next-day news from aggregators, not official reports, so nothing sent.


### Scout pass 2026-12-01 ~11:55 PM PT (Firecrawl web search restricted to SSRN/NBER/Sloan/RePEc, 3 queries + 3 scrapes; credits 49,147 at start)

**scout-2026-12-01-137 — Kalshi-specific evidence that resting maker orders get adversely selected (backs 136), and no Kalshi/Polymarket lead-lag in sports.**
(a) Moulinier, "Mistiming is not Arbitrage: A Pre-registered Falsification of Cross-platform Prediction-market Arbitrage, and the Two-sided Cancellation of the Favourite-longshot Premium," SSRN 7170178 (posted Aug 5 2026; abstract scraped via Firecrawl). Kalshi one-minute bid/ask joined to the Polymarket CLOB archive, 855 matched MLB moneylines. Quotes: "the median cross-venue mid divergence is 0.60¢ against a 2.00¢ Kalshi fee"; "The cleanest windows, pre-game minutes, are profitable in 0.00% of 2,617 minutes"; "takers pay a half-spread five to seven times the fee, while makers who avoid it realise −7.39¢ per contract (t = −13.6), because fills arrive only when they are losing." These are simulations on recorded public data, per the author's declaration.
(b) Adamczewski, "Integration Without Leadership: Cross-Venue Price Discovery in UFC Prediction Markets," SSRN 7194218 (posted Jul 29 2026; abstract scraped). 281 UFC fights matched across Kalshi and Polymarket: "no venue leads price discovery in the sports setting"; "no lead-lag correlation is distinguishable from zero at any horizon"; "aggressive order flow predicts reversal, not continuation, with a magnitude well inside fees."
**Claim (my framing).** (1) Our resting Kalshi orders that fill are, on average, the ones the market moved against, so their entry-to-close value is negative unless our model edge is bigger than that loss. The paper's −7.39¢ figure is for passive makers with no model; we may differ. (2) Polymarket prices are not a leading signal for Kalshi sports prices, so do not build a "follow Polymarket" entry trigger. (3) Cross-venue arbitrage between Kalshi and Polymarket pregame is not worth building.
**Data needed.** Our Kalshi order/fill logs (post time, fill time, price, side), Kalshi minute candles or archived snapshots to closing, settlements. For (2), any archived Polymarket prices matched to our Kalshi markets (optional).
**Test.** Read-only. For every filled resting order: CLV at close and price 5/30/60 min after fill vs fill price; compare resting fills vs taker fills at the same model edge bucket. Pre-register: resting-fill mean CLV < taker-fill mean CLV net of spread paid. Bootstrap CI; current season held out where n allows. Kill if CI includes 0. (2) only if Polymarket data is already archived: lead-lag cross-correlation of 1-min returns.
**Expected (guess).** Guess: resting fills show a negative post-fill drift; whether it beats the taker half-spread we save is the open question. (2) and (3): expect null, matching the papers.
**Priority.** Medium (directly about how live tickets get filled; still no live change off this note — Strategy Lab decides). Bundle with 136.
**Sources.** https://ssrn.com/abstract=7170178 ; https://ssrn.com/abstract=7194218

**Checked and skipped.** SSRN 5943554 (sports-betting tax incidence; policy), NBER w35845 (PredictIt; page blocked by cookie wall, political markets), SSRN 7087538 (CPI zero-price contracts; not sports), SSRN 6875520 (prediction markets as shadow financial markets; not sports pricing). Earlier same-night passes (10:23, 10:53, 11:29 PM PT) found nothing new.


### Scout pass 2026-12-02 ~12:35 AM PT (Firecrawl web search restricted to SSRN/NBER/arXiv/Sloan, 5 queries + 1 scrape; credits 48,886 at start)

**scout-2026-12-02-138 — VPIN-style "toxic flow" gate for Kalshi resting orders (extends 136/137).** Bartlett and O'Hara, "Adverse Selection in Prediction Markets: Evidence from Kalshi," SSRN 6615739 (Apr 16 2026; Stanford/Rock Center working paper; abstract scraped via Firecrawl). Quotes: "Using 41.6 million trades, we measure adverse selection in prediction markets. Adapting Kyle's λ and the Glosten-Harris decomposition..."; "traders systematically overbet YES in markets that predominantly settle NO, generating a behavioral surplus that cross-subsidizes adverse selection"; "Adapting the VPIN toxicity metric, we find that one-sided order flow predicts maker losses in single-name markets." Abstract does not say whether sports games count as "single-name"; the YES-overbet part overlaps Becker SSRN 7217640 (already logged).
**Claim (my framing).** A rolling one-sided-flow measure (VPIN: |buy volume - sell volume| / total over volume buckets, from Kalshi trade prints) in the minutes before we post a resting order predicts that the order, if filled, loses vs close. Gate: don't rest orders (or cross instead) when VPIN is in its top bucket.
**Data needed.** Kalshi trade prints (side/aggressor if available, else tick rule) for markets we traded, our order/fill logs, closing prices.
**Test.** Read-only, alongside 136/137. Compute VPIN over the last N volume buckets at each post time; regress resting-fill CLV on VPIN quintile; bootstrap CI; current season held out where n allows. Kill if top-vs-bottom quintile CLV difference CI includes 0.
**Expected (guess).** Guess: top-quintile VPIN fills worse; size unknown; sports markets may be less "single-name-like" than the paper's sample.
**Priority.** Low-medium (bundle with 136/137).
**Sources.** https://ssrn.com/abstract=6615739

**Checked and skipped.** Wolfers NCAA point shaving (already in research/literature), arXiv 2409.13528 (financial vs gambling markets comparison, general), SSRN 2199035 (online betting optimal pricing, theory), SSRN 3070329 (soccer betting efficiency), arXiv 2301.04001 (sports analytics overview).


### Scout pass 2026-12-02 ~1:25 AM PT (Firecrawl web search restricted to SSRN/NBER/arXiv/Sloan/SAGE, 6 queries + 3 scrapes; credits 48,743 at start)

**scout-2026-12-02-139 — Counter-evidence: Kalshi sports "optimism tax"/taker bleed may be just the fee (check before trusting Becker-style YES/NO ideas).** Curtin, "Zero Edge, Cheaply: Falsifying Three Retail Trading Theses on a Regulated Prediction Market Without Risking Capital," SSRN 7115858 (posted Jul 30 2026; 8 pages; abstract scraped via Firecrawl). Quotes: the "optimism tax" from prior Polymarket work "did not appear on the Kalshi markets where I could test it: 5.1 million sports trades across 660 settled markets priced efficiently at the open, and the apparent 'taker bleed' was, on inspection, just the 7% exchange fee." Also: an edge from "the Kalshi demo account, was an artifact of fictional demo prices and double-counted signals." Single independent author, small sample of markets; conflicts with Becker SSRN 7217640 (already logged), which used far more trades.
**Claim (my framing).** Any repo idea that leans on "YES underperforms NO" or a longshot discount on Kalshi sports (Becker-based entries) may vanish once the fee formula (about 0.07 x p x (1-p) per contract for takers, per the search snippet of this paper) is applied exactly and prices are measured at open vs at trade time.
**Data needed.** Kalshi sports trade history or our archived snapshots with settlement; Kalshi fee schedule as applied to our own fills.
**Test.** Read-only re-run of whichever repo test supports the YES/NO or longshot edge: (1) recompute returns net of the exact per-contract fee (rounded the way Kalshi rounds), (2) split by price measured at open vs at trade, (3) 2021+ with current season held out. Kill the YES/NO edge if the net-of-fee CI includes 0. Also confirm no backtest uses demo-environment prices.
**Expected (guess).** Guess: the edge shrinks a lot after exact fees; may survive only in the extreme price buckets.
**Priority.** Medium as a sanity check (cheap; guards against a false edge).
**Sources.** https://ssrn.com/abstract=7115858

**Checked and skipped.** SSRN 7254820 "Prediction Markets, Bayes and Kalshi" (now "under review or has been removed from SSRN", can't verify, not logged), IJSF 2020 NFL rest patterns/Thursday games 2002-2015 (Thursday rest covered in FACTORS_NFL_EFFECTS), NBER w13596 "Whoa, Nellie" college football conventional wisdom (title only; no clear betting test from snippet), Lezana 2026 soccer betting profits, political pairs trading arXiv 2609.22639, NHL goalie-pull and crowd-support papers (covered).


### Scout pass 2026-12-02 ~2:00 AM PT (Firecrawl web search restricted to SSRN/NBER/arXiv/Sloan/SAGE/T&F, 6 queries + 1 scrape; credits 48,665 at start)

**scout-2026-12-02-140 — Historical: CFB computer-ranking blend adds nothing to the closing spread; test it against the OPENING line instead (early-entry angle).** "College Football Rankings and Market Efficiency," Journal of Sports Economics, doi 10.1177/1527002505276724 (2005-era JSE; abstract scraped via Firecrawl; author not captured in the scrape). Quotes: "various college football ranking systems have useful independent information for predicting the outcomes of games. Optimal weights for the systems are estimated, and the use of these weights produces a predictive system that is more accurate than any of the individual systems." But "none of the systems, including the optimal combination, contains any useful information that is not in the final Las Vegas point spread." (Massey is credited for data in a footnote.)
**Claim (my framing).** The closing spread already absorbs the ranking blend, but our NCAAF entries are often placed early (Blaine's early-entry order). If a weighted blend of computer ratings (Massey composite, SP+, FPI, Sagarin-type) predicts the open-to-close move, it is an early-entry signal even though it adds nothing at close.
**Data needed.** NCAAF opening and closing spreads 2021+ (Odds API history), weekly computer ratings snapshotted before the opener (Massey composite archive), final margins.
**Test.** Current season held out. Fit blend weights on 2021-2024 vs final margin; then (1) regress (close - open) on (blend - open); (2) ATS at open and at close for blend-vs-open disagreements > 3 pts; bootstrap CI. Replicate the paper's null at close as a sanity check. Kill if (1) slope CI includes 0.
**Expected (guess).** Guess: small positive slope (books open near consensus ratings already); likely only bigger in early-season weeks and for low-profile games.
**Priority.** Low-medium (cheap with data we mostly have; CFB season nearly over, so it's for 2027 and bowls).
**Sources.** https://journals.sagepub.com/doi/10.1177/1527002505276724

**Checked and skipped.** JSE 2023 "Market Efficiency and Censoring Bias in College Football Gambling" (already in FINDINGS), JSE NHL underdog reexamination of Woodland and Woodland (Woodland already in FACTORS_NHL_EFFECTS), arXiv 2606.31675 settlement manipulation (not a pricing edge for us), SSRN 3035848 soccer margins/FLB (covered), NBA injury-insurance and TV-audience papers.


### Pass 2026-12-02 ~4:35 AM PT (Firecrawl search on SSRN/SAGE/T&F/Springer, 4 queries + 1 SSRN scrape; credits 48,367 at start)

**scout-2026-12-02-141 — Is our edge real or just miscalibration? Split Kalshi model-vs-price tests into "before trading starts" and "after trading starts" (Yushkov SSRN 7550440).** Extends the Rudd open/close taxonomy (FINDINGS ~line 373) with a new split by trading activity, a separate calibration check, and an encompassing test.
Source (SSRN abstract scraped): Yushkov, "Model Edge or Model Miscalibration? A Prospective Test on Polymarket Tennis" (rev. Nov 12 2026). Quotes: "A miscalibrated model also disagrees with a correct price, so the disagreement alone cannot show that the price is wrong." Data: "5,498 resolved markets, mostly lower-tier events" (Apr–Jun 2026, probabilities logged before play). "Calibration of the pre-match price is not rejected, while the live models are overconfident; a rebuilt model is calibrated but still ranks matches worse than the price. With the current price controlled, the models predict part of the price's movement a day before play, mostly where trading has not yet begun. Once it has, no added information about the outcome is detected ... the test cannot exclude an edge of about five per cent."
**Claim (my framing).** On Kalshi, our model's disagreement with the ask may be mostly our own overconfidence (we already know about the NBA 95%+ overconfidence). Any real value probably sits in freshly listed, untraded or thin markets, where the model predicts where the price will go, not the outcome itself. That would back early entry at listing for thin markets, and favor sizing off the price over sizing off the model once a market has traded.
**Data needed.** Our logged pre-game model probabilities with timestamps; Kalshi snapshots or trade history with per-market volume and first-trade time (repo listing_times data and our snapshot logs); settlement results; our fills.
**Test.** Current season held out, forward log only where no history exists. (1) Calibrate the model and the Kalshi price separately (reliability curves, calibration slope; overconfidence shows as a slope below 1). (2) Encompassing regression: outcome on logit(price) plus logit(model); is the model coefficient > 0? (3) Price-move regression: (later price − current price) on (model − current price), split by "no trades yet / under N contracts traded" vs "actively traded". (4) Fee-net ROI buying at the ask in each split. Kill if the model coefficient in (2) is ≤ 0 in both splits and (3) shows no slope before trading starts.
**Expected (guess).** Guess: model coefficient near 0 once a market is actively traded, and a positive price-move slope before trading starts. If so, put entries at listing and shrink the model toward the price after trading begins. Paper's numbers are tennis/Polymarket and don't transfer.
**Priority.** Medium (cheap, read-only, directly answers the Nov 25 early-entry question).
**Sources.** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7550440 (doi 10.2139/ssrn.7550440)

**Checked and skipped.** SSRN 7429198 (Dmochowski profit-bias identity), 6962380 (NBA spotlight labor allocation), 7296521 (Elo/implied vol/Kelly), 7551758 (Parshakov rink size): all already in repo. SSRN 5123102 and 6849500 aren't pricing papers.


### Pass 2026-12-02 ~7:10 AM PT (Firecrawl paper search: 22 queries incl. date-sorted since 2026-10-25 and two pre-2006 archive queries, 9 inspects, 2 news searches; credits 48,128 at start)

**scout-2026-12-02-142 — Small cohorts make our calibration errors look bigger than they are: bias-correct ECE/ICI before any calibration-based kill or promote call, and recalibrate with interpolated isotonic (Sadatsafavi et al. arXiv 2611.33846; Resin arXiv 2611.37445).** Method finding; complements #113 (selection-aware recalibration) and #123 (beta-transformed blend).
Sources (arXiv abstracts read via Firecrawl inspect):
(a) Sadatsafavi, Rezaeianzadeh & Sadatsafavi, "Simple, general strategies for correcting the upward bias of calibration summaries of prediction models" (arXiv 2611.33846, Nov 25 2026). Quotes: scalar summaries like the integrated calibration index (ICI) "tend to have a finite-sample upward bias, as they are based on the absolute value of an estimate whose sampling distribution can cross zero"; "the upward bias can be substantial, especially when the sample is small and the true ICI is close to zero"; "the Global Inversion method removed the most bias ... although it could slightly increase the mean absolute error if the bias was small." Applies to binary outcomes and quantile metrics (E50, E90).
(b) Resin, "Calibration in Context: A Case Study with Score Decompositions" (arXiv 2611.37445, Nov 27 2026). Quotes: "an exclusive focus on calibration error may lead to questionable conclusions when improvements in calibration come at the expense of a drastic decline in overall predictive performance"; "isotonic regression produces better overall recalibration results" than histogram binning; "A simple linear interpolation of the isotonic fit is shown to further improve predictive performance without loss of calibration." (Case study is image classifiers, not sports.)
**Claim (my framing).** Our Dec 1 rule is that rounds count only when they score a cohort. Those cohorts are small (tens to low hundreds of legs), so a binned ECE/ICI on them is biased upward, and a well-calibrated model can look miscalibrated. That can push us to kill or recalibrate things that are fine, or to over-shrink the NBA 95%+ bucket. Second: a recalibrator picked for lowest ECE can lose resolution (Brier/log-loss gets worse). Pick it on log loss or Brier with the Murphy reliability/resolution split, and try interpolated isotonic next to Platt/beta.
**Data needed.** Existing scored cohorts (model p, outcome, Kalshi close) already in the repo; the 2021+ historical leg sets used for calibrators.
**Test.** (1) Simulation check on our own data: resample a large calibrated 2021-24 leg set at cohort sizes n = 30, 60, 120, 250 and record raw ECE/ICI vs the full-sample value (this measures our bias directly, no paper numbers needed). (2) Recompute every recorded cohort's ECE/ICI with global-inversion bias correction and a bootstrap CI; list any past kill/promote/recalibrate call that flips. (3) Calibrator bake-off on 2021-24, current season held out: Platt vs beta vs isotonic vs linear-interpolated isotonic, scored on log loss, Brier reliability and resolution separately, not ECE alone. Kill if bias-corrected and raw ECE agree within the bootstrap CI at our cohort sizes and interpolated isotonic doesn't beat beta on held-out log loss.
**Expected (guess).** Guess: at n ≈ 50-100, raw binned ECE overstates error by a few points, enough that some "miscalibrated" flags are noise. Interpolated isotonic is probably about even with beta calibration (MODELING_METHODS row 9 already favors beta); its value is mainly avoiding isotonic's flat steps at the 90%+ end where our legs live.
**Priority.** Medium (cheap, read-only, changes how every cohort score is read; no live change until a preregistered rescoring).
**Sources.** https://arxiv.org/abs/2611.33846 ; https://arxiv.org/abs/2611.37445

**Checked and skipped (already in repo or no edge).** arXiv 2503.16470 (Sugawara & Mori, OU herding model of JRA win odds) — same idea as the logged negative-autocorrelation/reversal entries (Simon 2025, FINDINGS ~line 519). Griffith 1949 "Odds adjustments by American horse-race bettors" (pmid 18144658) — already in research/literature. PMC13499730 (NBA load management vs injury) — already in FACTORS_NBA_EFFECTS. Sportsbook-promotions/parlay paper (pmid 42832005) — promotions idea already logged. arXiv 2601.01706 (law of one price across prediction markets) — cross-platform arbitrage already covered (Moulinier SSRN 7170178). arXiv 2611.41626 (rare-event AMM) — crypto venue design, no Kalshi angle. arXiv 2611.41124 (soccer shooting policy) — not a betting edge.
**Slate note (not verified with official reports).** News search shows Tyrese Haliburton left Pacers–Cavaliers in the 2nd half Dec 1, and a Cade Cunningham knee item for Grizzlies–Pistons. Check the official NBA injury PDF before any leg; no research/availability/2026-12-02.md existed at 7:05 AM PT.


### Pass 2026-12-02 ~8:30 AM PT (Firecrawl paper search: 7 queries incl. one pre-1996 archive query, 2 inspects; credits ~48.1k)

**scout-2026-12-02-143 — Weight model vs Kalshi price by liquidity regime: regime-gated affine pool, shrunk to a global fit and recalibrated chronologically (Tiwari, Bandaru & Ji, arXiv 2609.12101).** Method that implements the split proposed in #141 (Yushkov) and gives #123 (beta-transformed pool) a concrete estimator. Not a new market claim on its own.
Source (arXiv abstract read via Firecrawl inspect): "When Do Language Models Add Value? Relative Competence in Hybrid Event Forecasting" (arXiv 2609.12101, Sep 2026). Quotes: "a less accurate model may still improve the existing forecast"; they "derive the population gain from regime-specific affine pooling" and "introduce a competence gate that estimates source weights from resolved outcomes, shrinks regime-specific estimates toward a global solution, and chronologically recalibrates the pooled forecast." Results: on "4,974 resolved binary questions", the best standalone model had "24.94% higher Brier loss than the calibrated external forecast, yet the gate improves that reference by 3.35% (95% CI, 1.80 to 4.90%)", with "larger corrections in thinner markets and forecasting crowds and smaller corrections in higher-participation settings." (Their second source is an LLM; ours would be our stats model. The method doesn't care which.)
**Claim (my framing).** Our model can lose to the Kalshi price on its own and still improve it, if it's blended with weights that depend on the market's regime. Expect the model to get real weight in thin, freshly listed or untraded legs (props, alt rungs, CBB/CFB) and close to zero in liquid NFL/NBA game lines. One global blend weight probably washes this out.
**Data needed.** Timestamped model p and the Kalshi mid/ask at decision time; regime tags (volume or open interest bucket, minutes since listing, sport × market type, spread width); settlements.
**Test.** 2021+ book closes as the stand-in where Kalshi history is thin, with Kalshi snapshots for 2025-26; current season held out. Fit p_pool = a_r + b_r·price + c_r·model per regime r, shrunk toward the global (a, b, c) and refit chronologically (rolling, no lookahead). Compare held-out Brier and log loss vs (i) price alone, (ii) one global pool, (iii) #123's beta pool. Then check fee-net ROI of legs where p_pool beats the ask. Kill if the regime-gated pool doesn't beat the global pool's held-out Brier with a CI that excludes 0, or if c_r ≈ 0 in every regime.
**Expected (guess).** Guess: c_r is materially above 0 only in thin or untraded regimes. Overall Brier gain over the price is small (paper got 3.35% in a different domain; don't transfer that number).
**Priority.** Medium (read-only; it's the estimator #141 and #123 both need).
**Sources.** https://arxiv.org/abs/2609.12101

**Checked and skipped.** PMC12671482 (Kiriazis et al., lineup-independent Bayesian rebounding, JQAS) — close to rebound-chance in IDEA_QUEUE and #116 role-similarity; no market angle. Drift-detection papers (arXiv 2611.37631, 2503.06606), forecast-aggregation papers (2401.17743, 2412.09430), and the pre-1996 psych/gambling papers (pmid 4034837 etc.) — general or already covered.

### Pass 2026-12-02 ~11:45 AM PT (Firecrawl paper search: 24 queries across Kelly/sizing, microstructure, NBA/NHL/NFL/CFB/CBB, refs, totals; 3 inspects; Daily Faceoff scrape; credits 47,727 at start)
No brand-new hypothesis this pass. Two addenda to existing ones, both from abstracts read via Firecrawl research search/inspect.

**Addendum to #110 (Polymarket expert-wallet signal): wallet informativeness persists.** Zhai, D. (2026), "Public Trader Identity: Adverse Selection and Return Predictability," arXiv 2608.04373. Not sports (a decentralized exchange with public wallets), but it tests the exact premise #110 needs. Abstract: "informativeness is a persistent wallet attribute. Wallets ranked by the price movement following their aggressive orders retain that ordering across adjacent ten-day windows, with a rank correlation of 0.52." Adding top-ranked wallets' live activity "raises the out-of-sample R2 for one-second returns to 12.31%, a 13.2% gain (t = 9.2) that is 1.6 times the largest of 200 activity-matched placebo cohorts." Use for #110: (1) rank Polymarket sports wallets by post-trade price move (markout), not by P&L, since markout needs fewer settled bets; (2) check rank persistence across adjacent windows before building any signal (kill #110 early if sports-wallet rank correlation is near 0); (3) copy the placebo design: compare the top cohort to activity-matched random wallet cohorts. Their one-second horizon and numbers don't transfer to us (that's a guess about transfer, not a result).
Source: https://arxiv.org/abs/2608.04373

**Addendum to #125 (sizing rules under a daily cap): add a finite-horizon quantile objective.** Long, C.D. (2026), "Exact Finite-Horizon Quantile Kelly for Repeated Multi-Outcome Events," arXiv 2604.17577. Abstract: for repeated wagers over a horizon n, "every fixed upper quantile of terminal wealth is a positively homogeneous piecewise-monomial function," the problem "decomposes into finitely many shadow-Kelly subproblems," and maximizers "converge to the Kelly wealth profile" as n grows. Use for #125: add one more arm that picks the stake fraction to maximize the 25th-percentile (and median) bankroll after the next N tickets (N = 50/100/200), not expected log growth. Score on replayed held-out tickets alongside 1/4 and 1/8 Kelly and flat $. Expected (guess): at short horizons it lands below full Kelly, near the fractional-Kelly arms; it matters more for big-payout parlays, where the median and expectation are far apart. Low priority. Moot while the bankroll is below the $1 minimum stake.
Source: https://arxiv.org/abs/2604.17577

**Checked and skipped.** arXiv 2112.14649 (Stephen, Yep & Fain, NBA cross-game fatigue "minimal"; fatigue/B2B lanes already exist, so this is a skeptic prior only), JSC 2025 Pinzone et al. NFL relative rest (FACTORS_NFL already has relative-rest rows; only a truncated abstract available), arXiv 2610.06412 (Polymarket trade-signing; Kalshi prints carry taker side), PMC13588525 (NBA pace flattened after the 2018-19 14-second reset; pace-trend work already in repo), arXiv 2606.05882 / 2605.10486 (agent-based market making, leveraged event-contract regulation; no testable angle), 1902.10067 (NBA win vs cover since 1990; no usable method). No historical source mined this pass.
**Slate check (not a hypothesis).** Official NBA injury report 12/02/26 2:30 PM ET: IND@ATL Pacers Haliburton, McConnell, Furphy OUT; DEN@PHI Embiid OUT, Christian Braun (DEN) questionable (illness); OKC Holmgren OUT. Daily Faceoff 12/2: 3 of 6 starters confirmed at scrape time (e.g. MTL Fowler confirmed, PIT Silovs confirmed, TBL Vasilevskiy likely).


### Pass 2026-12-02 ~9:30 PM PT (NCAAB travel/rest/coaching sweep: free web search/fetch, 1 Firecrawl scrape; credits 46,820 at start)

**scout-2026-12-02-144 — NCAAB rest differential: bet/model the team that had 2+ days off vs an opponent that played the day before (College Hoops Lab walk-forward table)**

**Claim.** One third-party site reports that, of 21 NCAAB situational rules fit on 2020-21 to 2023-24 and judged on 2024-25 onward, only one held up: the team with 2+ days off vs an opponent that played yesterday (any site) covered 266-231 (53.5%) in-sample and 180-142 (55.9%) unseen. Other rest rules, such as home or road team with 3+ more days of rest, showed no edge. Our model has no rest feature.
**Data needed.** data/cbb/schedule_2024..2027.parquet (start_date, home_id, away_id, neutral_site, status), data/cbb/closing_lines.parquet (spread + odds, 2024-2026 plus 2027 so far), games.parquet final scores, features.parquet model margin
**Test.** Preregister: gap = calendar days between a team's consecutive D-I games (use ET date of start_date). Flag A = team with gap>=3 (2+ days off) vs opponent with gap=1 (played the previous day). Outcomes: (a) ATS of the rested side vs the closing spread at actual odds, vs 52.38% break-even; (b) OLS of (actual margin - closing margin) on rest-gap difference (clipped) with home/neutral/conference controls and team-clustered SEs; (c) the same on (actual margin - our model margin) to see if the feature is worth adding to the model. Fit 2024-2026, hold out 2026-27 only. Report by season and home/neutral/road. Count the number of rest definitions tried and deflate. Kill if pooled 2024-2026 ATS CI includes 50% or the sign flips across seasons, or if the effect vanishes once opponent-rest 0 days is split from 1 day. Also run the common-sense null: 3+ days vs 2 days (source says no edge).
**Expected (guess).** Guess: at most +0.5 to +1 point vs the close, ATS 51-53% in the flagged subset; the source's 55.9% is likely inflated by selection from 21 tried rules. Skeptic prior: BT Powerhouse (2018, 67 Big Ten games) found results close to KenPom expectation at every rest length.
**Priority.** medium. Related: #08 CBB-NOV-TEMPO-TOTALS; #59 CBB-FINALS-WEEK-SHOOTING-UNDERS; #58 low-visibility games; NBA B2B lanes.
**Sources.** https://www.apexgrades.app/cbb/systems ; https://www.btpowerhouse.com/2018/1/29/16941972/does-rest-matter-big-ten-basketball-1-29-advanced-stats-check-in ; https://doi.org/10.1093/sleep/20.5.366
**Verified.** College Hoops Lab page fetched and table read 2026-12-02 (third-party site, FanDuel or best-available lines, not peer-reviewed; 1 of 21 rules passed so selection risk). BT Powerhouse page read. Sleep 1997 NBA abstract read via search result only (peak performance at 3 days between games). Our data coverage checked locally: closing lines 5.4k to 5.8k games per season 2024-2026, 1.4k in 2027 so far. Not re-run on our data.

**scout-2026-12-02-145 — NCAAB travel: eastbound time-zone crossings and the ~150-mile "home region" cut-off vs the close; conference realignment makes cross-country league games common (Clay, Bro & Clay; Williams thesis as null)**

**Claim.** Clay, Bro & Clay (Winthrop Intelligence, Feb 17 2014; 3,296 team performances in 1,648 NCAA tournament games, 1985/86 to 2010/11) report that traveling east across time zones lowers win odds (odds ratio 0.861, p=0.019), westward is not significant (0.937), and traveling more than 150 miles from home gives odds 0.664, while elevation and temperature changes are not significant. Their controls are seed, not the betting line. An Allegheny College senior thesis (Trey Williams, Apr 2025; 327 tournament games 2008-09 to 2012-13) regressed score differential on travel differences while controlling for the spread and found no evidence that miles traveled are mispriced, with weak evidence for time zones in one totals model (about 3 fewer points per extra zone crossed, one model only). So the question for us is whether the CLOSE already prices it.
**Data needed.** schedule_*.parquet venue_address_city/state + neutral_site + start_date; each team's home venue city (mode of its home games); city lat/long (US Census 2023 Gazetteer places file, free); a city-to-time-zone map; closing_lines.parquet; games.parquet scores
**Test.** Preregister features per team per game: miles from home venue city to game venue city (haversine), signed time zones crossed (east positive), body-clock tip hour (tip time converted to the team's home clock), previous-game city (road-trip leg), and a >150-mile flag. Outcomes: margin residual vs the closing spread and total residual vs closing total. Run (1) neutral-site games (about 700-770 per season): difference in miles and in eastward zones between the two teams; (2) true road games crossing >=2 zones, by conference alignment era (2024 onward vs 2023); (3) interaction: eastward crossing x body-clock tip before 12:00. Discovery 2024-2026, hold out 2026-27 only; cluster by team; report N per cell; don't fit more than these cells. Kill if the 95% CI of every preregistered coefficient includes 0 or the pooled effect is below 0.5 point. This extends #118 (relative closeness at neutral sites); don't double count that signal.
**Expected (guess).** Guess: priced, near 0 vs the close for miles; a small eastward penalty (a point or less) only in early-tip, long-haul spots. Totals effect, if any, is a guess from one thesis model and should be treated as noise unless it replicates.
**Priority.** low-medium. Related: #118 relative home-court at neutral sites (Carter 2015); #23 CBB-TRAVEL-DISTANCE-COMPUTER-GROUP; #48 NHL travel/time zone; #129 circadian alignment (NHL).
**Sources.** https://msu-prod.dotcdn.io/csus/uploads/458/49149/How_Does_Travel_Affect_NCAA_Basketball_Outcomes__-_Winthrop_Intelligence.pdf ; https://dspace.allegheny.edu/server/api/core/bitstreams/502a0e7a-5a06-4c70-81aa-d6e432db99f8/content ; https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2023_Gazetteer/2023_Gaz_place_national.zip
**Verified.** Winthrop PDF downloaded and numbers read from the text (Table 1: east OR .861 p .019, west OR .937 p .257, 150+ mi OR .664). Allegheny PDF downloaded and read (regression controls for the home spread; abstract states no statistical evidence for miles). Both are old-sample, one is an undergraduate thesis. Census gazetteer download tested (200, lat/long columns present). The conference-realignment claim is my own inference for the data to show, not from a source. Not run on our data.

**scout-2026-12-02-146 — NCAAB new-head-coach tempo: shrink carried-over team tempo toward the coach's own history or the D-I mean, then check totals (KenPom "Change of pace"; Three-Man-Weave as in-sample colour)**

**Claim.** KenPom (Jan 19 2016) says his preseason tempo prediction was primarily based on the head coach's history (up to five seasons) and, for new head coaches, regressed the team's previous season pretty heavily back toward the D-I average; he reports an average tempo prediction error of about 1.7 possessions. Our CBB model carries tempo at 65% of last season for every team and has no coach-change effect (research/cbb/REPORT.md says so). Three-Man-Weave (Dec 6 2018) counted overs/unders on teams whose tempo changed most, and for the coaching-change subset reported 34-18-1 overs (65.4%) and 19-28 unders (59.6%), but those teams were picked after the tempo move happened, so that is hindsight, not evidence of an edge.
**Data needed.** Head coach id per team-season from ESPN core API (public GET, tested: .../seasons/2027/teams/150/coaches returns one coach id; /seasons/{yr}/coaches/{id} returns name); games.parquet tempo/possessions; features.parquet predicted_tempo; closing totals. Join key: ESPN team id + season. Sports-Reference coach pages (plain GET returns 200; rate limit applies) can fill a coach's prior-team tempo history.
**Test.** Preregister: new-coach flag = head coach id differs from the prior season's. Compare, for seasons 2024-2026 (fit) and first 10 games of each season: (a) mean and mean absolute value of (actual tempo - predicted_tempo) for new-coach vs same-coach teams; (b) closing total residual (actual total - closing total) by the sign of the coach's tempo change vs team's prior-season tempo, using the coach's own prior-team tempo where he has D-I history; (c) out-of-sample MAE of three tempo priors: 65% carry (current), coach-history prior, D-I mean shrink for new coaches. Hold out 2026-27 only. Kill if new-coach MAE is not larger than same-coach MAE, or the coach-history prior does not beat the 65% carry on MAE with a CI that excludes 0, or the closing-total residual shows no pattern. If it survives, any model change goes through Codex, not live gates.
**Expected (guess).** Guess: new-coach teams have a larger tempo error (KenPom's own approach implies a bigger miss), but the closing total probably prices most of it after the first handful of games; any residual is concentrated in the first 5-10 games and in low-major games.
**Priority.** medium. Related: #08 CBB-NOV-TEMPO-TOTALS; #54 MIDSEASON-COACH-CHANGE-MARKET-LAG (NBA/NHL/CFB); #133 league pace trend (NBA).
**Sources.** https://kenpom.com/blog/change-of-pace/ ; https://www.three-man-weave.com/3mw/new-coach-new-pace ; https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/seasons/2027/teams/150/coaches
**Verified.** KenPom blog page fetched and read; Three-Man-Weave page fetched and the 34-18-1 and 19-28 numbers read (they are selected in hindsight). ESPN core coaches endpoint tested live 2026-12-02 (Duke 2027 returns a coach id; the endpoint's experience field returned 0 for that coach, so I don't trust that field). research/cbb/REPORT.md read for the 65% carry statement. Not run on our data.

**scout-2026-12-02-147 — NCAAB roster-continuity effect may be shrinking in the portal era: refit our 40%+40%xreturning-minutes carry-over by season (Pitts & Evans 2026 MDE; Miyakawa May 2026)**

**Claim.** Pitts & Evans (Managerial and Decision Economics, published Sep 6 2026; 2021-22 to 2024-25) find that more lost minutes/points from departed players lowers average point margin, with no inverted U, so even low turnover hurts. Evan Miyakawa (May 1 2026) reports the average high-major team gave about 31-32% of its minutes to returners in 2026 (about 50% two years earlier) and says that after 2026 there is no longer enough evidence that high-majors should prioritize retention, though every 2026 Final Four team was above the median. These two point different ways on whether continuity still carries weight. Our model carries last season's ratings forward at 40% + 40% x returning-minute share, a fixed formula fit in earlier seasons.
**Data needed.** data/cbb/roster_continuity_2027.csv and roster_continuity_snapshots.json (as-of only, never backfill), features.parquet (home/away_continuity, home/away_prior_games), ratings.csv, closing_lines.parquet, games.parquet
**Test.** Preregister: for each season 2024, 2025, 2026 (and 2027 so far), regress (actual margin - model margin) and (actual margin - closing margin) on (home_continuity - away_continuity), interacted with a game-number bucket (games 1-5, 6-12, 13+), with team-clustered SEs, split high-major vs rest by a fixed conference list written down first. Also refit the carry-over weights a and b in (a + b x continuity) on 2024-2025 games and score on 2026, then on 2026-27 only as the hold-out. Kill if continuity coefficient CIs include 0 in every season and bucket, or if the 2026 slope is not below the 2024 slope; if both hold, no model change. A downward-trending slope with a CI-clear 2026 gap would justify lowering b for the 2026-27 early season.
**Expected (guess).** Guess: the continuity slope on margin vs the close is small and positive in the early games and fades by game 13; whether it fell between 2024 and 2026 is the open question. Miyakawa's claim is from his own ratings and I did not see his data tables, so don't treat it as a measured coefficient.
**Priority.** medium. Related: #32 CBB-EARLY-RETURNING-STARTERS-DOG; #100 KenPom no injury adjustment; MODELING_METHODS carry-over row.
**Sources.** https://doi.org/10.1002/mde.70154 ; https://blog.evanmiya.com/p/does-roster-retention-still-matter
**Verified.** Pitts & Evans abstract read via Crossref API (authors Pitts, Evans; issued 2026-09-06). Miyakawa post fetched and the quoted numbers and conclusion read. Our carry-over formula read from research/cbb/REPORT.md line 30. Not run on our data; the post's tables and charts were not visible in the text I read.

**scout-2026-12-02-148 — NCAAB holiday/exam-break home games: empty buildings and long layoffs (practitioner claim, no data in source; testable with our attendance and schedule columns)**

**Claim.** A betting-education article (Bang the Over) says that home games played over the holiday break, with students away, lose a meaningful share of home-court advantage while pricing applies the same home-court value in December as in February, and that teams back from an exam layoff of a week or more start slowly with shooting hit first. The article gives no numbers, so this is a hypothesis, not a finding.
**Data needed.** schedule_*.parquet (attendance, start_date, home_id, neutral_site), closing_lines.parquet, games.parquet; academic-calendar window defined as Dec 18 to Jan 2 (fixed in advance)
**Test.** Preregister: home (non-neutral) games Dec 18-Jan 2 vs the same teams' other non-conference home games in Nov and Jan 3+. Outcomes: attendance relative to the team's own median home attendance; home margin residual vs the close; total residual vs the close. Second split: team with >=7 days since its last game vs opponent with <=3, same outcomes. Fit 2024-2026, hold out 2026-27 only. Attendance is 0 for unplayed games and may be missing for some, so drop zeros and report coverage. Kill if attendance is not lower in the window, or if the margin residual's CI includes 0 and the effect is under 0.5 point.
**Expected (guess).** Guess: attendance drops in the window but the close already adjusts; any residual small and concentrated in a few low-major home teams. Low priority.
**Priority.** low. Related: #59 CBB-FINALS-WEEK-SHOOTING-UNDERS; #144 rest differential.
**Sources.** https://bangtheover.com/college-basketball-situational-handicapping-rest-travel-and-the-spots-the-market-misses/
**Verified.** Article read via search result text only; no data, authors' claims unverified. Our schedule attendance column exists (about 94-95% of games have attendance > 0 in 2025 and 2026). Not run on our data.

**Checked and skipped (no new hypothesis).** Benz (NESSIS 2019; 10,409 NCAA D-I games 2016-17 and 2017-18) reports teams do 1.5-2.2 points better in the 5 minutes after a called timeout than before, but arXiv 2009.06750 (Assis, Assuncao, Vaz-De-Melo, NBA play-by-play, abstract read) concludes timeout effects are regression to the mean; so don't build a live timeout-momentum feature without a mean-reversion control. Clay & Clay (2014, Int. J. Performance Analysis in Sport) on NCAA player rotation depth: only the opening sentence of the abstract was readable (coaches differ in how they use rotation), so I can't state its finding; unverified lead. Carter 2015 relative home-court is already #118. Barttorvik pages return a JavaScript browser check to plain fetches (not scrapable with curl). Full source notes: research/web_scout/NCAAB_TRAVEL_REST_COACHING_2026-12-02.md.

### Pass 2026-12-02 ~10:55 PM PT (Blaine's all-night order: equations, psychology, strategy. Free fetches (curl: Silver Bulletin, KenPom blog, arXiv abs, ESPN API) plus 6 Firecrawl searches and 1 scrape; credits 46,774 at start; batch 1 = #149-160)

**scout-2026-12-02-149 — COOPER (Silver Bulletin) rating rules: linear margin with a win bonus (about 6 points) and a per-game impact weight; our CBB ridge weights every game equally**

**Claim.** Nate Silver (Silver Bulletin, Mar 10 2026, updated Mar 15 2026) describes COOPER, his college basketball rating system: (1) margin is used linearly with no diminishing returns, because teams ease off once ahead, so the final score can understate the real gap; (2) winning is worth about 6 points of margin, but this bonus is compared with the prior win probability, so it barely moves a heavy favorite and moves a lot for an upset or a close win; a team can even lose rating after a narrow win if it badly underachieved; (3) every game has an 'impact factor': games projected to be lopsided count less, conference games and NCAA tournament games count more; (4) K-factor 55, up to 2x (110) for early-season games, decaying to about game 15; 1 point is about 28.5 Elo points (the older SBCB used 27). Silver publishes no accuracy numbers for these choices ('predictive accuracy is what we're after'), so they are design choices, not proven gains. Our model (research/cbb/model.py, cbb_efficiency_v1) is a ridge fit of per-100-possession efficiency where every game has weight 1, with no impact weight, no win term and no recency weight.
**Data needed.** research/cbb/model.py ratings fit; data/cbb/games.parquet (scores, possessions, neutral), features.parquet (pre-game predictions), oos_predictions.parquet and oos_contracts.parquet (frozen folds 2024-25, 2025-26), conference flag from teams/schedule files
**Test.** Preregister three definitions only (so the number of tries is fixed): (a) game weight w = 1/(1 + c*|pregame margin|/sd) with c in {0.5, 1.0} (lopsided games down-weighted); (b) conference games x1.25 vs non-conference x1.0; (c) both. Do not change any other part of the fit. Re-run the walk-forward ratings on a copy of the model, same calibrator. Score: log loss and Brier of home-win probability, margin MAE, and log loss restricted to games where the model's P(favorite) >= 0.80 (our leg zone). Fit 2024-2026 walk-forward; hold out 2026-27 only. Kill if the >=0.80 bin log loss does not improve by at least 0.002 versus the baseline in both 2025 and 2026 folds, or if it worsens on 2026-27. A win-bonus term is a secondary test only (our target is points per possession, so a win bonus is not a natural fit).
**Expected (guess).** Guess: small gain overall; the weighting mainly protects ratings from garbage-time and blowout noise, which matters most for the heavy-favorite legs where a rating overshoot turns directly into overconfidence. Effect size unknown until run.
**Priority.** medium. Related: #62 SCORE-DRIVEN-RATING-UPDATE; #105 TEAM-PLAY-UP-DOWN-COEFFICIENT; #150; #151.
**Sources.** https://www.natesilver.net/p/introducing-cooper-silver-bulletins ; https://www.natesilver.net/p/sbcb-methodology ; research/cbb/model.py (ratings fit, lines ~130-150)
**Verified.** Silver Bulletin COOPER post fetched with curl on 2026-12-02 and the quoted rules read in the text (linear margin, ~6-point win bonus, impact factor, K 55 up to 110 until about game 15, 28.5 Elo per point). Our code read directly: ridge via lsqr, no game weights. No accuracy numbers were published by Silver; none claimed here.

**scout-2026-12-02-150 — Win-probability sigma should depend on lopsidedness, conference vs non-conference, and scoring environment, with slightly fat tails (COOPER); ours is one normal sigma per two groups**

**Claim.** Silver (COOPER, added Mar 14 2026) says COOPER and his tournament model get win probability by forecasting a game score plus a standard error; the standard error is higher in lopsided matchups and in 'low stakes' non-conference games, the distribution is 'slightly fat-tailed', and higher-scoring games carry more variance (marginal point matters more where points are scarce; his example is that a 90-80 favorite wins less often than a 65-55 favorite). No numbers given. Our production calibration (data/cbb/production_calibration.json, trained 2024-2026, n=18,835 games) uses a NORMAL distribution with margin sd 15.72 for games where min team games < 5 (n=4,107) and 11.83 otherwise (n=14,728); total sd 18.31 and 16.88. So the same sigma applies to a 3-point and a 20-point favorite, to conference and non-conference games, and to slow and fast games. If sigma really grows with |margin|, our P for big favorites is too high, exactly in the P >= 0.80 zone.
**Data needed.** data/cbb/oos_predictions.parquet and oos_contracts.parquet (frozen predictions with margin and total), games.parquet (tempo, possessions), schedule_*.parquet (conference_competition flag), production_calibration.json
**Test.** Model residual = actual margin - calibrated mean margin. Fit log|residual| (or a Gaussian/student-t MLE) = a + b*|mean margin| + c*nonconference + d*(predicted total - league avg) + e*early_flag; sigma(x)=exp(a+b|mu|+...); p = F_nu(mu / sigma(x)). Compare with the current 2-group normal on log loss and on a reliability table for predicted P in [0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,1] with Wilson 95% intervals, ML and spread contracts separately. Fit 2024-2026 walk-forward; hold out 2026-27 only. Also report the t degrees of freedom MLE. Kill if the tail bins' observed minus predicted gap does not shrink in 2025 and 2026 folds, or if 2026-27 is worse.
**Expected (guess).** Guess: sigma rises with |margin| (the COOPER claim), making current P too high for 12+ point favorites by a few points; this is the single most direct fix for overconfident top-bin legs. Direction is the open question; do not assume it.
**Priority.** high. Related: #73 CBB-INFO-TIER-RESIDUAL-SIGMA; #86 NBA-FAT-TAIL-PATHS-SAFE-LEGS; #96 CBB-ML-FLB-HEAVY-FAVORITE; #08 CBB-NOV-TEMPO-TOTALS.
**Sources.** https://www.natesilver.net/p/introducing-cooper-silver-bulletins ; data/cbb/production_calibration.json
**Verified.** COOPER text read (standard error higher in lopsided and low-stakes games; fat tails; high scoring = more variance). Our sigmas (15.72 early n=4,107; 11.83 regular n=14,728) read directly from data/cbb/production_calibration.json and research/cbb/model.py (gt_probability uses norm.sf). Nothing run yet.

**scout-2026-12-02-151 — Season-start prior: shrink toward the team's conference mean and tune the prior weight (COOPER reverts 30% toward the conference mean; K x2 until about game 15); ours shrinks toward the D-I mean with weight of 8 games and the calibrator slope is 1.49**

**Claim.** COOPER keeps 70% of last season's rating (men) and reverts the other 30% toward the mean of the team's CONFERENCE, not the global mean; a team that changes conference uses its new conference; K doubles early and decays to about game 15 (Silver). Our model (research/cbb/model.py) sets prior = previous rating x (0.40 + 0.40 x returning-minutes share) shrunk to 0 (D-I average), with ridge prior weight sqrt(8) (about 8 games). Its production calibrator slope on the raw margin is 1.49 (data/cbb/production_calibration.json), i.e. raw margins are about one third too compressed (the raw margin is possession-scaled, so other causes are possible), and early-season (<5 games) residual sd is 15.72 vs 11.83 later. Both suggest the prior is too heavy or aimed at the wrong target in the first weeks. This is a different angle from #147 (continuity drift).
**Data needed.** data/cbb/games.parquet, features.parquet (home/away_prior_games, continuity), ratings.csv, roster_continuity_snapshots.json (as-of only), conference membership by season (schedule or team files), production_calibration.json
**Test.** Three preregistered changes on a model copy, each alone: (a) shrink target = conference mean rating of last season (min 5 teams) instead of D-I mean; (b) prior_games in {4, 8, 12, 16}; (c) refit the affine calibrator and report whether slope moves toward 1.0. Score margin MAE and log loss for games 1-15 per team, plus the P >= 0.80 bin reliability. Fit 2024-2026 walk-forward; hold out 2026-27 only. Kill if no variant beats baseline on games 1-15 in both 2025 and 2026 folds, or if it hurts 2026-27. Report number of variants tried (6).
**Expected (guess).** Guess: the conference-mean target helps low-major teams that lose a lot of talent; changing prior weight changes the slope toward 1. Small effects; matters most in November when many Kalshi CBB legs appear.
**Priority.** medium. Related: #147 roster-continuity drift; #146 new-coach tempo; #100 KenPom no injury adjustment.
**Sources.** https://www.natesilver.net/p/introducing-cooper-silver-bulletins ; research/cbb/model.py ; data/cbb/production_calibration.json
**Verified.** COOPER 30% reversion toward conference mean and K schedule read in the text. Our retention formula, prior weight sqrt(8), and slope 1.49 read from model.py and production_calibration.json. No test run.

**scout-2026-12-02-152 — Pre-game injury uncertainty should be a MIXTURE (in vs out), not a fractional mean shift; for a favorite the mixture probability is lower than the plug-in (derived)**

**Claim.** COOPER's tournament model treats an injury probability as a draw: a player listed at 80% plays in 80% of simulations and is fully out in the other 20%; Silver says the old way (subtract 20% of the injury penalty) was replaced and that the new draw method can slightly lower advancement odds for strong teams dealing with injuries. Silver also says top college players can move the margin by 7-10 points versus a replacement, with a team-specific replacement level (a scrub at Duke is better than one at a weak team). DERIVED by me (not in the source): with margin ~ N(mu, sigma), P(win) = Phi(mu/sigma) is concave for mu > 0, so q*Phi(mu_in/s) + (1-q)*Phi(mu_out/s) <= Phi((q*mu_in + (1-q)*mu_out)/s) (Jensen). Numeric check at sigma = 11.8: mu_in=12, mu_out=5, q=0.8 gives mixture 0.8092 vs plug-in 0.8155 (gap 0.63 pp); q=0.5 gives 0.7548 vs 0.7643 (0.96 pp); mu_in=16, mu_out=8, q=0.7 gives 0.8640 vs 0.8755 (1.15 pp). Per leg the gap is about 0.5-1 pp; across a 20-leg ticket it compounds to roughly 10-20% too high a joint probability if every leg uses the plug-in.
**Data needed.** Per-leg injury status and designation at decision time (we log injury checks; NBA official PDFs, NCAAB data thin per #101), team margin with and without the player (needs lineup splits), base rates of play by designation from our own history; research/scout/ncaab_injury_sample.jsonl is only a sample
**Test.** Step 1 (math only): for each real or paper leg already logged with a questionable key player, recompute P both ways using the existing mean margin shift and the same sigma; report the difference. Step 2 (needs data): estimate q by designation (Questionable/Doubtful/GTD) from our own injury archive, then check calibration of mixture vs plug-in on settled legs with a Q/GTD tag. Fit 2024-2026 walk-forward; hold out 2026-27 only. Kill if there are fewer than 100 settled tagged legs in 2026-27 (then just keep the mixture rule as a conservative haircut) or if the plug-in is better calibrated on them.
**Expected (guess).** Expected: 0.5-1.2 pp lower P per affected favorite leg (derived under a normal model, assumes our sigma is right); small per leg but it compounds in 20+ leg tickets and it moves the highest-P legs the most. Not a betting edge by itself; it is a calibration haircut.
**Priority.** high. Related: #74 WEAK-VS-STRONG-NEWS-REACTION; #81 LINEUP-RAPM-INJURY-ADJUSTMENT; #100; #101; #104.
**Sources.** https://www.natesilver.net/p/introducing-cooper-silver-bulletins
**Verified.** Silver's footnote 11 and the injury section read in the fetched page (80% -> in 80% of sims or out; 7-10 point star impact; replacement estimated from players with 5 MPG or less). Jensen/concavity gap computed by me with scipy norm at sigma 11.8 (my own example numbers, not data).

**scout-2026-12-02-153 — KenPom offense-vs-defense control: opponent 3P% allowed carries little signal (offense has 83% control, range 76-97% by season), so shrink defensive 3P% toward the mean in matchup features**

**Claim.** Pomeroy (Dec 3 2015 summary of a 14-post series, ten seasons 2006-2015) estimates how much of a team's game-level stat is controlled by the offense vs the defense. Offense control: FT% 98%, average possession length 86%, 3P% 83% (season values 76 to 97, HCA +0.7), offensive rebound % 73%, 3PA% 71%, assist rate 71%, points per possession 64%, non-steal TO% 59%, 2P% 50%, TO% 49%, FT rate 36%, steals 30%, blocks 15%. Defense has the most absolute control over blocks, points per possession and 3PA%; the least over opponent 3P% and FT%. He also notes three-point shooting has a lot of game-level random variance and that good 3-point defenses tend to be good 2-point defenses (shot-selection confound). Our efficiency model (research/cbb/model.py) uses points per 100 possessions only, so shooting luck on both sides of each game stays inside the rating.
**Data needed.** data/cbb/team_box_*.parquet (3PM, 3PA, FGM, FGA, FTM, FTA, TO, ORB per team-game), games.parquet, closing_lines.parquet, oos_predictions.parquet
**Test.** Build opponent-adjusted team offense and defense by factor from team_box with the as-of-date only. Test A (ratings): replace the defense's 3P% allowed with D-I mean + 0.17*(team value - mean) (the 17% defense share) and shrink further by sample size (attempts-weighted); refit the efficiency rating from the adjusted per-possession points and compare margin and total residuals vs the unadjusted model. Test B (totals): regress total residual vs closing total on (opponent 3P%D shrunk) and (3P%D raw); the shrunk version should carry the signal if the claim holds. Fit 2024-2026 walk-forward; hold out 2026-27 only. Kill if neither lowers margin or total MAE in 2025 and 2026 folds or if it hurts 2026-27.
**Expected (guess).** Guess: small gain in early-season ratings (games 1-10), where a hot or cold 3P% sample moves a rating most; none late. Does not create a standalone bet.
**Priority.** medium. Related: #84 NBA-3PM-SHOT-QUALITY-SHRINK; #08; #146.
**Sources.** https://kenpom.com/blog/offense-vs-defense-the-summary/ ; https://kenpom.com/blog/offense-vs-defense-3point-percentage/
**Verified.** Both KenPom posts fetched with curl on 2026-12-02 and the percentages above read from the text (summary table and the per-season 3P% table 2006-2015: 76 to 97, average 83). A search-result snippet from The Athletic (2018: 46 teams allowed 39%+ through nine games) was not readable (paywall, 403), so it is not used.

**scout-2026-12-02-154 — Preseason AP/Coaches poll as a prior for the first weeks of NCAAB (KenPom 'kenpom vs the world': computer won 23 of 49 outlier cases, AP 25, 1 tie); COOPER also blends polls**

**Claim.** Pomeroy (Nov 1 2010; Nov 1 2022 follow-up) argues the preseason AP poll aggregates 60-70 expert opinions and beats any single algorithm before games are played. In the 2022 post he lists every case since 2015 where his preseason rank for a team was outside the range of all AP voters (49 cases over seven seasons) and scores them against the final kenpom rank: kenpom won 23, AP won 25, 1 tie, and he calls about 50% the bare minimum for the voters. In his 2010 post he also notes the preseason #1 won the title 6 times since 1990 vs 3 for the final #1. COOPER (Silver 2026) builds each team's start-of-season rating from last year's rating, conference strength AND the preseason AP and Coaches polls, handling unranked teams by Bayes (an unranked team that was a strong team last year is informative). Our model's prior is last rating x (0.4 + 0.4 x returning-minute share) with no poll term (research/cbb/model.py; no poll code found in research/cbb).
**Data needed.** ESPN public endpoint (tested live 2026-12-02): sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/seasons/{2024,2025,2027}/types/2/weeks/1/rankings/1 returns the preseason AP top 25 plus an 'others' receiving-votes list (25+19 teams for 2027; 25+30 for 2025); rankings/2 should be the Coaches poll (not tested). Our ratings.csv, features.parquet, games.parquet
**Test.** Add one feature at the prior only: poll_score = max(0, 26 - AP rank) with 'others receiving votes' = 0.5 and unlisted = 0; fit a single coefficient of poll_score on the residual (actual margin - model margin) for games 1-10 using 2024-2026 seasons (leave-one-season-out); do not touch the rest of the model. Also compare with the pure-model rank vs AP-range cases (kenpom-vs-world style) on our own ratings. Score margin MAE and log loss for games 1-15. Fit 2024-2026 walk-forward; hold out 2026-27 only. (2027 poll for 2026-27 is available now.) Kill if the poll coefficient is not different from 0 with date-clustered CI or the 2026-27 holdout does not improve.
**Expected (guess).** Guess: modest gain for teams with big talent turnover (our continuity-based prior is blunt); little after game 15. Cheap to test and the data are free.
**Priority.** medium-high. Related: #147; #151; #100; #104.
**Sources.** https://kenpom.com/blog/kenpom-vs-the-world/ ; https://kenpom.com/blog/the-preseason-ap-poll-is-great/ ; https://www.natesilver.net/p/introducing-cooper-silver-bulletins ; https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/seasons/2027/types/2/weeks/1/rankings/1
**Verified.** KenPom posts fetched and the 23/25/1 count read in the text; the 6-vs-3 preseason/final #1 titles read in the 2010 post. COOPER poll treatment read. ESPN endpoint returned HTTP 200 JSON for seasons 2024, 2025, 2027 on 2026-12-02. No poll data analysed yet.

**scout-2026-12-02-155 — KenPom's rating-architecture lessons: additive (not multiplicative) opponent adjustment, league-average efficiency dated to the game date, win probability straight from predicted margin (log5 over-credits underdogs in mismatches); ours uses a fixed league efficiency of 105.0**

**Claim.** Pomeroy (Oct 4 2016, methodology update) says: (1) opponent effects are additive in the new system (offense 10% above average vs defense 10% above gives +20%) because basketball is probably closer to additive, and in the old multiplicative version a great defense looked better than a great offense, which he judged unrealistic; (2) each game's efficiency is judged against the national average on the date the game was played, since average efficiency rises during the season (1.4 points per possession is more impressive in November than March); (3) recency and game-importance weights were reduced so the old system 'gave the underdog too much credit' in predictions between teams of very different ability and gave too much credit to teams that dominated weak conferences; (4) he dropped log5 on Pythagorean win% because it has problems in mismatches and now derives win probability directly from predicted margin. The same update uses a flat 3.75-point home court. Earlier (ratings explanation, 2006, edited): Pythagorean exponent 11.5, later 10.25 from the 2012 season for predictive game probabilities. Our model: additive efficiency ridge (consistent with (1)), margin-based win probability (consistent with (4)), but league_efficiency is a constant 105.0 and home_points a flat 3.2 (research/cbb/model.py CONFIG), with no date-specific league average.
**Data needed.** data/cbb/games.parquet (home_score, away_score, possessions, start_date), oos_predictions.parquet, closing_lines.parquet
**Test.** Compute the D-I average points per 100 possessions by calendar week from games.parquet (as-of the game date, using only earlier games within the season plus last season's same-week value as a prior). Step 1 (diagnostic): show our total residual (actual - calibrated predicted total) by week-of-season and by season; if residual mean drifts by more than 1 point between Nov and Feb there is a calendar bias. Step 2: replace league_efficiency with the dated value in a model copy and compare total MAE and the total's closing-line residual. Step 3: report P >= 0.80 favorite bin reliability for the mismatch games (|mean margin| > 15). Fit 2024-2026 walk-forward; hold out 2026-27 only. Kill if step 1 shows no drift above 0.5 point in 2025 and 2026 or step 2 does not help in both folds.
**Expected (guess).** Guess: CBB scoring efficiency rises through the season, so a fixed 105.0 under-predicts late-season totals and over-predicts November ones; effect probably 0.5-1.5 points on totals. Related to the known November under pattern (#08) but a rating-level fix rather than a bet rule.
**Priority.** medium. Related: #08 CBB-NOV-TEMPO-TOTALS; #133 flat league-pace prior (NBA); #150.
**Sources.** https://kenpom.com/blog/ratings-methodology-update/ ; https://kenpom.com/blog/ratings-explanation/
**Verified.** Both KenPom pages fetched and read (additive vs multiplicative, dated league average, log5 problems in mismatches, exponent 11.5 then 10.25, flat 3.75 home court). Our CONFIG constants read in research/cbb/model.py. Whether the effect is real in our data is unknown.

**scout-2026-12-02-156 — Calibrator choice should follow model type: Venn-Abers cut log loss 6.5-12.6% for boosted-tree 'Bulls' but hurt well-calibrated 'Eagles' by 2.1% (Manokhin 2026); decompose Brier first**

**Claim.** Manokhin (arXiv 2605.03816, May 5 2026) places 21 classifiers x 5 post-hoc calibrators on 30 TabArena binary tasks. Result in the abstract: XGBoost, LightGBM and HGB are 'Bulls' (strong discrimination, poor calibration); Venn-Abers calibration cuts their log loss by 6.5 to 12.6%, but degrades 'Eagles' (CatBoost, TabPFN, EBM, Random Forest, etc.) by 2.1%; 'no order-preserving post-hoc calibrator can add discriminatory power', so calibration is the fixable part and discrimination is the hard part; do not optimise aggregate Brier without decomposing it into reliability and resolution. The companion paper (arXiv 2601.19944, Manokhin and Gronhaug, Jan 2026) finds Venn-Abers and Beta calibration give the largest average log-loss reductions and that Platt and isotonic can systematically degrade strong modern tabular models, with no method dominating. Our harness has isotonic, Platt, and beta (research/harness/calibration.py) but no Venn-Abers, and uses conformal sets only at the event level.
**Data needed.** Per-model out-of-time predictions with outcomes (research/calibration_registry, nhl_props_v1 / nfl_props_v1 / props_mixture oos files listed in research/calibration_board.md), harness Calibrator class
**Test.** For each model family, compute reliability (Spiegelhalter Z or Brier reliability term) and AUC on the 2024-2026 folds; label Eagle/Bull/Sloth/Mole per the paper. Then compare raw, beta, isotonic and Venn-Abers (sklearn-style; the inductive version with a separate calibration split in time) on the P >= 0.80 bin: reliability gap with Wilson 95% interval and log loss. Use a time-ordered calibration split. Fit 2024-2026 walk-forward; hold out 2026-27 only. Kill if Venn-Abers does not beat the best existing calibrator on log loss in two folds for any Bull model, or if it hurts 2026-27. Do NOT use it to certify a leg; this only chooses a calibrator.
**Expected (guess).** Expected: bigger gains only for boosted-tree models that are badly calibrated; none for models that are already well calibrated. The calibration board shows zero certified segments, so the value here is lower log loss, not a certificate.
**Priority.** medium. Related: #142 bias-corrected ECE; #113 SELECTION-AWARE-LEG-RECALIBRATION; #123 beta pool; research/COACH_NOTES_calibaudit.md (Venn-Abers interval idea).
**Sources.** https://arxiv.org/abs/2605.03816 ; https://arxiv.org/abs/2601.19944
**Verified.** Both arXiv abs pages fetched and the abstracts read (2605.03816: Bulls 6.5-12.6%, Eagles -2.1%, Proposition 1; 2601.19944: Venn-Abers and Beta lead, Platt and isotonic can degrade). Not run on our data.

**scout-2026-12-02-157 — Temperature scaling (one parameter) for data-poor high-probability cells; isotonic and Platt fit with few top-bin games overfit or over-compress the tail we care about**

**Claim.** Guo, Pleiss, Sun, Weinberger (arXiv 1706.04599, ICML 2017) report that temperature scaling, a single-parameter variant of Platt scaling that divides the logit by T, is 'surprisingly effective' at calibrating modern neural networks on most datasets. The abstract is about neural nets; for our tabular models the transfer is an assumption. Rationale for our use: our calibration board needs 100 games and 20 dates per cell and only 210 of 16,361 cells pass the nominal screen, so most cells have thin tails. Isotonic is nonparametric and noisy at the extremes; a one-parameter T (p' = sigmoid(logit(p)/T)) cannot reorder or flip a tail and costs one degree of freedom. Our harness has Platt (two parameters, C=10), isotonic, and beta but no temperature scaling (research/harness/calibration.py).
**Data needed.** Same out-of-time prediction files as #156; harness Calibrator class
**Test.** Add kind='temperature' (fit T>0 by minimizing log loss on the calibration window). Nested time split: fit calibrators on the earliest folds, score on the next. Report for P >= 0.80: observed minus predicted with Wilson 95% interval, log loss, and the number of cells where each calibrator is best; Holm across cells. Fit 2024-2026 walk-forward; hold out 2026-27 only. Kill if temperature is not at least as good as Platt on log loss in the top bin in two folds for at least a third of cells, or if 2026-27 is worse.
**Expected (guess).** Guess: similar to Platt overall, steadier in thin top bins. Low cost. Not an edge, a variance reducer for the calibrator.
**Priority.** low-medium. Related: #156; #142; #123; research/library/MODELING_METHODS.md row 9.
**Sources.** https://arxiv.org/abs/1706.04599 ; research/harness/calibration.py
**Verified.** arXiv abs page for 1706.04599 fetched and the abstract read (temperature scaling a single-parameter variant of Platt scaling, surprisingly effective on most datasets; neural networks). Our harness class read directly. Transfer to our tabular legs is untested.

**scout-2026-12-02-158 — ELWAY (Silver Bulletin NFL) published adjustment sizes to check our NFL margin model against: bye ~+1 point, extra rest day ~0.3, non-QB star injury 0.5-1 (up to 2), home-field 1-3.5, playoff +0.75; QBERT halves touchdown credit and regresses INT rate**

**Claim.** Silver and George (Sep 7 2026) state: a team coming off a bye (opponent not) gains about 1 point of expected margin; an extra day of rest (e.g. opponent off a Monday night game) is worth about 0.3 points; late local-time kickoffs hurt, mostly East Coast teams playing night games in the West; home-field advantage typically 1 to 3.5 points by team (a 1-5 'fan avidity' rating built from local Google searches for 'NFL'), larger in cold weather, wind, altitude and on artificial turf, and 0.75 points larger in playoff games; non-QB injuries are summed as WAR out, segregated by offense and defense, with even All-Pro non-QB absences usually worth only about 0.5 to 1 point (up to 2 for a Garrett or peak J.J. Watt); a QB change can be a touchdown or more; QBERT 2026 cuts touchdown credit by 50% (QBR implies about 45 yards per passing TD), regresses interception rates toward expectation until several years of data exist, and drops game-script bonuses. These are modeler claims, not our estimates.
**Data needed.** NFL week/closing-line files already in the repo (locate before use; injury WAR data may not exist), nfl_games_v1 oos files (research/codex_nhl_fb_2026-11-03/nfl_game_oos.jsonl.gz), closing_lines for NFL
**Test.** Regress NFL margin residual vs the closing spread (and vs our model margin) on: bye differential, rest-day differential (capped), west-to-east night flag, non-QB injury WAR out if available, cold/wind/altitude x home flag. Compare coefficients to 1.0, 0.3, 0.5-1.0, etc. as sanity priors, not targets. Fit 2024-2026 walk-forward; hold out 2026-27 only. Separate test for QB props: compare a model using raw passing TD rate with one blending TD rate toward expected TDs from yards/first downs/air yards (50% weight), and with INT rate shrunk toward league rate; score log loss on QB TD/INT over-under legs. Kill if coefficients are within noise of zero against the close (the market already prices them) and the QB prop blend does not improve log loss in two prior seasons.
**Expected (guess).** Guess: the rest and travel effects are already priced in the close; the possible gain is on QB TD/INT props, where regression of TD and INT rates toward expectation may matter. Low-medium.
**Priority.** low-medium. Related: #87 CFB-JETLAG-CAUSAL-NULL; #88 NFL-WESTWARD-NIGHT-4TH-DOWN-AGGRESSION; #114; #134.
**Sources.** https://www.natesilver.net/p/how-our-elway-forecasts-work-methodology
**Verified.** ELWAY methodology page fetched with curl on 2026-12-02 and the numbers above read in the text (bye ~1 point, rest day ~0.3, HFA 1-3.5 and +0.75 in playoffs, non-QB injuries 0.5-1 and up to 2, QBERT TD credit cut 50%, INT regression). Not tested on our data.

**scout-2026-12-02-159 — Head-to-head results are weak evidence: a double-digit home win loses the rematch about half the time (Pomeroy, College Basketball Prospectus 2008-09 study as described by him; underlying data not seen)**

**Claim.** In 'The pre-season AP poll is great' (Nov 1 2010) Pomeroy writes that research he did for College Basketball Prospectus 2008-09 'showed that a team that beats an opponent at home by 10-19 points ends up losing the re-match against the same opponent about half the time', and argues head-to-head results are not a very good indicator of superiority. The numbers come from his description, not from a table we can check. Used as a caution: our legs and any 'revenge' or 'beat them before' filter should not trust the first meeting beyond what the rating already holds.
**Data needed.** data/cbb/games.parquet (pair of teams, date, margin, site), oos_predictions.parquet, closing_lines.parquet
**Test.** Find all conference rematches (same pair within a season). Regress the second game's margin residual vs the closing spread on the first game's margin residual vs its closing spread (and on the first game's raw margin, controlling for the model rating), with team-pair clustering. A coefficient near zero supports the claim. Fit 2024-2026 walk-forward; hold out 2026-27 only. Also test the claim directly: first meeting home wins by 10-19 and the second-meeting win rate of the same team, with a Wilson interval and the model's own predicted win rate for the same games. Kill if the coefficient is positive and significant (then h2h carries information beyond ratings) or if it cannot be estimated with at least 300 pairs.
**Expected (guess).** Guess: coefficient near 0 against the close; confirms nothing new for betting but protects the model from a tempting feature. Low priority.
**Priority.** low. Related: #148 holiday/exam break; #105.
**Sources.** https://kenpom.com/blog/the-preseason-ap-poll-is-great/
**Verified.** KenPom post fetched and the quoted sentence read; the underlying study was not available, so the 'about half' figure is his statement, not verified.

**scout-2026-12-02-160 — Coach in-game outperformance (wins over halftime/late win probability) as a persistence test: Pomeroy ranks coaches by it but warns luck is unmeasured**

**Claim.** Pomeroy (Mar 26 2014) ranks programs by 'wins above expectation' over five seasons using his win-probability model: last five minutes (top: Massachusetts +11.8, Colorado +10.9, New Mexico +10.2), final minute (Northeastern +7.2, Indiana St. +7.0), and second half vs halftime win probability (New Mexico +12.4, San Diego St. +11.0); San Diego State had won 119 straight games when leading with five minutes left, but 30 other teams won at least 95% of such games over five seasons (Louisiana Tech 94 of 95). He warns he does not handle luck and that rosters/coaches changed (Louisiana Tech had three coaches in the sample). Whether the effect persists is not shown.
**Data needed.** data/cbb/games.parquet (exact half scores, final scores), closing_lines.parquet (for halftime win probability use our own normal model with the pre-game mean), head coach by team-season (ESPN core coaches endpoint, tested in #146 note)
**Test.** For each coach-season, compute second-half outperformance = actual second-half margin - expected second-half margin given the halftime score and pregame mean (approximate second-half sd by the first-half margin sd 9.36 in data/cbb/production_calibration.json and measure the real second-half sd; this is our own definition, not Pomeroy's model). Split-half persistence: correlation of a coach's outperformance in odd vs even games and prior season vs current season, with shrinkage to zero. Then test whether prior-season outperformance predicts next-season full-game margin residual vs the close. Fit 2024-2026 walk-forward; hold out 2026-27 only. Kill if the season-to-season correlation is below 0.1 or its CI includes 0, which is the expected outcome.
**Expected (guess).** Guess: near zero persistence (luck dominates), which would formally close the 'coaching late-game skill' idea for the model; included because Blaine listed coaching tendencies as a factor to test.
**Priority.** low. Related: #85 COACH-ROTATION-SIGNATURE-MINUTES; #54 MIDSEASON-COACH-CHANGE; #146.
**Sources.** https://kenpom.com/blog/whos-the-best-ingame-coach/
**Verified.** KenPom post fetched and all quoted numbers read in the text (lists, 119-game streak, 30 teams at 95%+, Louisiana Tech 94 of 95). The persistence test is my own design; nothing run.

### Pass 2026-12-02 ~11:35 PM PT (continuation: read-only diagnostic on our own CBB files plus EvanMiya blog read; no new Firecrawl spend; batch 2 = #161)

**scout-2026-12-02-161 — EXPLORATORY: our CBB margin model adds ~0 beyond the closing spread, its P >= 0.80 favorites were overconfident by 5-6 pp in the 2025-26 folds, while a normal CDF of the close (sd 11.14) was calibrated to slightly conservative; test a min(model, market) leg gate**

**Claim.** Scout's own quick read-only diagnostic (not preregistered, not proof; script and output in research/web_scout/cbb_close_vs_model_diag_2026-12-02.py and .out.txt). Data: data/cbb/oos_predictions.parquet (frozen 2025 and 2026 folds) merged with closing_lines.parquet, regular games only (min_games >= 5), N = 9,778. (1) Regressing actual margin on our calibrated model margin and the closing margin gives b_model = -0.021 (se 0.032) and b_close = 1.026 (se 0.037); by season b_model is -0.003 and -0.033. Residual sd: close 11.139, model 11.741 (model-only slope on the outcome 0.806, i.e. the model's margins are about 25% too large). Log loss of home win: model 0.5569, normal CDF of the close with sd 11.139 gives 0.5352. (2) Reliability of favorite win probability, model P_fav bins (pred / observed, n): 0.80-0.85: 0.825 / 0.760 (947); 0.85-0.90: 0.875 / 0.814 (929); 0.90-0.95: 0.925 / 0.875 (953); 0.95+: 0.977 / 0.964 (994). The same games with P = Phi(close margin / 11.139): 0.824 / 0.851 (1,132); 0.877 / 0.900 (508); 0.920 / 0.939 (575); 0.979 / 0.989 (640), i.e. slightly conservative. (3) Residual sd of the close by |close| bin is flat to slightly lower for big favorites (10.94, 11.22, 11.33, 10.34, 11.53, 10.87, 12.40 for 0-3, 3-6, 6-9, 9-12, 12-15, 15-20, 20+), not rising with spread as COOPER claims (#150). (4) On 2026-27 to date (features.parquet with production_calibration.json, N = 455 regular games, small) the weights were b_model 0.085 (se 0.127) and b_close 0.912 (se 0.130); model P >= 0.80 pooled pred 0.911 vs obs 0.895 (n = 171), close-normal pred 0.916 vs obs 0.916 (n = 155); log loss model 0.5387, close 0.5105. So the top-bin overconfidence is clear in the 2025-26 frozen folds and not visible in the thin 2026-27 sample. Caveats: closing_lines are retrospective provider closes (see data/cbb/README.md), not early-entry prices; the normal sd was estimated on the same sample (one parameter); a model's selected top bin has winner's-curse noise built in, which is the point of the gate below.
**Data needed.** Already on disk: data/cbb/oos_predictions.parquet, features.parquet, closing_lines.parquet, closing_all_books.parquet, production_calibration.json. Needed for the early-entry version: the earliest available spread per game (closing_all_books phases or our own snapshots) and Kalshi leg prices (kalshi/ folder).
**Test.** Preregister a leg gate and score it (Codex): rule A model P >= 0.80; B market-normal P (close margin, sd from the 2024-2026 fit, per-bin sd held flat) >= 0.80; C both >= 0.80; D P = Phi((w*model + (1-w)*close)/sd) with w fixed at 0.15 in advance. For each rule report eligible legs per day, observed hit rate with Wilson 95% interval, expected misses sum(1-p) per 20 legs, and calibration by bin. Fit sd and any calibrator on 2024-2026 data only; hold out 2026-27 only for the verdict, and extend with new games weekly (pre-register the rule before those games). Repeat with the earliest line instead of the close (the version we can use in practice) and also for NBA/NHL using research/gamelines_rebuild_2026_11_04 walk-forward contracts. Kill the gate idea if C does not lift the observed hit rate in the eligible set above A's by at least 2 pp on 2026-27, or if eligible volume falls under 20% of A's.
**Expected (guess).** If the 2025-26 pattern is real, leg P >= 0.80 from our model alone overstates the true hit rate by about 5-6 pp, and at about 0.93 observed/predicted per leg a 20-leg ticket's true joint probability would be about 0.93^20 = 23% of what the model implies (arithmetic on the bins above, if legs were drawn from them); the market-normal P is calibrated or slightly conservative. A min(model, market) gate trades volume for calibration. Not an edge (the market is the benchmark); it makes the 80% rule honest. Verify on 2026-27 before using.
**Priority.** high. Related: #113 SELECTION-AWARE-LEG-RECALIBRATION; #68 MARKET-INITIALISED-MODEL-NEWS-RESIDUAL; #123 BETA-TRANSFORMED-POOL; #143; #150; #96; research/calibration_board.md.
**Sources.** research/web_scout/cbb_close_vs_model_diag_2026-12-02.py ; research/web_scout/cbb_close_vs_model_diag_2026-12-02.out.txt ; https://blog.evanmiya.com/p/which-cbb-supercomputer-should-you
**Verified.** All numbers were computed by the scout from the repo parquet files on 2026-12-02 (script and output saved; read-only; small files). Context benchmark read at source: Miyakawa (Oct 6 2026, EvanMiya blog) compares EvanMiya, KenPom and Torvik on over 17,000 games from 2023-24 to 2025-26 and reports RMSE about 11.4 for the public ratings (naive no-information 15.6, home-court-only 14.7), about 41% of 2025-26 spread variance explained, and a best blend of 45% EvanMiya, 35% KenPom, 20% Torvik that beat every single model; his RMSE is on his shared game set, not directly comparable to ours. Exploratory on already-seen data: not proof; Codex test queued.

### Pass 2026-12-02 ~11:05 PM PT (batch 3 = #162-168: own-data NBA floor-leg/blowout/correlation diagnostics; vendor data studies on prop sharpness, exchange liquidity and news lag; 28 Firecrawl credits)

**scout-2026-12-02-162 — Floor legs (starter 10+ pts) are NOT hurt much by pregame blowout risk, and their misses do not cluster: do not spend model complexity on a blowout haircut for >=80% floor legs (exploratory own-data diagnostic)**

**Claim.** Scout's own read-only diagnostic on data/nba_factors/player_features.pkl (NBA starters with 10-game EWM minutes >= 28; seasons 2023, 2024, 2025; n=23,599 starter-games; the 2026-27 season has only 41 rows so it is NOT yet a usable holdout). Ex-post (final margin, NOT known pregame): mean minutes minus EWM baseline is +1.9 / +1.5 / +0.5 / -1.2 / -3.9 for |final margin| 0-4 / 5-9 / 10-14 / 15-19 / 20+; the share playing < 80% of baseline minutes is 5.6% / 5.8% / 7.2% / 11.5% / 25.9%. P(pts >= 10) is 0.848 / 0.848 / 0.839 / 0.830 / 0.786 across the same buckets (overall 0.831); P(pts >= 15) falls 0.660 -> 0.549 at 20+. Share of 10+ misses in |margin| >= 15 games is 39.5% against 34.0% of games. Ex-ante: I built a crude pregame proxy (prior-20-game mean margin difference + home term, fit on seasons <= 2024; 2025 holdout corr with the real margin 0.446, residual sd 14.76, so it is noisier than a real closing spread). For starters on the FAVORITE side, mean minute gap by proxy |spread| bucket 0-2 / 2-4 / 4-6 / 6-8 / 8+ is +0.35 / +0.05 / -0.06 / -0.10 / -0.88, while P(pts >= 10) is 0.844 / 0.830 / 0.839 / 0.850 / 0.847: no ex-ante drop at all in the floor hit rate for favorites. Underdog-side starters show lower floors in big-spread games (P(pts >= 10) 0.805 at proxy 8+ vs 0.830 at 0-2; P(pts >= 15) 0.589 vs 0.630), but I did not control for player quality. Pairs: for starters with prior mean >= 16 pts, P(both hit 10+) / product is 1.0005 for same-team pairs (n=9,468 pairs, phi 0.005), 1.0002 for opposing-team pairs (n=12,876), and 0.9988 for different-game same-date control pairs; P(both miss) is 0.0072 for same-team vs 0.0068 product (not a meaningful gap). Team win x star 10+ pts for favorites: ratio 1.009 (proxy >= 0) and 1.004 (proxy >= 6).
**Data needed.** On disk: data/nba_factors/player_features.pkl (79,146 rows), team_games.pkl. NOT on disk: pregame closing NBA spreads and totals for 2023-25 (data/game_lines.db NBA spreads exist only for 2026-27), pregame projected minutes and role flags (the reason research/blowout failed its eligibility gate, see research/blowout/RESULTS.md).
**Test.** (1) Replace the proxy with real pregame closing spreads for 2023-24 and 2024-25 (Odds API historical or another archive; Codex decides, no requests without Blaine's budget rule) and refit the table: minutes gap and P(floor) by |closing spread| and by side. Fit on those seasons; hold out 2026-27 only, scoring the 2026-27 starter-games against game_lines.db NBA closes (3,708 pregame spread rows exist). (2) Keep our calibrated P for floor legs as is and add the single feature 'favorite with |spread| >= 10' to see whether log loss on floor legs with P >= 0.80 changes; kill rule: no improvement in held-out log loss or no change in expected misses per 20 legs at P >= 0.80 beyond 0.3. (3) Re-test pair independence on real tickets: same-game clustering found in research/risk (2 of 72 same-game record, D = 1.5165) vs this near-1.0 ratio on box-score floors; if both hold the clustering in real tickets comes from the leg mix (low-minute or low-rate legs, scratches) not from floors per se.
**Expected (guess).** If the proxy result survives real spreads, the floor-leg blowout haircut is worth at most about 0.5 pp for favorite-side legs and the ex-post tail (|margin| >= 20, about 21% of starter-games here, P(10+) 0.786) is not predictable from the spread; so do not spend the 80% budget on blowout adjustments for high-floor legs. A modest underdog-side haircut (about -2 to -2.5 pp on 10+ pts, uncontrolled) is a candidate to test. Do not expect a correlation edge between floor legs (phi about 0).
**Priority.** high. Related: research/blowout/RESULTS.md (gate failed, not evaluable); #85 COACH-ROTATION-SIGNATURE-MINUTES; #112 NBA-GARBAGE-TIME-PRODUCTION-SPLIT; research/risk/RISK_REPORT.md same-game clustering; #161.
**Sources.** research/web_scout/nba_starter_floor_blowout_diag_2026-12-02.py ; research/web_scout/nba_starter_floor_blowout_diag_2026-12-02.out.txt ; data/nba_factors/player_features.pkl (read-only)
**Verified.** All numbers computed by the scout from repo files on 2026-12-02 (script and output saved; read-only). Exploratory, not preregistered, ex-post margin buckets are not usable pregame, the ex-ante table uses a noisy proxy (corr 0.446 with the real margin, so the true-spread effect is likely understated), starters with min_ewm10 >= 28 only (survivor filter: no DNP rows), 2026-27 not usable yet. Not proof; Codex test queued.

**scout-2026-12-02-163 — Starter floor base rates by scoring tier give a sanity band for any calibrated 10+ pts leg: raw 10+ frequency is 0.83 / 0.92 / 0.96 / 0.98 for prior-mean 14-18 / 18-22 / 22-26 / 26+ ppg starters**

**Claim.** Scout's own read-only count (same file as #162; starters with 10-game EWM minutes >= 28 and >= 10 prior games; seasons 2023-25): P(pts >= 10) is 0.831 (n=5,243) for prior mean 14-18 ppg, 0.918 (n=5,250) for 18-22, 0.957 (n=3,417) for 22-26, 0.982 (n=2,195) for 26+. In |final margin| >= 15 games the same tiers hit 0.807 / 0.893 / 0.933 / 0.968 (1.4 to 2.5 pp below each tier's overall rate). Pooled starters with prior mean >= 16: 0.927 (n=13,373). Context: the two safe tickets that lost on Dec 1 died on 'MIN Dosunmu 10+ pts' and 'MIA Adebayo 10+ pts' (research/risk/RISK_REPORT.md section 0); I did not look up those players' tiers.
**Data needed.** On disk: player_features.pkl for the base rates; our calibrated leg P for 10+ legs from master.db forecasts (live DB: a Codex read-only copy, not me); Kalshi asks for the same legs from snapshots.db (live: copy).
**Test.** For every 2026-27 10+ pts leg we quoted or bought: bucket by the player's prior-mean tier (computed from games before the leg date), compare our calibrated P and the Kalshi ask to the tier base rate; list legs where model P exceeds the tier rate by > 3 pp (suspect overconfidence) or where the Kalshi ask is below the tier rate by > 3 pp after fees (candidate cheap floors). Fit the band on 2023-2025 only; hold out 2026-27 only. Include late-scratch handling separately (a scratch voids the leg, so it is not a miss; starters here exclude DNP).
**Expected (guess).** Not an edge by itself: Kalshi prices already track base rates. Use: (a) restrict the 80%+ floor universe to tiers with raw rate >= 0.90 (prior mean >= 18 ppg) so the 80% rule has margin for the blowout tail; (b) a quick audit for leg P that sits above the band. Guess: most of our P >= 0.80 floor legs sit inside the band; the audit exists to catch the ones that do not.
**Priority.** medium. Related: #162; #161; research/risk/RISK_REPORT.md; research/cal89.
**Sources.** research/web_scout/nba_starter_floor_blowout_diag_2026-12-02.out.txt ; data/nba_factors/player_features.pkl (read-only)
**Verified.** Computed by the scout from repo files; exploratory; survivor filter (starters with a minutes baseline, no DNPs); 2023-25 only; not preregistered.

**scout-2026-12-02-164 — Correlation between high-probability player legs is about zero, so there are no 'complementary or hedged' legs at >= 80%; correlation edge, if any, must come from team/total-linked legs**

**Claim.** Scout's own read-only pairwise counts (same data as #162). High legs (10+ pts, prior mean >= 16, minutes >= 28): P(both)/product is 1.0005 same team, 1.0002 opposing teams, 0.9988 different games (control). Mid legs (points over the player's own prior mean, about 48% base, prior mean >= 12, minutes >= 24; n=21,629): same-team ratio 1.0022 (phi 0.002; by season 0.9989, 1.0082, 0.9990), opposing-team ratio 1.0240 (phi 0.022, n=33,330 pairs), different-game control 0.9915. So within-game player-points correlation without conditioning on the game total is tiny: a few tenths of a point of joint probability at most. A combo maker pricing these legs as independent is not underpricing their dependence; and no negative correlation exists to hedge with. Team win x 10+ pts: ratio 1.004 to 1.009.
**Data needed.** On disk: player_features.pkl. Not on disk for the cleaner test: pregame game totals and spreads for 2023-25; Kalshi settled same-game ticket legs (research/risk/same_game_record.json is the existing record).
**Test.** Condition on the pregame environment: fit pair correlation as a function of the pregame total and spread (high-total games, favorite side) with real closing lines; test legs that link to the game environment (game total over, team total, favorite cover) with player overs, since that is where the Gaussian-copula papers find mild positive dependence (Watts arXiv 2611.10152 is same-player multi-stat). Train 2023-24 and 2024-25; hold out 2026-27 only. Also: on real tickets, compare the observed same-game joint hit rate for our legs (research/risk) against product of leg P by leg-type pairs, with a game-cluster bootstrap, to see whether the reported clustering is explained by leg type.
**Expected (guess).** Likely small: expected extra joint probability from player-points dependence about +0.2% to +2.4% relative for pairs (ratio 1.002 to 1.024) before conditioning. Conditioning on high-total environments may reach a few percent; any such lift is only valuable if the combo maker prices same-game legs as a product (whether Kalshi's combo maker prices same-game legs as a plain product is not established in this note; test with paired RFQs).
**Priority.** medium. Related: #162; research/risk same_game_model; Watts arXiv 2611.10152 (FINDINGS line 309).
**Sources.** research/web_scout/nba_starter_floor_blowout_diag_2026-12-02.out.txt ; https://arxiv.org/abs/2611.10152
**Verified.** Counts computed by the scout from repo files; exploratory; not preregistered; unconditional on the game total; ratios near 1 mean no usable correlation, not that none exists conditional on the total. Watts' paper cited only as context (already in FINDINGS).

**scout-2026-12-02-165 — Exchange closes are only informative with real money behind them: published tiers for Novig/ProphetX closes (about $1,000 traded) and why a thin Kalshi ladder is not 'sharp' (extends #143)**

**Claim.** Matt Downs (Upside, Oct 2026 video 'Prop Overs Are Overpriced (252K Props)', transcript read in full; numbers self-reported by the author, not independently checked): how much of a bet's apparent edge was real when graded against an exchange close depends on traded volume. ProphetX: under $100 traded 52%, $100-$1,000 47%, $1,000+ 133%; Novig: under $1,000 about 79% (small sample), $1,000+ 134%. The median ProphetX prop had only about $55 traded before the game; 62% of Novig props graded had $1,000+. Rule: treat an exchange price with little money behind it as 'one more sportsbook', not a reference. Kalshi's own sharpness (next entry's sources) is measured on Kalshi's larger markets.
**Data needed.** Per-rung Kalshi volume/open interest at snapshot time (snapshots.db has bid/ask and, if recorded, volume; live DB: Codex works on a copy) plus settlements.
**Test.** Extends #143 (regime-gated pool): for each Kalshi leg quote, bucket by traded volume before quote time (<$100, $100-1000, $1000+), and compare Kalshi mid vs outcomes and vs a sportsbook-consensus fair price (devig with the over/under asymmetry noted in repo FINDINGS around line 511). Fit weights on seasons before 2026-27; hold out 2026-27 only. Report calibration slope of Kalshi mid by volume bucket.
**Expected (guess).** Guess: thin rungs have calibration slope < 1 and carry less information than the sportsbook consensus; we should weight the model and consensus more there. Size unknown until measured.
**Priority.** medium. Related: #143 LIQUIDITY-REGIME-POOL; #99; #136/137.
**Sources.** https://www.youtube.com/watch?v=jJOYU77S1mc ; https://upside.tools/research/sharpest-sportsbook-exchange
**Verified.** Video page and its transcript opened via Firecrawl this pass; numbers are the author's. Vendor (affiliate) content; unreplicated. Not verified: the methodology behind the 'percent of edge real' statistic beyond the description in the video.

**scout-2026-12-02-166 — Which prediction market is the sharpest prop reference is contested between vendors; Polymarket US and Kalshi lead NBA props on PropLine's report, so cross-venue (Kalshi vs Polymarket US) gaps are worth a read-only capture**

**Claim.** PropLine live report (last 30 days when read, 1,083,374 closing prop prices across 29 books; 'sharpness' = how much closer a book's de-vigged closing number was to the box score than the average of the other books on the same line, in basis points of Brier; higher is better). All sports pooled: Polymarket US +4.1 (95% +2.2 to +6.0, margin 1.4%, 36,534 props), Kalshi +1.5 (+0.2 to +2.8, margin 3.8%, 72,672), FanDuel -14.0, DraftKings -4.3, Pinnacle -2.3, Novig -2.7, ProphetX -4.7. NBA only: Polymarket US +8.3 (+4.7 to +12.0, margin 1.7%, 15,533 props), Kalshi +0.6 (-1.5 to +2.8, margin 4.6%, 36,709), Novig -4.1, DraftKings -4.9, FanDuel -14.3, ProphetX -7.7. NHL: Kalshi +2.8 (+0.7 to +4.8, margin 3.7%, 21,863). NFL: Kalshi +1.9 (0.0 to +3.7, margin 1.6%, 14,100). CONFLICTS with other vendors: Upside (Oct 14 2026; 27,579 games, 252,387 props) ranks Novig sharpest and FanDuel the best sportsbook on props, SmartStake ranks ProphetX and Kalshi sharpest for MLB props and Pinnacle softest. Their metrics differ (PropLine: Brier vs average of others; Upside: graded when two books disagree by 2+ points; SmartStake: crossed markets). Only 'Kalshi and exchanges beat sportsbooks on props' is common to all three.
**Data needed.** Polymarket US NBA prop prices (not on disk, public API availability unverified), Kalshi ladders (on disk), sportsbook props (odds_hist.db prop_lines, 689,912 rows to Oct 2026).
**Test.** Read-only capture only after Strategy Lab approval (no orders, no RFQs): log Polymarket US NBA player prop mids next to Kalshi ladders at the same timestamps for two weeks of 2026-27 games; test (a) whether the Kalshi-minus-Polymarket gap predicts the outcome (logistic, game-cluster bootstrap) and (b) whether a 50/50 Kalshi/Polymarket reference beats Kalshi alone in log loss. Pre-register; hold out 2026-27 only (everything is 2026-27 here, so use the last third chronologically); do not use for any live gate before a Strategy Lab review.
**Expected (guess).** Unknown; if Polymarket US NBA props are really +8 bp sharper than average with a 1.7% margin, then our Kalshi legs priced above Polymarket US are the ones to avoid and those below are candidate cheap legs; the effect would be small per leg (bp-level Brier gap) and could vanish on thin rungs.
**Priority.** medium. Related: #143; #165; research/grok_work/external_models_scan_2026-11-23 (Polymarket US maker bot item).
**Sources.** https://prop-line.com/sportsbook-accuracy ; https://upside.tools/research/sharpest-sportsbook-exchange ; https://www.smartstake.app/learn/sharpest-sportsbooks-mlb-player-props
**Verified.** All three pages opened via Firecrawl this pass; tables copied from the pages. Vendor-published, unreplicated; rankings conflict and I did not reconcile the methods. SmartStake also released an MLB dataset (Hugging Face SmartStake/mlb-player-props); MLB only, not opened. Polymarket US API access/permissions unverified.

**scout-2026-12-02-167 — NBA injury-news repricing is fast on the first books but most books lag for 15 minutes: published event-study numbers to test against our Kalshi ladders (news-timing edge, if any, is in the lag, not the level)**

**Claim.** SmartStake (News Dropper write-up, Nov 2026; vendor data): 188 NBA news stories Nov 22-26 2026: median 31 seconds until the market picked a direction (8 seconds when a star or starter was out); about 2.5 minutes until half the books had moved a line; exchange market makers pulled liquidity a median 3 seconds after news; on a typical moved line about 7 in 10 books had not followed after 15 minutes. Of 36 star/starter stories with no other news, 23 moved at least one line and in 21 of those 23 at least one book was still on the old price at 15 minutes. In 197 NBA news events (Nov 2026) when a star was ruled out, teammates' lines moved toward the over 86 to 88% of the time (bench players 43 to 47%). Pinnacle priced under a third of NBA prop lines and moved first on only 7%; DraftKings or FanDuel moved first on 37% of moved lines and the rest of the market followed 81% of the time. They stress a stale book is not a promise of edge.
**Data needed.** Kalshi ladder snapshots with timestamps (data/snapshots.db is live: Codex copies), official NBA injury-report timestamps (research/availability/ has daily pulls from Dec 1), sportsbook prop snapshots with timestamps (odds_hist.db snapshot_ts).
**Test.** Event study on 2026-27 only (no earlier timestamps exist for Kalshi): for each star/starter status change in the official report, measure the time for the Kalshi rung price on the star's teammates' overs to move to within 1 pp of its post-news level (defined by the sportsbook consensus 15 minutes later) and the share of our snapshots that were inside the stale window. Report the median stale window, the P(over) shift vs the next-day outcomes (so we can see if the lag is exploitable vs just noise), and whether our snapshot cadence even resolves a 30-second move. No order placement; if the cadence is too coarse, the finding is 'not testable'.
**Expected (guess).** If our snapshot cadence is minutes, the finding is probably 'we cannot see it' and manual/automated latency is not our edge. Value: confirms that at our snapshot timescale, Kalshi leg prices after news are already updated, which is a null result worth knowing.
**Priority.** low. Related: the FINDINGS entry near line 84 and B-INJ-01/03 (day-before report lag); research/VACATED_USAGE_RESULTS.md (vacated usage runtime OFF); #137.
**Sources.** https://www.smartstake.app/learn/nba-injury-news-line-movement
**Verified.** Page opened via Firecrawl this pass; numbers copied from the text. Vendor study with small samples (188 stories, 197 events, 36 stories), one week of data; footnote methods not read. Not independently checked.

**scout-2026-12-02-168 — Corroboration for #161: an independent published sample shows sportsbook closing probabilities are well calibrated at the favorite end (DK 89% -> 90%), supporting a market-normal leg gate**

**Claim.** Upside / Matt Downs, Oct 14 2026 (27,579 games, graded; vendor data): DraftKings closing sides at about 67% won 68%, about 75% won 74%, about 89% won 90%. In 9,907 games where the line moved 3+ points, the side it moved toward was priced 51.2% at open, 57.5% at close, and won 58.0%. Same pattern as our own check in #161 (market-normal P of 0.877 observed 0.900 on CBB; our model bin 0.875 observed 0.814).
**Data needed.** Already on disk for CBB (#161); NBA/NHL would need closing moneylines (research/gamelines_rebuild_2026_11_04).
**Test.** Same as #161; add the NBA and NHL moneyline closes if available: reliability of the de-vigged close at 0.75-0.95 by 5-pp bin, with Wilson CIs, fit on seasons before 2026-27, hold out 2026-27 only.
**Expected (guess).** Supports using min(model P, de-vigged close P) as the leg gate; not a new edge.
**Priority.** low. Related: #161; #113; #143.
**Sources.** https://upside.tools/research/sharpest-sportsbook-exchange
**Verified.** Numbers copied from the page opened this pass; vendor-published, unreplicated; sample is mixed leagues (pro games), not CBB.

### Pass 2026-12-02 ~11:10 PM PT (batch 4 = #169-170: CBB close error by games played, NBA floor-leg context levers; own-data diagnostics plus 1 journal abstract; 6 more Firecrawl credits)

**scout-2026-12-02-169 — CBB line error shrinks with games played (published) and so does ours: close-spread sd 11.9 at games 5-8 vs about 10.9 by game 13+; sigma should be a function of games played, not one number**

**Claim.** Published: Int. J. Sport Finance 2022 (doi 10.32731/ijsf/171.022022.03), 'The Impact of Information Release on Line Accuracy and Line Movement: Evidence from the NCAA Basketball Betting Market': abstract says line accuracy improves significantly in both the sides and totals markets as more information is released through game play, and line movement shrinks (oddsmakers and market converge). Scout's own read-only check on data/cbb/oos_predictions.parquet (frozen 2025 and 2026 folds, min_games >= 5, N=9,778): sd of (final margin - closing margin) by games played by the lower-count team: 5-8 games 11.89 (n=1,360), 9-12 11.32, 13-16 10.87, 17-20 11.12, 21-25 10.96, 26+ 10.89 (n=2,453); our model's sd 12.72 -> 11.99 -> 11.53 -> 11.59 -> 11.52 -> 11.29. Same shape in both seasons (2025: 11.43 -> 10.73; 2026: 12.37 -> 11.04). Market-normal favorites with P >= 0.80 under a fixed sd of 11.14: games 5-8 predicted 0.908 observed 0.924 (n=497); 9-12 0.921/0.932 (600); 13-16 0.875/0.893 (364); 17-20 0.865/0.885 (365); 21-25 0.867/0.866 (469); 26+ 0.872/0.930 (560). So a single sd 11.14 is slightly conservative at every stage for favorites, including the noisy early games.
**Data needed.** On disk: data/cbb/oos_predictions.parquet and closing_lines.parquet (read-only). 2026-27 sample is in features.parquet + production_calibration.json (N=455 to date when I looked).
**Test.** Fit sigma(g) = a + b/g (or a step at g=12) for the closing-spread normal on 2024-25 and 2025-26 folds; evaluate log loss and the reliability of favorites at P >= 0.80 by stage with Wilson CIs; hold out 2026-27 only. Compare with the fixed 11.14 and with sigma varying by lopsidedness (#150). Kill rule: no log-loss gain over the fixed sd on the held-out games, or the stage-specific P >= 0.80 reliability stays above the diagonal anyway (then the fixed sd is already safe for the 80% rule and early-season sigma changes only matter for Kalshi pricing).
**Expected (guess).** Small for the 80% gate: the normal with sd 11.14 already under-predicts favorites' win rate by about 1 to 2 pp across stages (these bins are n=364 to 600, so not precise). Value is in the other direction: a stage-specific sigma could make early-season longshot legs priced by Kalshi fairer. Guess: log loss gain below 0.002.
**Priority.** low. Related: #150; #151; #154; #161; #155.
**Sources.** https://doi.org/10.32731/ijsf/171.022022.03 ; research/web_scout/cbb_close_error_by_season_stage_2026-12-02.py ; research/web_scout/cbb_close_error_by_season_stage_2026-12-02.out.txt
**Verified.** Journal abstract read this pass via Crossref (full text not read). The sd table and reliability bins are computed by the scout on repo files; exploratory, not preregistered, fixed sd 11.14 was fitted on the same folds.

**scout-2026-12-02-170 — Context levers on NBA starter floor legs (10+ pts) are small: back-to-back -1.8 pp, vacated teammate minutes +1.5 pp, rest/travel/time zone about 0**

**Claim.** Scout's own read-only table (data/nba_factors/player_features.pkl; starters with 10-game EWM minutes >= 28 and prior mean 14-26 ppg with >= 10 prior games; seasons 2023-25; n=13,910; overall P(10+ pts) 0.895). Back-to-back second night: 0.880 (n=2,374) vs 0.898 (n=11,536); by season (b2b vs not) 0.876/0.907, 0.873/0.900, 0.890/0.888, so two of three seasons show the drop, not 2025. Within scoring tiers: 14-18 ppg 0.817 vs 0.835, 18-22 0.901 vs 0.922, 22-26 0.948 vs 0.958. Vacated teammate minutes (feature 'vacated_min'): 0 -> 0.889 (n=8,498); 10-25 -> 0.904; 25-50 -> 0.905; 50+ -> 0.911 (n=718). Rest days 0/1/2/3/4+: 0.880 / 0.898 / 0.893 / 0.913 / 0.903. Home 0.900 vs away 0.890. Time-zone shift <= -2: 0.866 (n=628) vs 0: 0.896; travel miles bins all 0.891 to 0.901. Standard error for a 2,374-game cell at 0.89 is about 0.006, the b2b gap is about 2.5 standard errors in the pooled cell, but the vacated and tz cells are smaller or noisier.
**Data needed.** On disk (player_features.pkl). No betting line is attached to these legs, so this says nothing about whether the market already prices them.
**Test.** Fit a logistic model for P(10+) on prior-mean tier, minutes baseline, b2b, vacated minutes, home, tz_shift (seasons 2023-24; validate 2024-25; hold out 2026-27 only), then score held-out log loss against the tier-only baseline and check the b2b coefficient's sign stability by season. Kill rule: held-out log loss improvement < 0.001 or b2b sign flips in 2026-27.
**Expected (guess).** At most about 1 to 2 pp per leg: useful as a tie-breaker between two floor legs (prefer the non-b2b, vacated-minutes-up starter), not as a source of 80% legs. Guess: held-out log-loss gain about 0.001.
**Priority.** low. Related: #162; #163; research/VACATED_USAGE_RESULTS.md (runtime OFF); research/nba_factors.
**Sources.** research/web_scout/nba_floor_context_levers_2026-12-02.py ; research/web_scout/nba_floor_context_levers_2026-12-02.out.txt
**Verified.** Computed by the scout from repo files; exploratory; many cells looked at (about 20), so single-cell significance is not corrected; not preregistered.

### Pass 2026-12-03 ~6:30 PM PT (single entry #171: NBA reb/ast floor bands vs points; own-data diagnostic, no Firecrawl)

**scout-2026-12-03-171 — NBA rebound and assist floor legs have their own 80% sanity bands and sit closer to Poisson than points floors do: do not reuse the 10+ pts scoring tiers, and do not treat 10+ reb or 8+ ast as 80% floors**

**Claim.** Scout's own read-only tables (data/nba_factors/player_features.pkl; same starter filter as #163: 10-game EWM minutes >= 28, >= 10 prior games, dnp==0, seasons 2023-25 only). Scoring-tier players are not automatically floor reb/ast legs: 18-22 ppg starters (n=5,249) hit 10+ pts at 0.918 but reb>=4 only 0.731 and ast>=4 only 0.623. Stat-specific bands that clear a Wilson 95% lower bound of 0.80: reb>=4 at prior 6-8 rpg 0.863 (n=3,717; 0.852-0.874; blowout |margin|>=15: 0.817); reb>=6 at prior 8-10 rpg 0.825 (n=2,153; 0.809-0.841; blowout 0.779, and 2025 alone was 0.799); reb>=6 at prior 10-12 rpg 0.919 (n=1,574; 0.905-0.932; blowout 0.888); reb>=8 at prior 12+ rpg 0.884 (n=586; 0.855-0.907; blowout 0.856). Assist: ast>=3 at prior 5-7 apg 0.899 (n=5,254; 0.891-0.907; blowout 0.879); ast>=4 at prior 7-9 apg 0.921 (n=1,472; 0.906-0.933; blowout 0.874); ast>=6 at prior 9+ apg 0.895 (n=535; 0.867-0.919; blowout 0.853; only 77 rows in 2025, thin). Cells that do NOT clear 80%: reb>=8 at prior 10-12 rpg 0.794 (n=1,574; Wilson 0.773-0.813); reb>=10 at prior 12+ rpg 0.782 (n=586; 0.746-0.813); ast>=4 at prior 5-7 apg 0.798 (n=5,254; 0.787-0.808); ast>=6 at prior 7-9 0.750; ast>=8 at prior 9+ 0.746. A Poisson(lambda=prior mean) overstates floor probability at raw-p>=0.80 cells by 8.7 pp (points, n-weighted), 4.0 pp (rebounds), and 3.0 pp (assists); e.g. 18-22 ppg Poisson P(pts>=10)=0.995 vs empirical 0.918. In the raw 0.80-0.95 band, n-weighted blowout haircuts are similar across stats (ast -4.1 pp, reb -5.4, pts -6.0), but deep rungs near the edge fall under 80% in blowouts (reb>=6 at 8-10 rpg 0.825->0.779; pts>=15 at 22-26 ppg 0.854->0.783).
**Rule.** Use a stat-specific prior-mean band, not the #163 points-tier table, as a sanity check on any calibrated P for that rung. Do not treat Poisson(lambda=prior mean) P(stat>=k) as a calibrated 80% probability; the empirical shortfall is larger for points than for reb/ast. Do not use 10+ reb or 8+ ast as 80% floor legs in this sample, even for 12+ rpg or 9+ apg starters. Prefer shallow floors (4+ reb, 3+ ast, 10+ pts) over deep rungs sitting just above 80%, which lose several points in blowouts. Treat reb>=6 at 8-10 rpg as borderline (blowout and 2025 both ~0.80).
**Data needed.** On disk: data/nba_factors/player_features.pkl (read-only). Our calibrated leg P and Kalshi asks for reb/ast rungs would come from master.db / snapshots.db (live DBs: a Codex read-only copy, not this scout). No betting line is attached to these base rates, so this is not an edge vs the market.
**Test.** Fit an isotonic or logistic P(stat>=k | prior mean, min_ewm10) on seasons 2023-24, validate 2024-25, hold out 2026-27 only. Score log loss and reliability vs (a) Poisson(prior mean), (b) this raw tier table, (c) our calibrated model P on any 2026-27 reb/ast/pts floor legs we quoted or bought. Also re-check the listed Wilson-safe cells and the borderline reb>=6 / 8-10 rpg cell in 2026-27 with Wilson CIs. Kill rule: if 2026-27 point rates in the listed Wilson-safe cells have a Wilson upper bound below 0.80 (or a point rate below 0.77 with n>=200), the band is not stable; or if our model already sits within 2 pp of the empirical rate in those cells, the table is only a veto/sanity check, not a new calibrator.
**Expected (guess).** Expands the 80% floor universe to reb 4+/6+ and ast 3+/4+ (and a thin ast 6+ for 9+ apg) and vetoes false 80% candidates (10+ reb, 8+ ast, and 4+ reb on scorers who don't rebound). If the points model is Poisson-like, it will overstate 10+ pts P by several points (8-12 pp in the 14-22 ppg cells vs Poisson). Guess: a handful of additional qualifying legs per NBA slate; main value is the veto and the stat-specific band. Not an edge claim: no prices were used.
**Priority.** medium. Related: #162; #163; #170.
**Sources.** research/web_scout/nba_reb_ast_floor_vs_pts_2026-12-03.py ; research/web_scout/nba_reb_ast_floor_vs_pts_2026-12-03.out.txt ; data/nba_factors/player_features.pkl (read-only)
**Verified.** Computed by the scout from repo files; exploratory; not preregistered; same survivor filter as #163 (starters with a minutes baseline, no DNPs); 2023-25 only; 2026-27 held out (the pickle has only 41 season-2026 rows); no betting line attached; the blowout split uses ex-post |final margin|, which is not known pregame.

### Pass 2026-12-03 ~7:10 PM PT (single entry #172: NBA 3PM floor bands vs Poisson; own-data diagnostic, no Firecrawl)

**scout-2026-12-03-172 — NBA 3PM floor legs (1+/2+ threes): naive Poisson(prior-10 3PA x long-run 3P%) is overconfident by 2-6 pp for high-volume shooters; shrinking 3PA toward the player's expanding mean plus a negative-binomial (var/mean ~1.16) fixes it out of sample**

**Claim.** Scout's own read-only tables (data/nba_factors/player_features.pkl; starters with min_ewm10 >= 28, n_prior >= 10, dnp==0, seasons 2023-25; n=24,228). p_3pa10 checked as strictly prior (equals the shifted 10-game mean exactly). Naive lambda = p_3pa10 x p_3p_long. Realized vs Poisson: prior 3PA 6-7 (n=3,489) 1+ 0.869 vs 0.906, 2+ 0.641 vs 0.684; 7-8 (n=2,656) 1+ 0.910 vs 0.936, 2+ 0.727 vs 0.762; 8-9 (n=1,751) 1+ 0.925 vs 0.956, 2+ 0.762 vs 0.819; 9+ (n=1,710) 1+ 0.958 vs 0.975, 2+ 0.844 vs 0.886. Under 5 prior 3PA it is roughly calibrated. Gap is stable each season (7+ 3PA: 1+ real 0.930/0.931/0.921 vs pred 0.952/0.954/0.953). 3PM var/mean 1.13-1.25 per bin. Cause seen: realized 3PA regresses (bin 8-9 averages 7.89 3PA). Fit on 2023-24, tested on 2025: tpa ~ 0.594 x prior10 + 0.414 x expanding mean; with NB disp 1.163: 1+ at P>=0.80 pred 0.888 real 0.888 (n=4,471), naive 0.900 vs 0.874 (n=5,160); 2+ at P>=0.80 pred 0.843 real 0.837 (n=582), naive 0.853 vs 0.791 (n=1,050).
**Rule.** For any model-derived 3PM rung: lambda = (0.59 x prior-10 3PA + 0.41 x season/expanding 3PA mean) x long-run 3P%; P(3PM>=k) from NB with var/mean ~1.16 (refit), not Poisson on recent 3PA. Treat 2+ threes as an 80% leg only when shrunk-NB P >= 0.80 (in 2025 that was ~580 starter games, mostly 9+ 3PA shooters); 1+ threes is the main 80%+ 3PM rung. Note models/lab/kalshi_alt.py already uses NB dispersion for market-anchored alt lines; this is about our own-model mean and the 80% gate, not the market-anchored path.
**Data needed.** On disk: data/nba_factors/player_features.pkl (read-only). Kalshi 3PM rung asks and our calibrated P would come from live DBs (Codex read-only copy only, never the live file). 2026-27 player game logs needed for holdout.
**Test.** Refit shrink weights and dispersion on 2023-24 (+2025 for production), score 2026-27 only: reliability of 1+/2+ 3PM at P>=0.80 and 0.90 with Wilson CIs, log loss vs naive Poisson and vs any current 3PM path. Kill if the held-out shrunk-NB 0.80+ bin is not within 1.5 pp of predicted or does not beat naive Poisson log loss. If Kalshi asks are available, check whether 1+ threes asks under shrunk-NB P are +EV after fee.
**Expected.** Measured (exploratory, 2025 test): removes about 2.5 pp overconfidence on 1+ threes and about 6 pp on 2+ threes in the P>=0.80 bin. Guess: drops roughly half of naive 2+ threes candidates from the 80% pool and keeps 1+ threes legs for 7+ 3PA starters (about 0.92-0.93 real).
**Priority.** medium. Related: #35; #84; #108; #163; #171; models/lab/kalshi_alt.py.
**Sources.** research/web_scout/scout172_3pm_floor_bands.py ; research/web_scout/scout172_3pm_floor_bands.out.txt ; research/web_scout/scout172_fix_check.py ; research/web_scout/scout172_fix_check.out.txt ; data/nba_factors/player_features.pkl
**Verified.** Computed by the scout from repo files this pass; exploratory; not preregistered; survivor filter (starters with minutes baseline, no DNPs) so DNP/scratch risk is not in these rates; no betting lines attached.

## #173 NHL-PROP-OVER-BIAS-AND-HIGH-P-UNDER-CAP (calibration, medium; NHL SOG/points props and NHL under legs for the 80% rule) — 2026-12-03
- Claim (computed, exploratory, from data/engine/quotes_nhl.pkl, 54,571 near-close book quotes, 2023-26): with power de-vig, NHL prop overs hit below price: points -1.71 pp (n=7,572, se 0.57), SOG -2.20 pp (n=6,726, se 0.61); negative in 7 of 8 market-seasons. Extends #45, which covered NBA/NFL/MLB but not NHL.
- High-p unders (power de-vig): p>=0.80 n=553 price 0.886 hit 0.881; p>=0.85 n=393 0.912 vs 0.903; p>=0.90 n=249 0.933 vs 0.900. Proportional de-vig undervalues them (+3.4 pp at p>=0.80, n=443). 548 of 553 are points under 1.5, mostly 2023, mostly BetRivers/Unibet.
- Rule: shade NHL prop overs -2 pp / unders +2 pp vs power price; power/Shin only for unders; cap NHL under legs at 0.90 market-implied (or -3 pp above 0.90).
- Test: fit 2023-25, score 2026-27 only; kill the shift if gap > -0.5 pp on n>=2,000 per market; kill the cap if 0.90+ unders land within 1 pp on n>=200.
- Expected: measured ~2 pp over bias, ~3 pp overconfidence above 0.90 (exploratory). Kalshi NHL prop asks untested (guess: same direction).
- Sources: research/web_scout/scout173_*.py and .out.txt. Verified: scout-computed, not preregistered, thin high-p sample.

## #174 PROP-BOOK-CONSENSUS-BEATS-ANY-ONE-BOOK; SHRINK OUTLIERS (calibration, medium; NBA/NHL/NFL props and any leg p from one book or one Kalshi rung) — 2026-12-03
- Claim (computed, exploratory, data/engine/quotes_{nba,nhl,nfl}.pkl, >=3 books, power de-vig, each book vs leave-one-out mean of the others): no book clearly beats the rest (best is NFL Fanatics, -1.80e-3 log loss, se 0.75). Clearly worse: NBA BetMGM +1.01e-3 (se 0.18), BetRivers +1.10e-3 (se 0.30); NHL Bovada +1.32e-3 (se 0.38); NFL BetMGM +1.24e-3 (se 0.34).
- When one book is >=3 pp off the rest, the outcome moves only 0.18 of the gap in NBA (n=32,539), 0.37 in NHL (n=2,657) and 0.41 in NFL (n=5,240). At >=5 pp: NBA 0.13 (n=4,514), NFL -0.08 (n=506).
- Rule: p_leg = p_cons + lambda x (p_outlier - p_cons), with lambda about 0.2 for NBA and 0.4 for NHL/NFL. Never take one book's or one Kalshi rung's off-consensus price as the truth.
- Test: fit on 2023-25, score 2026-27 only, and repeat with Kalshi as the outlier. Kill if lambda refit is above 0.7 or the shrink does not beat raw p in log loss on n>=5,000.
- Sources: research/web_scout/scout174_prop_book_sharpness.py/.out.txt. Verified: scout-computed, not preregistered.

## #175 NFL-YARDAGE-LINE-VALUE-UNDERPRICED (pricing, medium; NFL rec/rush yards props and Kalshi yardage rungs; NBA points +/-1) — 2026-12-03
- Claim (computed, exploratory, data/engine/quotes_nfl.pkl and quotes_nba.pkl): I compared each player-game's modal-line consensus with off-modal lines from other books. Price change vs realized hit-rate change per point of line: NFL rec yds -0.0071 vs -0.0162 (se 0.0009, n=14,375); NFL rush yds -0.0083 vs -0.0155 (se 0.0012, n=6,881). Count markets match: NFL receptions -0.206 vs -0.199, NBA ast/reb/3PM within about 0.007. NBA points at +/-1: 0.052 vs 0.063-0.067 (se 0.003).
- Rule: yardage legs use about 0.016 per yard near the median, not the book's 0.007-0.008. Line-shop to the best yardage number. Convert book yardage lines to Kalshi rungs with a fitted distribution, not price-per-line.
- Test: fit on 2023-25, score 2026-27 only. Kill if the realized slope is below 1.2x the book slope, or best-number sides don't beat price by 1 pp on n>=2,000.
- Sources: research/web_scout/scout175_line_slope.py/.out.txt. Verified: scout-computed, not preregistered, near-median only.

## #176 NFL-PROP-HOT-STREAK-OVERPRICED (behavioral/pricing, medium-high; NFL rec yds/receptions/rush yds props; NBA null) — 2026-12-03
- Claim (computed, exploratory, data/engine/quotes_nfl.pkl, power de-vig consensus): players in the top quintile of prior-5-game residual (outcome minus price, mean +0.31) post a next-game residual of -0.0587 (se 0.0135, n=1,339). Under hit 0.560 vs price 0.501. Bottom quintile +0.0027.
- Holds in every season (2023 -0.072, 2024 -0.039, 2025 -0.068) and every market (rec yds -0.065, receptions -0.049, rush yds -0.069). Lines had already risen 8.51 yds on average. NBA is flat (slope -0.009, n=54,212); NHL is too small to read.
- Rule: for NFL hot-streak players (top quintile, cut to refit), use p(over) minus about 5 pp. Keep their overs out of high-floor parlays and look at the under.
- Test: fix the cut and haircut on 2023-25, score 2026-27 only. Kill if the top-quintile residual is above -0.02 on n>=300.
- Sources: research/web_scout/scout176*.py/.out.txt. Verified: scout-computed, not preregistered, pooled quintile cuts.

## #177 NFL-OVER-BIAS-BY-KICKOFF-WINDOW (calibration, low-medium; NFL yardage/receptions props by slot) — 2026-12-03
- Claim (computed, exploratory, data/engine/quotes_nfl.pkl, 2023-25, game-clustered): over residual in the Sunday 1-7 pm ET slate is -0.0122 (se 0.0050; 451 games, 12,863 props). Standalone windows (Thu/Fri/Sat/SNF/Mon) are +0.0081 (se 0.0108; 110 games, 3,533 props). The gap is about 2.0 pp (about 1.7 se) and points the same way all 3 seasons. Rec yds and receptions flip sign; rush yds is negative in both. NBA tip windows: no pattern.
- Rule: haircut NFL overs by window (Sunday day -1.2 pp; rush yds -2.5 pp everywhere; no haircut on standalone rec yds/receptions), not flat.
- Test: fix on 2023-25, score 2026-27 only with game-clustered SE. Kill if the gap is below +0.5 pp or flips on >=100 standalone games.
- Sources: research/web_scout/scout177*.py/.out.txt. Verified: scout-computed, weak (about 1.7 se).

## #178 NO-FAVORITE-PREMIUM-IN-SPORTS-PREDICTION-MARKETS (paper, medium; Kalshi legs at 0.80+ ask, longshot NO sides) — 2026-12-03
- Source: Cardozo & Rivero-Wildemauwe, arXiv:2609.12878 (Polymarket, 588M trades). Overall: <10c buys lose 19.3c per $, >=90c buys earn 0.83c. The pattern is 'surprisingly absent in Sports'. Table 8 Sports: favorite return -0.230% [-0.285,-0.174] equal-weighted, +0.137% [-0.100,0.373] pooled; longshot +2.43% [-0.93,5.79]. Grouping by parent event flips the overall longshot sign (-6.3c vs +4.1c).
- Rule: treat a Kalshi 0.80-0.95 ask as fair-or-rich (no favorite bonus); a leg needs model_p >= floor and >= ask + fee; no 'structural' 90c NO buys; grade leg-vs-ask per leg AND per game.
- Test: 2026-27 settled Kalshi sports legs at ask >= 0.80, hit minus ask(+fee), game-clustered. Kill if 0.85-0.95 legs beat ask+fee by >= 1.5 pp on n >= 500.
- Verified: abstract and Table 8 read; Polymarket, not Kalshi.

## #179 FOUL-PRONE-STARTERS-NO-FLOOR-HAIRCUT (own data, medium; NBA 10+ pts floor legs) — 2026-12-03
- Claim (computed, exploratory, player_features.pkl, 2023-25, starters min_ewm10>=28, n=16,439): within scoring tiers, top vs bottom tercile of own prior fouls/36 changes 10+ pts hit by +0.5 pp (se 0.55); p_pf36 column -0.04 pp. Foul-prone starters do play about 1-2 min less (e.g. 31.0 vs 32.2 in the 14-18 ppg tier) and have more <24 min games (10.9% vs 7.2%), but it does not reach the 10-pt line. DvP top vs bottom tercile +1.1 pp (about 2 se), only in the 14-18 ppg tier, reversed for 26+ ppg.
- Rule: no foul/ref-crew haircut on points floor legs; keep foul-proneness for rebounds unders and minutes props (S19/X3). DvP at most a 1 pp nudge for 14-18 ppg starters.
- Test: fix on 2023-25, score 2026-27 only, player-clustered. Start a haircut only if the high-foul tercile is >= 2 pp lower on n >= 3,000. Also check 15+/20+ floors.
- Sources: research/web_scout/scout179_foul_prone_floor.py/.out.txt. Verified: scout-computed null; not preregistered.

## #180 NO-AGE-HAIRCUT-ON-NBA-FLOOR-LEGS (own data, low-medium; NBA 10+/15+/20+ pts floors) — 2026-12-03
- Claim (computed, exploratory, player_features.pkl 2023-25, starters, n=16,439): tier-adjusted 10+ residual: 34+ +0.6 pp (se 0.62), 30-33 -1.7 pp (se 0.64), <25 +0.5, 25-29 +0.1. 34+ on b2b +0.4 pp (se 1.5). It's not monotonic, so the 30-33 dip is probably player noise (SEs not clustered). Odd cell: <25 starters at 26+ ppg hit 10+ 0.943 (n=383) vs 0.988 for 25-29.
- Rule: no age or age x b2b term in floor p. Check the young-star variance with player-clustered SE first.
- Test: score 2026-27 only; add a haircut only if 30+ is >= 2 pp lower on n >= 2,000 with a clustered CI that excludes 0.
- Sources: research/web_scout/scout180_age_floor.py/.out.txt. Verified: scout-computed null; not preregistered.

## #181 SCORING-VOLATILITY-FLOOR-FILTER (own data, medium-high; NBA 10+/15+ pts floors) — 2026-12-03
- Claim (computed, exploratory, player_features.pkl 2023-25, starters, n=15,193, 170 players): within scoring tiers, the top prior-points-CV tercile hits 10+ about 3.2 pp less than the bottom (player-cluster se 0.68); 15+ also -3.3 pp (se 0.99). 14-18 ppg: 0.847 vs 0.786. A normal with shrunk sd (50% own, 50% tier) gives the best Brier; raw own sd is worse. The #180 young-star dip is mostly high-CV players.
- Rule: shrunk own-sd in floor p, or drop top-CV-tercile 14-22 ppg starters from 80% legs unless p clears the floor after a 3 pp cut.
- Test: fix on 2023-25, score 2026-27 only, player-clustered; kill if the gap is above -1 pp on n >= 3,000 or the live model already has player sd.
- Sources: research/web_scout/scout181_cv_floor.py/.out.txt. Verified: scout-computed; not preregistered.

### scout-2026-12-03-175c — CORRECTION to scout-2026-12-03-175 (rule 3 retracted)
- Date: 2026-12-03 ~11:35 PM PT. Prompted by Blindspots Bot, research/blindspots/2026-12-03_scout175-book-slope-artifact.md (fdb7df47b).
- Retracted: #175's claim that books price yardage at ~0.007-0.008 per yard while outcomes move ~0.016, its rule to convert Kalshi yardage rungs at ~1.6 pp per yard, and its kill rule (real slope < 1.2x book slope). In the scout's own output each book's off-modal line is de-vigged near 50/50 at every gap (rec yds po 0.5233 at -4 yds, 0.4735 at +4), so the 'book slope' is cross-book disagreement about the median, near zero by construction; the kill rule cannot fail.
- What survives (smaller): hit minus price per line shows the over at the higher of two books' lines runs below its price (rec yds outlier-higher gaps +1..+5: about -0.9 to -6.2 pts; outlier-lower gaps: modal over about -1.9 to -2.4 pts). That is line shopping (take the under at the highest number) plus the known over-bias (#45), not a slope effect.
- Restated test: per (market, gap) cell, hit_o - po and hit_m - pm, game-clustered; fit 2023-25, score 2026-27 only. Claim: the over at the higher line is overpriced by >= 1 pt; kill if the 2026-27 CI contains 0. Kalshi yardage rungs must be priced from a fitted player-level outcome distribution at the actual rung distances, never from near-median cross-book slopes.
- Count props (#175's NBA reb/ast/threes, NFL receptions) table unchanged; no claim drawn from them.

## #182 LEFT-TAIL-DUD-GAMES-NB-OVERCONFIDENT-AT-LOW-FLOORS (own data, high; NBA 10+ pts alt floors / kalshi_alt NB) — 2026-12-03
- Claim (computed, exploratory, player_features.pkl): with one NB dispersion (r=9.9 fit on 2023-24) and mu = prior mean, 2025 holdout 10+ legs priced >= 0.80 hit 0.903 vs p 0.921 (n=4,736, -1.8 pp); high-CV ones 0.850 vs 0.879 (n=1,441). 15+ is calibrated and 20+ is underconfident, so the left tail is fatter than NB. Player-shrunk dispersion didn't help.
- Rule: add a dud-game mixture d to low-floor p, or cut 10+ floor p about 2 pp (3 pp high-CV) when it comes from a main-line NB extrapolation (as in models/lab/kalshi_alt.py).
- Test: run kalshi_alt.fair_probability with real main lines for floors 2-8 points below main, 2023-25 and then 2026-27 holdout; kill if within 0.7 pp on n >= 2,000.
- Sources: research/web_scout/scout182_alt_dispersion.py/.out.txt. Verified: scout-computed with a proxy mu; not preregistered.

## #183 ALT-FLOOR-BIAS-IS-ROLE-PLAYERS-NOT-STARS (own data, high; NBA points alts / kalshi_alt) — 2026-12-04
- Claim (computed, real near-close lines from quotes_nba.pkl, saved kalshi_alt dispersion artifact fit 2023-24, 2025 holdout, alts 3-10 points below main, p >= 0.80): main < 10: p 0.916 vs hit 0.888 (-2.8 pp); 10-15 -3.0 pp; 15-20 +0.6; 20-25 -1.2; 25+ +0.6. By p: 0.90-0.95 -2.4, 0.95+ -2.9. tailcal.json already cuts points low tails by distance only (e.g. -2.45 pp), not by line level. Revises #182 (proxy mu exaggerated the star bias).
- Rule: points tail haircut keyed on main line (about -3 pp below 15, about 0 at 15+), or 5-point dispersion buckets under 20. Prefer star floors; avoid low-line role-player floors for 80% legs.
- Test: full chain (NB + tailcal) on 2025, then 2026-27 only, by main-line bucket, game-clustered; kill if the <15 vs >=15 gap is under 1.5 pp on n >= 300 games.
- Sources: research/web_scout/scout183*.py/.out.txt. Verified: scout-computed; not preregistered.

## #184 ALT-FLOOR-CALIBRATION-BY-MARKET (own data, high; NBA reb/ast/3PM alts / kalshi_alt) — 2026-12-04
- Claim (computed, quotes_nba.pkl 2025 near-close, saved artifact NB fit 2023-24, p >= 0.80 alts): assists calibrated (main <8: -0.4 to +0.6 pp); rebounds about -1.3 pp off main < 6, -2.8 at 10+ (thin); threes off 1.5 line -2.5 pp. Points (#183): about -3 pp for main < 15, about 0 at 15+.
- Rule: at equal p, prefer assists, then star points, then rebounds; haircut 3PM 1+ (1.5 line) about 2.5 pp and role-player points about 3 pp; check tailcal overlap.
- Test: full chain by market x line bucket, 2025, then 2026-27 only; kill if all market gaps are within 1 pp on n >= 300 games each.
- Sources: research/web_scout/scout184_reb_ast_alt.py/.out.txt. Verified: scout-computed; not preregistered.

## #185 NHL-SOG-ALT-FLOORS-OVERCONFIDENT-BELOW-0.90 (own data, medium; NHL SOG alts / kalshi_alt) — 2026-12-04
- Claim (computed, quotes_nhl.pkl near-close, saved artifact NB r=23.42 fit 2023-24, seasons 2025+2026 ≈188 games): SOG alts p 0.70-0.80 -2.9 pp, 0.80-0.85 -0.8, 0.85-0.90 -2.9, 0.90-0.95 +0.7, 0.95+ -0.1. Noisy by season. NHL points thin; main-line unders >= 0.80 hit 0.926 vs p 0.824 (n=54).
- Rule: NHL SOG floor legs count for the 80% rule only at p >= 0.90; cut 0.80-0.90 by about 2 pp.
- Test: full chain on 2026-27 only, game-clustered; kill if 0.80-0.90 is within 1 pp on n >= 150 games.
- Sources: research/web_scout/scout185_nhl_alt.py/.out.txt. Verified: scout-computed; thin; not preregistered.

## #186 ROLE-PLAYER-BIAS-SURVIVES-DISTANCE-CALIBRATION (own data, high; NBA points alts) — 2026-12-04
- Claim (computed, quotes_nba.pkl 2025, saved NB artifact, distance in sd as edge_lab/tail_cal.py): at the same distance band, main <15 alts are 2.4 pp more overconfident than main >=15 (game-cluster se 0.64). [-1.5,-1.0) sd: -3.3 vs -1.0 pp; [-1.0,0): -2.7 vs +1.2 pp. Beyond -1.5 sd both are overconfident (about -2 pp).
- Rule: add main-line group as a second tail-cal key (or 5-point dispersion buckets under 20).
- Test: refit on 2023-24, validate on 2025, score 2026-27 only; kill if the adjusted gap is above -1 pp on n >= 300 games.
- Sources: research/web_scout/scout186_line_vs_distance.py/.out.txt. Verified: scout-computed; not preregistered.

## #187 GROUP-KEYED-PLATT-FIXES-ROLE-PLAYER-ALT-BIAS (own data, high; NBA points alts) — 2026-12-04
- Claim (computed, quotes_nba.pkl, fit 2023-24, test 2025): finer NB dispersion buckets don't fix the role-player gap (<10 -3.0, 10-15 -2.2 pp). A Platt recalibration keyed on main-line group (role <15: a 0.132, b 0.780; star: 0.017, 0.917) moves the >=0.80 gap to role -0.2, star +0.9; pooled Platt over-cuts stars (+2.0). Brier raw 0.14489, pooled 0.14483, group 0.14474.
- Rule: p_cal = sigmoid(a_g + b_g x logit(p_NB)) by group for the 80% gate; avoid a pooled recalibration.
- Test: frozen coefficients, 2026-27 only, game-clustered; kill if it doesn't beat pooled on Brier with role gap within 1 pp on n >= 300 games.
- Sources: research/web_scout/scout187*.py/.out.txt. Verified: scout-computed out-of-sample; not preregistered.

## #188 ALT-FLOOR-GAP-BY-SEASON-PHASE-AND-BOOK-COUNT (own data, medium; NBA points alts / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, quotes_nba.pkl near-close modal lines, saved artifact NB fit 2023-24, alts 1-12 below main, p >= 0.80, game-clustered se, 2024+2025 seasons): role (main<15) Oct-Nov -3.20 pp (se 0.52), Dec-Jan -3.07 (0.43), Feb-Apr -1.90 (0.38); star 0.00 / -1.62 / -0.63. Dec-Jan beats Feb-Apr for overconfidence in each season and both groups. Book count: role 1-3 books -3.68, 4-5 -2.43, 6+ -2.11; star -2.22 / -1.26 / +0.37. The 1-3 book penalty holds both seasons.
- Rule: add Dec-Jan and thin-book (<=3 books) terms to the #187 Platt (p_cal = sigmoid(a_g + b_g logit p + c_phase + d_thin)). Interim guess: about -1 pp Dec-Jan, about -1.5 pp thin-book; prefer 6+ book legs at equal p.
- Test: fit 2023-25, score 2026-27 only, game-clustered; kill phase if the Dec-Jan vs Feb-Apr gap is within 0.5 pp or its CI covers 0 on n >= 150 games; kill thin-book if within 0.7 pp. quotes_nba.pkl has no 2026-27 rows, so an offline export is needed.
- Sources: research/web_scout/scout188_alt_gap_by_phase.py/.out.txt. Verified: scout-computed; legs overlap within player-games (use clustered se); cause of the Dec-Jan dip unknown.

## #189 LINE-DISAGREEMENT-NOT-A-CALIBRATION-KEY (own data, low-medium; NBA points alts / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, #188 setup, 2024+2025, game-clustered se): by cross-book line range, role legs agree -3.68 pp (se 0.54), range1 -1.65, range2+ -2.65; star -0.42 / +0.02 / -1.05. U-shaped, not monotone; the range mix shifted heavily between seasons. Modal price sd terciles also U-shaped. Steady cell: unanimous-line role legs -3.46 (2024), -4.26 (2025), -3.12 with 4+ books.
- Rule: no disagreement or price-sd term in the #187/#188 calibrator. Optional: flag unanimous-line role legs for about 1 pp extra haircut (guess).
- Test: 2026-27 only, after the #187 Platt; keep the flag only if unanimous is >= 1 pp worse with a CI excluding 0 on n >= 150 games, else close.
- Sources: research/web_scout/scout189_line_disagreement.py/.out.txt. Verified: scout-computed; mostly a null.

## #190 EARLY-ENTRY-LEG-CALIBRATION-UNMEASURED (own data, high; NBA points alts priced early) — 2026-12-04
- Claim (computed): quotes_nba.pkl modal points lines are snapshotted about 10 min before tip (lead quantiles 5% 0.15 h, median 0.16 h, 95% 0.32 h). Of 2024+2025 p>=0.80 alt legs, 66,038 were under 15 min, 5,558 at 15 min-1 h, and 291 at 1 h+ (14 games). So every alt-floor haircut so far (#182-#189) is a near-close number; early-entry legs are unmeasured. Late (6pm+ PT) tips look worse (role -4.2, star -7.4 pp) but on only 20 games, which is noise.
- Rule: until measured, apply the #187/#188 haircuts to early legs plus a provisional extra cut (guess about 1 pp for role legs entered >3 h out); keep the pre-entry injury recheck.
- Test: build T-6h/T-2h/T-30m/T-10m prop snapshots (offline export or Odds API historical props), apply the frozen #187 Platt, compare by lead, game-clustered; fit 2024-26, hold out 2026-27; keep an early haircut only if T-2h+ is >= 1 pp worse with a CI excluding 0 on n >= 150 games.
- Sources: research/web_scout/scout190_lead_time.py/.out.txt. Verified: lead distribution computed; effect size a guess.

## #191 NFL-ALT-FLOORS-RECEPTIONS-OK-YARDS-NEED-LINE-KEYED-DISPERSION (own data, high; NFL prop alts) — 2026-12-04
- Claim (computed, exploratory, quotes_nfl.pkl near-close modal lines; no NFL prop dispersion in the kalshi_alt artifact): pooled NB fit 2023-24, scored 2025, game-clustered. Receptions r=17.0: p 0.80-0.85 -3.4 pp (se 1.5), 0.85-0.90 -1.4, 0.90-0.95 -1.1, 0.95+ -0.4. Receiving yards r=1.09: p>=0.80 by main-line tercile low -8.1 (se 1.3), mid -1.2, high +6.1; 5-15 yards below main -6.5 to -12.2, 35-40 below +4.2 to +6.3. Rushing yards r=1.46: low -4.7, high +4.8.
- Rule: receptions floors usable for >=80% legs (about 1.5-3 pp haircut in the 0.80-0.90 band, guess); yardage needs line-keyed dispersion (or gamma/lognormal) before use; meanwhile skip yardage floors except far below a high main line.
- Test: freeze on 2023-24, validate 2025, hold out 2026 only; receptions kill if 2026 p>=0.80 misses by >2 pp (CI excluding 0, n>=100 games); yardage fix must be within 1.5 pp in every tercile.
- Sources: research/web_scout/scout191_nfl_alt.py/.out.txt. Verified: scout-computed; not preregistered.

## #192 NFL-YARDAGE-BUCKETED-DISPERSION-PLUS-HAIRCUT (own data, medium-high; NFL yardage alts) — 2026-12-04
- Claim (computed, exploratory, quotes_nfl.pkl, NB r per main-line bucket fit 2023-24, scored 2025, game-clustered): receiving yards r 0.79 (<30) to 3.66 (80+); by p band 0.80-0.85 +0.3 pp, 0.85-0.90 -2.9, 0.90-0.95 -3.6, 0.95+ -2.6; by bucket -3.4 / -3.4 / +1.3 / -2.6 (pooled-NB terciles were -8.1 / -1.2 / +6.1, #191). Floors 5-10 below main still -6.8 to -14. Rushing r 0.87 to 5.13; 0.80-0.85 -4.8, 0.85-0.90 -3.2; 80+ lines -15.3 (n 123, 12 players, thin). Zero-yard games: 20% of <30-yd receiving lines.
- Rule: bucketed r minus about 3 pp (guess); no floors within 10 yds of main; no 80+ rushing floors; prefer receptions floors.
- Test: freeze on 2023-25, score 2026 only; drop the haircut if 2026 p>=0.85 yardage legs are within 1 pp without it; drop yardage legs if they stay >2 pp overconfident after it (n>=100 games).
- Sources: research/web_scout/scout192_nfl_yds_bucket.py/.out.txt. Verified: scout-computed; one test season.

## #193 PHASE-EFFECT-IS-POINTS-ONLY (own data, low-medium; NBA reb/ast/3PM, NHL SOG alts) — 2026-12-04
- Claim (computed, exploratory, #188 setup): Oct-Nov / Dec-Jan / Feb-Apr gaps at p>=0.80: rebounds -1.20 / -0.53 / -1.02 pp; assists -0.16 / -0.82 / -0.88; threes -1.26 / -1.28 / -1.24; NHL SOG -2.28 / -0.69 / -0.59. Dec-Jan isn't worse than Feb-Apr in both seasons for any of them (points was, #188).
- Rule: no phase term outside points; points phase term only if it survives 2026-27. Flat haircuts: reb about 1 pp, 3PM about 1.3, ast about 0.6 (overlaps #184).
- Test: 2026-27 only; reopen per market only if Dec-Jan is >=1 pp worse with CI excluding 0 on n>=150 games.
- Sources: research/web_scout/scout193_phase_other_markets.py/.out.txt. Verified: scout-computed null.

## #194 NFL-RECEPTIONS-FLOORS-BY-SLOT (own data, low; NFL receptions alts) — 2026-12-04
- Claim (computed, exploratory, quotes_nfl.pkl, NB r=17.02 fit 2023-24, floors 1-4 below main, p>=0.80, game-clustered): standalone +0.04 pp (se 0.80), Sunday early -0.75 (0.44), Sunday late -1.77 (1.27). 2025 out of sample: -0.05 / -1.64 / -2.60. 2024 Sunday slots were positive, so it isn't consistent.
- Rule: no slot term; optional about 1 pp extra cut on Sunday receptions legs; at equal p prefer standalone-game receptions floors.
- Test: 2026 only; add a Sunday term only if Sunday minus standalone <= -1 pp with a CI excluding 0 on n>=100 Sunday games.
- Sources: research/web_scout/scout194_nfl_rec_slot.py/.out.txt. Verified: scout-computed; mostly a null.

## #195 ALT-FLOOR-BIAS-IS-TAIL-SHAPE-NOT-ANCHOR (own data, medium; NBA points alts / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, quotes_nba.pkl, artifact NB, alts 1-12 below main, p>=0.80, game-clustered): main-line over bias (p - hit) 2023-24 role 0.98 pp, star 3.31; 2025 role 1.09, star 0.99. De-biasing the anchor moves 2025 role alt gap -2.78 to -2.61 (se 0.37) and stars -0.31 to +0.62; Brier 0.14489 to 0.14441. Main-line juice buckets: no usable signal (88% of prices are 0.47-0.53).
- Rule: no anchor shift for alt floors; keep the #187 role/star Platt. Refit any main-line over de-bias each season.
- Test: 2026-27, Platt vs Platt + de-bias; keep the de-bias only if role moves >0.5 pp toward 0, Brier improves, and stars stay within +1 pp.
- Sources: research/web_scout/scout195*_*.py/.out.txt. Verified: scout-computed.

## #196 DUD-GAME-MIXTURE-BEATS-PLATT-FOR-ALT-FLOORS (own data, high; NBA points alts / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, quotes_nba.pkl near-close lines, artifact NB r): mixture (1-d) NB(mu,r) + d NB(c mu,r), mu re-solved to the main-line p, (d,c) fit by likelihood 2023-24: role d=0.024, c=0 (point mass at 0 points); star d=0.012, c=0.215. 2025 legs p>=0.80, game-clustered: role gap -2.78 to -0.77 pp (se 0.36), star -0.31 to +0.44; role by band -1.31 / -0.95 / -0.06. Brier all alts: plain 0.14489, #187 Platt 0.14474, mixture 0.14322. Platt left stars at +0.94 and the 0.80-0.85 band underconfident (+1.5).
- Rule: swap the NBA points PROP branch in kalshi_alt to the mixture; keep #187 Platt as fallback.
- Test: freeze on 2023-25, score 2026-27 only; promote if best Brier and role and star gaps are within 1 pp; kill if role is worse than -1.5 pp on n>=150 games. Try it on rebounds/threes next.
- Sources: research/web_scout/scout196_dud_mixture.py/.out.txt. Verified: scout-computed, out of sample on 2025.

## #197 DUD-MIXTURE-IS-POINTS-AND-1+THREES-ONLY (own data, medium; NBA reb/ast/3PM alts / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, #196 method on quotes_nba.pkl, (d,c) fit 2023-24, scored 2025, p>=0.80 legs, game-clustered): threes line<2 (1+ floors) d=0.058 c=0.291, gap -2.53 pp (se 1.12, 412 games) to -0.86, test NLL improves; threes line>=2 d=0, no change. Rebounds line<5 d=0.981 c=0.526 (dispersion reshape, not a dud), gap -1.27 to -1.17 (0.80-0.90 band -2.0 to -1.8); high -0.79 to -0.50. Assists already calibrated (-0.20 / -0.28); mixture overshoots low lines (+0.54) and worsens test NLL.
- Rule: mixture for points (#196) and 0.5/1.5 threes only; nothing for assists; rebounds low lines keep about 1.2 pp haircut or refit r per half-line (artifact uses one r for 0-10; cause is a guess).
- Test: freeze on 2023-25, score 2026-27 only; threes kill if worse than -1.5 pp on n>=150 games; rebounds pick flat haircut vs per-line r by which lands within 0.5 pp.
- Sources: research/web_scout/scout197_dud_mixture_other.py/.out.txt. Verified: scout-computed; threes sample thin.

## #198 REBOUNDS-FLAT-HAIRCUT-NOT-PER-LINE-R (own data, medium; NBA rebounds alts / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, quotes_nba.pkl, alts 1-6 below main, p>=0.80, game-clustered, 2025 scored): per-main-line NB r fit 2023-24 (1.5: 8.3 ... 4.5: 18.2 ... 9.5: 42.5; artifact uses 17.5 for 0-10) slightly improves test NLL (2.25357 to 2.25315) but not floor calibration (low -1.27 to -1.09 pp, high -0.79 to -1.22; Brier 0.12822 to 0.12826). A flat haircut fit on 2023-24 (-0.91 low, -0.94 high) gives 2025 low -0.34 (se 0.40), high +0.02 (se 0.44), Brier 0.12801.
- Rule: keep artifact r, subtract 0.9 pp from rebounds floor p, refit each season; drop the per-line-r idea from #197.
- Test: freeze on 2023-25, score 2026-27 only; keep if both groups land within 0.5 pp and Brier improves; kill if unhaircut gap is already within 0.5 pp (n>=150 games).
- Sources: research/web_scout/scout198_reb_line_r.py/.out.txt. Verified: scout-computed.

## #199 NHL-POINTS-FLOORS-POISSON-OK-BUT-OVERPRICED (own data, medium; NHL points legs / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, quotes_nhl.pkl player_points modal near-close lines, consensus no-vig p): the artifact's NHL points r (~916,658, i.e. Poisson) is right on shape: an NB r fit by likelihood on 2023-24 runs to the upper bound (NLL 1.08432 both ways), also on 1.5-line players alone (n=240). But the price level is high. Main 0.5 overs priced 0.60-0.70 hit 2.6 pp under in 2023-24 (n=394, se 2.9) and 2.9 pp under in 2025-26 (n=393, se 2.6). 1+ point alt floors for players on a 1.5 line: 2023-24 p 0.675 vs hit 0.617 (gap -5.8 pp, se 3.7, n=240); 2025-26 gap -2.75 (se 3.9, n=157). Legs at p>=0.80 are rare: 35 in four seasons (26 hit vs mean p about 0.82; too few to read).
- Rule: in models/lab/kalshi_alt.py keep Poisson for NHL points and subtract about 3 pp from every NHL points over or floor p (main 0.5 and the 1+ alt off 1.5), refit each season. Practical effect: NHL points legs belong in the 70%/75% grid cells only when the haircut p still clears the floor; almost none reach 80%.
- Test: freeze the haircut on 2023-25, score 2026-27 only, game-clustered. Keep if the haircut leaves the 0.60+ over gap within 1 pp and Brier improves; kill if the unhaircut 2026-27 gap is already within 1 pp (n>=300 legs).
- Expected effect: measured (exploratory) about 3 pp less overconfidence on NHL points legs; consistent with #173's NHL over bias, now shown points-specific and with the alt route. Samples are small (se 2.6-3.9 pp).
- Sources: research/web_scout/scout199_nhl_points_floor.py/.out.txt. Verified: scout-computed; not preregistered.

## #200 NHL-SOG-SAME-GAME-FLOORS-ARE-INDEPENDENT (own data, medium; NHL SOG 80%+ legs in combos / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, quotes_nhl.pkl shots-on-goal modal near-close lines, artifact NB r=23.4, one leg per player-game = highest floor with model p in [0.80, 0.95)): legs in the same game are close to uncorrelated. Mean residual product / mean squared residual (a rough correlation) is +0.014 (2023), +0.013 (2024), -0.009 (2025), 0.000 (2026). Same-game pair joint hit vs product of model p: -3.57, -0.28, -4.00, -0.28 pp. In 2025-26 the pooled pair gap is -2.11 pp (game-bootstrap 90% CI -4.20 to -0.09, 188 games), which matches the -1.89 pp implied by the -1.10 pp single-leg gap alone under independence. Same-night cross-game pairs only form in 2023 and 2026 (the date field groups oddly). In 2026 the gap is -0.98 pp with near-zero residual product.
- Rule: price NHL SOG same-game stacks as the product of the leg probabilities after the per-leg fix (#185 haircut). No same-game correlation term, and no rule against stacking 2+ SOG legs from one game. Any gap in multi-leg tickets is marginal miscalibration, not correlation. This extends #164 (NBA, about zero) to NHL SOG. It does not test IDEA-25 (NHL points NO, night shock).
- Test: on 2026-27 near-close legs, estimate the same-game residual correlation with a game bootstrap. Keep 'independent' if the 90% CI covers 0 and stays within +/-0.03. Kill it (add a correlation term) if the CI excludes 0 on n>=150 games with 2+ legs. Separately, compare Kalshi combo asks for same-game vs cross-game SOG legs at matched leg prices. If Kalshi charges more for same-game legs, that premium has no basis in this data. That comparison is a guess to check, not measured.
- Expected effect: measured (exploratory) about 0 correlation. The practical gain is permission to fill grid cells with same-game SOG legs without an extra cut. Note: there is no team column, so same-team and opposing-team pairs are pooled and could offset each other (untested).
- Sources: research/web_scout/scout200_nhl_sog_samegame.py/.out.txt. Verified: scout-computed; not preregistered.

## #201 NHL-SOG-B2B-NOT-MISPRICED-UNDERPOWERED (own data, low; NHL SOG legs / kalshi_alt) — 2026-12-04
- Claim (computed, exploratory, quotes_nhl.pkl SOG modal near-close lines, artifact NB r=23.4; rest derived from the skater's previous QUOTED game, so "1off"/"2+off" are contaminated by gaps in quote coverage and only "b2b" (quoted on consecutive days) is clean): there is no sign the near-close price misses a skater's 2nd night of a back-to-back on 80-95% SOG floors. Floors: b2b n=219 (29 games) gap -2.61 pp (se 3.01) vs 2+off n=3,803 gap -1.14 (se 0.58); 2025-26 b2b +0.31 (se 2.96, n=179). Main-line overs on b2b in 2025-26: gap -5.60 pp (se 3.98, n=205), shots minus implied mean -0.22 (se 0.10), vs 2+off -0.36 pp / -0.06. That points the same way as the STRATEGY_CONCLUSIONS NHL B2B skater residual, but it is 1.4 se and comes from 2026 only (b2b rows: 33, 7, 15, 190 by season).
- Rule: no B2B haircut on NHL SOG floor legs for now. At most, avoid a b2b skater's main-line SOG over as a 70-75% leg until the test below runs (a guess, not shown).
- Test: join a real schedule (models/nhl_r2/features.py has team rest and back-to-back flags) to the quotes. Fit on 2023-26 and score 2026-27 only, game-clustered. Add a b2b term only if the b2b over gap is worse than the rested gap by >=2 pp with |t|>=2 on n>=400 b2b legs. Otherwise kill it.
- Expected effect: unknown. Measured gaps are within noise; the 2025-26 main-over -5.6 pp is not a usable size.
- Sources: research/web_scout/scout201_nhl_sog_b2b.py/.out.txt. Verified: scout-computed; underpowered null; rest proxy is weak.

## #202 FAR-OVER-TAILCAL-SHOULD-BE-ROLE-KEYED; MIXTURE-ADDS-~0.4PP (own data, medium-low; NBA points far-over rungs / kalshi_alt + tail-cal) — 2026-12-04
- Claim (computed, exploratory, quotes_nba.pkl points modal near-close, artifact NB r; rungs 0.5-1.5 sd above main; role = main <15, star >=15; game-clustered): (1) The #196 dud mixture, with mu re-solved to the main price, raises far-over rung p by about 0.2-0.5 pp. That makes rungs slightly more overconfident: role gap 2025 -3.10 to -3.56 pp, star -4.85 to -5.06, with Brier a little worse each season. (2) The existing single NBA points tail-cal shift (-4.03 / -3.51 pp by sd bin) overcorrects role players and undercorrects stars every season. Role after the shift: +1.77, +1.10, +0.67 pp (2023/24/25). Star: -1.67, -0.50, -1.08. Plain gaps before the shift: role -1.99, -2.66, -3.10; star -5.44, -4.27, -4.85.
- Rule: key the NBA points far-over tail-cal on role vs star. From 2023-24 plain gaps, about -2.3 pp role and -4.9 pp star; by subtraction (not refit) that leaves 2025 at about -0.8 role and 0.0 star, vs +0.67 / -1.08 now. If #196 ships, refit the role shift on mixture probabilities (about -2.8 pp) so the two fixes don't fight.
- Test: refit role/star shifts on 2023-25 (plain and mixture variants), score 2026-27 only, game-clustered. Keep if both groups land within 1 pp and pooled Brier beats the single shift; kill if the single shift already has both within 1 pp on n>=150 games.
- Expected effect: about 1 pp better calibration on far-over rungs (prices about 15-21%). These matter for longshot legs in the big-multiple tickets, not for the >=80% floors.
- Sources: research/web_scout/scout202_mix_far_over.py/.out.txt; data/engine/kalshi_tail_correction.json. Verified: scout-computed; 2025 falls inside the tail-cal's own holdout window, so the 2025 numbers aren't clean out-of-sample for the existing shift.

## #203 FAR-OVER-RUNGS-HIGH-LINE-PLAYERS-OVERPRICED-ALL-NBA-MARKETS (own data, medium-low; NBA reb/ast/3PM far-over rungs / tail-cal) — 2026-12-04
- Claim (computed, exploratory, #202 method on quotes_nba.pkl, rungs 0.5-1.5 sd above main, game-clustered se 0.55-0.92 pp): in all 9 market-seasons (rebounds, assists, threes x 2023/24/25), high-line players' far-over rungs miss by more than low-line players'. Plain gaps, high vs low: rebounds (cut at main 5) -3.84/-0.93, -1.68/-1.04, -1.77/-0.88; assists (cut 4) -1.60/-0.57, -2.65/-1.07, -2.19/-1.26; threes (cut 2) -3.56/-1.18, -2.85/-0.55, -1.36/-1.07. After the existing single shift (reb -1.2/-0.9, ast -1.6/-1.3, 3PM -1.0 pp), low-line players land within about +/-0.8 pp, while high-line players stay at -2.80/-0.64/-0.72 (reb), -0.17/-1.22/-0.76 (ast), -2.54/-1.83/-0.35 (3PM). The high-low difference is shrinking: in 2025 it is -0.89 (reb), -0.93 (ast), -0.29 (3PM) pp.
- Rule: use two groups (low vs high main line) for every NBA far-over tail-cal shift, matching #202 for points, where stars needed more cut. Fit the group shifts on the most recent season or with recency weights, because the high-line excess decayed in rebounds and threes. A 2023-24 fit would overcorrect 2025 by about 1-2 pp (computed by subtraction).
- Test: refit low/high shifts on 2025 (plus 2026 so far once available), score 2026-27 only, game-clustered. Keep the split if the high group's single-shift gap is worse than -0.5 pp and the split brings both groups within 0.5 pp with better Brier. Kill per market if the 2026-27 high-low difference is within 0.3 pp.
- Expected effect: about 0.5-1 pp on high-line upside rungs (2025 scale). Small; longshot legs only.
- Sources: research/web_scout/scout203_far_over_other.py/.out.txt. Verified: scout-computed; 2025 is inside the tail-cal's own holdout.

## #204 NHL-SOG-FAR-OVER-SPLIT-BY-LINE; NHL-POINTS-TAILCAL-IS-NOISE (own data, low-medium; NHL far-over rungs / tail-cal) — 2026-12-04
- Claim (computed, exploratory, #202 method on quotes_nhl.pkl, rungs 0.5-1.5 sd above main, game-clustered): NHL SOG shows the same pattern as NBA (#202/#203). High-line players (main >=2.5) are overpriced on upside rungs: plain gaps -3.42, -4.09, -2.72, -1.67 pp (2023-26, se 1.1-1.7). Low-line players are less so: -2.26, -1.21, -0.41, -1.27 (se 1.3-2.1). After the single tail-cal shift (-0.9 / -2.9 pp), high stays at -1.67, -2.43, -1.04, -0.02 and low swings to +0.19, +1.38, +2.13, +1.56 (overcorrected in 3 of 4 seasons). NHL points upside rungs (2+ points) are tiny samples (68-125 per cell) and swing from -10.7 to +7.7 pp across seasons. The points tail-cal bins (-8.65 / -0.39 pp) have no stable signal to fit.
- Rule: split the NHL SOG far-over shift by main line (<2.5 vs >=2.5): roughly 0 to -1 pp for low lines and about -2.5 to -3 pp for high lines (a guess from the plain gaps; refit on 2025-26). For NHL points upside rungs, drop the bin shifts and use the flat ~3 pp over-bias from #199, or skip those legs.
- Test: refit split shifts on 2025-26, score 2026-27 only, game-clustered. Keep if both groups land within 1 pp and Brier beats the single shift (n>=150 games per group); kill if the high-low difference is under 0.5 pp.
- Expected effect: about 1-2 pp on SOG upside rungs, which price around 22-30%. Longshot legs only, and samples are modest.
- Sources: research/web_scout/scout204_nhl_far_over.py/.out.txt. Verified: scout-computed; not preregistered.

## #205 DISAGREEMENT-ABSORPTION-AS-FAST-MODEL-TEST (paper + method, medium; Kalshi early-entry legs) — 2026-12-04
- Source: Foley, Hartadi, Prakash, Suwanphibun, Vatsal, "NoLBERT Calls It: What Managers Will Say, and When the Market Knows It", arXiv 2611.41813 (Kalshi earnings-call mention contracts). Abstract, quoted: "Added to the Kalshi price a week before the call, it cuts the price's Brier score by 2.3%; the price then moves a third of the way toward the model, as far as the outcomes justify, and has caught up by the hour of the call. Trading on the disagreement earns +5.4 cents per contract after fees on later calls (t = 3.7), against +0.3 cents for the same rule on the price alone." Different market (word mentions, not sports). The method carries over; the numbers do not.
- Claim (our translation, untested): for legs we enter early (hours before tip, per Blaine's early-entry order), the slope beta of (near-tip ask - entry ask) on (model p - entry ask) estimates the share of our model's disagreement the market later absorbs. beta about 0 means the disagreement is noise, consistent with #141. If beta > 0 and outcomes back the same share, the model carries real information and early entry captures it. Every leg yields a price move whether or not it hits, so this test gets usable power far sooner than outcome-based calibration.
- Rule / equation: dAsk_i = a + beta (p_model,i - ask_entry,i) + e_i, clustered by game. Outcome check: y_i - ask_entry,i = a' + gamma (p_model,i - ask_entry,i). The model has real information if beta > 0, gamma > 0 and gamma is close to beta (the paper's "as far as the outcomes justify"). Set the live blend weight on the model to about gamma, capped at beta, instead of the fixed 0.13 NBA / 0.35 NHL weights in IDEA_QUEUE. Fit it per sport and market.
- Data needed: Kalshi ask at entry time and near tip for the same leg tickers. Entry asks are in the paper-trial ledger (data/paper_trial_2026-11-06_to_2026-12-05/ledger.json) and real_kalshi_combos legs files. Near-tip asks would need an offline export from the snapshots store by whoever owns it; this run did not touch snapshots.db.
- Test: fit beta and gamma on paper-trial legs through Nov 30 and hold out December onward (2026-27 only). Kill if beta's 90% CI covers 0 on n>=500 legs, or if gamma < 0.5 beta (the model's moves aren't backed by outcomes). Keep the blend weight from the fit only if held-out leg Brier beats the fixed-weight blend.
- Expected effect: unknown. If beta is about 0, this is cheap proof that the model's disagreement is noise and that leg p should stay at the ask; that is still useful for the >=80% rule. Any edge number would be a guess.
- Verified: abstract quoted from arxiv.org/abs/2611.41813 (fetched this pass). The sports translation and test are the scout's. Not yet run.


## #206 NBA-FIRST-GAME-BACK-NO-FLOOR-HAIRCUT (own data, low; NBA alt floors / main overs) — 2026-12-07
- Claim: Scout's read-only join of near-close modal prop prices (data/engine/quotes_nba.pkl, 2023-25) to player_features.pkl first_back (missed >=3 team games). G1 players play 2.45-3.06 fewer minutes than their 10-game EWM, yet main-line overs vs de-vigged price: points +1.08 pp (se 3.08, n=267) vs normal -1.52; assists +0.97 vs -1.37; rebounds -3.06 vs -1.86; threes -2.45 vs -2.15. Alt floors priced 0.80-0.95 by the saved kalshi_alt NB: all markets G1 -0.67 pp (se 1.52, n=790) vs normal -1.34 (se 0.17); points-only G1 -3.43 (se 2.50, n=267) vs -1.60, but 2023-24 equal (-1.79 vs -1.73) and 2025 -6.50 (se 4.35, n=93). By absence length (all markets): 3-5 games missed -3.15 pp (n=440), 6-10 +2.87 (n=204), 11+ +1.88 (n=146). Exploratory; not preregistered.
- Rule: No first-game-back term in floor p. Optional watch flag: points floors for players back from a 3-5 game absence (possible ~-1.5 to -2 pp extra; guess, within noise).
- Data needed: On disk: quotes_nba.pkl, nba_factors/player_features.pkl (first_back, missed_before), kalshi_alt_dispersion.json. games_since_return is empty in player_features, so G2-G4 could not be tested. Live use needs the official NBA injury report history to know a player is returning.
- Test: Hold out 2026-27: tag returning players from official injury reports; compare G1 floor gap to normal legs, game-clustered. Kill the watch flag if the 3-5 game points-floor gap is within 1 pp of normal at n>=150 legs; add a haircut only if the gap is < -2 pp with se < 1.
- Expected effect: About 0 for most legs (computed); the short-absence points flag is a guess at ~1-2 pp on a small share of legs.
- Why not a repeat: #114 is NFL and literature-only; #185 tested b2b, vacated minutes and rest, not return from absence; alt_factors F could not join first_back leak-free for live use but did not measure historical price calibration.
- Sources: research/web_scout/scout206_return_floor.py/.out.txt. Verified: scout-computed; not preregistered.

*Checked and skipped this pass:* arXiv 2602.19520 (Le 2026, domain calibration on Kalshi/Polymarket; already in repo), 2604.27865 (KellyBench; already in repo). Slate news not checked this pass.


## #207 NBA-ROAD-TRIP-ALTITUDE-NO-FLOOR-HAIRCUT; ROAD-MAIN-OVERS-EXTRA-OVERPRICED (own data, low; NBA alt floors / main overs) — 2026-12-07
- Claim: Scout's read-only join of near-close modal prop prices (data/engine/quotes_nba.pkl, 2023-25, de-vigged) to nba_factors/player_features.pkl (home, trip_game_no, home_after_trip_len, altitude_visitor, b2b), #206 method, game-clustered se. Alt floors 0.80-0.95, all markets, all seasons: road game 1 -1.98 pp (se 0.37, n=13,496), road games 2-3 -1.30 (0.32), road 4+ -1.26 (0.62), home -0.97 (0.25), first home game after 3+ road games -1.71 (0.66). Not monotone in trip depth; 2025 alone flips order (road 2-3 +0.06, road1 -1.96). Visitors at altitude: -1.41 (se 1.95, 17 games), noise. Home vs road floors: 2023-24 -1.03 vs -1.86; 2025 -1.15 vs -1.05. Road b2b floors: 2023-24 -3.76 (se 0.67) vs road rested -1.45; 2025 -0.83 (se 0.94) vs -1.09. Main-line overs hit minus price, home vs road: 2023-24 all markets -1.09 vs -2.46 (se 0.35 each); 2025 -1.20 vs -1.92 (se 0.49-0.50); points only 2025 -0.06 vs -2.06 (se 0.72). Exploratory; not preregistered.
- Rule: No road-trip, homecoming, altitude or road-b2b term in floor p (2025 shows no gap). Optional: extra haircut on road players' main-line over p of about 0.7 pp (computed 2025 gap; points maybe more, about 2 pp but se 0.72 each side), or prefer home players when a main-line over is the leg.
- Data needed: On disk: data/engine/quotes_nba.pkl, data/nba_factors/player_features.pkl, models/lab/artifacts/kalshi_alt_dispersion.json. Live: home/away flag only (already in every leg).
- Test: Hold out 2026-27 only. Floors: kill any travel/b2b floor term if road-minus-home and road-b2b gaps are within 0.5 pp at n>=3,000 legs (expected). Main overs: keep the road haircut only if the 2026-27 road-minus-home over gap is <= -0.5 pp with game-clustered 90% CI below 0 at n>=4,000 legs per side; kill if >= 0. Also check on real Kalshi main-line legs, since the leg_grid_features HOME cells were mixed on Kalshi prices.
- Expected effect: Floors: about 0 (computed null). Main overs: about 0.7 pp on road players' over legs (computed, decaying from 1.4 pp in 2023-24; may shrink further). Not a >=80% floor lever; mainly keeps road/trip/altitude spots in the floor pool.
- Why not a repeat: trip_game_no, home_after_trip_len and altitude_visitor were never scored against prices in research/scout; #201 is NHL b2b; leg_grid_features HOME tested team/game legs on real Kalshi prices, not book player props by venue.
- Sources: research/web_scout/scout207_road_trip_floor.py/.out.txt. Verified: scout-computed; not preregistered.

*Checked and skipped this pass:* arXiv 2305.03780 (boldness-recalibration; skipped earlier, line 1654), 2609.12878 (Polymarket FLB; already in repo), 2612.03168 (Bayesian copula NBA player roles; clustering, no betting test), 2611.33820 (DFS-style roster construction). Slate news not checked this pass.


## #208 NBA-FLOOR-BOOK-SPLIT-ABOVE-LESS-OVERPRICED (own data, medium-high; NBA alt floors, >=80% leg rule) — 2026-12-08
- Claim: Scout's read-only test on data/engine/quotes_nba.pkl (near-close, 2023-25; 75,614 player-game-markets; 43% have books at 2+ different lines). Alt floors with modal-consensus NB p in [0.80,0.95) (saved kalshi_alt NB r; one per player-game-market; game-clustered se). Hit minus p by where the off-modal books sit: none (all books on the modal line) -1.60 pp (se 0.22, n=29,401); off-modal books only BELOW -1.80 (0.41, n=9,260); off-modal books only ABOVE -0.41 (0.28, n=17,868); both sides -2.24 (0.60, n=4,621). Holds in both periods (2023-24 above -0.58 vs none -1.48; 2025 above -0.26 vs none -1.99), in all four markets (points -0.43 vs -2.84; rebounds -0.70 vs -1.53; assists +0.16 vs -1.22; threes -0.54 vs -1.16), and inside each p bin (0.80-0.85: -0.27 vs -1.72; 0.85-0.90: -0.75 vs -1.88; 0.90-0.95: -0.12 vs -0.99). Simply averaging a mean from all books' lines barely moves p (mean shift +0.024 for off_above) and does not fix it (Brier change about 1e-4). Price spread among modal books is not a signal (gap -1.22 to -0.66 across quartiles, low sd group slightly worse). Exploratory; not preregistered.
- Rule: Segment the floor haircut by book line split at entry: if at least one book is a half point (or more) ABOVE the modal line and none below, use a ~0.4 pp haircut on the NB floor p; if all books agree, or any book sits below, use ~1.7 pp (both sides ~2.2). For the >=80% leg rule, prefer off-above legs when two candidate floors are otherwise equal.
- Data needed: On disk: data/engine/quotes_nba.pkl (per-book line + price), models/lab/artifacts/kalshi_alt_dispersion.json. Live: per-book prop lines at placement (Odds API player-prop endpoint returns each book's line), so the flag costs no new source. Not tested on NHL/NFL props or on real Kalshi ask prices.
- Test: Fit nothing new; the three haircuts are fixed from 2023-25. Hold out 2026-27 only: score NBA floor legs p 0.80-0.95 by split class, game-clustered. Keep the split haircut only if (none minus off_above) gap >= 0.6 pp with 90% CI above 0 at n>=3,000 off_above legs; kill if <= 0.2 pp. Also rerun on quotes_nhl.pkl/quotes_nfl.pkl, and on real Kalshi floor legs in data/real_kalshi_combos.jsonl once the leg log carries a book-split flag.
- Expected effect: About +1.2 pp less overpricing on off-above floor legs (computed 2023-25, about a quarter of floors); about 0 change elsewhere. If it holds, it is a direct per-leg calibration lever for the >=80% rule. Guess: real Kalshi effect smaller since Kalshi asks already sit off book consensus.
- Why not a repeat: #175/#175c is NFL off-modal pricing slope, not floor calibration by book split; #166 PropLine sharpness is vendor data across books, not per-leg split direction; #190 is snapshot timing; Nash #(line 862) proposed cross-book dispersion as a noise term for Kalshi but never tested it on props.
- Priority: medium-high (per-leg calibration lever, consistent across seasons, markets and p bins; still in-sample).
- Sources: research/web_scout/scout208_book_disagreement_floor.py/.out.txt. Verified: scout-computed; not preregistered.

*Checked and skipped this pass:* arXiv 2505.21543 (Neuman & Cohen, Boltzmann-informed probabilities, EPL Kelly; no method detail in abstract worth a test), 2608.12291 (Campbell & Engelund, optimal stopping for win-martingales; theory only). Already in repo: 2611.10152, 2609.06739, 2607.14430, 2603.22596. Firecrawl not used this pass. Slate news not checked this pass.



## #209 NBA-FLOOR-SHARP-BOOK-WEIGHTED-CONSENSUS (own data, low-medium; NBA alt floors) — 2026-12-08
- Claim: Scout's read-only test (data/engine/quotes_nba.pkl, near-close, 2023-25). Same 61,150 NBA alt-floor legs for every book (threshold where modal-consensus NB p is 0.80-0.95, saved kalshi_alt NB r); each book's floor p solved from ITS OWN line and no-vig price (392,745 book-leg rows). Brier of book p minus consensus p on the same legs (x1e-4, negative = book better), all seasons: BetOnline -0.65 (se~0.33), FanDuel -0.32 (0.37), Fanatics -0.20 (0.95, small n), Caesars/williamhill +0.14, PointsBet +0.20, DraftKings +0.50 (0.28), MyBookie +0.94, Bovada +1.17 (0.53), BetMGM +1.37 (0.34), BetRivers +1.42 (0.61), Unibet +2.28 (1.29). BetMGM is worse in both periods (+1.38 2023-24, +1.36 2025); BetOnline and FanDuel are better in both. Hit minus p on own lines: FanDuel -0.65 pp vs consensus -0.84 on the same legs; BetMGM -1.31 vs -1.32. All Brier gaps are tiny in absolute terms. Exploratory; not preregistered.
- Rule: Build floor p from a sharp-weighted consensus: drop BetMGM, BetRivers, Bovada and Unibet (worst Brier, BetMGM in both periods) and weight BetOnline and FanDuel up (e.g., 2x), instead of the plain mean over modal books.
- Data needed: On disk: data/engine/quotes_nba.pkl (per-book lines and prices), models/lab/artifacts/kalshi_alt_dispersion.json. Live: per-book prop lines from the Odds API (already pulled). Not tested on NHL/NFL props or on Kalshi asks.
- Test: Fix the weights from 2023-25 (no refit). Hold out 2026-27 only: compare plain-consensus vs sharp-weighted floor p on NBA floor legs p 0.80-0.95, game-clustered paired Brier. Keep if the weighted version wins with paired 90% CI below 0 at n>=10,000 legs; kill if Brier change >= 0. Also score both against real Kalshi floor-leg outcomes in data/real_kalshi_combos.jsonl.
- Expected effect: Small: Brier gain about 0.5-1e-4 per leg (computed scale); floor bias moves maybe 0.1-0.2 pp toward zero (guess from the FanDuel gap). Cheap hygiene, not a big lever; stacks with #208.
- Why not a repeat: #166 PropLine sharpness and #168 Upside book-closing study are vendor data, not our floors; #208 is about line splits, not which book; no per-book floor calibration found in research/scout, model_continuous or library.
- Priority: low-medium (consistent across periods but tiny Brier gains).
- Sources: research/web_scout/scout209_book_floor_calibration.py/.out.txt. Verified: scout-computed; not preregistered.

*This pass:* no new paper search (box load was very high, ~190, so kept to one diagnostic). Firecrawl not used. Slate news not checked.


## #210 NBA-NHL-SLATE-SIZE-WEEKDAY-NO-FLOOR-TERM (own data, low; null result; NBA/NHL alt floors and main overs) — 2026-12-08
- Claim: Scout's read-only test (data/engine/quotes_nba.pkl and quotes_nhl.pkl, near-close modal lines, saved kalshi_alt NB r; floors = consensus p 0.80-0.95, one per player-game-market; game-clustered se). Do books price props worse on big slates or certain weekdays? NBA, real slate size from nba_factors/player_features.pkl (games per date): floor hit minus p for slates of 1-4 / 5-7 / 8-10 / 11-15 games = -1.52 (se 0.72) / -1.22 (0.33) / -1.17 (0.24) / -1.66 (0.34) pp. Not stable: 11-15-game slates were worst in 2023-24 (-1.99, se 0.39) but best in 2025 (-0.72, se 0.65). Main-line overs: -1.07 / -1.17 / -2.13 / -1.71, with the order changing by season. NBA weekday floors run from -0.76 (Mon, se 0.73) to -1.84 (Thu, se 0.45), all within about 2 se of the -1.4 pooled gap. NHL (5,320 floor legs; the quotes file mostly covers 1 game per date, so slate size can't be tested there) weekday floors -3.26 (Sun, se 1.70) to +0.48 (Mon, 1.40), noise. Exploratory; not preregistered.
- Rule: No slate-size or weekday term in floor p or main-over p (a null result). Keep the uniform floor haircut; spend modeling effort on the #208 book-split flag instead.
- Data needed: On disk: quotes_nba.pkl, quotes_nhl.pkl, nba_factors/player_features.pkl (date for real slate counts), kalshi_alt_dispersion.json. NHL real slate counts would need the NHL schedule.
- Test: Hold out 2026-27 only. Recheck the big-slate (11+ games) minus 5-10-game floor gap on NBA floors; keep the null (no term) unless the gap is <= -0.7 pp with 90% CI below 0 at n>=4,000 big-slate legs. Also check real Kalshi floor-leg outcomes by slate size, since Kalshi maker quotes (ideas IDEA-18/135) may react to slate size even if books don't.
- Expected effect: About 0 (computed null). Value: rules out a plausible big-slate or weekday factor so nobody spends a research round on it for book-priced floors.
- Why not a repeat: IDEA-18, IDEA-135 and deepest_corners look at Kalshi maker quote quality by slate size or hour, not at book prop calibration; no scout or library entry tested slate size or weekday against prop outcomes.
- Priority: low (null result).
- Sources: research/web_scout/scout210_slate_size_floor.py/.out.txt. Verified: scout-computed; not preregistered.

*This pass:* OpenAlex and Crossref paper searches came back rate-limited (HTTP 429), so no new paper this pass. Firecrawl not used. Slate news not checked.


## #211 BOOK-SPLIT-FLAG-REPLICATES-NHL-SOG-NFL (own data, medium; replication of #208; NHL SOG / NFL receptions floors, NFL main overs) — 2026-12-08
- Claim: Replication of #208 out of sport (scout read-only; quotes_nfl.pkl 2023-25 and quotes_nhl.pkl 2023-26, near-close; floors = consensus NB p 0.80-0.95, one per player-game-market; game-clustered se). NHL shots on goal (artifact NB r=23.42): floor hit minus p, all books on the modal line -1.13 pp (se 0.52, n=4,559); off-modal books only ABOVE +0.83 (1.76, n=360); only BELOW -4.31 (1.96, n=366). Main-line overs: none -2.32 (0.54), above -0.63 (1.77), below -4.42 (2.24). NFL receptions (NB r=17.02 fit on 2023-24): floors none -1.56 (0.71, n=2,337), above -0.17 (0.77, n=1,806), below +0.52 (0.98, n=1,084). NFL main overs, all three markets: above +0.33 (0.78, n=4,201), none -0.75 (0.79), below -2.74 (0.96, n=2,953). The direction matches NBA (above better than none, below worst) in NHL SOG and NFL main overs; NFL receptions floors help for any split. NHL splits are rare (about 11% of props). Side finding: an NB fit on NFL reception and rush yards hits the r=500 bound (no valid NB dispersion), and the floor gaps it gives (-27 to -36 pp) are artifacts of that model, not real mispricing; yardage floors need a different distribution. Exploratory; not preregistered.
- Rule: Extend #208 as one cross-sport flag: book split ABOVE the modal line = smaller floor haircut, split BELOW = larger haircut (NHL SOG and NBA; for NFL use it on receptions and main overs only). Do not price NFL yardage floors with NB.
- Data needed: On disk: data/engine/quotes_nfl.pkl, quotes_nhl.pkl, kalshi_alt_dispersion.json (NHL). Live: per-book prop lines (Odds API). NFL yardage floors need a skewed continuous model (for example log-normal or gamma per player) before any test.
- Test: Hold out 2026-27 only (NHL 2026-27 to date and NFL 2026 season once settled). Pool NBA+NHL+NFL receptions floors; keep the split flag if (above minus below) gap >= 1.5 pp with 90% CI above 0 at n>=1,500 legs per side; kill if <= 0. Keep NFL yardage out until a valid distribution passes a PIT/coverage check.
- Expected effect: If it holds across sports: about 1-2 pp better calibration on split-flagged floors (computed scale, noisy outside NBA). Guess: NHL effect real but small n; NFL floors weakest.
- Why not a repeat: #208 tested NBA only; #191/#192 fitted NFL NB for floors but did not test book splits, and did not flag that the yardage NB hits its bound.
- Priority: medium (supports #208 across sports; NFL yardage NB warning).
- Sources: research/web_scout/scout211_book_split_nfl_nhl.py/.out.txt. Verified: scout-computed; not preregistered.

*This pass:* no paper search (earlier 429s); Firecrawl not used; slate news not checked.

## #212 PROP-HOLD-NO-FLOOR-SIGNAL (own data, low; null result; NBA/NHL alt floors and main overs) — 2026-12-08
- Claim: Prop hold (overround) on a player's line does not flag mispriced >=80% floors: within-book hold barely varies (about +/-0.2 pp) and the floor gap is flat across hold quartiles (null).
- Evidence: Scout's read-only test (data/engine/quotes_nba.pkl 2023-25 and quotes_nhl.pkl 2023-26, near-close modal lines; floors = consensus NB p 0.80-0.95 from saved kalshi_alt r, one per player-game-market; game-clustered se). Hold = 1/over_dec + 1/under_dec - 1, minus that book's median hold in the same market-season (removes book mix), averaged over modal books, quartiled within market-season. Within-book hold barely moves: the book-adjusted hold quartile means are only -0.17 to +0.22 pp. NBA floor hit minus p, all seasons: q1 low -1.50 (se 0.31, n=14,382), q2 -0.91 (0.29), q3 -1.30 (0.29), q4 high -1.64 (0.32, n=14,911); early (2023-24) q1 -1.60 vs q4 -1.57; 2025 q1 -1.30 vs q4 -1.79. Not monotone, and it doesn't hold up season to season. By market, q1 vs q4: assists -1.00/-1.34, points -1.47/-1.77, rebounds -1.89/-1.56, threes -1.39/-1.95 (all se 0.5-0.8). NBA main overs by quartile: -2.16/-1.51/-1.69/-1.46. NHL SOG floors: q1 -1.76 (0.99), q4 -1.04 (1.01), n about 1,300 each, mixed sign by season. Raw median hold differs by book (NBA FanDuel 0.059, BetOnline 0.064, DraftKings 0.065 vs WilliamHill 0.078, MyBookie 0.080), and the low-hold books are the ones #209 upweighted, but within a book, a wider hold on one player doesn't flag a mispriced floor. Exploratory null; not preregistered.
- Rule: Don't add a per-leg hold/overround feature or hold-weighted de-vig to floor p. Keep the book-identity weighting from #209 (low-hold books are already the sharper ones) and the existing floor haircuts.
- Data needed: On disk: data/engine/quotes_nba.pkl, quotes_nhl.pkl, models/lab/artifacts/kalshi_alt_dispersion.json. Live: per-book over/under prices (now from free fetches/Firecrawl, since the Odds API is gone).
- Test: Hold out 2026-27 only. Recompute book-adjusted hold quartiles on 2026-27 NBA/NHL floors; revive only if q4 minus q1 floor gap is <= -1.0 pp with 90% CI below 0 at n>=1,500 per quartile; otherwise it stays dead.
- Expected effect: Computed: about 0 (q4 minus q1 NBA -0.14 pp all seasons, sign flips by season). Guess: no live value; saves a feature.
- Why not a repeat: #209 weighted books by identity, #189 tested cross-book line disagreement and #208 price sd across modal books. None tested the vig/hold size of the quote itself (repo grep for overround/hold level/book margin found only a public-betting-split note).
- Priority: low (closes a lane).
- Sources: research/web_scout/scout212_hold_floor.py/.out.txt. Verified: scout-computed; not preregistered.

*This pass:* own-data diagnostic only; no paper search or Firecrawl; slate news not checked.


## #213 DUNKAPI-MORNING-VS-CLOSE-FLOOR-CALIBRATION (data source + test design, medium-high; NBA early-entry alt floors) — 2026-12-08
- Claim: DunkAPI's 2026-27 NBA prop archive has late-morning, afternoon and last-hour captures per game: use it to measure whether early-entry (morning-line) >=80% floors are more overconfident than near-close floors (#190 data gap); it's a possible Odds API replacement.
- Evidence: Filling the #190 data gap (our alt-floor calibration only uses lines taken about 10 minutes before tip, so the early-entry legs Blaine wants have no measured calibration). DunkAPI's NBA prop archive page (read Dec 8 2026) says: 'From October 2026 the current season is captured live, up to three times on each game day: late morning and afternoon (US Eastern) and in the last hour before the start'. get_player_props returns the closing line by default or 'the opening line with snapshot_type: opening'. It lists books 'DraftKings, FanDuel, BetMGM, ESPN BET, Pinnacle and others' and markets points/rebounds/assists/threes and combos. Its coverage table shows season 2027 with 340 games, 100% covered, 490,384 prop lines. get_prop_history gives each game's closing line next to the actual result. Cost on the page: 10 credits a game before it starts and 20 once it's played (accounts opened before Oct 30 2026 pay 10), 'Every account gets 500 free credits every month', and Pro is $49/mo for 30,000 credits. Claim to test: alt floors built from the late-morning ET capture are more overconfident than the same floors from the last-hour capture, because morning lines haven't absorbed injury and lineup news yet. Pregame seasons before Oct 2026 were sampled once near the start, so only 2026-27 has the lead-time split.
- Rule: For each 2026-27 game, build floors (p 0.80-0.95) from the opening capture and from the closing capture with the frozen saved kalshi_alt NB plus the current role/star cuts. If morning floors run >=1 pp more overconfident, add a lead-time haircut to early-entry legs (or delay entry to the last-hour capture); if not, early entry costs no calibration.
- Data needed: NOT on disk: DunkAPI get_player_props (snapshot_type opening and closing) for 2026-27 games, plus actuals (box scores on disk or get_prop_history). Needs a DUNKAPI_API_KEY. Free 500 credits/month is about 25 played games at 20 credits (computed); the full 340-game set at 20 credits is about 6,800 credits (computed), which needs the $49 Pro month. Spend is Blaine's call.
- Test: No fitting on 2026-27: apply the frozen 2023-25 floor model and haircuts to both captures, which keeps 2026-27 a pure holdout. Compare hit minus p (opening minus closing) on the same player-game-markets, game-clustered. Keep a lead-time haircut only if the opening is >=1.0 pp more overconfident with a 90% CI excluding 0 on n>=150 games; kill if <=0.3 pp. A free 25-game pilot first just checks that opening and closing really differ (share of lines that moved).
- Expected effect: Guess: morning floors 0.5-2 pp more overconfident on role players (injury-news repricing, see #144-type evidence), about 0 on stars. Unverified; no number is measured yet.
- Why not a repeat: #190 named the gap but listed only odds_hist.db exports, paid Odds API history (now gone) or our Kalshi snapshots as sources. DunkAPI isn't in research/ (grep for dunkapi found nothing). Pinnacle-prop and vendor-sharpness notes (#14x) are about which book is sharp, not lead time.
- Priority: medium-high (directly serves the >=80% leg rule for early-entry legs; data source also covers the lost Odds API).
- Sources: https://dunkapi.com/data/player-props. Verified: Coverage, capture schedule, books and pricing quoted from the DunkAPI page read Dec 8 2026 (vendor claims, not independently checked). Credit totals are scout arithmetic. The effect size is a guess.

*This pass:* arXiv and OpenAlex returned 429. I read arXiv 2605.00864 (Cheng, Yang & Zou, Polymarket NBA arbitrage): combinatorial mispricings cluster in the final minutes of live play, player props average 253 USDC volume. Skipped it as mostly a duplicate of the logged Kalshi ladder-monotonicity idea. No Firecrawl; slate news not checked.


## #214 DAY-GAME-FLOOR-HAIRCUT-NHL-SOG (own data, low-medium; NHL SOG and NBA rebounds alt floors by tip time) — 2026-12-08
- Claim: Afternoon starts: NHL shots-on-goal >=80% floors ran about 2-3 pp more overpriced in day games (<5 pm ET) than evening games in 2023-25 (not seen in a 7-game 2026 sample); NBA floors overall show no tip-time effect, with a weaker day-game rebounds cell (exploratory).
- Evidence: Scout's read-only test (data/engine/quotes_nba.pkl 2023-25 and quotes_nhl.pkl 2023-26, near-close modal lines; floors = consensus NB p 0.80-0.95 from saved kalshi_alt r, one per player-game-market; game-clustered se). Tip time is commence converted to US Eastern. NBA floors, hit minus p: day (<5 pm ET) -1.60 pp (se 0.46, n=8,543, 182 games), 5-7:30 pm -1.44 (0.22), 7:30-9:30 pm -1.01 (0.29), 9:30+ -1.83 (1.27, 19 games); 2025 alone: day -1.49 vs 5-7:30 -0.98. Effectively null overall. Inside NBA day games, weekday day games are -3.55 (1.31, 27 games) vs weekend -1.26 (0.48). By market, day vs the rest: rebounds -2.84 (0.67) vs -1.21 (0.28); points -1.89 vs -1.58; assists -0.07 vs -0.91; threes -0.57 vs -1.41. NHL shots on goal floors: day -2.71 (1.00, n=1,435, 105 games) vs the rest -0.66 (0.55). 2023-25 day -3.24 (1.05, 98 games) vs 5-7:30 pm -0.36 (0.67), but 2026 day +4.85 (2.27, only 7 games). NHL main overs are flat by slot (day -2.27, 5-7:30 -2.34). Exploratory; several cuts were looked at, so treat the NHL day and NBA rebounds-day cells as candidates, not findings.
- Rule: Candidate only: if it holds out of sample, add about a 2 pp haircut to NHL SOG floor legs in games starting before 5 pm ET (weekend matinees) and about 1.5 pp to NBA rebounds floors in day games. No change to evening games or other NBA markets.
- Data needed: On disk: data/engine/quotes_nba.pkl, quotes_nhl.pkl, models/lab/artifacts/kalshi_alt_dispersion.json; tip times are already in the leg data (commence). 2026-27 settled NHL/NBA props with near-close lines for the holdout.
- Test: Frozen rule, hold out 2026-27 only. NHL: day-minus-evening SOG floor gap must be <= -1.5 pp with 90% CI below 0 on >=60 day games; kill if >= -0.5 pp. NBA rebounds: day-minus-rest <= -1.0 pp on >=60 day games, else kill. Also check that day games aren't just a proxy for back-to-backs (#201 found no NHL b2b effect).
- Expected effect: Computed in-sample: NHL day -2.7 vs -0.7 pp; NBA rebounds day -2.8 vs -1.2 pp. Guess: half of that survives, about 1 pp, if real.
- Why not a repeat: #210 tested slate size and weekday, #207 travel/road trips, #129 circadian penalties (team level). Tip hour for prop floors wasn't tested (repo grep for matinee/tip time found only CBB and NFL team-level travel notes).
- Priority: low-medium (cheap flag; small n, multiple cuts).
- Sources: research/web_scout/scout214_tip_slot_floor.py/.out.txt. Verified: scout-computed; not preregistered.

*This pass:* own-data diagnostic only. Free paper APIs were throttled last pass, so I didn't retry them. No Firecrawl; slate news not checked.


## #215 THREES-LINE-FLAGS-POINTS-FLOOR-RISK (own data, high; NBA points alt floors) — 2026-12-08
- Claim: A player's own threes line flags his points-floor risk: 3-point-dependent scorers' 80-95% points floors hit about 3.1 pp under price vs 0.7 pp for low-three scorers at the same points line (both 2023-24 and 2025); big men's points floors are calibrated. A market-only, pregame volatility key for the >=80% leg rule.
- Evidence: Scout's read-only test (data/engine/quotes_nba.pkl 2023-25, near-close modal lines; points floors = consensus NB p 0.80-0.95 from saved kalshi_alt r, one per player-game; game-clustered se). Each player's other main lines in the same game were turned into NB means: three_share = 3*mu_threes/mu_points, reb_ratio = mu_rebounds/mu_points, ast_ratio = mu_assists/mu_points. Terciles are taken within season x main-line bucket (<12, 12-18, 18-24, 24+), so the comparison is at the same points line. Points floors, hit minus p, by three_share tercile: 2023-24 low -1.20 (se 0.60) / mid -1.73 / high -3.31 (0.63); 2025 low +0.27 (0.88) / mid -2.40 / high -2.80 (0.94); all seasons -0.72 (0.50) / -1.95 / -3.14 (0.52), about 5,840 floors each. By line bucket, low vs high three_share: <12 -1.68 vs -4.10; 12-18 +0.10 vs -3.16; 18-24 +0.10 vs -0.35; 24+ +0.97 vs -2.45. The same picture from the other side: points floors of big men (top reb_ratio tercile) are calibrated, +0.34 (0.46), vs -2.29 and -2.94 for the other two terciles, in both 2023-24 (+0.48) and 2025 (+0.03). Rebounds floors for high-scoring players are calibrated (-0.25, se 0.41) vs about -2.0 for low-scorer ratios. ast_ratio is weaker and not steady by season. three_share and reb_ratio overlap (bigs shoot few threes), so treat them as one 'three-point dependence' axis. 17,516 of 19,784 points floors had a threes line. Exploratory, but the direction holds in both periods; not preregistered.
- Rule: Points floor p_adj = NB floor p - haircut(three_share), with three_share = 3*mu_threes/mu_points solved from the same game's main threes and points lines. In-sample sizes are about 0.7 pp (bottom third, three_share ~0.22), 2.0 pp (middle ~0.38), 3.1 pp (top ~0.55). Fit a slope on 2023-25 and freeze it. With no threes line, keep the current cut. Check overlap with the live NBA role-points -2.6 pp cut (ff441af6f) and the #196 dud-game mixture before stacking.
- Data needed: On disk: data/engine/quotes_nba.pkl, models/lab/artifacts/kalshi_alt_dispersion.json. Live: each player's main points and threes lines and prices (books or Kalshi) at build time. Holdout: settled 2026-27 NBA props with near-close lines.
- Test: Fit the haircut slope on 2023-25 only. On 2026-27 floors, compare the top vs bottom three_share tercile gap after the existing role/star cut. Keep it if top minus bottom <= -1.5 pp with 90% CI below 0 on n>=1,500 floors per tercile and Brier improves vs the current pipeline. Kill if > -0.5 pp or if it disappears once the role-points cut is applied (that would mean it's the same signal).
- Expected effect: Computed in-sample: about a 2.4 pp spread between bottom and top terciles (-0.7 vs -3.1 pp). Guess: about 1-1.5 pp calibration gain on the riskiest third of points floors after overlap with existing cuts.
- Why not a repeat: earlier floor work keyed on main-line level, role vs star, dispersion, own-history CV, book splits and context. None used a player's other prop lines (repo grep for assist line/rebound line/cross-market props found nothing). The own-CV hypothesis needs game history; this one is a pregame market-only proxy, and its overlap with CV should be checked.
- Priority: high (raises calibrated per-leg p for the >=80% rule; uses only pregame market lines).
- Sources: research/web_scout/scout215_cross_market_floor.py/.out.txt. Verified: scout-computed; not preregistered.

*This pass:* I read arXiv 2607.14430 (Moshrefi 2026, Kalshi parlay markup); it's already logged as SCH-P04 and our RFQ blindspot covers it. arXiv 2607.18299 (LOPMM, Kalshi parlay market maker: 87.03% of parlay trades have <=13 legs, 99% <=43) gives no new test beyond 'prefer short leg sets'. No Firecrawl; slate news not checked.


## #216 NHL-SOG-FLOOR-LOW-POINTS-PER-SHOT (own data, low-medium; NHL SOG alt floors; extends #215) — 2026-12-08
- Claim: NHL analog of #215: SOG floors of low points-per-shot skaters (volume shooters, mostly defensemen) run about 1.4 pp more overpriced than other skaters at the same SOG line, same direction in 2023-24 and 2025-26 (weak, se ~1.2).
- Evidence: Scout's read-only extension of #215 to NHL (data/engine/quotes_nhl.pkl 2023-26, near-close modal lines; SOG floors = consensus NB p 0.80-0.95 from saved kalshi_alt r=23.42, one per player-game; NHL points means from the main 0.5 line with a Poisson-like fit (artifact r about 9e5); game-clustered se). pts_per_sog = mu_points/mu_shots_on_goal from the same game's main lines, in terciles within season x SOG-line tercile. SOG floor hit minus p: low pts_per_sog (about 0.25, volume shooters/defensemen) -2.12 (se 0.86, n=1,681), mid -0.59 (0.84), high (about 0.39, playmakers) -0.77 (0.85). Early (2023-24) -2.33 / -1.22 / -0.57; late (2025-26) -1.87 / +0.12 / -1.00. The low tercile is worst in both periods, but the gap to the rest is only about 1.4 pp with se about 1.2, so it's weak. Keying on the points mean alone is noise (-1.92 / +0.71 / -2.27, not monotone). The NBA half of the planned run (rebounds/assists/threes floors vs three_share) couldn't run: backup_bot offloaded data/engine/quotes_nba.pkl to Drive at 5:55 PM PT Dec 8 (disk 98%; manifest 1ih8cXLP66dtWroUgRCAeeG7vN2HDOlO8). Exploratory; not preregistered.
- Rule: Candidate: add about a 1-1.5 pp extra haircut to NHL SOG floor legs when mu_points/mu_SOG from the same game's main lines is in the bottom third (about <=0.27); no change otherwise. Pool with #185 (SOG 0.70-0.90 overconfidence) and #214 (day games) before stacking.
- Data needed: On disk: data/engine/quotes_nhl.pkl, kalshi_alt_dispersion.json. Live: each skater's main points and SOG lines at build time. Holdout: settled 2026-27 NHL props.
- Test: Frozen rule on 2026-27 only. Keep if bottom-tercile minus rest <= -1.0 pp with 90% CI below 0 on n>=800 floors in the bottom tercile; kill if >= -0.3 pp. Check it isn't just defensemen vs forwards (a position flag would be simpler if it explains it).
- Expected effect: Computed in-sample about -1.4 pp on the bottom third. Guess: under 1 pp real, if any.
- Why not a repeat: #215 was NBA points only; NHL SOG floor work (#185, #200, #201, #204, #214) keyed on price band, correlation, b2b, line level and tip time, never on the skater's points line.
- Note on #215: Strategy Lab Exp 213 checked it on the Kalshi forward tracker (n 36 legs, 14 games) and marked it "not replicated, too small" with status open. The NBA extension couldn't run because quotes_nba.pkl is now on Drive only.
- Priority: low-medium (weak but consistent; same family as #215, cheap to compute).
- Sources: research/web_scout/scout216_cross_market_ext.py/.out.txt. Verified: scout-computed; not preregistered.


## #217 NFL-REC-FLOOR-LOW-YARDS-PER-CATCH (own data, medium; NFL receptions alt floors; extends #215/#216) — 2026-12-08
- Claim: NFL analog of #215/#216: receptions floors of low yards-per-catch players (yds line / rec line about 7, mostly backs) hit about 1.8 pp under price vs about 0 for deeper targets at the same catch line, biggest on 1.5-2.5 catch lines; main receptions overs agree (-2.75 vs about -0.7).
- Evidence: Scout's read-only test (data/engine/quotes_nfl.pkl 2023-25, near-close modal lines; receptions floors = consensus NB p 0.80-0.95 with r=17.02 fit on 2023-24 as in #191/#211, one per player-game; game-clustered se). ypr = the same game's main receiving-yards line / receptions line, in terciles within season x receptions-line tercile, so the comparison is at the same catch line. 5,374 floors, all with a yards line. Floor hit minus p: low ypr (about 7.3, mostly backs and short-area targets) -1.77 (se 0.86, n=1,795), mid (10.1) -0.20 (0.80), high (12.8, deep threats) -0.08 (0.76). 2023-24: -1.61 / +1.22 / +0.28; 2025: -2.08 / -2.88 / -0.75 (low is worse than high in both, but mid flips in 2025). By catch-line tercile, low vs high: line about 2.1 -2.92 vs +0.49; about 3.1 -1.50 vs -0.57; about 4.8 -0.90 vs -0.15, so it's biggest on low catch lines. Main receptions overs show the same: low ypr -2.75 (1.18) vs -0.88 and -0.58. Exploratory; position isn't in the file, so a simple RB flag may explain it. Not preregistered.
- Rule: Candidate: extra haircut of about 1.5 pp (up to about 3 pp on catch lines <=2.5) on NFL receptions floor legs when the same game's yds/rec line ratio is in the bottom third (about <=8.5); none for deeper targets. Check against a plain RB flag first and use whichever is simpler if they match.
- Data needed: On disk: data/engine/quotes_nfl.pkl. Live: each player's main receptions and receiving-yards lines at build time. Holdout: settled 2026 NFL season props (near-close lines), plus a position map to test the RB-flag alternative.
- Test: Frozen on 2023-25; hold out the 2026 season only. Keep if bottom-tercile minus top-tercile floor gap <= -1.0 pp with 90% CI below 0 on n>=600 floors per tercile; kill if >= -0.3 pp. Pool with #194 (Sunday-slot over bias) to make sure it isn't a slot mix.
- Expected effect: Computed in-sample about -1.7 pp on the bottom third (-2.9 pp on low catch lines). Guess: about 1 pp real.
- Why not a repeat: #191/#192 fit NB shape by line level, #194 split by kickoff slot, #211 by book split. None keyed receptions floors on the player's yardage line.
- Pattern across #215-#217: in all three sports, the player's other main line marks the riskier floor role (3-point scorers, volume-shooting skaters, short-target catchers). Worth one pooled test.
- Priority: medium (consistent with the NBA/NHL pattern: lumpier or game-script-driven roles are overpriced on floors).
- Sources: research/web_scout/scout217_nfl_ypr_rec_floor.py/.out.txt. Verified: scout-computed; not preregistered.

*This pass:* three web searches for new papers (NHL SOG overdispersion, NFL props calibration, CBB totals efficiency) turned up only vendor/blog pages; I didn't log them. quotes_nba.pkl is still on Drive only. No Firecrawl; slate news not checked.


## #218 NFL-REC-YDS-FLOORS-OVERPRICED-HURDLE-LN (own data, medium; NFL receiving-yards alt floors) — 2026-12-08
- Claim: NFL receiving-yards floors stay overpriced even with a valid distribution: a hurdle log-normal (zero mass from the receptions NB, sigma fit 2023-24) puts 80-95% floors 3.0 pp under price in-fit and 4.6 pp under in the 2025 holdout (-5 to -6 pp on lines under 40). The receptions NB understates 0-catch games (actual 8.6% vs 6.0% on floors), which is about 40% of misses. Treat low-line yardage floors as unsafe for the >=80% rule.
- Evidence: Scout's read-only test (data/engine/quotes_nfl.pkl 2023-25, near-close modal lines, 6,387 receiving-yards props that have a same-game receptions line; game-clustered se). #211 found the NB can't fit NFL yardage (r hits its bound). Model tried here is a hurdle log-normal: P(Y>=t) = (1-pi0) * S_LN(t), with pi0 = P(0 catches) from the receptions NB (r=17.02). LN sigma is fit by MLE per yds-line bucket on 2023-24 (<25: 0.896, 25-40: 0.834, 40-60: 0.724, 60+: 0.698), and m is solved from the main yds line and its no-vig price. Floors = p 0.80-0.95, one per player-game (mean threshold about 15 yds vs mean line 35). Floor hit minus p: fit years -2.99 pp (se 0.69, n=3,391); 2025 holdout -4.56 (0.87, n=1,793). By line, 2025: <25 -5.78 (1.58), 25-40 -5.31, 40-60 -3.07, 60+ -1.75 (2.92); 2023-24: -5.00 / -2.51 / -2.23 / +0.46. Zero-yard games are a big part of it: on floors, the actual 0-yard rate was 7.67% (2023-24) and 8.59% (2025) vs a model pi0 of about 6.0%, and about 41% of floor misses were 0-yard games. Main overs: 2023-24 +0.77, 2025 -2.00. Exploratory; not preregistered.
- Rule: Until a model passes a holdout check, exclude NFL receiving-yards floor legs on main lines under 40 from >=80% construction, or haircut them about 5 pp. If used: pi0 = max(NB pi0, empirical zero-catch rate by receptions-line bucket) plus about a 2 pp extra left-tail haircut. Prefer receptions floors (#191/#217) over yards floors for the same player.
- Data needed: On disk: data/engine/quotes_nfl.pkl. Live: main receptions and rec-yds lines. Holdout: 2026 NFL season settled props. Optional: a target-share or snap-share feed to model zero-catch risk directly.
- Test: Freeze the 2023-24 sigma and the pi0 fix. On the 2026 season, require the floor gap within +/-1.0 pp (90% CI) on n>=800 floors before rec-yds floors re-enter >=80% tickets; otherwise keep the exclusion. Also report what share of misses are 0-yard games.
- Expected effect: Computed: the unadjusted hurdle-LN floors are 3-4.6 pp overconfident; fixing pi0 alone covers about 1.7-2.6 pp of that (computed from the 0-yard rates). Guess: excluding low-line yds floors removes a 4-5 pp leak on any ticket that uses them.
- Why not a repeat: #211 only flagged that the NB is invalid for yardage. #192 keyed NB r on yardage line level (which hits the bound). #175 (retracted) was about rung slope. No hurdle or zero-mass model was tested, and the zero-catch miss share wasn't measured.
- Priority: medium (protects the >=80% rule from a structurally overpriced leg type).
- Sources: research/web_scout/scout218_nfl_yds_lognormal.py/.out.txt. Verified: scout-computed; not preregistered.


## #219 NFL-YARDAGE-FLOORS-EMPIRICAL-RATIO-MAP (own data, high; NFL rec/rush yards floors for >=80% legs) — 2026-12-08
- Claim (computed, exploratory, data/engine/quotes_nfl.pkl near-close modal lines, game-clustered): skip the parametric family. Price yardage floors from the empirical survival of actual/main-line in main-line quartiles, fit on 2023-24 and scored on 2025. Floors are 5-yd rungs below the main line with p 0.80-0.95, one per player-game. Receiving yards holdout: gap -1.48 pp (se 0.92, n=1,663; mean floor 14.3 vs line 37.1). By line quartile -1.56 / -1.97 / -0.88. By p band: 0.80-0.85 -0.20 (se 1.11), 0.85-0.90 -4.04 (se 1.80). Rushing yards holdout raw: -1.25 (se 1.21, n=800); 0.80-0.85 -0.45, 0.85-0.90 -3.71. For comparison on similar floors: #218 hurdle log-normal -4.56 (2025), #192 bucketed NB about -3.4 per bucket. A logit shift that forces the map through the main-line no-vig p helps receiving yards a little (-1.14) but hurts rushing (-3.82), so use the raw map for rushing.
- Rule: replace the NB and log-normal yardage-floor prices with the ratio-ECDF map (raw for rushing, p-shifted or raw for receiving). Allow yardage floors only when mapped p is 0.80-0.85 (about -0.2 to -0.5 pp). Skip them, or haircut about 4 pp (guess), at mapped p 0.85+.
- Data needed: quotes_nfl.pkl (have it); 2026 near-close yardage props for the holdout.
- Test: freeze the map on 2023-25 and score 2026 only. Kill if 2026 floors at 0.80-0.85 miss by more than 2 pp with a CI excluding 0 (n>=100 games), or if the map is no better than #192 in that season.
- Expected effect: about 2-3 pp better calibration than #218 and #192 on 2025, from the numbers above. Out-of-sample size for 2026 is a guess.
- Why not a repeat: #191/#192 (NB), #211 (NB invalid) and #218 (hurdle LN) were parametric. This is the first model-free conditional map, and the first to show a usable p band for yardage floors.
- Priority: high. It may open yardage floors as >=80% legs.
- Sources: research/web_scout/scout219_yds_empirical_floor.py/.out.txt. Verified: scout-computed; one holdout season; not preregistered.

## #220 EMPIRICAL-MAP-IS-FOR-YARDAGE-ONLY-KEEP-NB-FOR-COUNT-FLOORS (own data, medium; NHL SOG and NFL receptions floors; boundary test of #219) — 2026-12-08
- Claim (computed, exploratory, quotes_nhl.pkl and quotes_nfl.pkl near-close modal lines, game-clustered; floors p 0.80-0.95, one per player-game). The #219 empirical map (actual distribution per main line, fit on earlier seasons) does not beat the NB on count markets. NHL SOG, 2026 holdout: NB r=23.42 -0.14 pp (se 0.98, n=1,240); empirical -1.45 (0.88, n=1,664); empirical shifted to the main-line p -0.32 (1.08). NFL receptions, 2025 holdout: NB r=17.02 -2.19 (0.81, n=1,787); empirical -3.25 (0.82); shifted -1.86 (0.82). The empirical map is coarse on 0.5-step count ladders (no rows land in 0.85-0.90). It also ignores the price, so it gives up the market information the NB keeps. Band detail: NB SOG 0.85-0.90 -3.86 (2.04); NB receptions 0.80-0.85 -3.76 (1.58).
- Rule: use the #219 map only for continuous yardage. Keep NB floors for SOG and receptions. Add about a 2 pp haircut (guess, from the -2.19 above) to NFL receptions floors at 0.80-0.85 until 2026 data says otherwise.
- Data needed: already have both pkl files; 2026-27 NFL props and 2026-27 NHL props for the holdout.
- Test: freeze both on data through the last full season; score 2026-27 only. Kill the receptions haircut if 0.80-0.85 floors land within 1 pp without it (n>=100 games).
- Expected effect: protects calibration by not over-applying #219. The haircut size is a guess.
- Why not a repeat: #211 and #191 measured NB floors. #219 introduced the map for yardage only. This is the first head-to-head on count markets, and it is a negative result.
- Priority: medium.
- Sources: research/web_scout/scout220_count_empirical_floor.py/.out.txt. Verified: scout-computed; one holdout season each; not preregistered.

## #221 NHL-OCTOBER-SOG-FLOOR-HAIRCUT (own data, medium; NHL 1+ SOG floor legs for the >=80% rule; season phase) — 2026-12-08
- Claim (computed, exploratory, data/engine/quotes_nhl.pkl near-close modal lines, consensus no-vig p averaged across books, one row per player-game; script research/web_scout/scout221b_nhl_calendar_phase.py). Early-season shot floors are weaker at the same main line and price. Hit rate of the 1-step-under rung (1+ SOG) when the main line is 1.5: 2023-25 October 78.4% (n=241), Nov-Dec 82.6% (n=570), Jan-Apr 82.1% (n=1,165). Mean main-line over p is about the same in all three (55.3 / 55.7 / 54.5). The 2026 October season repeats it: 79.7% (n=1,054). The 2+ SOG rung under main 2.5 points the same way: Oct 67.3% (n=272) and 2026 Oct 67.5% (n=504), vs 69.7-70.6% later. Main-line SOG overs pooled 2023-25: Oct -4.94 pp (se 2.03, n=592) vs Nov-Dec -2.11 and Jan-Apr -1.87. But 2025 Oct was -0.33 and 2026 Oct -1.52, so the main-line part is not stable. The rung gap is the cleaner signal. NHL points overs do not follow this pattern (Nov-Dec worst at -5.57 pp pooled), so the rule is for SOG only. Side note: the first-pass "player game index" cut in scout221 is confounded, because quotes_nhl samples about 1 date per week outside 2026 October. Use only the calendar cut.
- Rule: in October (and maybe the first ~2 weeks of the season; the exact cutoff is a guess), haircut NHL 1+ and 2+ SOG floor legs by about 3 pp (guess, from 82.3 vs 78.4-79.7). From November on, the 1+ SOG at main 1.5 leg sits about 82% empirically and clears an 80% floor with no phase haircut. That covers today's Dec slates.
- Data needed: quotes_nhl.pkl (have it, sparse outside Oct 2026). Model-scored SOG floor legs with dates (registry/receipts) to check that the model p, not just the empirical rate, drifts by phase. Full-season 2026-27 NHL props.
- How to measure: fit the phase term on 2023-26, then hold out 2026-27 Nov-Apr (no-haircut check) and Oct 2027 (haircut check). Use logistic residual of the rung hit on model p plus an October flag, clustered by game. Kill if the Oct 2027 1+ SOG rung (n>=500) is within 1 pp of the Nov-Apr 2026-27 rate at the same main line, or if adding the flag does not lower the log loss.
- Expected effect: about 2.5-4 pp better calibration on October SOG floor legs (computed gap; out-of-sample size is a guess). No change Nov-Apr.
- Why not a repeat: #200/#201/#204/#216/#220 tested SOG floor calibration on NB fit, rest, shooter type and model-free maps, with no season-phase term. #08/#30/#151/#169 are early-season items for team totals and ratings, not player props.
- Priority: medium (seasonal; next live use Oct 2027, but it confirms that 1+ SOG at main 1.5 is about 82% now).
- Sources: research/web_scout/scout221_season_phase_props.py, research/web_scout/scout221b_nhl_calendar_phase.py, research/web_scout/scout221_season_phase_props.out.txt. Verified: scout-computed; not preregistered; 2026 Oct is the only near-independent repeat.


## #222 NHL-THIN-BOOK-COVERAGE-OVER-HAIRCUT (own data, medium-high; NHL SOG/points floor legs for the >=80% rule; NFL null) — 2026-12-08
- Claim (computed, exploratory, quotes_nhl.pkl / quotes_nfl.pkl near-close modal lines, consensus no-vig p averaged over books, one row per player-game; script research/web_scout/scout222_book_count_props.py). NHL player props that only 1-2 books quote are much more overpriced on the over than widely quoted ones. Main-line SOG over residual (hit minus price) with 1-2 books: 2023 -10.74 pp (n=136), 2024 -7.51 (100), 2025 -6.09 (67), 2026 -3.01 (289); pooled -5.89 (se 2.02, n=592). With 3-4 books -1.30 (n=1,398); with 5+ -1.87 (n=4,006). NHL points with 1-2 books: -3.46 / -3.58 / -8.22 / -4.16 by season, pooled -4.26 (se 1.24, n=1,353), vs -1.84 with 3-4 books. All 8 NHL season cells are negative, and each is worse than the 3-4-book cell in 7 of 8. The 1+ SOG rung at main 1.5 hits 75.9% with 1-2 books (n=519) vs 82.8% with 5+ (n=1,589). Part of that gap is a lower main p (48.1 vs 55.7), so the rung gap is not all mispricing. NFL receptions, receiving yards and rushing yards show no consistent book-count effect (pooled 1-2 books +0.49 / -1.09 / -3.10, no worse than 5+), so this is NHL only.
- Rule: for NHL SOG and points legs, count the books posting the player's main line at entry. With <=2 books, haircut the over/floor p by about 4 pp (guess, from about -4 pp of extra over-residual vs 3+ books) or drop the leg from >=80% tickets. Leave NFL alone.
- Data needed: quotes_nhl.pkl (have it); book count at entry time for live legs (the capture already logs per-book rows); 2026-27 full-season NHL props for the holdout.
- How to measure: fit on 2023-25, hold out Nov 2026-Apr 2027. Use logistic residual of the floor hit on model p plus a <=2-books flag, clustered by game. Kill if the flag's holdout effect is above -1.5 pp or its CI includes 0 at n>=400 thin-coverage player-games.
- Expected effect: about 3-4 pp better calibration on thin-coverage NHL legs (computed in-sample; holdout size is a guess). These are about 10% of SOG player-games and 20% of points player-games here.
- Why not a repeat: #208/#209/#211 used book line disagreement and sharp-book weights, #212 used hold, and #188 covered NBA alt-floor liquidity by line level. None conditioned on how many books quote the player. #73 is CBB game-level information tiers.
- Priority: medium-high (live-checkable tonight from per-book captures).
- Sources: research/web_scout/scout222_book_count_props.py/.out.txt. Verified: scout-computed; not preregistered; rung comparison confounded by main p.


## #223 CBB-HALVES-MEAN-REVERT-DONT-SUM-INDEPENDENT-HALVES (paper + own data, medium-high; CBB margin distribution, alt-spread and favorite legs for the >=80% rule) — 2026-12-08
- Source: Backhoff-Veraguas, Beiglböck, Liu, Zhang, "Win Martingales and the Delayed Halftime Principle", arXiv 2612.13313 (submitted Dec 8 2026), https://arxiv.org/abs/2612.13313. Abstract (quoted): "prediction-market data across different competitions show more concentrated adjusted win probabilities at halftime, suggesting a delayed effective halftime"; "a quadratic stochastic game in which trailing teams increase their scoring effort while leaders play more conservatively. Its feedback equilibrium produces an Ornstein--Uhlenbeck score difference"; "In the NBA, WNBA, NCAA men's and women's basketball, NFL and NHL, effective halftime lies near two-thirds of regulation time."
- Own check (computed, exploratory; data/cbb/games.parquet halves joined to the median closing home spread across books in data/cbb/closing_lines.parquet; regulation-only finals, n=17,490; script research/web_scout/scout223_cbb_margin_reversion.py). Each half's residual is the half margin minus spread/2. The 2H residual on the 1H residual has slope -0.193 (2024, n=5,117), -0.192 (2025, n=5,438), -0.193 (2026, n=5,389) and -0.165 (2027 so far, n=1,546); pooled -0.190, corr about -0.20. That is mean reversion, as the paper predicts. Full-game residual sd is 11.43, vs 13.08 if the halves were independent (sqrt(2) x 1H sd 9.2). Full-game tails match a Normal with sd 11.43 pooled: favorite wins by more than |spread|-10 is 80.8% empirical vs 80.9% Normal (excess kurtosis +0.18). By spread size at the same sd: |spread| 10+ favorites hit "-10 cushion" 83.6% vs 80.8% Normal (n=5,297; mean favorite residual +0.57). |spread| 0-5 favorites hit 78.7% vs 81.2% (n=6,922; mean -0.72). Caveat: dropping OT games removes tied-at-regulation finishes, which matters most for small spreads.
- Claim / rule: (1) Never build CBB full-game or 2H margin distributions by adding independent half or period variances, and never price live or 2H lines from a 1H lead without about a -0.19 x (1H residual) reversion term. Independent halves inflate the sd by about 14% (computed) and make favorite floors look about 2-3 pp less likely than they are. (2) For pregame alt-spread or cushion legs, add the spread-bucket mean shift (+0.6 big favorites, -0.7 small favorites; computed, in-sample) before the Normal(sd about 11.4) step. That moves |spread| 10+ "-10 cushion" legs from 80.8% to about 83.6%, which clears the 80% floor, and pushes small-favorite cushion legs below it.
- Data needed: games.parquet and closing_lines.parquet (have both); OT-inclusive margins at regulation (periods>2 rows) for the small-spread check; NBA/NFL/NHL period scores for the same slope test.
- How to measure: fit the slope and bucket shifts on 2024-26 and score 2027 (2026-27 season) only. Kill (1) if the 2027 slope is above -0.10. Kill (2) if |spread| 10+ "-10 cushion" legs hit within 1 pp of the Normal(sd) value at n>=1,500, or if the effect vanishes once OT games are included.
- Expected effect: about 2-3 pp better calibration on CBB cushion legs at the 80% band (computed in-sample). Holdout size is a guess.
- Why not a repeat: no earlier hypothesis or library entry cites this paper, a martingale/OU view, or a half-to-half reversion slope ("halftime" hits are about rest and 1H markets). #169 makes sigma a function of games played, and #08 covers November totals. Neither touches half dependence or the favorite-size mean shift used here.
- Priority: medium-high (CBB slates daily; cushion legs are core >=80% candidates).
- Sources: https://arxiv.org/abs/2612.13313; research/web_scout/scout223_cbb_margin_reversion.py/.out.txt. Verified: abstract quoted from arXiv API; numbers scout-computed; not preregistered.


## #224 CBB-TOTALS-HALVES-PERSIST-AND-LOW-TOTAL-OVER-CUSHIONS (own data, medium; CBB alt-total cushion legs for the >=80% rule; companion to #223) — 2026-12-08
- Claim (computed, exploratory; data/cbb/games.parquet halves joined to the median closing total across books in data/cbb/closing_lines.parquet; n=18,604 finals, OT share 5.7%; script research/web_scout/scout224_cbb_total_cushions.py). Unlike margins (#223, half-to-half slope -0.19), CBB totals persist from 1H to 2H. On non-OT games, the slope of the 2H total residual on the 1H residual is +0.145 (2024), +0.104 (2025), +0.128 (2026) and +0.125 (2027 so far); corr about +0.09 to +0.13. Full-game total residual: mean +0.64, sd 16.55, excess kurtosis +0.59. Pooled cushions sit close to Normal(sd 16.55): over total-15 hits 83.2% (N 81.8%), under total+15 81.8% (N 81.8%), over total-12 78.1% (N 76.6%). Low totals are the exception. With a close total under 130 (n=589), "over total-12" hits 82.0% (mean residual +1.94): 81.2% / 82.0% / 82.8% / 86.2% across 2024-27, with n per season 229/244/87/29. Under+12 there hits 75.6%. With totals 150+, over-12 hits 76.8% and under+12 77.1%.
- Rule: (1) for CBB derived or 2H totals, use a positive half-to-half dependence (about +0.12 slope) and never the margin reversion from #223. Adding independent halves understates total sd. (2) For >=80% legs, a CBB alt-total cushion needs about 15 points pooled (not 12). The exception is low totals (<130), where "over total-12" ran about 82% in every season. Treat those as eligible and the matching unders (under+12 about 75.6%) as not.
- Data needed: both parquets (have them); Kalshi CBB alt-total prices at entry to see if the market already prices low-total overs richer.
- How to measure: fit on 2024-26 and score 2026-27 only. Kill (2) if 2026-27 low-total over-12 cushions hit under 80% at n>=150 or no better than Normal(sd) by 2 pp. Kill (1) if the 2027 slope is under +0.05.
- Expected effect: avoids about a 3-4 pp shortfall on 12-point total cushions priced as 80% legs (computed: 77-78% empirical). The low-total edge (about +5 pp vs Normal, in-sample) is small-n and may shrink (guess).
- Why not a repeat: no earlier entry tests CBB half-to-half total dependence or alt-total cushion tails by total size. #08 is November totals residual size, and #223 covers margins only.
- Priority: medium.
- Sources: research/web_scout/scout224_cbb_total_cushions.py/.out.txt; context arXiv 2612.13313 (#223). Verified: scout-computed; not preregistered; low-total bucket small.


## #225 CBB-SMALL-SPREAD-UNDERDOG-CUSHIONS (own data, medium-high; CBB alt-spread underdog legs for the >=80% rule; follow-up to #223 with OT included) — 2026-12-08
- Claim (computed, exploratory; data/cbb/games.parquet all finals including OT, joined to the median closing home spread in data/cbb/closing_lines.parquet, n=18,583; pooled residual sd 11.25; script research/web_scout/scout225_cbb_gametype_cushions.py/.out.txt). Underdog cushion legs ("underdog loses by less than |spread|+10") beat a Normal(sd 11.25) price of 81.3%: 82.6% (2024, n=5,439), 82.8% (2025), 82.4% (2026) and 82.5% (2027 so far, n=1,663). The matching favorite "-10" cushions run 81.0 / 81.8 / 80.4 / 78.4. The gap is concentrated at small spreads. At |spread| 0.5-5 (n=7,483, mean favorite residual -0.84), dog+10 hits 84.6% vs fav-10 79.8%, and dog+8 hits 79.6% vs a Normal 76.1%. At |spread| 10-15 it flips: dog+10 81.3% vs fav-10 84.8%. At 15+ both sit near Normal (79.3 / 80.4). This answers #223's OT caveat: with OT included, the small-favorite shortfall holds (fav-10 79.8%). Game type is roughly null. Conference home: fav-10 81.2%, dog+10 83.0%. Neutral: 80.1 / 83.3. Non-conference home: 80.6 / 81.5. One exception: non-conference home favorites' dogs get only 80.9% at +10.
- Rule: for CBB >=80% legs with a close |spread| under 5, prefer the underdog +10 cushion (about 84-85% empirical) over the favorite -10 cushion (about 80%, which fails the floor once vig/model error is added). For |spread| 10-15, prefer the favorite cushion (about 85%). Price cushions from Normal(sd about 11.25) plus a spread-bucket mean shift (about -0.8 favorite residual at 0.5-5, +0.2 to +0.3 at 10+; computed), not a zero-mean Normal.
- Data needed: both parquets (have them); Kalshi CBB alt-spread asks at entry, to see whether the market already prices dog cushions richer.
- How to measure: fit on 2024-26 and score the 2026-27 season only (2027 label, 1,663 games so far: dog+10 82.5%, already in line). Kill if small-spread dog+10 cushions hit under 82% at n>=1,000 in 2026-27, or if Kalshi asks for them already sit at or above the empirical rate.
- Expected effect: about +3 pp vs Normal on small-spread dog cushions and about +3.5 pp on 10-15 favorite cushions (computed in-sample). Edge vs Kalshi is unknown until asks are joined.
- Why not a repeat: #223 found the small-favorite shortfall on regulation-only games. This adds the underdog side, the OT-inclusive check, every-season stability through 2027 and a game-type null. #38 (Paul & Weinbach) is 20+ point dogs on the full spread, and #150 (COOPER) covers sigma by game type, which shows little difference here (sd 11.05 to 11.60).
- Priority: medium-high (daily CBB slates; directly picks which side of a cushion leg to use).
- Sources: research/web_scout/scout225_cbb_gametype_cushions.py/.out.txt; context #223 and arXiv 2612.13313. Verified: scout-computed; not preregistered.


## #226 CBB-SIGMA-BY-TOTAL-IS-SMALL (own data, medium-low; tests #150 COOPER scoring-environment sigma; negative/near-null) — 2026-12-08
- Claim (computed, exploratory; data/cbb/games.parquet finals incl. OT joined to median close spread and total from data/cbb/closing_lines.parquet, n=18,570; script research/web_scout/scout226_cbb_sigma_by_total.py/.out.txt). #150 (COOPER) says win-probability sigma should depend on the scoring environment. In our data the margin-residual sd rises only a little with the close total: 11.03 (<130, n=589), 10.73 (130-138), 11.08 (138-146), 11.35 (146-154), 11.80 (154+, n=3,758); pooled 11.25. In-sample, E[r^2] = 14.1 + 0.769 x total. Fit on 2024-25 and scored on 2026-27 (n=7,366), a total-scaled sd improves favorite-cushion log loss by only 0.0003 at k=10 (0.50205 to 0.50174) and by 0.0000-0.0002 at k=6/8/12 and on dog cushions. The cushion hit rates move more with side than with sd: dog+10 runs 81.4-84.2% in every total bucket, fav-10 79.8-81.6%.
- Rule: do not spend model complexity on a scoring-environment sigma for CBB cushions. At most use sd about 10.8 for totals under 146 and about 11.8 for 154+ (computed). Put the effort into the side/spread-size mean shift (#223/#225), which moves hit rates by 2-5 pp vs this term's under 1 pp.
- Data needed: both parquets (have them).
- How to measure: already a 2024-25 fit / 2026-27 holdout. Re-check at the end of 2026-27. Revive only if the total-scaled sd beats pooled by more than 0.002 log loss on n>=5,000 holdout games.
- Expected effect: saves effort; under about 0.5 pp calibration change (computed).
- Why not a repeat: #150 logged COOPER's claim with no test, and #223/#225 kept one sd. This is the first holdout test of sd by total.
- Priority: medium-low (negative result; closes #150's scoring-environment part).
- Sources: research/web_scout/scout226_cbb_sigma_by_total.py/.out.txt. Verified: scout-computed; not preregistered.


## #227 CBB-HOLIDAY-HOME-FADE-REJECTED (own data, low-medium; tests #148; negative result) — 2026-12-08
- Claim (computed, exploratory; data/cbb/games.parquet finals joined to the median close spread from data/cbb/closing_lines.parquet; non-neutral n=16,163; rest = days since the team's previous game in the file; script research/web_scout/scout227_cbb_rest_holiday.py/.out.txt). #148 (Bang the Over, practitioner claim with no data) says home teams lose home court over the holiday/exam break and the close does not adjust. Our closes say the opposite or nothing. Non-neutral home cover residual (home margin plus home spread) Dec 18-Jan 2: +0.54 (se 0.33, n=1,219; 2024 +1.11, 2025 +0.53, 2026 +0.07). Outside that window: -0.10 (se 0.09, n=14,944). Home teams coming off a 7+ day layoff in the holiday window: -0.11 (se 0.52, n=521; by season +0.86 / +0.06 / -1.00). Layoffs overall (home 7+ days rest, away under 7): -0.23 (se 0.36, n=1,071). Away on 0-1 days rest with home on 2+: +0.38 (se 0.55, n=419), sign unstable by season. This matches research/cbb_track_2026-11-30/RESULTS_FACTORS.md, which finds rest priced in (no OOS gain).
- Rule: do not fade holiday-window home teams or post-exam-layoff teams in CBB legs. No holiday or layoff term in the model. If anything, the holiday home residual is slightly positive; that is a guess, not significant.
- Data needed: both parquets (have them); the 2026-27 holiday window (Dec 18 2026-Jan 2 2027), which starts in 10 days.
- How to measure: preregister now and score Dec 18 2026-Jan 2 2027 non-neutral home cover residual. Revive #148 only if it is below -1.0 with a CI excluding 0 (n>=350). Revive a holiday home lean only if it is above +1.0 with a CI excluding 0.
- Expected effect: avoids a wrong-direction adjustment (#148 implied a home penalty; the computed sign is +0.5, not significant).
- Why not a repeat: #148 logged the claim untested. cbb_track RESULTS_FACTORS tested rest_diff slopes but not the holiday window or holiday-layoff interaction.
- Priority: low-medium (negative result; a cheap holdout falls within 10 days).
- Sources: research/web_scout/scout227_cbb_rest_holiday.py/.out.txt; research/cbb_track_2026-11-30/RESULTS_FACTORS.md. Verified: scout-computed; not preregistered for past seasons; the 2026-27 window is preregistered here.


## #228 NBA-Q4-MEAN-REVERSION-REPLICATES-2612.13313 (own data, medium; NBA margin distributions, quarter/derived models, cushion legs; NBA analog of #223) — 2026-12-08
- Claim (computed, exploratory; data/nba_factors/team_games.pkl + pbp_team.pkl margin_q3, home rows of regulation-only games 2023-25, n=3,505; script research/web_scout/scout228_nba_q4_reversion.py/.out.txt). The file has no spreads, so expected margin is a leave-one-out season mean-margin difference plus the mean home edge (a strength proxy). Q4 residual on the Q1-3 residual has slope -0.118 (2023, n=1,169), -0.108 (2024), -0.109 (2025); pooled -0.112, corr about -0.18 to -0.19. The raw slope (no strength adjustment) is also negative in every season (-0.073 / -0.049 / -0.045), even though strength alone would push it positive. A Q3 lead of 10-15 points beyond expectation gives back 1.85 in Q4 (n=690), 15-20 gives back 1.68 (n=451), and 20+ gives back 2.72 (n=457). Full-game residual sd is 14.33, vs 15.68 if Q1-3 and Q4 were independent. That matches the paper's claim (arXiv 2612.13313, abstract: "In the NBA, WNBA, NCAA men's and women's basketball, NFL and NHL, effective halftime lies near two-thirds of regulation time"), and CBB #223 (slope -0.19).
- Rule: (1) any NBA margin model built from quarter or period pieces (the NBA 1Q project, derived 2H/4Q lines, sims) must include a negative Q4-on-lead term (about -0.11 x lead residual), or it will overstate the full-game sd by about 9% (computed) and underprice favorite cushion legs. (2) For pregame favorite cushion and alt-spread legs, use a full-game sd fitted directly on final margins, not one rebuilt from quarter variances.
- Data needed: have both pkl files (2023-25). NBA closing spreads to replace the strength proxy (quotes_nba.pkl was offloaded to Drive), and OT-inclusive margins.
- How to measure: refit with real closing spreads on 2023-25 and score 2025-26 / 2026-27 only. Kill if the 2026-27 adjusted slope is above -0.05, or if quarter-built sd is within 3% of the direct sd.
- Expected effect: about a 9% sd reduction for period-built models (computed), worth about 1-2 pp on 80% cushion legs (guess). No change for models already fit on final margins.
- Why not a repeat: #223 is CBB halves. No earlier entry measures NBA quarter-to-quarter margin dependence. Blowout entries (#85, #112, blowout/RESULTS.md) cover player minutes, not team margin dynamics.
- Priority: medium.
- Sources: https://arxiv.org/abs/2612.13313; research/web_scout/scout228_nba_q4_reversion.py/.out.txt. Verified: scout-computed; strength proxy, not spreads; regulation only; not preregistered.


## #229 CBB-TEMPO-MISMATCH-PRICED-IN (own data, low; CBB totals and total cushions; negative result) — 2026-12-09
- Claim (computed, exploratory; data/cbb/games.parquet tempo, each team's prior-game mean tempo within season, both teams with at least 5 prior games; median close total from data/cbb/closing_lines.parquet; n=15,258; script research/web_scout/scout229_cbb_tempo_mismatch.py/.out.txt). Untested belief: totals mis-price games between a fast and a slow team. The close total residual (actual minus close) by tempo-mismatch bucket: low (<1.6 poss) +0.71 (se 0.23); mid +0.99 (0.23); high (3.7-6.4) +0.31 (0.28); top 10% (>6.4) +0.36 (0.43). Under% runs 49.3-51.1 everywhere. OLS: residual = +0.80 - 0.041 x mismatch (se 0.057) - 0.095 x avg tempo (se 0.062). The mismatch coefficient is -0.009 / -0.034 / -0.140 / +0.219 for 2024-27, and the avg-tempo coefficient flips sign in 2027 (+0.19, n=816). Cushion hit rates barely move: over total-15 82.0-84.0%, under total+15 81.2-83.1% across buckets.
- Rule: no tempo-mismatch or pace-average term for CBB totals or total-cushion legs. The 15-point cushion from #224 holds across mismatch buckets.
- Data needed: both parquets (have them).
- How to measure: score 2026-27 to date (n=816 so far) at season end. Revive only if the mismatch coefficient is below -0.15 with a CI excluding 0 at n>=3,000.
- Expected effect: none. This avoids adding a noise feature.
- Why not a repeat: #146 is new-coach tempo carry-over, #08 is November totals, and #224 covers half dependence and the low-total bucket. No earlier entry tests tempo mismatch against the close.
- Priority: low (negative result).
- Sources: research/web_scout/scout229_cbb_tempo_mismatch.py/.out.txt. Verified: scout-computed; not preregistered.



## #230 CBB-NONCON-BIG-SPREAD-WIDER-SD (own data, medium-high; CBB cushion legs / >=80% rule; tests #150 COOPER conference part) — 2026-12-09
- Claim (computed, exploratory; data/cbb/games.parquet finals incl. OT joined to median close spread from data/cbb/closing_lines.parquet, n=18,570; conference game = same home/away conference; script research/web_scout/scout230_cbb_sigma_conf.py/.out.txt). The margin residual (margin + home spread) sd is 11.02 in conference games but 11.60 in non-conference home games (11.45 neutral). The gap is in lopsided games: |spread|>=10 non-con home sd 12.00 (n=3,103) vs conference 11.02 (n=2,161). Cushion hit rates at |spread|>=10, all seasons: conference fav-10 84.4%, dog+10 81.1%; non-con home fav-10 81.4%, dog+10 79.7%. Held out 2026-27 (fit on 2024-25): non-con home big spread sd 12.19, fav-10 80.4%, dog+10 79.3% (n=1,547) vs conference big spread sd 11.08, fav-10 83.5% (n=721). So the "big favorite -10 cushion hits about 84%" from #223/#225 is mostly a conference-game result; in non-con buy games it is about 80%, and the dog+10 side is under 80%. Holdout log loss gain from group sd + mean is small overall (about 0.0001-0.0004 per leg at k=6-12) because most games are not lopsided.
- Rule: for CBB spread-cushion legs, use sd about 12.2 (not one pooled 11.1-11.25) when the game is non-conference and |close spread|>=10. Under the >=80% leg rule, skip non-con dog+10 legs and treat non-con fav-10 as about 80%, not 84%. Keep the conference-game 84% figure.
- Data needed: both parquets (have them). Conference labels from games.parquet.
- How to measure: fit sd by (conference, |spread|>=10) on 2024-26; score 2026-27 only at season end (most non-con games are already played by early January, so the 2026-27 non-con sample is nearly complete then). Kill if 2026-27 non-con big-spread sd is within 0.4 of conference big-spread sd, or if non-con fav-10 hit is at or above 82.5% at n>=1,500.
- Expected effect: about 3-4 pp lower hit rate on big non-con fav-10 legs than our cushion figure implies (computed); worth more right now, since December slates are mostly non-conference. Dollar value unknown.
- Why not a repeat: #150 logged COOPER's conference/lopsidedness sigma claim with no test; #226 tested only the total-scaled part (negative). #223/#225 gave pooled big-favorite cushion rates without a conference split. #73 is information-tier variance, not conference.
- Priority: medium-high (direct per-leg calibration for current slates).
- Sources: research/web_scout/scout230_cbb_sigma_conf.py/.out.txt; COOPER claim as logged in #150. Verified: scout-computed; not preregistered.



## #231 CBB-TOTAL-CUSHION-FLAT-BY-SPREAD-AND-CONF (own data, low; CBB total cushions; null, companion to #230) — 2026-12-09
- Claim (computed, exploratory; data/cbb/games.parquet finals incl. OT joined to median close spread and total from data/cbb/closing_lines.parquet, n=18,570; script research/web_scout/scout231_cbb_total_by_spread.py/.out.txt). After #230 found the margin sd is wider in non-conference big-spread games, I checked whether the total residual (actual total minus close total) does the same. It does not, in any steady way. Pooled total-residual sd 16.55, mean +0.65. Across conference / non-con home / non-con neutral x |spread| buckets (n>=80), sd runs 14.3-17.5 with no ordering, and over(total-15) / under(total+15) hit 80.5-85.7% (all seasons). Big non-con games (|spread| 20+, n=1,397) sd 16.07, over-15 82.2%, under+15 81.9%. Linear trend of mean total residual on |spread|: +0.008 per point fit on 2024-25, by season +0.038 / -0.016 / +0.052 / -0.100 (2024-27). The 2026-27 holdout cells bounce 78.9-88.8% on small n.
- Rule: no conference or spread-size term for CBB total-cushion legs. Keep the #224 15-point cushion for about 80-82%. Blowout/garbage-time totals need no special handling.
- Data needed: both parquets (have them).
- How to measure: re-score at season end on 2026-27 only. Revive only if a group x spread cell holds an over-15 or under+15 rate below 79% with n>=500 in both training and holdout.
- Expected effect: none (null). It keeps #230's sd change limited to sides.
- Why not a repeat: #224 covers half dependence and the total level, #229 tempo mismatch, #226 side sd by total, #230 side sd by conference. None splits total residuals by spread size or conference.
- Priority: low (null).
- Sources: research/web_scout/scout231_cbb_total_by_spread.py/.out.txt. Verified: scout-computed; not preregistered.



## #232 MODEL-EDGE-ONLY-MOVES-PRICE-IN-WIDE-EARLY-BOOKS (paper + own data, medium-high; Kalshi legs, early entry, blend weight) — 2026-12-09
- Paper: Yushkov, "Model Edge or Model Miscalibration? A Prospective Test on Polymarket Tennis", arXiv 2612.08019 (https://arxiv.org/abs/2612.08019). Abstract text: "The market is calibrated before play; the live ensembles are not." "Controlling for the current price, the models anticipate the pre-start price a day ahead, mostly on markets whose order book has not formed, and add almost nothing from six hours out." "No taker strategy earns a gross return significantly above zero. An edge against a market price is not evidence that the price is wrong."
- Our replication (computed, exploratory; data/leg_prob_sidecar.jsonl kind=snapshot only, not backfilled, 8,119 ticker-sides; script research/web_scout/scout232_model_drift_by_book.py/.out.txt). For each snapshot at least 2h before the ticker's last snapshot within 2h of tip, I regressed drift (last mid - mid) on edge (cal_p - mid), controlling for the previous move. Slopes (edge coefficient; n = snapshot pairs, correlated within ticker, so naive se is too small):
  - CBB totals: tight book (ask-bid <=1c) -0.006 (n=463); wide (>=4c) +0.527 (n=11,706); lead >=18h +0.708 (n=5,323); lead <6h -0.015 (n=3,239).
  - CBB spreads: tight +0.012 (n=656); wide +0.236 (n=5,063); lead <6h +0.073 (n=1,911).
  - NBA points: tight -0.526 (n=821); wide +0.681 (n=327); lead <6h -0.684 (n=743). Assists, rebounds and threes are the same shape: wide books +0.30 to +0.48, tight -0.09 to +0.20.
  - CBB moneyline -0.07 everywhere (n=515). NHL points about 0 (n=1,266).
- Claim: the paper's pattern shows up in our legs. Model-vs-price disagreement only "moves the price" in wide, early books. In tight books and inside 6h it adds nothing, and for NBA points it is negative. Caveat: the wide-book slope may be partly mechanical. A noisy mid that reverts would give the same slope even if the model had no information. Outcomes are needed to separate the two (the paper's main point).
- Rule (proposed): treat cal_p - ask as edge only when the book is wide (>=4c) and the lead is >=18h. With a tight book or inside 6h, set leg p to about the de-vigged mid for the >=80% floor check (model p can veto but not add). Never count CBB moneyline model edge as edge.
- Data needed: the sidecar (on disk) plus settled outcomes per ticker. Outcomes come from Kalshi settlement or games.parquet/box scores mapped from tickers; the mapping is not done here.
- How to measure: on Dec 2026 to Jan 2027 settled legs, fit logit(y) = a + b*logit(mid) + g*edge separately for tight/wide x lead buckets. Kill if g in tight books or <6h is >= 0.5 with a CI excluding 0 (the model does carry information there), or if g in wide early books is <= 0 (the drift was mechanical mid reversion).
- Expected effect (guess): fewer false >=80% legs where cal_p clears the floor but a tight Kalshi mid sits well below it. Size unknown until outcomes are joined.
- Why not a repeat: #205 proposed the drift-absorption regression (Foley et al.) but needed near-tip asks from the snapshots store. This uses the sidecar's repeated snapshots instead and adds the paper's book-formation and lead-time split. #12 is the price-vs-probability wedge by book depth, not model edge. 2612.08019 was not in research/ before this run.
- Priority: medium-high (decides when model disagreement should count toward the >=80% leg rule).
- Sources: https://arxiv.org/abs/2612.08019; research/web_scout/scout232_model_drift_by_book.py/.out.txt. Verified: abstract quoted from the Firecrawl paper index; replication scout-computed, not preregistered, no outcomes yet.



## #233 OUTCOME-TEST-OF-232: MODEL BEATS KALSHI MID ONLY IN WIDE EARLY BOOKS; CBB cal_p RUNS HIGH IN TIGHT/LATE BOOKS (own data, high; >=80% leg rule) — 2026-12-09
- Claim (computed, exploratory; research/forward_tracker/log.jsonl joined to research/forward_tracker/results.jsonl (8,647 settled tickers, Dec 2-8 2026 slates); one row per ticker-side per width x lead bucket (first logged), n=32,176; logistic y ~ logit(mid) + g x (logit cal_p - logit mid); script research/web_scout/scout233_edge_outcomes_by_book.py/.out.txt). This is the outcome test #232 asked for, and it confirms #232. Pooled over sports:
  - Wide book (ask-bid >=4c) and lead >=18h: g +0.570 (se 0.061, n=4,739). Log loss cal_p 0.4336 vs mid 0.4732. The model adds real information there. For cal_p >=0.80 legs, hit 87.8%, mean cal_p 89.9%, mean mid 78.7%.
  - Everywhere else cal_p log loss is worse than the mid: lead <6h g -0.115 (se 0.054, n=13,438), LL 0.4256 vs 0.4082; tight books g -0.004 (se 0.081, n=7,517), LL 0.4818 vs 0.4655.
  - CBB spreads, tight books: cal_p >=0.80 legs hit 81.4% at 6-18h (n=129, mean cal_p 89.5%, mean mid 81.1%) and 85.2% at <6h (n=420, cal 90.1%, mid 85.3%). The hit rate tracks the mid, not cal_p.
  - CBB totals: tight <6h 82.6% hit vs cal 87.7% (n=321); mid-width <6h g -0.509 (se 0.124). Wide >=18h g +0.524 (se 0.096); LL cal_p 0.4389 vs mid 0.5155.
  - CBB moneyline: cal_p >=0.80 legs hit 78.9% vs mean cal_p 90.3% (n=213); g -0.555 (se 0.178).
  - NBA props: cal_p and mid are within about 0.002 LL everywhere, so there is little to gain either way. NHL points wide 6-18h: 84.4% hit vs cal 91.2% (n=475).
- Rule (proposed for the >=80% leg check): leg p = mid when ask-bid <=3c or lead <18h, with cal_p allowed only to veto. Use cal_p (or the #205 blend) only in wide books >=18h out, where the mid is uninformative. For CBB moneyline, never let cal_p lift a leg over the floor.
- Caveats: one week of slates (Dec 2-8), rows correlated within games and slates (se too small), wide-book mid is a poor reference and the ask is what we pay. Early-entry legs in wide books still need the ask, not the mid, to clear the floor.
- How to measure: re-run weekly through Jan 2027 on new settled tickers only (holdout = slates after Dec 9). Kill if tight/late g turns >= +0.3 with |z|>2 across two consecutive weeks, or if wide-early g falls below +0.2.
- Expected effect (computed on this week): CBB spread/total floor legs in tight or late books are about 3-8 pp less likely to hit than cal_p says. Dropping or re-pricing them should raise realized per-leg hit rates toward the 80% floor. Dollar value not estimated.
- Why not a repeat: #232 used price drift only, with no outcomes. #205 is the drift-blend method, never run on outcomes. Earlier calibration work (research/calibration_board.md) does not split by book width x lead.
- Priority: high.
- Sources: https://arxiv.org/abs/2612.08019; research/web_scout/scout233_edge_outcomes_by_book.py/.out.txt. Verified: scout-computed; not preregistered; one week.



## #234 KALSHI-NEAR-TIP-MID-IS-CALIBRATED-AT-80-99 (own data, medium; >=80% legs; supports #233, Kalshi analog of #178) — 2026-12-09
- Claim (computed, exploratory; research/forward_tracker/log.jsonl last logged quote within 6h of tip per ticker-side, joined to results.jsonl; 7,914 settled legs, settled Dec 4-9 2026, 6 slate days; script research/web_scout/scout234_kalshi_fav_reliability.py/.out.txt). Pooled hit rate vs mean ask / mean mid by ask bin: [0.80,0.85) 81.9% (se 1.2) vs 82.1/81.2; [0.85,0.90) 86.5% (0.9) vs 87.1/86.0; [0.90,0.93) 89.9% (1.0) vs 91.0/89.8; [0.93,0.96) 92.9% (0.8) vs 93.9/92.6; [0.96,0.99) 96.5% (0.6) vs 97.0/95.3. So the near-tip mid is about calibrated across the >=80% range (hit minus mid +0.1 to +1.2 pp). Buying at the ask costs about 0.2-1.2 pp per leg before fees. There is no favorite-longshot premium to harvest, matching #178's Polymarket result. By market, CBB spreads and totals sit within about 2 pp of the ask in every bin (n=139-452 per bin). NBA/NHL prop bins (n=45-199) swing -5.7 to +5.9 pp, inside about 2 se.
- Rule: for legs placed inside 6h, take leg p from the Kalshi mid (as #233 proposes). A >=80% leg bought at the ask has no built-in edge, and an N-leg parlay at near-tip asks starts about N x 0.6 pp behind before fees (computed pooled average). Real edge has to come from early entry in wide books (#232/#233) or from a model signal that beats the mid out of sample.
- Data needed: on disk (forward_tracker log + results).
- How to measure: re-run weekly on settlements after Dec 9; holdout = those weeks only. Kill if any pooled bin's hit minus ask is above +1.5 pp with |z|>2 for two straight weeks (then a real favorite premium exists to buy).
- Expected effect: none directly. It removes a false source of confidence and sets the bar for any edge claim at near-tip prices.
- Why not a repeat: #178 is Polymarket (paper), #12 is a hypothesis about depth with no test, and #233 compares cal_p to mid but does not test the mid's own reliability. This is the first own-data Kalshi reliability check at 80-99%.
- Priority: medium.
- Sources: research/web_scout/scout234_kalshi_fav_reliability.py/.out.txt. Verified: scout-computed; 6 days; correlated within games; not preregistered.



## #235 EARLY-WIDE-BOOK ASK BUYS DO NOT PAY: cal_p > ask still loses (own data, high; limits #232/#233) — 2026-12-09
- Claim (computed, exploratory; research/forward_tracker/log.jsonl earliest quote >=18h before tip per settled ticker-side (5,238), joined to results.jsonl, settled Dec 4-9 2026 (6 days); pnl per $1 contract = hit - ask - fee (logged fee, or 0.07*p*(1-p) if missing); script research/web_scout/scout235_early_ask_pnl.py/.out.txt). #233 found cal_p beats the mid in wide (>=4c) books >=18h out. Taking those asks still loses:
  - Wide, cal_p - ask >= 0: n=576 (153 games), hit 71.5% vs ask 77.4% (cal 82.4%), -7.03c/contract (se 1.80 naive), ROI -8.9%.
  - Same with ask >=0.80: n=248, hit 83.9% vs ask 89.1% (cal 91.4%), ROI -6.6%.
  - Edge >=0.03, ask >=0.80: n=66, hit 87.9% vs ask 86.5%, +0.54c (se 4.03), flat.
  - Edge >=0.06: ROI -8.1% (all asks) and -3.7% (ask >=0.80).
  - By market (wide, edge >=0.03, ask >=0.50): CBB spread n=182, hit 69.8% vs ask 72.8% (cal 82.4%), ROI -5.8%. CBB ML n=34, 55.9% vs 67.2%, ROI -18.6%.
- Reading: #233's wide-early g>0 means cal_p is a better number than a wide-book mid, which is nearly uninformative. It does not mean cal_p beats the ask. Legs the model rates above the early ask hit about 5-15 pp below cal_p. That matches #233's overconfidence and #234's fair near-tip price. Selection effect: picking legs where cal_p > ask chooses the legs where the model is most overconfident.
- Rule: do not treat "cal_p >= ask" on early wide-book legs as edge. Update the #232/#233 proposal: the model may veto in all books, and nothing lifts a leg over the 80% floor except the price itself (ask, or mid inside 6h). Early entry is justified only if a model term is shown to beat the ask out of sample.
- How to measure: re-run weekly on settlements after Dec 9 (holdout). Kill (re-open early-edge buying) if wide, edge >=0.03, ask >=0.80 pnl is above +2c with |z|>2 at n>=300 legs across >=150 games.
- Expected effect (computed this week): about 5-9% ROI loss per early leg bought on model edge. In a 5-leg $1 parlay that compounds; the size depends on the legs.
- Why not a repeat: #205 proposed the drift blend, #232 drift, #233 cal_p vs mid, #234 near-tip reliability. None scored realized P&L at the early ask.
- Priority: high (directly about real-money leg selection and early entry).
- Sources: research/web_scout/scout235_early_ask_pnl.py/.out.txt. Verified: scout-computed; 6 days; correlated within games (naive se); not preregistered.



## #236 KALSHI-LEG-DRIFT-OVERREACTS: legs that faded >=4c beat their late price, steamed legs miss it (own data, medium; small n) — 2026-12-09
- Claim (computed, exploratory; research/forward_tracker/log.jsonl earliest quote >=8h and last <=3h before tip per settled ticker-side, both books <=6c wide, joined to results.jsonl; n=1,986 legs, settled Dec 4-9 2026; drift = late mid - early mid; script research/web_scout/scout236_drift_vs_outcome.py/.out.txt). Hit rate vs late mid (late-ask pnl per $1 contract incl. fee):
  - All late asks: faded (drift <=-4c, n=105, 43 games) 81.9% vs mid 73.3%, +8.6 pp (se 3.8), +6.62c. Flat (n=1,761) -0.4 pp, -2.20c. Steamed (>=+4c, n=93, 44 games) 74.2% vs 79.5%, -5.3 pp (se 4.5), -7.22c.
  - Late ask >=0.70: faded n=77, 90.9% vs 78.9%, +12.0 pp (se 3.3), +10.17c. Steamed n=81, 76.5% vs 82.1%, -5.6 pp, -7.42c.
  - Late ask >=0.80: steamed n=52, 78.8% vs 86.5%, -7.6 pp (se 5.7), -9.35c. Flat n=1,223, +0.1 pp.
  - Per sport/market cells are all under 40 legs (not reported).
- Hypothesis: same-day Kalshi leg moves of 4c+ overshoot. Prices partly reverse against the outcome, the way Simon 2025 (#46) describes for book moneylines. A leg whose price fell 4c+ from morning to near tip is underpriced late, and one that rose 4c+ is overpriced.
- Rule (shadow only until confirmed): for the >=80% floor, do not add a leg because its price steamed into the 80s. Shadow-log faded legs (late ask >=0.70, drift <=-4c) as candidates and track the late-ask P&L. Never act on a drift without the injury recheck: a fade caused by a real scratch or minutes news is not overreaction.
- Data needed: on disk. Add a reason tag to fades (injury/news vs none) from the Injury & Lineup Watcher files to split the effect.
- How to measure: preregister now; holdout = settlements after Dec 9 only. Need >=300 legs per arm from >=120 games. Kill if faded hit-mid <= +2 pp or steamed >= -1 pp at that size, or if the effect sits entirely in legs with a logged injury/news cause.
- Expected effect: unknown. This week's +8 to +12 pp is surely too high given n about 100 and correlated legs. A guess at a real effect is 2-4 pp, if any.
- Why not a repeat: #46 is book moneyline move autocorrelation to the close (paper). #232 regresses drift on model edge. #234/#235 cover price level and early-ask P&L. None tests whether Kalshi leg drift predicts outcomes beyond the late price.
- Priority: medium (small sample; cheap to shadow).
- Sources: research/web_scout/scout236_drift_vs_outcome.py/.out.txt; #46 (Simon 2025 IJSF as logged). Verified: scout-computed; 6 days; not preregistered.



## #237 >=80% KALSHI LEGS DON'T FAIL TOGETHER NEAR TIP (own data, medium-low; parlay joint pricing) — 2026-12-09
- Claim (computed, exploratory; research/forward_tracker/log.jsonl last quote <=6h before tip, mid 0.80-0.99, joined to results.jsonl; 5,405 settled legs, Dec 3-8 2026 tips; residual = hit - mid; pairs within a game exclude the same ticker prefix (other side or rungs of the same line); script research/web_scout/scout237_leg_cofailure.py/.out.txt).
  - Same game, different lines: all sports corr +0.002 (80,654 pairs, 311 games), joint hit 79.5% vs product of mids 78.3%. NBA props +0.006 (66,408 pairs but only 21 games). NHL player points +0.060 (3,586 pairs, 49 games). CBB spread/total/ML lines in the same game -0.039 (10,660 pairs, 244 games), joint 81.5% vs 81.6%.
  - Same day, different games: corr +0.0001 (1.58M pairs).
  - Daily hit minus mean mid: -1.1 to +2.3 pp, all within about 2 binomial se (n=442-1,724 per day). No slate-wide shock days this week.
- Rule: for parlays of >=80% legs priced near tip, multiplying leg probabilities (mids) is about right across games and across players in the same NBA game. Two small corrections are worth testing. NHL same-game player-points legs are slightly positively correlated (+0.06), so the joint is a bit better than the product. CBB legs from different markets of the same game (spread with total) are slightly negatively correlated (-0.04), so the joint is a bit worse; avoid stacking both from one CBB game when a cross-game swap exists.
- How to measure: re-run weekly on settlements after Dec 9 (holdout). Adopt the NHL/CBB adjustments only if each keeps the same sign with |corr| >= 0.03 over >=150 games. Kill the independence assumption if cross-game same-day corr exceeds +0.01 or any day misses by >3 se.
- Expected effect: tiny. A 0.04 correlation between two 0.85 legs moves the joint by about 0.5 pp (computed: 0.04 x 0.85 x 0.15). It mostly confirms our pricing math. It does not add edge.
- Why not a repeat: #200 found NHL SOG floors independent in book data (2023-26). research/parlay_corr_v1 / correlations.json are model correlations. This is the first check on realized Kalshi near-tip outcomes against price, across games, days and CBB markets.
- Priority: medium-low.
- Sources: research/web_scout/scout237_leg_cofailure.py/.out.txt. Verified: scout-computed; 6 days; NBA only 21 games; not preregistered.



## scout-2026-12-09-238 — Near-tip Kalshi spread width: wide books' truth sits near the ask (exploratory, own data)
- Claim: For legs last logged <=3h before tip with mid >=0.75 (5,654 settled legs, Dec 4-9), tight books (1-2c) are priced right at mid, but in wide books (>=3c, n=2,014) the hit rate sits about 0.85 of the way from bid to ask: hit-mid +1.4 pp (game-clustered se ~1.0), identical in both halves (Dec 4-6 +1.4, Dec 7-9 +1.4); hit-ask -0.5 pp.
- Detail (computed): spread 1c +0.9 (n=1,935), 2c -0.8 (1,705), 3-4c +0.7 (1,614), >=5c +4.2 (400, se 1.5). Mid 0.75-0.85 wide +3.5 (se 1.8) vs tight +1.3; 0.85-0.93 wide +1.8 vs tight -1.0; 0.93+ wide -0.7 (reverses). CBB wide +1.5 (n=1,550) vs tight -0.7; NBA wide +1.3 (20 games); NHL wide +0.3 (n=84).
- Rule: market p = mid if spread <=2c, else bid + 0.85*(ask-bid). Shadow use for the >=80% floor check and parlay product pricing. Refines #234 (mid calibrated overall) and fits #236 (faded legs beat late mid).
- Data: research/forward_tracker/log.jsonl + results.jsonl (on disk).
- Test: preregister; holdout settlements after Dec 9; >=1,500 wide legs, >=200 games, >=300 non-CBB. Keep if wide hit-mid >= +0.8 (se <=0.7) and tight within +/-0.7. Kill if wide < +0.3 or the gain is CBB-only.
- Expected effect: guess ~1 pp per wide leg (2-3 pp on a 3-leg joint) if real. Priority: medium.
- Sources: research/web_scout/scout238_spread_width_near_tip.py, .out.txt. Verified: scout-computed, 6 days, not preregistered.



## scout-2026-12-09-239 — Quote activity is not a mispricing key (exploratory null, own data)
- Tested: legs with >=3 forward-tracker snapshots spanning >=3h inside 8h of tip, last snapshot <=3h, mid >=0.75 (4,330 settled legs, Dec 4-9). Count of bid/ask changes as a staleness key.
- Result (computed): 0 legs had no change at all. 1-2 changes (n=846): hit-mid +1.5 pp (game-cl se 1.2); 3+ changes (n=3,484): +0.6 (se 0.7). Tight books: +1.5 vs -0.2 (se 1.4/0.8). Wide books: +1.6 vs +2.1, so spread width (#238) explains the wide side. NHL active -2.0 (se 2.8, thin).
- Side note: active legs at mid 0.75-0.85 hit +2.1 pp over mid (se 1.1, n=1,232), which matches #238's lower band; 0.85+ bands are about calibrated.
- Rule: no stale-quote filter or bonus. Revive only if the holdout shows low-activity minus active >=1.5 pp in tight books with se <=0.7.
- Sources: research/web_scout/scout239_stale_quotes.py, .out.txt. Verified: scout-computed, 6 days, null, not preregistered. Priority: low.
- Also checked this pass: arXiv API (kalshi, sports prediction market, player props, betting calibration, parlay) found no new paper worth a test; 2611.10152, 2603.26620 and 2611.41813 are already in the repo, and 2608.12291 was skipped before.



## scout-2026-12-09-240 — Market veto for the >=80% leg rule (exploratory, own data)
- Data: last forward-tracker snapshot <=3h before tip, 7,046 settled legs, Dec 4-9 (research/forward_tracker log + results).
- Model promotes (cal_p >=0.80, mid 0.70-0.80): n=288, 185 games, hit 73.3% vs mid 76.8 (hit-mid -3.5, cl se 2.8); first half -2.1, second half -5.7; CBB 71.9% (n=199), NBA 72.3% (n=47), NHL 81.0% (n=42, thin). ROI at ask before fees -5.9%.
- Market promotes (cal_p <0.80, mid >=0.80): n=505, hit 87.5% vs mid 85.7 (+1.8, se 1.5), positive in both halves; nearly all CBB.
- Both agree (>=0.80): n=4,365, hit 90.0 vs mid 89.7 (+0.4).
- Also (computed): plain mid 0.75-0.80 legs hit 78.3% (n=784), so a 0.75-0.80 Kalshi leg does not qualify for 80% either.
- Rule: shadow floor-check p = min(cal_p, market p), using #238 market p. Drop legs with cal_p >=0.80 but mid <0.80.
- Test: holdout after Dec 9, >=400 model-promoted legs; keep if hit < mid by >=2 pp (se <=1.5) and hit <78%; kill if model-promoted hit >= mid.
- Priority: high (it bears directly on the floor grid, which rates legs by model p). Sources: research/web_scout/scout240_mid70s_near_tip.py, .out.txt. Verified: scout-computed, 6 days, not preregistered.



## scout-2026-12-09-241 — Kalshi CBB total ladders lean over (exploratory, own data)
- Data: last forward-tracker snapshot <=3h before tip, legs with mid >=0.70, 6,364 settled legs Dec 4-9 (2,039 YES, 4,325 NO).
- Pooled side split (computed): NO +1.2/+1.3 pp over mid in each half, YES -1.1/-1.2. By market, almost all of it is CBB totals: NO (under side) +4.0 (n=1,045, se 1.7), YES (low-line overs) -3.4 (n=1,074, se 2.2). NBA points, rebounds and assists and NHL points show no consistent side gap. NBA threes are positive on both sides (+2.2 YES, +3.6 NO). CBB spreads: YES +3.1 (n=179), NO +0.3.
- Slate check: per-game under lean (hit-mid signed toward under) is +3.6 pp over 242 games. Daily means were -2.0, +5.9, +1.0, +10.6, -4.8, +8.6 (sum z^2 7.7 on ~5 df), so it isn't one shock slate, but 2 of 6 days reversed.
- Related: #224 (book 12-pt CBB total cushions hit only 77-78%), which is the same direction.
- Rule: shadow shrunk adjustment of about ±2 pp on CBB total rungs by side; prefer under-side rungs. Test: holdout >=400 games and >=10 slates; kill if lean <= +0.5 pp. Next step: check the Kalshi ladder median vs the book close total.
- Sources: research/web_scout/scout241_yes_no_side.py, .out.txt. Verified: scout-computed, 6 days, not preregistered. Priority: medium.



## scout-2026-12-09-242 — Check on #241: CBB totals historically go over the close (exploratory, own data)
- Trigger: Malter Analytics' 2026-27 CBB table (search excerpt) shows unders at 50.3-66.7% across total bands (1,467 games), which matches #241's Kalshi under lean. Is it structural or a shock? https://www.malteranalytics.com/market-insights/trends?sport=cbb
- Repo data (data/cbb games + closing_lines, pushes dropped), mean of final total minus close total, computed: 2023-24 Nov +1.73, Dec +1.02, Jan +0.57, Feb +0.70, Mar +0.77; 2024-25 -0.11/+1.04/+0.57/+0.96/+1.01; 2025-26 +0.18/+1.13/+0.42/+0.55/+0.93. Pooled pre-2026-27: Nov +0.55 (se 0.28), Dec +1.07 (0.30), Jan +0.51, Feb +0.74, Mar +0.90; unders 48.5-51.1%.
- 2026-27: Nov +0.23 (n=1,293, unders 50.0%), Dec so far -1.39 (n=370, unders 53.0%). Weekly means swing -2.33 to +3.52.
- Shock size: weekly mean z^2 1.67 means a shock sd of about 0.74 pts; daily z^2 1.15, about 0.83 pts. Against a resid sd of 16.5, that's an implied same-slate correlation of about 0.002 (no leg-count cap needed; agrees with #237).
- Read: #241's under lean probably comes from a low-scoring week. History leans over, not under. Keep #241 shadow-only; test a +0.7 pt over shift instead.
- Sources: research/web_scout/scout242_cbb_early_unders.py, .out.txt. Verified: scout-computed, not preregistered. Priority: medium.



## scout-2026-12-09-243 — Tip time doesn't hurt Kalshi near-tip legs (exploratory, mostly null)
- Data: last snapshot <=3h before tip, mid >=0.75, 5,654 settled legs Dec 4-9; tip converted to ET.
- Computed hit-mid: before 7pm ET +0.2 (n=2,206, se 1.0); 7-9pm +0.5 (n=2,494, se 0.9); 9-10:30pm +1.9 (n=928, se 1.1; CBB +1.8, NBA +2.8 over 5 games, NHL -1.2); 10:30pm+ only 26 legs. Weekend +0.3 vs weekday +0.8.
- Rule: no late-tip haircut; at most a shadow flag for 9pm+ ET. Holdout: >=1,500 late legs; adopt a bonus only if >= +1.5 (se <=0.8).
- Slate check this pass: the official NBA injury report (10:15 AM ET Dec 9 PDF) lists only Dec 10 games, all "NOT YET SUBMITTED", so there are no NBA games today. Daily Faceoff returned 403 to a plain fetch, so NHL goalies weren't checked.
- Sources: research/web_scout/scout243_tip_hour.py, .out.txt. Priority: low.



## scout-2026-12-09-244 — No player-level persistence in NHL prop over mispricing (exploratory null)
- Data: data/engine/quotes_nhl.pkl, near-close modal lines 2023-26, points + SOG pooled (per-market splits had too few players with >=10 legs in both seasons). e = over hit minus de-vigged p_over, averaged per player per season.
- Computed season-to-season correlation: 2023->24 -0.005 (74 players), 2024->25 +0.343 (68), 2025->26 -0.093 (94). The sd of player means (0.135-0.138) is about noise (0.120-0.132). Next-season e by prior tercile isn't monotone in 2 of 3 pairs.
- Rule: no per-player bias or blacklist for NHL floor legs; keep market/role/line keys.
- Note: data/engine/quotes_nba.pkl (used by #182-#215) is no longer on local disk, so the NBA version needs the Drive copy.
- Slate check this pass (Daily Faceoff via Firecrawl, about 8 AM PT): 3 NHL games Dec 9 (DET@NJ 7:00 ET, TOR@DAL 7:30, SJ@LA 9:30). Only Tarasov (DET) is confirmed so far; the other five starters are unconfirmed. No NBA games today. Firecrawl credits remaining: 28,247 before the scrape.
- Sources: research/web_scout/scout244_player_bias_persist.py, .out.txt. Priority: low.



## scout-2026-12-09-245 — Leg calibrators overshoot on big moves (exploratory, own data)
- Data: last forward-tracker snapshot per settled leg with cal_p >=0.80 (5,570 legs, Dec 4-9). Fields cal_p, model_p, cal_method, cal_n.
- cal_n isn't a useful key (it just identifies the method). By method: alt_ladder_v1.leg_prob hit-cal -0.7 (n=2,463), cbb synthetic alt total -1.7, alt spread -0.9, CBB moneyline -8.1 (n=64; already in #233).
- Direction of move (cal_p - model_p), computed: lowered >3pp: hit 88.1, cal 86.2, model 90.5 (n=528, hit-cal +1.8, se 1.5); lowered 0.5-3: -0.9; unchanged: -1.0; raised 0.5-3: -1.4; raised >3pp: hit 86.4, cal 89.4, model 82.1 (n=866, -3.0, se 1.9; both halves -2.7/-3.2).
- Calibrator-promoted (model_p <0.80, cal_p >=0.80): hit 77.9% vs cal 83.7 (n=298, 25 games, se 4.2).
- Rule (shadow): halve calibration moves bigger than 3 pp; don't let a calibrator raise alone qualify a leg for >=80%. Pairs with #240's market veto.
- Test: holdout >=1,000 big-move legs; keep if half-shrink beats cal_p log loss in both directions.
- Sources: research/web_scout/scout245_cal_n.py, .out.txt. Verified: scout-computed, 6 days, not preregistered. Priority: medium-high.



## scout-2026-12-09-246 — Near tip, rate >=80% legs on the market, not cal_p (exploratory, out-of-time split)
- Data: last snapshot <=3h before tip, 7,046 settled legs. Fit on Dec 4-6 (n=4,311), test on Dec 7-9 (n=2,735).
- Test log loss: mid 0.4110, mid_adj (#238) 0.4111, min(cal, mid_adj) (#240) 0.4140, half-shrunk cal (#245) 0.4264, cal_p 0.4271, model_p 0.4274.
- Logit stack (intercept, logit mid_adj, logit cal_p): train [0.12, 1.036, -0.122], refit on test days [-0.031, 1.183, -0.178]. By sport: CBB [0.20, 1.01, -0.15], NBA [-0.02, 0.80, +0.21], NHL [-0.06, 2.79, -1.59] (n=448). Only NBA gives the model a positive weight; NBA test LL is cal 0.4115 vs mid_adj 0.4130.
- Legs picked at >=0.80 on the test days: by mid, hit 90.1% vs p 89.0 (n=1,861); by cal_p, 88.7% vs 89.3 (n=1,844).
- Rule (shadow): near-tip floor p = mid for CBB/NHL; NBA about 0.8 mid + 0.2 cal_p (logit), refit weekly. This makes #240's veto automatic. #238 isn't confirmed by LL yet.
- Sources: research/web_scout/scout246_stack.py, .out.txt. Priority: high.



## scout-2026-12-09-247 — Kalshi NBA threes ladders price both tails too fat: >=80% threes legs hit above mid on both sides (exploratory)
- Data: forward tracker, last NBA prop snapshot <=6h before tip, mid 0.80-0.99, settled Dec 4-9 (20 games).
- player_threes YES (low rung, e.g. 1+): n=111, hit 90.1% vs mid 85.6, hit-mid +4.5 pp (game-clustered se 3.2), hit-ask +3.6. After Dec 5: +5.8 (se 2.8, n=83).
- player_threes NO (high rung, e.g. under 3/5): n=334, hit 91.9% vs mid 88.8, +3.2 pp (se 1.8), hit-ask +2.2. Dec 4-5 +4.8 (se 2.3, n=91), after Dec 5 +2.5 (se 2.3, n=243).
- Other NBA props are not stable: points YES +0.5 / NO +1.2; rebounds YES +1.8 / NO -2.6; assists YES -0.7 / NO +0.3, and they flip sign between the two periods. Only threes is positive on both sides in both periods.
- Our cal_p doesn't see it (threes YES mean cal_p 86.2 vs mid 85.6; NO 89.4 vs 88.8).
- Reading: the threes count is less spread out than Kalshi prices it (0 makes and big nights both overpriced). Mechanism is my guess, not tested.
- Rule (shadow): for NBA threes legs near tip, p = mid + 3 pp (cap 0.97) on both YES-low and NO-high sides; lets threes legs qualify for >=80% cells more often. Not live.
- Test: preregister; holdout settlements after Dec 9; need >=400 threes legs over >=60 games; keep if hit-mid > +1.5 pp on both sides with cl se < 1.5; kill if either side <= 0 at 60 games. Side check: book 3PM history (quotes_nba.pkl is on Drive) to fit a binomial-vs-NB dispersion for 3PM.
- Dead end this run: a 'lowest ladder rung' split was useless, because the logger records only about one rung per player.
- Expected effect: computed +3 to +4.5 pp per threes leg in 20 games; my guess if real: +1-2 pp.
- Sources: research/web_scout/scout247_nba_prop_tails.py, .out.txt. Verified: scout-computed, 6 settle days, not preregistered. Priority: medium.



## scout-2026-12-09-248 — Kalshi CBB spread YES legs at 90-99% never missed: 90 for 90 near tip vs mid 94.9 (exploratory)
- Data: forward tracker, last CBB spread snapshot <=6h before tip, settled Dec 4-9. Script: research/web_scout/scout248_cbb_spread_yes.py.
- YES legs ('team wins by more than X') at mid 0.90-0.99: n=90 over 46 games, hit 100.0% vs mid 94.9 (hit-mid +5.1 pp, cl se 0.9; hit-ask +4.0). Held for X<5 (n=32, +4.0) and X>=5 (n=58, +5.8), and for narrow (<3c) and wide books. If priced right we'd expect about 4.6 misses (computed from the mids); we saw 0.
- NO legs in the same band are on price: n=787, 236 games, hit-mid -0.3 (se 1.0). #234 pooled both sides, so this split is new.
- Mid 0.80-0.90 YES: +2.0 (n=51, se 5.1), but 'width <3c' -2.8: too noisy to use.
- Our cal_p sits below the mid on these legs (90.4 vs 94.9), so cal_p-rated floors undersell the safest CBB legs. This lines up with #246 (rate near-tip legs by mid).
- Rule (shadow): CBB spread YES legs with near-tip mid >=0.90 get p = mid + 0.03 (cap 0.99) and count as the top floor-cell legs. Not live.
- Test: preregister; holdout after Dec 9; need >=300 such legs over >=120 games; keep if hit-mid >= +2 pp with cl se < 1; kill if hit <= mid at 120 games.
- Expected effect: computed +5.1 pp in 46 games (0 misses, small sample). My guess if real: +1.5-3 pp per leg; more value at 85% floors.
- Verified: scout-computed, 6 settle days, not preregistered. Priority: medium-high.



## scout-2026-12-09-249 — Kalshi underprices high-minute NBA players' overs near tip: 34+ projected-minute YES legs at 80-99% hit +6.8 pp over mid (exploratory)
- Data: forward tracker NBA props, last snapshot <=6h before tip, mid 0.80-0.99, settled Dec 4-9. Minutes come from the logger's proj_min. Script: research/web_scout/scout249_projmin.py.
- YES legs by proj_min: <24 +2.2 (n=68, cl se 3.3); 24-30 -3.5 (n=150, se 3.5); 30-34 +2.5 (n=183, se 2.6); 34+ +6.8 (n=107, 16 games, se 3.6; hit-ask +6.0).
- The 34+ YES result held in both periods (Dec 4-5 +8.8, n=33; Dec 6-9 +5.9, n=74) and in every market: assists +4.8, points +9.7, rebounds +5.8.
- Same direction on the other side: NO on 34+ points legs -11.0 (n=33, se 7.9). Threes NO on 34+ is +7.1, but that's #247's threes effect.
- cal_p tracks mid (87.9 vs 87.6), so the model doesn't capture this. The pattern isn't smooth (24-30 is negative), so treat it as weak.
- Already checked: the logger's injury tag can't be used (only 32 of about 1,636 near-tip legs carry a tag).
- Rule (shadow): YES prop legs on players with proj_min >= 34 get p = mid + 0.03 (my guess at a cautious haircut of the +6.8) for floor rating. No live change.
- Test: preregister; holdout after Dec 9; need >=300 such legs over >=60 games; keep if hit-mid >= +2 pp with cl se < 1.5; kill if <= 0 at 60 games.
- Expected effect: computed +6.8 pp (16 games). My guess if real: +1-3 pp per leg. Priority: medium. Verified: scout-computed, not preregistered.



## scout-2026-12-09-250 — Historical check of #248: big-favorite CBB margins are right-skewed. Dog cushions in |spread|>=15 games hit 1.3-3 pp below Normal; the favorite's bad tail is about Normal (exploratory)
- Data: data/cbb/closing_lines.parquet (median close) + games.parquet, 18,579 final games, seasons 2024-2027. Train <=2025, holdout 2026+. Normal sd 11.18 is the train pooled value. Script: research/web_scout/scout250_cbb_fav_tail.py.
- Favorite side, P(fav_res > -c) for c=14/18/22, which is the 90-97% "favorite wins by more than spread-c" leg (#248's type):
  - |S|>=15: train +1.4/+0.7/+0.2 pp vs Normal; holdout -1.2/-1.5/-0.3.
  - |S| 8-15: train +0.5/+0.8/+0.2; holdout +1.0/+0.4/-0.1.
  - In short, there's no steady thin tail. The fundamentals don't explain #248's +5 pp, so if #248 is real it's a Kalshi pricing quirk, not a margin effect.
- Dog side, P(fav_res < c), "dog stays within spread+c":
  - |S|>=15: train -2.7/-3.0/-2.5 pp vs Normal (n=1,462); holdout -2.9/-1.7/-1.3 (n=1,380).
  - Skew is +0.28 / +0.14; big favorites blow teams out more than a symmetric Normal allows.
  - |S|<8: dog side runs +0.2 to +1.3 (matches #225).
- Overlap: #230 found sd about 12 in big-spread games. What's new here is that the extra width sits almost all on the blowout side, so a wider symmetric sd would wrongly cut favorite legs too.
- Rule (shadow): for CBB |S|>=15, rate NO legs on Kalshi spread ladders (dog within S+c) at Normal p - 2 pp. Keep favorite-side legs at Normal sd 11.2, not a wider sd. Treat #248's YES edge as market-only: use mid, don't add a model bump.
- Test: on the 2026-27 holdout and Kalshi settlements after Dec 9, keep if skewed (two-piece) Normal beats symmetric sd-12 log loss on both sides for |S|>=15; kill if the dog-side gap is under 1 pp at 500 more games.
- Expected effect: computed -1.3 to -3.0 pp dog side. My guess: about 1-2 pp better rating of big-game dog cushions. Priority: medium. Verified: scout-computed, multi-season, not preregistered.



## scout-2026-12-09-251 — Real-ticket audit: legs reused across many of our Kalshi tickets missed the most; sub-0.80 legs on 4+ tickets hit about 6 pp under ask, legs on 8+ tickets 12 pp under (exploratory)
- Data: graded legs in data/real_kalshi_combos.jsonl (6,890 ticket-legs on 247 tickets; 4,173 unique legs). Read-only. Script: research/web_scout/scout251_real_legs.py, .out.txt.
- Unique legs by ask, game-clustered se: 0.70-0.75 -0.8 pp (n=262); 0.75-0.80 -1.9 (n=466, se 2.0); 0.80-0.85 -1.9 (n=679, se 1.7); 0.85-0.90 +0.9 (n=952, se 1.0); 0.90-0.95 +0.7 (n=1,004, se 0.8). Weighted by ticket, the 0.70-0.80 band is -4.5 pp: the weak legs were the ones we reused.
- By reuse (number of our tickets the leg was on):
  - 1 ticket: -0.1 (n=2,678).
  - 2-3 tickets: +0.6 (n=1,189).
  - 4-7 tickets: +1.2 overall, but ask<0.80 is -5.6 (n=53, se 6.5) while ask>=0.80 is +2.8 (n=233).
  - 8+ tickets: hit 65.0% vs ask 77.4 (-12.4 pp, n=20, only 11 games, se 14.7), even though p_cal said 80.4.
- Reading (my guess): the builder keeps picking the legs where p_cal beats the ask the most (winner's curse; see #240/#245). When those are sub-0.80 legs, one miss sinks many tickets at once.
- Rule (shadow): per slate, cap any leg with ask <0.80 at 3 tickets. A leg can go on 4+ tickets only if its ask is >=0.85. Log reuse counts in the grid status table.
- Test: track reuse on settled tickets after Dec 9; keep the cap if sub-0.80 legs on 4+ tickets stay <= -2 pp vs ask with >=150 such legs; kill if they hit >= ask.
- Expected effect: computed above, small n. My guess: fewer correlated wipeouts across the 20-ticket grid; per-leg change about 0 for 1-3 ticket legs.
- Verified: scout-computed from real fills, not preregistered. Priority: medium.



## scout-2026-12-09-252 — Real tickets confirm two leaks: CBB total YES (over) legs and NFL anytime-TD NO legs both hit well under the ask we paid (exploratory)
- Data: unique graded legs on our real Kalshi tickets (data/real_kalshi_combos.jsonl, first-seen ask, game-clustered se). Script: research/web_scout/scout252_real_series.py, .out.txt.
- KXNCAAMBTOTAL YES, real-money replication of #241 (low-line overs overpriced):
  - ask 0.70-0.80: hit 68.3% vs 75.1 (-6.8, n=60, se 6.5).
  - ask 0.80-0.90: 72.7 vs 84.8 (-12.1, n=66, se 6.7).
  - ask 0.90+: 85.1 vs 92.7 (-7.7, n=87, 64 games, se 4.5).
  - The NO side we bought (n=17) went 17 for 17 at an average ask of 87.1.
  - #241's shadow tilt hasn't reached tickets yet; we still mostly buy the over side.
- KXNFLTD NO (player doesn't score), all market-priced with no model row:
  - ask 0.75-0.85: 72.3% vs 79.9 (-7.6, n=65, 20 games, se 4.8).
  - 0.85-0.90: 80.0 vs 86.4 (-6.4, n=35).
  - 0.90+: 88.2 vs 92.3 (n=17).
  - Only two Sundays (Nov 15, Nov 29), so slate-level luck can't be ruled out.
- Other big series at ask >=0.75 are near price: NHL points NO +2.3 (n=612), NBA reb YES +2.4 (n=402), NBA 3PT NO +1.9 (fits #247). NBA reb NO -5.0 (n=111, se 3.6) is worth watching.
- Rule (shadow): (1) on tickets, use CBB total legs only on the under side (NO on 'over X') until #241's holdout says otherwise; (2) keep NFL anytime-TD NO legs off floor tickets unless a TD model rates them (market price alone has run about 7 pp rich).
- Test: settled tickets after Dec 9 plus forward-tracker NFL TD legs; kill (1) if real CBB YES legs hit >= ask over 100 more legs; kill (2) if TD NO legs hit >= ask over 6 more NFL Sundays.
- Expected effect: computed -7 to -12 pp per affected leg on real fills. My guess if real: removing them adds about 1-2 pp to joint hit on tickets that carried one.
- Verified: scout-computed from real fills, not preregistered. Priority: high for (1), which replicates #241; medium for (2).



## scout-2026-12-09-253 — Kalshi NBA rebounds ladders sit too low: NO (under) legs at 80-99% hit 2-3 pp under mid and YES legs about 2 pp over, in near-tip and 12-36h snapshots and on real tickets at ask <0.85 (exploratory)
- Data: forward tracker NBA props, settled Dec 4-9, plus unique real-ticket legs. Script: research/web_scout/scout253_nba_reb_no.py, .out.txt.
- Tracker near tip (<=6h), mid 0.80-0.99:
  - Rebounds NO -2.6 pp (n=267, 20 games, cl se 2.2; hit-ask -3.6); rebounds YES +1.8 (n=180).
  - By rung: X=6 -2.7 (n=89), X=8 -2.4 (n=113).
  - Points and assists NO are on price (+1.2, +0.3).
- Tracker 12-36h out: rebounds NO -2.4 (n=182, se 2.3; hit-ask -5.3) and YES +1.9.
- Real tickets, KXNBAREB NO:
  - ask 0.70-0.85: hit 56.0% vs ask 79.9 (n=25, 18 games, 7 slates).
  - ask 0.85-0.92: +0.9 (n=56). ask 0.92+: -0.3 (n=33).
- Caveat: most of the tracker gap is Dec 4-5 (-7.7, 5 games); Dec 6-9 is -0.7 (n=194). Treat it as weak. Also, cal_p sits above mid on these legs (89.3 vs 88.8 near tip; 90.9 vs 88.7 early), so the model leans the wrong way.
- Reading: rebound counts are priced a little too low on Kalshi (unders rich, overs cheap). Mechanism not tested.
- Rule (shadow): NBA rebounds NO legs: p = mid - 0.02 (cap at cal_p), and no rebounds NO leg with ask <0.85 on floor tickets. Rebounds YES unchanged (consistent with #249's high-minute YES lean).
- Test: settlements after Dec 9; keep if rebounds NO hit-mid <= -1.5 pp over >=400 legs and >=60 games; kill if >= 0.
- Expected effect: computed -2.4 to -2.6 pp (tracker). My guess if real: about -1.5 pp per rebounds NO leg. Priority: medium-low.


## scout-2026-12-09-254 — Market-offset residual model (decorrelated objective, Hubáček & Šír 2020) ranks ≥75% Kalshi legs out-of-time: top residual quartile hit-ask +2.5 pp (n=532, se 1.3) vs bottom -2.1 (n=526, se 2.0); overall log loss no better than mid
- Source: Hubáček & Šír, "Beating the market with a bad predictive model", arXiv 2010.12508 (https://arxiv.org/abs/2010.12508). Idea: train the model to be decorrelated from the market (use market price as offset), then bet the market maker's small biases as a taker.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout254_decorrelated_residual.py. Forward tracker, last quote ≤3h before tip, 6,775 settled legs. Logistic with logit(mid) as offset and only market/structure features (side, width ≥2.5c, sport, fav side, market type; no cal_p). Fit Dec 4-6 (4,122), test Dec 7-9 (2,653, 93 games).
- Test log loss: mid 0.4147, mid_adj (#238) 0.4138, residual model 0.4140 (diff vs mid -0.0008, game-boot 90% CI -0.0029 to +0.0014), so no overall gain.
- Ranking inside mid ≥0.75 on test: top residual quartile hit 89.5 vs ask 86.9 (+2.5 pp, clustered se 1.3, 64 games); bottom quartile hit 84.2 vs ask 86.3 (-2.1, se 2.0). Gap 4.6 pp, about 1.9 se.
- Largest train weights: fav side -0.47 (longshot sides cheap), yes×fav -0.21, rebounds -0.17, threes +0.14, wide +0.18. These echo #238/#241/#247/#253 and are learned jointly instead of as separate flags.
- Claim: for the ≥80% leg rule, rank candidate legs by a market-offset residual score (market-only features) and drop the bottom quartile; prefer the top quartile.
- Rule (shadow only): refit weekly on trailing settled near-tip legs with logit(mid) offset and ridge; among legs with mid ≥0.75, flag bottom-quartile residual as avoid, top quartile as prefer.
- Data: forward_tracker log/results (have). Measure: refit on rolling window, score next 7 settle days, top-minus-bottom hit-ask with game-clustered se; also on real_kalshi_combos legs. Kill if top-minus-bottom < +1.5 pp over the next 150 games or sign flips.
- Expected effect (guess): +1 to +2 pp hit-ask on kept legs by removing the bottom quartile; overall calibration unchanged.
- Priority: medium. Verified: paper abstract read; numbers scout-computed; single 3-day test split, not preregistered.


## scout-2026-12-09-255 — Kalshi price-level clustering (exploratory): round asks (x.x0/x.x5) are on price (-0.4 pp, n=1,135); asks one cent above a round level hit +1.2 pp over ask (n=1,268, se 0.9), positive in both halves (+1.0 / +1.5), while other cents run -0.9 to -1.1
- Idea: makers often anchor quotes at round prices. If the ask sits one cent above a round number, the fair price may be closer to the round level below, so that leg is cheap. Not in the repo: an earlier round-number entry was about player stat milestones, not price levels.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout255_round_ask.py. Forward tracker, last quote ≤3h before tip, ask 0.70-0.97, 6,023 settled legs.
- hit-ask (game-clustered se): round cent (0/5) -0.4 (1.0), n=1,135; one cent below round (4/9) -0.9 (1.0), n=1,100; one cent above round (1/6) +1.2 (0.9), n=1,268; other (2/3/7/8) -1.1 (0.8), n=2,520.
- Out-of-time: one cent above was +1.0 (se 1.2) through Dec 6 and +1.5 (se 1.5) after. The round-ask group alone shows no effect. By sport, round vs non-round is null or noisy (NHL n=141).
- Claim: among ≥70% near-tip legs, prefer legs whose ask ends in 1 or 6 cents (about +2 pp hit-ask over the rest). Treat round asks as fair.
- Rule (shadow only): tag legs with cent%5==1; track hit-ask against untagged legs at the same ask band.
- Measure: next 150 settled games, top vs rest with game-clustered se, also on real_kalshi_combos legs (first-seen ask). Kill if the gap is < +1 pp or the sign flips.
- Expected effect (guess): +1 to +2 pp on the tagged legs. Could be noise: about 1.5 se gap, many cuts tried (4 groups).
- Priority: low-medium. Verified: scout-computed; not preregistered.


## scout-2026-12-09-256 — Kalshi CBB ladder neighbor check (exploratory, mostly null): near-tip rungs priced 0.5-2c above the logit interpolation of their two neighbor rungs hit +1.9 pp over mid (n=368, se 1.5; halves +1.4/+2.9); in-line rungs -0.3 (n=863); mild-cheap +0.3 (n=612). Local ladder bumps look informative, not noise to fade
- Idea: if a rung's mid sits off the smooth curve through its neighbor rungs, either it's a stale/noisy quote (fade it) or the bump carries information (follow it). Repo check: no prior entry on neighbor-rung residuals for Kalshi ladders (earlier monotonicity notes were about model margin rungs and book line disagreement, #189).
- Diagnostic (scout-computed, exploratory): research/web_scout/scout256_ladder_neighbor.py. Forward tracker, each rung's last quote ≤3h before tip, ladders keyed by game/market/player-or-team/side, interior rungs only, residual = mid − logit-linear interpolation from the two neighbor thresholds. Evaluated rungs mid 0.70-0.97: 1,910 (settled Dec 4-9), almost all CBB spreads/totals (NBA props have ~1 rung per player in the tracker, NHL none).
- hit-mid (game-clustered se): rich ≥+2c +n/a (n=29, too few); mild rich +0.5..+2c +1.9 (1.5), n=368; in line −0.3 (1.5), n=863; mild cheap −2..−0.5c +0.3 (1.4), n=612; cheap ≤−2c +4.7 (4.3), n=38.
- Out-of-time: mild rich +1.4 (se 1.8) through Dec 6, +2.9 (se 2.4) after. hit-ask for mild rich +0.6 overall, so not a clear buy at the ask.
- Claim: Kalshi CBB ladders are coherent near tip; the neighbor residual is not a fade signal. If anything rungs priced slightly above their neighbors are under-, not over-, priced.
- Rule (shadow only): tag ≥70% near-tip CBB ladder rungs with neighbor residual ≥+0.5c; never penalize a leg for sitting above its neighbors.
- Measure: next 150 settled CBB games, tagged vs untagged hit-mid and hit-ask with game-clustered se; kill if gap < +1 pp or sign flips. Extend to NBA props only if the tracker starts logging full ladders.
- Expected effect (guess): 0 to +2 pp hit-mid on tagged rungs; likely too small to clear the ask. Main value: rules out a "fade the bump" filter.
- Priority: low. Verified: scout-computed; not preregistered; ~1.3 se.

## scout-2026-12-09-258 — First test of SCH-P07 (Fodor et al. ML-vs-spread) on CBB book closes: holding spread and spread juice fixed, a home ML richer than usual predicts the home margin residual, slope +2.1 pts/logit train (2024-25, n=10,488) and +3.1 holdout (2026-27 seasons, n=6,462); favorites whose ML is richest (top 20%) covered spread-8 in 78.7% vs 73.7-73.9% for the rest in holdout (77.7 vs 75.7-75.9 train)
- Idea: SCH-P07 (logged Nov 28, never tested) says the moneyline is the finer signal: at the same spread, the side the ML prices richer should beat the spread (Fodor et al. 2012, NFL; papers_library). Run 257 tried it on Kalshi near-tip CBB ML vs spread ladders, but only 59 games had both (tracker logs few ML rows), so it was inconclusive (research/web_scout/scout257_ml_vs_spread.py, not logged as a finding).
- Diagnostic (scout-computed, exploratory): research/web_scout/scout258_cbb_ml_vs_spread.py. data/cbb/closing_lines.parquet (one close per game, top priority; mostly ESPN BET/DraftKings) joined to data/cbb/games.parquet finals, |spread|≤20, 16,950 games. e = logit(no-vig home ML p) − fit on train of spread, spread², spread³ and logit(no-vig spread juice). e sd 0.10 logit.
- Home margin residual vs spread by e quintile (train cuts): train −0.14, −0.32, −0.10, +0.29, +0.38 (se ~0.24 each); holdout −0.97, −0.88, −0.05, +0.47, −0.03 (se ~0.30). Slope +2.08 train, +3.14 holdout pts per logit unit (scout's back-of-envelope se ~1.1 and ~1.4).
- Alt-cushion view: favorite covers spread−8 (favorite residual > −8): top-20% ML richness toward the favorite 77.7% train / 78.7% holdout (n=2,101 / 1,282); bottom 20% 75.9 / 73.9; middle 75.7 / 73.7. Dog +8 holds shows no clear pattern (77.1-79.4%).
- Note: the holdout spans 2025-26 and 2026-27 (season labels 2026+), not just 2026-27. The effect is in the means only; cover rate at the exact spread is flat (quintile 5 was 48.8% / 47.9%).
- Claim: when the book ML on the favorite is rich relative to its spread, the favorite's margin runs about 0.4-0.7 pts better than the spread implies, which lifts favorite alt-spread cushion legs (fav −8 and similar) by about 2-5 pp.
- Rule (shadow): from the book close, compute e_fav = e × sign(favorite). Add +0.4 pts to the margin mean (guess, from the holdout top-vs-middle gap) for top-20% e_fav games before pricing Kalshi favorite spread rungs. Never use it on dog cushions.
- Measure: refit e on 2024-25, score 2026-27 games from now on; compare favorite rung hit-mid for top-20% e_fav vs rest on Kalshi near-tip CBB spread legs (forward tracker). Kill if the gap is < +1.5 pp over 150 games or the holdout slope goes ≤ 0.
- Expected effect (guess): +1 to +3 pp hit-mid on favorite cushion legs in the top-20% group; nothing at the main line.
- Priority: medium. Verified: Fodor et al. claim is from SCH-P07/papers_library (paper not re-read this run); numbers scout-computed; not preregistered.

## scout-2026-12-09-259 — CBB totals: when 4+ books close on the same total (range <=0.5), the total residual sd is about 15.2-15.5 vs 16.5-16.8 when books spread 1+ pts (2024 season, 5,401 games), lower in every total tercile and both season halves; over/under juice at the close is a null (mean resid within ~0.4 pts across juice bins)
- Idea: the same game total posted by all books means the information is settled; when books disagree, the true total is less certain, so the outcome spread should be wider. That matters for CBB total ladder cushion legs (our weakest series per #241/#252). Not in the repo: #231 checked conference/spread structure, #226 total-scaled margin sigma, #189 book disagreement for player props only.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout259_cbb_total_juice_dispersion.py. data/cbb/closing_all_books.parquet (explicit_close only), games with ≥4 books: 5,401, all 2024 season (no multi-book closes for later seasons in the file). Residual = final total − median book total.
- Total residual sd by book agreement: agree ≤0.5 pts 15.37 (n=588); range 1-1.5 16.56 (n=2,441); range ≥2 16.62 (n=2,372). Within total terciles: low 15.16 vs 15.79/15.95; mid 14.99 vs 16.90/16.83; high 16.19 vs 17.06/17.05. Season halves: Nov-Dec 15.51 vs 16.52/16.77; Jan-Apr 15.30 vs 16.59/16.50.
- Cushion view: under total+12 held 75.4% (Nov-Dec) and 80.9% (Jan-Apr) when books agreed vs 73.5-76.9% otherwise; over total−12 held 82.1% / 78.9% vs 77.6-79.2%.
- Side test (null): no-vig over probability at the close barely moves (sd 0.008). Mean total residual by juice bin: train +0.66 (under juiced) / +0.79 / +0.93 (over juiced); holdout 2026+ +0.52 / −0.74 / +0.51 / +0.96 / +0.73. Not a usable signal.
- Claim: CBB total sigma should shrink ~7% when books agree on the total and stay as-is otherwise; ≥80% total cushion legs in agree games are under-priced by our Normal(sigma fixed) model, and those in disagree games are over-priced.
- Rule (shadow): sigma_total × 0.93 when ≥4 books' totals span ≤0.5 pts; × 1.0 otherwise (guess, from 15.4/16.6).
- Data needed: multi-book closes for 2025-26/2026-27 (not in the parquet: only 2024 has ≥4 books). Needs our own multi-book capture or a free odds source before it can be held out. Kalshi CBB total legs from the forward tracker for the outcome check.
- Measure: once multi-book totals are on hand, check 2025-26 for the same sd gap, then 2026-27 forward on Kalshi near-tip total legs: hit-mid for agree vs disagree games. Kill if the sd gap is < 0.5 pts in 2025-26 or the leg gap is < +1.5 pp over 150 games.
- Expected effect (guess): +1 to +3 pp hit rate on total cushion legs in agree games relative to the rest.
- Priority: medium-low (data gap). Verified: scout-computed; one season; not preregistered.

## scout-2026-12-09-260 — CBB overtime risk is already priced into closing totals (exploratory null): pick'em games (|spread|<=2.5) go to OT 7.7-8.0% vs 1.6-2.4% at 15+, yet total+10 under cushions hold about as often as in wider games (gap +0.6 pp train, +1.6 holdout, wrong sign for the idea); no spread-based sigma or OT bump needed for total ladders
- Idea: close games go to overtime more, and OT adds about 20 points to the total (OT games' mean total residual +19.8 vs −0.5 otherwise, all seasons). If the total ignores that, under cushions in pick'em games should miss more. Repo check: no prior CBB OT/total entry (#231 covered conference/spread structure of total residual sd; #106 NHL OT home edge).
- Diagnostic (scout-computed, exploratory): research/web_scout/scout260_cbb_ot_total_tail.py. data/cbb/closing_lines.parquet + games.parquet finals, 18,572 games; train seasons ≤2025 (n=11,204), holdout 2026+ (n=7,368).
- OT rate by |spread| 0-2.5 / 3-5.5 / 6-9.5 / 10-14.5 / 15+: train 8.0 / 6.8 / 6.2 / 3.8 / 1.6%; holdout 7.7 / 6.8 / 7.0 / 2.4 / 2.0%.
- Under total+10 holds: train 72.8 / 74.1 / 72.7 / 71.7 / 72.1%; holdout 74.9 / 72.1 / 72.1 / 74.8 / 73.3%. Over total−10 holds: train 75.2 / 74.2 / 74.9 / 76.6 / 74.7; holdout 71.7 / 73.6 / 72.5 / 70.5 / 73.9. No ordered pattern.
- Why: pick'em non-OT games run under (mean residual −0.66 train / −1.50 holdout, n=2,301 / 1,579), offsetting the OT tail. The close already nets the two out.
- Claim: no OT or spread-size adjustment to CBB total ladder pricing; treat a "close game = over/OT" story as noise when picking ≥80% total legs.
- Rule: none (null). Recheck only if Kalshi near-tip total legs in |spread|≤2.5 games show hit-mid below −2 pp over 150 games.
- Expected effect: about 0.
- Priority: low (null, closes the idea). Verified: scout-computed; not preregistered. Also tried and dropped this pass: Kalshi NHL player-points ladders near tip (825 legs, 48 games). NO legs sat on the mid (−0.5 pp), and cal_p ran about 2 pp high, already covered by #246's NHL stack weight. Recent arXiv betting/prediction-market papers were already logged or off-topic.

## scout-2026-12-09-261 — CBB weekend totals run a bit more over than weekday (exploratory): mean total residual vs close Sat/Sun +0.99 vs Mon-Fri +0.64 (train 2024-25), +0.72 vs +0.23 (holdout 2026+); under total+10 cushions held 1.4-1.5 pp less on weekends in both (72.0 vs 73.5; 72.5 vs 73.9). Tip-hour cuts are noisy (games before 3pm ET +1.34 / +0.72, 6-7:30pm +0.16 / +0.33)
- Idea: weekend and daytime college games draw more casual money, and casual bettors favor overs. If books shade only partly, weekend totals should finish over the close more often, and under cushions should run weaker. Repo check: #243 tested tip time on Kalshi legs (mostly null, 5 games of NBA); #210 slate size/weekday for props only; no historical CBB weekday or tip-hour total test.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout261_cbb_tip_time.py. data/cbb/closing_lines.parquet + games.parquet finals, 18,556 games, ET tip time from start_utc.
- Day type, total residual mean (se): train weekend +0.99 (0.24) n=4,794 vs weekday +0.64 (0.20) n=6,402; holdout weekend +0.72 (0.32) n=2,885 vs weekday +0.23 (0.25) n=4,475. Gap +0.35 / +0.49 (about 1.1-1.2 se each).
- Under total+10 holds: weekend 72.0 / 72.5% vs weekday 73.5 / 73.9%. Over total−10 holds: weekend 75.3 / 73.2 vs weekday 74.8 / 72.1.
- Tip hour ET (train / holdout total residual): <3pm +1.34 / +0.72; 3-6pm +1.02 / +0.37; 6-7:30pm +0.16 / +0.33; 7:30-9:30pm +0.82 / +0.13; 9:30pm+ +1.21 / +1.08. Not ordered enough to use.
- Home margin residual shows nothing by day type or tip hour.
- Claim: on Saturday/Sunday CBB slates, ≥80% under-side total legs (NO on "over X" ladders) are about 1-1.5 pp weaker than on weekdays, and weekend over-side legs are a bit stronger.
- Rule (shadow): weekend CBB total mean +0.4 pts (guess, from the two gaps) before pricing total rungs; nothing for tip hour.
- Measure: Kalshi near-tip CBB total legs from the forward tracker, weekend vs weekday hit-mid by side; also refit on 2024-25 and check 2026-27 games only. Kill if the weekend minus weekday gap in total residual is < +0.2 pts on 2026-27 or the under-leg gap is > −0.5 pp over 150 games.
- Expected effect (guess): +0.5 to +1.5 pp on weekend over-side legs; fewer weekend under legs admitted at ≥80%.
- Priority: low-medium (small, about 1 se per split, but both splits agree and it lines up with #241/#242's over lean). Verified: scout-computed; not preregistered.

## scout-2026-12-09-262 — First test of the logged CBB rematch/revenge ideas (#47, Pomeroy note) on 4,127 same-season second meetings, 2024-27 closes: game-1 ATS result does not carry into game 2 (slope -0.015 train, -0.026 holdout). Small consistent lean: game-2 favorites that lost game 1 beat the spread by +0.37/+0.39 pts more than favorites that won it (cover 53.2 vs 49.0% train, 50.4 vs 47.3% holdout)
- Idea: logged twice but never tested: (a) #47 (Sippl/Flack): favorites that lost the earlier meeting cover the rematch; (b) Pomeroy: head-to-head results are weak evidence. Market check: does the line overreact to the first meeting?
- Diagnostic (scout-computed, exploratory): research/web_scout/scout262_cbb_rematch.py. data/cbb/games.parquet finals + closing_lines.parquet, first two meetings of each pair within a season (median 29 days apart). Train seasons ≤2025 n=2,726; holdout 2026+ n=1,401.
- Carryover: slope of game-2 ATS residual on game-1 ATS residual −0.015 (se ~0.019) train, −0.026 (se ~0.027) holdout. Lines move +0.10 / +0.11 pts per point of game-1 residual. Team that beat the number by 10+ in game 1: game-2 residual −0.64 (se 0.52) / −1.08 (se 0.73), covers 47.4 / 45.4%. Totals: slope +0.007 / −0.065. Pomeroy's point holds: H2H is near-noise, and the market's small adjustment is about right or slightly too much.
- Revenge favorite: game-2 favorite that lost game 1, residual +0.26 (se 0.37) train / −0.35 (0.52) holdout vs favorite that won game 1 −0.11 (0.26) / −0.74 (0.37). Gap +0.37 / +0.39, about 0.7 se each; covers 53.2 vs 49.0% and 50.4 vs 47.3%.
- Claim: don't use the prior meeting for CBB margins or totals; if anything, favor the revenge favorite's spread rungs slightly and fade a team coming off a 10+ point cover against the same opponent.
- Rule (shadow): +0.4 pts to the game-2 favorite's margin mean when it lost game 1 (guess, from the two gaps). No term for game-1 margin or total.
- Measure: refit on 2024-25, score 2026-27 rematches only (conference play starts in January, so most of the sample arrives Jan-Mar), plus Kalshi near-tip favorite spread legs in those games. Kill if the gap is < +0.2 pts after 300 rematches or the sign flips.
- Expected effect (guess): +1 to +2 pp hit on revenge-favorite spread cushion legs; nothing elsewhere.
- Priority: low (mostly a null; the revenge lean is under 1 se per split). Verified: scout-computed; source claims as logged in #47/Pomeroy, not re-read; not preregistered.

## scout-2026-12-09-263 — CBB exam/holiday layoffs do not make games run under (exploratory null, timely for mid-December): when both teams come off 7+ days, total residual vs close is +1.87 train (n=492) / +0.02 holdout (n=264), no under in either; December-only +2.37 / -0.11. Team off 7+ days vs opponent on <=4 days: ATS -0.33 / -0.37 pts (under 1 se each), cover 48.4 / 49.9%
- Idea: practitioner claim already logged (CBB exam-break note in hypotheses.jsonl; #148 tested only home cover in the holiday window, #227): teams back from an exam layoff of a week or more start slowly, shooting is hit first, so totals should run under and rested teams should cover. The source gave no numbers.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout263_cbb_layoff.py. data/cbb/games.parquet finals + closing_lines.parquet; days since each team's previous game that season (first games excluded), 17,987 games. Train seasons ≤2025 n=10,914; holdout 2026+ n=7,073.
- Total residual (se) / under total+10 holds: both rest ≤4 days +0.69 (0.21) / 72.8% train, +0.44 (0.27) / 73.3% holdout; one team 7+ off +0.79 / 74.7%, −0.09 / 74.4%; both 7+ off +1.87 (0.75) / 68.9%, +0.02 (1.02) / 75.8%; both 7+ off in December +2.37 (0.94) / 67.6%, −0.11 (1.29) / 75.8%.
- ATS, layoff team (7+ days) vs opponent on ≤4 days: −0.33 (se 0.35) n=1,013 train, −0.37 (0.47) n=583 holdout.
- Claim: no layoff under. Don't favor under-side CBB total legs in post-exam games. The train-season over lean after mutual layoffs did not hold out, so do not fade unders there either.
- Rule: none for totals. Optional shadow: −0.3 pts to a team off 7+ days facing a team on ≤4 days (guess; both splits agree but each is under 1 se).
- Measure: this month's exam break (mid-late December 2026) gives fresh 2026-27 games. Recheck layoff-team ATS and both-7+ total residual on those plus Kalshi near-tip legs. Kill the ATS shadow if the gap is > −0.1 pts after 300 layoff games.
- Expected effect (guess): about 0 on totals; up to +1 pp on spread rungs against the layoff team.
- Priority: low (null; closes a practitioner claim before the December break). Verified: scout-computed; not preregistered.

## scout-2026-12-09-264 — NBA referee crews (exploratory): individual officials' FTA tendency barely persists season to season (corr +0.12, +0.07; n=63/60 officials), but a crew score built from the prior season ranks next-season game scoring: high- vs low-FTA crew tercile net game points +0.67 vs -0.11 (2024) and +1.58 vs -1.27 (2025), vs team-season baselines; not yet checked against closing totals
- Idea: FACTORS_NBA.md lists referee crews as a candidate with "no quantified evidence found for a portable crew-level foul effect". Repo has officials.pkl (3,704 games) but no scout test. Tested here: does a crew's prior-season foul tendency carry into the next season's free throws and points?
- Diagnostic (scout-computed, exploratory): research/web_scout/scout264_nba_ref_persist.py. data/nba_factors/officials.pkl joined to team_games.pkl, seasons 2023-2025 (3,678 games). Net FTA and net points = game value minus the average of the two teams' season means (team-season baseline, not the market).
- Individual persistence (officials with 25+ games both seasons): net FTA corr +0.12 (slope +0.13), then +0.07 (+0.06). Net points corr −0.04, then −0.13. Spread across officials: FTA sd 1.8-1.9, points sd 2.7-2.9.
- Crew score = mean prior-season net FTA of the game's rated officials (≥2). Next-season terciles, net FTA / net points (se): 2024 low −0.44 (0.51) / −0.11 (0.89), mid +0.12 / −0.37, high +0.24 (0.49) / +0.67 (0.91); 2025 low −0.27 (0.54) / −1.27 (0.97), mid −0.02 / −0.11, high +0.33 (0.55) / +1.58 (0.88). High minus low points +0.8 then +2.9 (scout's rough se ~1.3 each). Slope of game net points on crew score +0.54, then +0.59.
- Claim: a crew's prior-season FTA tendency adds roughly +1 to +3 points to game totals between high- and low-FTA crew terciles, more than the individual-official numbers suggest (pooling three officials cuts noise).
- Caveat: baseline is team means, not closing totals. Covers-style referee stats are public, so the market may already price this. That is the first check.
- Rule (shadow): crew score from the official assignments (published day of game); high-tercile crews +1 pt to the game total mean, low-tercile −1 (guess) for NBA total and player points legs.
- Data needed: NBA closing totals for 2024-2026 games (not in nba_factors; possibly odds_hist.db, read a copy only, or quotes pkl), and 2026-27 official assignments (not on disk; nba.com referee assignments page each morning).
- Measure: crew-tercile residual vs closing total on 2024-26, then 2026-27 forward. Kill if the high-minus-low gap vs the close is < +1 pt or the sign flips.
- Expected effect (guess): 0 to +2 pts vs the close if not priced; about +1 pp on total cushion legs.
- Priority: medium-low. Verified: scout-computed; team-baseline only; not preregistered.

## scout-2026-12-09-265 — CBB total sigma should NOT scale with the close total (exploratory null): residual sd rose with total in 2024-25 (15.3 lowest to 17.4 highest quintile) but was flat in 2026+ (16.4-17.4, unordered); a train-fit sd = 5.26 + 0.0743*total gains 0.0002-0.0007 log loss on train cushion events and loses 0.0002-0.0007 on holdout under cushions
- Idea: higher-scoring games should have noisier totals, so a total-ladder model with one sigma would overprice cushions in high-total games and underprice them in low-total games. #226 tested this for margins (null); #259's 2024 terciles hinted at it for totals. No repo test on totals across seasons.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout265_cbb_total_sigma.py. data/cbb/closing_lines.parquet + games.parquet finals; train seasons ≤2025 n=11,206, holdout 2026+ n=7,400.
- Residual sd by close-total quintile: train 15.31 / 16.07 / 16.58 / 16.54 / 17.43; holdout 16.98 / 16.79 / 16.81 / 16.38 / 17.37.
- Cushion log loss, scaled minus constant sigma (16.34), for under total+c / over total−c at c = 8, 10, 12, 15: train −0.0002 to −0.0007 (all better); holdout unders +0.0002 to +0.0007 (worse), overs −0.0001 to −0.0003.
- Low vs high total thirds, under total+12 hit: holdout 75.9% (low) vs 77.4% (high). The scaled model says 76.4 vs 74.4, so it gets the direction wrong on unders.
- Side note: holdout over total−12 hit 76.7% vs 78.3% from the constant model with the train mean residual (+0.79). The 2026+ total residual mean is smaller, so over-side cushion legs priced off the older over lean run about 1.5 pp rich.
- Claim: keep one sigma for CBB totals; don't scale by total level. Recheck the mean residual drift for over cushions instead.
- Rule: none (null). Shadow check: over-side CBB total cushions with a train-era mean of +0.8 pts may be ~1.5 pp too high; re-center on the trailing-season mean.
- Measure: 2026-27 games only, scaled vs constant sigma on cushion log loss; kill the scaling idea for good if it doesn't win by 0.001 over 1,500 games.
- Expected effect: about 0 for scaling; maybe +1 pp on over-cushion calibration from re-centering (guess).
- Priority: low (null). Verified: scout-computed; not preregistered. Also tried and dropped this pass: Kalshi NBA prop legs on Day-To-Day/Questionable players (only 20-24 near-tip legs on 4 players, too few). NBA closing totals for following up #264 are not on disk outside the live DBs.

## scout-2026-12-09-266 — CBB recent form vs the close is fully priced (exploratory null): a team's last-5-game residual vs the closing total or spread does not predict its next game. Total-resid slope on combined 5-game over-form +0.021 (se 0.016) train, -0.025 (se 0.021) holdout; ATS slope -0.003 / -0.006. Top over-form quintile (+16.4 pts/game over recent closes) next resid +0.83 train / +0.08 holdout, no better than middle quintiles; no hot-streak bump for >=80% legs
- Idea: if closing lines under-adjust to recent scoring or cover form, teams that have run over (or covered) the close in their last 5 games should keep doing it. Round 419 tested a CBB streak × close-game proxy; no scout test of residual-on-residual persistence vs the close for totals and ATS together.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout266_cbb_resid_form.py. data/cbb/games.parquet finals + closing_lines.parquet (priority-deduped close). Form = mean residual vs close over each team's previous 5 games in the same season (both teams need 5). n = 9,203 train (≤2025), 5,394 holdout (2026+).
- Totals: next-game total residual on (home form + away form): slope +0.0206 (se 0.0162) train, −0.0247 (se 0.0214) holdout. Quintiles low→high form, next resid: train +0.40 / +0.26 / +0.96 / +1.31 / +0.83; holdout +1.11 / −0.11 / +0.43 / +0.80 / +0.08. Under total+10 holds 70.8-74.5% train, 72.7-73.9% holdout, not ordered.
- ATS: next home ATS residual on (home ATS form − away ATS form): slope −0.0026 (se 0.0164) train, −0.0063 (se 0.0211) holdout. Quintile means −0.75 to +0.13, unordered.
- Claim: the CBB close already absorbs last-5 form; a hot/cold or over/under streak gives no extra edge on spread or total legs.
- Rule: none (null). Do not raise per-leg p for teams on cover or over streaks; treat streak-based tout angles as noise.
- Data needed: on disk (have).
- Measure: 2026-27 games only, same slopes; revive only if |slope| > 0.05 with se < 0.02 over 3,000+ games.
- Expected effect: about 0. Priority: low (null, guard). Verified: scout-computed; not preregistered.

## scout-2026-12-09-267 — CBB letdown/bounce-back after big upsets and conference openers are priced (exploratory null): next-game ATS after an outright upset win as a 10+ dog +0.70 (se 0.76, n=242) train vs -0.56 (se 0.85, n=159) holdout; after an upset loss as a 10+ fav +0.50 / +0.10; after a 15+ pt cover/miss +0.14/-0.36 train, -0.02/-0.04 holdout; conference openers home ATS +0.50 / -0.43, totals -0.24 / +2.22 (sign flips)
- Idea: classic tout angles (letdown after a big upset win, bounce-back after an upset loss, overreaction after a blowout cover/miss, conference-opener unders) have no scout test. Repo grep found no "letdown", "upset loss" or "conference opener" entries.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout267_cbb_upset_next.py. data/cbb/games.parquet finals + closing_lines.parquet (priority-deduped). Team-game view, next game in the same season, residual vs that game's close. Train ≤2025 (21,675 team-games), holdout 2026+ (14,044).
- Next-game ATS residual (se), train / holdout: after upset win as 10+ dog +0.70 (0.76) / −0.56 (0.85); after upset loss as 10+ fav +0.50 (0.72) / +0.10 (0.99); after covering by 15+ +0.14 (0.25) / −0.02 (0.31); after missing by 15+ −0.36 (0.25) / −0.04 (0.33). Baseline −0.01 both.
- Conference openers (first in-conference game for at least one team): home ATS +0.50 (0.57, n=398) / −0.43 (0.68, n=259); total resid −0.24 (0.84) / +2.22 (1.08) vs +0.81 / +0.48 in other conference games. Signs flip between periods.
- Claim: the CBB close prices these spots; none is stable across periods.
- Rule: none (null). No letdown, bounce-back, blowout-overreaction or conference-opener adjustment to per-leg p on CBB spread/total legs.
- Measure: 2026-27 only; revive any arm only if it beats 1.0 pt ATS with se < 0.5 (needs far more games than exist per season for the upset arms).
- Expected effect: about 0. Priority: low (null, guard). Verified: scout-computed; not preregistered.

## scout-2026-12-09-268 — Kalshi ladder size as an attention proxy (after Polymarket attention-vs-information, arXiv 2610.37669) does not flag mispriced >=75% near-tip legs (exploratory null): pooled within-market rung terciles hit-mid +0.3 / +0.8 / +0.8 pp (cl se 0.9-1.2; n=2,522 / 1,637 / 1,459), hit-ask -0.9 / -0.4 / -0.4; per-market tercile gaps unordered (CBB totals +1.8 / -2.6 / -0.2, CBB spreads -1.1 / +3.6 / +1.8)
- Source: arXiv 2610.37669, "Market Attention and Information Quality in On-Chain Prediction Markets: Evidence from Polymarket". Abstract: "68.2% of analysis-sample volume sits in well-calibrated markets (average 7-day error of 0.03, falling to 0.02 one day before resolution)", and "a narrower, identifiable cluster of 19 high-attention/low-information contracts captures 22.1% of analysis-sample volume". Not in the repo before this pass.
- Idea: on Kalshi, events with more listed rungs (more attention and liquidity) might be priced better or worse at the >=75% end. Our tracker logs no volume, so rung count per event is the proxy. #239 (quote-change count) is a related null.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout268_kalshi_rung_attention.py. research/forward_tracker/log.jsonl + results.jsonl; last snapshot <=3h before tip, mid >=0.75, settled yes/no; 5,654 legs. Rung count = distinct tickers seen per event. Cluster se by game.
- Pooled (within-market terciles) few / mid / many: hit-mid +0.3 (0.9) / +0.8 (1.0) / +0.8 (1.2) pp; hit-ask −0.9 / −0.4 / −0.4.
- By market: CBB totals +1.8 / −2.6 / −0.2; CBB spreads −1.1 / +3.6 / +1.8; NHL points +1.5 / −0.5 / +1.1; NBA rebounds +0.4 / +0.5 / −2.6; NBA points −0.3 / +2.2 / +4.1 (5-9 games per cell); NBA threes −0.5 / +7.2 / +4.1 (#247 already covers threes tails).
- Claim: ladder size carries no usable mispricing signal at the >=75% end; Kalshi near-tip prices look like an information market, as the paper found for Polymarket.
- Rule: none (null). Don't add rung count or ladder size to leg selection.
- Measure: forward legs only; revive only if a pooled tercile gap > 3 pp with cl se < 1.0.
- Expected effect: about 0. Priority: low (null, guard). Verified: abstract quoted from arXiv API; numbers scout-computed; not preregistered.

## scout-2026-12-09-269 — NBA late-game favorite tilt from referee L2M errors (Belasen, Belasen & Olbrecht 2025, J Sports Econ) does not show up in Q4 margins (exploratory null): with the stronger team (leave-one-out season margin; no closing lines on disk) and #228 reversion held fixed, games within 5 entering Q4 give the stronger team +0.02 pts (se 0.34, n=732) more than other games in 2023-24 and +0.30 (se 0.50, n=352) in 2025; strong-favorite (E 7+) close games +0.21 / +0.35, under 1 se
- Source: Belasen, Belasen & Olbrecht, "With the Game on the (Betting) Line: NBA Referee Performance in the Last Two Minutes", Journal of Sports Economics (2025), doi 10.1177/15270025251369447. Abstract (Crossref): "referees make 23% fewer incorrect calls for visiting team underdogs and 42% fewer incorrect calls for home team underdogs than their favored opponents." Not in the repo before this pass.
- Idea: if late-game officiating errors tilt toward one side by betting status, close NBA games should end with a Q4 margin shift that the pregame line doesn't price. That would matter for NBA spread/ML legs and close-game margin tails.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout269_nba_late_fav_tilt.py. data/nba_factors/team_games.pkl + pbp_team.pkl (margin_q3), 3,678 home rows 2023-2025. Strength E = leave-one-out season margin diff + mean home edge (proxy for the favorite; closing spreads not on disk). Q4 residual after Q4 ~ E + (M3 − 0.75E), fit on regulation games ≤2024, applied to all, including OT.
- Close (|Q3 margin| ≤5) minus not-close residual for the stronger team: +0.02 (se 0.34) fit period, +0.30 (se 0.50) 2025. Close games by E: <3 −0.35 / +0.16; 3-7 −0.01 / −0.15; 7+ +0.21 / +0.35.
- Caveat: the paper measures call errors, not points, and the favorite here is a strength proxy, not the line. The test can miss a small effect concentrated in the final 2 minutes.
- Claim: no detectable close-game favorite tilt in Q4 margins; don't add a late-game favorite bump to NBA margin models.
- Rule: none (null).
- Data needed for a real test: NBA closing spreads (not on disk outside live DBs) and last-2-minute scoring from play-by-play.
- Measure: if closes become available, close-game Q4 residual by line-favorite; revive if > +0.75 pts with se < 0.3.
- Expected effect: about 0. Priority: low (null). Verified: abstract read via Crossref API; numbers scout-computed; not preregistered.

## scout-2026-12-09-270 — The CBB over lean vs the close is gone in 2026-27 so far (exploratory): total residual -0.14 (se 0.41, n=1,684, Nov 1-Dec 10) vs +0.94 / +0.65 / +0.59 in full 2023-24..2025-26 and +0.67 pooled over the same first-40-days window (diff -0.82, se 0.47). Over-12 cushions hold 76.0% vs 78.0% from a +0.73-centred Normal(sd 16.5); under+12 holds 78.5% (vs 74.6-78.5 prior first 40 days). Centre CBB total legs at 0, not the multi-season over mean
- Idea: #242 found CBB games scored over the close in every phase of 2023-24 to 2025-26, and #265 noted the 2026+ mean was smaller. Nobody checked the current season on its own. Today's 2026-27 slates are what we bet.
- Paper check this pass: Moore & Francisco, "Impacts of the 2023 NCAA Football Rules Changes on Scoring and the Totals Market", J. Prediction Markets (2026), doi 10.5750/jpm.v19i2.2283. Abstract: lower scoring after the clock rule change "was not fully encompassed at the start of the season in the financial (betting) market". The same point (CFB 2023 clock rule) is already in research/quirky_edges/REPORT.md R4, so it's not logged as new. It prompted a check of the current CBB season for the same kind of scoring-level shift. NCAA 2026-27 men's table-crew sheet (Oct 1 2026) shows no scoring-relevant clock change; no 2026-27 rules-changes PDF was found at the NCAA URL pattern (404).
- Diagnostic (scout-computed, exploratory): research/web_scout/scout270_cbb_over_lean_2027.py. data/cbb/games.parquet finals + closing_lines.parquet (priority close). Season label = spring year; 2027 = 2026-27 through Dec 10 2026.
- Total residual (se): 2024 +0.94 (0.22), 2025 +0.65 (0.21), 2026 +0.59 (0.22), 2027 −0.14 (0.41). First 40 days: +1.53 / +0.16 / +0.34 / −0.14. Current minus pooled prior same window −0.82 (se 0.47). sd 16.82 this season (16.22-16.90 before).
- Cushions this season: over total−8 holds 68.7%, over−12 76.0%; under+8 70.0%, under+12 78.5%. A Normal(+0.73, 16.5) says over−12 78.0%; Normal(0, 16.5) says 76.6%.
- Ties to #241/#252: Kalshi CBB over-side (low-rung YES) legs hit 6.8-12.1 pp under the ask on our real tickets. A stale over lean in the total mean would push model p too high on exactly those legs.
- Claim: through 6 weeks the 2026-27 close is unbiased on CBB totals; any model or calibrator carrying the 2023-26 over lean (~+0.7) overprices over cushions by about 1.5-2 pp and underprices under cushions by about the same.
- Rule (shadow): centre CBB total-leg means on the trailing current-season residual, shrunk toward 0 (e.g. weight n/(n+1500), a guess), not on the multi-season mean. Check which offset cbb_rel / synthetic_alt_total uses.
- Data needed: on disk (have); the model's current total-mean offset (repo code, not checked this pass).
- Measure: forward 2026-27 games after Dec 10 only; compare log loss of over/under cushion legs at c=8-15 with offset +0.73 vs shrunk current-season offset. Kill if the shrunk offset doesn't win by 0.0005 over 1,500 games or the season residual climbs back above +0.5.
- Expected effect (guess): +1 to +2 pp calibration on CBB over-cushion legs, the side our tickets use most.
- Priority: medium (timely; for the ≥80% leg rule, over-side CBB total legs near 0.80 may really be ~0.78). Verified: abstract quoted via Crossref; numbers scout-computed; not preregistered.

## scout-2026-12-09-271 — Forward check of #270 on our own CBB total legs: near-tip legs with cal_p >= 0.75 hit 7.1 pp BELOW cal_p on the over side (80.9 vs 88.0, n=1,058, 242 games, cl se 2.3) and 5.0 pp ABOVE on the under side (91.4 vs 86.4, n=920, cl se 1.7), Dec 3-8 2026; over side negative on 5 of 6 days. Kalshi mid is also off but by less (-4.4 / +3.3). Shift CBB total legs toward the under before applying the >=80% floor
- Idea: #270 found the CBB over lean vs the close is gone this season. If our CBB total model or calibrator still carries the old over lean, over-side legs (YES on "over X") should hit below cal_p and under-side legs (NO on "over X") above it. #252 saw this on real tickets (KXNCAAMBTOTAL YES −6.8 to −12.1 pp vs ask); this is the first check on all tracked legs against cal_p.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout271_cbb_total_side_calib.py. research/forward_tracker/log.jsonl + results.jsonl, sport ncaab, market total, last snapshot ≤3h before tip, settled yes/no, tip dates 2026-12-03 to 12-08. All tickets are "over X" (team field = over). Cluster se by game.
- cal_p 0.75-0.85: over hit 72.4 vs cal 80.1 (−7.7, se 3.1, n=355); under 87.5 vs 80.0 (+7.6, se 2.3, n=377).
- cal_p 0.85-0.95: over 84.6 vs 90.8 (−6.2, se 2.3, n=590); under 94.2 vs 90.1 (+4.1, se 1.4, n=498).
- cal_p 0.95+: over 88.5 vs 98.8 (−10.3, se 4.6, n=113); under 93.3 vs 98.7 (−5.4, se 4.8, n=45).
- Pooled 0.75+: over −7.1 (se 2.3), under +5.0 (se 1.7). Kalshi mid on the same legs: over hit-mid −4.4, under +3.3, so cal_p sits about 2.7 pp (over) above the mid and adds to the market's own over lean.
- By day, over / under hit-cal: Dec 3 +6.1 / +3.7; Dec 4 −16.3 / +10.9; Dec 5 −7.3 / +5.1; Dec 6 −3.5 / +1.3; Dec 7 −5.1 / −3.5; Dec 8 −13.4 / +9.4.
- Caveat: one week, 242 games, legs within a game share an outcome (cluster se handles that, day-level correlation is not handled). Slates that run under move every over leg together.
- Claim: our CBB total legs are biased toward the over this season by about 5-7 pp at the ≥75% end. Over-side legs that pass the 80% floor on cal_p are really nearer 73-81%.
- Rule (shadow, for Model Researcher): shift the CBB total mean toward the under (start by dropping any over offset and re-centring on the current-season residual, #270) and refit the over/under calibration by side. Until refit, require over-side CBB total legs to clear the floor by an extra 5 pp (guess) or prefer the under-side rung.
- Data needed: on disk (forward tracker); model offset in cbb_rel / synthetic_alt_total (code check).
- Measure: forward legs from Dec 10 on only; side-split hit-minus-cal_p. Kill if over-side hit-cal is within ±2 pp over 1,000 new legs across 10+ slates.
- Expected effect (guess): removes a 5-7 pp over-side miscalibration; fewer failed CBB over legs in parlays.
- Priority: high (direct hit on the ≥80% leg rule and on a common parlay leg type). Verified: scout-computed on tracker data; not preregistered.

## scout-2026-12-09-272 — Side-split calibration audit of all tracked Kalshi legs (cal_p >= 0.75, near tip, Dec 3-8, n=5,685): the large side bias is only in CBB totals (YES -7.1 / NO +5.0 pp, #271). Everywhere else is within about 3 pp: CBB spread NO -1.0 (se 1.3, n=1,087), NHL points NO -0.7 (se 2.0), NBA rebounds YES +1.3 / NO -2.8, threes +3.8 / +2.0, points +2.2 / +0.9, assists -2.4 / -2.5 (20 NBA games). Scope the #271 fix to CBB totals only
- Idea: after #271, check whether the over-side bias is a CBB totals problem or a general side/YES bias in our calibration layer, so the fix isn't applied to markets that are fine.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout272_side_calib_audit.py. research/forward_tracker log.jsonl + results.jsonl; last snapshot ≤3h before tip, settled yes/no, cal_p ≥0.75, tip dates Dec 3-8 2026. Cluster se by game; "days neg" = slates (≥10 legs) with hit below cal_p.
- Hit minus cal_p (cl se), YES / NO:
  - CBB total −7.1 (2.3) / +5.0 (1.7), 242 games, days negative 5/6 and 1/6.
  - CBB spread +4.1 (3.0, n=151) / −1.0 (1.3, n=1,087).
  - NHL player points NO −0.7 (2.0, n=609, 48 games); YES only 3 legs.
  - NBA rebounds +1.3 (1.9) / −2.8 (1.6), NO negative 5 of 6 days (same direction as #253).
  - NBA threes +3.8 (2.8) / +2.0 (1.6); points +2.2 (2.6) / +0.9 (1.5); assists −2.4 (2.9) / −2.5 (2.0), 20 games each.
- Claim: the over-side bias in #271 is specific to CBB totals; the other markets are inside ±3 pp with se of 1.5-3, so no global side correction is needed. Small leans worth watching: NBA rebounds NO (−2.8; #253 saw −2.6 vs mid), NBA assists both sides (−2.5; #184/#197 found assists calibrated in 2025, so likely noise from 20 games).
- Rule: apply the #271 side refit only to CBB totals. Leave other calibrators alone and keep watching rebounds NO.
- Measure: forward legs from Dec 10 on; same table weekly. Act on a non-CBB-total market only if |hit−cal| > 3 pp with se < 1.0.
- Expected effect: avoids 1-3 pp of damage from over-correcting calibrated markets (guess).
- Priority: medium (scopes a high-priority fix). Verified: scout-computed on tracker data; not preregistered.

## scout-2026-12-09-273 — Where #271's CBB total over bias comes from: it is in model_p, not the calibrator. Over side hit 80.9 vs model_p 87.7 (-6.8) and cal_p 88.0 (-7.1); under side 91.4 vs 86.1 / 86.4 (+5.3 / +5.0). The calibrator moves p only +0.3 pp on either side, so a recalibration layer alone won't fix it; the total model's mean (or its sd) needs to change. Bias is in every threshold tercile (over -5.9 / -10.0 / -4.7; under +2.2 / +6.9 / +6.1)
- Idea: #271 found near-tip CBB total legs over-biased vs cal_p. Before anyone refits, find which layer the bias is in: the model distribution (model_p) or the calibrator (cal_p), and whether it depends on the total level.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout273_cbb_total_bias_decomp.py. Same legs as #271 (forward tracker, ncaab total, last snapshot ≤3h, settled, cal_p ≥0.75, Dec 3-8): 1,058 over-side, 920 under-side. Model version on these rows: cbb_track_travel_v1, cal_method cbb_rel:synthetic_alt_total.
- Over side: hit 80.9, model_p 87.7, cal_p 88.0 → hit−model −6.8, hit−cal −7.1 (cl se 2.3). Under side: hit 91.4, model_p 86.1, cal_p 86.4 → +5.3 / +5.0 (cl se 1.7).
- By threshold tercile, hit−cal: over ≤124.5 −5.9 (3.2), 124.5-133.5 −10.0 (3.0), >133.5 −4.7 (3.7); under ≤163.5 +2.2 (3.6), 163.5-170.5 +6.9 (1.6), >170.5 +6.1 (1.9). No clean scaling with total level.
- Tried and failed: a distance-from-ladder-median cut. The tracker logs few middle rungs (only 52 legs had a usable ladder median), so the market median total isn't recoverable from the log.
- Claim: the CBB total model puts its mean too high (or its over tail too fat) this season. The calibrator is close to identity (+0.3 pp), so an outcome-side recalibration on top won't remove it. The mean shift has to be fixed in the model.
- Rule (shadow, Model Researcher): lower the CBB total-model mean for 2026-27 games. Rough size (guess): a 6-7 pp hit gap at p≈0.85 on a Normal with sd≈16.5 is about a 3-4 pt mean shift, much bigger than the −0.8 pt close drift in #270. So check whether model_p uses its own projected total rather than the Kalshi/book line, and whether that projection runs high vs the close this season.
- Data needed: on disk (tracker); the model's projected total per game (in the model code/output, not checked this pass) vs the book close.
- Measure: for Dec 2026 games, model projected total minus book close; then forward from Dec 10, side-split hit−model_p after any mean fix. Kill if the projected-minus-close gap is < 1 pt (then the shape, not the mean, is wrong).
- Expected effect (guess): fixing the mean removes most of the 5-7 pp side gap.
- Priority: high (tells the fix where to go). Verified: scout-computed on tracker data; point-shift size is a guess; not preregistered.

## scout-2026-12-09-274 — Root cause of #271/#273: the CBB shadow forecast's mean_total (research/cbb_track_2026-11-30/shadow, feeds synthetic_alt_total legs) runs +1.75 pts above the book close (n=382, Dec 1-10 games), and its disagreements with the close point the wrong way: when model sits 3+ above the close (n=130) games finished 4.28 under the close and 10.1 under the model. Actual minus model -3.23; z below -1.04 in 18.5% of games vs 15% Normal. Anchor CBB total legs on the book/Kalshi line, not mean_total
- Idea: #273 showed the CBB total over bias sits in model_p. research/forward_tracker/logger.py builds those legs as 1 − Φ((X − mean_total)/sd_total) from research/cbb_track_2026-11-30/shadow/forecasts.jsonl. So check mean_total against the book close and the final score.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout274_cbb_mean_total_vs_close.py. Latest pre-tip forecast per game (record_type forecast, not dry_run, observed_at ≤ start_utc), Dec 1-11 2026: 517 games, 455 final, 382 with a book close in data/cbb/closing_lines.parquet.
- Means: model mean_total 150.12, actual 148.13, actual − model −1.99 (se 0.81). With close: model − close +1.75 (sd 3.77); actual − close −1.47 (se 0.84); actual − model −3.23.
- Spread: sd(actual − close) 16.43 vs sd(actual − model) 17.19, so the close is the better centre. Mean sd_total 16.96 is about right in width; z mean −0.12, sd 1.03; z > 1.04 in 11.4% of games, z < −1.04 in 18.5% (Normal 15/15).
- By model − close: <−3 (n=38) actual − close +1.00 (se 2.49); −3 to −1 (n=51) −0.62; −1 to 1 (n=81) −1.03; 1 to 3 (n=82) +0.87; ≥3 (n=130) −4.28 (se 1.46), actual − model −10.13. The model's biggest "over" disagreements were its worst games.
- Claim: the CBB total model adds no information over the close and runs about 1.75 pts high. Its high-vs-close games are where over-side legs fail. This explains most of #271's −7 pp over / +5 pp under gap.
- Rule (shadow; Model Researcher / Strategy Lab): for CBB total legs, set the mean = book close (or Kalshi ladder median when there's no close), shrinking mean_total toward it with weight ≤0.2 (guess) until the model shows out-of-sample value vs the close. Keep sd ≈16.5. Don't select over-side legs off a model − close gap.
- Data needed: on disk (forecast file, closing_lines, games).
- Measure: forward from Dec 10, three arms on CBB total cushion legs: model mean, close mean, 0.2-shrunk. Use log loss and side-split hit − p. Kill the close-anchor rule if the model arm beats it by 0.001 over 1,000 legs.
- Expected effect (guess): removes most of the 5-7 pp side bias; over-side legs at cal ≥0.80 become real 80%s.
- Priority: high. Verified: scout-computed; one week of games (382 with close), not preregistered.

## scout-2026-12-09-275 — Replay test of #274 on the #271 legs (1,962 near-tip CBB total legs, cal_p>=0.75, Dec 3-8): pricing each leg as Normal(book close, sd 16.53 fit on 2024-26) instead of the shadow model cuts log loss 0.4085 (cal_p) to 0.3775 and shrinks the side gap from -6.7/+4.9 to -3.1/+3.4 pp. Legs the anchor puts >=0.80 hit 89.5 vs p 88.7 (+0.8, n=1,669) vs cal_p's own >=0.80 set 87.3 vs 89.3 (-1.9). Anchor is about as good as the Kalshi mid (log loss 0.3795), and the 0.2-shrunk arm adds nothing (0.3801)
- Idea: #274 said anchor CBB total legs on the close. Test that directly on the same leg set #271 used, before anyone changes anything.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout275_cbb_anchor_replay.py. Forward tracker ncaab total legs, last snapshot ≤3h, settled, joined to data/cbb/closing_lines.parquet: 2,292 legs, 239 games, Dec 3-8; 1,962 with cal_p ≥0.75. sd fit on 2024-26 seasons (n=16,941): 16.53 (resid mean +0.72, anchor uses 0).
- Same legs (cal_p ≥0.75), hit − p: over side cal −6.7 (cl se 2.3), model −6.4, anchor −3.1 (2.2), 0.2-shrink −4.0, Kalshi mid −4.0; under side cal +4.9 (1.8), model +5.2, anchor +3.4, shrink +3.6, mid +3.2.
- Log loss on those 1,962 legs: cal 0.4085, model 0.4020, anchor 0.3775, shrink 0.3801, mid 0.3795.
- Each arm picking its own ≥0.80 legs: cal n=1,625, 55% over, hit 87.3 vs p 89.3 (−1.9); anchor n=1,669, 48% over, hit 89.5 vs 88.7 (+0.8, se 1.2); mid n=1,682, hit 89.4 vs 89.2.
- Daily anchor over-side gap swings −13.1 to +8.6, so one week is noisy.
- Claim: the close-anchored Normal is the better leg price for CBB totals right now. It matches the Kalshi mid, and 20% of mean_total adds nothing.
- Rule (shadow): p_over(X) = 1 − Φ((X − close)/16.53) for synthetic_alt_total legs (ladder median if no close), used for the ≥0.80 floor instead of cal_p.
- Data needed: on disk.
- Measure: forward from Dec 10, log both p's per leg; kill if cal_p beats the anchor by ≥0.001 log loss over 1,000 legs, or anchor ≥0.80 legs miss p by >2 pp over 500.
- Expected effect: replay −0.031 log loss; forward size is a guess. The leftover −1.7/+3.0 gap fits the 2026-27 under drift (#270).
- Caveats: uses the final close (small look-ahead); same week that motivated #274.
- Priority: high. Verified: scout-computed replay; not preregistered.

## scout-2026-12-09-276 — No-look-ahead version of #275: centring each CBB total leg on a Normal fitted to the OTHER rungs of its own Kalshi ladder (near-tip mids, sd 16.53) works as well as the final book close. Log loss 0.3783 vs close 0.3775, mid 0.3795, cal_p 0.4085 (n=1,962). Ladder mean sits +0.19 (sd 0.82) from the close over 239 games. Legs it puts >=0.80 hit 89.7 vs p 88.9 (n=1,638). So the #275 anchor can run live off the Kalshi board alone
- Idea: #275 used the final book close, which has some look-ahead and isn't always on hand live. Test a centre built from the Kalshi ladder itself.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout276_cbb_ladder_anchor.py. Near-tip (≤3h) settled CBB total legs from the forward tracker. For each leg, m comes from the other rungs of the same event: X_i + 16.53·Φ⁻¹(p_over_i), weighted p(1−p), using rungs with p in 0.03-0.97. That gives 2,313 legs over 242 games, median 9 other rungs.
- Ladder m minus close, per game: +0.19 (sd 0.82, n=239).
- Same 1,962 cal_p ≥0.75 legs, log loss: cal 0.4085, close 0.3775, ladder 0.3783, mid 0.3795. Over hit−p: cal −6.7, close −3.1, ladder −3.5, mid −4.0. Under: +4.9 / +3.4 / +3.7 / +3.2.
- Each arm's own ≥0.80 set: cal n=1,634, hit 87.2 vs p 89.2, hit−ask −2.7. Ladder n=1,638, hit 89.7 vs 88.9, hit−ask −1.3. Mid n=1,693, hit 89.4 vs 89.2.
- When the ladder fit disagrees with the leg's own mid (mid 0.80-0.97), the effect is weak at best. Fit 1-3c below mid: hit−mid −1.9 (se 1.7, n=536). Within 1c: +1.5 (se 1.3, n=989). Not a trade signal.
- Claim: the #275 anchor can run live from the Kalshi board alone, with no book close needed.
- Rule (shadow): log the ladder-anchor p next to cal_p on CBB total legs, and use it for the ≥0.80 floor test.
- Measure: forward from Dec 10. Kill if cal_p wins by ≥0.001 log loss over 1,000 legs, or the anchor's ≥0.80 legs miss p by >2 pp over 500.
- Expected effect: in the replay, −0.030 log loss vs cal_p. This fixes calibration and leg filtering; it isn't an edge, since buying at the ask still loses about 1.3 pp.
- Priority: high. Verified: scout-computed replay; not preregistered.

## scout-2026-12-09-277 — CBB spread analog of #276: on near-tip Kalshi CBB spread legs, cal_p is unbiased (hit-cal -0.4 pp, n=1,228 at cal_p>=0.75) but noisier than a leave-one-rung-out Normal ladder fit (sd 11.20 fit on 2024-26). Log loss is cal 0.3252 vs ladder 0.3046 vs mid 0.3042. The ladder qualifies 1,200 legs at >=0.80 vs cal_p's 1,006, at the same hit rate (91.3 vs 91.2). So the anchor adds about 19% more usable >=80% spread legs, not accuracy
- Idea: extend #276's ladder anchor from CBB totals to spreads, since #272 said spread cal_p had no big side bias.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout277_cbb_spread_ladder_anchor.py. Margin sd vs the close on 2024-26 seasons: 11.20 (n=16,920, mean −0.01). Near-tip (≤3h) settled CBB spread legs with ≥2 other usable rungs: 1,614 legs, 236 games, Dec 3-8. The fit is leave-one-out, with rungs sign-flipped for the second team.
- cal_p ≥0.75 legs (n=1,228): hit 89.3. Hit−p: cal −0.4 (se 1.2), ladder −0.3, mid +0.4. Log loss: cal 0.3252, ladder 0.3046, mid 0.3042. YES side (n=151) runs +4 to +6 for every arm; NO side (n=1,077) −1.1 / −1.0 / −0.4.
- Each arm's own ≥0.80 set: cal n=1,006, hit 91.2 vs p 92.1. Ladder n=1,200, hit 91.3 vs 92.0. Mid n=1,186, hit 91.5 vs 91.3. Hit−ask is −0.8 to −0.9 for all three.
- Ladder-vs-own-mid gap ≥2c: n=161, hit−mid +2.1 (se 2.9). No trade signal. Moneyline had only 74 legs with a ladder fit, so it wasn't tested.
- Claim: spread cal_p is unbiased but noisy. It wrongly rejects about 1 in 6 legs the market rates ≥0.80, and those legs hit at the same rate.
- Rule (shadow): log the ladder p next to cal_p on CBB spread legs and test it for the ≥0.80 floor. This gives a bigger leg pool at the same calibration.
- Measure: forward from Dec 10. Kill if cal_p wins by ≥0.001 log loss over 1,000 legs, or ladder ≥0.80 legs miss p by >2 pp over 500.
- Expected effect: replay −0.021 log loss and about 19% more ≥0.80 legs. Not an edge (hit−ask −0.9). Forward size is a guess.
- Priority: medium. Verified: scout-computed replay; not preregistered.

## scout-2026-12-10-278 — League-wide CBB total drift doesn't persist (exploratory null, the CBB version of #126 with far more power). Across 2024-27 (18,143 games), the trailing 7-day league-wide residual (final minus book close) has slope +0.006 (se 0.099) on the next day's residual. 3-day: +0.111 (se 0.075), with signs flipping by season. 14-day: -0.044 (se 0.140). Next-day residual after trailing-7 runs of -2 to -1 is +0.85, vs +0.61 for -1 to +1. Keep the #275/#276 anchor mean at the close; don't shade it for recent under runs (trailing 7 now -1.73)
- Idea: #275/#276 left a −1.7 / +3.0 pp over/under gap, and Dec 2026 games have run under the close. #126 (Nofsinger & Shank, SSRN 4454140) proposed league-wide under-streak persistence for NFL but had too few weeks to test it. CBB has 30-150 games a day, so test it there.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout278_cbb_leaguewide_total_drift.py. Games with a book close by season: 2024 5,444; 2025 5,762; 2026 5,735; 2027 1,701. Daily WLS of the next day's mean residual on the trailing window's league mean residual (≥40 games), weighted by next-day games, robust se.
- Trailing 7 days, slope (se): 2024 +0.079 (0.158), 2025 −0.027 (0.194), 2026 −0.114 (0.187), 2027 −0.159 (0.277); all +0.006 (0.099). Trailing 3: all +0.111 (0.075), with signs mixed by season. Trailing 14: all −0.044 (0.140). Nov-Dec only, trailing 7: +0.174 (0.126).
- By trailing-7 bucket, next-day residual: −2 to −1 → +0.85 (835 games); −1 to 1 → +0.61; 1 to 2 → +0.44; ≥2 → +0.75. Not monotone.
- Current: trailing 7 to Dec 9 is −1.73 over 309 games.
- Claim: there is no regime persistence. The close already absorbs league-wide drift, so don't shade CBB total legs for a recent under run.
- Rule: the anchor offset stays 0. Revive the idea only if a 2027 forward slope is >0.2 with se <0.1.
- Priority: low-medium (a null that blocks a tempting fix). Verified: scout-computed; not preregistered.

## scout-2026-12-10-279 — Boundary for #275-#277: the Kalshi ladder anchor does NOT carry over to NBA props. On 997 near-tip NBA prop legs (cal_p>=0.75, 20 games, Dec 3-8), cal_p has the best log loss: 0.3775, vs mid 0.3797 and a leave-one-rung-out logit ladder smoother 0.3900. That holds in both halves of the window and in rebounds and threes. Keep cal_p for NBA; use the ladder/market anchor only for CBB. Side note: NBA assists >=0.75 legs miss by about 5 pp under every price (n=156, se 3.0)
- Idea: #275-#277 found the Kalshi ladder/close anchor beats cal_p for CBB totals and spreads. Before anyone extends it everywhere, check NBA props, the one market where #246 kept model weight, and NHL points.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout280_nba_ladder_smoother.py. For each near-tip settled NBA prop leg, a weighted logit-linear fit of p_yes on threshold over the player's other rungs (leave-one-out, downward slope only). That gives 1,288 legs over 20 games, Dec 3-8.
- cal_p ≥0.75 (n=997) log loss: cal_p 0.3775, mid 0.3797, smoother 0.3900, cal/mid average 0.3785. Same order in both halves (first 0.3601 / 0.3607 / 0.3797; second 0.3849 / 0.3878 / 0.3944), and in rebounds and threes. Points is about a tie.
- Own ≥0.80 sets are all calibrated within 1 pp, and hit−ask is −0.3 for every arm.
- Side note: NBA assists ≥0.75 legs (n=156) hit 82.7, about 5 pp under every price (cal −5.4 se 3.0, mid −5.1). Threes run +2 to +4 (fits #247).
- Also tried: research/web_scout/scout279_nhl_points_poisson_ladder.py, a Poisson λ fit from a player's other NHL points rungs. Only 121 legs had another usable rung (32 games), so it was too thin to conclude anything (cal ≥0.80 hit−p −5.1, Poisson −2.2, mid −2.5, se ~5.3).
- Claim: the anchor rule is market-specific. CBB's shadow total and spread model is the weak part; NBA's prop model is not.
- Rule: scope #275-#277 to CBB only. NBA props keep cal_p (a 50/50 average with the mid is fine). No ladder smoother for NBA.
- Measure: forward per-market log loss. Kill the NBA cal_p preference if the mid beats it by ≥0.002 over 1,000 legs.
- Priority: medium. Verified: scout-computed, 20 games; not preregistered.

## scout-2026-12-10-280 — Use a season-phase sd for the #277 CBB spread anchor. Historical margin-residual sd is 11.55 in Nov-Dec, 11.01 in Jan-Feb and 10.8-11.0 in Mar-Apr (2024-26; ties in with #230's non-conference effect). On the Dec 2026 legs, sd 11.55 is the best of 10.8-12.4: log loss 0.3042 (equal to the mid, vs 0.3046 at the pooled 11.20), and the >=0.80 set is calibrated (hit 91.5 vs p 91.5, n=1,183, vs -0.6 pp at 11.20). Neutral site changes nothing: Nov-Dec sd ratio vs campus games is 1.00 for margins and 1.01 for totals. Totals sd stays flat at about 16.5
- Idea: check whether CBB neutral-site games (MTEs, conference tournaments) need their own anchor sd or mean, and whether the #277 spread anchor's pooled sd suits December.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout281_cbb_neutral_dispersion.py. 18,657 finals with a close; 13.1% neutral.
- Margin residual sd, 2024-26: Nov-Dec campus 11.55 (n=5,261), neutral 11.56 (n=1,082); Jan-Feb 11.01 (n=8,389); Mar-Apr campus 11.02, neutral 10.78. 2027 Nov-Dec so far: 11.80 / 11.40.
- Total residual sd is 16.2-16.7 in every cell. Nov-Dec total residual: campus +0.84 (se 0.23), neutral +0.50 (se 0.50). Neutral/campus sd ratio in Nov-Dec: margins 1.002, totals 1.012. Neutral site is a null.
- Re-ran #277 on the Dec 3-8 spread legs at fixed sds. Log loss and own-≥0.80 hit−p: 10.8 → 0.3058 / −1.3; 11.2 → 0.3046 / −0.6; 11.55 → 0.3042 / −0.1; 12.0 → 0.3045 / +0.8; 12.4 → 0.3053 / +1.5. Mid: 0.3042.
- Claim: margin sd falls about 0.5 pts after December (likely the non-conference mix, as in #230). The spread anchor should switch sds by phase, but neutral sites need nothing.
- Rule: SD_margin 11.55 Nov-Dec, 11.01 Jan-Feb, 10.9 Mar-Apr; total SD 16.5 throughout.
- Measure: score the 2026-27 holdout by phase. Kill the split if pooled 11.2 ties or beats it over 1,000 Jan-Mar 2027 legs.
- Expected effect: small calibration gain (−0.6 → −0.1 pp at ≥0.80 in December). Caveat: the Dec check is in-sample, with 5 sds tried.
- Priority: medium-low. Verified: scout-computed; not preregistered.

## scout-2026-12-10-281 — The #276 CBB total ladder anchor holds at every entry window (beats cal_p by 0.020-0.028 log loss at 0-3h, 3-8h, 8-18h and 18-36h; its >=0.80 set is calibrated within about 1.3 pp everywhere). But the cost of crossing the ask grows with lead: hit minus ask on the anchor's >=0.80 legs is -1.3 at 0-3h, -1.4 at 3-8h, -3.9 at 8-18h and -7.4 at 18-36h. Enter CBB total legs 3-8h before tip, not the day before, or rest bids near mid early
- Idea: #276 tested the ladder anchor only ≤3h before tip, but Bet Placer enters early. Does the anchor hold at entry time, and what does the early ask cost?
- Diagnostic (scout-computed, exploratory): research/web_scout/scout282_cbb_ladder_anchor_by_lead.py (#276 code, with the lead window as an argument). Settled CBB total legs, Dec 3-8, about 2,100-2,400 legs and 230-243 games per window.
- Log loss on cal_p ≥0.75 legs, cal_p vs ladder: 0-3h 0.4085 / 0.3783; 3-8h 0.3887 / 0.3631; 8-18h 0.4010 / 0.3765; 18-36h 0.4097 / 0.3893.
- Anchor's own ≥0.80 legs (hit, p, hit−ask): 0-3h 89.7 / 88.9 / −1.3; 3-8h 90.2 / 88.9 / −1.4; 8-18h 89.4 / 88.8 / −3.9; 18-36h 88.6 / 88.6 / −7.4. cal_p's ≥0.80 hit−ask: −2.7 / −2.5 / −5.0 / −8.3.
- The ladder mean tracks the close more loosely early (sd vs close 0.82 / 1.19 / 1.62 / 2.56), but the leg calibration holds.
- Claim: early CBB total legs are priced right in mid terms. The early asks are what cost money, about 6 pp of hit−ask more at 18-36h than at 3-8h.
- Rule: take CBB total asks only ≤8h before tip. Earlier than that, use resting bids at about anchor p − 2c (guess) or skip.
- Measure: forward per-lead hit−ask on anchor ≥0.80 legs. Kill if 18-36h comes within 2 pp of 3-8h over 500 legs per bucket.
- Expected effect: about +6 pp per leg by entering at 3-8h instead of the day before (replay; fill rates untested).
- Priority: high. Verified: scout-computed replay; not preregistered. No change to live early-entry rules off this note (standing orders).

## scout-2026-12-10-282 — Entry-timing cost generalizes beyond CBB totals (#281). Hit minus ask on each arm's >=0.80 legs worsens with lead in every market: CBB spreads -0.4 to -0.7 (0-3h), -1.2 to -1.5 (3-8h), -1.6 to -1.9 (8-18h), -2.9 to -3.4 (18-36h); NBA props (cal_p) -0.3, -0.9, -1.5, -4.8. At 18-36h NBA cal_p also loses calibration (hit-p -4.0, se 2.4, 11 games), while the ladder smoother holds (-0.3). Side flag: CBB moneyline cal_p >=0.75 legs run -6.6 to -12.6 pp at every lead (n=42-101, se 3.8-7.0)
- Idea: #281 showed early CBB total asks cost about 6 pp more than asks ≤8h before tip. Check whether that holds for CBB spreads and NBA props, the other big ≥80% leg sources.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout283_cbb_spread_by_lead.py and scout283_nba_props_by_lead.py (#277 and #280 code, with the lead window as an argument). Forward-tracker settled legs, Dec 3-8. Leg counts are a bit higher than #277 because more results have settled since.
- CBB spreads, hit−ask on each arm's own ≥0.80 legs (cal / ladder / mid): 0-3h −0.4 / −0.6 / −0.7; 3-8h −1.2 / −1.5 / −1.3; 8-18h −1.6 / −1.9 / −1.9; 18-36h −2.9 / −3.2 / −3.4. hit−p stays within −1.4 to +1.6 at every lead.
- NBA props (cal / smoother / mid): 0-3h −0.3 / −0.3 / −0.3; 3-8h −0.9 / −1.1 / −0.9; 8-18h −1.5 / −1.1 / −1.7; 18-36h −4.8 / −2.3 / −3.9. At 18-36h, cal_p's hit−p is −4.0 (se 2.4, 11 games) vs the smoother's −0.3, and log loss is cal 0.4350, smoother 0.4215, mid 0.4185. The #279 cal_p preference holds only ≤18h.
- Side flag: CBB moneyline cal_p ≥0.75 legs have hit−p of −12.5 (n=42), −12.6 (53), −10.3 (82) and −6.6 (101) from the shortest to the longest lead. The mid also misses by 4-8, so this is partly a bad week for favorites. Small samples.
- Claim: ≥80% leg asks get richer the earlier we buy in every market tested. Probabilities stay calibrated, so the loss is price, not the model.
- Rule (shadow and paper log): take asks only ≤8h before tip for CBB spreads and totals and NBA props; earlier, use resting bids or skip. Score NBA legs at >18h with the smoother or mid. Review CBB moneyline cal_p.
- Measure: forward per market × lead bucket. Kill the window rule in a market if 18-36h hit−ask comes within 1.5 pp of 3-8h over 500 legs per bucket.
- Expected effect: about +2 pp per CBB spread leg and +4 per NBA leg from later entry (replay; size is a guess).
- Priority: high. Verified: scout-computed replay; not preregistered. No change to live early-entry rules off this note (standing orders).

## scout-2026-12-10-283 — CBB moneyline reference p: use power de-vig, not multiplicative. In 2024-26 (6,419 favorites at no-vig 0.75-0.99), multiplicative no-vig understates favorites by +1.7 to +2.6 pp in every band, while power de-vig is within -1.1 to 0.0. 2027 so far is the exception: 0.75-0.92 favorites run -3.7 to -6.3 pp vs power (n=416, se 2.4-2.9), matching #282's CBB ML cal_p flag. So the 80%+ CBB favorite ML leg should get no extra credit this season until the 2027 gap closes
- Idea: #282 flagged CBB moneyline cal_p ≥0.75 legs running 7-13 pp under. #96 cited a literature favorite-longshot bias for CBB moneylines but never tested it locally. Check the closing-line calibration of heavy favorites on our data, with three ways of turning odds into p.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout284_cbb_fav_ml_calibration.py. 18,168 finals with closing ML (median overround 1.042). Arms: multiplicative no-vig, power de-vig, and spread-implied Normal (sd 11.55 Nov-Dec, 11.0 later, per #280).
- 2024-26 favorite win − p (multiplicative / power / spread): 0.75-0.85 (n=2,805) +2.1 (se 0.7) / −0.0 / +1.9; 0.85-0.92 (n=2,013) +1.7 / −1.1 / +1.6; 0.92-0.96 (n=1,094) +2.6 / −0.4 / +1.1; 0.96-0.99 (n=507) +2.1 / −0.1 / +0.6.
- 2027 to date: 0.75-0.85 (n=221) −4.4 (se 2.9) / −6.3 / −4.2; 0.85-0.92 (n=195) −1.1 (se 2.4) / −3.7 / −1.2; 0.92-0.96 +4.5 / +1.8 / +2.8; 0.96-0.99 +1.9 / −0.1 / +0.1.
- Claim: power de-vig is the right book reference for CBB moneylines. Multiplicative de-vig underrates favorites by about 2 pp. This season, though, the 75-92% favorites are falling short even of the power price.
- Rule: use power de-vig for any CBB ML reference or calibration target. For the ≥0.80 floor, give no favorite-longshot bonus this season, and shadow a −3 pp (guess) haircut at 0.75-0.92 while the 2027 gap stays under −2 pp.
- Measure: 2026-27 holdout by band. Drop the haircut if those favorites come within 1 pp of the power price over 800 more games. Also check tracker Kalshi ML hit − mid forward.
- Priority: medium. Verified: scout-computed; not preregistered.

## scout-2026-12-10-284 — Test of the one-parameter FL-GLM de-vig (Goto, Takeishi & Yairi, arXiv 2604.17194) on CBB closing moneylines: fit on 2024-25, beta=1.12 (logit p = 1.12 x logit of the multiplicative no-vig p). It does not beat power de-vig out of sample (log loss 2026: mult 0.52840, power 0.52724, Shin 0.52735, FL-GLM 0.52763; 2027 to date: 0.48509 / 0.48386 / 0.48382 / 0.48521). Keep power (or Shin) as the CBB ML reference from #283. No fitted FLB parameter is needed, and the 2027 shortfall of 75-92% favorites shows up under every method
- Idea: arXiv 2604.17194 (Kaito Goto, Naoya Takeishi, Takehisa Yairi) proposes an FL-GLM that "fits just one parameter to capture the favourite-longshot bias" and an odds-only OO-EPC method. Its abstract compares against "Multiplicative, Shin, and Power". #283 found power de-vig beats multiplicative for CBB moneylines. Check whether a fitted one-parameter FLB slope or Shin does better.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout284_flglm_cbb_ml_devig.py. 18,168 CBB finals with closing ML. FL-GLM here is logit(p) = β·logit(multiplicative p), with β fit on 2024-25 = 1.12. This form is my reading of the abstract, not the paper's equation.
- Log loss (mult / power / Shin / FL-GLM): fit 2024-25 0.52783 / 0.52638 / 0.52660 / 0.52662; test 2026 0.52840 / 0.52724 / 0.52735 / 0.52763; 2027 to date 0.48509 / 0.48386 / 0.48382 / 0.48521.
- Favorite win − p by band: Fit 2024-25 (n=11,061), favorite win minus p by power-p band (mult / power / Shin / FL-GLM): 0.75-0.85 n=1,837 +2.53 / +0.59 / +1.29 / +0.07; 0.85-0.92 n=1,032 +1.33 / -1.40 / -0.35 / -1.09; 0.92-0.96 n=906 +1.97 / -1.08 / +0.18 / -0.05; 0.96-0.99 n=754 +2.70 / +0.02 / +1.22 / +1.35. Test 2026 (n=5,524): 0.75-0.85 n=950 +0.30 / -1.60 / -0.92 / -2.18 (se 1.3); 0.85-0.92 n=517 +2.18 / -0.38 / +0.60 / -0.24; 0.92-0.96 n=450 +2.99 / +0.16 / +1.32 / +0.98; 0.96-0.99 n=357 +1.84 / -0.90 / +0.32 / +0.43. 2027 to date (n=1,583): 0.75-0.85 n=216 -2.57 / -4.41 / -3.75 / -5.04 (se 2.9); 0.85-0.92 n=149 -1.49 / -3.92 / -3.00 / -3.89 (se 3.0); 0.92-0.96 n=129 +3.18 / +0.51 / +1.59 / +1.20; 0.96-0.99 n=239 +3.61 / +1.15 / +2.24 / +2.30.
- Claim: a fitted FLB slope adds nothing over power or Shin. Power and Shin tie. The 2027 75-92% favorite shortfall shows up under every method, so it is a season effect.
- Rule: keep power (or Shin) as the CBB ML reference, with no fitted slope. Keep #283's shadow −3 pp haircut on 0.75-0.92 favorite ML legs.
- Measure: kill this note if FL-GLM beats power by ≥0.0005 log loss over 3,000+ more 2026-27 games. Repeat on NBA and NHL ML when that data is on disk.
- Priority: low-medium. Verified: abstract read via the arXiv API; numbers scout-computed; not preregistered. Source: https://arxiv.org/abs/2604.17194

## scout-2026-12-10-285 — Kelly active-leg test (Long, arXiv 2603.26620: under multiplicative parlay pricing a parlay is Kelly-optimal only if every leg is +EV alone). Using cal_p as p, it picks the wrong legs. Among settled tracker legs with cal_p>=0.80, those with cal_p-ask-fee>0 hit 7.0-7.7 pp below cal_p at every lead (0-3h n=1,390: hit 83.7, ask 85.9, cal 90.8). Legs with edge<=0 are calibrated (+1.3, n=3,818). Our 'edge' on >=80% legs is mostly model error, so for the floor check score each leg at min(cal_p, ask)
- Idea: arXiv 2603.26620 (Christopher D. Long) proves that for independent events under multiplicative parlay pricing "a parlay is active if and only if each of its legs is active in the corresponding one-event problem". Test that leg-level criterion with our cal_p on the forward tracker.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout285_active_leg_criterion.py. Settled tracker legs with cal_p≥0.80; last snapshot in each lead window; active = cal_p − ask − fee > 0.
- Results: 0-3h: active n=1,390 (318 games) hit 83.7 ask 85.9 cal 90.8, hit-ask -2.1 (se 1.0), hit-cal -7.0; inactive n=3,818 hit 90.4 ask 91.2 cal 89.1, hit-ask -0.8 (se 0.5), hit-cal +1.3. 3-8h: active n=1,345 hit-cal -7.5, hit-ask -2.6; inactive n=4,085 hit-cal +1.4, hit-ask -0.8. 8-36h: active n=1,182 hit-cal -7.7, hit-ask -2.6; inactive n=4,524 hit-cal +0.3, hit-ask -2.7. By market at 0-3h (active / inactive hit-cal): CBB spread -6.0 (n=477) / +3.1 (n=722); CBB total -9.7 (n=616) / +2.2 (n=1,262); NHL points -2.5 (n=258) / +0.2 (n=304). NBA props have almost no active cal_p>=0.80 legs (none with n>=40); inactive NBA legs are within -1.6 to +2.9.
- Claim: with cal_p, a positive edge on a ≥0.80 leg is mostly model error (winner's curse). Edge≤0 legs are calibrated. Concentrated in CBB spreads and totals.
- Rule (shadow): for the ≥80% floor and ticket EV, use p_leg = min(cal_p, ask). Count a leg as +EV only if a market-anchored p (ladder anchor or mid) also beats the ask.
- Measure: weekly split by edge sign. Kill if the active-leg hit−cal gap comes within 2 pp of inactive over 1,500 more active legs. Replay real tickets with min(cal_p, ask).
- Priority: high. Verified: abstract read; numbers scout-computed; not preregistered. Overlaps #235, #240 and #246 (generalizes them). No change to live construction off this note.

## scout-2026-12-10-286 — Model staleness does not explain #285: near-tip CBB legs with cal_p>=0.80 come from models generated 0-2h earlier (n=3,072) and still carry the active-leg miss. But NHL near-tip legs are scored from models 12-48h old (483 of 531 legs), so morning goalie confirmations and lineup news cannot be in NHL cal_p. Legs with models older than 24h hit -4.5 pp vs cal (n=76, 10 games, se 4.3, exploratory). Refresh NHL props after goalie confirmation
- Idea: check whether #285's active-leg miss comes from stale model runs, using model age = logged_at − model_generated on tracker legs.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout286_model_staleness.py.
- Results: Settled tracker legs, cal_p>=0.80, last snapshot <=3h before tip, Dec 2-9, by model age (logged_at - model_generated): ALL 0-2h n=4,561 hit-cal -0.9 hit-ask -1.2 (se 0.5) active 25.4%; 12-24h n=518 hit-cal -0.9 hit-ask -0.5 (se 1.4) active 34.0%; 24h+ n=76 hit-cal -4.5 hit-ask -3.6 (se 4.3) active 48.7%. CBB total 0-2h n=1,877 hit-cal -1.7, active 32.8%; CBB spread 0-2h n=1,195 hit-cal -0.5, active 39.8%; NBA 0-2h n=1,418 hit-cal +0.3, 12-24h n=111 hit-cal -3.8 (se 3.4); NHL 0-2h n=48, 12-24h n=407 hit-cal -0.1 hit-ask +0.5 (se 1.6), 24h+ n=76 hit-cal -4.5.
- Claim: CBB staleness is not the cause (models are fresh). NHL near-tip cal_p is 12-48h old, so it predates goalie confirmations.
- Rule (shadow): refresh NHL prop projections after goalie confirmation. Keep NHL legs with >24h-old models out of the ≥0.80 floor until refreshed, or score them at min(cal_p, ask).
- Measure: NHL hit−cal by model age, forward. Kill if 24h+ comes within 1.5 pp of <6h over 400 legs per bucket.
- Priority: medium. Verified: scout-computed; not preregistered.

## scout-2026-12-10-287 — Test of #285's min(cal_p, ask) rule (fit-free, both date halves): it fixes calibration (all legs hit-p +0.5 vs cal -0.9) but is beaten on log loss by the plain Kalshi mid in CBB spreads (0.2690 vs 0.2629) and CBB totals (0.3654 vs 0.3593), in both halves. In NBA props, min(cal_p, ask) is about the same as cal_p. Refine #285 per market: CBB spread/total legs use the mid as the leg p; NBA props keep cal_p; NHL points are a tie
- Idea: #285 proposed scoring ≥0.80 legs at min(cal_p, ask). Check it fit-free against cal_p, mid and ask on both date halves.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout287_min_cal_ask_check.py.
- Results: Settled tracker legs with cal_p>=0.80, last snapshot <=3h, Dec 3-9 tips, n=5,208. Log loss all (cal / mid / ask / min(cal,ask) / min(cal,mid)): 0.3491 / 0.3350 / 0.3374 / 0.3381 / 0.3378; hit-p -0.9 / +0.1 / -1.1 / +0.5 / +1.1. First half (Dec 3-5, n=2,465): 0.3522 / 0.3374 / 0.3397 / 0.3423 / 0.3412. Second half (Dec 6-9, n=2,743): 0.3463 / 0.3327 / 0.3354 / 0.3343 / 0.3347. CBB spread (n=1,199): 0.2821 / 0.2629 / 0.2622 / 0.2690 / 0.2703. CBB total (n=1,878): 0.3857 / 0.3593 / 0.3667 / 0.3654 / 0.3625. NBA points/rebounds/assists/threes (n=375/432/326/413): cal 0.3535/0.3663/0.3542/0.2887 vs mid 0.3560/0.3686/0.3543/0.2914 vs min(cal,ask) 0.3537/0.3666/0.3547/0.2887. NHL points (n=562): 0.3801 / 0.3794 / 0.3804 / 0.3798 / 0.3792.
- Claim: min(cal_p, ask) is calibrated but loses ranking. The CBB mid is best. NBA cal_p is best or tied.
- Rule (shadow): CBB spread/total leg p = mid (or ladder anchor); NBA props = cal_p; NHL = tie.
- Measure: kill the CBB-mid rule if cal_p or min(cal,ask) beats mid by ≥0.002 log loss over 2,000 more CBB legs.
- Priority: medium. Verified: scout-computed; not preregistered. Overlaps #246.

## scout-2026-12-10-288 — Kalshi charges a much bigger combo markup on our long tickets than the library's table covers (S14 stops at 11 legs, 1.305x). On our real filled combos the fill price divided by the product of leg side_asks has median 1.64x at 20+ legs (n=56), 1.69x at 15-19 (n=8) and 1.31x at 11-14 (n=6). The markup grows as the joint price shrinks (corr of log markup with log product -0.59). Legs hit at their asks (4,842 hits vs 4,849.8 expected over 5,777 legs), so 20+ leg tickets start about 39% under water before any model edge
- Idea: the library's Kalshi combo markup table (source S14) stops at 11 legs (1.305x) and says no 12+ leg markup was verified. Our real tickets are mostly 20+ legs. Measure the markup on our own fills.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout288_combo_markup_real.py (read-only on data/real_kalshi_combos.jsonl).
- Results: data/real_kalshi_combos.jsonl, graded combo tickets with all leg side_asks: 215. Joined fill_yes_price: 79 tickets (73 in the main pass). fill/product median 1.537 (p25 1.139, p75 2.004, n=73). By legs: 11-14 n=6 median 1.31; 15-19 n=8 median 1.69; 20+ n=56 median 1.64 (median product 0.0050, median fill 0.0082). corr(log markup, n_legs) +0.30; corr(log markup, log product) -0.59. Leg outcomes on 11+ leg tickets: 4,842 hits vs sum of side_ask 4,849.8 over 5,777 legs. Ticket wins on 11+ leg tickets: 2 of 188 vs product-of-ask expectation 3.97. Library table (research/library, source S14) median price/product: 7 legs 1.037, 9 legs 1.105, 10 legs 1.223, 11 legs 1.305 (n=12), with no 12+ leg markup verified.
- Claim: about a 1.6x combo wedge at 15+ legs, growing as the joint price shrinks. With legs hitting at their asks, 20+ leg tickets start about −39%. Break-even needs about +2.5% per leg in log terms over the asks at 20 legs.
- Rule (shadow): log the markup on every receipt; compare quotes for 2-3 leg-count variants of the same target and take the lowest markup; require Σ ln(p/ask) > ln(markup) to call a ticket +EV.
- Measure: kill the fewest-legs preference if markup does not fall ≥0.15x at the same target over 60 paired quotes.
- Priority: high. Verified: scout-computed; not preregistered. No change to live construction off this note.

## scout-2026-12-10-289 — What drives the #288 combo markup: the share of NO-side legs. On 79 real filled combos, tickets with above-median NO share (>0.577) paid a markup of 2.16x over the product of leg asks, vs 1.28x below median. In OLS of log markup (R2 0.645), NO-side share is +0.58 per unit (se 0.14, t +4.2), controlling for leg count, log product, mean leg ask, CBB share and games per leg. Express the same outcome as a YES leg where Kalshi lists one, and quote both versions
- Idea: find what drives the #288 combo markup (fill ÷ product of leg asks) on our real tickets.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout289_combo_markup_drivers.py.
- Results: research/web_scout/scout289_combo_markup_drivers.py on data/real_kalshi_combos.jsonl (graded combos with fill_yes_price, n=79). OLS of log(fill/product(side_ask)) coefs (se): n_legs -0.0157 (0.0050); log_product -0.2470 (0.0374); mean_leg_ask +2.509 (0.875); cbb_share -0.389 (0.197); no_side_share +0.582 (0.140); games_per_leg -0.648 (0.325); R2 0.645. Median splits (geometric mean markup): NO share low 1.28 (n=40) vs high 2.16 (n=39); CBB share low 1.73 vs high 1.57; mean leg ask low 1.77 vs high 1.54. By payout: 0-200x n=50 median markup 1.40 (median 25 legs); 200-500x n=14 1.50 (29 legs); 500-1000x n=14 1.87 (32 legs).
- Claim: NO-heavy tickets pay a much bigger combo markup, holding leg product fixed. The markup also rises with payout target.
- Rule (shadow): prefer YES expressions of the same outcome where listed; quote YES-heavy vs NO-heavy variants of each target and log both markups; include markup in ticket EV.
- Measure: kill if the NO-share coef drops below +0.2 over 150 more fills, or paired quotes differ by <0.15x.
- Priority: high. Verified: scout-computed; not preregistered. No live change off this note.

## scout-2026-12-10-290 — Combo RFQ markup by entry time: our fills in the last hour before the first leg's tip paid a higher markup (1.88x geometric mean, n=26) than fills 1-3h out (1.56x, n=15) or 3-8h out (1.52x, n=9). OLS lead coefficient -0.058 per hour (se 0.035, t -1.7) after controlling for NO share, which replicates #289 (+1.64, t +4.5). This pulls against #281/#282 (single-leg asks are cheaper late). Pick combo entry time on total cost: markup x product of asks
- Idea: Kalshi's help center says combo prices come from an RFQ and that "Longer or more complex combos can have fewer participants willing to quote them, as can less active markets or combos built well before the event starts." Check whether our markup (#288) changes with time to the first tip.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout290_combo_markup_by_lead.py.
- Results: research/web_scout/scout290_combo_markup_by_lead.py. 79 real filled combos; 50 have fill time (ts_pt) and tracker tip times for at least half their legs (773 of 5,590 leg tickers matched). Lead from fill to the earliest matched tip: min 0.2h, median 1.0h, max 5.6h. Geometric-mean markup (fill / product of side_ask): 0-1h n=26 1.88 (median 34 legs, NO share 0.59); 1-3h n=15 1.56 (32 legs, 0.69); 3-8h n=9 1.52 (24 legs, 0.62). OLS log markup (n=50): lead_h -0.0585 (se 0.0348); n_legs -0.0174 (0.0153); log_product -0.284 (0.097); no_share +1.640 (0.368); mean_ask +1.83 (3.03). Kalshi help center (https://help.kalshi.com/en/articles/13823820-combos): prices come from an RFQ, and 'Longer or more complex combos can have fewer participants willing to quote them, as can less active markets or combos built well before the event starts.'
- Claim: the markup looks bigger in the last hour than 1-8h out, which pulls against #281/#282's late-entry leg savings. Optimize total cost.
- Rule (shadow): log RFQ quotes for the same basket at about 6h/3h/1h; choose the window with the lowest quote per unit of model joint p.
- Measure: kill if the 1h vs 3-6h markup gap is <0.1x over 40 paired baskets, or the 1h total quote is lowest.
- Priority: medium. Verified: help-center text read; numbers scout-computed; not preregistered. No live change off this note.

## scout-2026-12-10-291 — Same-game stacking raises the Kalshi combo RFQ markup on our real fills. With controls for log product, NO share and leg count, each +0.10 of same-game pair share adds about 17% to the markup (coef +1.60, se 0.46, t +3.5; R2 0.525, n=79). The lowest pair-share tercile (median 0.021) paid 1.34x vs 1.91x and 1.76x for the mid and high terciles. #237 found near-tip >=80% legs about independent, so this markup is pure cost: spread legs across games
- Idea: RFQ quoters price assumed correlation between legs; learnkalshi notes that makers "need to estimate how the legs relate (two outcomes in the same game are often correlated...)". #237 found our ≥80% near-tip legs about independent. Check whether same-game stacking raises our markup.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout291_combo_markup_same_game.py.
- Results: research/web_scout/scout291_combo_markup_same_game.py, 79 real filled combos. Same-game pair share = sum over games of C(k,2)/C(n,2), game key = ticker event segment. Distribution: median 0.067 (p25 0.034, p75 0.137); median max legs from one game 3. Terciles (pair share / geo-mean markup / median NO share / median legs): low 0.021 / 1.34 / 0.59 / 28; mid 0.067 / 1.91 / 0.58 / 21; high 0.175 / 1.76 / 0.55 / 32. OLS log markup alone: pair share +0.71 (se 0.63, R2 0.016). With controls: pair share +1.597 (se 0.460, t +3.47), log_product -0.184 (0.026), no_share +0.597 (0.145), n_legs -0.0021 (0.0029); R2 0.525. #237: same-game cross-line corr +0.002 for >=80% near-tip legs.
- Claim: same-game stacking costs about 17% of payout per +0.10 pair share without raising the true joint p.
- Rule (shadow): cap legs per game and minimize pair share at a fixed target; log pair share and markup.
- Measure: kill if the coefficient drops below +0.5 over 150 more fills, or paired quotes differ by <0.1x.
- Priority: high. Verified: scout-computed; not preregistered. No live change off this note.

## scout-2026-12-10-292 — NHL final margins are not independent-Poisson shaped: empty-net goals turn 1-goal leads into 2-3 goal wins. With in-sample team strengths, Poisson overstates underdog +1.5 by about 3.5 pp (0.641 vs 0.606, n=4,084) and understates Over 4.5 in its >=0.80 bucket (0.829 vs 0.870, n=961). Use an ENG-aware margin/total model for NHL spread and total legs under the >=80% rule
- Idea: Poisson score models (models/nhl_situ/analysis.py solve_ma/joint) assume a steady scoring rate. Late goalie pulls break that: PuckAPI (updated 2026-11-18, 19,151 games) reports down-one first pulls conceding an ENG 30.8% in 2010-18 vs 41.2% in 2018-26, with the median down-one pull moving from 1:13 left (2010-11) to 1:58 (2025-26). Schwabish (Oct 7 2026): ENG per game about 0.17 early 2000s, 0.399 in 2024-25, 0.387 in 2025-26. SCH-P10 covered the trend; this note covers the margin-shape error.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout292_nhl_eng_margin.py on data/projection_cache/nhl_situ/team_games.pkl, 4,084 games (2023-24 to Oct 2026), in-sample team strengths.
- Results: final |margin| 1 (incl OT/SO) actual 0.399 vs Poisson 0.453; 2-goal 0.198 vs 0.228; 3+ 0.403 vs 0.320; OT/SO 0.221 vs tie 0.160. Without ENGs the actual 1-goal share is 0.548. Dog +1.5: model 0.641 vs actual 0.606 overall; buckets 0.655/0.614 (n=1,970), 0.720/0.693 (n=1,068). Over 4.5: 0.774/0.805 (n=1,260), 0.829/0.870 for model >=0.80 (n=961). Fav -1.5: understated 1.7-4.5 pp. Of 1,610 favorite 2+ wins, 376 would have been <=1 without the favorite's ENGs.
- Claim: Poisson-priced NHL dog +1.5 legs are too high and overs/fav -1.5 too low; the >=80% filter should use an ENG-aware margin model.
- Rule (shadow): late-game ENG layer or empirical margin-redistribution matrix fit on 2023-24 to 2025-26; no dog +1.5 as >=80% leg off raw Poisson.
- Measure: hold out 2026-27; kill if Poisson's gap on dog +1.5 and Over 4.5 is <1 pp after 300 games, or the corrected model does not cut Brier.
- Priority: high. Verified: scout-computed; pages read; not preregistered. No live change off this note.


## scout-2026-12-10-293 — Books already price the NHL empty-net margin effect; Poisson fit to the same closing ML+total does not. On 1,307 2023-24 games, closing no-vig favorite -1.5 averaged 0.394 vs actual 0.396, while independent Poisson solved from that close's ML and total gave 0.372 (dog +1.5: book 0.606, Poisson 0.628, actual 0.604). Price NHL spread legs from the book puck line (or an ENG-corrected model), never from Poisson/Skellam built on ML+total
- Idea: #292 asked whether books already price the ENG margin effect. games_analysis.pkl has 2023-24 closing no-vig ML, total and puck line, so solve independent Poisson from each close's ML+total (same solver shape as models/nhl_situ/analysis.py solve_ma) and compare its fav -1.5 with the book's.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout293_nhl_pl_book_vs_poisson.py, 1,307 games.
- Results: fav -1.5 book 0.394 / Poisson 0.372 / actual 0.396; dog +1.5 0.606 / 0.628 / 0.604. Buckets (book/Poisson/actual): fav ML 0.50-0.58 n=526 0.335/0.308/0.346; 0.58-0.65 n=385 0.395/0.375/0.371; 0.65+ n=348 0.493/0.478/0.503. Brier 0.2348 book vs 0.2354 Poisson. Fits R17-04's NOT_GO (Skellam from book ML+total for NHL spread).
- Claim: the book puck line is ENG-aware; Poisson/Skellam from ML+total is not. Use the book puck line (or #292's correction) for NHL spread legs; no Poisson dog +1.5 in the >=80% pool.
- Measure: 2026-27 only, Kalshi ask vs book vs Poisson; kill if Poisson dog +1.5 bias <1 pp after 300 games or the book is not better calibrated.
- Priority: medium-high. Verified: scout-computed; not preregistered. No live change off this note.


## scout-2026-12-10-294 — NBA in-season age drift: players aged 22 or under beat their trailing points mean every season (+0.33/+0.56/+0.60 pts, 2023-25) while 31+ players fall short (-0.16/-0.14/-0.10). Books already price the young-player rise, but over-side points props on 31+ players lost 1.4 pp more than the pooled over side (y minus no-vig p -0.030 vs -0.016; -0.034/-0.024/-0.032 by season). Add an age-drift term to trailing-mean projections and lean against 31+ points overs
- Idea: no repo item on rookies or in-season age drift (FACTORS_NBA.md only mentions rookies for opening weeks). Check whether trailing means lag development and whether book props price it.
- Diagnostic (scout-computed, exploratory): research/web_scout/scout294_nba_age_drift.py.
- Results: pts minus trailing EWM (prior min >= 20) for age <=22 +0.33/+0.56/+0.60 (2023/24/25), 31+ -0.16/-0.14/-0.10. Floor hit rate flat by age (0.833-0.842). Book points props, y minus no-vig p: <=22 -0.015, 31+ -0.030, pooled -0.016; 31+ by season -0.034/-0.024/-0.032. Rookies (54, 2024-25) beat trailing means at every stage of the season (no rookie wall).
- Claim: books price young-player growth but over-side points props on 31+ players are about 1.4 pp too rich; trailing-mean models need an age-drift term. No age haircut on floors.
- Measure: fit on 2023-24..2025-26, score 2026-27 only; kill if the 31+ gap is <0.5 pp after 1,500 props or the age term does not cut RMSE.
- Priority: medium-low. Verified: scout-computed; not preregistered. No live change off this note.



## scout-2026-12-10-295 — NBA national-TV games: points-prop overs run worse vs price (mostly date mix?)
- Idea: national-TV games (ESPN/TNT/ABC/NBC/Prime) may draw more public over money on player points, so overs could be overpriced there. Zero prior hits in hypotheses.jsonl for national TV on props.
- Diagnostic: research/web_scout/scout295_nba_national_tv_props.py (.out.txt), 41,805 book points props 2023-24 to 2025-26.
- Results: national over hit 0.447 vs market 0.471, rm -0.024 (se 0.005, n=10,546); non-national rm -0.013 (se 0.003, n=31,259). Mean actual minus line -0.39 vs -0.19. Same for stars and non-stars. By season the national rm is -0.026 / -0.009 / -0.032 (2023/2024/2025). Same-date paired diff only -0.005 (se 0.009, 226 dates). Under legs at p>=0.65 hit 0.716 national vs 0.694 other. No legs at p>=0.80 in this file.
- Claim: a small over-side penalty on national-TV props; probably mostly date/season mix, so the paired test decides it.
- Rule: p_over_adj = p_over_mkt - d_nat*national, with d_nat from same-date paired residuals.
- Measure: fit 2023-26, hold out 2026-27 only. Kill if the paired diff is >= -0.005 or its CI covers 0, or if Brier does not improve.
- Priority: low. Exploratory, my own data.


## scout-2026-12-10-296 — NHL goalie form is noise; use the shrunk long-run sv% of the confirmed starter
- Idea: does a goalie's hot or cold streak carry into his next start, and do totals price it? Zero prior hits in hypotheses.jsonl for goalie sv% form; the model has no goalie-quality term (round2.py lists timestamped GSAx as unavailable).
- Diagnostic: research/web_scout/scout296_nhl_goalie_hot_hand.py (.out.txt). 7,274 starts with 5+ prior starts, 2023-24 to Oct 2026; sv excludes empty-net goals.
- Results: the SA-weighted slope of next-start (sv - shrunk prior) on (last5 - prior) is 0.02, with season slopes -0.04 / -0.06 / +0.08 / -0.01. Next-start sv by form quintile: 0.895 / 0.896 / 0.898 / 0.899 / 0.898. In 2023-24 closes (n=907), p_over is 0.509 to 0.511 across starter-form terciles and the over hit rate is flat or noisy (0.481 / 0.448 / 0.485).
- Claim: ignore streaks; the shrunk long-run sv% (k=600 shots) of the confirmed starter is the goalie input worth testing.
- Rule: goalie_q = 1-(GA_prior+600L)/(SA_prior+600), used as a covariate on opponent expected goals or the totals lambda; last-N form gets weight 0.
- Measure: fit 2023-25, hold out 2026-27. Kill if there is no Brier gain or the coefficient is under 0.3.
- Priority: medium-low. Exploratory, my own data. Side note: team_games coach data only covers Oct-Nov 2023, so coach-change tests are blocked.


## scout-2026-12-10-297 — NFL late-season (wks 15-17) receiving overs run worse vs price
- Idea: late-season props (resting players, cold weather, limited snaps, public overs on playoff pushes) may leave overs overpriced. Closest prior entry is #75 (late-season away favorites, spreads/ML only); none covers props.
- Diagnostic: research/web_scout/scout297_nfl_late_season_props.py (.out.txt), 41,038 book props 2023-25.
- Results: over-side rm by week: -0.008 / -0.003 / -0.007 / +0.005 (wks 1-14 blocks), -0.016 (se 0.007, wks 15-16), -0.032 (se 0.012, wk 17), -0.020 (se 0.014, wk 18). The market over price climbs from 0.485 to 0.495 late. Receiving yards wks 17-18: -0.037 (se 0.013, n=1,560) vs -0.001 in wks 1-16. Receptions -0.026 vs -0.002. Rushing yards unchanged. Week 18 flips by season (-0.064 / +0.025 / -0.054).
- Claim: shade receiving-yards and receptions overs down in weeks 15-17; tilt under legs.
- Rule: p_over_adj = p_over_mkt - d_late, with d_late fit on 2023-25 (raw 0.02-0.035).
- Measure: hold out 2026-27 weeks 15-18. Kill if rm > -0.01, the CI overlaps weeks 1-14, or there is no Brier gain.
- Priority: medium-low, timely (2026 weeks 15-18 start about Dec 13). Exploratory, my own data.


## scout-2026-12-10-298 — NHL SOG props: opponent shot-blocking rate is a null (guard-rail)
- Idea: high-block opponents should suppress SOG, so overs against them might be overpriced. No prior NHL block entry in hypotheses.jsonl.
- Diagnostic: research/web_scout/scout298_nhl_sog_opp_blocks.py (.out.txt), 5,752 book SOG props Nov 2023 to Oct 2026, opponent trailing block share (EWM hl 10, prior games only).
- Results: over-side rm -0.025 / -0.009 / -0.024 (se 0.011) for low/mid/high block terciles, not monotonic. Within opponent SOG-allowed terciles the pattern flips. Season ordering is unstable. Under/over legs at p>=0.65 are too few (n<=13) to read.
- Claim: blocking is already inside opponent SOG allowed and the line; do not add a block feature. The stable effect is the known pooled SOG over-side bias (about -0.02).
- Data gotcha: in nhl_sog_scored.pkl the 'opp' column is numeric (TOI-like), not a team code. Join via gid+team.
- Priority: low. Guard-rail. Exploratory, my own data.


## scout-2026-12-10-299 — NBA Christmas Day props: no holiday over penalty in a thin sample (guard-rail)
- Idea: the biggest public NBA slate may overprice overs. Prior holiday entries cover only CBB (#148, #227, #263).
- Diagnostic: research/web_scout/scout299_nba_christmas_props.py (.out.txt). Only 388 Christmas props across 4 games (2023: 1, 2024: 2, 2025: 1).
- Results: Christmas over-side rm +0.011 (se 0.025) vs -0.019 (se 0.005) for other Dec 15-31 props. By year +0.053 / -0.021 / +0.022. By market, all within 1 se of 0.
- Claim: no evidence for a Christmas adjustment; use the normal calibration on Dec 25 2026.
- Measure: add Dec 25 2026 props. Kill any holiday adjustment unless the pooled gap is beyond ±0.03 with a CI excluding 0.
- Priority: low, timely. Exploratory, my own data. Data gap: the props file is missing most historical Christmas games.

## scout-2026-12-10-300 — NBA former-team games: points and threes overs run worse (first test of #65)
- Idea: #65 said players facing a former team shoot more. Nobody had tested it on our data.
- Diagnostic: research/web_scout/scout300_former_team_props.py (.out.txt). Former team = team the player appeared for in earlier rows of the props file (2023-11 to 2026-04); opponent from gid+team.
- Results (over-side y minus no-vig p, game-clustered se): points -0.089 (se 0.035, n=403) vs base -0.015; threes -0.079 (se 0.037, n=210) vs -0.024; rebounds +0.010 and assists +0.019 (null). Points with >=5 dates for the old team -0.079 (se 0.036). Worst at the old arena (-0.108) and within a year of leaving (-0.105). NHL too thin (n<50).
- Claim: the opposite of #65 for scoring props. Books (or bettors) price a revenge bump that doesn't show up. About 2 sigma, after several cuts, so it is a lead.
- Rule: p_over_adj = p_over_mkt - d_former for NBA points/threes in former-team games (raw extra gap 0.055-0.075, shrink it); tilt toward unders.
- Measure: fit 2023-26, hold out 2026-27. Kill if the extra gap is > -0.02 or the CI covers 0 after 300+ rows.
- Priority: medium-low. Exploratory, my own data.

## scout-2026-12-10-301 — NBA road-trip length: no build-up of the prop over penalty (guard-rail)
- Idea: fatigue builds over a road trip, so late-trip overs would be more overpriced. No NBA trip-length entry existed (#207 is road vs home only).
- Diagnostic: research/web_scout/scout301_nba_road_trip_props.py (.out.txt), 115,238 props 2023-11 to 2026-04. Coverage is partial, so trip index is unknown on 19k away rows.
- Results (over-side rm, game-clustered se): home -0.013; away game 1 -0.026 (se 0.005); game 2 -0.016; game 3 -0.010 (se 0.014); game 4+ -0.024 (se 0.020). Last road game -0.019 vs other away -0.025. Games 3+ by season flip sign.
- Claim: no trip-length feature. #207's road gap sits in the first road game, mostly threes (-0.040 vs home -0.014) and assists (-0.027 vs -0.006).
- Measure: rebuild with a full schedule, hold out 2026-27; keep the null unless games 3+ are 0.02 worse than game 1 with a CI excluding 0.
- Priority: low. Guard-rail. Exploratory, my own data.

## scout-2026-12-10-302 — NBA props vs a back-to-back opponent: the over penalty mostly disappears
- Idea: B2B entries so far cover the player's own team (#170, #201, #207) or ATS (#41, #51). None test the opponent's B2B at the prop level.
- Diagnostic: research/web_scout/scout302_nba_opp_b2b_props.py (.out.txt), 115,238 props 2023-11 to 2026-04; opponent flag from the other team in the same gid.
- Results (over-side rm, game-clustered se): neither on B2B -0.0185 (se 0.0025); opponent B2B only, player rested -0.0060 (se 0.0061, 293 games); own B2B only -0.0278. Same sign all 3 seasons. Strongest for away players (-0.002 vs -0.024) and rebounds/assists.
- Claim: books cut a tired team's own props but don't fully lift the rested side's overs. Gap +1.2 pp, ~1.9 sigma.
- Rule: skip the generic over haircut (or add +d_oppb2b, shrunk) for rested players vs B2B opponents.
- Measure: fit 2023-26, hold out 2026-27; kill if the gap is < +0.005 or the CI covers 0 after 150+ games.
- Priority: medium-low. Exploratory, my own data.
- Correction to #301: #207 already found no road-trip-depth effect on floors, so #301 adds only the main-over view.

## scout-2026-12-10-303 — NHL B2B props: no opponent-B2B lift (#302 is NBA-only); own-B2B SOG overs run ~5 pp worse
- Idea: check whether #302 carries over to NHL and firm up #201's NHL B2B main-over note (2025-26 only).
- Diagnostic: research/web_scout/scout303_nhl_opp_b2b_props.py (.out.txt), 13,935 SOG and points props Nov 2023 to Oct 2026, 282 games.
- Results (over-side rm, game-clustered se): opponent B2B only -0.028 (se 0.018) vs neither -0.0165, no lift. Own B2B SOG -0.0615 (se 0.023, 76 games) vs -0.011, same sign all 4 seasons. Own B2B points null.
- Rule: shave SOG p_over on a skater's own night 2 (raw extra gap ~0.05, shrink to 0.02-0.03). No opponent-B2B term in NHL.
- Measure: hold out Nov 2026 onward; kill if the gap is > -0.015 or the CI covers 0 after 60+ B2B games.
- Priority: medium-low. Exploratory, my own data.

## scout-2026-12-10-304 — NFL props: rest and byes don't move prop calibration (guard-rail)
- Idea: follow #302/#303 to NFL. #158 has a bye worth about +1 point of margin, and #177 covers slots; no entry tests props by bye or opponent rest.
- Diagnostic: research/web_scout/scout304_nfl_bye_props.py (.out.txt), 41,038 props 2023-25, 561 games.
- Results (over-side rm): own rest <=5 +0.005, 6-9 -0.007, 10-12 +0.008, bye -0.010 (se ~0.018-0.020); opponent off a bye -0.026 (se 0.019), sign flips by season. Receptions vs a team off a bye -0.061 (se 0.024) is a lone cell among ~20 cuts.
- Claim: no NFL rest or bye term; keep #177's slot haircut as the only schedule term.
- Priority: low. Guard-rail. Exploratory, my own data.
- Also tried this run: arXiv (no new sports papers) and Crossref 2026 (only social/health betting papers); OpenAlex rate-limited.

## scout-2026-12-10-305 — Props de-vig: keep multiplicative; #283's power method over-shrinks >=0.70 prop legs
- Idea: #283 found power de-vig wins on CBB moneylines. Check it on props, where our >=0.80 legs live.
- Diagnostic: research/web_scout/scout305_props_devig_method.py (.out.txt), all 9 props files, 170k rows.
- Results (favoured-side hit minus p, by fav p bucket): 0.65-0.70 mult +0.018, power -0.003; 0.70-0.80 mult -0.003, power -0.033, additive -0.021; >=0.80 mult -0.004 (se 0.011), power -0.045, additive -0.028. Favoured unders mult +0.018; favoured overs mult -0.014. The mid-range "longshot" look is the known over bias.
- Rule: keep multiplicative for props; correct the side bias with the over/under term; never use power de-vig on >=0.70 prop legs.
- Priority: medium (guard-rail on the >=80% leg rule). Exploratory, my own data.

## scout-2026-12-10-306 — The props under bonus stops below 0.75; big-line high-p unders run under price
- Idea: #305 showed the side bias drives mid-range props. Check whether an under bonus holds in the >=0.80 band.
- Diagnostic: research/web_scout/scout306_props_side_at_high_p.py (.out.txt), 9 props files.
- Results (favoured-under hit minus p): 0.65-0.70 +0.025, 0.70-0.75 +0.016, 0.75-0.80 -0.026 (se 0.013), >=0.80 -0.002 (se 0.012). At >=0.70: lines <=1.5 +0.030 (mostly NHL points, #173) vs lines >1.5 -0.013. NFL receiving-yards unders >=0.70 -0.037 (se 0.016).
- Rule: apply the side term only below p 0.72; no under bonus at >=0.75; guess-sized -0.02 on NFL yardage/receptions unders >=0.70 pending holdout.
- Priority: medium (on >=80% legs; guard-rail). Exploratory, my own data.

## scout-2026-12-10-307 — NBA first game after the All-Star break: overs run ~3.5 pp worse (rust)
- Idea: no prop-level All-Star-break entry exists (#103 is ATS tank/bubble).
- Diagnostic: research/web_scout/scout307_nba_long_rest_props.py (.out.txt), props 2023-26, team rest buckets.
- Results (over-side rm): rest 2 -0.0145; rest 6+ -0.050 (se 0.018, 19 games, almost all February). Feb rest >=6 by season -0.073, -0.040, -0.044. Points -0.071, threes -0.065, assists -0.042; rebounds -0.015 (normal).
- Rule: shave p_over on points/threes/assists in the first post-break game (shrink to ~0.02); no rebounds change.
- Measure: hold out Feb 2027; kill if the extra gap is > -0.015.
- Priority: low-medium (one night a year). Exploratory, my own data; only 18 games.

## scout-2026-12-10-308 — NHL long-rest props: #307 doesn't carry over cleanly (inconclusive, thin data)
- Idea: check #307's post-break rust on NHL, including the Feb 2026 Olympic-break return.
- Diagnostic: research/web_scout/scout308_nhl_long_rest_props.py (.out.txt).
- Results (over-side rm): rest 2 -0.015; rest 4-5 -0.044 (se 0.020, 42 games); 6+ -0.049 (se 0.043, 9 games). The rest 4+ gap flips sign in 2024-25 (+0.049). Only 38 rows come from the Olympic return.
- Claim: no NHL long-rest term; don't port #307. Data gap: only ~350 NHL team-games of props on disk.
- Priority: low. Guard-rail. Exploratory, my own data.

## scout-2026-12-10-309 — NBA props after a huge game: when the book barely raises the line, overs beat the price (under-adjustment)
- Idea: no entry tests a player's previous-game result vs his line as a prop feature (#206 is first game back from absence; #266 is CBB team form). Dup check: grep of research/ for hot hand / previous game / outburst on props found nothing.
- Diagnostic: research/web_scout/scout309_prop_prev_game_outburst.py (.out.txt), all 9 projection_cache *_scored.pkl files, 73,677 rows with a previous game (gap <=10 days NBA/NHL, <=16 NFL). z = (prev actual - prev line)/sqrt(prev line + 1).
- Results (over-side hit minus no-vig p, game-clustered se): NBA normal (|z|<0.75) -0.018 (se 0.003); z 1.5-2.5 -0.024; z>2.5 +0.023 (se 0.012, n=2,021). By season (2023-24/24-25/25-26): z>2.5 -0.000/-0.003/+0.073 vs normal -0.024/-0.016/-0.013.
- Key split: after z>2.5, line raised <1 overs +0.049 (se 0.019, n=836) vs raised >=1 +0.004 (se 0.015). Raised <1 by season +0.021/+0.028/+0.095 (all above normal). Low prev lines +0.032 vs high +0.006. Threes don't follow (-0.032, n=183).
- NHL and NFL: no clean signal (NHL thin; NFL mixed). No rows at fav p >=0.70 on main lines, so the >=80% link runs through model alt-ladder legs.
- Rule (to test): for NBA points/rebounds/assists, when last game z>2.5 and the new line is <1 above the old one, add about +0.02 to p_over (guess, shrunk from +0.05 to +0.07 vs normal); none for threes, NHL, NFL.
- Measure: first check whether our model cal_p already carries this (cal_p hit-minus-p on the same cut). Hold out 2026-27; kill if the over-side gap vs normal is < +0.015 after 300+ cases or the CI covers 0.
- Priority: low-medium. Exploratory, my own data; one season does most of the work.
- Also tried this run: arXiv and OpenAlex rate-limited (429); Firecrawl paper search (5 queries) returned only papers already logged (Guan & Zhou, Moshrefi, Yushkov, LOPMM, Whitrow, Watts copula).


## scout-2026-12-10-310 — #309 check: the raw NB projection already lifts p_over after a huge game; don't stack a #309 term
- Idea: #309 asked whether our model already carries the post-outburst over lift. Test on the same cut with the projection_cache model columns (nb, poisson, empirical).
- Diagnostic: research/web_scout/scout310_outburst_model_check.py (.out.txt), nba_*_scored.pkl.
- Results (hit minus p_over): z>2.5 & line raised <1, market_p +0.049 (se 0.019, n=836) but nb +0.016 (se 0.019), vs nb +0.035 (se 0.004) on normal games. Poisson -0.049 and empirical -0.036 on the cut (both near or above their normal levels). nb minus market p_over: cut +0.036 vs normal -0.052; mu minus line: cut +1.09 vs normal -0.12. So the EWM projection already moves toward the over, slightly more than its normal baseline would need.
- Side note: raw nb >=0.70 overs hit -0.16 to -0.17 below nb in every cut (n=653 normal, 1,367 all), so the high-p overconfidence is general and not outburst-specific (the calibrator's job, not a new term).
- Rule: no #309 additive term on top of model p. #309 stays only as a market-anchor note: where the final p leans on market_p (blend or anchor), the model-vs-market gap in this cut is real and shouldn't be shrunk away.
- Measure: in 2026-27, check cal_p hit-minus-p on the #309 cut; kill the market-anchor note if cal_p is within ±0.015 there after 300+ cases.
- Priority: low (guard-rail; downgrades #309). Exploratory, my own data.


## scout-2026-12-10-311 — Daylight-saving switches don't move prop calibration (guard-rail null; NHL spring-forward is a thin watch item)
- Idea: no entry tests DST transitions (grep of research/ for daylight saving / spring forward / DST found none). DST costs an hour of sleep in March, which could hurt performance like the circadian travel effects (#207, Leota et al. eastward jet lag).
- Diagnostic: research/web_scout/scout311_dst_props.py (.out.txt), all 9 projection_cache *_scored.pkl files. Day 0-2 after each switch vs a control window (-21..-1 and +7..+28 days). Switches: spring 2024-03-10, 2025-03-09, 2026-03-08; fall 2023-11-05, 2024-11-03, 2025-11-02.
- Results (over-side hit minus no-vig p): NBA spring day 0-2 -0.011 (se 0.015, 24 games) vs control -0.018; fall -0.007 vs -0.010. NFL fall-back Sunday -0.014 (se 0.020, 29 games) vs -0.005. NHL spring day 0-2 -0.069 (se 0.033, 6 games) vs -0.015, negative all 3 years (-0.030, -0.073, -0.108), but only 2 games a year.
- Claim: no DST term for NBA or NFL props. NHL spring-forward overs is only a watch item (6 games).
- Measure: check NHL props in the 3 days after Mar 14 2027. Revisit only if it is negative again by more than 0.03.
- Priority: low. Guard-rail. Exploratory, my own data.
- Lit search (Firecrawl papers, 1 query) found circadian/jet-lag papers (Roy & Forest; Leota et al.; Ozdalyan et al.) but nothing on DST in pro sports.


## scout-2026-12-10-312 — NBA props vs an opponent on its 3rd game in 4 nights: overs lose their usual penalty (threes most), even when the opponent is not on a B2B
- Idea: 3-in-4 sits only in ideas/IDEAS.md (IDEA-2026-11-30-88, game totals/alt variance, untested); no scout entry tests it on props. #302 covered a rested player vs a B2B opponent. This splits schedule load from the B2B itself.
- Diagnostic: research/web_scout/scout312_nba_schedule_density_props.py (.out.txt). Full team schedule rebuilt from nba_points_predictions.pkl (3,701 games, about 1,232 a season 2023-26), merged onto 4 NBA props files (about 115k rows).
- Own schedule: null. 3-in-4 not B2B -0.014 vs normal -0.017; 4-in-6 -0.019 vs -0.018. B2B -0.026 to -0.029.
- Opponent schedule (over-side hit minus no-vig p): opp 3-in-4 not B2B (games at d-3, d-2, d) -0.004 (se 0.006, 322 games) vs opp normal -0.023 (se 0.003). Opp B2B and 3-in-4 -0.008; opp B2B only (not 3-in-4) -0.020 (se 0.011, 97 games). By season: +0.004/-0.014/-0.003 vs -0.029/-0.019/-0.022, the same sign all 3 years. By market: threes +0.009 vs -0.032, points -0.001 vs -0.020, assists -0.001 vs -0.019; rebounds -0.021 vs -0.024 (no lift).
- Claim: the opponent's schedule load, not the B2B as such, removes the over penalty. #302's opp-B2B lift is mostly its 3-in-4 cases.
- Rule (to test): vs an opponent on 3-in-4, drop the usual over-side haircut for points/assists/threes (about +0.02 on p_over, shrink to +0.01-0.015). No change for rebounds or for the player's own 3-in-4.
- Measure: first check whether model cal_p already has an opp-rest term. Hold out 2026-27; kill if the opp 3-in-4 vs normal gap is under +0.01 or the CI covers 0 after 150+ games.
- Priority: low-medium. Exploratory, my own data.


## scout-2026-12-10-313 — NHL check of #312 (opponent on 3-in-4): same direction, too noisy to use
- Idea: boundary test of #312 (NBA overs lose their penalty vs an opponent on 3-in-4) on NHL.
- Diagnostic: research/web_scout/scout313_nhl_opp_3in4_props.py (.out.txt). Full NHL schedule from nhl_{sog,points}_predictions.pkl (about 1,312 games a season), merged onto nhl_{sog,points}_scored.pkl (13,935 rows).
- Results (over-side hit minus no-vig p): opp 3-in-4 not B2B +0.007 (se 0.019, 62 games) vs opp normal -0.022 (se 0.006). Opp B2B -0.032 (se 0.015, 95 games; no lift, consistent with #303). Own 3-in-4 -0.012 vs -0.021. Opp 3-in-4 (any) by season: +0.028/-0.003/-0.042/-0.006 vs -0.029/-0.014/-0.031/-0.016 (2025-26 flips). SOG -0.008 vs -0.021; points -0.012 vs -0.023.
- Claim: no NHL opp-3-in-4 term. The direction matches #312 but the CI is wide and one season flips. Recheck in the 2026-27 holdout only as part of #312's NBA test.
- Priority: low. Guard-rail. Exploratory, my own data (NHL prop coverage is only about 350 games).


## scout-2026-12-10-314 — NBA prop overs run worst in January (all 3 seasons): give the market anchor a month term before Jan 1
- Idea: #188 found kalshi_alt alt floors about 1-1.5 pp more overconfident in Dec-Jan, and #195 said that isn't inherited from the main-line over bias overall. No entry checks the book main-line over bias by calendar month. Prompted by Sportico (Lev Akabas, Nov 17 2026, "NBA Officiating Bends Toward Defense, but for How Long?"). Verified quotes: "the 2-point foul rate through just under a month is down from 17.8% to 16.9%"; teams at "114.2 points per 100 possessions ... down from 115.7 in the first month of last season"; "several years of evidence suggest officiating points of emphasis fade over the course of the season"; non-charging offensive fouls fell from "1.96" in week 1 to "1.41" in week 4.
- Diagnostic: research/web_scout/scout314_nba_props_by_month.py (.out.txt), 4 NBA props files 2023-26, about 115k rows.
- Results (over-side hit minus no-vig p, game-clustered se), pooled: ALL Oct-Dec -0.014 (se 0.004), Jan -0.029 (se 0.005), Feb-Apr -0.018 (se 0.003). Jan is the worst phase in each season: -0.035/-0.027/-0.025 vs Oct-Dec -0.013/-0.017/-0.011. By market, Jan vs Oct-Dec: points -0.034 vs -0.009, threes -0.037 vs -0.021, rebounds -0.029 vs -0.018; assists flat (-0.012 vs -0.010).
- Claim: the market's over penalty about doubles in January, so a month-flat over correction under-corrects in January and over-corrects in Oct-Dec. Mechanism unknown; guesses: mid-season injury and rest load, the fading points of emphasis changing foul rates, and cold-shooting stretches.
- Rule (to test): add a phase term to the props over/under correction. Jan about -0.015 extra on p_over for points/threes/rebounds (shrunk), Oct-Dec about +0.004, Feb-Apr 0. No assists change.
- Measure: hold out Jan 2027 only (fit on 2023-26). Kill if the Jan minus Oct-Dec gap is above -0.008 or the CI covers 0 after 2,000+ props. Also recheck #188's Dec-Jan alt-floor gap with this term applied.
- Priority: medium (time-sensitive: Jan starts in 3 weeks; it touches >=0.80 over legs in January). Exploratory, my own data plus a practitioner article.


## scout-2026-12-10-315 — #314's January over penalty is NBA-only, and it covers all of January (switch on Jan 1)
- Idea: boundary and timing test of #314.
- Diagnostic: research/web_scout/scout315_props_month_nhl_nfl.py (.out.txt), all 9 props files.
- NBA timing (over-side hit minus no-vig p, pooled 2023-26): Dec 1-24 -0.017, Dec 25-31 -0.016, Jan 1-10 -0.032 (se 0.009), Jan 11-20 -0.026, Jan 21-31 -0.028, Feb 1-14 -0.019. The step starts right at Jan 1 and lasts the whole month.
- NHL: Jan -0.005 (se 0.016) is one of the best months, so no Jan effect. Nov is the worst at -0.059 (se 0.018, 47 games; -0.095/-0.042/-0.026 by season), but that's thin and Nov is over.
- NFL: flat Sep-Dec (-0.003 to -0.014). Jan -0.020 (se 0.025, 27 games) is noisy and flips sign by season.
- Claim: apply #314's January term to NBA only, from Jan 1 to Jan 31; no NHL or NFL month term. NHL November overs is a watch item for Nov 2027.
- Priority: low (guard-rail on #314's scope). Exploratory, my own data.


## scout-2026-12-10-316 — #314 mechanism: the NBA January over penalty is not roster absences or schedule; it's a flat month shift, biggest on high lines (stars)
- Idea: if #314 came from more injuries or B2Bs in January, the fix should key on those, not on the month.
- Diagnostic: research/web_scout/scout316_jan_mechanism.py (.out.txt), 4 NBA props files 2023-26.
- Composition: January actually has fewer prior rotation absences (1.24 vs 1.37 Oct-Dec) and fewer B2Bs (13.6% vs 15.4%), with the same starter share. Reweighting Oct-Dec to January's mix of absences, starter and B2B leaves it at -0.014 vs January's -0.029, so composition explains none of the gap.
- Jan vs Oct-Dec in every slice (over-side hit minus no-vig p): absences 0 -0.026 vs -0.009; absences 3+ -0.039 vs -0.023; starters -0.026 vs -0.009; bench -0.035 vs -0.025; B2B -0.040 vs -0.028; home -0.019 vs -0.007; away -0.038 vs -0.020. Top-third lines -0.036 vs -0.011 (se 0.009); bottom-third -0.021 vs -0.007.
- Claim: use a plain January term, not an absences or schedule proxy. Size it larger on high lines (top third about -0.02 extra, bottom third about -0.01, shrunk guesses).
- Measure: same Jan 2027 holdout as #314; also check the top vs bottom line-third split.
- Priority: low-medium (refines #314). Exploratory, my own data.


## scout-2026-12-10-317 — NHL rink (scorekeeper) shot-count bias: weak and unstable now, no SOG prop signal (guard-rail null)
- Idea: hockey analysts have long said some arenas' scorers inflate or deflate shot counts. No scout entry tests a rink factor on SOG props (team_feats has an unused rink_sog column; codex's "scorekeeper props" lane is NBA-only and ungraded).
- Diagnostic: research/web_scout/scout317_nhl_rink_sog.py (.out.txt). Rink factor = a team's home-game total SOG divided by its road-game total SOG (team_games.pkl, about 1,312 games a season). The prior season's factor is applied to nhl_sog_scored.pkl props (4,958 rows with a prior factor).
- Persistence: the rink factor sd is about 0.035-0.041 a season, but its year-to-year correlation is only 0.03 to 0.27 (2023 to 2025-26 pairs), so it's mostly noise.
- SOG over-side hit minus no-vig p by prior-season rink tercile: low -0.020 (se 0.012), mid -0.008, high -0.032 (se 0.013). Not monotone, and high minus low flips by season (-0.008/+0.006/-0.010). Home and away skaters in high rinks are similar.
- Claim: no rink term for SOG props. Books (or the noise) leave nothing to take.
- Priority: low. Guard-rail. Exploratory, my own data.



## scout-2026-12-10-318 — Kalshi traded volume: final volume is an outcome leak; pre-tip volume is a null (guard-rail)
- Idea: arXiv 2612.15568 ("How Efficient Are Prediction Markets? Evidence from 766 Million Polymarket Trades") says "calibration errors concentrate in thin contracts" and that a count-weighted reverse favourite-longshot gap at 0.90-0.95 "completely reverses under volume weighting". #268 noted Kalshi volume was not logged. Abstract read via arXiv API.
- Diagnostics: research/web_scout/scout318_kalshi_volume_calibration.py (final market volume, public Kalshi markets API) and scout318b_kalshi_prevolume.py (only hourly-candle volume ending before our snapshot). 6,162 settled near-tip (<=3h) legs with mid >=0.75, Dec 2-9, within-market volume terciles, game-clustered se.
- Final volume (leaky): thin +8.1 pp hit-mid (se 0.3), mid +3.8, thick -10.2 (se 1.3); volume-weighted -18.5 vs count-weighted +0.6. Same sign in every market. Cause: legs that get close or lose draw heavy in-play trading, so final volume encodes the outcome.
- Pre-snapshot volume (leak-free): thin +1.5 (se 0.9), mid +0.1, thick +0.2 (se 0.8); zero pre-volume legs (45% of all) +0.7 vs some volume +0.5. No per-market pattern holds. The Polymarket thin-contract effect doesn't show in our legs.
- Rule: never use Kalshi volume_fp / open_interest_fp read after tip as a feature, filter or backtest key. Only candle volume with end_period_ts <= decision time is allowed. No volume term in leg selection.
- Measure: revive pre-tip volume only if 3,000+ new legs give a thin minus thick gap >=2 pp (cl se <=0.8).
- Priority: medium as a guard-rail (a settled-volume feature would backtest as a big edge and lose live). Exploratory, my own computation.


## scout-2026-12-10-319 — Pre-tip Kalshi trade direction (last trade vs mid) is not a leg key; mid stays the best reference (exploratory null)
- Idea: logged last-trade / whale-flow ideas (#12, #44, #110, VPIN #138) were never tested on our legs. Hourly candles (public Kalshi API) give the last trade and VWAP before our snapshot.
- Diagnostic: research/web_scout/scout319_kalshi_last_trade_flow.py (.out.txt). 3,415 settled near-tip (<=3h) legs with mid >=0.75 and at least one trade before the snapshot (Dec 2-9). Side-adjusted last trade minus snapshot mid, game-clustered se.
- Last trade minus mid bins (<=-2c, -2..-0.5c, +-0.5c, +0.5..+2c, >=+2c): hit-mid -0.8 / +1.4 / -0.9 / +1.8 / -3.5 pp (cl se 1.8 / 0.9 / 1.5 / 1.0 / 2.2). Not monotone. VWAP bins: -0.3 to +0.8, flat. Last trade within 2h: >=+1c +2.8 (se 1.6) vs <=-1c +0.1, but the >=+2c bin goes the other way. Per-market splits are noisy and flip sign.
- Reference price: Brier mid 0.10700, last trade 0.10760, pre-VWAP 0.10811, 50/50 blend 0.10719. The mid wins.
- Claim: no flow or last-trade term; keep the snapshot mid as the reference for >=80% leg checks. A real whale/VPIN test needs trade-level prints with taker side, which we don't log.
- Priority: low (guard-rail). Exploratory, my own computation.


## scout-2026-12-10-320 — CBB rivalry proxy (annual non-conference series) is priced; no rivalry term (exploratory null)
- Source: Justin Cox (2026), "Can we throw out the record books? the effects of rivalry on market efficiency in college football betting markets", Journal of Economics and Finance, doi 10.1007/s12197-026-09786-6 (abstract via Crossref). Quotes: "rivalry games are associated with a lower probability that the favored team covers the spread"; "the impact of rivalry is influenced by conference characteristics, particularly in matchups involving non-Power Five teams"; "closing spreads mostly appear to incorporate rivalry dynamics". The only earlier entry (#07) is CFB final-Saturday only; CBB was untested.
- Diagnostic: research/web_scout/scout320_cbb_rivalry_series.py (.out.txt). Proxy: cross-conference pairs that met exactly once in each of 2024, 2025 and 2026 (191 pairs, e.g. Iowa-Iowa State, Florida-Florida State, Georgia-Georgia Tech, Colorado-Colorado State). Favorite residual vs the close.
- Train 2024-26: annual series fav resid -0.51 (se 0.47, n=573) vs other non-con -0.03; spread-matched gap -0.37. Close spreads (<=6): annual -1.60 (se 0.67, covers 43.0%, n=271) vs other non-con -0.69 (se 0.25) and conference -0.53. Spreads >6: +0.46 vs +0.38. Totals in annual series +1.33 (se 0.67).
- Holdout 2026-27 so far: annual +0.02 (n=88) vs other non-con -0.65; close spreads -1.07 (n=49) vs -1.54; totals +0.07. The train lean reverses.
- Claim: no rivalry adjustment for CBB spreads or totals, matching the paper's conclusion that closes mostly price rivalry.
- Priority: low (guard-rail). Exploratory, my own computation.


## scout-2026-12-10-321 — CBB conference newcomers: their conference games run over the close, mostly later in conference play (exploratory)
- Idea: no entry tests teams in their first season in a new conference (realignment was mentioned only for travel, #145). games.parquet carries each game's conferences, so a team whose modal conference differs from last season is a newcomer (16 / 21 / 5 team-seasons in 2024 / 2025 / 2026; 27 in 2026-27).
- Diagnostic: research/web_scout/scout321_cbb_conf_newcomers.py (.out.txt). Conference games only, residual vs close.
- Totals: newcomer games minus incumbent-only games +0.74 (2024, n=260), +1.68 (2025, n=407), +1.16 (2026, n=102); same sign in all 3. By phase: conference games 7+ +2.95 (se 0.71, n=534) vs others +0.64, gap +2.31; games 1-6 -0.49 (se 1.12) vs +0.46, gap -0.96.
- Spreads: newcomer vs incumbent resid -0.77 (se 0.52, n=472); laying points -1.26 (se 0.79, covers 44.7%); getting points -0.36. Season 2025 -1.08 but 2026 +0.37, so no spread term yet.
- Claim (shadow): add about +1 pt to the mean total for conference games with a first-year member from conference game 7 on (shrunk guess). Mechanism is a guess (unfamiliar opponents, less scouting).
- Measure: 2026-27 holdout on the 27 newcomers; kill if gap < +0.5 pt after 300+ games or the 7+ vs 1-6 split doesn't hold.
- Priority: medium-low, timely. Exploratory, my own data. Not a live change.


## scout-2026-12-10-322 — #321's newcomer over lean survives a same-conference, same-season control (smaller: +1.1 overall, +1.7 in games 7+)
- Idea: #321 compared newcomer games with all incumbent-only games, so newcomer-heavy conferences scoring more could explain it. Also check whether games 7+ are just conference tournaments.
- Diagnostic: research/web_scout/scout322_cbb_newcomer_confound.py (.out.txt). 18 conference-seasons (2024-26) with at least 15 newcomer and 15 incumbent-only games. Total residual vs close, gap weighted by newcomer games.
- Within conference-season gaps: all +1.10 (769 vs 1,587 games); games 1-6 -0.33; games 7+ regular season +1.67 (469 vs 974); conference tournament (neutral, March) +1.99 (n=65, noisy). 11 of 18 conference-seasons are positive, and per-season gaps range from -10.2 to +10.6 (small cells).
- Claim: keep the #321 shadow term but cut it to about +0.8 pt (shrunk guess) for regular-season conference games with a first-year member from game 7 on.
- Measure: 2026-27 holdout within conference-season; kill if the 7+ gap is < +0.4 after 300+ games or under half of conference-seasons are positive.
- Priority: medium-low. Exploratory, my own data. Not a live change.


## scout-2026-12-10-323 — Why #321/#322 happen: newcomer games score like any other conference game, but the close is set ~1.3 pts lower (efficiency, not pace)
- Idea: find out whether the newcomer over lean comes from pace or from efficiency, and whether the market or the games are the odd part.
- Diagnostic: research/web_scout/scout323_cbb_newcomer_pace.py (.out.txt). Same 18 conference-seasons as #322. Leave-one-out team-season averages give each game's expected possessions and points per possession. Gaps are newcomer minus incumbent-only games in the same conference-season.
- All games: vs close +1.09, raw points -0.06, possessions -0.42, pts per 100 poss +1.77. Games 7+: vs close +1.78, raw points +0.39, possessions -0.34, pts/100 +2.39. Games 1-6: -0.33 / -0.89 / -0.55 / +0.43.
- Reading: newcomer games score the same raw points as other games in their conference, but books set their totals about 1.2-1.4 pts lower (raw minus vs-close), maybe from old-conference ratings (a guess). Tempo is a bit slower, so the extra scoring is efficiency.
- Claim: put any #322 term on the efficiency side of the total model, never on pace. Size stays about +0.8 pt for games 7+ (shadow only).
- Measure: 2026-27 holdout; kill if the close gap closes or raw points stop matching.
- Priority: low-medium. Exploratory, my own data.


## scout-2026-12-10-324 — NBA traded players' props are not underpriced on the new team (first test of #66; null)
- Idea: #66 said in-season-traded players' props are underpriced for their first ~10 games on the new team. It was never tested (#300 only tested former-team games).
- Diagnostic: research/web_scout/scout324_nba_traded_players_props.py (.out.txt). A team change is a player's team differing from his previous prop row's team within the same season. 119 moves (37 / 41 / 41 in 2023-24 / 2024-25 / 2025-26).
- Over-side hit minus no-vig p: baseline -0.018 (se 0.002). New team games 1-5 -0.034 (se 0.015), games 6-10 -0.011 (se 0.021), 11+ -0.039. Before the move these players ran -0.041 (se 0.009). By market (new-team games 1-10 vs baseline): points -0.017 vs -0.016, rebounds -0.024 vs -0.021, assists -0.047 vs -0.013, threes -0.021 vs -0.024. Every season was negative (-0.030 / -0.018 / -0.029).
- Model note: our raw NB under-projects new-team games 1-5 a bit more than usual (hit minus nb +0.070 vs +0.047).
- Claim: no over bonus for newly traded players. In new-team games 1-5, lean on the market anchor over the raw NB. Close #66 for NBA.
- Priority: low (guard-rail; trade season starts Dec 15). Exploratory, my own data.

## scout-2026-12-10-325 — CBB MTE/holiday-tournament fatigue: totals go slightly over, not under (exploratory)
- **Claim:** Neutral Nov-Dec games where both teams are on their 2nd+ game in ~2 days close lower (avg 145.3 vs 147.7 when both rested) but land slightly over the close. Fatigue-under looks overpriced.
- **Numbers (computed):** train 2024-26 both-2nd+ n=437 resid +1.06 (se 0.79) vs both rested +0.19 (se 0.70); 3rd game in ~4 days n=145 +1.85 (se 1.32). Seasons: +0.55 / +0.59 / +2.41 / 2027-to-date +3.68 (n=116, se 1.49). Tired-vs-rested ATS too few (n=67, -0.10).
- **Rule/test:** lean over or small + totals term; holdout 2026-27 incl. Dec 20-25 events; kill if residual <= +0.5 or not above rested.
- **Expected:** guess +0.5 to +1.5 pts; weak (t~1.3). Priority low-medium.
- **Source:** script research/web_scout/scout325_cbb_mte_fatigue.py (+ .out.txt). Exploratory.

## scout-2026-12-11-326 — CBB exam-week under (#59) null; holiday-break non-conf overs (exploratory)
- **#59 test:** non-conf games Dec 6-20 train 2024-26 n=1308 totals resid +0.98 (se 0.45), efficiency up vs Nov 15-Dec 5 (+0.34, n=2582). No exam-week under.
- **Side finding:** Dec 21-Jan 10 non-conf n=584 resid +1.54 (se 0.66), over 54.5%, home ATS +0.95; seasons +1.82 / +0.60 / +2.47.
- **Test:** clean holdout = 2026-27 break window (0 games yet). Kill over if <= +0.5, home lean if <= +0.3.
- **Expected:** guess +0.5 to +1.5 pts; weak. Priority medium (timely). Script research/web_scout/scout326_cbb_exam_window.py. Exploratory.


## scout-2026-12-11-327 — CBB: when books disagree on the closing total by 3+ points, games run over the median (+2.4) and land near the highest book (exploratory, 1 season)
- **Idea:** cross-book disagreement on totals was never tested. If books split, which side is right, and are cushion legs riskier?
- **Diagnostic:** research/web_scout/scout327_cbb_book_dispersion.py (.out.txt). Per-book ESPN closes (data/cbb/closing_all_books.parquet, live/accuscore rows dropped), games with 4+ books. Only 2023-24 has that (n=5,401).
- **Numbers (computed):** resid vs median total by book range: <0.5 -0.10 (n=146); 0.5-1.5 +0.84 (se 0.37); 1.5-3 +0.66 (se 0.33); >=3 +2.42 (se 0.60, n=795). Wide-range games: actual minus max book +0.71, minus min book +4.41. Under median+10 hits 0.677 wide vs 0.72-0.75. Holds Nov-Dec (+2.72 vs +1.02) and Jan-Apr (+2.11 vs +0.55). Mean-minus-median skew and DraftKings direction: null. Spreads: null.
- **Claim/rule:** range >= 3 -> use the max book total as the reference (or median + ~1.5, guess); skip under/under-cushion legs at the >=80% floor; lean over.
- **Test:** holdout 2026-27 per-book closes; kill if the wide-minus-agree gap < +0.8 after 300+ wide games or under-cushion gap < 2 pp.
- **Expected:** guess +1 to +1.5 pts after shrink. Priority medium. Exploratory, single season.



## scout-2026-12-11-328 — CBB open-to-close moves add nothing beyond the close (guard-rail null; tiny spread steam over-reaction)
- **Idea:** never tested in CBB: does the close under- or over-react to the open-to-close move, and are cushion legs riskier after big moves?
- **Diagnostic:** research/web_scout/scout328_cbb_open_close_moves.py (.out.txt). ESPN core odds raw (open/close per provider; DK preferred). Train 2024-26 n=16,883 totals; holdout 2027 n=1,715.
- **Totals:** resid vs close by move: <=-4 +0.79, -4..-1.5 +0.66, flat +0.68, 1.5..4 +0.94, >4 +0.58 (se 0.17-0.74). Slope +0.028, flipping by season (-0.23/+0.10/+0.15). Under close+10 0.717-0.736 across buckets. Holdout slope -0.155 (noisy).
- **Spreads:** steamed team slightly worse vs close (slope +0.109 train, +0.068 holdout); -2..-0.5 bucket -0.37 (se 0.19). Too small to bet.
- **Rule:** no move feature in CBB totals or the cushion gate; the close stays the reference. Spread steam fade shadow only.
- **Note:** 2027 raw is mostly one provider per game, so #327's multi-book holdout needs a new per-book capture.
- Priority low (guard-rail). Exploratory.



## scout-2026-12-11-329 — CBB team "volatility" doesn't persist; no per-team sigma for cushion legs (guard-rail null)
- **Idea:** #181 found NBA player volatility matters for floors. Do some CBB teams play persistently wider games vs the close (3-point-heavy, chaotic), so cushion legs need a team sigma?
- **Diagnostic:** research/web_scout/scout329_cbb_team_volatility.py (.out.txt). Residual vs close per team; trailing same-season mean squared residual shrunk to league (k=10); game sigma = mean of both teams.
- **Persistence:** odd/even games team-season sd corr +0.081 totals, +0.044 margins (n=1,091); season to season +0.005 / +0.089 (n=726).
- **Cushions (train n=12,194):** totals pred sd 14.95/16.38/18.18 vs actual 15.85/16.72/16.92; under close+10 0.742/0.724/0.719, over close-10 0.740/0.748/0.742. Margins pred 10.27-12.29 vs actual 10.87-11.31; dog +10 0.814/0.822/0.806.
- **Rule:** no per-team sigma; keep the pooled sigma. Holdout recheck late Dec when teams have 15+ games.
- Priority low (guard-rail). Exploratory.



## scout-2026-12-11-330 — NFL props in divisional games and rematches: no adjustment (guard-rail null)
- **Idea:** the library tested divisional rematches only on game totals (L02, rejected). Do props behave differently when the teams know each other?
- **Diagnostic:** research/web_scout/scout330_nfl_divisional_props.py (.out.txt). quotes_nfl.pkl 2023-25, modal lines, book-consensus no-vig p; game-clustered se.
- **Numbers:** over hit-p non-div -0.0107 (se 0.0057, 361 games); div -0.0034 (se 0.0077, 200); 1st meeting +0.0002; rematch -0.0109 (se 0.0129, 70). Season gaps flip; rush yds rematch -0.045 (se 0.026) is the only large cell, within noise.
- **Rule:** no divisional/rematch term for NFL prop legs. Holdout when the 2026-27 props are on disk.
- Priority low. Exploratory null.



## scout-2026-12-11-331 — First test of SCH-P10: NHL goalie pulls are not trending earlier and EN goals are not rising (null)
- **Idea:** SCH-P10 (logged Nov 28, never tested): if pulls keep moving earlier, EN goals rise and books anchored on old rates underprice favorite -1.5 and overs.
- **Diagnostic:** research/web_scout/scout331_nhl_pull_trend.py (.out.txt), team_games.pkl 2023-24 to 2026-27 (to Oct 20).
- **Numbers:** mean pull length when pulled 94.8 / 95.8 / 98.0 s (median 90 / 89 / 87); 2026-27 100.9 (n=148 games). EN goals/game 0.341 / 0.399 / 0.387 / 0.311. ENG -1.5 flips (win by exactly 2 with an ENG) 11.7% / 14.9% / 13.0% / 11.5% of games. A one-time step up in 2024-25, no trend.
- **Rule:** no EN trend term; use the book puck line (#293) or a pooled 2024-26 EN rate (~0.39/game). Don't shade fav -1.5 up.
- **Kill/revisit:** if 2026-27 EN/game ends >= 0.45 or flips >= 16% over 800+ games.
- Priority low-medium. Exploratory; pull-length buckets endogenous, not used.



## scout-2026-12-11-332 — Kalshi combo markup is ~1.26x higher on fills at or after 4 pm PT (first test of SCH-P12; exploratory)
- **Idea:** SCH-P12 said combo markups rise in high-retail-demand windows. It was never tested on our fills.
- **Diagnostic:** research/web_scout/scout332_combo_markup_by_time.py (.out.txt). 80 real filled combos Nov 29-Dec 10; markup = fill price / product of leg side_asks.
- **Numbers:** geo-mean markup by fill hour PT: before noon 1.66 (n=14), 12-4 pm 1.35 (n=33), 4 pm+ 1.99 (n=33). OLS with log product, NO share and legs: evening +0.23 (se 0.087, t +2.7); with fill-date fixed effects +0.231 (t +2.66). Higher on all 4 dates with both: 1.43 vs 0.99, 1.73 vs 1.38, 2.55 vs 1.74, 1.87 vs 1.11. Weekend/NFL untestable (2 weekend fills, no NFL legs).
- **Caveat:** probably overlaps #290 (last hour before first tip costs more).
- **Rule (test only):** fill the grid 12-4 pm PT after the injury recheck; re-quote the same combo in the evening to compare. Judge on total cost (markup x asks).
- **Kill:** evening coef < +0.08 or t < 1 after 60 more fills. Priority medium-high. Exploratory.



## scout-2026-12-11-333 — The combo markup premium is about clock time (4 pm PT+), not lead to tip: #290's lead effect disappears once evening is controlled
- **Idea:** #332 flagged evening fills, #290 flagged the last hour before tip; they're correlated (corr -0.525). Which one is it?
- **Diagnostic:** research/web_scout/scout333_combo_evening_vs_lead.py (.out.txt). 51 fills with fill time and earliest tip; #289 controls.
- **Numbers:** evening alone +0.404 (t +3.76, R2 0.652); lead alone -0.062/h (t -1.89, R2 0.578); both: evening +0.446 (t +3.14), lead +0.018 (t +0.46). Cells: daytime <=1h to tip 1.36 (n=12), daytime 1h+ 1.54 (n=24), evening <=1h 2.33 (n=15).
- **Rule (test only):** for evening slates, fill before 4 pm PT; near-tip daytime fills are fine. Judge on total cost.
- **Kill:** evening coef < +0.10 with both terms, or lead t < -2, after 60+ new fills. Priority medium-high. Exploratory.



## scout-2026-12-11-334 — First test of SCH-P03: re-requesting the same Kalshi combo moves the best quote a bit, but the first quote is usually already the best
- **Idea:** SCH-P03 (logged Nov 28, never tested on data): quotes for the same combo vary request to request, so re-requesting and taking the best could lower cost.
- **Diagnostic:** research/web_scout/scout334_rfq_requote_variance.py (.out.txt), on research/bankroll_scaling/safe_leg_requote_log.jsonl (read-only).
- **Numbers:** 159 unique best quotes; 20 combos (same mve ticker) quoted 2+ times, 25 re-quote pairs, best YES price changed in 15 of them. Spread between the highest and lowest best quote within a combo: median log 0.095 (~10%), mean 0.155, max 0.916. But the first quote was already the cheapest in 65% of combos; average saving from taking the best of all re-quotes vs the first one: log 0.037 (~3.7%). Last vs first: 7 cheaper, 6 pricier (no drift). Sub-0.2c combos are tick-bound (mean spread 0.092 vs 0.198 for 0.2c-2c).
- **Side read (confounded, not a rule):** more quoting makers goes with lower raw markup (2 makers geo 2.74x, 7+ makers about 0.95-0.99x, n=57), but those are small, safe combos; with log leg-product as a control the maker-count coefficient flips to +0.10 (t +2.1).
- **Rule (test only):** one re-request is fine when it costs nothing, but don't build a re-quote loop expecting much; the expected saving (~4%) is far smaller than the time-of-day effect in #332/#333 (evening ~+0.23-0.45 log).
- **Kill/revisit:** prospective log of 2-3 re-quotes, 60s+ apart, on 40+ combos; keep re-quoting only if mean saving is >= 8%.
- Priority low-medium. Exploratory; n=20 combos, minutes apart, mostly one night.


## scout-2026-12-11-335 — Hierarchical (graph-regularized) recalibration of cal_p: a small walk-forward gain that is all CBB (exploratory)
- **Idea:** Kei et al. 2026 (arXiv 2612.17083, "Hierarchical Calibration via Graph Regularization") calibrate sparse groups by letting each node borrow from related nodes. Applied here: Platt on logit(cal_p) per sport x market x side, ridge-shrunk toward the sport fit, and the sport toward the pooled fit. Related: Wessel & Allen (arXiv 2610.10076), which calibrates within the outcome region that matters (our >=0.75-0.80 legs).
- **Diagnostic:** research/web_scout/scout335_hier_calib.py (.out.txt). Last near-tip (<=3h) snapshot of each settled leg, 9,603 legs Dec 3-10, 15 nodes. Walk-forward: fit on earlier tip dates, test Dec 5-10 (n=8,142).
- **Numbers (log loss, all legs):** cal_p 0.4265, pooled Platt 0.4272, per-node unpooled 0.4257, hierarchical lambda 3 / 30 / 300: 0.4254 / **0.4233** / 0.4241. Kalshi mid 0.4092.
- **Legs with cal_p >= 0.75 (n=6,555):** cal 0.3828 -> h30 0.3791; hit-p -0.0080 -> -0.0059. Own >=0.80 set: cal n 5,414, hit-p -0.0100 (se 0.0058); h30 n 5,707, hit-p -0.0052 (se 0.0059).
- **By sport (cal>=0.75):** CBB 0.3842 -> 0.3757 (n=3,469); NBA 0.3719 -> 0.3741 (worse, n=2,422); NHL 0.4148 -> 0.4155 (n=664).
- **Rule (shadow only):** log p_h next to cal_p on CBB legs and refit nightly. Leave NBA alone. It may overlap #272/#273 (CBB total side bias) and the #276/#277 ladder anchor.
- **Kill:** CBB ll gain over cal_p < 0.002 over 3,000 new legs, or no gain once the ladder anchor is in.
- Priority medium-low. Exploratory. Only 8 dates; 331 games in the >=0.80 sets.


## scout-2026-12-11-336 — Time-varying (recency-weighted) recalibration of cal_p doesn't help; daily calibration swings look like noise (guard-rail null)
- **Idea:** Wu & Griffin 2026 (arXiv 2611.19452) recalibrate forecasts whose miscalibration drifts over time. Does cal_p drift, and does a recency-weighted Platt layer help?
- **Diagnostic:** research/web_scout/scout336_timevarying_calib.py (.out.txt), on the same 9,603 near-tip legs as #335. Walk-forward per-sport Platt with half-life 1/2/4 days vs equal weights.
- **Drift:** daily hit-cal (cal_p>=0.75) changes sign from day to day: NBA -0.017..+0.023, CBB -0.033..+0.035, NHL -0.045..+0.046. No run of days.
- **Log loss, all legs (n=8,142):** cal 0.4265, equal 0.4273, h1 0.4268, h2 0.4269, h4 0.4271; mid 0.4092. On cal>=0.75 legs: cal 0.3828 vs h1 0.3824. NBA and NHL get worse under every Platt arm.
- **>=0.80 set:** h1 hit-p -0.0031 vs cal -0.0100 (se ~0.006), but hit-ask stays about -0.011 for every arm.
- **Rule:** no recency-weighted or nightly-refit Platt layer. If anything is shadowed, it's #335 (CBB only), after the ladder anchor (#276/#277).
- **Revisit:** at 30+ dates; kill if h<=4 doesn't beat equal weights by >=0.002 ll. Priority low. Exploratory.


## scout-2026-12-11-337 — Outcome-conditional (high-p region) recalibration of cal_p doesn't help either; this closes the generic recalibration-map family (guard-rail null)
- **Idea:** Wessel & Allen 2026 (arXiv 2610.10076) recalibrate within the outcome region that matters. For us that's cal_p>=0.70-0.80.
- **Diagnostic:** research/web_scout/scout337_region_calib_caln.py (.out.txt). Same legs as #335/#336. Walk-forward per-sport Platt fit only on training legs with cal>=0.70.
- **Numbers (cal>=0.75, n=6,555):** ll cal 0.3828, global Platt 0.3831, region Platt 0.3834, mid 0.3681. Own >=0.80 set: region hit-p -0.0084 vs cal -0.0100 (se ~0.006); hit-ask -0.0120 for both.
- **Takeaway:** with #335 (hierarchical, small CBB-only gain) and #336 (time-varying, null), generic 2-parameter maps on cal_p are done. The ~0.015 ll gap to the mid is missing information, not calibration shape, so work on market anchors (#276/#277, #285/#287) instead.
- **Side check:** cal_n terciles repeat #245, so they aren't a new claim.
- Priority low. Exploratory.


## scout-2026-12-11-338 — NBA age drift is a minutes effect, and the 31+ over penalty is points-only (guard rail on #294)
- **Idea:** Brahme & Franks 2026 (arXiv 2609.33752) find blocks/OREB peak in the early 20s and shooting in the mid-20s+. Do older players' athletic stats fall short of trailing means more than their shooting does, and do books miss it?
- **Diagnostic:** research/web_scout/scout338_nba_metric_age_drift.py (.out.txt). player_features.pkl 2023-25, prior min>=20; projection_cache scored props.
- **31+ stat minus trailing EWM (n=5,818):** pts -1.3%, reb -1.5%, oreb -1.5%, dreb -1.5%, blk -2.2%, ast -1.1%, tpm -1.5%, **min -1.2%**. The drift is about the same for every stat and mostly minutes. The paper's athletic/skill split doesn't show in-season.
- **Book props, 31+ minus pooled (y - no-vig p):** points -0.0144 (se 0.0089; matches #294), rebounds +0.0019, assists -0.0047, threes -0.0055.
- **Rule:** don't extend the 31+ over haircut to reb/ast/threes. Any age term goes on minutes (~-1.2%), not on each stat.
- **Kill:** minutes-age term if 31+ minutes drift is > -0.5% over 3,000 player-games in 2026-27.
- Priority low. Exploratory. These caches have no >=0.70 prop legs, so this doesn't speak directly to the >=0.80 band.


## scout-2026-12-11-339 — NBA: after a blowout-shortened game, minutes bounce back and books know it, but our raw points projection undershoots by ~0.7 pts more than usual (exploratory)
- **Idea:** no repo item on the game after a starter's blowout-shortened outing (#309 is after a huge stat game, #206 first game back, #85/#112 rotation and garbage time).
- **Diagnostic:** research/web_scout/scout339_nba_post_blowout_minutes.py (.out.txt). player_features.pkl 2023-25, starters with pre-previous EWM min>=24, gap<=4 days.
- **Minutes:** blowout + dip>=6 min (n=1,576, mean dip -9.0): next game -1.31 vs the pre-previous EWM. Non-blowout dip (n=2,196): -2.61 and points -0.47 vs trailing EWM, so a real dip carries over.
- **Books:** points over y-mkt after blowout dip -0.0302 (se 0.0198) vs -0.0211 normal. No edge.
- **Our projection:** cache mu minus actual points -1.08 after blowout dip vs -0.36 normal (line minus actual +0.22 vs +0.49).
- **Rule:** down-weight blowout-shortened games in short-window minutes/rate features. No prop lean.
- **Kill:** if the refit cuts the after-blowout bias by <0.3 pts or the overall p_over log loss gains <0.0005.
- Priority medium-low. Exploratory.


## scout-2026-12-11-340 — NBA minutes dips by cause: non-blowout dips persist, and books lower the points line enough that the over haircut disappears (exploratory, weak)
- **Idea:** split #339's dips by cause: blowout (|margin|>=20), foul trouble (pf>=5), early exit (<12 min), other.
- **Diagnostic:** research/web_scout/scout340_nba_dip_causes.py (.out.txt). Starters with EWM min>=24, dip>=6 min, 2023-25.
- **Persistence (next min / pts vs pre-dip EWM):** normal +0.29/+0.17; blowout -1.26/-0.40 (n=1,552); foul -1.30/-0.99 (n=136); early exit -3.40/-1.73 (n=134); other -2.68/-0.95 (n=1,950).
- **Points props over y-mkt:** normal -0.0196 (se 0.0049); blowout -0.0306 (se 0.0199); **other +0.0066 (se 0.0189, n=1,440)**; early exit -0.157 (se 0.086, n=59). Line minus actual: normal +0.43, other +0.02, early exit +1.48.
- **Rule (test only):** after an other dip, drop the general over haircut. Blowout dips get the #339 projection fix. No rule for early exit or foul trouble yet.
- **Kill:** other-dip gap < +1.0 pp after 1,000 props in 2026-27. Priority low-medium. Exploratory (t about 1.4).


## scout-2026-12-11-341 — First test of NFL-DOME-COLD (#15): dome/warm-team players at cold open-air stadiums in Dec-Jan run ~6 pp under their receiving props (exploratory, n=33 games)
- **Idea:** TESTABLE_IDEAS #15 was registered and never tested. No temperature data is on disk, so this uses a proxy: warm/dome team (ARI, ATL, DAL, DET, HOU, IND, LV, LAR, LAC, MIN, NO, MIA, TB, JAX) away at a cold open-air host (BUF, NE, GB, CHI, CLE, PIT, NYG, NYJ, PHI, DEN, KC, CIN, BAL, WAS) in Dec-Jan.
- **Diagnostic:** research/web_scout/scout341_nfl_dome_cold_props.py (.out.txt). projection_cache NFL scored props, modal lines, 2023-25.
- **Over y - no-vig p:** warm@cold late -0.0704 (se 0.0286; 423 props, 33 games) vs rest -0.0071. Rec yds -0.083, receptions -0.074, rush yds -0.037 (rest -0.031). By season -0.068 / -0.054 / -0.092. Controls: warm teams elsewhere late -0.015; cold home teams late +0.017.
- **Rule (test only):** shade p_over ~0.03-0.04 on warm/dome receivers at cold open-air venues from December on. **Week 14 games that qualify:** TB@BAL, ATL@CLE, IND@PHI, HOU@WAS (Sun Dec 13, 1 PM ET; schedule from nflschedules.com). Shadow-log them.
- **Kill:** gap > -0.02 after 25+ new games. Priority medium. Exploratory, small n.


## scout-2026-12-11-342 — NBA props: when the other books post a lower line than the modal line, the modal over runs ~2 pp worse; higher, ~1 pp better (exploratory, stable 3 seasons)
- **Idea:** props version of #327 (CBB totals book disagreement). No repo item tests cross-book prop line skew as a direction signal (the line-shopping and noise-proxy items are different).
- **Diagnostic:** research/web_scout/scout342_props_book_disagree.py (.out.txt). projection_cache NBA scored props, 2023-26. skew = book-weighted mean line minus modal line.
- **Modal over y - no-vig p:** one line -0.0166 (se 0.0025, n=42,343); others higher -0.0089 (se 0.0047, n=11,231); **others lower -0.0362 (se 0.0069, n=5,354)**. Higher minus lower gap +0.034 / +0.022 / +0.036 by season. Others-lower is worst in all 4 markets (pts -0.030, reb -0.040, ast -0.044, 3s -0.053).
- **Size:** signed drift +0.004 (|skew| 0.25-0.5), +0.009 (0.5-1.0), +0.010 (>=1.0, noisy). Our mu-line is already -0.81 in others-lower vs -0.04 one-line, so some is in the projection.
- **Rule (test only):** add skew as a p_over feature; price Kalshi player-prop floors off the book-weighted mean line, not one book's line.
- **Kill:** gap < +0.010 after 3,000 new skewed props, or < 0.0005 log loss gain with mu in. Priority medium. Exploratory.



## scout-2026-12-11-343 — #342 boundary test: cross-book prop line skew carries to NFL receiving props; NHL too thin (exploratory)
- **Diagnostic:** research/web_scout/scout343_props_skew_nhl_nfl.py (.out.txt). Same skew definition as #342; threshold 0.25 for counts, 2.0 for yards.
- **NFL 2023-25 pooled, modal over y - no-vig p:** others higher +0.0153 (se 0.0109, n=2,419); others lower -0.0189 (se 0.0171, n=959); one line -0.0076. Gap by season +0.025 / +0.029 / +0.095. Receptions +0.024 vs -0.041; rec yds +0.033 vs -0.003; **rush yds reverses** (-0.049 vs +0.020, small n).
- **NHL:** books rarely disagree (733 higher / 272 lower vs 11,086 single-line); pooled gap +0.018 inside noise; SOG no gap.
- **Rule (test only):** extend #342's skew feature to NFL receptions and receiving yards; not rushing yards or NHL yet.
- **Kill:** NFL receiving gap < +0.010 after 1,500 new skewed props. Priority medium-low. Exploratory.



## scout-2026-12-11-344 — NBA birthday games: no prop effect (guard-rail null, exploratory)
- **Idea:** a quirky one no repo item has tested: do players play differently on or near their birthday, and do books miss it?
- **Diagnostic:** research/web_scout/scout344_nba_birthday_props.py (.out.txt). player_features dob merged to NBA scored props (modal rows), 2023-26.
- **Box:** birthday n=208, 22.79 min / 10.80 pts vs 22.54 / 10.69 other.
- **Props over y - no-vig p:** birthday -0.0107 (se 0.0408, n=210); 3d before -0.0055 (se 0.0244); 3d after -0.0327 (se 0.0248); other -0.0170. All within about 1 se.
- **Rule:** none; idea closed. Priority low.



## scout-2026-12-11-345 — NHL thin-coverage props (1-2 books): unders beat the price, and favoured points unders at p>=0.80 hit +6.5 pp (exploratory)
- **Idea:** coverage breadth (number of books posting) as an attention proxy. #188 tested book counts on NBA alt legs only.
- **Diagnostic:** research/web_scout/scout345_props_book_count.py (.out.txt). Modal rows, NBA/NFL/NHL scored props.
- **NHL over y - no-vig p:** 1 book -0.055 (se 0.019); 2 -0.034; 3-4 -0.016; 5-6 -0.019; 7+ -0.023. Thin minus 5+ is -0.004 / -0.029 / -0.035 / -0.030 by season.
- **High-p:** thin-coverage favourites at p>=0.70 are all unders (mostly points 0.5): +0.046 (se 0.026, n=325); **p>=0.80 +0.065 (se 0.031, n=102)**. No 5+ book rows reach 0.70.
- **NBA:** flat (1-2 books -0.015 vs 5+ -0.017). **NFL:** noisy.
- **Rule (test only):** +2-3 pp to the under p on NHL 'no point' legs posted by only 1-2 books, before the >=80% floor check. Needs a TOI control.
- **Kill:** hit-p < +0.01 after 300 new p>=0.75 legs, or gone with a TOI control. Priority medium-high. Exploratory.

- **Overlap note (added after the dup check):** the high-p part restates #173 (NHL points unders priced >=0.70/0.80 already run above price). All NHL p>=0.70 rows here have only 1-2 books, so coverage can't be separated from #173 at high p. What's new is the all-p gradient: thin-coverage NHL props run under more than 3+ book props. Don't stack this on #173's bonus. Priority lowered to medium.


## scout-2026-12-11-346 — #345 kill-check: the NHL thin-coverage under lean survives role controls, and our own model also underrates high-p points unders by ~3 pp (exploratory)
- **Diagnostic:** research/web_scout/scout346_nhl_thin_toi_control.py (.out.txt). NHL points+SOG modal rows 2023-26.
- **Role mix:** thin props are lower usage (o_ewma5 16.55 vs 18.86, defense 0.36 vs 0.21, PP unit 0.04 vs 0.10).
- **OLS (y - no-vig p):** thin -0.0328 (se 0.0140); with o_ewma5, defense and PP-unit controls **-0.0386 (se 0.0152)**. It survives.
- **High-p points unders (p_under>=0.70, n=358):** hit 0.818 vs market 0.774, vs our Poisson/NB 0.789/0.790. By usage tercile: low +0.061, mid +0.049, high +0.023.
- **Rule (test only):** ~+2 pp to our under p on NHL no-point legs posted by 1-2 books, more for low-usage forwards; don't stack on #173.
- **Kill:** hit minus model p < +0.01 over 300 new legs, or the thin CI includes 0 on the 2026-27 holdout. Priority medium-high. Exploratory.



## scout-2026-12-11-347 — NBA front end of a back-to-back: heavy-minute players' overs run ~2 pp worse than normal (exploratory, weak)
- **Idea:** no repo item covers the night before a back-to-back (only second nights). Do coaches save legs, and do books miss it?
- **Diagnostic:** research/web_scout/scout347_nba_front_end_b2b.py (.out.txt). player_features (team next-game gap) + NBA scored props (modal), 2023-26.
- **Minutes vs EWM10 (starters):** front end -0.35 vs normal -0.24; stars -0.73 vs -0.43. Small.
- **Props over y - no-vig p:** front end -0.0216 (se 0.0045) vs normal -0.0133; **EWM>=30 front end -0.0272 (se 0.0081) vs -0.0081**. Worse in all 3 seasons (gaps -0.017 / -0.003 / -0.005); points, assists and threes yes, rebounds no.
- **Rule (test only):** shade p_over ~1 pp for EWM>=30 players whose team plays again tomorrow.
- **Kill:** front-minus-normal > -0.005 after 2,000 new props, or gone once the next opponent is controlled. Priority low-medium. Exploratory.



## scout-2026-12-11-348 — #347 NHL check: front-end overs also run worse, but so does the opponent's side; inconclusive (exploratory)
- **Diagnostic:** research/web_scout/scout348_nhl_front_end_b2b.py (.out.txt). NHL modal SOG+points props 2023-26, 322 games.
- **Over y - no-vig p:** own front end -0.0302 (se 0.0119) vs normal -0.0138; second night -0.0427 (se 0.0163); **opponent front end -0.0365 (se 0.0132)**, so it looks game-level, not rest.
- By season front minus normal +0.019 / -0.031 / -0.019 / -0.026. High-p unders: 21 rows only.
- **Rule:** none; no NHL front-end player term. Priority low. Exploratory.



## scout-2026-12-11-349 — Log opinion pool (after Pitcan, arXiv 2608.11505): near tip, the Kalshi mid absorbs cal_p in CBB and NHL; NBA weight small and unstable (exploratory)
- **Source:** Pitcan, arXiv 2608.11505. Abstract: the fitted log-opinion-pool weight on a Dixon-Coles model vs the margin-free closing price was 0.000 over 7,220 Serie A matches.
- **Diagnostic:** research/web_scout/scout349_log_pool_weight.py (.out.txt). Forward-tracker legs within 3h of tip (n=9,603). p = sigmoid(w*logit(cal) + (1-w)*logit(mid)).
- **In-sample w (high band):** NBA +0.35, NCAAB -0.05, NHL +0.40 (NHL all legs -0.00).
- **Walk-forward high band (3,138 legs) log loss:** cal 0.3820, **mid 0.3666**, pool 0.3687. NCAAB cal 0.3758 vs mid 0.3463; NHL 0.4240 vs 0.4212; NBA 0.3773 / 0.3745 / pool 0.3781.
- **Legs rated >=0.80:** by cal hit-p -0.0076 (se 0.0081); by mid +0.0055; by pool +0.0026.
- **Rule (test only):** near tip, rate CBB/NHL legs on the mid for the 80% rule; NBA keeps a small cal weight (~0.3). Check against the existing fixed blend weights first. Overlaps #285-287 and #337; what's new is the pooled weight per sport.
- **Kill:** a sport's walk-forward w stays >0.3 for 4 weeks and the pool beats mid by >=0.002 on 500+ new legs. Priority medium-high. Exploratory.


## scout-2026-12-11-350 — #236 re-check: faded legs survive clustering, steam half does not (exploratory)
- Claim: Kalshi under-reacts in reverse: a leg that fades 4c+ during the day but is still priced >=0.70 near tip is underpriced at the late mid. The 'steam overshoots' half of #236 is not supported yet; its #236 se (4.5) was naive per-leg.
- Rule: Shadow only (no live change): flag legs with late ask in [0.70,0.99), late book <=6c wide, mid drift from the earliest >=8h quote to the latest <=3h quote <= -4c. Log them as a shadow arm scored at late ask+fee. Do not use the steamed half to drop legs until it reaches cl se <3 pp.
- Data: research/forward_tracker/log.jsonl + results.jsonl (on disk). Same leg construction as research/web_scout/scout236_drift_vs_outcome.py.
- Result (computed, exploratory): Train (tip Dec 3-9, 2,044 legs; holdout Dec 10, 523). ask>=0.70: faded n=77 hit 90.9% vs mid 78.9% (+12.0, cl se 4.1), ask-pnl +10.17c; flat n=1,683 +0.1 (se 0.8); steamed n=82 -5.2 (se 6.8). ask>=0.80: faded n=39 +8.1 (se 5.2); steamed n=52 -7.6 (se 9.2); steamed with cal_p>=0.80 n=38 -6.4 (se 10.0). Faded ask>=0.70 by market: NBA points n=26 +14.0, rebounds n=8 +21.8, threes n=7 +22.2, assists n=18 +0.6, CBB total n=7 +12.7. Top-3 games hold 27% of faded legs. Holdout: faded (all prices) n=16, 9 games, -10.4 (se 12.6); flat n=496 -0.0 (se 1.5); steamed n=11.
- Test / kill: Holdout = legs tipping on/after 2026-12-10 PT (after #236 was logged). Re-run research/web_scout/scout350_drift_oos.py weekly. Keep if faded ask>=0.70 holdout hit-mid >= +4 pp with cl se <=3 pp (need roughly 150+ legs, guess). Kill if holdout hit-mid <= 0 at 100+ legs. Steamed half: kill if holdout hit-mid > -2 pp at 100+ legs.
- Expected effect: Computed in-sample: about +10c per $1 at late ask on faded >=0.70 legs; true effect surely smaller (guess: half or less) given 33 games and one week. Few legs per slate (about 13/day in train), so it is a leg selector for the >=80% rule, not volume.
- Priority: medium (>=80% leg relevant; selection edge if holdout holds)
- Sources: research/scout/hypotheses.jsonl #236; research/web_scout/scout350_drift_oos.py; research/web_scout/scout350_drift_oos.out.txt; Simon 2025 IJSF (via #46: pregame moneyline moves show negative autocorrelation)
- Verified: All numbers scout-computed this pass from on-disk forward-tracker files; exploratory; game-clustered se = sqrt(sum over games of squared summed residuals)/n.

## scout-2026-12-11-351 — Near-certain (95c+) Kalshi legs are the costliest parlay filler (exploratory)
- Claim: On Kalshi near tip, the ask overstates the probability of a leg more as the price gets close to 1 (the spread is a growing share of the 1-p left), so stacking 95c+ 'safe' legs into a combo pays a growing hidden cost and adds no edge.
- Title: Near-certain Kalshi legs are the most expensive parlay filler: on 6,752 near-tip settled legs (Dec 3-10), hit minus ask minus fee worsens steadily with price: -0.78c at ask 0.80-0.90 (cl se 0.70), -1.41c at 0.90-0.95 (0.68), -1.85c at 0.95-0.98 (0.80), -2.52c at 0.98-0.99 (1.11), same sign in both date halves and in NBA and CBB. Hit tracks the mid, not the ask (98c+: hit 96.1, mid 96.9, ask 98.5). Per leg that is about -2.5% of combo payout at 98c+ vs +0.1% at 80-90c (log hit/ask). Tested after Saguillo, Giacomelli & Kiffer (arXiv 2612.13723): their near-resolved 'Risk Arbitrage' buys lost money net because of false positives
- Rule: Test only, no live change: in floor-test tickets, value each 95c+ leg at its mid (or hit-calibrated p), not its ask. Add one only when the RFQ quote with the leg divided by the quote without it beats 1/mid by about 2.5% or more (guess threshold from this run; uses the #70 quote_with/quote_without test). Otherwise reach the target multiple with fewer 0.80-0.90 legs.
- Data: research/forward_tracker/log.jsonl + results.jsonl (on disk; last quote <=3h before tip, book <=6c wide). For the RFQ part: data/real_kalshi_combos.jsonl fills (read-only).
- Result (computed, exploratory): Bands (n, games, hit/ask/mid, hit-ask-fee, cl se, H1/H2): 0.80-0.90 n=3,109 g=389 85.1/85.0/84.0 -0.78c (0.70) -0.68/-0.89; 0.90-0.95 n=2,116 91.2/92.1/90.9 -1.41c (0.68) -1.47/-1.36; 0.95-0.98 n=968 94.4/96.0/94.7 -1.85c (0.80) -1.47/-2.36; 0.98-0.99 n=559 g=265 96.1/98.5/96.9 -2.52c (1.11) -2.27/-2.83. NBA 98c+ -4.58c (n=81, se 2.58); CBB 98c+ -2.18c (n=476, se 1.22). At ask>=0.95 by market: CBB totals -3.30c (n=417, se 1.67), CBB spreads -1.10 (n=682, se 0.84), NBA rebounds -4.06 (n=94), assists -2.62, points -2.79, threes -0.77, NHL points -2.57 (n=46). log(hit/ask) per leg: +0.0013, -0.0098, -0.0165, -0.0248 by band.
- Test / kill: Holdout = legs tipping on/after 2026-12-11 PT. Re-run research/web_scout/scout351_near_certain_legs.py weekly. Keep if the 0.95-0.99 band's hit-ask-fee stays <= -1.0c and below the 0.80-0.90 band by >=1c over 500+ new legs. Kill if the 0.95+ band is within 0.5c of the 0.80-0.90 band at 500+ legs. Also compare in real fills: tickets with more 95c+ legs should show a lower realized payout ratio after #288-#291 controls.
- Expected effect: Computed in-sample: about 1.5-2.5% more payout per 95c+ leg dropped or replaced (exploratory, 8 slates). How much this moves real tickets depends on how many 95c+ legs they carry (not measured this run).
- Priority: medium-high (>=80% leg rule and floor-test grid construction)
- Sources: https://arxiv.org/abs/2612.13723 (Saguillo, Giacomelli & Kiffer, 'Actionable Signals in Prediction Markets'; abstract read: 'Risk Arbitrage identifies substantial opportunities around effective resolution but suffers significant losses from false positives, yielding a net loss of USD 23.4M despite USD 15.3M in gross profit', 26,964 Polymarket markets Jan 2024-Jan 2026); research/web_scout/scout351_near_certain_legs.py; research/web_scout/scout351_near_certain_legs.out.txt; related: #61 (says >=0.90 legs priced below fair; not seen same-day here), #70, #178, SCH-P01
- Verified: Paper claims are quoted from the abstract returned by Firecrawl paper search. All leg numbers are scout-computed from on-disk tracker files this pass and are exploratory. The game-clustered se is computed on hit-ask-fee.

## scout-2026-12-11-352 — Guard-rail null: team-specific CBB home-court advantage is priced (exploratory)
- Title: Guard-rail null: team-specific CBB home-court advantage does not persist beyond the closing spread. A team's prior-season home-minus-road ATS residual has corr +0.007 (2025, n=344 teams) and -0.020 (2026, n=364) with the next season's; home ATS residual by prior-HCA tercile is -0.03 / +0.05 / -0.26 pts in train (2025-26, n=9,790, team-cl se ~0.2) and -0.12 / -0.73 / +0.02 in the 2027 holdout (n=1,429). No team HCA term on top of the close
- Claim: Team-specific home edges (crowd, altitude, travel) are real in box scores (van Bommel et al.), but the closing spread already prices them, and the leftover team home-vs-road ATS edge is noise from season to season.
- Rule: Do not add a team-specific home-court adjustment to CBB spread or ML legs priced off the close or the Kalshi mid. Any CBB model that fits team HCA must shrink it fully to the league constant before it is compared with the market.
- Data: data/cbb/games.parquet + data/cbb/closing_lines.parquet (on disk, 2024-2027; non-neutral games; first close by priority).
- Result (computed, exploratory): Team-seasons needed >=8 home and >=6 road games with closes (1,073). Year-to-year corr: hca +0.007 / -0.020, home-only residual +0.015 / -0.087, road-only -0.031 / -0.015. Train tercile cutoffs -1.74 / +1.93 pts. Slope of home residual on prior hca: -0.023 train, +0.037 holdout. Covers 49.0 / 49.9 / 49.0% train.
- Test / kill: Done for 2025-26 train and 2027 to date. Re-run research/web_scout/scout352_cbb_team_hca.py at the season's end. Revive only if 2027's tercile gap (high minus low) is >=1.0 pt with team-cl se <=0.4.
- Priority: low (guard-rail)
- Sources: https://arxiv.org/abs/1909.04817 (van Bommel, Bornn, Chow-White & Gao, 'Home Sweet Home: Quantifying Home Court Advantages For NCAA Basketball Statistics'; abstract read: 'over 100,000 games', home teams performed better 'in nearly all box score statistics'; referee decisions 'impacted by attendance'); research/web_scout/scout352_cbb_team_hca.py; research/web_scout/scout352_cbb_team_hca.out.txt; related: #18 (attendance bias), #63 (shrunk ratings overstate HCA), #118, #145
- Verified: Paper claims are quoted from the abstract that Firecrawl paper search returned. All numbers are scout-computed this pass and exploratory.

## scout-2026-12-11-353 — #351 check: 95c+ leg cost isn't a side or book-width effect (exploratory)
- Title: #351 mechanism check: the near-certain leg cost can't be dodged by picking tight books or a side. At ask 0.95-0.99, 1c-wide books cost -2.13c per leg (n=250, se 1.48), 2c -1.88c, 3c+ -2.20c. YES and NO look different at 0.90-0.95 (YES -3.22c, NO -0.64c), but that is #241's CBB totals over lean: with CBB totals removed, YES -1.98c (n=234, se 2.08) vs NO -1.26c (n=1,063, se 0.90). Watch item: CBB spread YES legs at >=0.90 hit above the mid (+6.2 pp at 0.90-0.95, n=39; +3.8 at 0.95+, n=65 with 0 misses)
- Claim: The 95c+ leg cost from #351 is a level effect: Kalshi's near-tip asks at 95c+ sit above the true hit rate whatever the quote width or side, except for #241's known CBB totals over lean. So the fix is fewer 95c+ legs, not better book selection.
- Rule: Test only: keep #351's mid-valuation for 95c+ legs and do not exempt 1c-wide books. Leave the YES/NO choice for near-certain legs to #289 combo-markup logic (NO share raises markup), since single-leg calibration doesn't favor either side outside CBB totals. Shadow-track CBB spread YES legs at ask >=0.90 as a possible exception.
- Data: research/forward_tracker/log.jsonl + results.jsonl (on disk; same near-tip leg set as #351).
- Result (computed, exploratory): Leg set: 3,643 near-tip legs at ask >=0.90 (Dec 3-10). 0.90-0.95: YES n=633 hit-mid -1.48 (se 1.48), hit-ask-fee -3.22c; NO n=1,483 +1.03 / -0.64c. By width (1c / 2c / 3c+): -1.05 / -2.15 / -1.12c. 0.95-0.99: YES n=316 -2.55c; NO n=1,211 -1.98c; width -2.13 / -1.88 / -2.20c. Without CBB totals at 0.95+: YES n=121 +1.18c (se 1.15), NO n=989 -1.99c (se 0.79). By market at 0.95+, NO: NBA rebounds -5.55c (n=79), points -2.90, assists -2.67, threes -0.83, CBB spread -1.47 (n=617), NHL points -2.57. CBB spread YES 0.95+ n=65, 46 games, hit 100% vs ask 97.4 (the cl se 0.40 is not meaningful with no misses; the chance of 0 misses at p=0.974 is about 0.18).
- Test / kill: Re-run research/web_scout/scout353_near_certain_side_width.py weekly on legs tipping Dec 11 or later. Kill the 'level effect' claim if 1c-wide 95c+ legs reach hit-ask-fee >= -0.5c over 300+ new legs. CBB spread YES watch item: keep if hit-mid stays >= +2 pp over 200+ new legs, kill if <= 0.
- Expected effect: No new edge. It closes off book-width and side as fixes for #351 and points the fix at leg count. CBB spread YES is a thin watch item (guess: most of it is noise).
- Priority: medium (>=80% leg rule; floor-test grid construction)
- Sources: research/scout/hypotheses.jsonl #351, #241, #289; research/web_scout/scout353_near_certain_side_width.py; research/web_scout/scout353_near_certain_side_width.out.txt
- Verified: All numbers are scout-computed this pass from on-disk tracker files and are exploratory. The game-clustered se is on hit-ask-fee and hit-mid.

## scout-2026-12-15-354 — Sorting, not calibration: cal_p's gap to the Kalshi mid is resolution; model-favored legs hit at the mid (exploratory)
- **Source:** Krishnan, Kanchi, NS, Bhola, "Sorting, Not Calibration: A Price-Blind Comparison of Language Models and Prediction Markets", arXiv 2612.19068, https://arxiv.org/abs/2612.19068. Abstract (quoted): "The gap is in sorting, not calibration: the models separate likely from unlikely outcomes less well than the crowd does. Resolution accounts for 79 to 99 per cent of each model's shortfall, and no monotone rescaling recovers more than about a fifth of it". Also: "On rows the market got right, two models land on the same wrong side 2.7 to 4.3 times as often as independent forecasters would."
- **Claim:** When our calibrated model is well above the Kalshi mid near tip, the gap is our model failing to sort (missing information), not a price error. So for the >=80% rule a model-favored leg should be rated at about the mid, not cal_p. Better calibrators won't fix it; only new information (features) can raise resolution.
- **Rule (test only):** Test only, no live change: in floor checks, rate p_leg = min(cal_p, mid + 0.01) whenever cal_p - mid >= 0.03 (CBB first; NBA/NHL samples are too small to tell). Allow at most one model-favored leg per game, because these legs' residuals correlate within a game (+0.45 vs +0.01 for legs where cal and mid agree, likely rungs of the same ladder). Stop spending effort on recalibrators for cal_p and spend it on CBB features instead.
- **Data:** research/forward_tracker/log.jsonl + results.jsonl (on disk; last quote <=3h before tip, same leg set as scout349).
- **Result (computed, exploratory):** On 13,877 near-tip settled legs (Dec 3-13): reliability cal 0.0004 vs mid 0.0001, resolution cal 0.0067 vs mid 0.0117 (CBB 0.0060 vs 0.0153). Walk-forward isotonic closes -13% of the gap. Model-favored legs (cal>=0.80, cal-mid>=3pp, n=1,839, 449 games) hit 81.8%, mean cal 91.0%, mean mid 82.2%: hit-cal -9.1pp (cl se 1.5), hit-mid -0.4pp (1.4), the same sign in both date halves; 1,639 of them are CBB. Tested after Krishnan et al. arXiv 2612.19068 Murphy decomposition with 20 quantile bins. ALL: Brier cal 0.1316 / mid 0.1260; rel 0.0004/0.0001; res 0.0067/0.0117; unc 0.1379. NBA res 0.0074/0.0078; CBB 0.0060/0.0153; NHL 0.0108/0.0132. Walk-forward isotonic (n=8,005): Brier cal 0.1335, iso 0.1343, mid 0.1270. Model-favored legs by sport: CBB n=1,639 hit-cal -9.8pp (se 1.6), hit-mid -1.0 (1.6); NBA n=63 (11 games); NHL n=137 hit-cal +0.4 (3.5). H1 (before Dec 8) hit-cal -7.1 (2.1), H2 -10.3 (2.1). Hit minus ask is -2.4pp, so these legs are also negative at the ask. Within-game residual correlation (raw residuals, not demeaned): model-favored +0.450 vs cal and +0.370 vs mid (4,371 pairs); agree +0.009.
- **Test / kill:** Holdout = legs tipping on/after 2026-12-14 PT. Re-run research/web_scout/scout354_sorting_vs_calibration.py weekly. Keep if model-favored CBB legs show hit-cal <= -5pp with hit-mid within +/-2pp on 500+ new legs. Kill if hit-cal > -2pp at 500+ legs, or if a walk-forward recalibrator closes >=50% of the cal-to-mid Brier gap.
- **Expected effect:** Computed in-sample: about 9pp of overstated leg probability on ~1,800 legs over 11 slates, mostly CBB. Effect on ticket hit rate depends on how many such legs real tickets carry (not measured). Guess: removing or down-rating them matters most on the 80-85% floor cells.
- **Priority:** high (>=80% leg rule; calibrated per-leg probability)
- **Sources:** https://arxiv.org/abs/2612.19068; research/web_scout/scout354_sorting_vs_calibration.py; research/web_scout/scout354_sorting_vs_calibration.out.txt; related: #156 (decompose Brier first), #142, #349 (log pool, mid absorbs cal_p in CBB/NHL), #205
- **Verified:** Paper claims are quoted from the arXiv API abstract read this pass. All leg numbers are scout-computed this pass from on-disk tracker files; exploratory; game-clustered se.

## scout-2026-12-15-355 — #354 mirror: CBB legs the mid rates >=80% but our model rejects hit at the mid (exploratory)
- **Claim:** In CBB near tip, cal_p adds noise around the Kalshi mid in both directions. Rating CBB legs at the mid for the >=80% rule admits legs our model wrongly rejects and drops ones it wrongly admits. Neither group has edge at the ask (hit-ask -1.6pp here, -2.4pp in #354), so this is about honest leg probabilities for the floor-test grid, not a price edge.
- **Rule (test only):** Test only, no live change: in shadow floor checks, CBB p_leg = mid (keep #351's mid valuation for 95c+). Compare shadow tickets built on the mid vs on cal_p, by floor cell. NBA/NHL keep the current rule until their samples grow (mid-favored NBA/NHL legs under cal 0.80 here: n=4).
- **Data:** research/forward_tracker/log.jsonl + results.jsonl (on disk; same near-tip leg set as scout349/354).
- **Result (computed, exploratory):** #354 mirror: the 80% rule wrongly turns away CBB legs. Near-tip CBB legs the Kalshi mid rates >=0.80 while cal_p is under 0.80 and 3pp+ below the mid (n=851, 410 games, Dec 3-13) hit 86.5% vs mean cal 75.8% and mid 86.8%: hit-mid -0.3pp (cl se 1.3), hit-cal +10.7pp. Same in both date halves (H1 hit-mid +0.4, H2 -0.9) and in spreads (n=448, hit 87.9%) and totals (n=387, 85.3%). With #354, CBB cal_p is mis-sorted both ways around the mid, so the mid is the better CBB leg p. Mid-favored (mid>=0.80, mid-cal>=0.03) all n=1,868: hit 0.899, cal 0.817, mid 0.901, hit-ask -1.55pp (se 0.99). With cal<0.80 (n=855, 851 CBB): hit 0.864. By mid band (cal<0.80): 0.80-0.85 n=318 hit 0.827 / mid 0.826; 0.85-0.90 n=327 0.853 / 0.871; 0.90-0.95 n=173 0.925 / 0.919; 0.95+ n=37 1.000 / 0.963. Baseline where cal and mid agree within 3pp (mid>=0.80, n=6,375): hit-mid +0.2, hit-cal -0.2.
- **Test / kill:** Holdout = legs tipping on/after 2026-12-14 PT. Re-run research/web_scout/scout355_mid_favored_legs.py weekly. Keep if mid-favored CBB legs with cal<0.80 hit within +/-2pp of the mid and >=+5pp above cal on 400+ new legs. Kill if hit-cal < +3pp at 400+ legs.
- **Expected effect:** Computed in-sample: about 85 CBB legs a slate-week (855 over 11 slates) wrongly kept out of the 80% pool, plus #354's ~150 wrongly let in. No ask edge either way. The ticket-level effect isn't measured; my guess is a better-calibrated grid more than higher ROI.
- **Priority:** high (>=80% leg rule; calibrated per-leg probability)
- **Sources:** https://arxiv.org/abs/2612.19068; research/web_scout/scout355_mid_favored_legs.py; research/web_scout/scout355_mid_favored_legs.out.txt; related: #354, #349, #351
- **Verified:** All numbers are scout-computed this pass from on-disk tracker files; exploratory; game-clustered se.

## scout-2026-12-15-356 — Guard-rail: bowl opt-out/portal line moves are priced by the close (exploratory)
- **Claim:** Bowl lines move a lot on opt-out, portal and coaching news, but by kickoff the close has absorbed it. A model or leg filter that adds its own opt-out haircut on top of the close double-counts. Use the close (or Kalshi mid near kick) as the bowl leg p. Fading the move is at most a small overshoot effect, not proven.
- **Rule (test only):** Test only, no live change: for bowl-season CFB legs, take p from the close or late Kalshi mid with no extra opt-out adjustment. Track two shadow arms on the 2026-27 bowls: (a) fade the side the spread moved toward when the move is 1+ pt; (b) over on totals that dropped 2+ pts from open. Never bet the open-side news.
- **Data:** Pulled this pass: ESPN public scoreboard + core odds API (open/close per game), cached by research/web_scout/scout356_pull.py; rows in research/web_scout/scout356_bowl_rows.json. Need for the forward test: the same pull after each 2026-27 bowl.
- **Result (computed, exploratory):** Guard-rail: bowl-season opt-out and transfer-portal line moves are fully priced by the close. In 133 FBS bowl and CFP games from 2023-25 (ESPN open and close lines: Caesars 2023, ESPN BET 2024, DraftKings 2025), the average spread move was 2.95 pts (median 2.0; 41% moved 3+). The ATS result against the close doesn't depend on the move: slope -0.15 (se 0.34), against +0.86 (se 0.34) when measured from the open. Margin MAE is 12.18 against the close vs 12.69 against the open. Weak watch items: when the spread moved 1+ pt, the side it moved toward covered the close 44.8% (n=105, se 4.9). Totals that dropped 2+ pts went over the close by +3.2 (n=53, se 2.5). Mover-side cover vs close by move size: 0-1 pt n=26 (12 nonzero moves) 75.0%; 1-3 pts n=52 44.2%; 3+ pts n=55 45.3%. Slope vs close by season: 2023 +0.01 (se 0.81), 2024 -0.67 (0.42), 2025 +0.32 (0.55). Totals: mean move 2.83, residual vs close +1.07 (se 1.41), under rate 50.4%; slope of residual on total move -0.24 (se 0.40). Moved down 2+ pts: n=53, +3.18, under 47.2%. Flat: n=50, -0.05, under 56.0%. Moved up 2+: n=30, -0.80. Under rate by season: 2023 44.2%, 2024 48.9%, 2025 57.8%.
- **Test / kill:** Fit = 2023-25 bowls (this pass). Holdout = 2026-27 bowls (about 45 games, Dec 2026 - Jan 2027), measured against the close. Kill arm (a) if the mover side covers >=50% in the holdout; kill arm (b) if moved-down totals go under the close in the holdout. Keep the guard-rail (no opt-out haircut) unless the holdout slope of ATS vs close on the move is beyond +/-0.5.
- **Expected effect:** Main effect: avoid a double-counted opt-out haircut (size unmeasured). The shadow arms' in-sample effects (about 5 pp of cover, about +3 pts on totals) are within 1-1.3 se of zero, so the true effect could be nothing. That is my guess, not a measured number.
- **Priority:** medium (time-sensitive: bowl season starts about Dec 19 2026; guard-rail for CFB legs)
- **Sources:** https://nypost.com/2024/12/13/betting/cfp-bowl-game-opt-outs-transfer-portal-line-movement-including-cfp-matchups/; https://sports.core.api.espn.com/v2/sports/football/leagues/college-football/events/{id}/competitions/{id}/odds; research/web_scout/scout356_pull.py; research/web_scout/scout356_bowl_moves.py; research/web_scout/scout356_bowl_moves.out.txt; research/web_scout/scout356_bowl_rows.json; related: scout-2026-12-01-119 (bowl momentum)
- **Verified:** The NY Post page (Dec 13 2024) was read this pass. It only documents that bowl opt-outs and portal moves drive line movement (e.g. 'Opening Spread: Memphis +4.5 / Current Spread: Memphis -2.5'). All numbers are scout-computed from ESPN API open/close lines and final scores; exploratory; 2021-22 had no open/close in the API.

## scout-2026-12-15-357 — Early placement costs spread, not information (exploratory)
- **Claim:** Kalshi leg mids barely learn anything in the last 4-8 hours for NBA, CBB and NHL legs, so early placement (standing order #4) doesn't hurt leg probability. Its only cost is the wider early spread. Early tickets should be priced at limit or near the mid rather than lifting the early ask. A recheck at about 1h matters only for the rare legs (about 3%) whose mid drops 3c+.
- **Rule (test only):** Test only, no live change: (1) the 80% floor check may use the early mid as the leg p (no late-information haircut). (2) When building early combos, compare the RFQ quote to the product of mids, and treat about 0.5pp per leg above the late-ask cost as the early-spread price. (3) For NBA, the about-1h recheck stays useful: legs whose mid fell 3c+ hit 83.1% vs 86.9% entered (n=71).
- **Data:** research/forward_tracker/log.jsonl + results.jsonl (on disk).
- **Result (computed, exploratory):** Placing early (4-8h before tip) costs almost nothing in information, only spread. 7,891 settled legs had a <=6c book both 4-8h out and within 1h of tip (Dec 3-13, 489 games). Brier was identical: early mid 0.1280 vs late mid 0.1280 (NBA 0.1322/0.1321, CBB 0.1226/0.1228, NHL 0.1414/0.1416). The mean |drift| was 1.2c, and 95% of >=0.80 floor legs moved under 3c. Regressing y-early on drift gives slope +0.41 overall (NBA +0.62, CBB +0.19, NHL -0.04), so late CBB/NHL drift is mostly noise. The real cost is the ask: on floor legs, hit minus early ask was -1.76pp (cl se 0.50) vs -1.26pp at the late ask, so early books cost about 0.5pp per leg more. Floor legs (early mid >=0.80): ALL n=5,444 hit 0.887, early mid 0.890, late mid 0.889. Drift <=-3c: n=172 (3%) hit 0.837, early 0.864, late 0.819. Flat: n=5,160 hit 0.889. Drift >=+3c: n=112 hit 0.893, early 0.849, late 0.885. NBA hit-early ask -1.53 (se 0.65) vs late -1.35; CBB -2.00 (0.75) vs -1.32; NHL -1.24 (1.82) vs -0.37. Pool size >=0.80: early 5,444, late 5,439, both 5,279.
- **Test / kill:** Holdout = legs tipping on/after 2026-12-14 PT. Re-run research/web_scout/scout357_early_vs_late_mid.py weekly. Keep the early-entry-is-free reading if the early vs late Brier gap stays <=0.001 on 3,000+ new legs. Kill it if the late mid beats the early mid by >=0.002 Brier, or NBA drift slope >=0.9 with down-drift legs above 5% of the floor pool.
- **Expected effect:** Computed in-sample: about 0.5pp per leg of extra spread cost at the early ask (about 0.7pp in CBB). For a 10-leg early ticket that is roughly 5% of payout, which a limit or mid fill could recover. That last figure is my extrapolation; fill rates are not measured.
- **Priority:** medium-high (supports early placement, standing order #4; per-leg pricing for the >=80% rule)
- **Sources:** research/web_scout/scout357_early_vs_late_mid.py; research/web_scout/scout357_early_vs_late_mid.out.txt; related: #71 (Kalshi volatility p(1-p)/tau), #93 (NFL early vs game-day), #233, #236/#350 (>=8h drift)
- **Verified:** All numbers are scout-computed this pass from on-disk tracker files; exploratory; game-clustered se. No new paper source: arXiv/Crossref/OpenAlex were rate-limited or turned up nothing new this pass.

## scout-2026-12-15-358 — Guard-rail null (tests #148): CBB holiday-break games keep home court and don't start slow (exploratory)
- **Claim:** The practitioner claim (#148: students away cost holiday home games their home court, and teams back from a long break start slowly) is not visible against CBB closing lines. Holiday home ATS and first-half scoring look like the rest of the season, and the layoff total residuals change sign from season to season (2024 +3.45, 2025 +0.73, 2026 -0.77).
- **Rule (test only):** Test only, no live change: no holiday-window home-court haircut, layoff under, or first-half slow-start term for CBB legs from Dec 15 to Jan 2. Keep using the close or late Kalshi mid. Close #148 unless the 2026-27 holdout shows home ATS <= -1.0 in true home holiday games.
- **Data:** data/cbb/games.parquet (finals, half scores, neutral, start times) + data/cbb/closing_lines.parquet (fixed-priority provider close), on disk; rest computed from each team's previous game.
- **Result (computed, exploratory):** Guard-rail null and first on-disk test of #148: CBB holiday-break games don't lose home court and don't start slow. Data: 18,802 games 2024-26 with a close and a final. True home games Dec 26-Jan 2 (n=616): home ATS vs close +0.50 (se 0.46), total residual +0.64 (se 0.65), against +0.68 for all games. When both teams had 5+ days off (n=375): home ATS -0.06 (se 0.60), total +1.18 (se 0.85), under rate 47.2%. First-half share of points was 0.4722 vs 0.4697 overall, so no slow start. Dec 15-25 home games (n=886): ATS +0.38 (se 0.37), total +1.04 (se 0.53). No holiday or layoff term on top of the close. All games: total resid +0.65 (se 0.12), home ATS -0.03 (0.08), H1 share 0.4695. Holiday, both rested 7d+: n=300, total +1.78 (0.97), ATS +0.18. Holiday with min rest under 5d: n=241, ATS +1.37 (0.72). Non-holiday, both rested 5d+: n=2,385, total +0.51 (0.34), ATS -0.33 (0.23). By season, holiday and both 5d+: 2024 total +3.45 (1.51), ATS +2.07; 2025 +0.73, -0.66; 2026 -0.77, -1.38. Holiday, home rested and away on 3 days or less: n=31, total -2.82 (2.67), too small. February true home games: ATS +0.05 (0.17).
- **Test / kill:** Fit = 2024-26 seasons (this pass). Holdout = 2026-27 games Dec 15 2026 - Jan 2 2027 (about 1,500 games, guess). Re-run research/web_scout/scout358_cbb_holiday_layoff.py after Jan 3. Reopen #148 if true-home holiday ATS <= -1.0 (se <=0.5) or if the both-rested-5d+ total residual <= -2 with under rate >=55%.
- **Expected effect:** No edge. It prevents adding a holiday or layoff adjustment that the close already handles (the claimed effect would have been against the home side; observed effect is about 0, se 0.5).
- **Priority:** medium (time-sensitive: the window is now; guard-rail for CBB legs)
- **Sources:** research/scout/hypotheses.jsonl #148 (Bang the Over practitioner claim, no numbers); research/web_scout/scout358_cbb_holiday_layoff.py; research/web_scout/scout358_cbb_holiday_layoff.out.txt; related: #59 (exam weeks), #144 (CBB rest differential), #352 (team HCA null)
- **Verified:** All numbers are scout-computed this pass from on-disk CBB parquet files; exploratory; naive per-game se (each game appears once). Neutral sites are excluded from the home-court lines only.

## scout-2026-12-15-359 — NFL weeks 15+ games with a bad team went over the close total (ATS null)
- Claim: Weeks 15-18 games with a team at <=.300 (10+ games) beat the closing total by +1.83 (se 0.77, n=302) in 2006-25 and +3.30 (se 1.02, n=160) in 2016-25. Control: weeks 11-14 bad-team games -0.41 (se 0.73, n=314); weeks 15+ with no bad team +0.44 (se 0.52, n=709). 2006-15 was null (+0.17, se 1.15). Dome/closed games +4.01 (se 1.38, n=87); outdoor wind>=15 +0.09 (n=43). Bad-team ATS -1.23 (se 0.73), cover 49.7%: no side edge.
- Rule: guard-rail: no under or alt-under legs in weeks 15-18 when either team is <=.30. Over lean only after a forward check. Spreads and moneylines unchanged.
- Data: data/raw/nfl_games.csv (nflverse), with pregame records built from prior results.
- Result (exploratory, computed): see research/web_scout/scout359_nfl_late_bad_teams.out.txt. Many cuts, no multiple-test adjustment.
- Test/kill: hold out 2026 weeks 15-18 plus 2027; kill if over the close by less than +0.5 or overs cover under 52% at n>=40.
- Expected effect: guess, avoids under legs in a spot that has run over; direct over edge uncertain.
- Priority: medium-low
- Sources: research/web_scout/scout359_nfl_late_bad_teams.py and .out.txt; data/raw/nfl_games.csv
- Verified: computed on repo data, exploratory
- Note: scout-2026-12-15-358 (CBB holiday window) largely repeats scout-2026-12-08-227, which reached the same null; treat #358 as a confirmation, not a new idea.

## scout-2026-12-15-360 — Grid floors are one experiment, not four (multivariate e-process for the floor grid)
- Claim: Nested cal_p floors (>=0.70/0.75/0.80/0.85) test nearly the same legs. Daily mean y-ask correlates 0.78-0.95 between floors (y-mid 0.80-0.96) over 11 days, 13,580 near-tip settled legs, 553 games (Dec 3-13). Disjoint bands range -0.63 to +0.50 with no common sign. Four per-floor gates carry about one arm's worth of information.
- Rule (shadow only): score the grid on disjoint bands (0.70-0.75, 0.75-0.80, 0.80-0.85, 0.85+). Run one covariance-aware multivariate e-process (Arnold, Masini, Ziegel, arXiv 2612.14533) next to the averaged univariate e-process (#76). H0: every band mean <= 0. Promote only at e >= 20.
- Data: research/forward_tracker/log.jsonl + results.jsonl (on disk); data/real_kalshi_combos.jsonl for grid tickets.
- Result (exploratory, computed): y-ask by floor -1.01 / -1.03 / -1.22 / -1.15 pp (cl se 0.42-0.46); y-mid +0.02 / +0.03 / -0.12 / +0.00 pp. No floor beats price; the gap to ask is the spread.
- Test/kill: holdout is settlements from Dec 16 2026. Injected +1/+2 pp band edges via game-clustered resampling of real days. Compare days-to-e=20 and false-alarm rate. Kill the multivariate version if it is not at least 20% faster at +2 pp, or if its false-alarm rate is over 5%.
- Expected effect: process gain (fewer false promotions, faster detection). The speed-up size is a guess.
- Priority: medium
- Sources: https://arxiv.org/abs/2612.14533 (abstract only); research/web_scout/scout360_nested_arm_corr.py and .out.txt; related #76, #237, #354
- Verified: abstract read via arXiv API; numbers scout-computed from repo files, exploratory


## scout-2026-12-16-361 — NHL 'PP surge' is mostly the usual early-season whistle (guard-rail + PP month factor)
- Claim: Across 2023-25, penalties per game (both teams) fell from 7.37 in Oct-Nov to 6.75 (Dec), 6.66 (Jan-Feb) and 6.61 (Mar-Apr). PP goals went 1.41 to 1.34, 1.37 and 1.30. Total goals stayed flat: 6.20 / 6.15 / 6.15 / 6.22. October is the highest month every season. 2026-27 October on disk (pens 7.70, PPG 1.49, n=140) looks like past Octobers. The publicized 2026-27 PP rise (NHL Insight: 1.42 PP goals/game vs 1.22 last season) is likely partly this seasonal pattern.
- Rule (model only): scale season-to-date PP rates by a month factor fitted on 2023-25 (PP goals: Mar-Apr about 0.92x Oct-Nov). No totals bump.
- Data: data/projection_cache/nhl_situ/team_games.pkl. Still needed: player PP TOI share; 2026-27 games after Oct 20.
- Test/kill: holdout 2026-27 Jan-Apr. Kill if Jan-Apr PP goals/game land within 2% of the Oct-Dec 2026 rate, or if the PP-reliant vs non-PP over gap is under 1 pp (n>=1,500 props).
- Expected effect: small, a 5-8% PP-goal drop (computed). Prop impact of 1-3% of mean points is a guess.
- Priority: low-medium
- Sources: https://nhlinsight.com/blog/nhl-scoring-pace-2026-27-goals-record/; research/web_scout/scout361_nhl_pp_regime.py and .out.txt; related #22, #129, #315
- Verified: article quoted; the rest scout-computed, exploratory


## scout-2026-12-16-362 — NBA whistle fades through the season, but isn't #314's January over penalty
- Claim: Team FTA per game (2023-26) was 23.20 in Oct-Dec, 21.99 in Jan and 21.56 in Feb-Apr. Fouls went 19.9 to 18.7 to 18.4. Points stayed flat at 115.1 / 114.1 / 114.2. In January, points-prop overs ran -0.049 (high FT-rate tercile) and -0.048 (low tercile), so FT reliance doesn't explain the January penalty.
- Rule (model only): use a month factor on season-to-date FTA inputs (Jan about 0.95x, Feb-Apr about 0.93x Oct-Dec). Keep #314 as a flat January shift.
- Data: data/nba_factors/player_features.pkl; data/projection_cache/nba_points_scored.pkl. Still needed: 2026-27 box scores and Jan 2027 props (offline export).
- Test/kill: holdout 2026-27. Kill the month factor if Jan-Feb FTA lands within 2% of Oct-Dec. Kill the 'not FT reliance' finding if high-FTr January overs come in 2+ pp worse than low-FTr (n>=1,500).
- Expected effect: small; mainly rules out a mechanism.
- Priority: low-medium
- Sources: https://www.sportsrec.com/explainers/nba-points-of-emphasis-2026-27-push-offs-screens-flops/; research/web_scout/scout362_nba_whistle_month.py and .out.txt; related #314-316, #361
- Verified: scout-computed, exploratory


## scout-2026-12-16-363 — Guard-rail: cold NFL games don't go under the close (real temp is on disk)
- Claim: data/raw/nfl_games.csv has game-day temp and wind (2006-2026), which #341 thought was missing. Outdoor games under 32F with wind <15 ran +1.98 vs the close at 20-32F (se 1.29, n=111) and -0.39 under 20F (se 2.37, n=38). The close already sits 1-2 points lower in Dec-Jan cold (41.5-42.2 vs 43.4-44.1). Dome visitors at <=32F: ATS -0.09 (se 1.65, n=55).
- Rule: no cold-weather under or dome-team fade. Wind stays the weather input. Re-run #341 with real temp.
- Data: data/raw/nfl_games.csv; NWS forecasts for 2026 weeks 16-18.
- Test/kill: holdout 2026 weeks 15-18, playoffs and 2027. Allow a cold under only if <32F games run 1.5+ under with under% >=55 at n>=60.
- Expected effect: no edge; it avoids a 1-2 point total lean (computed).
- Priority: medium-low (timely)
- Sources: research/web_scout/scout363_nfl_temp_totals.py and .out.txt; related #52, #341, #359
- Verified: scout-computed, exploratory


## scout-2026-12-16-364 — NFL late-season divisional unders have decayed; rematch/revenge is null
- Claim: In weeks 13-18 of 2006-15, divisional games ran -1.72 vs the close while non-div ran +2.82 (gap +4.54, se 0.95). In 2016-25 the gap is +0.54 (se 0.93). For same-season rematches (n=975), game-1 ATS doesn't predict game 2 (slope +0.010, se 0.033). Teams that lost game 1 by 21+ went -1.81 ATS in game 2 (se 1.00).
- Rule: no divisional-under or revenge term for weeks 16-18 legs or the model. Filed as a decayed trend.
- Data: data/raw/nfl_games.csv
- Test/kill: holdout 2026 weeks 13-18 plus 2027. Reopen only if the div gap is 2+ (se <=1.0), or 21+ point losers cover >=55% (n>=60).
- Expected effect: none; avoids a dead angle.
- Priority: low
- Sources: research/web_scout/scout364_nfl_div_rematch.py and .out.txt; related #262, #330, #359
- Verified: scout-computed, exploratory


## scout-2026-12-16-365 — NHL props over-adjust for backup goalies (lean unders/NO vs backups)
- Claim: Against an opposing backup (season-to-date start share <0.35), skater point overs hit 0.428 vs a no-vig 0.478 (y-mkt -0.050, cl se 0.019, n=1,215), compared with -0.019 against starters (n=2,890). The gap had the same sign in all 3 seasons. Backups allowed 3.12 GA/game vs 3.07. SOG overs: -0.041 vs -0.011, but the seasons are mixed. This runs opposite to #127's underreaction idea.
- Rule (shadow): tag NHL legs with the opposing goalie's start share. Log a +2 pp shadow bump on point under/NO legs and -2 pp on overs vs backups (size guessed).
- Data: nhl_situ/team_games.pkl, nhl_points/sog_scored.pkl (on disk); Daily Faceoff confirmations forward.
- Test/kill: holdout 2026-27. Kill if the props gap is > -0.01 at n>=1,000. Adopt only if Kalshi NO legs vs backups beat mid by >=1.5 pp (se <=1.0, >=60 games).
- Expected effect: +1-3 pp on those legs (guess).
- Priority: medium
- Sources: research/web_scout/scout365_nhl_backup_goalie_props.py and .out.txt; related #127, #74, #286
- Verified: scout-computed, exploratory; backup label is a proxy


## scout-2026-12-16-366 — NFL props after a starting-QB change: null (TESTABLE_IDEAS #5 closed)
- Claim: Receptions over y-mkt after a QB change -0.003 (cl se 0.022, n=598, 99 games) vs -0.007 with the same QB. Receiving yards +0.005 vs -0.002. Rushing yards -0.026 vs -0.026. Primary targets after a change -0.016 vs -0.028. Season signs flip.
- Rule: no QB-change term for NFL prop legs.
- Data: data/raw/nfl_games.csv; nfl_*_scored.pkl
- Test/kill: holdout 2026 wk15-18 + playoffs + 2027. Reopen only on a >=3 pp gap (se <=1.5) over >=150 change team-games.
- Expected effect: none
- Priority: low
- Sources: research/web_scout/scout366_nfl_qb_change_props.py and .out.txt; TESTABLE_IDEAS #5
- Verified: scout-computed, exploratory


## scout-2026-12-16-367 — Wong-teaser legs: dog side holds near 0.78, favorite side has decayed
- Claim: +1.5..+2.5 dogs covering +7.5..+8.5: 0.777 (2016-25, n=449), 0.789 (2023-26, n=227). -7.5..-8.5 favs covering -1.5..-2.5: 0.725, then 0.627 (2023-26, n=83). Two-team break-even is 0.7385. One-key-number controls are ~0.68 in 2023-26.
- Rule: shadow prior ≈0.78 for close-line small dogs at +7.5..+8.5 alt spreads. No Wong favorite legs.
- Data: data/raw/nfl_games.csv; Kalshi alt-spread asks going forward
- Test/kill: holdout 2026 wk15-18, playoffs and 2027. Kill if the dog leg is <0.74 on >=60 legs, or if hit minus ask is <=0.
- Expected effect: about +4 pp vs the two-team break-even (historical); the Kalshi price is untested
- Priority: medium
- Sources: research/web_scout/scout367_nfl_wong_teaser.py and .out.txt; boydsbets.com/nfl-teasers; deucescracked Wong teaser explainer
- Verified: scout-computed, exploratory


## scout-2026-12-16-368 — First NFL test of SCH-P07 (Fodor et al. ML-vs-spread, the paper's own sport): guard-rail null for NFL sides. At a fixed close spread and spread juice, a richer-than-usual ML nudges the cover margin (+5 to +8 pts per logit, ~0.4-0.6 pts per sd of the ML residual) but the ML-favored side covers only 0.47-0.52 in every residual bin, below the 52.4% break-even. Keep #258's ML-residual tilt CBB-only.
- Idea: SCH-P07 (Fodor et al. 2012) was an NFL paper, but only CBB had been tested (#258, positive). This runs it on NFL book closes.
- Rule: Do not add an ML-minus-spread residual tilt to NFL spread or alt-spread legs. If anyone wants it, cap at +0.5 pts per sd of e (e = logit(no-vig ML p) minus fit on spread, spread^2, spread^3, logit(no-vig spread juice)) and only as a shadow feature.
- Data: data/raw/nfl_games.csv (nflverse schedule: spread_line, home/away_spread_odds, home/away_moneyline, result), REG season 2006-2026, |spread|<=17, n=5,259 games with all odds; 2026 n=194 so far.
- Test: Fit e on prior seasons, roll forward one season at a time (holdouts 2021..2026). Measure slope of home cover margin (result - spread_line, pushes dropped) on e, and ML-favored-side cover rate by |e| bin. Kill rule for any NFL use: pooled rolling-holdout top-bin cover < 0.524 (already met).
- Result (exploratory): Exploratory, scout-computed. Train 2006-2020: slope +6.66 pts/logit (se 2.86), winsorized +7.69 (se 3.09); ML-side cover by |e| bin 0.494 / 0.520 / 0.524 / 0.490 (n 1031/962/935/669). Pooled rolling holdout 2021-2026 (n 1,508 non-push): slope +5.22 (se 3.87), winsorized +5.08 (se 4.06); ML-side cover by |e| bin <0.03 0.468, 0.03-0.06 0.514, 0.06-0.10 0.488, >=0.10 0.510 (n 404/358/338/408). Per-season holdout slopes 13.3, 9.0, -14.0, 9.5, 8.4, -2.2 (se ~7.5-10.9). sd of e ~0.08 logit, so the effect is ~0.4-0.6 pts per sd.
- Expected effect: None usable for NFL sides; at most ~0.5 pt margin nudge (computed, noisy). Guard-rail: stops porting #258 to NFL.
- Priority: low (guard-rail). Related: SCH-P07, #258, #15.
- Sources: research/web_scout/scout368_nfl_ml_vs_spread.py, research/web_scout/scout368_nfl_ml_vs_spread.out.txt, research/scout/papers_library.md (SCH-P07, Fodor et al. 2012), data/raw/nfl_games.csv
- Verified: numbers computed by scout this run from on-disk nflverse closes (single-source lines, timing of ML vs spread capture unknown); Fodor claim taken from SCH-P07 entry, not re-read; not preregistered

## scout-2026-12-16-369 — NFL home-venue total residual is sticky and the close doesn't fully price it: a home team's mean (final - close total) in one 5-year block predicts the next block (team corr 0.23-0.28, slope 0.23-0.32; 2021-25 -> 2026 corr 0.23, slope 0.53). Dallas at AT&T leads (+3.31 2016-20, +6.40 2021-25, +14.2 n=7 in 2026, road games flat), and it is why retractable-closed games look like overs (non-DAL closed 2021-25: +1.48, 49.3% over).
- Idea: roof check (retractable open vs closed, never logged) turned up a closed-roof over lean that is really one venue; tested whether home-venue total residuals persist across 32 teams.
- Rule: Shadow: total_adj = close_total + k * mean_resid_home_prior5 (k ~0.25-0.3 from block slopes; guess-sized). Check alt-over (line-7) and alt-under (line+7) leg hit rates by adjusted-minus-close bin. Never more than +/-2 pts.
- Data: data/raw/nfl_games.csv (nflverse REG season: total, total_line, home_team, roof, stadium), 2011-2026 on disk; Kalshi NFL total ladder receipts for a price check.
- Test: Rolling: for each season 2021-2026 compute each home team's prior-5-season residual (excluding current season), regress the current-season residual on it with game-clustered se; holdout = 2026 (and 2026-27 playoffs). Kill if the pooled rolling slope < 0.1 or its CI includes 0, or if alt-over line-7 hit rate in the top adjusted bin doesn't beat the Kalshi ask + fee.
- Result (exploratory): Exploratory, scout-computed on data already looked at (stadium split found after browsing roof cuts, so DAL alone is a mined result; the 32-team block persistence is the honest test). Roof 2021-25: closed n=178 +2.40 (se 0.99) 52.0% over; dome n=252 +0.81 (se 0.87); outdoors n=897 -0.17 (se 0.42). Alt over line-7 hit: closed 0.753, dome 0.694, outdoors 0.682 (2021-25); 2026 closed 0.864 (n=22). DAL home 2021-25 n=42 +6.40 (se 2.26) 64.3% over; DAL away n=43 +0.97 (se 1.76). Block persistence of home-team residual across 32 teams: 2011-15->2016-20 corr 0.229 slope 0.231; 2016-20->2021-25 corr 0.278 slope 0.318; 2021-25->2026 corr 0.232 slope 0.526.
- Expected effect: Guess: +1 to +2 pts on totals for the top 3-5 home venues (DAL, DET, CIN, PHI, IND in 2021-25 order), lifting alt-over line-7 legs there a few pp. Could be close to zero after Kalshi fees.
- Priority: medium-low. Related: #359, #363, #364 (other NFL totals guard-rails), FACTORS_NFL dome row.
- Sources: research/web_scout/scout369_nfl_home_total_resid.py, research/web_scout/scout369_nfl_home_total_resid.out.txt, data/raw/nfl_games.csv
- Verified: numbers computed by scout this run from on-disk nflverse closes (single source, close time unknown); not preregistered; DAL split is post-hoc

## scout-2026-12-16-370 — Guard-rail null: NFL head-referee over/under records do not persist vs the close. Season-to-season ref mean total residual corr -0.096 (299 ref-pairs, >=10 games each, 2006-2025); a ref's prior-3-season mean (>=30 games) predicts current game residual with slope +0.04 (se 0.14) in 2010-20 and -0.38 (se 0.22) in 2021-25. Top-20% 'over refs' went 50.6% over in 2021-25 vs 52.5% for bottom-20%.
- Idea: NFL head refs are announced before games and ref O/U records are widely sold; never tested here (NHL #22 and NBA #264 were).
- Rule: Do not add a referee total adjustment or pick NFL over/under or alt-total legs by head-referee O/U record. Penalty-type crew effects (#56 / FACTORS_NFL referee row) remain untested and are separate.
- Data: data/raw/nfl_games.csv referee column (head referee), REG season, 7,031 games with a ref listed 1999-2026 (2026 only 60 with ref and a prior: column mostly empty this season).
- Test: Season-to-season corr of ref mean (final - close total); rolling prior-3-season ref mean -> current-game residual slope and top/bottom quintile over rates, 2010-20 / 2021-25 / 2026. Kill rule for any ref-total feature: rolling slope CI must exclude 0 positive; already failed.
- Result (exploratory): Exploratory, scout-computed. Season->season corr -0.096, slope -0.096 (n=299). Prior-3yr slope: 2010-20 +0.037 (se 0.14, n=2,300), 2021-25 -0.381 (se 0.221, n=1,197), 2026 -0.71 (se 1.59, n=60). Top-20% ref residual 2010-20 +1.01 (53.2% over) vs bottom +0.55 (51.2%); 2021-25 top +0.35 (50.6%) vs bottom +1.95 (52.5%).
- Expected effect: None; guard-rail against a common betting-site angle.
- Priority: low (guard-rail). Related: #22 (NHL crews persist, PP opps), #264 (NBA refs barely persist), #56.
- Sources: research/web_scout/scout370_nfl_ref_totals.py, research/web_scout/scout370_nfl_ref_totals.out.txt, data/raw/nfl_games.csv
- Verified: computed by scout this run from on-disk nflverse schedule (single-source closes; head ref only, not full crew); not preregistered

## scout-2026-12-16-371 — NFL team-specific home-field edge vs the spread is unstable, not a usable prior yet: a team's home-minus-road ATS residual had no block-to-block persistence in 2006-20 (32-team corr -0.015, -0.105) but corr 0.345 (slope 0.30) 2016-20->2021-25 and 0.277 into 2026 so far. Same split as CBB null #352 in the old era; possibly a post-2020 (crowds/travel) regime.
- Idea: #369 found NFL home-venue totals persist; checked whether team-specific home-field ATS does too (CBB version #352 was null).
- Rule: Shadow only: home_margin_adj = k * prior5 (home-minus-road ATS residual)/1, k ~0.3 from the 2016-20->2021-25 slope (guess-sized), capped +/-1.5 pts. No live use.
- Data: data/raw/nfl_games.csv REG season, location=='Home' (neutral sites dropped), spread_line, result, 2006-2026.
- Test: Rolling by season 2021-2026: prior-5-season team HFA residual -> current home cover margin, game-clustered se. Kill rule: drop if full-2026 32-team block corr < 0.15 or the rolling slope CI includes 0.
- Result (exploratory): Exploratory, scout-computed. Home-minus-road ATS corr/slope: 2006-10->2011-15 -0.015/-0.014; 2011-15->2016-20 -0.105/-0.103; 2016-20->2021-25 0.345/0.298; 2021-25->2026 0.277/1.059 (2026 = ~half season, ~4 home games per team). Home-only ATS corr: 0.211, 0.036, 0.268, 0.391.
- Expected effect: Guess: at most ~0.5-1 pt for extreme teams; likely zero if the old-era null is the truth.
- Priority: low. Related: #352 (CBB team HCA null), #369 (NFL home-venue totals persist), #158.
- Sources: research/web_scout/scout371_nfl_team_hfa_ats.py, research/web_scout/scout371_nfl_team_hfa_ats.out.txt, data/raw/nfl_games.csv
- Verified: computed by scout this run from on-disk nflverse closes; not preregistered

## scout-2026-12-16-372 — NFL outdoor grass games have run under the close since 2016 while outdoor turf games ran over; after dropping CIN/PHI home games (top #369 venues), 2021-25 outdoor grass went 44.5% over (mean -0.99, se 0.52, n=581) vs turf 50.7% (+0.34, se 0.91, n=203). Surface is tangled with venue (only ~6 outdoor-turf homes), and the 2026 surface column is mostly empty.
- Idea: surface (grass vs turf) never tested vs the close here (only mentioned as an ELWAY input in #158). Searched Crossref/arXiv for new papers first: only already-logged rivalry paper (10.1007/s12197-026-09786-6) and Elsevier Basketball Studies items without readable abstracts; Firecrawl skipped (below credit floor).
- Rule: Shadow: outdoor grass total_adj = close - ~0.5 pts (guess, about half the 2021-25 residual); combine with #369 venue prior so the two are not double-counted (fit both together). No turf adjustment beyond the venue prior.
- Data: data/raw/nfl_games.csv surface + roof + stadium, REG 2006-2026. 2026 surface is blank for 81 of 124 outdoor games: backfill from stadium (fixed per venue) before any holdout.
- Test: Fit outdoor total residual ~ grass + home-venue prior (#369) + wind on 2016-2025; hold out 2026 with surface backfilled. Kill if the grass coefficient in the joint fit is > -0.3 pts or the 2026 grass under rate is < 52.4%.
- Result (exploratory): Exploratory, scout-computed. Outdoor grass mean residual / over%: 2006-15 +0.60 / 49.0% (n=1,287); 2016-20 -0.27 / 48.7% (n=711); 2021-25 -0.70 / 45.4% (n=621), excl CIN/PHI -0.99 / 44.5% (n=581); 2026 +1.65 / 50.0% (n=34). Outdoor turf: 2006-15 +1.12 / 52.4% (n=591); 2016-20 +0.55 / 51.4%; 2021-25 +1.15 / 52.3% (n=244), excl CIN/PHI +0.34 / 50.7%. 2021-25 turf by home: CIN +5.16, BUF +2.41, SEA +1.61, NE +1.05, NYJ +0.34, NYG -3.65 (about 40 games each). Grass alt-under line+7 hit 0.730 vs turf 0.700 (2021-25 excl CIN/PHI).
- Expected effect: Guess: 0.3-0.7 pt lower totals at outdoor grass venues; alt-under line+7 legs maybe +1-3 pp there. May vanish in the joint venue fit.
- Priority: medium-low. Related: #369 (venue persistence), #363 (cold null), #359 (wind).
- Sources: research/web_scout/scout372_nfl_surface_totals.py, research/web_scout/scout372_nfl_surface_totals.out.txt, data/raw/nfl_games.csv
- Verified: computed by scout this run from on-disk nflverse closes; not preregistered; CIN/PHI exclusion chosen after #369

## scout-2026-12-16-373 — NFL no-vig closing ML is a well-calibrated (if anything slightly underconfident) source for >=80% legs: favorites priced >=0.80 no-vig won 86.2% vs 84.9% implied (2006-25, n=579, +1.3 pp, se 1.4); 0.85-0.90 band +2.2 pp (2006-15), +6.2 pp (2021-25, n=60, se 3.2). No haircut is needed for NFL heavy-favorite ML legs at book no-vig p; the cost is only the Kalshi ask + fee gap.
- Idea: top priority is calibrated per-leg p for the >=80% rule; NFL heavy-favorite ML calibration at the close had not been tabled here (#15 is ROI, not calibration).
- Rule: Leg filter: NFL favorite ML qualifies for the 80% floor when book no-vig close p >= 0.80 (no cal haircut). Price check: take it only if Kalshi ask + fee <= no-vig p + 0.01. Use margin sd ~12.4-13.2 (by |spread| bucket) for alt-spread rungs.
- Data: data/raw/nfl_games.csv home/away_moneyline (nflverse close), result, REG 2006-2026; Kalshi NFL game asks from receipts for the price check.
- Test: Calibration table by no-vig band on 2006-2025; holdout 2026 season and 2026-27 playoffs. Kill rule: if the 2026+ >=0.80 band win rate falls >3 pp below mean implied p across n>=60, restore a haircut.
- Result (exploratory): Exploratory, scout-computed. Win - implied by band (n): 2006-15 0.80-0.85 +0.005 (197), 0.85-0.90 +0.022 (104), 0.90+ +0.049 (30); 2016-20 +0.028 (53), -0.014 (49), -0.025 (9); 2021-25 -0.031 (68), +0.062 (60), +0.088 (9); 2026 so far -0.095 (11), +0.129 (5), +0.087 (2). Pooled >=0.80: 2006-25 0.862 vs 0.849 (n=579, se 0.014); 2021-25 0.869 vs 0.851 (n=137, se 0.029). Fav margin minus spread sd 2016-25: |spread| 0-3.5 12.98, 3.5-7.5 12.44, 7.5-10.5 12.44, 10.5+ 13.17.
- Expected effect: Calibration, not edge: ~0 to +1.5 pp hit-rate cushion over no-vig p on NFL >=0.80 ML legs (computed, not significant). Edge depends on the Kalshi ask.
- Priority: medium (directly serves the >=80% leg rule). Related: #15 (Krieger & Shank: NFL favorites not fair), #351/#353 (near-certain Kalshi legs costly), SCH-P06.
- Sources: research/web_scout/scout373_nfl_heavy_fav_ml_cal.py, research/web_scout/scout373_nfl_heavy_fav_ml_cal.out.txt, data/raw/nfl_games.csv
- Verified: computed by scout this run from on-disk nflverse closing MLs (single source); not preregistered

## scout-2026-12-16-374 — Port #283 to NFL: power de-vig is the right reference p for NFL moneylines. Multiplicative no-vig understates favorites >=0.80 by +1.2 pp (2006-20, n=442) and +1.4 pp (2021-26, n=155); power de-vig is within 0.5 pp (-0.48 / -0.43), lowers log loss in both eras (0.60783->0.60769; 0.61091->0.61066), and lets ~40% more NFL ML legs clear 0.80 in 2021-26 (219 vs 155) while staying calibrated.
- Idea: #373 showed NFL no-vig favorites >=0.80 slightly underconfident; #283 found the same in CBB and fixed it with power de-vig. Checked whether the fix ports to NFL ML.
- Rule: NFL ML reference p = power de-vig of the two book prices (not multiplicative). Floor test uses power p >= 0.80; price check Kalshi ask + fee <= power p. Keep multiplicative for player props per #305.
- Data: data/raw/nfl_games.csv home/away_moneyline, result, REG 2006-2026 (mean overround 2.78%).
- Test: Brier/log loss and >=0.80 band calibration by de-vig method; fit-free, so 2006-20 vs 2021-26 is a straight out-of-sample check. Kill if the 2026-27 >=0.80 power-p legs run >3 pp under on n>=60.
- Result (exploratory): Exploratory, scout-computed. 2006-20 (n=3,696): Brier mult 0.21041 / power 0.21041 / additive 0.21040; log loss 0.60783 / 0.60769 / 0.60771; >=0.80 win-p mult +0.0120 (n=442), power -0.0048 (n=519), additive +0.0004 (n=496). 2021-26 (n=1,548): log loss 0.61091 / 0.61066 / 0.61068; >=0.80 win-p mult +0.0140 (n=155), power -0.0043 (n=219), additive +0.0086 (n=189).
- Expected effect: Calibration fix: ~1-1.5 pp higher reference p on NFL heavy-favorite ML legs, and more legs eligible for the 80% floor at no loss of calibration (computed).
- Priority: medium (80% leg rule). Related: #283 (CBB power de-vig), #284 (FL-GLM), #305 (not for props), #373, #168.
- Sources: research/web_scout/scout374_nfl_ml_devig.py, research/web_scout/scout374_nfl_ml_devig.out.txt, data/raw/nfl_games.csv
- Verified: computed by scout this run from on-disk nflverse closing MLs; not preregistered

## scout-2026-12-16-375 — First on-disk test of SCH-P06: a smooth normal(spread, sd 12.7) misprices NFL alt-spread rungs in the 0.70-0.92 band around the key number 3. 'Fav wins by >0.5/1.5/2.5' legs beat the normal by about +4 pp in both eras (2006-20 +0.040/+0.040/+0.039; 2021-26 +0.028/+0.042/+0.058), and 'fav +3.5' beats 'fav +2.5' by 2.7-4.7 pp. The step from 'fav by >2.5' to '>3.5' drops 2.4-6.1 pp. For >=80% NFL spread legs, use an empirical/key-number margin distribution, not a normal.
- Idea: SCH-P06 (logged Nov 28, never tested on disk) says key-number mass makes smooth alt-spread pricing wrong at 3/7. Tested the book-outcome half against a normal model.
- Rule: Price NFL alt-spread legs from an empirical margin pmf conditioned on the close spread (e.g. Stern-style normal plus key-number reweighting, or a per-threshold model like #37), not a single normal. Prefer rungs whose cushion contains 3 (fav +3.5 over +2.5; fav by >0.5..2.5 over >3.5) when choosing 80%+ legs, if the Kalshi ask doesn't already reflect it.
- Data: data/raw/nfl_games.csv spread_line, result, REG 2006-2026; Kalshi alt-spread rung asks from receipts for the price side.
- Test: Fit key-number pmf on 2006-2020, evaluate hit-p by rung on 2021-26 with game-clustered se (legs from one game are correlated; leg counts overstate n). Then compare Kalshi rung asks on 2026 games with the empirical p. Kill if the clustered 2021-26 gap at 0.5-2.5 rungs falls under +1.5 pp or Kalshi asks already price the key mass.
- Result (exploratory): Exploratory, scout-computed, leg-level (not clustered). All legs in band: 2006-20 mean p 0.8245 hit 0.8226 (82,121 legs); 2021-26 mean p 0.8231 hit 0.8371 (33,354). Fav>t hit-p by t, 2006-20 / 2021-26: -6.5 +0.001/+0.035; -3.5 +0.023/+0.054; -2.5 -0.004/+0.007; 0.5 +0.040/+0.028; 1.5 +0.040/+0.042; 2.5 +0.039/+0.058; 3.5 -0.022/+0.034. 2021-26 fav side overall above normal (+0.011 to +0.037 by key count), so sd 12.7 may be too wide for recent favorites too.
- Expected effect: Computed (exploratory): +2 to +5 pp true-vs-normal on 3-capturing rungs; real edge only if Kalshi asks follow a smooth curve (unknown, guess 1-3c).
- Priority: medium (80% leg rule, NFL spreads). Related: SCH-P06, #37 (per-threshold Elo), #373/#374 (NFL ML calibration).
- Sources: research/web_scout/scout375_nfl_alt_spread_keys.py, research/web_scout/scout375_nfl_alt_spread_keys.out.txt, data/raw/nfl_games.csv
- Verified: computed by scout this run from on-disk nflverse closes; sd fixed from scout373; leg-level counts overlap within games; not preregistered

## scout-2026-12-16-376 — NFL total residuals are right-skewed: deep 'over line-c' alt legs hit ~2-2.5 pp more than 'under line+c' at the same cushion; 80% needs ~11.5 pts on overs, ~12.5 on unders
- Idea: follow-up to #375 (shape, not mean). Median residual is about 0 but the right tail is long (skew 0.34 1999-2020, 0.37 2021-26), so a symmetric normal (sd 13.5) underprices deep overs and overprices deep unders.
- Rule: rate NFL alt-total legs from the 1999-2020 empirical (or skew-normal) residual cdf. 80% floor: over (line - c) needs c >= 11.5 (10.5 marginal); under (line + c) needs c >= 12.5. sd is flat across total-line buckets, so no line-scaled sd.
- Data: data/raw/nfl_games.csv (total, total_line, REG 1999-2026), on disk. Kalshi alt-total asks from receipts for the price side, not yet compared.
- Exploratory result (scout-computed; the script's '2006-20' label is actually 1999-2020, n=5,608; 2021-26 n=1,567): over -11.5 hit 0.813/0.818 vs under +11.5 0.785/0.802; over -12.5 0.832/0.844 vs under +12.5 0.807/0.816; normal says 0.803/0.823 for both. Mean residual +0.74/+0.61, median 0.0/-0.5, P(over|no push) 0.497/0.492. sd by line bucket 13.46/13.63/13.02/13.86. Season mean residual drifts (-0.84 to +1.95); skew held in both eras.
- Test: freeze the 1999-2020 cdf, score 2026-27 with game-clustered se, compare to Kalshi rung asks. Kill if the over-minus-under gap at c 10.5-13.5 is <1 pp on n>=150 games, or Kalshi already prices the skew.
- Expected effect: ~1-2 pp per leg near 0.80, opposite signs for overs and unders (computed); edge size vs Kalshi unknown (guess 1-2c).
- Priority: medium (80% leg rule, NFL totals). Related: #375, SCH-P06, #224, #369/#372.
- Sources: research/web_scout/scout376_nfl_alt_total_cushion.py, .out.txt. Verified: computed this run, not preregistered.


## scout-2026-12-16-377 — NFL side-total correlation only matters for 10+ pt favorites at main lines (corr ~0.155 both eras); fav ML + deep alt total legs combine independently
- Idea: first NFL on-disk test of the cover/over sub-test in #24. Follow-up to #376 for combo pricing.
- Rule: use independence for fav ML + alt total with cushion >= 11.5; apply corr ~0.15 only to 10+ pt favorite cover + over (dog cover + under) near the main lines; check Kalshi combo quotes for that pair.
- Exploratory result (scout-computed): corr(fav ATS resid, total resid) by spread 0-2.5/3-6.5/7-9.5/10+: 1999-2020 0.032/0.050/0.022/0.156; 2021-26 -0.048/0.047/0.026/0.154. 10+ favorites P(cover&over) 0.2262 vs 0.2211 indep (n 672), 0.3146 vs 0.2938 (n 178). Spread>=6.5: fav ML & over-11.5 joint 0.6533 vs 0.6476 indep, 0.6512 vs 0.6585; fav ML & under+12.5 0.6457 vs 0.6428, 0.6473 vs 0.6479.
- Test/kill: freeze 1999-2020 corr; 2026-27 kill if 10+ favorite corr < 0.05 on n>=80 or Kalshi already prices it.
- Expected: 0.5-2 pp on 10+ fav cover+over joint (computed); ~0 for deep alt totals with ML. Priority low-medium. Related #24, #376, #375, #60.
- Sources: research/web_scout/scout377_nfl_side_total_corr.py, .out.txt. Verified: computed this run, not preregistered.


## scout-2026-12-16-378 — NFL QB change: changed-QB teams miss the close spread by ~0.6-0.7 pts in both eras, but cover rate doesn't follow (weak mean shift, low priority)
- Idea: game-line side of TESTABLE_IDEAS #5 NFL-QB-CHANGE (props side null in #366).
- Rule: margin-model shift of about -0.5 pt (guess) for a team whose starter differs from its previous same-season game; use only for opponent-side 80% legs, never a standalone ATS bet.
- Exploratory result (scout-computed): ATS residual mean (se), cover%: 1999-2020 first start -0.67 (0.91) 46.7% n 216; vet change -0.73 (0.48) 48.2% n 795; same QB +0.07 (0.14) 50.2% n 9,504. 2021-26 first start -0.79 (1.85) 54.0% n 54; vet change -0.59 (0.77) 51.6% n 286; same QB +0.08 (0.24) n 2,602. Pooled change mean about -0.70 (se about 0.37). Totals: no difference. First-start flag biased in 1999 (file starts 1999).
- Test/kill: freeze from 1999-2020; 2026-27 kill if mean residual >= 0 or pooled t < 1.5.
- Expected: ~+1 pp on opponent >=0.80 alt-spread legs (guess). Priority low. Related #366, #158, #375.
- Sources: research/web_scout/scout378_nfl_qb_change_lines.py, .out.txt. Verified: computed this run, not preregistered.


## scout-2026-12-16-379 — Refines #376: overtime drives much of the NFL alt-total over/under asymmetry, and it sits in low totals (<=41); treat totals >46 as symmetric
- Idea: check what makes the #376 skew so the rule isn't applied where it doesn't hold.
- Rule: total <=41: over c >= 10.5, under c >= 12.5+; 41.5-46: ~11.5 both with small over tilt; >46: symmetric, c >= 12.5. Drop the over tilt on any market that settles on regulation only. KXNFLTOTAL OT settlement not checked this run.
- Exploratory result (scout-computed): OT rate 5.9% / 6.2%. Over-minus-under gap at c 10.5/11.5/12.5: all games +0.026/+0.027/+0.025 (1999-2020), +0.020/+0.016/+0.027 (2021-26); no-OT +0.014/+0.016/+0.014 and +0.001/-0.004/+0.007. By total at c 11.5: <=41 +0.038 / +0.046; 41.5-46 +0.016 / +0.022; >46 +0.029 / -0.009. Spread buckets inconsistent (no spread rule).
- Test/kill: freeze 1999-2020 bucket cdfs; kill the low-total tilt if 2026-27 <=41 gap < 1 pp on n >= 60.
- Priority medium. Related #376, #377, #375. Divisional games also checked (null, covered by #364/L02; not logged).
- Sources: research/web_scout/scout379_nfl_total_skew_ot.py, .out.txt. Verified: computed this run, not preregistered.


## scout-2026-12-16-380 — Price side of #376/#379: Kalshi NFL total ladders look symmetric, so low-total deep unders are rich (~-3.3c at ask, ~-4.7c with fee); nothing +EV, high-total deep overs closest to fair
- Idea: test whether Kalshi KXNFLTOTAL rungs price the right skew found in #376/#379. Settlement text: "collectively score more than X points" ("Full Game"), so OT counts.
- Rule: block NFL alt-unders (cushion >= 7) when the Kalshi median total <= 41 unless empirical p >= ask + fee; prefer alt-overs in games with median > 46; always price against the bucket empirical cdf.
- Exploratory result (single snapshot, 16 games Dec 17-21, 138 legs mid 0.70-0.93): emp minus mid / ask / ask+fee: <=41 under -0.025/-0.033/-0.047 (14 legs, 3 games); <=41 over -0.003/-0.011/-0.023; 41.5-46 over -0.011/-0.019/-0.033; 41.5-46 under -0.006/-0.015/-0.029; >46 over +0.005/-0.002/-0.015; >46 under +0.001/-0.007/-0.022. E.g. SEA-PHI median 39.3, under 52.5 mid 0.865 vs emp 0.825.
- Test/kill: snapshot more slates at fixed lead time and grade; kill the block if low-total deep unders hit >= ask+fee over 40+ games.
- Caveats: Kalshi median used as the line; fee formula assumed. Priority medium. Related #376, #379, #375, #351/#353.
- Sources: Kalshi public API (open KXNFLTOTAL), research/web_scout/scout380_kalshi_nfl_total_rungs_snapshot.txt.


## scout-2026-12-16-381 — Price side of #375: Kalshi NFL spread ladders over-credit 'favorite by 3.5+' (-2.5 pp at mid, ~-5c after fee); near-ML rungs in big-favorite games least overpriced
- Idea: test today's KXNFLSPREAD ladders (16 games, Dec 17-21) against the empirical margin distribution, after fitting each game's location.
- Rule: block 'fav by > t' legs, t >= 3.5, unless empirical p >= ask + fee; when a spread leg is needed for 80%, prefer the near-ML rung and price via power de-vig ML (#374).
- Exploratory result (mid / emp / emp-mid / emp-ask-fee): fav by >0.5-2.5 0.801/0.794/-0.007/-0.029 (10 legs); fav by >3.5+ 0.735/0.710/-0.025/-0.053 (11 legs, 4 games); dog +0.5..+6.5 0.811/0.809/-0.002/-0.026 (68); dog +7.5+ 0.884/0.879/-0.005/-0.023 (51). Only 3/140 legs +EV after fee (dog +1.5 in MIA-GB, SEA-PHI, SF-LAC; under 2c, small reference n). Fit worse for 11-14.5 pt favorites (rmse 2-3 pp).
- Test/kill: grade logged rung asks over 40+ games; kill the block if fav-by-3.5+ legs hit >= ask + fee.
- Priority medium. Related #375, #380, #373/#374, #351/#353.
- Sources: Kalshi public API (open KXNFLSPREAD), research/web_scout/scout381_kalshi_nfl_spread_rungs_snapshot.txt.


## scout-2026-12-16-382 — Kalshi NFL: the +1.5 rung costs 2-4c more than the same team's ML but buys only 1-3 pp; buy the ML for 80% side legs
- Idea: same-team leg choice between KXNFLGAME and the KXNFLSPREAD 1.5 rung (via NO on the opponent's 'wins by >1.5').
- Rule: take the ML unless the +1.5 ask minus the ML ask is at or below the empirical P(lose by 1 or tie) for the spread bucket (about 1.1 pp at 10+, 1.8 at 7-9.5, 2.3 at 3-6.5, 2.7 at pick'em).
- Exploratory result (16 games Dec 17-21): buffer cost mean +2.69c (favorite side) vs empirical 1.95 pp; +2.81c (dog side) vs 2.42 pp. No arbitrage (ML sits between the rungs in every game). Empirical P(fav margin = 1 / tie / = -1) by spread in the snapshot file.
- Test/kill: log both asks each slate; kill if buffer cost minus empirical value averages <= 0 over 50+ team-legs.
- Priority low (execution). Related #381, #374, #380.
- Sources: Kalshi public API (KXNFLGAME, KXNFLSPREAD), research/web_scout/scout382_kalshi_nfl_ml_vs_plus15.txt.


## scout-2026-12-16-383 — Kalshi NFL team-total ladders are too narrow: 80%-band legs rich on both sides (~-4.1c after ask+fee, worst NFL leg type checked); tails cheap at mid but not after the ask
- Idea: same location-fitted check as #380/#381, on KXNFLTEAMTOTAL (16 games, 32 teams, Dec 17-21).
- Rule: block team-total legs from 80% tickets unless empirical p >= ask + fee. Tail maker bids are research only (fills and maker fees unknown).
- Exploratory result (mid / emp / emp-mid / emp-ask-fee): overs 0.828/0.814/-0.014/-0.042 (81 legs); unders 0.839/0.829/-0.010/-0.041 (90); rich at every strike 3.5-35.5. Tails 0.07-0.30: scores-a-lot +0.010 at mid, -0.022 after fee; scores-little +0.014 at mid, -0.014 after fee. Bid-ask about 3.1c. 0/171 legs +EV.
- Test/kill: log and grade 50+ team-games; kill if 80%-band legs hit >= ask + fee.
- Priority medium. Related #380, #381, #382, #69.
- Sources: Kalshi public API (KXNFLTEAMTOTAL), research/web_scout/scout383_kalshi_nfl_team_total_rungs.txt.


## scout-2026-12-16-384 — Kalshi fee facts + maker re-score of #380-#383: taking the ask loses 2.0-4.6c per 80% NFL leg; a filled resting bid is about break-even (team-total unders +0.75c, no maker fee there), before adverse selection
- Fee facts (read live): fee_type 'quadratic' (no maker fee) for KXNFLTEAMTOTAL and KXMVENFLMULTIGAMEEXTENDED (NFL combos); 'quadratic_with_maker_fees' for KXNFLGAME/TOTAL/SPREAD, KXNBAGAME, KXNHLGAME. PDF: taker 'round up(M x 0.07 x C x P x (1-P))', maker 0.0175, rounded to the centicent; maker fee 'only charged when a trade is ultimately executed'. Correction: #380-#383 used a per-contract cent ceiling (overstated taker fee ~0.3-0.5c).
- Re-score (exact taker / maker-at-bid / maker +EV legs): total over -0.021/+0.001/35 of 63; total under -0.025/-0.002/34 of 75; fav by >3.5+ -0.046/-0.021/0 of 11; fav by >0.5-2.5 -0.024/-0.003/6 of 10; dog +0.5..+6.5 -0.020/+0.003/39 of 68; dog +7.5+ -0.020/+0.000/24 of 51; team total over -0.036/-0.001/36 of 81; team total under -0.036/+0.0075/65 of 90.
- Rule: use exact fee math; if single legs are used, rest rather than cross; never fav-by-3.5+. Applies to singles only; parlays price via the combo quote.
- Test/kill: paper-log resting bids (trade-through as fill proxy) and grade; kill if fills hit below bid + fee over 100+ paper fills. Related #136/#137 (maker adverse selection), #109, #380-#383.



## scout-2026-12-16-385 — Guard-rail null: late-season NFL heavy favorites vs 'dead' opponents are priced fine once power de-vigged; no motivation bump for 80% legs
- Idea: weeks 15-18, favorite (close no-vig >=0.80) vs an opponent with pre-game win pct <=0.36. Does 'they have nothing to play for' add win probability beyond the price?
- Rule: no. Use power de-vig of the close (#374) with no late-season motivation adjustment.
- Exploratory result (power de-vig, win vs implied): weeks 1-14 0.852/0.851 (2006-20, n 385), 0.841/0.848 (2021-25, n 126). Weeks 15+ dead dog 0.851/0.863 (2006-20, n 94, se 0.035), 0.889/0.871 (2021-25, n 45, se 0.050). Raw multiplicative no-vig made it look like +1.4 to +4.5 pp; that is the #374 favorite understatement, not motivation. Week-18 'clinched' favorite proxy (win pct >=0.75): n 11-21 per era, nothing.
- Side note (watch only): weeks 15+ totals ran +1.54 pts over the close in 2021-25 (se 0.77, n 319) vs +0.15 in weeks 1-14; not seen in 2006-15 (+0.65 vs +0.95) or 2016-20 (+0.56 vs +0.23). Guess: noise.
- Test/kill: re-run after 2026 weeks 15-18 settle; kill any motivation bump if within 1 se of power-de-vig p; drop the totals note if 2026 weeks 15-18 residual <= +0.5.
- Priority low (guard-rail). Related #373, #374, #75, #297, #364.
- Sources: data/raw/nfl_games.csv (nflverse), research/web_scout/scout385_nfl_late_dead_teams.py and .out.txt.



## scout-2026-12-16-386 — NFL Sunday/Monday-night games have gone under the close since 2016 (-2.0 pts vs other games, 9 of 10 seasons); 80%-band alt-overs in primetime are a trap
- Idea: game slot (MNF, SNF, TNF, other) vs total residual (final minus close total), and what it does to 80%-band alt-total rungs (#376/#379/#380).
- Rule: shift the MNF/SNF residual distribution down about 1.5 pts (guess) before pricing KXNFLTOTAL; block primetime 80%-band alt-overs unless empirical p after the shift >= ask + fee.
- Exploratory result 2016-25 (n 365 primetime / 2,095 other): totres -1.37 vs +0.65 (diff -2.02, se 0.75), lower in 9/10 seasons. Over(line-7.5) 0.633 vs 0.720; over(line-10.5) 0.753 vs 0.800; under(line+10.5) 0.836 vs 0.774. MNF and SNF both show it after 2020 (-1.49, -1.13); TNF doesn't (+0.91). 2006-15: no effect (+0.41, 5/10 seasons). 2026 so far (n 28): overs still lower (over(line-10.5) 0.750 vs 0.823).
- Test/kill: hold out rest of 2026 + 2027; kill if primetime-minus-other residual >= 0 over 40+ primetime games, or primetime 80%-band alt-overs hit >= ask + fee.
- Priority medium. Related #376, #379, #380, #384, #177. Folk 'primetime unders' angle, so it may decay.
- Sources: data/raw/nfl_games.csv (nflverse), research/web_scout/scout386_nfl_primetime_totals.py and .out.txt.



## scout-2026-12-16-387 — Refines #386: the MNF/SNF under survives controls (-2.02, clustered se 0.81), lives in totals >=44, and both teams underscore, so it carries to team-total unders (no maker fee)
- Idea: is #386 just total level, roof, spread or late season? And which side of the score is short?
- Rule: apply the primetime shift only at close total >=44; split it across both team totals (~-0.7 each, guess); prefer resting bids on primetime team-total unders (no maker fee, #384).
- Exploratory result 2016-25: OLS with controls, prime -2.02 (se 0.81); outdoor -1.36 (0.47); total line, spread and week>=10 near 0. Primetime minus other: outdoor 44-47.5 -3.21 (n 97), outdoor >=48 -2.20 (n 79), indoor 44-47.5 -1.77 (n 45), indoor >=48 -4.92 (n 44); outdoor <44 +1.95 (n 84). Team points vs implied: primetime fav -0.64 / dog -0.73; other +0.24 / +0.41.
- Test/kill: hold out the rest of 2026 + 2027; kill if primetime-minus-other team-score residual >= 0 over 30+ games or the <44 split reverses.
- Priority medium. Related #386, #383, #384, #379, #372.
- Sources: data/raw/nfl_games.csv (nflverse), research/web_scout/scout387_nfl_primetime_controls.py and .out.txt.



## scout-2026-12-16-388 — First-year NFL head-coach teams run ~0.5 pts worse than the close after week 4 (2006-25; -1.2 in 2021-26; -1.5 so far in 2026)
- Idea: does the market overrate teams in a new head coach's first season, and when?
- Rule: weeks 5-18, shift first-year-HC teams' cover margin down 0.5 pts (guess) when pricing side legs; ~1 pp extra cushion for >=80% legs on such favorites (guess).
- Exploratory result (team-game rows): weeks 5-18 pooled 2006-25 -0.55 (se 0.31, n 1,676, 13/20 seasons below 0); by era -0.43 / -0.06 / -1.21 (2021-26, se 0.52). 2021-26 by season -1.67, -1.61, -1.38, -1.30, +0.34, -1.53. Fav -0.47, dog -0.58. Weeks 1-4 nothing. Interim game 1: n 33, unreadable.
- 2026 first-year-HC teams (from the data): ARI, ATL, BAL, BUF, CLE, LV, MIA, NYG, PIT, TEN.
- Test/kill: hold out 2026 wks 15-18 + 2027; kill if residual >= 0 over 150+ team-games or the shift doesn't improve #375 margin-model log loss.
- Priority low. Related #371, #375, #378, #374.
- Sources: data/raw/nfl_games.csv (nflverse), research/web_scout/scout388_nfl_coach_change.py and .out.txt.



## scout-2026-12-16-389 — Guard-rail null: NFL closing spreads already price last week's result (no bounce-back / letdown adjustment)
- Idea: does a team's previous margin or previous ATS result predict its next ATS residual?
- Rule: no adjustment for 'off a blowout', 'off a big cover' or 'off a big miss' in NFL side legs.
- Exploratory result (2006-15 / 2016-20 / 2021-26): off L21+ +0.12/+1.01/+1.08 (se 0.61/0.88/0.74); off W21+ -0.50/+0.33/+0.72; off ATS miss >14 +0.70/-0.03/+1.46; off ATS cover >14 -0.55/+1.07/-0.07. All bins within ~1.7 se of zero, no stable sign across eras.
- Test/kill: revisit only if a bin shows |res| >= 1.5 with the same sign in the 2026-27 hold-out and all three eras.
- Priority low (guard-rail). Related #39, #176, #378, #388, #374.
- Sources: data/raw/nfl_games.csv (nflverse), research/web_scout/scout389_nfl_prev_margin.py and .out.txt.



## scout-2026-12-16-390 — Urban (2025) 'legendary coach' successor check: null on disk; the #388 new-coach fade sits in weeks 5-9 after a quickly fired coach (-1.92, se 0.59)
- Source: Urban, T. L. (2025), 'Succeeding a Legendary Coach: A Preliminary Investigation Into the NFL Betting Market', IJSF, doi 10.32731/ijsf/202.052025.01. Abstract: "We find a potential bias early in the following season before the market appears to adjust to the new coach." (direction not stated in the abstract; full text not read). Also logged as a caution: Imbrogno and Staggs (2025, JGBE, doi 10.5750/jgbe.v17i1.2130): "six of these supposedly profitable strategies identified previously in the literature fail to hold up over other time frames."
- Exploratory result (2002-26, team-game rows): replacing a coach with 8+ seasons: wk1-4 +0.31 (n 75, se 1.25), wk5-9 -0.64, wk10+ -0.15. Replacing a coach with 3 or fewer: wk1-4 -0.05, wk5-9 -1.92 (n 453, se 0.59), wk10+ -0.06. Tenure 4-7: +0.94 / -0.17 / -0.53.
- Rule: narrow #388 to weeks 5-9 after a short-tenure replacement (guess -1 pt); no legend-successor adjustment.
- Test/kill: hold out 2027; kill if wk5-9 short-tenure residual >= 0 over 40+ team-games.
- Priority low. Related #388, #378, #375.
- Sources: links above; research/web_scout/scout390_nfl_legend_successor.py and .out.txt.



## scout-2026-12-16-391 — Guard-rail null: NFL closing total juice adds nothing beyond the number; center alt-total ladders on the close alone
- Idea: does a juiced over (e.g. -115/-105) mean the true median sits above the posted total?
- Rule: no juice-based shift to the total-residual distribution (#376/#379/#386/#387).
- Exploratory result: over-hit slope on (no-vig pO - 0.5) -0.49 (se 0.93), -0.11 (1.14), +1.47 (1.37) by era (1.0 = priced right). Juiced-over bin (pO .51-.53) hit 0.503/0.500/0.494; juiced-under bin (.47-.49) 0.508/0.498/0.471 over. Only 39 games outside 0.47-0.53. Hold 0.024/0.026/0.041 (2021-26 jump may be a data-source change, not checked).
- Test/kill: revisit only if the 2026-27 hold-out slope's 95% CI excludes 0 with the 2021-26 sign.
- Priority low (guard-rail). Related #376, #379, #386, #387, #368.
- Paper scan this run: Hegarty and Whelan (2025, OEP, doi 10.1093/oep/gpaf023; FLB from imperfect bookmaker competition) and Whelan (2025, SJPE, doi 10.1111/sjpe.70017; insiders in the Shin model) read at abstract level; not logged as new because the liquidity/FLB angle is already covered (#12, #36, #83, #178, #318).
- Sources: data/raw/nfl_games.csv (nflverse), research/web_scout/scout391_nfl_total_juice.py and .out.txt.



## scout-2026-12-16-392 — NBA port of #283/#374: power de-vig beats multiplicative on NBA moneylines (2026-27 so far); +2 pp reference p for 0.80+ favorites
- Idea: which de-vig gives the right reference p for NBA ML legs under the 80% rule?
- Rule: power de-vig of the DK/consensus ML (a^k + b^k = 1) as the reference p for KXNBAGAME legs.
- Exploratory result (290 games, Oct 20 - Dec 16, ESPN pickcenter DK lines): log loss power 0.5857 vs mult 0.5877. Power p >=0.80: n 45, won 0.933 (42/45) vs power 0.861 vs mult 0.839. >=0.75: n 79, 0.861 / 0.825 / 0.805. Mid bins near calibrated. The beyond-power gap is about 1.4 se, so treat it as noise for now.
- Caveat: pickcenter line timing (close vs earlier) not verified; DK hold ~4.2%.
- Test/kill: hold out games from Dec 17 on; kill if mult wins log loss over 300+ games or 0.80+ favorites win below power p over 100+ legs.
- Priority medium. Related #283, #374, #373, #168, #305.
- Sources: data/raw/nba_v2/summary/, research/web_scout/scout392_nba_ml_devig_2026.py and .out.txt.



## scout-2026-12-16-393 — NBA total residuals are symmetric (no NFL-style skew), but 80%-band shoulders look ~2.6 pp thinner than normal (weak, 290 games)
- Idea: port #376 (NFL total-residual shape) to the NBA, using the 2026-27 DK totals in the ESPN summaries.
- Rule: price KXNBATOTAL 80%-band legs off an empirical residual CDF (or t / OT-mixture), not normal(sd); empirical p >= ask + fee.
- Exploratory result: mean -0.04, skew 0.02, sd 17.63. Cushion 14.5: over and under both 0.769 vs normal 0.795; 10.5: 0.693/0.714 vs 0.724; 18.5: 0.859/0.855 vs 0.853. OT 4.8%, +15.4 per OT game.
- Caveat: ~1 se; needs 2021-26 NBA closing totals (not on disk) to confirm.
- Test/kill: fit 2021-25, hold out 2026-27; kill if shoulder gap within +/-1 pp on 1,000+ games.
- Priority low. Related #376, #379, #380, #260, #392.
- Note: tried a live KXNBATOTAL price-side check, but tonight's (Dec 16) games had already tipped or were close to tipping, so I left the prices out (live ladders are not pregame).
- Sources: data/raw/nba_v2/summary/, research/web_scout/scout393_nba_total_cushion_2026.py and .out.txt.



## scout-2026-12-16-394 — NBA spread residual sigma shrinks with spread size (alt-spread 80% band)
- Claim: NBA 2026-27 favorite residual (margin minus |spread|), 290 games Oct 20 - Dec 16 (ESPN pickcenter DK lines): mean -0.06, sd 14.43, skew 0.29, fav cover 0.500. Overall 80% band matches a normal (fav at |spr|-12.5 hit 0.800 vs 0.807 normal; dog +|spr|+12.5 hit 0.831).
- By spread: sd 15.22 (|spr|<=4.5, n 136), 14.13 (5-8.5, n 89), 13.04 (>=9, n 65). Big favorites at |spr|-14.5 covered 0.923 vs 0.867 normal (about +5.6 pp, about 1.7 se). Exploratory.
- Rule: P = Phi(c / sigma(|spr|)), sigma falling with |spr| (slope is a rough guess, fit on 2021-26).
- Data: on disk for 2026-27 only; need 2021-26 NBA closes + finals and Kalshi KXNBASPREAD asks.
- Measure: MLE sigma(|spr|) on 2021-26, hold out 2026-27; kill if slope not <0 at |t|>2 or holdout Brier on >=80% rungs not better than constant sigma.
- Expected (guess): +2 to +4 pp on big-fav cushion legs, wider on pick'em games. Priority medium.
- Sources: research/web_scout/scout394_nba_spread_cushion_2026.py (+ .out.txt); related #150 (NCAAB COOPER sigma), #393 (NBA totals).
- Verified: computed on disk, exploratory.


## scout-2026-12-17-395 — Kalshi KXNBASPREAD underprices small-spread sigma vs KXNBATOTAL (first live price-side check of #393/#394)
- Claim: First live price-side check of #393/#394 on Kalshi NBA alt ladders (10 open games, Dec 17 3:32 PM PT / 2026-12-17T23:32:33Z: 3 Dec 17 near-tip, 7 Dec 18 overnight; 330 KXNBASPREAD + 290 KXNBATOTAL markets; both verified fee_type `quadratic_with_maker_fees`, mult 1), scored against 303 completed 2026-27 NBA games (`data/raw/nba_v2/summary/*.json`, Oct 20-Dec 17; spread sd 14.43, buckets <=4.5 sd 15.33 n=144, 5-8.5 sd 14.09 n=91, >=9 sd 12.80 n=68; total sd 17.48). Exploratory, single snapshot.
- Kalshi KXNBASPREAD already lowers implied sigma with |spread|, but at ~1/3 the empirical slope: `sigma = 14.00 - 0.081*|spr|` (n=10, r=-0.688) vs empirical ~`-0.25*|spr|`. On the 3 tight near-tip Dec 17 games (bid-ask 1.29c), KXNBASPREAD implied sigma is 13.38 (~1.05 pts narrower than pooled 14.43, ~1.9 pts narrower than <=4.5 sd 15.33), so 0.70-0.93 legs (n=42) are rich at mid (-0.60 pp pooled / -2.00 pp bucketed) and lose -2.17c / -3.56c after ask + taker fee (maker bid -0.21c / -1.60c before adverse selection).
- Across all 142 KXNBASPREAD 0.70-0.93 legs: -2.83c pooled (4/142 +EV) / -3.59c bucketed (16/142 +EV). Small/mid spreads lose heavily at ask+fee (<=4.5: -4.34c bucketed, n=99; 5-8.5: -3.29c, n=28; fav_plus -4.67c vs dog_plus -2.81c). Only the single >=9 game (LACMIA, spr 10.47, Kalshi sigma 13.30 vs empirical 12.80) was +0.83c bucketed (10/15 legs +EV; n=1 game caveat).
- KXNBATOTAL near-tip implied sigma (17.35, 3 games, bid-ask 1.20c) matches empirical sd (17.48); 0.70-0.93 legs (n=50) are -0.34 pp at mid, -1.87c at ask+fee (5/50 +EV), +0.01c at maker bid. Overnight Dec 18 non-thin total sigma is 18.01 (all 7: 18.39), +0.88 pp at mid but -2.57c at ask+fee (ba 5.25c). Overall 176 total legs: -2.37c ask+fee (OVER -2.59c, UNDER -2.15c).
- Rule: For >=80% NBA alt-rung legs, prefer KXNBATOTAL over KXNBASPREAD when |spread| < 9 (shadow/guard-rail); avoid small-spread fav_plus alt-spread legs; paper-track |spread| >= 9 KXNBASPREAD legs only if multi-slate live quotes confirm Kalshi implied sigma stays >0.5 pts above fitted historical sigma(|spr|).
- Data: On disk: `data/raw/nba_v2/summary/*.json` (303 2026-27 games) and saved live snapshot `research/web_scout/scout395_kalshi_nba_rungs_snapshot.json`. Needed: 2021-26 NBA closing spreads/totals + finals to fit out-of-sample sigma(|spr|), plus multi-day near-tip Kalshi KXNBASPREAD/KXNBATOTAL quote logs.
- Measure: Fit historical sigma(|spr|) and total residual CDF on 2021-26 NBA games; hold out 2026-27 only (and Dec 17+ 2026-27 out-of-sample for live Kalshi quotes). Compare realized Brier/log-loss and net-of-fee ROI on 0.70-0.93 legs across KXNBATOTAL vs KXNBASPREAD by |spread| bucket over >=50 post-Dec-17 NBA games. Kill if near-tip KXNBASPREAD implied sigma on |spr|<=4.5 is within 0.5 pts of historical sigma, or if KXNBATOTAL fails to beat KXNBASPREAD by >=1.0c/leg on |spr|<9 games, or if |spr|>=9 KXNBASPREAD legs are <=0c net of ask+fee.
- Expected (guess): Guard-rail saves ~1.5-2.5c/leg on near-tip small-spread NBA alt-rungs by routing to KXNBATOTAL instead of KXNBASPREAD; |spr|>=9 spread legs likely 0 to +1c at best (noise risk from n=1 game). Priority medium.
- Sources: `research/web_scout/scout395_kalshi_nba_rungs_snapshot.py`, `research/web_scout/scout395_kalshi_nba_rungs_snapshot.out.txt`, `research/web_scout/scout395_kalshi_nba_rungs_snapshot.json`, Kalshi public API `/trade-api/v2/markets` and `/series/{KXNBASPREAD,KXNBATOTAL}`; related #393, #394, #380, #381, #384.
- Verified: computed on disk + live public Kalshi API snapshot (exploratory, single snapshot 2026-12-17T23:32:33Z; not preregistered).

## scout-2026-12-23-396 — Hidden Lock check, NBA ML vs the 1.5 spread rungs (35-65c band): Kalshi prices the one-point margin band at ~2.2c per side, close to history; no bound breaks, no stale 1.5 rungs (guard-rail)
- Claim: A Kalshi NBA moneyline and the two 1.5 spread rungs pin down the two one-point outcomes: q1 = P(team wins by exactly 1) = mid(ML team) - mid(team wins by >1.5), and q2 = P(team loses by exactly 1) = [1 - mid(opponent wins by >1.5)] - mid(ML team). If Kalshi mispriced this band in the 35-65c range, the ML or a 1.5 rung would be off and a hidden-lock style gap could exist. Checked on a live snapshot (2026-12-23 09:42 PT), an hourly candlestick panel (Dec 22 04:00 - Dec 23 09:00 PT, 552 team-hours, 19 games) and historical closes. Exploratory, not preregistered. Related but different from #382 (NFL ML vs +1.5 cost for 80% legs) and SCH-P07/#258/#368 (book ML-vs-spread residual).
- Consistency: 0 bound violations (ML ask below the 'wins by >1.5' bid, or ML bid above the '+1.5' ask) in 552 panel team-hours and 40 live team-sides. Only a few half-cent mid crossings, all on 4-6c wide Dec 25 books.
- Kalshi-implied band (panel): all ML q1 0.0220 / q2 0.0212; 35-65 band (232 team-hours, 8 games) q1 0.0226 / q2 0.0221 (game-clustered se 0.0008); 45-55 band (64 team-hours, 4 games) q1 0.0223 / q2 0.0218. Live snapshot 35-65 (18 team-sides, 9 games): q1 0.0239 / q2 0.0217. Kalshi prices a flat ~2.2c per side and does not raise it for coin-flip games.
- History (ESPN core API closing spreads/MLs, DraftKings else ESPN BET, 3,674 games 2023-24..2025-26, plus data/nba_factors/team_games.pkl margins): by team no-vig ML, q1 = q2 = 0.0226 in 35-45 and 55-65, but 0.0330 (se 0.0058) in 45-55; 35-65 pooled 0.0257 (se 0.0028). So in 45-55 Kalshi is ~1.1c per side below the 3-season rate (P(|margin|=1) 6.6% vs ~4.4% implied). But that rate swings by season: 5.85% (2023-24), 10.42% (2024-25), 3.87% (2025-26), and 2026-27 so far (on disk, Oct 20-Dec 22) shows q1 = q2 = 0.0118 in 35-65 (n=338 team-rows) and 0.0082 in 45-55 (n=122), below Kalshi. Not stable.
- Execution: buying a one-point outcome (ML at ask plus selling 'wins by >1.5' at its bid, or the mirror) costs 3.79c (win by 1) / 3.75c (lose by 1) on average in the 35-65 band, above every historical rate above. Selling the band was not priced here.
- Lag: only 5 team-hours had an ML mid move of 3c+ within one hour while the spread books were live; q1 averaged 0.0180 after those moves vs 0.0220 before (n=5, no conclusion). Spread ladders for Dec 23 games opened Dec 22 14:00-21:00 PT, after most ML moves.
- Rule (guard-rail, shadow only): do not treat Kalshi NBA ML vs 1.5-rung gaps in the 35-65c band as a Hidden Lock signal. Paper-log q1/q2 for near-even games (ML 45-55c) only as a calibration check.
- Data: on disk/saved: research/web_scout/scout396_kalshi_nba_ml_spread_snapshot.json, scout396_kalshi_nba_ml_1p5_candles.json, scout396_espn_nba_hist_odds.json, data/nba_factors/team_games.pkl, data/raw/nba_v2/summary/*.json. Needed: settled results for the snapshot games, and hourly candles for more slates including near-tip hours.
- Measure: fit one-point rates by team ML band on 2023-24..2025-26 closes. Hold out post-Dec-23 2026-27 only (2026-27 to Dec 22 was inspected). For each settled game, record q1/q2 from the last pre-tip hourly candle and compare realized one-point rates with Kalshi-implied and historical rates, by ML band. Kill the 'Kalshi underprices the 45-55 one-point band' idea if, over >=150 post-Dec-23 games with ML mid 45-55c, the realized one-point rate per side is <= Kalshi-implied + 0.3c, or if buying the band at executable prices is <= 0c net of fees. Kill any Hidden Lock use if bound violations stay at 0 or never exceed the two-leg spread plus fees.
- Expected (guess): realized 45-55 one-point rate lands between the 2026-27 rate (~1c) and the 3-season rate (~3.3c), so the mid gap is <= 0.5c and negative after spreads; no Hidden Lock here. Priority low (guard-rail).
- Sources: research/web_scout/scout396_nba_ml_vs_1p5_onepoint_band.py, research/web_scout/scout396_nba_ml_vs_1p5_onepoint_band.out.txt, the three scout396 JSON files above, https://api.elections.kalshi.com/trade-api/v2/markets, https://api.elections.kalshi.com/trade-api/v2/series/{KXNBAGAME,KXNBASPREAD}, https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{id}/competitions/{id}/odds; related #382, #368, #258, SCH-P07, MR-66 Hidden Lock audit, Strategy Lab Exp 308.
- Verified: computed on disk + live public Kalshi API snapshot and hourly candlesticks (exploratory; not preregistered).

## scout-2026-12-23-397 — CoS-061 schedule/fatigue driver: NBA teams coming off an overtime game run ~1.6 pts worse than the closing spread in their next game; the shortfall sits in teams that WON the OT game (exploratory, post-hoc split)
- Claim: NBA teams whose previous game went to overtime averaged an ATS residual (team margin + team closing spread) of -1.58 pts (game-clustered se 0.73, n=337 team-games, 2023-24..2025-26) in their next game, vs about +0.08 for teams whose previous game did not go to OT (diff -1.66, se 0.74). By season: -2.13 (se 1.37), -1.90 (1.22), -0.64 (1.22). 2026-27 so far (Oct 20-Dec 22, inspected, descriptive): -2.83 (se 2.69, n=30). Not a back-to-back effect: rest 0 after OT -1.35 (se 2.14, n=64), rest 1 -1.48 (0.84, n=204), rest 2+ -2.07 (1.67, n=69); regression prev_ot -1.76 (se 0.79), prev_ot*rest0 +0.71 (se 2.29), controlling rest, team spread, home and previous win. Post-hoc split: teams that WON the OT game -3.47 (se 1.05, n=169; cover 0.431/0.351/0.481 by season), teams that LOST it +0.33 (se 1.03, n=168). Regression interaction prev_ot*prev_win -3.94 (se 1.51). Related close-win letdown without OT: teams that won a non-OT game by 1-5 ran -1.20 (se 0.45, n=783) next game, so part of the OT-win effect may be a close-win letdown; OT winners by 1-2 ran -6.27 (se 2.07, n=43) vs -1.27 (0.75, n=300) for non-OT winners by 1-2. 2026-27 so far does not show the won/lost split: won prev OT -1.83 (se 4.73, n=15), lost prev OT -3.83 (se 2.80, n=15). Different from #11 (next-game totals and star minutes after OT), #389 (NFL previous result priced) and #267 (CBB letdown after upsets). Exploratory, not preregistered; the won/lost and margin-bin splits were found after looking.
- Hypothesis: NBA teams coming off an overtime game, especially teams that won it, are slightly overrated by the closing spread in their next game, possibly from extra minutes/fatigue or a letdown after a close win. If real, fading them (taking their opponent) or shading their ML/spread legs down by a small amount would add calibrated probability.
- Rule: Shadow/paper only: flag NBA team spread/ML legs where the team won its previous game in overtime; paper-log the opponent side vs the close. No change to live gates, sizing or leg probabilities until the holdout test passes.
- Data: On disk: data/nba_factors/team_games.pkl (prev_ot, rest_days, periods, margins, 2023-24..2025-26), research/web_scout/scout396_espn_nba_hist_odds.json (closing spreads 2023-24..2025-26), data/raw/nba_v2/summary/*.json (2026-27 through Dec 22, DK spread/total). Needed: 2026-27 games after Dec 23 with closing spreads (ESPN summaries or public ESPN API) and OT flags; Kalshi KXNBAGAME/KXNBASPREAD prices for the flagged games if a price-side check is wanted.
- Measure: Fit on 2023-24..2025-26. Hold out post-Dec-23 2026-27 only (2026-27 to Dec 22 inspected). For each post-Dec-23 team-game whose previous game went to OT, record ATS residual vs the closing spread, split by whether the team won or lost the OT game; also record teams that won a non-OT game by 1-5 as the close-win control. Kill the any-prev-OT claim if, after >=120 post-Dec-23 prev-OT team-games, the mean ATS residual is > -0.5 pts or the sign is positive. Kill the won-OT version if, after >=60 post-Dec-23 team-games that won their previous OT game, the mean ATS residual is > -1.0 pts, or if it is no worse than the non-OT close-win (1-5) control. Keep as shadow only if the holdout mean is <= -1.0 and the clustered 95% CI excludes 0.
- Expected (guess): Guess: holdout any-prev-OT residual between -1.5 and 0 pts; won-OT residual between -3 and -0.5 pts; roughly even odds the won-OT version survives, lower for a tradable edge after spread and fees. Priority low-medium (shadow).
- Sources: research/web_scout/scout397_nba_after_ot_ats.py, research/web_scout/scout397_nba_after_ot_ats.out.txt, data/nba_factors/team_games.pkl, research/web_scout/scout396_espn_nba_hist_odds.json, data/raw/nba_v2/summary/*.json, https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{id}/competitions/{id}/odds; related scout-2026-11-28-11, scout-2026-12-16-389, scout-2026-12-09-267; CoS-061 (research/chief_of_staff/OPEN_ITEMS.md).
- Verified: computed on disk from closing spreads and final scores (exploratory; not preregistered). Read-only follow-up splits (won/lost, margin bins, 2026-27) computed separately without rerunning the script.

## scout-2026-12-24-398 — Discrete-boundary P(X = N) check: Kalshi NFL spread ladders already price key-number masses at 3/6/7/10 within ~0.5c, and NHL total ladders price the OT-driven dip at total = 6; only NFL P(margin = 1) from ML minus the 1.5 rung looks rich (+0.7c), which overlaps #382 (guard-rail)
- Claim: Adjacent Kalshi rungs give the implied probability of an exact outcome: P(team wins by exactly k) = mid(wins by > k-0.5) - mid(wins by > k+0.5), with the ML mid as P(margin > 0) for k = 1; P(total = N) = mid(over N-0.5) - mid(over N+0.5). If Kalshi ladders were smooth, key-number masses would be off. Checked on a saved public-API snapshot (2026-12-24 09:40 PT): 16 KXNFLSPREAD events (Dec 24-28; the 15 Dec 25-28 games are the main sample, Dec 24 HOU@PHI listed separately) and 11 NHL Dec 26 games (KXNHLGAME, KXNHLSPREAD, KXNHLTOTAL). New relative to #375 (empirical vs normal, 80% band), #381 (Kalshi spread rungs, 80% band), #382 (NFL ML vs +1.5 cost) and #396 (NBA one-point band). Exploratory, single snapshot, not preregistered.
- NFL result (15 games, 30 team-sides per k; Kalshi mid mass vs nflverse REG 1999-2025 mass at the fitted spread S*, game-clustered se): all cells k=3 0.0805 vs 0.0828 (-0.0023, cse 0.0025); k=6 0.0292 vs 0.0320 (-0.0028, 0.0010); k=7 0.0483 vs 0.0465 (+0.0018, 0.0019); k=10 0.0257 vs 0.0285 (-0.0028, 0.0021); k=4 0.0277 vs 0.0232 (+0.0045); k=1 0.0290 vs 0.0218 (+0.0072, cse 0.0015). Cells with a bordering rung mid in 35-65c: k=3 0.0900 vs 0.0883 (+0.0017, n=19); k=6 0.0337 vs 0.0380 (-0.0044, n=15); k=7 0.0600 vs 0.0560 (+0.0040, n=14); k=1 0.0300 vs 0.0222 (+0.0078, n=21). Key contrast P(=3) - mean(P(=2), P(=4)): Kalshi 0.0567 vs empirical 0.0612. Against 2016-25 only, band-cell gaps are larger (k=6 -0.0111, k=5 -0.0108, k=3 +0.0078), so the reference era matters at about 1c. Book-line conditioning gives nearly the same gaps as S*.
- NFL execution: buying an exact-margin outcome (buy the >k-0.5 rung at its ask, sell the >k+0.5 rung at its bid) in band cells costs 0.1026 for k=3, 0.0467 for k=6, 0.0736 for k=7 at quotes, and 0.1356 / 0.0803 / 0.1061 with taker fees; empirical minus cost minus fees is -0.0473 / -0.0422 / -0.0502.
- NHL result: implied P(team wins by exactly 1) averages 0.2055 over 22 team-sides (0.2100 in the 18 team-sides with ML mid 35-65c) vs 0.1993 pooled per team-side in 2023-24..2025-26 and 0.1910 / 0.1922 for the 2023-24 same-ML-band reference (diff +0.0144 / +0.0178 vs 2023-24). The one-goal rate moved by season: 0.1905, 0.1913, 0.2161, and 0.2061 in 2026-27 through Oct 20, so Kalshi sits inside the season range. P(exactly 2): 0.0980 vs 0.0993 pooled. Buying the one-goal outcome costs 0.2191 at quotes, 0.2491 with fees.
- NHL totals: history P(total = 6) = 0.1118 (2023-24..2025-26) vs P(total = 5) 0.2226 and P(total = 7) 0.2010, because OT/SO games (share 0.2211) never end on 6 (P(T=6 | OT/SO) = 0.0000). Kalshi implies P(T=6) 0.1164, P(T=5) 0.2109, P(T=7) 0.1991, P(T=8) 0.0882 (history 0.0732). The dip is priced.
- Rule (guard-rail, shadow only): use Kalshi's own ladder differences as the exact-outcome probabilities for NFL key numbers and NHL totals; do not treat discrete-boundary masses in the 35-65c band as a Hidden Lock signal. Paper-log NFL P(margin = 1) (ML mid minus the 1.5 rung mid) as a calibration check only.
- Data: saved research/web_scout/scout398_kalshi_snapshot.json; data/raw/nfl_games.csv (REG 1999-2025 closes and results); data/projection_cache/nhl_situ/team_games.pkl (2023-24..2025-26, 2026-27 through Oct 20) and games_analysis.pkl (2023-24 closing ML). Needed: settled results for the snapshot games and more ladder snapshots, ideally near kickoff/puck drop.
- Measure: hold out post-Dec-24 2026-27 only (the Dec 24 snapshot and 2026 results through Dec 21 / Oct 20 were inspected). For each settled game, take the last pregame snapshot, compute Kalshi-implied exact masses, and compare with realized frequencies by k and by ML band. Kill the 'Kalshi misprices key-number masses' idea if, over >=60 post-Dec-24 NFL games, the mean |Kalshi - realized| gap at k=3, 6 and 7 in 35-65c cells is under 1.5c or realized minus buy cost minus fees is <= 0. Kill the NHL one-goal version if, over >=100 post-Dec-24 NHL games, realized P(win by exactly 1) is within 1.5c of Kalshi q1 or buying it is <= 0 after fees.
- Expected (guess): gaps stay within about 1c at mid and clearly negative after two-leg spreads and fees; no Hidden Lock from discrete boundaries.
- Priority: low (guard-rail).
- Sources: research/web_scout/scout398_discrete_boundary_mass.py, research/web_scout/scout398_discrete_boundary_mass.out.txt, research/web_scout/scout398_kalshi_snapshot.json, data/raw/nfl_games.csv, data/projection_cache/nhl_situ/team_games.pkl, data/projection_cache/nhl_situ/games_analysis.pkl, https://api.elections.kalshi.com/trade-api/v2/markets, https://api.elections.kalshi.com/trade-api/v2/series/{KXNFLSPREAD,KXNHLSPREAD,KXNHLTOTAL}; related #375, #381, #382, #292, #293, #396, SCH-P05, SCH-P06.
- Verified: computed from the saved snapshot and on-disk results (exploratory; not preregistered).

## scout-2026-12-25-399 — Live intermission score-vs-process: NBA halftime leads built on first-half 3PT luck shrink in the second half, while process-built leads hold or grow (2025-26 play-by-play, exploratory)
- Claim: In 1,222 NBA games from 2025-26 (Oct 21 2025 - Apr 13 2026; ESPN play-by-play in data/nba_factors/summary_slim), the second-half margin (Q3+Q4, home perspective) barely follows the halftime margin (slope -0.0205, se 0.0262; corr -0.0223). Splitting the halftime margin M into first-half 3PT luck L3 (3 x (3PM - 3PA x league first-half 3P% 0.3731), home minus away) and process PROC = M - L3 gives Y = +0.8976 + 0.1081 x PROC (se 0.0329) - 0.1705 x L3 (se 0.0364). The luck-minus-process coefficient gap is -0.2786 (se 0.0458, about 6 se). By half season the gap is -0.3172 in Oct-Dec 2025 (L3 -0.2699, se 0.0573; PROC +0.0473) and -0.2591 in Jan-Apr 2026 (L3 -0.1187, se 0.0466; PROC +0.1404). Controlling 2PT luck and FT luck leaves L3 at -0.2775 (se 0.0539); 2PT luck adds +0.0250 (se 0.0585) and FT luck -0.3063 (se 0.1649). Leader view, halftime lead 1-9: luck-built leads (leader 3PT luck >= +3) saw the leader outscored by 1.65 in the second half (se 0.64, n=302) and win 0.6192; process-built leads (leader 3PT luck <= -3) saw the leader outscore by 1.43 (se 0.97, n=136) and win 0.7059; neutral leads -0.44 (se 0.79, n=227), win 0.5859. Second-half total: combined first-half 3PT luck has coefficient -0.0002 (se 0.0452) against +0.1574 for the non-luck part of the first-half total, so luck scoring does not carry into second-half scoring, but it is not a separate totals signal beyond the first-half total. One row per game, HC1 se = game-clustered. Exploratory, not preregistered; the +/-3 luck buckets were chosen for roundness.
- Hypothesis: At halftime, an NBA live moneyline or second-half spread treats a lead built on hot first-half 3PT shooting like a lead built on process (rim/2PT, FT, turnovers, rebounding). If live prices key on the score, the team whose halftime margin is inflated by 3PT luck is overpriced to win the second half or the game, and the team leading despite cold 3PT shooting is underpriced. This is distinct from #228 (NBA Q4 margin reversion on the lead, no shot split), #223 (CBB halves reversion), #94 (live totals disposition) and nba_factors S15/S16 (pregame 3P luck).
- Rule: Shadow/paper only. At halftime compute L3 for both teams from play-by-play with frozen 2025-26 first-half rates (3P% 0.3731). Expected second-half margin shift = -0.2786 x L3 relative to the same margin built on process. Paper-log the second-half spread / live ML side against the team with L3 >= +3 and for the team with L3 <= -3 when the halftime lead is 1-9. No live gates, sizing, fills or leg probabilities change.
- Data: On disk: data/nba_factors/summary_slim/*.json (2025-26 play-by-play and quarter linescores). Needed for the holdout: 2026-27 NBA play-by-play with quarter scores after Dec 25 2026 (ESPN summary endpoint, free), and halftime Kalshi KXNBAGAME / second-half prices if a price-side check is wanted (not on disk).
- Measure: Fit on 2025-26 (done). Hold out post-Dec-25 2026-27 only (no 2026-27 games were used; the 2 summary files dated Oct 2026 were excluded). Parse first-half shots the same way, freeze league rates at 0.3731, and regress second-half margin on PROC and L3. Kill if, after >=400 post-Dec-25 2026-27 games, coef(L3) - coef(PROC) is above -0.10 or coef(L3) is >= 0. Also kill the leader version if, within halftime leads 1-9 and >=150 luck-built plus process-built games, the luck-built leader's second-half margin is not below the process-built leader's. Keep as shadow only if the gap is <= -0.15 with a 95% CI excluding 0, and only after a halftime price check shows the live price does not already separate luck-built from process-built leads.
- Expected (guess): Guess: holdout gap between -0.30 and -0.10; live halftime prices probably already fade hot shooting partly, so the tradable part after spread and fees is a guess and may be near zero.
- Priority: medium (shadow; needs live halftime prices before any use).
- Sources: research/web_scout/scout399_nba_halftime_3pt_luck.py, research/web_scout/scout399_nba_halftime_3pt_luck.out.txt, data/nba_factors/summary_slim/; related #228, #223, #94, scout-2026-11-30-108 (S15/S16 3P luck), https://arxiv.org/abs/2612.13313.
- Verified: computed on disk from 2025-26 play-by-play; reconstructed half scores matched quarter linescores (games failing final or half reconstruction were dropped: 9 + 4). Exploratory; not preregistered.

## scout-2026-12-26-400 — NCAAB player experience: less experienced KenPom rosters may improve later in the season relative to closing spreads (exploratory; retrospective evidence weak)
- Claim: Exploratory. KenPom height27.csv and summary27.csv, captured Dec 26 2026 09:25:38 PT: 364 mapped usable teams; experience (Exp) mean 1.419, SD 0.591. Experience correlates +0.639 with AdjEM and +0.258 with continuity. Joined to 2,221 completed NCAAB games from Nov 1 to Dec 23 2026 with DraftKings closing spreads. Outcome = home margin + home closing spread; Young = (away Exp - home Exp) / 0.591. Young coefficient: unadjusted -0.190 pts (game-clustered SE 0.196); controlling for the pregame closing spread -0.047 (SE 0.228); with that same control, November +0.082 (SE 0.302, n=1295) and Dec 1-23 -0.195 (SE 0.349, n=926). Adding Dec 26 AdjEM difference, continuity difference and home gives +0.299 (SE 0.208; home/away-team two-way clustered SE 0.198), but Dec 26 AdjEM already contains these games' results. In games with an experience gap >= 1 SD, the younger team went 517/1053 against the spread (0.491), mean residual -0.522 pts (SE 0.365); Dec 1-23: 210/442 (0.475), -1.088 pts (SE 0.557). Live Kalshi KXNCAAMBGAME snapshot Dec 26 09:46 AM PT: 62 matched future games with both bid-ask spreads <= 10c; in 34 games with an experience gap >= 1 SD, the younger team's mean normalized win probability was 12.4%, and the younger team was favored in 3. Only 2 such games had the younger team at 35-65c: Dec 29 Bryant vs Harvard, 44.9c (bid 43.0c, ask 46.0c), and Quinnipiac vs Rider, 61.6c (bid 57.0c, ask 65.0c). The live regression in the output has collinear intercept and home terms because the matched upcoming games are all non-neutral; its individual intercept and home coefficients are not interpretable.
- Hypothesis: Less experienced NCAAB teams, measured by KenPom's minutes-weighted previous D-I experience, may improve over the rest of the season faster than experienced teams. If closing spreads lag that improvement, younger teams will beat the closing spread after Dec 26. The retrospective diagnostic does not show this effect, so this is a low-priority forward test. Distinct from roster continuity (#32, #147), which measures returning players from the same team, and from prior-game-count segments. Ken Pomeroy describes Exp as the average number of full D-I seasons played by the current roster, weighted by minutes, and wrote in 2007 that teams relying on freshmen should improve more relative to the rest of D-I.
- Caveats: The Dec 26 snapshot postdates every completed game analyzed, and experience is minutes-weighted, so this is descriptive only. Younger teams tend to be weaker. One row per game; HC1 SE equals game-clustered SE.
- Rule: Shadow/paper only. Freeze the Dec 26 KenPom experience values and SD. For games starting Dec 27, paper-log the younger team when the experience gap is >= 1 SD (0.591), including Kalshi 35-65c legs separately. Do not change Kalshi mid leg probabilities, live gates, sizing, fills or early entry.
- Data: On disk: data/_guardian_paid_feeds/kenpom/2026-12-26/height27.csv and summary27.csv; research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/crosswalk_teams_2026-12-26.csv; data/cbb/games.parquet; data/cbb/closing_lines.parquet; research/web_scout/scout400_kenpom_experience_kalshi_snapshot.json. Needed: future NCAAB closing spreads, finals and pre-tip Kalshi KXNCAAMBGAME / KXNCAAMBSPREAD quotes.
- Measure: Holdout: post-Dec-26 2026-27 only. Primary test on the first 800 completed eligible games: regress home margin + home closing spread on frozen Young, controlling for the pregame closing spread, home/neutral site, and the frozen Dec 26 AdjEM and continuity differences; report game-clustered SE. Secondary: report the same regression controlling only for the closing spread, and paper results after Kalshi ask and fees for younger-team legs, split into 35-65c and other prices. Kill if the primary Young coefficient is <= 0 or its one-sided 95% lower bound is <= 0 after 800 games; also drop any trading use if younger-team Kalshi legs have <= 0c net return after ask and fees. Retain as shadow only if the primary coefficient is >= +0.30 pts per SD with a one-sided 95% lower bound > 0 and the close-only coefficient is also positive.
- Expected (guess): Guess: +0.3 to +0.8 pts per SD later in the season if younger teams improve faster than the market expects; given the retrospective results, zero is also plausible (guess).
- Priority: low (shadow).
- Sources: research/web_scout/scout400_kenpom_experience.py, research/web_scout/scout400_kenpom_experience.out.txt, research/web_scout/scout400_kenpom_experience_kalshi_snapshot.json, data/_guardian_paid_feeds/kenpom/2026-12-26/height27.csv, data/_guardian_paid_feeds/kenpom/2026-12-26/summary27.csv, https://kenpom.com/blog/?p=2526, https://kenpom.com/blog/trying-to-improve/, scout-2026-11-29-32, scout-2026-12-02-147.
- Verified: computed on disk from the Dec 26 KenPom snapshot, CBB closing lines and a public Kalshi snapshot (exploratory; not preregistered).
