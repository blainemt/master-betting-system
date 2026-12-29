# Pricing & betting-math podcasts mined via Firecrawl — 2026-12-25

Task GB-129. Requested by Blaine (t2976u/t2977u), plus his follow-up asking for smaller niche podcasts and a listening list (t2978u).
Retrieved 2026-12-25, about 11:35 PM–12:15 AM PT. Research only: no live DBs, :8787, daemons, orders or pushes were touched. No video or audio was downloaded.

## How the sources were pulled
- **Firecrawl Alexandria YouTube provider** (`youtube-com`): `videos/channel_videos` listed the channels, and `videos/search_videos` found episodes. `videos/video_transcript` returned the **full caption track with timestamps** for every episode below.
- **Particle podcast provider** (episode search and transcripts): returned `THIRD_PARTY_DATA_TERMS_REQUIRED`. An org admin would have to accept Particle's terms at https://www.firecrawl.dev/app/alexandria/particle. I did not accept them, so audio-only podcast feeds were not searched. Everything here comes from YouTube caption tracks.
- **Be Better Bettors**: `@BeBetterBettors` returned 404 on YouTube, and searching for "Be Better Bettors" only turned up Spanky interviews on other channels. I found no Be Better Bettors episode to parse.
- Caption kind: `asr` means YouTube auto-captions and `manual` means an uploaded track. Auto-captions can misspell names.
- Overlap: a November 23 scan (`research/grok_work/external_models_scan_2026-11-23/EXTERNAL_MODELS.md`) already covered some older Circles Off episodes (n6VGhUmMd0U, B8JTvjk0xh0, etYEMo4Hc6Q, Iu1JgQJXUWU, _XgQBjoATgc, fAYrhzaiMiM). This pass covers newer or different episodes.

