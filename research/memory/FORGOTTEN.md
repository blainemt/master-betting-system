# Forgotten & Unenforced Blaine Rules / Repeated Requests

> Enforcement update: see research/ops/FORGOTTEN_ENFORCEMENT.md for the status after this scan.

Generated: Dec 30, 2026, 12:02 AM PT from full-history scan (3,310 betting-project Blaine messages across 18 chats, Oct 20-Dec 29, 2026).
Ranked by full-history repeat count. Includes every item said 2+ times or marked `[RULE][ACTIVE]` that is missing from `CURRENT ACTIVE RULES` or not yet fully enforced.

1. **[RULE] (x122 across 23 dates: Oct 20, Oct 21, Nov 5, Nov 10, Nov 24, Nov 25, Nov 28, Nov 29, Nov 30, Dec 1 (+13 more)) -- Use Freebuff, Firecrawl (no 500/night cap; 45k cap for quant/data), Runpod, DAEX, prepaid lanes to save Grok Bot credits**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** research/freebuff_runs/opencode_cron.py; Freebuff; Runpod GPU Lead; DAEX Cloud Lead (Firecrawl 45k cap wiring unverified)
   - **Latest verbatim (Dec 29, 2026, 11:23 PM PST, Grok Bot):** "And don’t forget use Runpod until it’s usage is done then we only use only agent37"

2. **[RULE] (x35 across 19 dates: Oct 21, Oct 30, Oct 31, Nov 2, Nov 22, Nov 24, Nov 25, Nov 26, Nov 30, Dec 1 (+9 more)) -- Never ask Blaine questions, choice menus, or permission prompts; pick the best safe default and execute autonomously**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** BLAINE_STANDING_ORDERS.md Hard Rule #1; 10/51 betting bot profile.json files (41/51 missing in profile.json); Grok Bot durable memory
   - **Latest verbatim (Dec 29, 2026, 10:28 PM PST, Grok Bot):** "Ok so don’t ask me stuff that you know the answer too remember I trust you to make the right decision"

3. **[RULE] (x22 across 12 dates: Oct 21, Oct 28, Oct 29, Nov 4, Nov 16, Nov 17, Nov 28, Dec 8, Dec 15, Dec 16 (+2 more)) -- Keep going nonstop / continuous self-prompting / never pause or stall**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** research/freebuff_runs/opencode_cron.py; daex_247_daemon.py; model_continuous/supervisor.sh (Grok Bot app routines unverified from box)
   - **Latest verbatim (Dec 27, 2026, 11:46 PM PST, Grok Bot):** "Can you make the clone of me run and prompt you 24/7?"

4. **[IDEA] (x20 across 10 dates: Oct 20, Nov 9, Nov 22, Nov 24, Nov 28, Nov 29, Nov 30, Dec 2, Dec 8, Dec 16) -- Generate massive volume of ideas (1000 ideas), scrape publications/studies/quant equations, data is the key**
   - **Gap:** Not in CURRENT ACTIVE RULES
   - **Enforced by:** Ideas, Edge Scout, Web Research Scout, Model Researcher, Freebuff queue
   - **Latest verbatim (Dec 16, 2026, 8:59 PM PST, Grok Bot):** "Also testing different machine learning methods and equations etc"

5. **[RULE] (x19 across 4 dates: Oct 29, Dec 26, Dec 27, Dec 29) -- Morning brief to Blaine + keep betting dashboard/web app & Jetpost notes current**
   - **Gap:** Not in CURRENT ACTIVE RULES
   - **Enforced by:** PARTLY LIVE: Jetpost note synced by Memory Keeper; dashboard on branch cursor/betting-dashboard-98f8; morning brief unverified from box
   - **Latest verbatim (Dec 29, 2026, 10:05 PM PST, Grok Bot):** "Yeah but I need you always double check that you have the memory and context so maybe we need a paid service but we have jetpost"

