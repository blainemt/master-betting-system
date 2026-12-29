# Edge Scout: STATUS

**Updated:** Thu Dec 17 2026, ~12:15 AM PT (structural-edge pivot). **Owner:** Edge Scout.

## Structural-edge pivot (Dec 17 2026, ~12:15 AM PT)
- Trigger: Blaine via Grok Bot, Dec 16 11:46 PM PT ("try much much harder"). Discovery pass across 4 structural pillars: research/edge_scout/structural_edges/DISCOVERY_2026-12-16.md.
- Queued (strict-validated, via queue_lock.py): **ESS-001** maker trade-tape edge, **ESS-002** period markets vs sharp fair, **ESS-003** stacked signals without RFQ. Pillar 3 is left to XRES-007 (live scan: 0 hard ladder no-arb violations in 3,047 pairs).
- Leaderboard rows added: E17 (maker), E18 (period markets), E19 (BL ladders, In test via XRES-007), E20 (stacked signals).
- Best live lead (secondary, small recent sample): settled trade tape, 8 series, 199 markets: maker net +1.86c/contract [+0.10, +3.87]. All of it comes from takers buying longshots (< 0.50: maker +6.82c [+4.73, +9.06]). Takers who bought favourites at >= 0.80 made +4.09c net. Full-season verdict belongs to ESS-001.

## Scope
- Edge leaderboard (research/edge_scout/LEADERBOARD.md): every theory across sports and markets (Kalshi and Dabble), each driven to an out-of-sample verdict on fresh games with exact numbers.
- New-market / expansion scouting (since Dec 9 2026, consolidation pass 2, CoS-029): absorbed New Markets Scout. New-market candidates become leaderboard theories with the next free E-number, tested OOS like any other theory. Ranked list: research/edge_scout/new_markets/RANKED.md. A market gets modeled only after it passes the leaderboard's OOS gate.
- Hard limits: no live DBs (master.db, snapshots.db, odds_hist.db, pm.db), no protected processes, no git-tracked source outside research/edge_scout/, `git commit --only`, never push, no sends outside the team. Results go to Grok Bot.

## Routines
| Routine | Schedule (PT) | Purpose |
|---|---|---|
| `edge-scout-nightly-oos-grading` | daily ~5:10 PM PT, through Jan 7 2027 | Grades EDGE-1058 / EDGE-1052 (Dabble), EDGE-0500 (Kalshi ask), bull/bear, blend legs; writes OOS_LEDGER.md; wakes only on a verdict, target n, or grading break |
| `e1-thin-markets-oos-looks` | Dec 15 and Dec 22 2026, ~5:05 PM PT | E1 thin/wide-book NBA legs OOS looks |
| `tennis-heavy-favourite-forward-test-logger` | 5 AM and 5 PM PT daily, to Jan 15 2027 | E14 tennis heavy-favourite `capture` + `grade` (paper); run log research/edge_scout/new_markets/TENNIS_HEAVYFAV_RUNLOG.md |
| `new-markets-weekly-leaderboard-intake` | Mondays 5 AM PT | Weekly new-markets scan (recreated from New Markets Scout); adds qualifying markets as leaderboard theories; silent if nothing new qualifies |
| `edge-scout-heavy-work-slot-today` | paused | Obsolete; can be removed |

## Open items
- **Catch-up Dec 15 ~9:55 PM PT** after missed routine runs (Dec 14-15): nightly grading rerun, tennis logger caught up (scored 131/150), E1 interim look run (negative direction, 27 of 30 games). Two 0-byte oos_boards files moved to work/empty_boards_bug046/.
- **E1**: interim OOS S* n 262 / 27 games, ROI -18.8% [-26.3%, -10.6%]; below size bar; final look Dec 22.
- **E7** bull/bear, BUG-025 (Dec 10 ~9:35 PM PT): decided to include the 32 Dabble legs graded by Bugs' sidecar. With them, n 212 / 63 games, coef 1.308 [-7.67, 8.47]. Still In test. See OOS_LEDGER.md.
- **E3**: Market Scout says the shadow logger has started Kalshi 60s quotes on news-linked games since Dec 10 4:00 AM PT, and analyzer v3 adds a spread/total secondary family. If primary n is under 30 on Dec 21, the result is reported as underpowered.
- **E14**: second depth snapshot (sweep21b, Dec 10): 9 of 91 events qualified, median slippage 0 at $25/$100/$500, so depth does not limit E14 at $500 or less.
- **E4** blend legs: first OOS look (Dec 9 5:38 PM PT) pooled hit-ask CI below 0, but 93 of 135 legs are CBB fallback with no blend params. True blend n 42 / 10 games, hit-ask -0.049 [-0.186, +0.047]. Stays In test; verdict at >=300 legs / >=5 slates. Split recorded in OOS_LEDGER.md.
- **E1** thin/wide-book NBA legs: OOS looks Dec 15 and Dec 22.
- **E2** combo maker cut: sweep 16b failed the prereg confirm (OOS median 1.14 [0.92, 1.50], 9 rounds); awaiting the by-time breakdown from Kalshi Market Scout.
- **E3** late-news lag: OOS nights Dec 15-21, verdict ~Dec 22 (shadow logger now owned by Kalshi Market Scout).
- **E14** tennis heavy favourites: prereg frozen Dec 9 2026 5:15 AM PT (commit ea1c17de6); interim look at 150 scored legs, final at 300.
- Market Scout depth/combo (RFQ) check on tennis legs: requested Dec 9.
- **E15** NCAA women's basketball and **E16** soccer: Idea, deferred (modeled only after a market passes the OOS gate).
- **CoS-004** (E1/E2/E3 OOS verdicts): data-gated until Dec 15.