## Episodes parsed (full transcripts)
| # | Channel | Episode | URL | Captions | Published (PT) | Read depth |
|---|---|---|---|---|---|---|
| 1 | Circles Off | How to Actually Project a Player Prop (Step by Step) — Rob Pizzola | https://www.youtube.com/watch?v=nS5cKFCGvUU | asr | 2026-12-09 | full |
| 2 | Circles Off | I Checked My NFL Simulator Against 5,199 Real Games — Rob Pizzola | https://www.youtube.com/watch?v=-_SPL-Lz2GM | asr | 2026-11-25 | full |
| 3 | Unabated | What REALLY Happens When You Ladder a Prop | https://www.youtube.com/watch?v=bDRqNgMUkc0 | asr | 2026-04-23 | full |
| 4 | Circles Off | Stop Parlaying The Obvious Stats... Do This Instead — guest Calvin ("Calvin and Hobo") | https://www.youtube.com/watch?v=IxawuvlnYr8 | asr | 2026-10-21 | full |
| 5 | Circles Off | A Simple SGP Edge Every Bettor Should Be Looking For — guest "Sharp Bettor Than Misser" (caption spelling) | https://www.youtube.com/watch?v=7KEqdjbpdXs | asr | 2026-10-07 | full |
| 6 | Circles Off | Why Right Now Is The Golden Age Of Same Game Parlays — Rishi ("Rishi Bets") | https://www.youtube.com/watch?v=bQvy0GqhKFw | asr | 2026-10-30 | full |
| 7 | Circles Off | How a $28 Max Bet Turned Into a Massive Payout (SGP Exploit Explained) — Plus EV Analytics (Matt) | https://www.youtube.com/watch?v=BnOh7lJmH1o | asr | 2026-05-06 | full |
| 8 | Unabated | I Owe SGPs an Apology | https://www.youtube.com/watch?v=RW9ZMqreIN4 | asr | 2026-12-18 | full |
| 9 | Circles Off | Who's on the Other Side of Your Prediction Market Trade? — Rob Pizzola | https://www.youtube.com/watch?v=PCfYzI9ZFHY | asr | 2026-12-02 | full |
| 10 | Circles Off | Pro Trader Explains The Truth Behind Prediction Market Makers — Chris Dierkes (Novig market maker) | https://www.youtube.com/watch?v=Db-2CssznGk | asr | 2026-09-23 | full |
| 11 | Unabated | How to Start Market Making on Prediction Markets | https://www.youtube.com/watch?v=6oi3FiuCBqM | asr | 2026-11-25 | full |
| 12 | Unabated | The 3 Simple Rules of Live Betting | https://www.youtube.com/watch?v=aQxlQrQYWaw | asr | 2026-07-23 | full |
| 13 | Circles Off | Former Sportsbook Trader Explains How to Beat the Books — ex-PointsBet trader "Shipper" (caption spelling) | https://www.youtube.com/watch?v=Rnpc_jemm10 | asr | 2026-04-01 | keyword-targeted |
| 14 | Circles Off | FanDuel's Bet Protect+ Explained By The Man Who Built It — John Seedo (caption spelling), FanDuel VP Sportsbook Product | https://www.youtube.com/watch?v=ausV9VnWlxQ | asr | 2026-04-29 | keyword-targeted |
| 15 | Circles Off | How This Pro Sports Bettor Beats The NHL (Without A Model) | https://www.youtube.com/watch?v=bKmruwiDifk | asr | 2026-11-20 | keyword-targeted |
| 16 | Circles Off | Prediction Market Fees Explained by a Pro Bettor — Captain Jack Andrews | https://www.youtube.com/watch?v=HYx1NHPYGbk | asr | 2026-12-18 | keyword-targeted |
| 17 | Circles Off | This Betting Analysis Looks Smart. I Tested It on Coin Flips. | https://www.youtube.com/watch?v=htsh9RmOeWw | asr | 2026-12-16 | keyword-targeted |
| 18 | Circles Off | What $3 Million of NFL Bets Taught Me About Timing | https://www.youtube.com/watch?v=c6UWYLJtOIc | asr | 2026-11-11 | skim (mostly timing/CLV, not used) |
| 19 | Inside Prediction Markets (niche) | How Long Can You Blame Variance? RFQ Returns, Late Steam & Christmas Football | https://www.youtube.com/watch?v=7_jE6AkvZrA | manual | 2026-12-23 | keyword-targeted |
| 20 | Inside Prediction Markets (niche) | Inside Novig's New Market Making Firm: Manhattan Athletic Group (MAG) | https://www.youtube.com/watch?v=n0nQxA3Dyjw | manual | 2026-08-05 | keyword-targeted |
| 21 | Inside Prediction Markets (niche) | Finding Success in NBA Trading: From Top-Down to Modeling — Seth ("Soarin") | https://www.youtube.com/watch?v=L8d_NlornNo | manual | 2026-10-14 | keyword-targeted |
| 22 | Inside Prediction Markets (niche) | Trading a Loaded NFL Slate: Popular Props, Pricing Pressure and Surging Volume | https://www.youtube.com/watch?v=UBS7l_rYuyk | manual | 2026-11-25 | skim (little pricing content) |
| 23 | Inside Prediction Markets (niche) | Inside the Mind of a 15-Year SIG Trader & The Future of Prediction Markets | https://www.youtube.com/watch?v=BavoFR3HPRM | manual | 2026-06-24 | keyword-targeted |
| 24 | Odds on Open (niche) | "I think of everything as a bet" — Ex-SIG Quant Trader Andrew Courtney | https://www.youtube.com/watch?v=MXDozNbr7Js | asr | 2026-02-12 | skim |
| 25 | Odds on Open (niche) | Greed Makes Markets: Market Making From First Principles With an HFT Quant | https://www.youtube.com/watch?v=iqEFMb1aKNU | asr | 2026-09-03 | skim (general finance) |
| 26 | Bet The Process | Bet The Process with Judah Fortgang | https://www.youtube.com/watch?v=k1k3AqTZG44 | asr | 2026-10-21 | keyword-targeted |
| 27 | Bet The Process | Bet The Process with Andrew Courtney | https://www.youtube.com/watch?v=ecB_k65nyqo | asr | 2026-08-20 | keyword-targeted |
| 28 | Captain Jack Andrews (niche) | How Do Sportsbooks Make Odds? A Bookie Tells All — Adam Bjorn | https://www.youtube.com/watch?v=AAgHmQRaH7Q | asr | 2021-08-30 | skim |
| 29 | Captain Jack Andrews (niche) | Exploiting a FanDuel Mistake For Big Money \| NFL Reverse Teasers | https://www.youtube.com/watch?v=5HCJphBe_mQ | manual | 2021-11-01 | full |
| 30 | Betting Startups Podcast (niche) | Ep. 239: Quantifying sports outcomes with Wall Street math — BTA Sports | https://www.youtube.com/watch?v=K4N8RQaOvBw | asr | 2026-12-09 | skim (product pitch) |