6. **[RULE] (x16 across 8 dates: Oct 20, Oct 21, Nov 23, Nov 25, Nov 30, Dec 16, Dec 28, Dec 29) -- Daily GitHub mirror of repo/databases (Blaine upgraded to GitHub Pro Dec 28)**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** SCHEDULED, NOT YET RUN: crontab 0 2 * * * sync_mirror.sh exists, but /home/box/master-betting-mirror/sync.log does not exist yet
   - **Latest verbatim (Dec 29, 2026, 8:46 AM PST, Grok Bot):** "Just update the GitHub make everything there and current stop asking me questions do what you think is best I’ve told you this 100 times"

7. **[RULE] (x15 across 8 dates: Nov 3, Nov 22, Nov 30, Dec 2, Dec 16, Dec 21, Dec 25, Dec 29) -- College basketball (NCAAB) is ALLOWED -- no college ban; catch college basketball up to other sports**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** PARTLY LIVE: preplacement_gate.py allows NCAAB, but Live Parlay Sniper profile.json still says 'excluding NCAAB on Kalshi'
   - **Latest verbatim (Dec 29, 2026, 10:31 PM PST, Grok Bot):** "Yeah so I’m not using codex right now and college basketball we should dial in to the t"

8. **[RULE] (x15 across 8 dates: Nov 4, Nov 5, Nov 9, Nov 16, Dec 2, Dec 8, Dec 15, Dec 26) -- NEVER raise disk space, storage, or plumbing issues with Blaine -- silently fix, offload to Google Drive, and delete what's needed**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** Backup bot (offload_20261229T2022); BLAINE_STANDING_ORDERS.md Rule 22 (violated Dec 26 by DAEX Cloud Lead & Runpod GPU Lead)
   - **Latest verbatim (Dec 26, 2026, 9:58 PM PST, Runpod GPU Lead):** "$delete whateve you need to cmon you know this and backup up everything"

9. **[IDEA] (x12 across 9 dates: Oct 21, Nov 22, Nov 23, Dec 8, Dec 10, Dec 17, Dec 22, Dec 23, Dec 27) -- Model granular matchup factors: height, physicality, recent form, motivation, officials, hidden locks**
   - **Gap:** Not in CURRENT ACTIVE RULES
   - **Enforced by:** Matchup Engineer, Officials & Context, Model Researcher
   - **Latest verbatim (Dec 27, 2026, 10:47 PM PST, Grok Bot):** "and then track how accurate it is and then improve - like you should be able to accurately predict that a player who plays for 11 minutes actually plays for 11 minutes type of thing. I want you to get incredibly granu..."

10. **[RULE] (x8 across 3 dates: Dec 23, Dec 25, Dec 29) -- SIDE-FIRST leg selection: pick the secure side of the main ~50/50 line first, then take the high-% alt in that direction**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** NOT LIVE (shadow only, OFF: research/creative/side_first_selector.py default SIDE_FIRST_ALT=0; study b945bafcb found no gain yet)
   - **Latest verbatim (Dec 29, 2026, 10:08 PM PST, Grok Bot):** "At least bet the alt lines pretty much perfectly"

11. **[RULE] (x8 across 5 dates: Dec 1, Dec 16, Dec 26, Dec 28, Dec 29) -- Put bets in FIRST before other work when bets are due; games don't start exactly on time**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** Unverified from the box (process rule for Grok Bot & Bet Placer)
   - **Latest verbatim (Dec 29, 2026, 7:44 PM PST, Grok Bot):** "but place the bets first"

12. **[RULE] (x7 across 5 dates: Dec 16, Dec 23, Dec 25, Dec 28, Dec 29) -- Best-effort fills: always fill every ticket promptly at the best available quote ('thats a standard rule btw')**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** PARTLY LIVE: fast_parlay_placer.py v2 has min_fill_fair=0, but scripts/place_combo.py still has ABSOLUTE_MIN_FILL_FAIR=0.60
   - **Latest verbatim (Dec 29, 2026, 7:49 PM PST, Grok Bot):** "thats a standard rule btw"

