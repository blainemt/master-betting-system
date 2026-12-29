# Quick checks for idea-tree nodes (Dec 15 2026, ~9:45 PM PT)

Script: `../quick_checks.py`. Output: `quick_checks.json`. Source: data/real_kalshi_combos.jsonl leg_grades rows (6,290 distinct graded legs, hit or miss) and settlement rows; season averages from research/live_tracker/ot736f_study/hist_logs.pkl. No DBs, no network.

| Check | Node | Result |
|---|---|---|
| C1 leg types | T1.3, T1.3.1, T2.3 | NHL pts NO 3+: 92/98 hit (93.9%) vs ask 89.0% (+5.3pp). NHL pts NO 2+: 85.6% vs 83.9% (n=555, +1.4pp). NBA pts NO 20+: 88.4% vs 87.7% (n=206, +0.9pp). NHL assists NO 2+: 83.8% vs 92.1% (n=37, -8.4pp). NHL pts NO 1+: 55.4% vs 66.9% (n=17 with ask). |
| C3 on the line | T2.1 | 188 of 288 NO player-prop misses (65%) landed exactly on the line. NHL 136/174 (78%), NBA assists/rebounds 25/55 (45%), NBA points 8/33 (24%). |
| C3b one rung safer | T2.1, T2.1.2 | NO hit rate 86.2% -> 95.2% if each NO leg were one rung safer (n=2,093). NHL assists +15.8pp, NHL goals +12.4pp, NHL points +11.1pp, NBA rebounds +7.1pp, NBA threes +7.1pp, NBA assists +4.9pp, NBA points +3.0pp. Price of the safer rung not measured, so no EV claim. |
| C4 same-game clustering | T6.1 | 168 games with 2+ NO player legs; dispersion ratio 1.61 (NBA 1.40, NHL 1.81); 54 games had 2+ misses. No CI yet. |
| C6 leg reuse | T6.3 | Reused in 3+ tickets 87.0% (n=368), 2 tickets 87.3% (n=268), single 80.2% (n=5,654). Not controlled for leg type or price. |
| C7b settled combos | GOAL, T1.1.1 | 378 unique settled combos, 5 full wins + 1 scalar partial settle (this resolves the 5-vs-6 gap: Ideas counted the scalar). All full wins priced 23%+ implied. Under 10% implied: 0 of 342, about 4.2 expected. 0.5-1%: 0 of 59. |
| C8 cushion (IDEA-356) | T2.2 | NBA points NO, n=188. Low cushion hit 77.4% vs ask 81.4%; mid 87.1% vs 88.3%; high 93.8% vs 90.4%. Monotone but ~62 per tercile. NHL not matched. |

None of these shows a proven edge. The strongest leads are the safer rung (hit-rate gain, price unknown), high cushion, NHL 3+ points NO, and same-game NO clustering.