"Keyword-targeted" means I pulled the full transcript and read the passages around pricing, correlation, props, RFQ, fees and live-betting terms, not every minute.

## What the speakers said (source claims only)
Quotes are from captions, lightly trimmed. Timestamps are caption start times.

**Prop projection and distributions**
- Pizzola, #1 [0:02:55]: a player who went over a line in "18 out of 20" games went over the next game "86%" of the time, and a perfect 20/20 went over "92%". He tested this on about 48,000 NBA player-games, using lines he drew himself rather than sportsbook lines.
- #1 [0:06:38]: how much of a 10-game gap carries into the next 10 games: 3PA/min 90%, 2PA/min 89%, minutes 82%, FTA/min 77%, FT% about half, 2P% about a third, **3P% 10%**.
- #1 [0:08:19]: the best minutes mix was "about three quarters last 10 games and one quarter season average", and the average minutes miss was about 4.5 per night. [0:09:53] For shooting percentages, the best method was season makes/attempts plus last season at half weight plus league-average pseudo-shots (100 twos, 200 threes, 25 free throws). Adding the last 10 games of shooting got a weight of "basically zero".
- #1 [0:13:04]: when a team's leading scorer missed 5+ games, his five highest-minute teammates played "1.7 more minutes", took "11% more shots per minute" and scored "2.3 more points".
- #1 [0:13:40]: for players projected around 20 points, "only about half of all games landed within five points", and "about one in six" missed by more than 10.
- #1 [0:17:23]: giving the model the actual minutes cut the average miss from 5.35 to 4.56. Starters played "about three fewer minutes" in games decided by more than 20 and "about two more" in games decided by 5 or fewer.
- #1 [0:19:36]: if the model says 39% and the market says 48%, ask "what does the market possibly know that I don't?"
- Unabated, #3 [0:03:49]: a prop distribution has "a big spike on the left side" from injuries and ejections, and is right-skewed overall. [0:05:15] Higher ladder rungs "become one-way markets, where the books can hide all the vig". [0:05:34] They back out the book's implied mean (Ohtani Ks 6.8–6.9) from the main line to estimate the vig on each rung. [0:08:59]–[0:10:20] A ladder only makes sense with a pricing error, fatter tails than the market prices, or an unpriced correlation. Otherwise, "pick the best, most mispriced rung".

