# Decision-rule and behavioral-quirk ideas

Date: 2026-12-01 (America/Los_Angeles). Lane: research/web_scout/. Do not edit research/ideas/ or append to research/scout/FINDINGS.md.

Brief: find counterintuitive coach/player decision rules like the nfl__aj 'region-beta' example (behavior changes at score-margin thresholds while markets may price margins smoothly), then write testable predictions.

Rules used: primary evaluation window 2021+ (2021-22 onward for NBA/NCAAB/NHL seasons); hold out **2026-27 only**. Public %, line movement, and book prices are model inputs only, never standalone betting rules. No bets. Sources below were opened this run unless marked otherwise.

## Duplicate check

Searched research/scout (FINDINGS.md, hypotheses.jsonl, papers_library.md), research/ideas (IDEAS.md, ideas.jsonl), and research/literature (SYNTHESIS.md, notes) for region-beta, decline XP, 4th down, key numbers, pull the goalie, Beaudoin, foul up 3, intentional foul, timeout, clock management, icing the kicker, two-point, garbage time, and prevent defense.

Already in the repo (marked REPEAT below, not treated as new):
- FINDINGS #25 / SSRN 7442632 / Romer 2006: 4th-down aggression and totals (DR-10).
- FINDINGS Pina & Sharma 2026: YL34/YL35 field-goal reference point (DR-11).
- IDEA-85: garbage-time minutes vs far Over alts (DR-12).
- IDEA-84 and IDEA-93: favorite starter-pull / blowout tails (DR-13).
- papers_library.md: Asness & Brown 2018 on pulling the goalie too late (cross-referenced in DR-09, which is a 2021+ retest, not a new citation discovery).
- FINDINGS starting-goalie items (confirmation, travel) are a different question from empty-net pull timing.
- IDEA-91 is NBA late fouling vs alt totals, related to DR-04/05/08 but not the same.

Ideas Bot owns the region-beta note in research/ideas/. DR-01 is a complementary sourced writeup only.

## nfl__aj reels

Account confirmed: https://www.instagram.com/nfl__aj/ (AJ, 1,708 followers at scrape time; linktr.ee/nfl__aj). Recent titles and URLs were readable; **spoken audio was not transcribed**, and captions are almost only the titles. Substack ajbensman.substack.com opened with no article body. Do not invent the spoken claims.

| Date (from scrape) | Title | URL | Status |
|---|---|---|---|
| 2026-11-21 | Injuries aren't random #nfl #goata #woata | https://www.instagram.com/p/DgA3UoWMRL-/ | Caption only (DR-14) |
| 2026-11-14 | The analytics concept that the #nfl is too scared to try | https://www.instagram.com/p/DfsyfqyMPgU/ | Caption only; may be the region-beta reel, unverified (see DR-01) |
| 2026-11-06 | NFL teams are using their star wide receivers all wrong #nfl | https://www.instagram.com/p/DfY30gtR9IU/ | Caption only (DR-15) |
| 2026-10-16 | Teams are leaving a LOT of meat on the bone in short yardage situations #nfl | https://www.instagram.com/p/DekjCCRRnk_/ | Caption only; overlaps 4th-down conservatism (DR-10) |

## Ideas

### DR-2026-12-01-01 — NFL late lead-by-3: kicking a FG to go up 6 can help the trailing team

- Sport: NFL
- Status: new_complementary
- Verified: yes
- Confidence: high on the cited WP examples and the qualitative 3-vs-6 aggression claim; medium on whether Kalshi pregame alt spreads misprice it (sample of these situations is small)
- Duplicate note: Complementary to the Ideas Bot region-beta note in research/ideas/ (do not edit that folder). Not previously listed in research/scout/FINDINGS.md under this 3-vs-6 kicking frame.
- What it claims: When a team leads by 3 late and faces a short/medium 4th down in FG range, kicking to go up 6 is often treated as making it a 'touchdown game.' Win-probability models and the psychology of trailing-team play can go the other way: teams down 3 often play for a tying FG (and a roughly coin-flip OT), while teams down 4–6 must play for a TD and are more aggressive. Eric Eager (PFF, 2020-12-01) walks through Carolina kicking to go up 27-21 with 1:54 left; he estimates Minnesota WP at 18.6% down 6 from their 25 vs 18.8% down 3 from their own 3 after a failed 4th-down, and says WP is essentially zero if Carolina converts. He also counts 4 of 16 (25%) 2020 drives that started with under two minutes left and the offense down 4, 5, or 6 ending in game-winning TDs, and argues the downside of a failed 4th down is smaller than coaches think because the opponent then 'relents' into FG-to-tie mode. Jared Dubin (CBS, 2024-09-17) makes the same point on the Eagles kicking a FG to go up 6 on 4th-and-3 from the Atlanta 10 with 1:39 left: Next Gen Stats WP fell from 94% to 85% after the kick; ESPN's model favored going for it inside 4th-and-9; Baldwin's NFL4th bot had a strong lean to go; and over the prior five years, teams going on 4th-and-3 or less while leading in the 4th quarter converted more than 50% of the time.
- Source URLs:
  - https://www.pff.com/news/nfl-why-kicking-field-goals-to-go-up-6-points-late-in-games-is-the-wrong-thing-to-do
  - https://www.cbssports.com/nfl/news/eagles-collapse-why-philadelphia-may-have-been-better-off-going-for-it-on-4th-down-instead-of-kicking-fg/
  - https://www.instagram.com/p/DfsyfqyMPgU/
