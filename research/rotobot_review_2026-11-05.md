# RotoBot (@rotobot_ai) review, 2026-11-05

Asked by Blaine on Nov 4, 2026: "these guys have multiple posts where they've simmed games and gotten all their predictions right on game lines and player props. Are they doing something we're missing?"

Sources: X public reads (profile, about 120 of their own posts Oct 14 to Nov 4, 2026, every "Across all N sims" summary reply, the brag/quote posts, and replies to them), rotobot.ai homepage, and ESPN public scoreboard and box-score APIs for results. Raw pulls are in /workspace/rotobot/ (not committed).

## What they are
- RotoBot App (@rotobot_ai). 132k followers, joined June 2024, bio "Home of the original sims." Link: rotobot.ai/get.
- It's a paid fantasy and betting research app (web, iOS, Android) with an AI chat agent, props, a 2-5 leg parlay generator, line value, fantasy league sync and a free NFL stat explorer. Covers NFL, NBA, WNBA, MLB, NHL, UFC, NCAAB and F1.
- They run subscriptions (annual plan; "RotoBot Pro" was announced Nov 4, https://x.com/rotobot_ai/status/2118149958083768567, and existing subscribers get upgraded, https://x.com/rotobot_ai/status/2118184654373105851). They had a "first subscriber-only simulation" on Oct 25 (https://x.com/rotobot_ai/status/2114457074981556292), and promoters push free-trial codes (GBREAK, JITS, CHX, "4th").
- So the X sims are marketing for the app.

## How the sims work (what they say)
- Format: "We simulated X @ Y N times. Every possession / snap / pitch is built from real play-by-play. Here's the most typical game." That comes with a video of ONE simulated game, then a thread.
- NBA: possession-level. "Where each player shoots from, how often he makes it, who he passes to, and who's guarding him." They use Synergy-style play-type efficiency (PnR ball handler, iso, roll man, cut, spot-up, transition PPP and defensive ranks), turnover rates, rim/3P defense, and matchup "who gets hunted" defender data. Rotations "come from their openers" (the first game of the season).
- NFL: snap-level. "Coverages, pressure, routes, run schemes, 4th-down habits and the clock." They use the coverage each defense plays and how each player does against it, plus head-to-head history for a rematch.
- MLB: pitch-level. The pitcher's own mix for that count, his locations, and each hitter's results against them.
- Sim count changes for no clear reason: 2,000, 5,000, 10,000, 15,000, 50,000 and 150,000.
- Each thread ends with an "Across all N sims" post giving win %, cover %, over/under % and 1-4 "leans" with a %. Leans are filtered so the sim and the real games agree, e.g. "over in 4 of 6 this season." Sometimes they post "No player leans: every prop the sims like misses this season's real games." They also compare against the books' and ESPN's implied % and the public money %.
- Their own fine print: "one game isn't a prediction. The percentages are the signal." (https://x.com/rotobot_ai/status/2112686189081923629)
- Their props also include DVP (defense vs position) (https://x.com/rotobot_ai/status/2115885067763318812).
- Not an LLM sim. The "AI" is the chat app; the sims are classic Monte Carlo event sims built on play-by-play.

## Where the "all correct" claim comes from
- The viral part is the ONE "most typical game" video. When that one game's score or box looks like the real game, they quote-post it with "Bruh" plus the final score:
  - OKC @ SAS, Oct 20: sim 116-106, real 116-104. 5.8M views on the sim and 1.3M on the brag. https://x.com/rotobot_ai/status/2112686161772581115, https://x.com/rotobot_ai/status/2112765907768320468
  - PHI @ IND, Oct 28: https://x.com/rotobot_ai/status/2115630645766750293
  - CAR @ GB, Oct 29: https://x.com/rotobot_ai/status/2116009001561595943
  - MIN @ DET, Nov 1 ("Hmm" at halftime, then "Bruh"): https://x.com/rotobot_ai/status/2116956114084393256, https://x.com/rotobot_ai/status/2117001311283495146
  - LAL @ GSW, Oct 30: "Halftime check" (https://x.com/rotobot_ai/status/2116373595630756151). The Lakers then lost 112-95 against a sim that had the Lakers 55.9% to win. There was no follow-up post.
- That's about 6 brag posts across about 37 sims from Oct 14 to Nov 4. The misses got no follow-up post, which is classic survivorship and cherry-picking.
- The picks themselves ARE posted pregame with timestamps (the summary replies are timestamped hours before tip). So the summaries can be audited, which I did below.
- One deleted root: the 5,000-sim PHI @ IND post (summary reply 2115467906708299868 survives; root 2115467889125830775 is gone). It was replaced 3 hours later by a 15,000-sim "Without Haliburton" version, which got the brag post. That could be a legit injury re-run, but only the new version gets promoted. A duplicate WS Game 4 root (2115198418582639080) is also gone.
- Replies are mostly hype, plus some pushback: "Coker and McMillan stat lines were WAY off," "All this just to be completely wrong lol" (CAR @ GB thread), and "missed the score by 2" (from a promo account). One reviewer said: "Pattern across: 55-60% favorites, 60% one-score games... SEA model mixed."

## Audit of the pregame "Across all N sims" picks vs actual results
I scored the side each summary favored (>50%) against the line it quoted. Results come from the ESPN APIs. Exact 50% coin flips are excluded. Lines are RotoBot's own quoted numbers; I could not independently check the closing lines.

| Market | NBA (21 games, Oct 20 to Nov 4) | NFL (16 games, Oct 15 to Nov 2) | Total |
|---|---|---|---|
| Moneyline (their favorite) | 11-10 | 10-6 | 21-16 (57%) |
| Spread | 8-11 | 5-9 | 13-20 (39%) |
| Total | 12-9 | 5-7 | 17-16 (52%) |
| NBA player-prop "leans" (stated 55-87%, mean about 69%) | 25-17 (60%) | not graded | |

- Their NBA moneyline favorites had an average stated win % of about 61%, so the expected record was about 12.9-8.1. They went 11-10.
- Where they disagreed with the books on the side: right on OKC 58 vs 51 and DET 57 vs 48. Wrong on CLE 66 vs PHI 57, NYK 58 vs 53, LAL 60 vs 55, DET 62 vs 54, OKC @ DAL (OKC lost by 24), and HOU 67.5 (lost).
- NBA props by stated %: 80%+ leans went 4-1 (Wemby U26.5 pts, Towns U3.5 ast twice, D. Robinson U2.5 ast hit; Wemby U3.5 ast missed). 75-79% leans went 3-3 (Kessler U11.5 pts scored 26; Drummond O6.5 reb had 2).
- Low-line assist unders went 5-1 (Towns U3.5 ×2, Cam Johnson U2.5, Robinson U2.5, Wemby U3.5 ast once each; Wemby's 2nd U3.5 missed). That's a small sample, but it lines up with our own "assists Less" finding.
- MLB World Series: G3 Milwaukee 54.7% won 10-1 (over 7 hit). G4 Milwaukee 51.2% lost 4-3, and the total of 7 pushed. G5 summary not found, so not graded.
- NHL: they claim "Player 18-14 +9.66u, Team 24-14 +7.09u, swept 7-0" (https://x.com/rotobot_ai/status/2117679943597560278). That's self-reported in-app and I couldn't verify it.
- Verdict: the "all correct" claim does not hold up. The published percentages are honest-looking 50-77% numbers with roughly market-level accuracy. ATS was bad (39%). Props ran about 60% against a stated ~69%, so they're overconfident by about 9pp. The viral posts are one sampled game out of 5k-150k, picked after the fact when it happened to land close.

## What they do that we might lack, and whether it's worth testing
1. **Play-type and defender matchup features** (NBA: Synergy PnR/iso/roll/cut/spot-up PPP, offense and defense ranks, "who gets hunted," defender FG% deltas; NFL: coverage-shell rates vs each receiver's per-coverage efficiency; MLB: pitch mix by count vs hitter per pitch type). WORTH TESTING as features in the per-minute rate models (they shift a player's rate given the opponent). Test it out of time, because it probably moves means by only a few %. That matters for alt lines near the median, much less for 97%+ deep alts.
2. **Agreement filter (sim + real-game hit rate)**: only post a lean when the sim % AND the player's season / last-N hit rate on that exact line agree, else "no lean." That's cheap to test as a certification gate on our 85%+ legs. Does requiring L10/season hit rate ≥ X on the line raise calibrated hit rate or just cut volume? Their own 60% results suggest it alone isn't enough.
3. **Market / public-money comparison inside the post** (sim % vs book no-vig % vs public money %). We already keep market prices separate (blueprint layer 1). The idea worth stealing is a flag when sim and market disagree by more than X pp while public money is on the other side. Track that segment's out-of-sample record. Their disagreements went about 2-6, so it's a test, not an adopt.
4. **Rotation from the latest real game (openers)** plus injury re-runs (re-sim when a star is ruled out). We already prioritize minutes. Their approach of reading the most recent game's rotation early in the season is crude but timely. Make sure our minutes model re-runs automatically on late scratches.

Not worth copying:
- Sim count isn't the edge. 150k sims of a miscalibrated model are still miscalibrated, and they went 25-17 on props. Our blueprint's 100k-for-97%-legs rule is about Monte Carlo error, which is the right reason.
- The "most typical game" video is a marketing device, not a prediction.

## Bottom line for Blaine
RotoBot is a well-built, possession-level sim with rich play-type and matchup inputs. The "got everything right" posts come from showcasing one sampled game after it happens to match, while the misses go unmentioned. Their actual timestamped pregame picks went about 57% on favorites' moneylines, 39% ATS, 52% on totals and 60% on props (vs ~69% claimed). We should borrow the matchup and play-type features and the agreement-filter idea for testing, not their confidence.
