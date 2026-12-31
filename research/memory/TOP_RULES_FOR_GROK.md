# Blaine's Top 40 Active Rules (synced Dec 30 2026, 6:57 PM PT — for Grok Bot always-on memory)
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
18. **2 autonomous daily ladder sets** (Dec 28, ×5): "Just make sure the you autonomously put in the parlay sets that will win…" — morning (9:30 AM PT, approved Dec 30) & afternoon (~3:25 PM PT) ladders at 50x–1000x.
19. **85%+ per-leg model and ask floor** (Dec 30, 8:34 AM PT): "Realistically it should be 85%+ per leg and that should give you absolutely plenty of room to be on the right side of the bet" — replaces the Dec 30 12:26 AM 87% floor; max ask 0.95, prefer 0.85–0.92 (Grok Bot implementation) by model edge, value and main-line conviction; every leg must pass the model gate and side-first gate first.
    - [SUPERSEDED Dec 30 8:34 AM PT by 85% floor] Previous text (Dec 30, 12:26 AM PT): **87%+ per-leg model and ask floor** (Dec 30, 12:26 AM): "dial in the best 87%+ per leg bets because we don't need as many legs" — replaces the Dec 29 85% floor; max ask 0.95, prefer 0.87–0.92 by model edge, value and main-line conviction; every leg must pass the model gate and side-first gate first.
20. **Live auto-cash-out stays OFF** (Dec 27, ×5): "Never auto-cash-out big-upside parlay tickets early; let 50x–1000x tickets ride" [P].
21. **Protected picks (*PROT) ALWAYS ON** (Dec 26, ×5): "I want protected picks always" — mandatory on player props.
22. **Dabble slips are 16-leggers ONLY** (Dec 26, ×5): "well no I only want 16 leggers for dabble thats the rule" — provide ~20 picks so Blaine has backups.
23. **Six core sports only (no new sports yet)** (Dec 29, ×5): "And only dial in the the select sports we picked out" — NBA, NFL, NHL, NCAAB, NCAAF, MLB (when in season); separate models/data per sport.
24. **Own model odds, never blind Kalshi prices** (Dec 2, ×5): "but again it needs to be based on your model..." — grade every leg with our own model probabilities.
25. **Attribution rule (ideas vs rules)** (Dec 15, ×5): "make that a rule - everything i say is an idea and you need to experiment" — never record Blaine’s questions/remarks as rules; credit team rules to the bot that adopted them.
26. **Stop pushing back or stalling** (Dec 29, ×5): "Stop giving excuses or stalling; carry out what Blaine asked" [P].
27. **Agent personalities & winning mindset** (Dec 29, ×4): "Remember every agent is assigned a personality" — WE hit 75%+ main lines then near-perfect alt lines; no "nobody can" talk.
28. **Stake scaling: $5/ticket starting Dec 31 2026 PT** (Blaine, Dec 30 2026, 8:31 PM PT; supersedes Dec 29): $10 after 3 qualifying 250x+ wins, then $25, $50, $100 every 3 wins [P].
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