- Source notes: Eager and Dubin pages were opened and are the verified sources. The nfl__aj reel at instagram.com/p/DfsyfqyMPgU/ (2026-11-14, title: 'The analytics concept that the #nfl is too scared to try') is a candidate for the region-beta / decline-the-XP-or-kick-to-go-up-6 idea named in the brief, but only the title was readable; the spoken argument was not transcribed, so do not treat the reel as a verified source of numbers or of the exact decision rule.
- Testable prediction: In NFL games 2021+ (hold out 2026-27 only): (A) trailing-team play-calling on the next drive is more aggressive (higher 4th-down go rate, fewer FG-attempt drives, more pass EPA/play) when down 4–6 than when down 1–3 with similar time and timeouts; (B) when the leading team, up 3 inside 4 minutes, kicks a FG vs goes for it on 4th-and-short in FG range, realized win rate is lower after the kick than a well-specified WP model that already conditions on time, field position, and timeouts would have implied if it also conditions on this aggression shift; (C) final margins in these spots cluster differently at 3 vs 6/7 than a smooth margin distribution around the pregame spread.
- Data needed: nflverse / nflfastR play-by-play 2021–2025 (hold out 2026-27): score differential, time remaining, ydstogo, yardline, 4th-down decision, FG vs go, timeouts, next-drive play mix and result, final margin. Optional: Ben Baldwin 4th-down model or nfl4th recommendations as a 'should have gone' flag. Kalshi public API candles for KXNFLSPREAD (alt rungs 3.5 / 6.5 / 7.5) and KXNFLGAME.
- How to measure: Preregister the situation window (e.g. leading by 3, 4th down, yardline_100 <= 35, time remaining <= 4:00). Compare WP after kick vs after go/fail using a model fit only on 2021–2025 non-holdout data. Separately, tabulate trailing-team 4th-down go rate and pass rate by margin buckets {1–3} vs {4–6} in the last 5 minutes. Do not use public % or line movement as the decision rule; they are model inputs only.
- Kalshi: Pregame KXNFLSPREAD alt rungs (especially 3.5 vs 6.5) only if the market's margin distribution is too smooth around the main number and these late decisions systematically move mass between 3 and 6/7. KXNFLGAME is a weaker pregame target. The sharper use is live/in-game if Kalshi lists in-play spread or ML; this repo's Kalshi CBB/NFL candle inventory is mostly pregame. Honest expectation: this is a rare, high-leverage state, more valuable as a late-game simulator input than as a frequent pregame bet. Effect size in the two opened examples is on the order of several WP points in a single game (Dubin: 94% to 85% after the kick; Eager: failed-go vs kick WP nearly identical, conversion nearly ends the game), but season-level edge vs Kalshi is uncertain and probably small.
- Expected effect / uncertainty: Situation is uncommon (Eager: in 2020, the kick-to-go-up-6-inside-2:00 decision was rare). Trailing-team aggression at 4–6 vs 1–3 should be measurable with decent N; the betting edge vs a modern WP model that already includes some of this may be near zero. Uncertainty: high for priced edge, medium for the behavioral difference.
- Testability rank (1 = most testable): 6

### DR-2026-12-01-02 — NFL 2-point chart: go for 2 when down 8 (and in other lumpy margins), kick when the WP step is larger at +1 than at +2

- Sport: NFL
- Status: new
- Verified: yes
- Confidence: high that the game-theory chart is well specified; medium-high that some coaches still kick in +EV go-for-2 spots in 2021+; unknown how much Kalshi already prices the lumpy margin after a late TD
- Duplicate note: No FINDINGS or ideas.jsonl entry was found for the down-8 / 2-point chart itself (repo 4th-down items are different).
- What it claims: After a TD, the choice is kick (move margin from X to X+1 almost surely) vs go for 2 (X to X+2, or stay at X). Timo Riske (PFF, 2020-09-25), citing Benjamin Morris's approach, states the rule: if the WP gain from X to X+1 exceeds the WP gain from X+1 to X+2 (weighted by convert/PAT rates), kick; otherwise go for 2. He says Mike McCarthy going for 2 after a TD that cut Atlanta's lead to 9 was 'the right thing to do' but does not 'magically improve' WP by a lot. The free portion of that page cuts off before later worked examples. Dan Baker (The Only Colors, 2015-07-08) gives a late-game trailing chart: always go for 2 if down 8, 11, 15, 18, 19, 22, 23, or 24 before the TD; always kick if down 6, 9, 13, or 20; and other margins are assumption-dependent. When already ahead, going for 2 is rarer because the information helps the opponent more.
- Source URLs:
  - https://www.theonlycolors.com/2015/7/8/8879449/game-theory-going-for-two-with-the-lead
  - https://www.pff.com/news/nfl-game-theory-mike-mccarthy-dallas-cowboys-2-point-conversion
- Source notes: Both pages were opened. Morris's original FiveThirtyEight articles were not successfully opened this run (do not cite unopened 538 numbers). An AP article on going for 2 when down 8 (apnews.com/article/nfl-analytics-6e3564301bf956d657b507fdeb028f54) returned HTTP 403; a NYT Upshot piece timed out. Baker's 'before the touchdown' wording matters: down 8 before the TD means the PAT would make it 7 and a later FG can tie, while a made 2-pt makes it 6 (opponent needs a TD, not a FG+PAT sequence in the same way). Use Baker's statement as written.
- Testable prediction: In 2021+ (hold out 2026-27 only), after TDs with 2-pt/PAT decision and meaningful time left, actual go-for-2 rate is still below the Baker/Morris recommendation in the 'always go' buckets (especially down 8 before the TD). Games in which a team kicks the PAT when down 8 are more likely to end on a final margin of 8 (or to lose in regulation after a later FG-only answer) than an otherwise similar WP model that assumes optimal 2-pt policy. Coach-level residuals persist.
- Data needed: nflverse pbp: two_point_attempt, extra_point_result, score_differential just after the TD, qtr, time, posted WP if available, coach. Conversion rates by year (PAT moved back in 2015; use 2021+ only for the test). Kalshi KXNFLSPREAD / KXNFLGAME / KXNFLTOTAL candles.
- How to measure: Build a 2021–2025 empirical 2-pt success rate (overall and by team). For each post-TD state, compute empirical next-score and win frequencies after kick vs go. Flag decisions that kick when recommended go-rate is high. Outcome: win/loss and final margin vs a no-2pt-skill baseline. Then see whether Kalshi alt-spread asks around 7.5/8.5 after a late TD (or pregame, for coaches with extreme PAT habits) are off relative to a model that uses the recommended policy or the coach's actual policy.
- Kalshi: KXNFLSPREAD alt rungs (7.5, 8.5, 3.5) and KXNFLGAME, especially late listing or in-game if available. Pregame: only via coach 2-pt tendency as a feature in the margin model, not as a standalone fade. Expected priced edge is small; the main value is getting the discrete 2/7/8 mass right in the alt ladder.
- Expected effect / uncertainty: Conversion-rate uncertainty is moderate (2-pt N per team-year is small). The 'always go when down 8' claim is game-theoretic under Baker's assumptions (enough time for the opponent to answer, kicks automatic). If those assumptions fail (little time left, or 2-pt rate well below ~45%), the rule changes. Uncertainty: medium.
- Testability rank (1 = most testable): 5

### DR-2026-12-01-03 — Icing the kicker has a negligible effect; the leftover timeout is the real decision