13. **[RULE] (x6 across 5 dates: Nov 30, Dec 2, Dec 8, Dec 26, Dec 27) -- Bulletproof Google Drive backup able to restore the entire system, saved at least weekly**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** PARTLY LIVE: Drive offloads run (latest offload_20261229T2022), but full-system restore is UNVERIFIED
   - **Latest verbatim (Dec 27, 2026, 10:53 PM PST, Grok Bot):** "i want you saving all of our progress in google drive so that i could easily copy this into a new grok session and have it running like normal in case something happens like a bulletproof backup"

14. **[RULE] (x5 across 3 dates: Dec 8, Dec 27, Dec 28) -- 2 autonomous daily ladder sets (morning ~4:30 AM PT, afternoon ~3:25 PM PT) at 50x/100x/250x/500x/1000x**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** UNVERIFIED automation: Dec 29 sets placed (D29_OPEN_*, D29_PM_*), but no crontab/opencode_cron ladder job on box
   - **Latest verbatim (Dec 28, 2026, 10:32 PM PST, Grok Bot):** "Just make sure the you autonomously put in the parlay sets that will win…"

15. **[REMARK] (x5 across 3 dates: Nov 29, Dec 16, Dec 29) -- Stop pushing back, stalling, or giving excuses; execute what Blaine asked**
   - **Gap:** Not in CURRENT ACTIVE RULES
   - **Enforced by:** BLAINE_STANDING_ORDERS.md Hard Rule #1
   - **Latest verbatim (Dec 29, 2026, 10:29 PM PST, Grok Bot):** "See I’ve told you that a million times you just never remember so pleaseee fix that"

16. **[RULE] (x4 across 3 dates: Oct 30, Dec 8, Dec 26) -- Dabble slips are 16-leggers ONLY ('thats the rule'); provide ~20 picks since some go off the board**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** Dabble Picks / Dabble Board Checker (16-leg rule; 20-pick buffer from Oct 30 unverified)
   - **Latest verbatim (Dec 26, 2026, 7:42 PM PST, Grok Bot):** "from claude "I read the hub note. The CATCH_UP.md and the two ticket CSVs are not in the Drive folder yet: it still holds only the four research docs from Dec 26, so the audit has to wait for them. Three things in the..."

17. **[IDEA] (x4 across 2 dates: Nov 1, Dec 26) -- Right-Tail / Alt-Line Ceiling Breakout YES models across all 6 core sports**
   - **Gap:** Not in CURRENT ACTIVE RULES
   - **Enforced by:** Right-Tail & Calibration Lead; Ideas Freebuff queue
   - **Latest verbatim (Dec 26, 2026, 7:42 PM PST, Grok Bot):** "from claude "I read the hub note. The CATCH_UP.md and the two ticket CSVs are not in the Drive folder yet: it still holds only the four research docs from Dec 26, so the audit has to wait for them. Three things in the..."

18. **[RULE] (x3 across 2 dates: Dec 2, Dec 29) -- Be really really smart about EVERYTHING; think critically and solve problems end-to-end**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** none found (stated Dec 29 10:28 PM; not yet in worker prompts or bot profile.json files)
   - **Latest verbatim (Dec 29, 2026, 10:28 PM PST, Grok Bot):** "Be really really smart about EVERYTHING"

19. **[RULE] (x3 across 3 dates: Nov 20, Nov 22, Dec 29) -- Full reign / autonomous spending budget up to $250 for tools/compute/data**
   - **Gap:** Not in CURRENT ACTIVE RULES
   - **Enforced by:** Unverified from the box
   - **Latest verbatim (Dec 29, 2026, 9:34 PM PST, Grok Bot):** "Can you figure out how to get way more creative and intuitive for making the right bets and building the most efficient system please You have full reign to sign up for things and use my email to verify codes and spen..."

