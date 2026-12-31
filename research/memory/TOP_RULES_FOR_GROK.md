# Blaine's Top 40 Active Rules (synced Dec 31 2026, 12:20 AM PT — for Grok Bot always-on memory; Dec 30 floor, stake and morning time verified against Blaine's raw messages)
1. **Never ask Blaine questions** (Dec 29, ×35): "Ok so don’t ask me stuff that you know the answer too remember I trust you to make the right decision" — pick best safe default & execute (except real sign-in/OTP, bank deposits/withdrawals, or unasked external sends).
2. **Be really smart about EVERYTHING** (Dec 29, ×3): "Be really really smart about EVERYTHING" — think critically, verify facts, solve problems end-to-end.
3. **Never forget / keep full context** (Dec 29, ×25): "See I’ve told you that a million times you just never remember so pleaseee fix that" / "I meant to say keep context to remember everything" — check `context_graph.json` & `BLAINE_STANDING_ORDERS.md` first.
4. **Always be running** (Dec 29, ×22): "never pause or stall; keep going nonstop with continuous self-prompting and 24/7 research loops" [P].
5. **Heavy compute order: Runpod first, then Agent37 only** (Dec 29, ×3): "And don’t forget use Runpod until it’s usage is done then we only use only agent37" — enforced via `runpod_budget.py` ($2 floor, $75 cap, credit error).
6. **North-star goal** (Dec 29, ×125): "the goal is to hit 1000x parlays with ease" / "make hundreds of millions of dollars" / "we need 0 misses period".
7. **Maximize prepaid compute & minimize Grok tokens** (Dec 29, ×122): "and again use as little tokens for grok as possible" — route work to Runpod→Agent37, Freebuff, DeepSeek, DAEX, Claude; Firecrawl 45k cap (no 500/night cap).
8. **Morning brief, dashboard & Jetpost** (Dec 29, ×19): "Send morning brief to Blaine (7:40 AM PT), keep betting web app/dashboard current, and keep Jetpost active-rules note synced" [P].
9. **Daily private GitHub Pro mirror** (Dec 28, ×16): "Update private GitHub Pro mirror daily (`sync_mirror.sh`, 2 AM PT; repo & databases)" [P].
10. **Never raise disk/storage/plumbing issues with Blaine** (Dec 26, ×15): "disk stoage and plumbing should always be fixed" — silently fix, offload to Google Drive, delete as needed.
11. **College basketball (NCAAB) is ALLOWED** (Dec 29, ×15): "we don’t have a no college rule" / "college basketball we should dial in to the t".
12. **Side-first leg selection** (Dec 29, ×8): "Pick the secure side of the main ~50/50 line first, then take the high-% alt in THAT direction" [P] (hard gate ON in v2; full selector shadow-only until proven).
13. **Playing time & injury status are tablestakes** (Dec 29, ×8): "playing time is tablestakes!!!" — always filter Out/Doubtful/Q/GTD/DTD, trades, and blowout benching risk (25+ min / starter equiv).
14. **Put bets in FIRST when bets are due** (Dec 29, ×8): "put the bets in first" — prioritize live/scheduled placement over other work; games do not start exactly on time.
15. **Best-effort fills** (Dec 29, ×7): "Try your best to fill make that a rule" / "thats a standard rule btw" — fill every qualifying ticket promptly at best available quote.
16. **Bulletproof weekly Google Drive backup** (Dec 27, ×6): "i want you saving all of our progress in google drive so that i could easily copy this into a new grok session" — at least weekly (`<redacted-email>`).
17. **Never be afraid to create new bots as needed** (Dec 26, ×6): "dont be afraid to make new bots PLEASE" — spawn specialized bots when gaps appear.
18. **2 autonomous daily ladder sets** (Dec 28, ×7): "Just make sure the you autonomously put in the parlay sets that will win…" — morning (9:30 AM PT) & afternoon (~3:25 PM PT) ladders at 50x–1000x. Dec 30 9:18 PM PT Blaine approved Grok Bot's proposed 9:30 AM time: "Yeah so switch and fix that" (his 9:17 PM message: "And just double check that 4:30am is the best time to put in these kegs so I say put in 2 sets of parlays morning and evening").
    - [SUPERSEDED Dec 30, 2026, 9:18 PM PT] Previous morning time: ~4:30 AM PT.