- Sport: NFL
- Status: new
- Verified: yes
- Confidence: high on the authors' stated conclusion (interview + published CHANCE paper); the exact numeric ATT was described as 'less than one percent' in one 2022 playoff example and 'negative but negligible' / not statistically meaningful overall — I did not open the paywalled CHANCE full text
- Duplicate note: No repo hit for 'icing the kicker' in research/scout, research/ideas, or research/literature markdown/jsonl.
- What it claims: Ryan Elmore, in a University of Denver Daniels interview dated 2026-02-02 about the paper 'Beyond the Box Score: Does Icing the Field Goal Kicker Work in the NFL?' (CHANCE; authors Elmore, Ron Yurko, Adriana Gonzalez Sanchez, and Sierra Martinez), says icing has a negative but negligible effect on FG success that is not statistically meaningful. Make probability is mainly a function of distance and conditions (turf vs grass, dome vs outdoor). He advises: do not hold a timeout just to ice the kicker; use timeouts when they are needed during the drive. If a timeout is leftover at the end, using it does not hurt much. In the 2022 Chargers-Jaguars Wild Card example, they estimate Staley's timeout before a 36-yard kick decreased make probability by less than one percent, while an earlier timeout that forced another play (and a longer kick) would have mattered more; Mike Lopez noted the kick snuck inside by about 5 inches and would have hit the upright from 39 yards.
- Source URLs:
  - https://daniels.du.edu/blog/research-does-icing-the-kicker-work/
  - https://www.tandfonline.com/doi/full/10.1080/09332480.2024.2415841
- Source notes: The Daniels interview was opened in full. The CHANCE/Taylor & Francis page was identified but the full paper was not opened (paywall). Do not invent overall make-rate tables from memory.
- Testable prediction: On 2021+ NFL FG attempts (hold out 2026-27 only), a timeout called by the defense in the last seconds before the kick changes make probability by at most about 1 percentage point after matching on distance, roof, surface, score, and time — i.e., a near-zero effect, possibly slightly negative. A timeout used earlier on the same drive (forcing another snap / adding distance) changes make probability by more than icing does.
- Data needed: nflverse pbp: field_goal_attempt, kick_distance, timeout events and team, score, qtr, time, roof, surface, kicker id. Weather if available. Kalshi has no reliable pregame 'icing' market; late-game FG props would be the live hook if they exist.
- How to measure: Replicate a matching or regression discontinuity-style contrast: defense timeout in the last ~10 seconds before a FG vs no timeout, same distance bucket and conditions, 2021–2025. Report ATT on make/miss and 95% CI. Secondary: compare leftover-timeout icing vs a timeout used with >30 seconds left that changes the subsequent kick distance.
- Kalshi: Little direct pregame value. Indirect: leftover timeouts and clock/distance are inputs to late FG and late spread/total models (KXNFLSPREAD, KXNFLGAME, possibly kicker props if listed). Do not fade a kicker just because he was iced.
- Expected effect / uncertainty: Expected FG make-rate effect: ~0 to -1 pp, consistent with noise. The useful edge, if any, is in timeout timing / kick distance, not in 'ice vs don't ice.' Uncertainty on the small ATT: medium until the full paper or a 2021–2025 replication is run.
- Testability rank (1 = most testable): 1

### DR-2026-12-01-04 — NCAAB foul-up-3 is cell-specific, not a blanket rule

- Sport: NCAAB
- Status: new
- Verified: yes
- Confidence: high on what the 2010 and 2024 sources actually found; medium on the +1.63 overtime-adjusted WP-point claim generalizing to 2021+ / 2026-27, because many time cells are sparse
- Duplicate note: Related to IDEA-2026-11-30-91 (NBA late-game fouling vs alt totals; blocked earlier for missing NBA event PBP) but this is a men's college foul-up-3 decision rule, not a duplicate. No Zapata-Hall or 'foul up 3' FINDINGS hypothesis was found.
- What it claims: Julian Zapata-Hall (arXiv 2402.13289, submitted 2024-02-19) studies the NCAAB 'foul up 3' dilemma using NCAA D-I men's PBP from the 2010 through 2022 seasons (13 seasons, 2009-10 to 2021-22). A coach survey (163 responses) found the most popular strategy was to avoid fouling altogether, with a maximum fouling time of 20 seconds. He splits the final 21 seconds of game clock and shot clock into 34 cells, colors 13 low-shot-clock cells red (avoid foul; shooting-foul risk), and picks foul vs no-foul in the remaining 21 cells by overtime-adjusted win percentage (a metric he attributes to Ken Pomeroy). He reports that using the recommended strategy across all cells is worth 1.63 overtime-adjusted win percentage points. He counted 1,644 up-3 fouls in 2010–2022 and notes many other cells had few or no fouls. John Ezekowitz (Harvard Sports Analysis Collective, 2010-08-24), using 2009-10 last possessions, found 52 foul cases (win% 88.46%, 6 losses) vs 391 no-foul cases (win% 91.56%, 33 losses); a two-sample test did not reject equality, and no-foul teams won slightly more often in that single season.
- Source URLs:
  - https://arxiv.org/abs/2402.13289
  - https://arxiv.org/pdf/2402.13289
  - https://harvardsportsanalysis.wordpress.com/2010/08/24/intentionally-fouling-up-3-points-the-first-comprehensive-cbb-analysis/
