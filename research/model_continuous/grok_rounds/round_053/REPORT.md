# Round 053 report (paper only)
Prereg 09ccc766f, committed after the read-only inventory and before any round 053 build or scoring. Eleventh round under EXPONENTIAL_LOOP.md. New NHL in-sample branches are parked pending a forward capture (Blindspots 159). No messages, no live quote, preview or order, no capture or process started, nothing restarted. Exposed slates only (NBA Oct 20 – Dec 14). Nothing on Dec 15 or later and no frozen rule was scored.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- Inventory: NBA props have near-tip pregame asks only through Dec 13 in every non-protected file source. The quote-time log has stopped writing (last snapshot Dec 15 21:40 PT). NCAAB game lines and team totals are being captured now.
- Chosen market: NBA points + NBA threes high-alt NO parlays. It matches Blaine's winning tickets best and has exposed placement-time history with results.
- Test: every band from 10x to 1000x is below 1 after markup. Slate-wide FIT R_adj is 0.27–0.44; 2-game is 0.45–0.70 where it builds. Even with no markup, most cells are 0.49–0.68. Leg level: high-alt threes NO hit 3.05 pp under the ask, high-alt points NO 0.93 pp under.
- Forward: a held-out NBA prop score needs a near-tip pregame NBA prop capture to resume. That is an operator decision.

## 1. Inventory
See INVENTORY.md. Summary:
| market | near-tip pregame asks after Dec 14? | captured now? |
|---|---|---|
| NBA props (PTS, 3PT, AST, REB) | no; Dec 14 and Dec 16 only ~18 h early in the quote-time log | quote-time log stopped; overconf_fwd running, next NBA capture planned Dec 16 3 PM PT, model-p filtered |
| NBA game/spread/total | no; early snapshots only | no |
| NCAAB game/spread/total | Dec 16 early in quote-time log; NCAAB capture has Dec 15–16 every 30 min | yes (research/ncaab/capture/quotes.jsonl) |
| NFL game/spread/total | Dec 14 early only | no |
| team totals (NBA, NFL, NHL) | Dec 15–16 every 20 min | yes (quant_eq_r2 capture) |

## 2. Chosen market and why
NBA points + threes high-alt NO.
- Blaine's style: OT736F had 12 NBA points legs, PKOKQD was 22 NBA threes legs, OXWOEE was one NBA game with points, threes, assists, PRA and stocks. All three are NBA-prop heavy, all NO.
- History: round_017/rows_exposed.csv has placement-time (~3 h before tip) NBA points and threes asks with results, Oct 20 – Dec 14, 53 dates.
- Forward: possible later only if near-tip NBA prop capture resumes.
Earlier rounds on this market:
- 014: high-line NBA points NO hit about at the ask (0.875 vs 0.886), no cushion effect.
- 015: same-game NBA points NO stacks hit about like independent legs.
- 016: pregame total does not change NBA points NO vs ask.
- 017: NHL assists NO not worse than same-price NBA points/threes NO.
- 018/019: high-alt-only tickets beat the natural mix in the first half only; avoiding low rungs held up (NBA threes low rungs −4.88 pp, NBA points low rungs −2.33 pp).
No earlier round built NBA-only parlays across 10x–1000x with a markup.

## 3. Test: NBA points + threes high-alt NO parlays, 10x–1000x
Pool: NO ask .80–.97, points k > 15, threes k > 2, one leg per player. 43 slate dates with ≥ 4 games. Markup from 112 real combo fills with no NHL legs: ln M = 0.2165 + 0.00515·legs (M ≈ 1.40 at 23 legs, 1.76 at 67). Adverse adds 1 se to both terms.

Leg level (NO ask .80–.97):
| group | n | hit vs ask |
|---|---|---|
| threes high-alt | 6,341 | −3.05 pp |
| threes low rung | 341 | −5.96 pp |
| points high-alt | 4,102 | −0.93 pp |
| points low rung | 1,866 | −2.52 pp |