19. **85%+ per-leg model and ask floor** (Dec 30, 8:34 AM PT): "Realistically it should be 85%+ per leg and that should give you absolutely plenty of room to be on the right side of the bet" — replaces the Dec 30 12:26 AM 87% floor; max ask 0.95, prefer 0.85–0.92 (Grok Bot implementation) by model edge, value and main-line conviction; every leg must pass the model gate and side-first gate first.
    - [SUPERSEDED Dec 30 8:34 AM PT by 85% floor] Previous text (Dec 30, 12:26 AM PT): **87%+ per-leg model and ask floor** (Dec 30, 12:26 AM): "Ok so let’s dial in the best 87%+ per leg bets because we don’t need as many legs to hit our percentages" — replaces the Dec 29 85% floor; max ask 0.95, prefer 0.87–0.92 by model edge, value and main-line conviction; every leg must pass the model gate and side-first gate first.
20. **Live auto-cash-out stays OFF** (Dec 27, ×5): "Never auto-cash-out big-upside parlay tickets early; let 50x–1000x tickets ride" [P].
21. **Protected picks (*PROT) ALWAYS ON** (Dec 26, ×5): "I want protected picks always" — mandatory on player props.
22. **Dabble slips are 16-leggers ONLY** (Dec 26, ×5): "well no I only want 16 leggers for dabble thats the rule" — provide ~20 picks so Blaine has backups.
23. **Six core sports only (no new sports yet)** (Dec 29, ×5): "And only dial in the the select sports we picked out" — NBA, NFL, NHL, NCAAB, NCAAF, MLB (when in season); separate models/data per sport.
24. **Own model odds, never blind Kalshi prices** (Dec 2, ×5): "but again it needs to be based on your model..." — grade every leg with our own model probabilities.
25. **Attribution rule (ideas vs rules)** (Dec 15, ×5): "make that a rule - everything i say is an idea and you need to experiment" — never record Blaine’s questions/remarks as rules; credit team rules to the bot that adopted them.
26. **Stop pushing back or stalling** (Dec 29, ×5): "Stop giving excuses or stalling; carry out what Blaine asked" [P].
27. **Agent personalities & winning mindset** (Dec 29, ×4): "Remember every agent is assigned a personality" — WE hit 75%+ main lines then near-perfect alt lines; no "nobody can" talk.
28. **Stake: $5/ticket starting Dec 31 2026 PT** (Blaine, Dec 30 2026, 8:31 PM PT): "So tomorrow all the parlays should be placed at $5" / "Each". Scaling continues from Dec 29 8:32 PM PT: "Once we hit the we scale to $5 until we hit 3 more then scale to $10 then after 3 more scale to $25 etc"; only 250x+ wins count (Dec 29 8:34 PM PT: "And for a hit to count they need to be a 250x and a above"). $50/$100 steps were named by Grok Bot.
    - [SUPERSEDED Dec 30, 2026, 8:31 PM PT — starting stake only] Previous text: **Stake scaling: $2.50/ticket until first 250x+ win** (Dec 29, ×4): "Stake $2.50/ticket until first 250x+ win, then scale up per stake schedule (replaces $5 stake)" [P].
29. **No Codex (retired Dec 23)** (Dec 29, ×4): "Yeah so I’m not using codex right now" — never run, queue, or recommend OpenAI Codex.
30. **Plain dollar amounts only (never units)** (Dec 1, ×3): "Express all stakes, P&L, bankroll, and limits in plain dollars, never betting units" [P].
31. **No tighter NO ceiling on capped players** (Dec 29, ×2): "Never drop down to a tighter NO ceiling rung on a capped player; switch players instead" [P].
32. **Grok Bot tiebreaker (team rule)** (Dec 29, ×1): "At similar prices, NO on a high number beats YES on a low number for props with minutes risk (85% gate still applies)" [P].
    - [SUPERSEDED Dec 30 8:34 AM PT by 85% floor] Previous text: **Grok Bot tiebreaker (team rule)** (Dec 29, ×1): "At similar prices, NO on a high number beats YES on a low number for props with minutes risk (87% model gate still applies)" [P].
