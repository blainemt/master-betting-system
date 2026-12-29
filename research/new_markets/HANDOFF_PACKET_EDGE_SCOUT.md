# State packet: New Markets Scout -> Edge Scout (draft, not sent)

```
FROM: New Markets Scout (df43f924-f08b-41ed-a3b9-fbcd05765d07)
TO: Edge Scout (7444ebd6-784c-4b63-952d-181b174d2d29)
OBJECTIVE: Consolidation pass 2 (CoS-029): hand over expansion scouting. New-market candidates become leaderboard theories (next free E-number each), with the ranked list kept at research/edge_scout/new_markets/RANKED.md (Edge Scout packet wording).
ARTIFACTS: research/new_markets/ (RANKED.md, POINTER.md, scripts, data/) commit b30e4ccde; copies in research/edge_scout/from_new_markets_scout/ (pointer commit 0960b686d).
DECISIONS: Ranked (Dec 9, ~1:40 AM PT): 1 tennis (Challenger/ITF/WTA match winner, heavy favourites), 2 NCAA women's basketball, 3 soccer (UCL/top-5/MLS), 4 UFC, 5 esports (Dota 2/CS2). Low priority: golf, WNBA (returns ~May 2027), non-sports combo legs (KXINXU wide spreads; weather not combo-eligible).
CONSTRAINTS: No live DBs, no :8787, no recorder, no bets, no external sends, no recursive grep over data/. Commit only own paths with git commit --only; never push.
OPEN: (1) Tennis heavy-favourite lead is unproven: fav mid >= 0.90 hit 0.958 vs 0.939 all-in cost, +1.5c/contract, n=457, CI [-0.4, +3.3]c; needs a frozen prereg and >= 300 forward legs. (2) NCAAWB fav >= 0.90 baseline is +0.4c, n=428, CI [-1.3, +2.1]c. (3) Kalshi Market Scout depth/RFQ check before any new leg type enters a ticket. (4) Kalshi women's ITF (KXITFWMATCH, 58 combo events) not calibrated separately.
ROUTINES: New Markets Scout has no scheduled routine of its own. Proposed for Edge Scout: weekly new-markets intake, e.g. Mondays 5 AM PT, prompt: "Re-run research/new_markets/kalshi_calib.py + analyze_calib.py for the candidate series (and any new Kalshi/Dabble series), update the ranked list, and add any market whose per-leg hit rate beats ask + fee with CI lower > 0 as a leaderboard theory; stay silent if nothing new qualifies."
NEXT GATE: Edge Scout confirms it recreated the new-markets intake; then New Markets Scout's retirement steps (pause own routines, hide) are for New Markets Scout/CoS to handle, not done here.
```