**Game simulation, key numbers, alt ladders**
- Pizzola, #2 [0:16:51]: the SD of NFL final margin minus closing spread is about 13 points in real games and about 13.5 in his drive-based sim. [0:17:19] Real games end with a margin of exactly 3 "about 14 and a half%" of the time, but "the sim says only seven". The cause is that the sim has no clock management. [0:25:38] Fix: on each team's last two drives, cut the TD chance in half if ahead, double the FG chance if down 1–3, and press for the TD if down 4–8. That raised 3-point games to about 8.5%, still short of 14.5%.
- #2 [0:13:06]: the sim RB averaged about 87 rushing yards, but his median was about 79, because of skew.
- #2 [0:21:34]: "home team wins + RB 80+ rushing yards" is about 27% if you multiply the legs as independent, and "almost 32" in the sim. [0:22:39] Favorite covers and game goes over happened together "about as often as chance", in both the sim and 20 seasons of real games.
- Captain Jack, #29 [0:07:08]–[0:08:45]: FanDuel mispriced reverse teasers, and moving totals 6–7 points was "by far preferable" to moving spreads. He priced each alt total with an alt-line calculator and found about an 18% edge before FanDuel repriced.

**SGP / combo correlation**
- Calvin, #4 [0:03:12]–[0:06:44]: rookie C Donovan Clingan averaged "6 and 1/2 fouls per 36". A block is "not a foul", so 4+ blocks meant more minutes and a better chance at a double-double. Some books priced the SGP with "zero correlation", just their standard SGP hold. [0:06:52] "it's only about correlation."
- Rishi, #6 [0:03:03]: a high-aDOT WR's under-receptions/over-yards pair is less negatively correlated than a typical WR's, but books apply the standard correlation boost. [0:05:10] The cleanest spot is when the book treats two legs as negatively correlated and you think they are positively correlated: if the SGP pays **more** than the legs multiplied independently, it is mispriced. [0:09:30] He will "almost never" combine more than two same-game legs. [0:14:25] Prediction-market combo makers compete so hard that they "may be getting a minus EV price" at times. [0:19:10] On near-certain (99¢) bets, he takes what is available but does not leave a resting order, because it would only fill if he were wrong. [0:30:09] Golf RFQ makers "mostly offer between rounds".
- Plus EV Analytics, #7 [0:02:39]–[0:04:57]: check for legs that are "perfectly correlated". If favorite team total over plus dog team total under already guarantees the favorite covering, adding that spread leg "should not change" the price. On one book it raised the payout, and one alt-spread rung jumped from about +480 to +850. The ticket paid about 145:1 against about 30:1 fair.
- "Sharp Bettor Than Misser", #5 [0:01:54]: an SGP engine bug moved a whole-number MLB total "to the next half" whenever another leg was added. He paired it with an under on a rare event (triples) [0:02:27].
- Unabated, #8 [0:02:43]: SGP margins "can be 10% or more". [0:03:29] Many prediction-market RFQ providers used to copy FanDuel's SGP price with a bot, until FanDuel required login. Now they rely on "their own correlation engines", which vary widely in quality. [0:04:54] "checking replies at different times is also a way to find value". [0:07:31] QB rushing overs were inversely correlated with winning, because QBs mostly scramble on broken pass plays.
- Ex-PointsBet trader, #13 [0:34:22]: live props depend on team-specific second-half run/pass tendencies by lead size. [0:35:19] A running back fumble can leave the price unmoved "for a little bit". [0:46:34] Pairing a team alt spread (win by 14+) with the opposing RB's alt receptions over is team-dependent, because some QBs don't target the RB when trailing.
- Judah Fortgang, #26: focuses on "tails" and matchup-specific game scripts. Prediction markets help him mainly through liquidity.