Main seed 53, R_adj after markup [date-clustered 95% CI]:
| band | 2-game FIT | build | slate-wide FIT | build | slate-wide ADV | slate-wide no markup |
|---|---|---|---|---|---|---|
| 10x | 0.45 [0.31, 0.61] | 100% | 0.44 [0.31, 0.58] | 100% | 0.38 | 0.63 |
| 25x | 0.46 [0.25, 0.73] | 96% | 0.34 [0.19, 0.53] | 100% | 0.30 | 0.59 |
| 50x | 0.56 [0.19, 1.03] | 76% | 0.32 [0.14, 0.53] | 100% | 0.26 | 0.51 |
| 100x | 0.70 [0.20, 1.36] | 27% | 0.27 [0.09, 0.50] | 100% | 0.26 | 0.49 |
| 250x | 0.00 (31 tickets) | 0% | 0.32 [0.07, 0.67] | 100% | 0.27 | 0.52 |
| 500x | no builds | 0% | 0.35 [0.00, 0.80] | 100% | 0.30 | 0.55 |
| 1000x | no builds | 0% | 0.41 [0.00, 0.94] | 98% | 0.41 | 0.60 |

Battery (FIT):
- Pass 158, without top 2 dates: slate-wide 0.37 / 0.25 / 0.21 / 0.14 / 0.13 / 0.05 / 0.11 from 10x to 1000x; 2-game 0.38 / 0.31 / 0.26 / 0.32.
- Top-date share: Nov 7 carries 10–50% of hits; at slate-wide 1000x it is 50%.
- Seeds: slate-wide 10x 0.41–0.46, 50x 0.31–0.35, 1000x 0.00–0.41; 2-game 50x 0.52–0.65, 100x 0.70–1.24.
- Halves (split Nov 17): slate-wide 50x 0.33 / 0.30; 2-game 50x 0.90 / 0.24; 2-game 100x 1.02 / 0.45.
- 6+ game slates: similar to all dates (slate-wide 50x 0.38).
- Date-equal $1 P&L per ticket: −$0.55 to −$0.73 for slate-wide.
- 2-game vs slate-wide, paired date-equal: 10x +$0.01 [−0.05, +0.08]; 50x +$0.21 [−0.09, +0.56]; 100x +$0.45 [+0.01, +0.99] (2-game builds 27%); 250x −$0.64 (2-game builds 0%).
- Looks: first NBA-only parlay test in these rounds, but NBA props were scored in rounds 007–019.

Call: REFUTED as an edge for NBA points + threes high-alt NO parlays on exposed history. Every band is below 1 after markup, and most are below 1 even before markup. The per-leg shortfall (especially threes, −3 pp) compounds over 23–67 legs. 2-game shapes cannot reach 250x+ (build ≤ 0%).

## 4. Blaine's winning tickets
- OT736F: NBA points + NHL points, 28 legs, all NO. Half NBA.
- PKOKQD: 22 NBA threes, all NO.
- OXWOEE: 38 legs in one NBA game (DEN@POR), mixed stats.
The chosen market matches the NBA-prop part of all three. It does not cover NBA assists, rebounds, PRA or stocks (OXWOEE), and it does not cover NHL points (OT736F). The exposed test says NBA points + threes high-alt NO legs hit under their asks, so those wins look like good nights rather than a priced edge. That is not proof either way for one ticket.

## Who missed
Main seed, FIT, losing tickets:
- Nov 1: Bane threes 5+, Y. Lendeborg points 30, Doncic points 45 and threes 7+, Melton points 20, A. Black points 20.
- Nov 12: Cunningham points 35, Sarr threes 3+ and points 20, Quickley points 25, A. Davis points 30, Barrett points 30 and threes 4+.
- Nov 19: Jakucionis threes 3+, Henderson points 20, Lopez threes 4+.
- Dec 7: Curry threes 6+ and points 35.
Why: players clearing high alternate lines. Threes legs bust more than points legs relative to ask. Pregame signal: none tested this round.

## Ledger changes
- New L28: NBA points + threes high-alt NO parlays, REFUTED on exposed history.
- New L29: forward capture availability for non-NHL markets.
- Note: new NHL in-sample branches parked pending a forward capture.

## Next tests (tagged)
1. L29 (forward): check, read-only, whether near-tip NBA prop asks get written for Dec 16 by overconf_fwd or the quote-time log. Do not start anything.
2. L28 (legs): split the NBA shortfall by ask age and by threes rung, to see whether it is a pricing or capture-timing effect. Descriptive only.
3. L28 (OXWOEE shape): NBA assists/rebounds legs in one game, if exposed placement-time history exists in round files; otherwise skip.
4. L29 (NCAAB): NCAAB alt spread/total NO parlays, only if they fit Blaine's style; NCAAB is being captured now, so a forward check is possible.
