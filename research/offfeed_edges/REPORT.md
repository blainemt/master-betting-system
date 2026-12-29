# Off-feed edges — round 0 report (Nov 25 2026, ~2:20 AM PT). Paper only.
Blaine asked how to cash in on stuff the data feeds don't track (wind, scorekeepers) and on mistakes every book shares. Here's what's built, in plain words.

## 1. Wind (NFL + college football)
- **Built:** every ~5 min we pull the weather forecast for every outdoor game in the next 8 days (NWS + Open-Meteo) and save it with the time we got it, so we never cheat with hindsight. We also save Kalshi's totals prices (bid, ask and size) ourselves, from Kalshi's public data, without touching the recorder.
- **Paper bets:** in windy games (10+ mph), bet the under. We do it once about a day early (W1e, because early prices are best) and again 2–3.5 h before kickoff (W1a). We also run controls: calm games, and overs in windy games.
- **New wrinkle found with Firecrawl:** the Bills' new stadium (opened 2026) blocks about two-thirds of the wind. Its architect says wind inside is about 1/3 of the old stadium. So the old Buffalo wind history doesn't apply there. We track a "stadium-adjusted" version too (W1a2/W1e2). Thursday's KC@BUF: 13 mph outside is about 4–5 mph inside, so it probably isn't a real wind game.
- **History check with real forecasts (W1h), which removes the old hindsight problem:** we used weather forecasts saved at the time, not the wind measured at kickoff. Across 1,064 outdoor NFL games, 2021 through now:
  - Using the forecast from a few hours before kickoff, with 10+ mph wind, the under went **60.6%** in 2021–24 (165 games, +16.5% ROI at closing odds, q=0.02). It went 61.9% last season (42 games, +17.7%) and 61.9% this season (21 games, +18.6%). That passes the rule we set in advance: same direction in all three periods.
  - The 10–15 mph band carries it (62–65% in every period). 15+ mph is flat, probably because the line already drops a lot when the wind is obvious.
  - The forecast from a day earlier is weaker: 48% in 2024 (54 games), then 60% in 2025 and 59% in 2026. So **the edge mostly shows up once the forecast firms up a few hours out.** "Bet early" here means "bet as soon as the forecast is clear," not days ahead.
  - Calm games show nothing (≈50%), so the effect really is the wind.
  - Caveats: graded at sportsbook closing prices, not Kalshi. Sample sizes are small this season. It's still paper until 40 windy games are graded at real Kalshi prices.
- **Shadow model:** windy games shift Kalshi's totals ladder 2.3 points toward the under (`w1_wind_mph`, SHADOW in MODEL_INTEGRATION OF1).

## 2. Scorekeepers (NBA)
- **Built:** an index of how freely each arena credits assists, blocks and rebounds. It compares the same teams at that arena with their own games elsewhere, then shrinks noisy arenas toward zero.
- **Does it repeat from year to year?** Built on 2022-23 to 2024-25, it predicted 2025-26: assists r=0.46 (q=0.007), **blocks r=0.68** (q=0.00002), rebounds r=0.30 (q=0.05). Blocks are the strongest. Visitors get about +16–17% more blocks credited at UTA/HOU/PHI and about 18–20% fewer at BOS/MIL. For assists, UTA/DEN are generous and HOU/IND/BOS are stingy (±3–5%).
- **Paper test (started tonight):** we apply the arena shift to Kalshi's assist/block/rebound prices. We do it once the night they list (S1e, about 8–24 h out) and again 0.4–2 h before tip. Every price gets logged for an accuracy test, and picks are logged only if they beat the ask plus fee by 2¢. The first run logged 446 prices and 1 pick. Most shifts are worth only 1–3¢, and Kalshi's block spreads are wide, so this probably works as a limit-order (maker) edge, not buy-at-ask. We need 150+ graded legs before a verdict.

## 3. Mistakes every book shares (news lag)
- **What our old data says:** the recorder only captures prices about once an hour, so it can't time price moves well. After an injury-status change, most props hadn't moved by the next capture (books moved only 10–38% of NBA prop pairs). Kalshi was barely captured there.
- **Built:** our own 5-minute Kalshi poller plus a "bet before the move" paper signal (N1b). When a starter is ruled OUT and a teammate's Kalshi prop hasn't moved yet, we paper-buy it and check the price 30 minutes later. Verdict after 100 signals.
- **Collecting now (Firecrawl, guarded):** NBA referee assignments daily, NHL starting goalies hourly 7 AM–4 PM PT, and NFL practice reports Wednesday to Saturday. OFFFEED_CATALOG.md ranks 15 off-feed sources. Next up: NHL scorekeeper bias for shots/hits/blocks, goalie confirmations, refs to free throws to points props, and NFL inactives.

## When Kalshi lists lines (Blaine: "kalshi lists the night before")
From Kalshi's own listing times (results/listing_times.json):
- NBA player props: about 19–21 h before tip, mostly 9 PM–1 AM PT the night before.
- NBA totals: about 27 h before.
- NBA moneylines: about 4 days before.
- NFL totals: about 7 days before (Sunday 3–6 PM PT for the next week).
- NFL moneylines: about 12 days before.
- NHL totals: about 3 days before.
- College football totals: about 6 days before.
The new early checks (S1e, W1e) fire right after props list. For wind, the edge needs a firm forecast, so the late check stays the main one.

## Codex lane, credits, commits
- New Codex lane `offfeed_edges` (MISSION.md). It added itself to LANES and round 1 is already running.
- Firecrawl: 82 credits used. Live balance is 68,913, well above the 15,000 floor. No hidden AI instructions found.
- Commits (local only): 9830fdd7, 38fcebfa, 9ae338a2, 41daee4e, 1737372b, 52f2ec14, 007bd767, plus this report.