**Market making, RFQs, fees, live**
- Pizzola, #9 [0:03:14]: a 1¢ bid/ask gap is a good read on the market, but a gap of "something like 10 cents" is not. [0:03:30] Some platforms settle an NFL tie at 50¢ to both sides. [0:07:41] Resting orders get picked off on news. [0:08:29] "A weeknight NHL prop might have $40 on it." [0:11:03] Parlays "usually aren't priced on the order book. You request a price, market makers then quote you directly and they cost more than singles." [0:13:34] RFQ makers may recognize a repeat customer and "choose just not to quote".
- Dierkes, #10 [0:03:54]: "Auto movers are necessary" when flow keeps hitting one side.
- Unabated, #11 [0:02:59]: adverse selection. [0:06:39] Penny-jumping competition. [0:09:29] Pinnacle "might have a $250 limit on a player prop", so copying it for props is questionable. [0:11:12] Show size in small pieces for price discovery. [0:14:11] Worked RFQ example: three ML legs at midpoints 80.5/80/65¢ multiply to 41.86%, and makers quote around 43–46¢. [0:16:43] Rebates give large makers lower effective fees.
- Inside Prediction Markets, #19 [0:10:43]: reads a tweet saying "RFQ maker returns NFL season are essentially rounding error plus 0.01%", from sampled Kalshi RFQs for NFL weeks 1–14, same-game combos, net of fees. [0:17:00] In a 70+ point shootout, "makers got destroyed". This is a secondhand tweet, not our measurement.
- Seth, #21: his NBA model is directional. He trusts the market more as tip-off approaches, avoids posting before injury reports, and skips games with many questionables.
- Unabated live, #12 [0:01:27]: TV is "15 to 30 seconds behind real time". [0:09:14] Some in-game alt markets "may exist outside of their algorithm". [0:09:55] Watch substitution patterns, lineups and game state.
- NHL bettor, #15 [0:04:15]: a goalie confirmation moves the line "within a couple minutes". [0:15:00] "The market will always move too much" on goalie uncertainty, and strong defensive teams can mask a backup [0:15:33].
- FanDuel, #14 [0:16:51]: Bet Protect+ reprices an injured player's legs as voided. [0:21:04] FanDuel says it does "not believe the fee will cover the cost".
- SIG trader, #23: when one parlay leg voids, the "fairer" rule would void the whole ticket because the correlation can't be repriced, but books instead drop the leg and regrade.

## Our synthesis: top implementable ideas for the Kalshi/Dabble pipeline
These are our inferences, not claims made by the speakers.

1. **Check combos for logically implied legs and correlation sign flips (RFQ quote audit).**
   - Source: #7 implied-leg test, #6 "pays more than independent while positively correlated", #8 re-requesting quotes at different times.
   - Why it matters: our tickets are Kalshi RFQ combos, and the BOWL20_ML ticket filled at only 36.4% of fair while BOWL20_SPREAD80 filled above fair. Quote quality varies by request and by time.
   - Next step: write a paper-only script that (a) flags any combo containing a leg logically implied by other legs, e.g. team totals that force a spread, or a spread that forces the ML; (b) computes the independent product of leg mids and flags same-game pairs where our empirical correlation is positive but the quoted combo price is better than the independent product; (c) logs repeated RFQ quotes for the same legs at different times to measure quote dispersion. Use dry-run RFQs only, with no orders.

2. **Check key-number mass in the margin distribution for CFB bowl alt spreads.**
   - Source: #2, where a sim without clock management produced about 7% exact-3 margins against about 14.5% in real games.
   - Why it matters: tonight's 20-leg bowl ticket leaned on +3.5/+7.5/+2.5/−6.5 cushions. If our CFB margin model under-weights 3 and 7 the way Pizzola's NFL sim did, the ~80% leg probabilities are miscalibrated.
   - Next step: using the local CFB results already collected in `research/cfb`, compute P(|margin| = 3), P(= 7) and P(= 10) for bowl and late-season games. Compare them with the distribution our alt-spread leg pricer uses, and with the empirical-kernel approach NFL already uses (`research/nfl_factors/PREREG_ALT_DIST.md`, method K). Paper only.