- Source notes: Abstract, API record, and PDF text were opened for Zapata-Hall. Ezekowitz 2010 page was opened. Ken Pomeroy's 2020 post (DR-05) says fouling up 3 is a worse proposition for a favorite than an underdog because it cuts an already-small OT chance; that is a related but distinct claim.
- Testable prediction: On men's D-I games 2021+ (hold out 2026-27 only), in up-3 states inside the final 21 seconds: (A) coaches still mostly avoid fouling (replication of the survey/PBP mix); (B) a preregistered Zapata-style cell policy, or a simpler clock-only rule, has a different overtime-adjusted win rate than the coach's actual choice, but the 1.63 pp figure should be treated as an in-sample 2010–2022 result until it is re-estimated on 2021–2025 with the 2026-27 holdout; (C) underdogs benefit more from fouling up 3 than favorites (Pomeroy's qualitative claim), after controlling for opponent 3-point skill and bonus state.
- Data needed: sportsdataverse / hoopR / ESPN NCAAB PBP (the repo already has large ESPN CBB PBP under data/cbb and research/ideas inventories): score, clock, shot clock if present, foul/FT/rebound events, team ids, KenPom or pregame WP as a favorite/dog flag, free-throw skill. Kalshi KXNCAAMBGAME, KXNCAAMBSPREAD, KXNCAAMBTOTAL candles.
- How to measure: Define up-3, defense has the decision, <=21 seconds. Label foul vs defend. Compute OT-adjusted win % overall and by clock cells, favorite vs dog, and bonus state. Recreate Zapata's 34-cell grid only if shot clock is reliably in the PBP; otherwise use coarser clock buckets and preregister them. Primary window 2021-22 through 2025-26; hold out 2026-27 only.
- Kalshi: Pregame KXNCAAMBGAME / close KXNCAAMBSPREAD only via a coach-tendency feature (which coaches foul up 3, and in which clock cells) plus a tiny WP adjustment in likely close games. This is mostly a live endgame input. Effect vs market is small (order 1–2 WP points in the state, rarer as a full-game priced edge). Totals can also move (FTs and extra possessions).
- Expected effect / uncertainty: Zapata's +1.63 pp is an average across cells and is not a betting ROI. Ezekowitz's 2009-10 test was underpowered and not significant. Many cells are sparse, so a 2021–2025 replication may not match the grid. Uncertainty: medium-high on a priced edge, medium on the qualitative 'no blanket foul' result.
- Testability rank (1 = most testable): 3

### DR-2026-12-01-05 — NCAAB: underdogs up 2 (or tied) can gain by fouling a poor FT shooter when the shot clock is off

- Sport: NCAAB
- Status: new
- Verified: yes
- Confidence: high on the opened KenPom/Safir calculations and the USF/BYU worked example; medium on whether 2021+ coaches still leave this on the table and whether Kalshi pregame prices any of it
- Duplicate note: Not the same as foul-up-3 (DR-04) or IDEA-91 (NBA).
- What it claims: Ken Pomeroy and Jonathan Safir (kenpom.com blog, 2020-07-21) analyze fouling when leading by 2, by 1, or tied, with the shot clock off, using 11 seasons of PBP and pregame win probability bins. The decision depends on the fouled player's FT% and whether the fouling team wants to avoid OT (underdogs do). Worked example: a team with 20–60% pregame WP, up 2, opponent starting a possession with 15–30 seconds left: not fouling has p(W)=0.742 from p(OT)=0.301, p(W|OT)=0.462, p(W|Reg)=0.863. Fouling a 60% FT shooter (their USF-vs-BYU-style case) is given as p(OT)=0.317, p(W|Reg)=0.911, p(W)=0.769, a +2.7 percentage-point WP gain. In the actual USF/BYU game, USF fouled Yoeli Childs (54% FT that season, 63% career) when up 2 with 17 seconds left. They report a 69% single-bonus breakeven FT% in that 20–60% WP, up-2 case. The strategy is most viable for underdogs up 2 in the single bonus, and also useful for underdogs when tied in the single bonus. They note first FT attempts in power-conference two-shot fouls since 2010 were 67.4% vs 73.1% on the second shot. They also state fouling up 3 is a worse proposition for a favorite than an underdog.
- Source URLs:
  - https://kenpom.com/blog/the-guide-to-fouling-when-leading-or-tied/
- Source notes: Full post was opened. Chart images (breakeven FT% by WP bin and bonus) were not separately digitized; use the text numbers and, if testing, rebuild the charts from PBP rather than reading pixels.
- Testable prediction: In 2021+ men's D-I (hold out 2026-27 only), when an underdog leads by 2 (or is tied) and the opponent starts a possession with 15–30 seconds left and the shot clock off, fouling a below-breakeven FT shooter raises overtime-adjusted win rate relative to defending, after adjusting for pregame WP and bonus. Most teams still almost never intentionally foul in this state (Pomeroy: 'for the most part' it was theoretical until USF). First-shot FT% in these late fouls is lower than season FT%.
- Data needed: hoopR / sportsdataverse / ESPN NCAAB PBP and player FT rates; KenPom or our model's pregame WP; bonus state; Kalshi KXNCAAMBGAME and KXNCAAMBSPREAD candles.
- How to measure: Preregister the state (up 2 or tied, 15–30 seconds, shot clock off or <= remaining game clock, defense has the choice). Classify intentional foul vs defend (hand-audit a sample; do not treat all fouls as intentional). Estimate WP and OT rates. Compare coaches' actual choices to a Pomeroy-Safir-style breakeven FT% rule fit on 2021–2025 only.
- Kalshi: Mostly live KXNCAAMBGAME / close spreads. Pregame: a weak feature (coach staffs known to foul up 2; underdog close-game WP). Expected pregame priced edge is tiny; the +2.7 pp is a single-state illustration, not a season-long ROI.
- Expected effect / uncertainty: The +2.7 pp example depends on FT skill, bonus, OR%, and WP bin. Historical intentional-foul N in the up-2 state may still be small, which is itself evidence of leftover coach conservatism. Uncertainty: medium.
- Testability rank (1 = most testable): 4

### DR-2026-12-01-06 — NCAAB: calling timeout with the ball, tied, on the last possession is associated with worse offense

- Sport: NCAAB
- Status: new
- Verified: yes
- Confidence: high that Ezekowitz reported these 2009-10 numbers; low-to-medium that the effect is causal (he flags selection bias and missing timestamps)
- Duplicate note: No matching FINDINGS/ideas entry found for late CBB timeouts when tied.
- What it claims: John Ezekowitz (Harvard Sports Analysis Collective, 2010-08-30) used 2009-10 close-game last possessions (end of 2nd half or OT, team could tie or take the lead). For possessions with the score tied: 452 teams, 235 called a timeout and scored on 35.7% of those possessions (0.773 points per possession); 217 did not call timeout and scored 53.0% of the time (1.06 PPP). The score-rate difference was significant (two-sample t-test p=0.0002); teams that did not call timeout were described as twice as likely to score in a logistic regression (p<0.001, pseudo-R^2 0.226). PPP difference p=0.022 (Wilcoxon). Teams that scored in the sample won 69% of the time. He hypothesizes the timeout's value accrues to the defense (asymmetric information). He and a commenter note possible selection bias (timeouts with almost no time left; no timestamps logged because PBP clocks were unreliable) and that timeouts remaining were not in the data.
- Source URLs:
  - https://harvardsportsanalysis.wordpress.com/2010/08/late-game-timeouts-if-the-game-is-tied-let-them-play/
- Source notes: wordpress.com page opened. The harvardsportsanalysis.org URL for the same slug returned 404. This is a single-season, 2010 study; it must be replicated on 2021+ before use.
- Testable prediction: In 2021+ men's D-I (hold out 2026-27 only), on last possessions with the score tied and enough clock to get a normal shot (preregister e.g. >=8 seconds), possessions after a timeout have lower score rate and PPP than no-timeout possessions after adjusting for time remaining, timeouts remaining, and team offensive quality. The raw 35.7% vs 53.0% gap should shrink after those controls.
- Data needed: hoopR / ESPN NCAAB PBP with reliable game clock, timeout events, score, and period end. Team quality (KenPom or our model). Kalshi KXNCAAMBGAME.
- How to measure: Define last possession, score tied, clock bucket. Treatment = timeout by either team immediately before the possession (almost always the offense, per Ezekowitz). Outcomes: score yes/no, points, win. Fit a 2021–2025 regression or matching model with clock and team strength; hold out 2026-27. Hand-check a sample for inbound/heave vs half-court sets.
- Kalshi: Live ML only, and only if the effect survives clock controls. Pregame pricing is negligible. If real, it is a few tenths of a point of expected scoring on a rare possession, which can still flip a tight game but is easy to overfit.
- Expected effect / uncertainty: The 2010 raw gap is large but almost certainly inflated by selection (very short clock, designed last-second plays). A modern replication may find a small negative or null causal effect. Uncertainty: high.
- Testability rank (1 = most testable): 8

### DR-2026-12-01-07 — NBA: a timeout during an opponent run is slightly disadvantageous in the next minute

- Sport: NBA
- Status: new
- Verified: yes
- Confidence: high on the paper's ATT in its  sample and outcome definition; medium on whether the effect still holds under the 2017+ timeout rules in a 2021+ window, and low on a pregame Kalshi edge
- Duplicate note: Not the same as IDEA-91 (late fouling). No Gibbs/Elmore/Fosdick timeout entry found in FINDINGS or ideas.jsonl.
- What it claims: Connor Gibbs, Ryan Elmore, and Bailey Fosdick (arXiv 2011.11691v3, revised 2021-09-23) study NBA timeouts during an opposing 'run,' defined as at least a 9-point change in score difference in the prior two minutes. After SUTVA-motivated filters they have 4,684 runs (834 with a timeout, 3,850 without). The outcome is the integrated, centered score difference over the next one-minute window (their Equation 5): positive means the team in trouble stopped the run, negative means the run continued. The estimated average treatment effect on the treated is -0.35 (Abadie-Imbens SE 0.07, p<0.001): calling a timeout is slightly disadvantageous on this scale. Comebacks after a run are common either way. The unmatched naive estimate was -0.08 and insignificant until matching. Twenty of 30 franchises had negative point estimates; Indiana and Utah were singled out as having significant negative franchise ATTs; no team had a significant positive ATT. The study is observational (propensity-score matching) and they report sensitivity to unobserved confounding at Γ ≈ 1.50.
- Source URLs:
  - https://arxiv.org/abs/2011.11691
  - https://arxiv.org/pdf/2011.11691
- Source notes: Abstract and PDF text were opened. Outcome units are point-minutes (integral of score-difference change over one minute), not raw points and not win probability.
- Testable prediction: On NBA games 2021+ (hold out 2026-27 only), using the same run definition and one-minute integrated outcome, the ATT of a timeout during an opposing run remains negative or near zero, not positive. A 'stop the run with a timeout' heuristic does not improve short-term score difference versus letting play continue, after matching on time, score, WP, and possession.
- Data needed: NBA event PBP with clock and score (the 2026-12-01 ideas inventory notes ESPN NBA event PBP is now on disk for the current season; historical seasons still need a 2021–2025 event file, e.g. nba_api or hoopR). Timeout events, team, score, period. Kalshi KXNBATOTAL / KXNBASPREAD / KXNBAGAME; live if listed.
- How to measure: Replicate Gibbs et al. filters on 2021–2025 PBP; report ATT and franchise heterogeneity. Do not treat their -0.35 as a betting unit. Optional: also report next-possession points and WP change as secondary outcomes, with the caveat the authors rejected WP as a primary outcome.
- Kalshi: Not a pregame pricing rule. Possible live total/spread micro-adjustment if a run is underway and a timeout is called (very small). Main value is not burning a decision-policy prior that 'timeouts stop runs.'
- Expected effect / uncertainty: ATT -0.35 on a custom one-minute integral is 'slight' by the authors' own wording. Causal identification is sensitive to unobserved coaching confounders. 2017 timeout-rule changes are already in their setting; further rule changes after 2021 would need a split. Uncertainty on a priced edge: high; on the qualitative result: medium-low.
- Testability rank (1 = most testable): 7

### DR-2026-12-01-08 — Underdogs should raise score variance (Hack-a-Shaq, stall, Hail Mary); favorites should cut it

- Sport: NBA/NCAAB/NFL
- Status: new_theoretical
- Verified: yes
- Confidence: high that this is what Skinner's paper claims as a method; low that a simple Hack-a-Shaq or 'shoot more 3s when trailing' rule is +EV vs current Kalshi prices without a full variance model
- Duplicate note: Related in spirit to IDEA-91 (late fouling vs totals/margins) and to favorite blowout-rest (IDEA-84/93), but this is the general risk/variance principle. Not a duplicate of a logged test.
- What it claims: Brian Skinner (arXiv 1111.0693, 2011-11-02; later JQAS) treats 'risk' as variance in final score. An underdog should accept strategies that raise variance even if they lower expected score; a favorite should cut variance even at some cost to expected points. 'Sometimes the best strategy is the one that leads, on average, to a worse loss.' He develops a binomial-output method and a heuristic, with examples including stalling, the run/pass/Hail Mary choice in football, and the correct use of Hack-a-Shaq. A footnote distinguishes endgame trailing Hack-a-Shaq (more possessions) from the mid-game variance version. The abstract of Skinner and Goldman (arXiv 1512.05652) reviews allocative efficiency, shot-clock dynamic efficiency, and this risk/reward tradeoff, and notes that late in games maximizing expected points is not always the same as maximizing P(win).
- Source URLs:
  - https://arxiv.org/abs/1111.0693
  - https://arxiv.org/abs/1512.05652
- Source notes: Both abstracts and HTML/PDF body were opened. This is a theoretical framework, not a 2021+ empirical betting result.
- Testable prediction: Late in NBA/NCAAB games, trailing underdogs should show higher 3-point rates and/or intentional-foul rates than a mean-points model would pick; leading favorites should show the opposite (fewer 3s, more clock, Hack-a-poor-FT-shooter in some leads). If Kalshi alt-spread and alt-total ladders are too close to a constant-variance shape around the pregame mean, far dog-cover and some under rungs are mispriced in games that are already lopsided mid-game — but that last piece overlaps IDEA-84/85/93 and should not be re-opened as a new idea.
- Data needed: NBA/NCAAB PBP (shot type, foul, clock, score); nflverse for Hail Mary / 4th-and-long when trailing. Our pregame WP. Kalshi alt ladders: KXNBASPREAD, KXNBATOTAL, KXNCAAMBSPREAD, KXNCAAMBTOTAL.
- How to measure: Estimate shot-type and foul rates by score difference and time remaining, 2021+ (hold out 2026-27 only), vs a mean-only policy. Then map those rates into a score-difference variance and compare to Kalshi ladder implied SDs. If testing Hack-a-Shaq, restrict to known poor FT shooters and declared game states; do not lump all intentional fouls.
- Kalshi: Directly about alt-spread and alt-total shape (KXNBASPREAD, KXNBATOTAL, KXNCAAMBSPREAD, KXNCAAMBTOTAL), especially live. Pregame only if a team/coach has a stable late-game variance habit. Overlaps existing blowout-tail ideas — share results, do not double-count.
- Expected effect / uncertainty: The principle is standard; the priced edge depends on whether our current ladder already has state-dependent variance (if it does, incremental value is small). Uncertainty: high on edge, low on the qualitative principle.
- Testability rank (1 = most testable): 10

### DR-2026-12-01-09 — NHL: coaches have historically pulled the goalie too late; retest whether 2021+ timing still lags

- Sport: NHL
- Status: partial_repeat
- Verified: yes
- Confidence: high on the 2007-08 Beaudoin-Swartz simulation results and on Galea/Hall's later descriptive numbers; medium on whether a 2021+ coach-timing gap remains large enough to price
- Duplicate of: research/scout/papers_library.md already catalogs Asness and Brown (2018), SSRN 3132563, 'A Bellman-style model shows coaches pull the goalie far too late.' FINDINGS items about starting goalies (confirmation, travel) are a different question.
- Duplicate note: Do not treat empty-net pull timing as a new literature discovery. There was no FINDINGS hypothesis that tests 2021+ pull clocks vs an optimal policy against Kalshi totals/ML.
- What it claims: Beaudoin and Swartz (The American Statistician 2010; open PDF at SFU) simulate NHL games from 2007-08 data. They report that coaches typically pulled with 1:00 left when trailing by one goal and 1:30 when trailing by two. One of their better listed strategies is: pull until the score is tied in any power-play or 4-on-4; if 5-on-5, pull with 3:00 left when trailing by 1 and with 6:00 left when trailing by 2; never pull shorthanded. That strategy's ANP is 0.0914 vs 0.0661 for the 'current' (2007-08) strategy in their Table 7. They say a more aggressive approach improves on then-current strategy by 1.5 standings points, and that even better strategies might be worth 2–3 points per season; 13 teams (43%) would have been seeded higher with an extra 2.1 points in 2007-08. Alexander Galea (2021-01-15) models historical pull results and reports maximum-likelihood success odds of 26% ± 4% when pulling at 3:00 left, and cites Sportsnet 2015-16 raw splits of 16% success for pulls between 1:30 and 5:00 vs 10% under 1:30 (he adds binomial error: 16±3% vs 10±1%). Meghan Hall (Hockey Graphs, 2020-05-18), using Evolving-Hockey PBP 2013-14 through 2019-20 (until the pause), reports a pull in 98% of last-two-minute trailing situations and documents average pull times by deficit (figures in the article; I am not reading numbers off the images).
- Source URLs:
  - https://www.sfu.ca/~tswartz/papers/goalie.pdf
  - https://galea.dev/blog/when-to-pull-the-goalie-running-the-numbers-on-nhl-goalie-pulls
  - https://hockey-graphs.com/2020/05/18/the-state-of-goalie-pulling-in-the-nhl/
  - https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3132563
- Source notes: Beaudoin PDF, Galea post, and Hall post were opened. Asness and Brown 2018 is already in papers_library (abstract catalog only this run; do not invent their 6:10 figure from secondary tables). Scoring-rate regime has changed since 2007-08, so their 3:00/6:00 times are not plug-in numbers for 2021+; the test is to re-estimate an optimal pull clock on 2021–2025 and compare it with actual pull times.
- Testable prediction: On NHL 2021+ regular seasons (hold out 2026-27 only), trailing-by-1 5-on-5 pull times are earlier than the 2007-08 one-minute habit (Hall already showed movement through 2019-20) but still later than a 2021–2025 scoring-rate optimum. Earlier-than-peer pulls, holding score and time fixed, have a higher chance of tying before an empty-net goal than later pulls, up to a point. Empty-net goals and regulation/OT rates shift with coach pull-timing, which can move totals and moneyline outcomes.
- Data needed: Official NHL PBP / NHL API (the repo already stores official NHL PBP in the ideas inventory): goalie pulled / extra attacker / empty-net events, score, time, strength, shots. Team/coach identifiers. Kalshi KXNHLTOTAL, KXNHLSPREAD, and the NHL moneyline series used in the ledger (KXNHL / KXNHLGAME if listed).
- How to measure: For each trailing-by-1 and trailing-by-2 3rd period, record first intentional pull time (exclude delayed-penalty pulls, as Hall does). Compare actual timing to a Poisson or empirical scoring-rate optimum fit on 2021–2025 only. Outcomes: tie before next opponent goal, empty-net goal against, regulation result, OT, total goals. Then test whether coach average pull time predicts residuals vs closing totals and ML in 2021–2025, with 2026-27 held out.
- Kalshi: KXNHLTOTAL is the most natural pregame hook (earlier pulls add empty-net goals and some late tying goals). ML/spread (KXNHLSPREAD, game ML) move with late regulation/OT rates. Live markets, if listed, are the cleanest test. Effect per game is a fraction of a goal and a small WP; a season-long standings-points gap of 1–3 (2007-08 simulation) does not translate 1:1 into a Kalshi unit edge. If 2021+ coaches already pull near 3:00 down 1, the remaining gap may be small.
- Expected effect / uncertainty: High that the old 1:00 rule was too late; medium that a large gap remains after 2015–2020 coaching changes; high uncertainty on current Kalshi mispricing. Must re-estimate with current scoring rates.
- Testability rank (1 = most testable): 2

### DR-2026-12-01-10 — REPEAT: 4th-down aggression raises totals (Romer conservatism as a two-coach game)

- Sport: NFL
- Status: repeat
- Verified: yes
- Confidence: n/a — already logged
- Duplicate of: research/scout/FINDINGS.md #25 (NFL-4TH-DOWN-AGGRESSION-OVER); research/scout/papers_library.md SSRN 7442632; Romer JPE 2006 (https://eml.berkeley.edu/~dromer/papers/JPE_April06.pdf) is the classic conservatism paper already used there.
- Duplicate note: Do not re-list as a new idea. The 2021+ test (hold out 2026-27 only) and the 'has 4th-down conservatism decayed?' update belong to the existing #25 / literature lane. nfl__aj's 2026-10-16 reel 'Teams are leaving a LOT of meat on the bone in short yardage situations' (https://www.instagram.com/p/DekjCCRRnk_/) is title-only; audio was not transcribed.
- What it claims: Already in FINDINGS #25: Lawson Rubenstein et al. (SSRN 7442632, Sep 2026) find that when one team breaks first and goes aggressive on 4th down, the game is 81% more likely to go over its closing total, with no change vs the closing spread. Romer (2006) is the classic result that actual 4th-down choices are far more conservative than a dynamic-program recommended cut.
- Source URLs:
  - https://eml.berkeley.edu/~dromer/papers/JPE_April06.pdf
  - https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7442632
- Source notes: Romer PDF was opened this run (JPE 2006). SSRN 7442632 was not re-fetched; rely on the existing FINDINGS writeup rather than new numbers.
- Testable prediction: Already preregistered in #25: pregame proxy is each coach's rolling 4th-down go-rate over expected; especially pairings with at least one aggressive coach; outcome is over/under vs closing total. Keep the holdout at 2026-27 only (the existing FINDINGS text must not be edited here).
- Data needed: nflverse pbp + closing totals + Kalshi KXNFLTOTAL, as in #25.
- How to measure: See FINDINGS #25. Do not start a parallel test.
- Kalshi: KXNFLTOTAL, as already noted in #25.
- Expected effect / uncertainty: See #25. Not re-estimated here.
- Testability rank (1 = most testable): 9

### DR-2026-12-01-11 — REPEAT: kickers and coaches treat the 35-yard line as a reference point

- Sport: NFL
- Status: repeat
- Verified: yes
- Confidence: n/a — already logged
- Duplicate of: research/scout/FINDINGS.md entry on Pina & Sharma (2026), Managerial and Decision Economics 47(8), doi 10.1002/mde.70155, field-goal range / YL35 vs YL34.
- Duplicate note: Do not amend that FINDINGS entry. This is only a cross-reference. Note: that entry's test window text said 'current 2026 season held out'; the standing rule is hold out 2026-27 only.
- What it claims: Already logged: kickers show an anomalous make spike at the 35-yard line and a dip at 34; on 4th down, coaches attempt FGs about 10 percentage points less often at YL35 than at YL34 even though YL35 converts at a higher rate (per the FINDINGS summary of the abstract).
- Source URLs:
  - https://doi.org/10.1002/mde.70155
- Source notes: Not re-fetched this run; listed only as a duplicate pointer.
- Testable prediction: See the existing FINDINGS entry, with holdout corrected to 2026-27 only if that test is run.
- Data needed: nflverse FG attempts, as already specified.
- How to measure: See FINDINGS. Do not start a parallel test.
- Kalshi: Kicker-points and team totals, as already noted.
- Expected effect / uncertainty: See FINDINGS.

### DR-2026-12-01-12 — REPEAT: garbage-time minutes vs far Over alt totals

- Sport: NBA
- Status: repeat
- Verified: yes
- Confidence: n/a — already logged
- Duplicate of: IDEA-2026-11-30-85 (Garbage-time minutes should cheapen far NBA Over alts if benches play slower than a constant-effort total).
- Duplicate note: Do not re-open as a new idea or edit research/ideas/.
- What it claims: Already in ideas.jsonl IDEA-85: pregame blowout risk plus a trailing tendency to play garbage minutes should move the total distribution if garbage pace differs from regulation pace; far Overs would be overpriced under a constant-effort total.
- Source notes: Internal duplicate check only.
- Testable prediction: See IDEA-85.
- Data needed: See IDEA-85.
- How to measure: See IDEA-85. Do not start a parallel test.
- Kalshi: KXNBATOTAL alt rungs, as in IDEA-85.
- Expected effect / uncertainty: See IDEA-85 (status logged as lost in ideas.jsonl at the time of this check).

### DR-2026-12-01-13 — REPEAT: favorites sitting starters in blowouts compress alt-spread tails

- Sport: NBA/NCAAB
- Status: repeat
- Verified: yes
- Confidence: n/a — already logged
- Duplicate of: IDEA-2026-11-30-84 (NBA favorite blowout-rest / t_pull_when_leading) and IDEA-2026-11-30-93 (NCAAB trailing starter-pull / blowout-bench rates vs alt-spread tails).
- Duplicate note: Do not edit research/ideas/ or re-list as new.
- What it claims: Already logged: if favorites sit starters once a lead is large, realized margins shrink vs a constant-effort distribution, and far favorite-cover rungs can be overpriced.
- Source notes: Internal duplicate check only.
- Testable prediction: See IDEA-84 and IDEA-93.
- Data needed: See those idea records.
- How to measure: See those idea records.
- Kalshi: KXNBASPREAD and KXNCAAMBSPREAD far rungs, as already specified.
- Expected effect / uncertainty: See those records (IDEA-84 status was 'lost' at the time of this check; IDEA-93 was 'testing').

### DR-2026-12-01-14 — UNVERIFIED (caption only): nfl__aj 'Injuries aren't random'

- Sport: NFL
- Status: unverified_caption_only
- Verified: no
- Confidence: low — title and hashtags only; spoken argument not read
- Duplicate of: Possibly related to existing injury/workload items (including scout #114 on bye-week injuries) but the reel's actual claim was not recovered.
- Duplicate note: Do not invent a mechanism. Hashtags were #goata and #woata; I did not verify what those acronyms mean and I am not expanding them.
- What it claims: The public Instagram caption is only: "Injuries aren't random #nfl #goata #woata" on https://www.instagram.com/p/DgA3UoWMRL-/ (2026-11-21, 148 likes, 4,595 plays at scrape time). The account is AJ / nfl__aj (https://www.instagram.com/nfl__aj/). The spoken reel was not transcribed, so no numeric claim, surface/turf claim, or workload claim from this reel is verified.
- Source URLs:
  - https://www.instagram.com/nfl__aj/
  - https://www.instagram.com/p/DgA3UoWMRL-/
  - https://www.linktr.ee/nfl__aj
- Source notes: Profile and post were scraped; captions only. Linktree lists TikTok, YouTube (@aj-nfl), X (@nfl__aj), a Google Sheet, and ajbensman.substack.com. The Substack homepage was opened and showed no readable article body ('Launched 6 months ago'). An older search hit instagram.com/p/CHi8P1KhMQi/ was a 2020 KinectMD turf post, not this reel — do not mix them.
- Testable prediction: None from this reel until the audio or a writeup is read. If a later transcript claims injuries cluster by surface, workload, or prior injury, test that on 2021+ nflverse injury files with 2026-27 held out, and first run a duplicate check against existing injury hypotheses.
- Data needed: n/a until the claim is known.
- How to measure: n/a
- Kalshi: n/a
- Expected effect / uncertainty: Unverified.

### DR-2026-12-01-15 — UNVERIFIED (caption only): nfl__aj 'NFL teams are using their star wide receivers all wrong'

- Sport: NFL
- Status: unverified_caption_only
- Verified: no
- Confidence: low — title only; spoken argument not read
- Duplicate note: No matching FINDINGS/ideas entry was found under this title, but without the actual claim a uniqueness check is incomplete.
- What it claims: The public Instagram caption is only: "NFL teams are using their star wide receivers all wrong #nfl" on https://www.instagram.com/p/DfY30gtR9IU/ (2026-11-06, 3,144 likes, 61,682 plays at scrape time). No target-share, personnel, or coverage claim from the reel is verified.
- Source URLs:
  - https://www.instagram.com/p/DfY30gtR9IU/
- Source notes: Post scraped; title/caption only. Audio not transcribed. Do not invent a 12-personnel or target-share mechanism.
- Testable prediction: None until the reel or a writeup is read.
- Data needed: n/a until the claim is known. If a later transcript is about usage vs coverage or personnel, nflverse PBP + personnel + targets would be the data.
- How to measure: n/a
- Kalshi: Possibly KXNFLRECYDS / WR props, only after the claim is known.
- Expected effect / uncertainty: Unverified.

## Top 10 by testability

Ranked by how cleanly the idea can be tested with public PBP and a 2021+ window (hold out 2026-27 only), not by expected ROI. Repeats stay in the list when they are already the cleanest tests, so work is not duplicated.

1. **DR-2026-12-01-03** — Icing the kicker has a negligible effect; the leftover timeout is the real decision. verified. https://daniels.du.edu/blog/research-does-icing-the-kicker-work/

2. **DR-2026-12-01-09** [partial_repeat] — NHL: coaches have historically pulled the goalie too late; retest whether 2021+ timing still lags. verified. https://www.sfu.ca/~tswartz/papers/goalie.pdf

3. **DR-2026-12-01-04** — NCAAB foul-up-3 is cell-specific, not a blanket rule. verified. https://arxiv.org/abs/2402.13289

4. **DR-2026-12-01-05** — NCAAB: underdogs up 2 (or tied) can gain by fouling a poor FT shooter when the shot clock is off. verified. https://kenpom.com/blog/the-guide-to-fouling-when-leading-or-tied/

5. **DR-2026-12-01-02** — NFL 2-point chart: go for 2 when down 8 (and in other lumpy margins), kick when the WP step is larger at +1 than at +2. verified. https://www.theonlycolors.com/2015/7/8/8879449/game-theory-going-for-two-with-the-lead

6. **DR-2026-12-01-01** — NFL late lead-by-3: kicking a FG to go up 6 can help the trailing team. verified. https://www.pff.com/news/nfl-why-kicking-field-goals-to-go-up-6-points-late-in-games-is-the-wrong-thing-to-do

7. **DR-2026-12-01-07** — NBA: a timeout during an opponent run is slightly disadvantageous in the next minute. verified. https://arxiv.org/abs/2011.11691

8. **DR-2026-12-01-06** — NCAAB: calling timeout with the ball, tied, on the last possession is associated with worse offense. verified. https://harvardsportsanalysis.wordpress.com/2010/08/late-game-timeouts-if-the-game-is-tied-let-them-play/

9. **DR-2026-12-01-10** [repeat] — REPEAT: 4th-down aggression raises totals (Romer conservatism as a two-coach game). verified. https://eml.berkeley.edu/~dromer/papers/JPE_April06.pdf

10. **DR-2026-12-01-08** — Underdogs should raise score variance (Hack-a-Shaq, stall, Hail Mary); favorites should cut it. verified. https://arxiv.org/abs/1111.0693

## Could not read

- nfl__aj reel **audio/transcripts**: Instagram scrapes returned titles and engagement only. Region-beta wording in the brief was not confirmed from the Nov 14 reel itself.
- ajbensman.substack.com: homepage opened, no article body.
- Benjamin Morris FiveThirtyEight articles (classic 2-point posts): URLs not successfully opened this run.
- Michael Lopez and Noah Davis FiveThirtyEight goalie-pull article (2015): URL not confirmed/opened; Hall cites it.
- AP story on going for 2 when down 8: HTTP 403.
- NYT Upshot 2024 2-point guide: fetch timed out.
- harvardsportsanalysis.org copy of the 2010 timeout post: 404; the wordpress.com copy worked.
- CHANCE / Taylor & Francis full text of the icing-the-kicker paper: not opened (paywall). The Daniels interview was.
- Asness and Brown 2018 full paper: not re-opened; already catalogued in papers_library from the abstract.
- Athletic 'foul up 3' 2025 article and Sengupta Wharton PDF: not fetched (higher-quality open sources already covered the topic).
- The Athletic / paywalled clock-management pieces, and a Yahoo 'prevent defense' study: not opened, so no prevent-defense idea is logged as verified.

## Firecrawl

Credits at start: 51,092 remaining. Credits at end: 51,040 remaining. Used this task: 52 (search + Instagram scrapes after plain curl/WebFetch failed on social pages; several scrapes reported 0 or 10 credits each). Well above the 15,000 floor and under the ~8,000 task cap.