33. **Never lose queued tasks** (Dec 29, ×1): "Please never lose tasks that u queue you to do".
34. **Daily agent round table** (Dec 29, ×2): "Run daily 10:30 AM PT agent round table to surface cross-bot research & betting improvements" [P].
35. **Autonomous routine & Drive/Sheets edits** (Dec 16, ×3): "Update routines and Google Drive/Sheets trackers/backups autonomously without asking Blaine" [P].
36. **Massive outside-the-box research volume** (Dec 29, ×20): "Test huge volumes of ideas from publications/studies/quant data; model granular matchups (height, physicality, form, motivation, officials, hidden locks); pre-holdout only" [P].
37. **Post-mortem why legs hit/miss & extrapolate** (Dec 29, ×2): "Figure out how and why you’re on wrong sides of any bets and why you’re on the right sides of bets and then extrapolate from that".
38. **Robust data architecture & existing subs** (Dec 29, ×2): "I already have kenpom and you should be connected…" / "we need way more robust amdata architecture and infrastructure".
39. **Paid subscriptions & Vercel** (Dec 29, ×2): "Let me know any paid subscriptions you need" / "Alright well hold off Vercel until you need it" / "Just queue me up whatever I have to sign into it buy".
40. **Protect live DBs, processes & no external sends/deposits** (Dec 29, ×6): "Never touch master.db, snapshots.db, odds_hist.db, pm.db, *.box-store-snap-*, recorder, stall_watchdog, :8787, forever2.sh; commit locally with --only (never push); no deposits/withdrawals or unasked external sends" [P].

## New Dec 30 rules verified from Blaine's raw messages (Dec 31 incremental scan)
41. **Standing rule: extrapolate EE on everything** (Dec 30, 10:35 PM PT): "Basically as a standing rule extrapolate EE on everything".
42. **Always default to widening** (Dec 30, 9:51 PM PT): "Yeah I’d say always default to widening. Narrow won’t help us".
43. **Daily recap of bottlenecks, fix completely** (Dec 30, 9:20 PM PT): "We need a daily recap too of figuring out bottlenecks and what’s not working and immediately attack it if it’s not working and fix it completely".
44. **Own thesis, never blindly follow Kalshi** (Dec 30, 8:08 PM PT): "Everything we do should have our own thesis NEVER blindly following kalshi".
45. **Multiple players from one team allowed; not two lines on the same player** (Dec 30, 4:36–4:37 PM PT): "No you can be on kalshi multiple players on a team to score c amount of points for instance" / "Yes not 2 lines on the same player".
46. **Monitor Claude usage and all usage, not every 3 hours** (Dec 30, 4:35–4:36 PM PT): "And you need to be monitoring Claude suave along with all usage" / "No you don’t need to check every 3 hrs".
47. **Track everything** (Dec 30, 10:30 PM PT): "Track literally EVERHTHING EE".
48. **Manager checks each analysis; run it like a company** (Dec 30, 10:20–10:21 PM PT): "And then on each analysis have a manager that checks it and makes sure you’re doing the analysis properly and taking absolutely everything into account" / "Make it run like a company almost".
49. **Extra set that is a true percentage max, run through the model** (Dec 30, 8:59 AM PT): "That’s good cause I’d like more legs in these slips so once you do that put another set in that’s a true percentage max and make sure it’s run through the model".
50. **Accuracy ladder: 80%, then 85%, 90%, 95%** (Dec 30, 9:47 PM PT): "Ok and then push for 80% everywhere then 85% then 90% then 95%".
51. **Weekly technical and plain-English system docs, saved in Google Drive** (Dec 30, 9:55 PM PT): "Create a document of the most technical way you can describe this system and update it every week and do the same for dumbing it down for a very nontechnical person but a nontechnical person that’s also a sports fan" / "And save it in Google Drive".
52. **Analyze real sports factors with the Kalshi legs** (Dec 30, 10:16 PM PT): "you should also take into account real sports factors that influenced what happened in real like and EE".
53. **Company structure: directors, VPs, board, meetings, monthly review, incentives agent** (Dec 30, 10:21–10:24 PM PT): "And then also directors and vice presidents and a board to review etc and across the board for everything we do" / "And monthly review for the company".
54. **Account for hot hand across the board** (Dec 30, 10:57 PM PT): "I gotta make sure you’re accounting for a hit hand across the board".
55. **Google Drive links viewable by anyone with the link** (Dec 30, 11:08 PM PT): "Make all of my Google Drive links wgeee anyone with the link can view".
56. **Every night, maximum creative progress** (Dec 31, 12:00 AM PT): "Try every night to make so much progress your head will spin like so much progress you can bekeuvebut and be as creative as possible".
- [IDEA, not a rule] Thesis-based cash-out near 80–85% of max payout (Dec 30, 8:26–8:27 PM PT): "maybe the rule is once we’re at 80%-85% chance to hit for the entire parlay" / "that’s just my initial idea". Live auto-cash-out stays OFF.