3. **Split props into volume and conversion, and regress shooting hard.**
   - Source: #1 persistence numbers: shot volume carries over about 90%, 3P% only 10%. Minutes are best projected as 0.75×L10 + 0.25×season. Blowouts cut starter minutes by about 3.
   - Why it matters: Dec 25 misses were concentrated in YES props and blowout minutes (Giannis pulled in Q3). A minutes-driven volume model targets exactly that.
   - Next step: build a walk-forward NBA points baseline as minutes × (2PA, 3PA, FTA per minute) × regressed percentages, with the blowout-minutes adjustment conditioned on the pregame spread. Compare its Brier score on alt rungs with the current prop model. The blowout-minutes adjustment exists but is disabled (`research/blowout/RESULTS.md`), so this is a re-test, not a new idea from scratch.

4. **Model the left spike from early exits and injuries separately from Protected status.**
   - Source: #3 left-side injury spike, and #14 FanDuel repricing injured legs as voids.
   - Why it matters: the Dec 25 post-mortem found that Protected only covers early exits. A spike at 0–low stats from early exits changes low-rung YES and high-rung NO probabilities differently.
   - Next step: fit a two-part distribution per stat, P(early exit) × low-stat mass plus the normal game distribution, and check calibration on low YES rungs and tail NO rungs. Also record how Kalshi settles a Protected leg when a player exits, and compare that with the book's void treatment.

5. **Use median vs mean for skewed stats when pricing alt rungs.**
   - Source: #2 RB mean about 87 vs median about 79.
   - Why it matters: this ties to the open EXT-001 question of whether treating the main line as the median changes alt-rung tails. NFL rushing yards were a weak bucket on Dec 25 (16/22).
   - Next step: for rushing yards, receiving yards and NHL shots, measure the mean-minus-median gap by player role. Price alt rungs from a skewed distribution (gamma or negative binomial) fitted to the median, and compare with the current method on held-out games.

6. **Same-game correlation features that books may miss.**
   - Source: #4 blocks as "not a foul" leading to minutes, #6 player-specific aDOT changing receptions/yards correlation, starter/backup RB injury uncertainty, #13 team-specific RB targets when trailing, #8 inverse QB-rush/win correlation.
   - Why it matters: `joint_dependence.py` says it is "factor overlap" and "not a calibrated correlation". Leg-pair correlations conditioned on player role are a concrete upgrade for combo pricing and cash-out valuation.
   - Next step: compute empirical residual correlations for candidate pairs (blocks↔minutes↔fouls, receptions↔yards by aDOT tercile, starter RB↔backup RB by injury status) from box scores. Compare them with the correlation implied by Kalshi combo quotes where both are observable.

7. **Treat combo quote timing and maker competition as a price input.**
   - Source: #6 makers "may be getting a minus EV price", #19 maker returns about 0.01% net of fees, #8 quote differences across time, #9 makers may decline to quote repeat customers.
   - Why it matters: realized combo cost vs fair varied a lot across our tickets. Knowing when quotes are cheapest helps with $5/slip placement.
   - Next step: from `data/real_kalshi_combos.jsonl` plus preflight logs, regress fill price / fair on time of day, leg count, same-game share and sport. Look for windows where combo quotes are closest to or better than fair.

8. **Live and cash-out: latency and stoppages.**
   - Source: #12 broadcast delay of 15–30 s and acting at stoppages, #6 not leaving resting orders at extreme prices, #13 live mispricing in blowouts and after fumbles, #15 goalie news repricing within minutes.
   - Why it matters: the automated cash-out system Blaine authorized depends on live RFQ bids. Stale or delayed inputs can trigger bad cash-outs.
   - Next step: in the paper cash-out monitor, log the age of the game-state feed against the RFQ bid timestamp. Test whether cash-out decisions made only at stoppages or timeouts differ in realized value from decisions made mid-play.