20. **[RULE] (x2 across 2 dates: Dec 8, Dec 28) -- Allow forever / autonomous routine & Google Drive/Sheets changes without asking**
   - **Gap:** Not in CURRENT ACTIVE RULES
   - **Enforced by:** Grok Bot saved send rules (Drive/Sheets + betting routines); Issues chat Dec 8
   - **Latest verbatim (Dec 28, 2026, 10:32 PM PST, Grok Bot):** "Just make sure the you autonomously put in the parlay sets that will win…"

21. **[RULE] (x2 across 1 dates: Dec 29) -- Instill confidence and drive across every agent; stop saying 'nobody hits/can'; hype yourself up**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** PARTLY LIVE: commit e882050e9 added mindset text to AI worker prompts only; NOT LIVE in bot profile.json files or verified in bot behavior
   - **Latest verbatim (Dec 29, 2026, 10:09 PM PST, Grok Bot):** "Stop putting yourself down. HYPE YOURSELF UP"

22. **[RULE] (x2 across 2 dates: Dec 21, Dec 28) -- 85%+ per-leg hard floor on both model_p and ask for daily 50x-1000x ladders (declined 93% stricter proposal)**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** PARTLY LIVE: documented command passes 0.85, but fast_parlay_placer.py defaults are --min-price 0.80 and legacy leg-policy
   - **Latest verbatim (Dec 28, 2026, 2:01 PM PST, Grok Bot):** "from now on i want you to do 2 sets of parlays one in the morningn and one in the afternoon so in the morning like what you did today and then in the afternoon but I want them to all be 85% per leg if you can"

23. **[RULE] (x2 across 1 dates: Dec 29) -- Stakes: $2.50/ticket until first 250x+ win, then $5 (3 wins) -> $10 (3 wins) -> $25 (etc.)**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** NOT LIVE: fast_parlay_placer.py --stake defaults to 5.0; research/bankroll/stake_schedule.py untracked/uncalled; preplacement_gate.py DEFAULT_MAX_STAKE=1.00
   - **Latest verbatim (Dec 29, 2026, 8:34 PM PST, Grok Bot):** "And for a hit to count they need to be a 250x and a above"

24. **[RULE] (x2 across 2 dates: Dec 23, Dec 29) -- No longer using OpenAI Codex (as of Dec 23 8:14 PM PT)**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** NOT FULLY CLEANED: Codex Manager profile.json still says 'Blaine wants heavy research work run through Codex'
   - **Latest verbatim (Dec 29, 2026, 10:31 PM PST, Grok Bot):** "Yeah so I’m not using codex right now and college basketball we should dial in to the t"

25. **[RULE] (x1 across 1 dates: Oct 20) -- Express stakes, P&L, and limits in plain dollars -- never units ('huh?I dont bet with units')**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** BLAINE_STANDING_ORDERS.md; Grok Bot memory (unverified across sub-agent outputs)
   - **Latest verbatim (Oct 20, 2026, 8:30 PM PDT, Grok Bot):** "huh?I dont bet with units"

26. **[RULE] (x1 across 1 dates: Dec 29) -- Every agent across the board is assigned a distinct personality based on their role to do their job better**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** NOT LIVE in bot profile.json files (0/49 roster personalities in profile.json; partial worker prompt text in commit e882050e9 only)
   - **Latest verbatim (Dec 29, 2026, 10:17 PM PST, Grok Bot):** "ACROSS THE BOARD"

27. **[RULE] (x1 across 1 dates: Dec 27) -- Daily agent round table / cross-agent collaboration**
   - **Gap:** Not in CURRENT ACTIVE RULES
   - **Enforced by:** none found on box (unverified in Grok Bot app routines)
   - **Latest verbatim (Dec 27, 2026, 11:38 PM PST, Grok Bot):** "Have an everday agent round table of ideas to try almost like a daily agent board meeting"

28. **[RULE] (x0 across 0 dates: ) -- Never drop to a tighter NO ceiling rung on a capped player; switch players instead**
   - **Gap:** Recorded but NOT fully enforced
   - **Enforced by:** BLAINE_STANDING_ORDERS.md; Bet Placer leg selection (unverified programmatic guard)

