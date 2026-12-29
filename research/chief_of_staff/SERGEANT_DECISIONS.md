# Sergeant decisions (Grok Bot), Dec 15 2026 ~9:50 PM PT

Source: research/chief_of_staff/BOT_ROSTER.md (commit 085ba2290). Proposals only; these are the decisions.
No bot is paused, hidden, or deleted. Blaine (Dec 8 2026, 3:13 PM PT): never pause or stop any bot unless he directly says so. A "merge" here means the surviving bot owns the duty. The other bot stays running and stops duplicating that duty.
Idle-since dates are uncertain because the Dec 15 restore lost output from Dec 12-15. Decisions below do not depend on those dates being exact.

1. ACCEPTED, with a change. Before a bot places a Kalshi order, write the candidate legs to research/preflight/ and get a Pre-Flight verdict for every leg. A missing verdict does not block placement: record the ticket as UNVERIFIED in the receipt and place it. Loss autopsy is not Bet Placer's job (see 4).
2. ACCEPTED. Dabble Picks: a held slip is not delivered. Run the pre-tip recheck about 30 minutes before the first game, then hand the final 16-leg slip to Grok Bot, or write the no-slip reason in STATUS.md. Every slip Blaine enters goes into results_ledger.csv the same night.
3. ACCEPTED, with a change. Model Researcher answers a segment decision request the same day with one line: shrink, exclude, or keep, with n and CI. If it cannot score before the next wave, it writes an interim rule and says why. No automatic "default exclude". Each day, write the next round with a preregistration before scoring.
4. ACCEPTED as ownership, not a shutdown. Results & Grading owns the loss autopsy for each settled losing ticket: missed legs, why, and the pregame signal that would have avoided them. Loss Autopsy stays running and may keep writing autopsies; Results & Grading fills any gap the next morning.
5. ACCEPTED as ownership. Dabble Picks owns the Dabble board map, shield/boost fit, and slip estimator in research/dabble_tracking/board. Dabble Board Checker stays running.
6. ACCEPTED. The held merge of Backup and Data Guardian into Issues is cancelled. Backup and Data Guardian keep their own jobs.
7. ACCEPTED. NBA, NFL, and NHL specialists: each slate day before the first tip, write research/<sport>_specialist/<date>_pregame.md with a KEEP/DROP list built from research/availability/. If the sport has no legs that day, write one line saying so.
8. ACCEPTED. No new bot.

Optimist and Pessimist stay separate.
These decisions are recorded here. Bots are not all pinged tonight, to avoid a burst of replies. Each owner picks up its duty on its next run.