## Curated listening list (exact URLs verified through the YouTube provider)
**Circles Off** (https://www.youtube.com/@CirclesOffHQ)
- How to Actually Project a Player Prop: https://www.youtube.com/watch?v=nS5cKFCGvUU
- NFL Simulator vs 5,199 Real Games: https://www.youtube.com/watch?v=-_SPL-Lz2GM
- Golden Age of Same Game Parlays (Rishi): https://www.youtube.com/watch?v=bQvy0GqhKFw
- Stop Parlaying The Obvious Stats (Calvin, blocks/fouls SGP): https://www.youtube.com/watch?v=IxawuvlnYr8
- SGP Exploit Explained (Plus EV Analytics): https://www.youtube.com/watch?v=BnOh7lJmH1o
- Who's on the Other Side of Your Prediction Market Trade?: https://www.youtube.com/watch?v=PCfYzI9ZFHY
- Former Sportsbook Trader Explains How to Beat the Books: https://www.youtube.com/watch?v=Rnpc_jemm10
- FanDuel Bet Protect+ Explained By The Man Who Built It: https://www.youtube.com/watch?v=ausV9VnWlxQ
- How Sharp Bettors Turn a Projection Into a Price: https://www.youtube.com/watch?v=n6VGhUmMd0U
- Secrets To Becoming A Successful Sports Betting Trader (ex-Jump MM): https://www.youtube.com/watch?v=_XgQBjoATgc

**Unabated** (https://www.youtube.com/@Unabated)
- What REALLY Happens When You Ladder a Prop: https://www.youtube.com/watch?v=bDRqNgMUkc0
- I Owe SGPs an Apology: https://www.youtube.com/watch?v=RW9ZMqreIN4
- How to Start Market Making on Prediction Markets: https://www.youtube.com/watch?v=6oi3FiuCBqM
- The 3 Simple Rules of Live Betting: https://www.youtube.com/watch?v=aQxlQrQYWaw

**Bet The Process** (https://www.youtube.com/@BetTheProcess)
- with Judah Fortgang: https://www.youtube.com/watch?v=k1k3AqTZG44
- with Andrew Courtney: https://www.youtube.com/watch?v=ecB_k65nyqo

**Niche / smaller sharp channels**
- Inside Prediction Markets — RFQ Returns, Late Steam: https://www.youtube.com/watch?v=7_jE6AkvZrA
- Inside Prediction Markets — Novig's Market Making Firm (MAG): https://www.youtube.com/watch?v=n0nQxA3Dyjw
- Inside Prediction Markets — NBA Trading: From Top-Down to Modeling: https://www.youtube.com/watch?v=L8d_NlornNo
- Inside Prediction Markets — 15-Year SIG Trader: https://www.youtube.com/watch?v=BavoFR3HPRM
- Odds on Open — Ex-SIG Quant Andrew Courtney: https://www.youtube.com/watch?v=MXDozNbr7Js
- Odds on Open — Market Making From First Principles: https://www.youtube.com/watch?v=iqEFMb1aKNU
- Captain Jack Andrews — NFL Reverse Teasers (alt-total pricing): https://www.youtube.com/watch?v=5HCJphBe_mQ
- Captain Jack Andrews — How Do Sportsbooks Make Odds? A Bookie Tells All: https://www.youtube.com/watch?v=AAgHmQRaH7Q
- Business of Betting — Ep 26, Pinnacle's Director of Trading: https://www.youtube.com/watch?v=1Z1m5-Od45I
- Business of Betting — E311, Captain Jack Andrews: https://www.youtube.com/watch?v=-GqimZiwaI8
- Pinnacle — A guide to modelling in sports betting (Andrew Mack): https://www.youtube.com/watch?v=X-BXJx9lfHk
- Circles Off / Pinnacle — Understanding the Advanced Math Behind Sports Betting (Ep #181): https://www.youtube.com/watch?v=fhyFLME9IGw
- The Risk Takers Podcast — Spanky on How to Get GREAT Sports Betting Info (Spanky hosted Be Better Bettors, per the video description): https://www.youtube.com/watch?v=krGByrd20vY

Working transcripts are cached as text in `/workspace/podcast_alpha_work/` and are not committed.
