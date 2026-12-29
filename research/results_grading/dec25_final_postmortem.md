# Dec 25, 2026 Kalshi final post-mortem

Results & Grading, Friday Dec 25, 2026, about 10:25 PM PT. Kalshi read-only. `data/real_kalshi_combos.jsonl` was not edited (still 1867 lines; final DEN@GSW regrades are rows 1856–1867 from commit `abe6322ad`).

Sources: Kalshi combo markets (`mve_selected_legs`) and each leg market's status, result, title, floor_strike, strike_type, expiration_value; Kalshi portfolio settlements, fills, balance, and positions; ESPN final summaries for the five NBA games and three NFL games on Dec 25, including DEN@GSW event 401909101 (DEN 116, GS 108, STATUS_FINAL); placement legs in `data/real_kalshi_combos.jsonl`.

## Result

28 Dec 25 Kalshi tickets: 25 bot tickets and 3 manual tickets (`NDZJIZTZN`, `34LI2IMEF`, `Y7QVJPQEZ`). 25 settled NO. 3 were cashed out before settlement: `D25W4_45_PROT` (`MZNGRATHN`), `D25W4_45` (`E2I2NMAUR`), `D25W5_90PLUS` (`PSPHSHSCH`).

| Group | Tickets | Stake (all-in) | Realized P&L |
|---|---:|---:|---:|
| All 28 | 28 | $128.0461 | +$421.6686 |
| Bot, settled NO | 22 | $52.7007 | −$52.7007 |
| Bot, cashed out | 3 | $18.9187 | +$530.7960 |
| Bot total | 25 | $71.6194 | +$478.0953 |
| Manual, settled NO | 3 | $56.4267 | −$56.4267 |
| All settled NO | 25 | $109.1274 | −$109.1274 |

Stakes and P&L are recomputed from Kalshi fills and settlements (cost plus fees). They match the settlement rows in the jsonl to the cent.

Cash-outs, realized result, unchanged by the later leg grade:

| Ticket | Ticker | Stake | Net proceeds | Realized P&L | Final legs |
|---|---|---:|---:|---:|---|
| D25W4_45_PROT | MZNGRATHN | $11.4466 | $375.7141 | +$364.2675 | 44/45 |
| D25W4_45 | E2I2NMAUR | $2.4881 | $99.7376 | +$97.2495 | 44/45 |
| D25W5_90PLUS | PSPHSHSCH | $4.9840 | $74.2630 | +$69.2790 | 49/50 |
| Total | | $18.9187 | $549.7147 | +$530.7960 | |

All three finished with the same only miss: **Derrick Jones Jr. 3+ steals NO**. Kalshi has that market finalized YES, expiration value 3, `strike_type` greater, `floor_strike` 2.5. ESPN: Derrick Jones Jr. 3 steals, 33 min. 3+ is inclusive, so YES won and the NO leg lost. Every other leg on those three hit. If they had been held, the formal result is NO: the settlements endpoint records `market_result` no at 10:19:37 PM PT for all three, with revenue 0 because the positions were already closed. The realized result stays the cash-out profit, +$530.7960. Held to settlement they would have lost the $18.9187 stake.

Live balance at 10:24:44 PM PT: cash **<redacted>** (exchange index 0 <redacted>, index 1 <redacted>, index 2 <redacted> index 3 <redacted>). Portfolio value <redacted>. 0 open positions. This is the same $581.8650 seen at 10:12 PM PT. It is $23.8717 above the $557.9933 cash that reconciled after the cash-outs. The extra $23.8717 is still unexplained: no fill after the 8:55:21 PM PT cash-out, and it equals the pre-fee cost of manual ticket `NDZJIZTZN`, which settled NO at 7:43:22 PM PT with revenue $0. It is not counted as a refund.

## Leg grading

849 leg slots across the 28 tickets. 342 unique (market, side) legs. No market was taken on both sides.

- Graded from a Kalshi yes/no result: 798 slots.
- Graded from the ESPN DEN@GSW final box because the Kalshi leg market was still active with an empty result: 51 slots, 11 unique markets.
- VOID (`result` = scalar): 6 slots, 3 unique markets. Excluded from hit-rate denominators.
- Ungraded: **0**.

Non-void slots: 843. Hits 754. Misses 89. Ticket-weighted hit rate 754/843 = 89.4%.

Unique non-void legs: 339. Hits 306. Misses 33. Unique-leg hit rate 306/339 = 90.3%.

Bot: 795 slots, all joined to a placement leg. 790 non-void, 709 hits, 89.7%. Unique bot legs 292 non-void, 266 hits, 91.1%.

Manual: 54 slots, no placement model fields and no recorded side ask. 53 non-void, 45 hits, 84.9%. Unique manual legs 52 non-void, 44 hits, 84.6%. Five unique legs appear on both a bot ticket and a manual ticket.

Voids:

| Market | Kalshi expiration value | Tickets |
|---|---|---|
| Rui Hachimura 1+ threes (Protected) | Cancelled, scalar 0.9000 | D25A_100, D25A_500 |
| Rui Hachimura 25+ points | Sleeper OUT in Q2 or later, scalar 0.0900 | D25A_250, D25B_100, D25C_MAX |
| Jonathan Kuminga 20+ PRA (Protected) | Cancelled, scalar 0.7400 | manual 34LI2IMEF |

Rui Hachimura is not in the ESPN DEN@GSW box. Jonathan Kuminga is DNP, right foot, in the OKC@MIN box. The Hachimura points rule says an inactive player, or an active player who never takes the court, settles at a fair price.

ESPN grades for the 11 DEN@GSW markets still empty on Kalshi:

| Leg | Side(s) seen | ESPN final | YES result | Grade of the side taken |
|---|---|---|---|---|
| Christian Braun 8+ rebounds | NO | 3 reb | no | HIT |
| Nikola Jokic 16+ rebounds | NO | 14 reb | no | HIT |
| Brandin Podziemski 8+ rebounds | NO | 5 reb | no | HIT |
| Cameron Johnson 8+ rebounds | NO | 5 reb | no | HIT |
| Derrick Jones Jr. 8+ rebounds | NO | 8 reb | yes | MISS |
| Derrick Jones Jr. 25+ PRA | NO | 18 PRA (10+8+0) | no | HIT |
| Yaxel Lendeborg 35+ PRA | NO | 30 PRA (15+7+8) | no | HIT |
| Charles Bassey 2+ rebounds | YES | 2 reb | yes | HIT |
| Charles Bassey 2+ rebounds (Protected) | YES | 2 reb | yes | HIT |
| Brandin Podziemski 20+ PRA (Protected) | YES | 24 PRA (16+5+3) | yes | HIT |
| Stephen Curry 30+ PRA (Protected) | YES | 28 PRA (23+3+2) | no | MISS |

PRA is points + rebounds + assists. `N+` uses `strike_type` greater and `floor_strike` = N − 0.5, so exactly N is a YES.

## How the tables are counted

Ticket-weighted (TW) counts every leg slot. Unique-leg (UL) counts each (market, side) once, so a leg reused on many tickets counts once. Voids are excluded from hit rates and listed separately.

`side_ask` is the recorded price of the side taken. On NO legs that is the NO-side ask, not the YES ask. `p_cal` is the placement `p_cal` when present, otherwise `cal_p`. On the Wave 3 tickets `cal_p` sometimes equals the ask while `p_cal` tracks `model_p`, so the `p_cal` column uses `p_cal` first.

The gap is the hit rate on the legs that have that price or probability, minus the average of that price or probability. Manual legs have no recorded ask or model, so their gaps are blank.

When a unique leg was recorded at different asks on different tickets, the unique-leg average uses the mean of those recorded values. Derrick Jones Jr. 8+ rebounds NO was recorded at side ask 0.96 on D25A_250 and 0.85 on the other seven tickets.

Tier comes from the side and the series: NO on a non-protected series is NO_REG, YES on a non-protected series is YES_REG, YES on a PROT series is YES_PROT. There are no NO_PROT legs (0 of 849).

Protected does not lower the stat line. The contract text says a protected player prop resolves to the pregame fair price only if the player enters in the first half and does not enter after halftime, unless the player already hit the number. A player who stays in and finishes short still loses the YES.

## Breakdowns

OVERALL

| Slice | TW hit/n | TW hit % | TW void | TW avg ask | TW hit−ask | TW avg model_p | TW hit−model | TW avg p_cal | TW hit−p_cal | UL hit/n | UL hit % | UL void | UL avg ask | UL hit−ask | UL avg model_p | UL hit−model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| All 28 tickets | 754/843 | 89.4% | 6 | 86.2% | +3.5 pp | 88.0% | +1.5 pp | 87.4% | +2.1 pp | 306/339 | 90.3% | 3 | 86.8% | +4.3 pp | 87.5% | +3.1 pp |
| Bot only (25) | 709/790 | 89.7% | 5 | 86.2% | +3.5 pp | 88.0% | +1.5 pp | 87.4% | +2.1 pp | 266/292 | 91.1% | 2 | 86.8% | +4.3 pp | 87.5% | +3.1 pp |
| Manual only (3) | 45/53 | 84.9% | 1 | — | — | — | — | — | — | 44/52 | 84.6% | 1 | — | — | — | — |
| Three cashed-out tickets | 137/140 | 97.9% | 0 | 90.2% | +7.6 pp | 90.5% | +7.7 pp | 90.5% | +7.7 pp | 88/89 | 98.9% | 0 | 90.4% | +8.4 pp | 90.6% | +7.8 pp |

TIER

| Slice | TW hit/n | TW hit % | TW void | TW avg ask | TW hit−ask | TW avg model_p | TW hit−model | TW avg p_cal | TW hit−p_cal | UL hit/n | UL hit % | UL void | UL avg ask | UL hit−ask | UL avg model_p | UL hit−model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NO_REG | 442/464 | 95.3% | 3 | 87.0% | +8.2 pp | 88.9% | +6.3 pp | 88.1% | +7.0 pp | 152/159 | 95.6% | 1 | 87.5% | +8.0 pp | 88.3% | +6.7 pp |
| YES_REG | 131/161 | 81.4% | 0 | 82.0% | -0.5 pp | 84.3% | -3.0 pp | 84.2% | -2.9 pp | 64/75 | 85.3% | 0 | 83.8% | +1.1 pp | 85.2% | -0.7 pp |
| YES_PROT | 181/218 | 83.0% | 3 | 88.0% | -5.3 pp | 89.1% | -6.4 pp | 88.5% | -5.8 pp | 90/105 | 85.7% | 2 | 88.5% | -1.2 pp | 88.0% | -0.7 pp |
| NO_REG props | 390/412 | 94.7% | 3 | 86.9% | +7.8 pp | 89.1% | +5.6 pp | 88.2% | +6.4 pp | 123/130 | 94.6% | 1 | 87.3% | +7.3 pp | 88.6% | +5.6 pp |
| YES_REG props | 108/138 | 78.3% | 0 | 81.0% | -2.5 pp | 83.9% | -5.4 pp | 83.9% | -5.3 pp | 49/60 | 81.7% | 0 | 82.8% | -1.5 pp | 84.9% | -3.5 pp |
| YES_PROT props | 181/218 | 83.0% | 3 | 88.0% | -5.3 pp | 89.1% | -6.4 pp | 88.5% | -5.8 pp | 90/105 | 85.7% | 2 | 88.5% | -1.2 pp | 88.0% | -0.7 pp |
| NO_REG game lines | 52/52 | 100.0% | 0 | 88.2% | +11.8 pp | 86.9% | +13.1 pp | 86.9% | +13.1 pp | 29/29 | 100.0% | 0 | 88.5% | +11.5 pp | 86.9% | +13.1 pp |
| YES_REG game lines | 23/23 | 100.0% | 0 | 87.8% | +12.2 pp | 86.8% | +13.2 pp | 86.8% | +13.2 pp | 15/15 | 100.0% | 0 | 88.1% | +11.9 pp | 87.0% | +13.0 pp |

CLASS

| Slice | TW hit/n | TW hit % | TW void | TW avg ask | TW hit−ask | TW avg model_p | TW hit−model | TW avg p_cal | TW hit−p_cal | UL hit/n | UL hit % | UL void | UL avg ask | UL hit−ask | UL avg model_p | UL hit−model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Game lines | 75/75 | 100.0% | 0 | 88.1% | +11.9 pp | 86.8% | +13.2 pp | 86.8% | +13.2 pp | 44/44 | 100.0% | 0 | 88.3% | +11.7 pp | 86.9% | +13.1 pp |
| Player props | 679/768 | 88.4% | 6 | 86.0% | +2.7 pp | 88.1% | +0.5 pp | 87.4% | +1.1 pp | 262/295 | 88.8% | 3 | 86.6% | +3.1 pp | 87.5% | +1.8 pp |
| Game lines, bot | 70/70 | 100.0% | 0 | 88.1% | +11.9 pp | 86.8% | +13.2 pp | 86.8% | +13.2 pp | 40/40 | 100.0% | 0 | 88.3% | +11.7 pp | 86.9% | +13.1 pp |
| Player props, bot | 639/720 | 88.8% | 5 | 86.0% | +2.7 pp | 88.1% | +0.5 pp | 87.4% | +1.1 pp | 226/252 | 89.7% | 2 | 86.6% | +3.1 pp | 87.5% | +1.8 pp |

SPORT

| Slice | TW hit/n | TW hit % | TW void | TW avg ask | TW hit−ask | TW avg model_p | TW hit−model | TW avg p_cal | TW hit−p_cal | UL hit/n | UL hit % | UL void | UL avg ask | UL hit−ask | UL avg model_p | UL hit−model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 536/612 | 87.6% | 6 | 86.2% | +1.7 pp | 88.4% | -0.5 pp | 87.6% | +0.3 pp | 184/209 | 88.0% | 3 | 86.7% | +2.1 pp | 87.6% | +0.7 pp |
| NFL | 218/231 | 94.4% | 0 | 86.2% | +8.8 pp | 86.7% | +7.7 pp | 86.7% | +7.7 pp | 122/130 | 93.8% | 0 | 87.1% | +8.1 pp | 87.1% | +7.6 pp |
| NBA bot | 518/589 | 87.9% | 5 | 86.2% | +1.7 pp | 88.4% | -0.5 pp | 87.6% | +0.3 pp | 167/188 | 88.8% | 2 | 86.7% | +2.1 pp | 87.6% | +0.7 pp |
| NFL bot | 191/201 | 95.0% | 0 | 86.2% | +8.8 pp | 86.7% | +7.7 pp | 86.7% | +7.7 pp | 99/104 | 95.2% | 0 | 87.1% | +8.1 pp | 87.1% | +7.6 pp |

FAMILY

| Slice | TW hit/n | TW hit % | TW void | TW avg ask | TW hit−ask | TW avg model_p | TW hit−model | TW avg p_cal | TW hit−p_cal | UL hit/n | UL hit % | UL void | UL avg ask | UL hit−ask | UL avg model_p | UL hit−model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA steals/blocks | 9/12 | 75.0% | 0 | 88.6% | -13.6 pp | 88.2% | -8.2 pp | 88.2% | -8.2 pp | 5/6 | 83.3% | 0 | 88.7% | -5.3 pp | 88.2% | -8.2 pp |
| NBA high-volume (PTS/REB/AST/PRA/3PT) | 482/555 | 86.8% | 6 | 86.1% | +1.2 pp | 88.5% | -1.3 pp | 87.7% | -0.5 pp | 153/177 | 86.4% | 3 | 86.3% | +0.8 pp | 87.7% | -0.6 pp |
| NFL stats | 188/201 | 93.5% | 0 | 85.8% | +8.5 pp | 86.6% | +7.1 pp | 86.6% | +7.1 pp | 104/112 | 92.9% | 0 | 86.8% | +7.6 pp | 87.1% | +6.8 pp |
| Game lines | 75/75 | 100.0% | 0 | 88.1% | +11.9 pp | 86.8% | +13.2 pp | 86.8% | +13.2 pp | 44/44 | 100.0% | 0 | 88.3% | +11.7 pp | 86.9% | +13.1 pp |

STAT

| Slice | TW hit/n | TW hit % | TW void | TW avg ask | TW hit−ask | TW avg model_p | TW hit−model | TW avg p_cal | TW hit−p_cal | UL hit/n | UL hit % | UL void | UL avg ask | UL hit−ask | UL avg model_p | UL hit−model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 49/62 | 79.0% | 2 | 85.0% | -6.0 pp | 86.0% | -6.9 pp | 86.0% | -6.9 pp | 20/24 | 83.3% | 1 | 86.2% | -2.9 pp | 86.2% | -2.9 pp |
| KXNBAAST | 68/76 | 89.5% | 0 | 88.9% | +0.5 pp | 90.9% | -1.4 pp | 89.7% | -0.2 pp | 17/20 | 85.0% | 0 | 88.5% | -3.5 pp | 89.4% | -4.4 pp |
| KXNBAPRA | 64/74 | 86.5% | 1 | 78.7% | +10.2 pp | 84.1% | +4.8 pp | 82.8% | +6.1 pp | 32/38 | 84.2% | 1 | 79.0% | +9.9 pp | 83.3% | +5.6 pp |
| KXNBAPTS | 87/107 | 81.3% | 3 | 83.7% | -1.9 pp | 87.3% | -5.6 pp | 86.6% | -4.9 pp | 25/32 | 78.1% | 1 | 84.9% | -7.5 pp | 87.6% | -10.2 pp |
| KXNBAREB | 214/236 | 90.7% | 0 | 88.2% | +2.5 pp | 89.9% | +0.8 pp | 89.1% | +1.6 pp | 59/63 | 93.7% | 0 | 88.5% | +5.1 pp | 89.1% | +4.5 pp |
| KXNBASPREAD | 14/14 | 100.0% | 0 | 87.5% | +12.5 pp | 86.5% | +13.5 pp | 86.5% | +13.5 pp | 7/7 | 100.0% | 0 | 87.6% | +12.4 pp | 86.5% | +13.5 pp |
| KXNBASTL | 9/12 | 75.0% | 0 | 88.6% | -13.6 pp | 88.2% | -8.2 pp | 88.2% | -8.2 pp | 5/6 | 83.3% | 0 | 88.7% | -5.3 pp | 88.2% | -8.2 pp |
| KXNBATEAMTOTAL | 19/19 | 100.0% | 0 | 88.3% | +11.7 pp | 86.6% | +13.4 pp | 86.6% | +13.4 pp | 12/12 | 100.0% | 0 | 89.0% | +11.0 pp | 87.1% | +12.9 pp |
| KXNBATOTAL | 12/12 | 100.0% | 0 | 87.1% | +12.9 pp | 85.8% | +14.2 pp | 85.8% | +14.2 pp | 7/7 | 100.0% | 0 | 87.6% | +12.4 pp | 85.8% | +14.2 pp |
| KXNFLGAME | 2/2 | 100.0% | 0 | 74.0% | +26.0 pp | 74.0% | +26.0 pp | 74.0% | +26.0 pp | 2/2 | 100.0% | 0 | 74.0% | +26.0 pp | 74.0% | +26.0 pp |
| KXNFLPASSCOMP | 4/4 | 100.0% | 0 | 87.0% | +13.0 pp | 87.0% | +13.0 pp | 87.0% | +13.0 pp | 2/2 | 100.0% | 0 | 87.0% | +13.0 pp | 87.0% | +13.0 pp |
| KXNFLPASSTDS | 3/4 | 75.0% | 0 | 86.0% | +14.0 pp | 86.0% | +14.0 pp | 86.0% | +14.0 pp | 2/3 | 66.7% | 0 | 86.0% | +14.0 pp | 86.0% | +14.0 pp |
| KXNFLPASSYDS | 19/20 | 95.0% | 0 | 86.1% | +13.9 pp | 85.4% | +14.6 pp | 85.4% | +14.6 pp | 13/14 | 92.9% | 0 | 87.6% | +12.4 pp | 86.7% | +13.3 pp |
| KXNFLREC | 48/53 | 90.6% | 0 | 85.5% | +4.9 pp | 87.2% | +3.0 pp | 87.2% | +3.0 pp | 23/25 | 92.0% | 0 | 86.5% | +5.2 pp | 87.5% | +4.2 pp |
| KXNFLRECYDS | 82/82 | 100.0% | 0 | 84.6% | +15.4 pp | 85.5% | +14.5 pp | 85.5% | +14.5 pp | 46/46 | 100.0% | 0 | 86.0% | +14.0 pp | 86.3% | +13.7 pp |
| KXNFLRSHYDS | 16/22 | 72.7% | 0 | 88.3% | -16.1 pp | 88.0% | -19.2 pp | 88.0% | -19.2 pp | 9/13 | 69.2% | 0 | 88.2% | -18.2 pp | 87.9% | -17.9 pp |
| KXNFLSPREAD | 9/9 | 100.0% | 0 | 88.2% | +11.8 pp | 87.0% | +13.0 pp | 87.0% | +13.0 pp | 6/6 | 100.0% | 0 | 88.7% | +11.3 pp | 87.0% | +13.0 pp |
| KXNFLTD | 16/16 | 100.0% | 0 | 89.6% | +10.4 pp | 88.8% | +11.2 pp | 88.8% | +11.2 pp | 9/9 | 100.0% | 0 | 89.7% | +10.3 pp | 88.8% | +11.2 pp |
| KXNFLTEAMTOTAL | 11/11 | 100.0% | 0 | 90.0% | +10.0 pp | 89.0% | +11.0 pp | 89.0% | +11.0 pp | 6/6 | 100.0% | 0 | 90.3% | +9.7 pp | 89.2% | +10.8 pp |
| KXNFLTOTAL | 8/8 | 100.0% | 0 | 89.1% | +10.9 pp | 88.4% | +11.6 pp | 88.4% | +11.6 pp | 4/4 | 100.0% | 0 | 89.2% | +10.7 pp | 88.9% | +11.1 pp |

PROV

| Slice | TW hit/n | TW hit % | TW void | TW avg ask | TW hit−ask | TW avg model_p | TW hit−model | TW avg p_cal | TW hit−p_cal | UL hit/n | UL hit % | UL void | UL avg ask | UL hit−ask | UL avg model_p | UL hit−model |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Modeled, has_model true | 80/84 | 95.2% | 0 | 91.7% | +3.6 pp | 93.2% | +2.0 pp | 93.2% | +2.0 pp | 28/29 | 96.6% | 0 | 92.1% | +4.5 pp | 93.5% | +3.1 pp |
| Modeled, model_p differs from ask, no has_model flag | 418/481 | 86.9% | 5 | 84.2% | +2.7 pp | 87.1% | -0.2 pp | 86.2% | +0.7 pp | 136/154 | 88.3% | 2 | 85.1% | +3.2 pp | 87.0% | +1.3 pp |
| has_model false, model_p shaded just under ask | 63/63 | 100.0% | 0 | 87.7% | +12.3 pp | 86.8% | +13.2 pp | 86.8% | +13.2 pp | 36/36 | 100.0% | 0 | 87.8% | +12.2 pp | 86.8% | +13.2 pp |
| Ask-copied, model_p equals side_ask | 118/131 | 90.1% | 0 | 88.3% | +1.8 pp | 88.3% | +1.8 pp | 88.3% | +1.8 pp | 71/79 | 89.9% | 0 | 88.2% | +1.7 pp | 88.2% | +1.7 pp |
| Unmodeled, model_p null | 30/31 | 96.8% | 0 | 91.0% | +5.8 pp | — | — | — | — | 30/31 | 96.8% | 0 | 91.0% | +5.8 pp | — | — |
| Manual, no model fields | 45/53 | 84.9% | 1 | — | — | — | — | — | — | 44/52 | 84.6% | 1 | — | — | — | — |
| Live-priced, live true | 15/18 | 83.3% | 0 | 88.2% | -4.9 pp | 88.2% | -4.9 pp | 88.2% | -4.9 pp | 15/18 | 83.3% | 0 | 88.2% | -4.9 pp | 88.2% | -4.9 pp |
| Pregame, live false | 314/344 | 91.3% | 0 | 86.3% | +5.0 pp | 87.6% | +3.7 pp | 87.5% | +3.8 pp | 157/172 | 91.3% | 0 | 85.6% | +5.6 pp | 86.8% | +4.5 pp |

No block markets were on these tickets. The steals/blocks family is steals only: 6 unique steal legs, 12 slots.

Provenance notes:

- `has_model` is present only on the Wave 4 tickets. Earlier waves have a model probability with no flag.
- Where `has_model` is false and `model_p` differs from the ask, the difference is a small shade under the ask: −0.005 on 40 slots, −0.010 on 11, −0.015 on 6, −0.020 on 5, −0.030 on 1. Those 63 slots are 54 game-line slots and 9 YES_PROT prop slots. They are ask-derived, not an independent model. All 63 hit.
- Ask-copied means `model_p` equals `side_ask`.
- Unmodeled means `model_p` is null. All 31 are on `D25W5_90PLUS`.
- Live-priced means `live` is true: 18 slots, all on Wave 3L / Wave 3 1000 tickets. 15 hit, 83.3%, average ask 88.2%.
- 37 unique bot legs have different provenance labels on different tickets, so the unique-leg provenance rows group a leg by the label on its occurrences and can overlap across labels. Ticket-weighted provenance does not have that overlap.

## Every ticket

| Tag | Ticker | Who | Realized | Stake | P&L | Legs | Hit / non-void | Miss | Void |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| D25_100 | NHEMDSHDI | bot | settled NO | $1.4976 | −$1.4976 | 10 | 9/10 | 1 | 0 |
| D25_250 | DZJ4H3ULJ | bot | settled NO | $1.4989 | −$1.4989 | 13 | 11/13 | 2 | 0 |
| D25_500 | KYMZRXOTW | bot | settled NO | $1.4983 | −$1.4983 | 15 | 14/15 | 1 | 0 |
| D25_1000 | GW2IWJQJC | bot | settled NO | $1.4990 | −$1.4990 | 17 | 16/17 | 1 | 0 |
| D25_50 | X4NDKKZB4 | bot | settled NO | $1.4991 | −$1.4991 | 8 | 7/8 | 1 | 0 |
| D25A_50 | NOIZBRI42 | bot | settled NO | $1.4998 | −$1.4998 | 19 | 18/19 | 1 | 0 |
| D25A_100 | JIFA7GHSS | bot | settled NO | $1.4910 | −$1.4910 | 34 | 29/33 | 4 | 1 |
| D25A_250 | ZWLFN64HD | bot | settled NO | $1.4856 | −$1.4856 | 47 | 41/46 | 5 | 1 |
| D25A_500 | RFVIQ4NPA | bot | settled NO | $1.4978 | −$1.4978 | 36 | 32/35 | 3 | 1 |
| D25B_100 | I4OLZJKMQ | bot | settled NO | $1.4895 | −$1.4895 | 45 | 39/44 | 5 | 1 |
| D25C_MAX | DUEBTRMRD | bot | settled NO | $1.4984 | −$1.4984 | 35 | 31/34 | 3 | 1 |
| D25B_50 | I42VGDYIK | bot | settled NO | $1.4967 | −$1.4967 | 30 | 26/30 | 4 | 0 |
| D25W3_100 | MM5WIIP3F | bot | settled NO | $0.9993 | −$0.9993 | 22 | 17/22 | 5 | 0 |
| D25W3_250 | L5ALDHBOF | bot | settled NO | $0.9909 | −$0.9909 | 25 | 22/25 | 3 | 0 |
| D25W3_500 | DR2AQNAWY | bot | settled NO | $0.9781 | −$0.9781 | 27 | 19/27 | 8 | 0 |
| D25W3L_250 | KK76DHMWI | bot | settled NO | $1.4590 | −$1.4590 | 33 | 26/33 | 7 | 0 |
| D25W3L_500 | AWLJOLPQK | bot | settled NO | $1.4266 | −$1.4266 | 33 | 26/33 | 7 | 0 |
| D25W3_1000 | STEJPPM3N | bot | settled NO | $1.4979 | −$1.4979 | 36 | 31/36 | 5 | 0 |
| D25W4_35 | G42UWZMCR | bot | settled NO | $2.4927 | −$2.4927 | 35 | 33/35 | 2 | 0 |
| D25W4_45 | E2I2NMAUR | bot | cash-out | $2.4881 | +$97.2495 | 45 | 44/45 | 1 | 0 |
| D25W4_50 | 6VW5SOIG5 | bot | settled NO | $2.4618 | −$2.4618 | 50 | 46/50 | 4 | 0 |
| D25W4_50_PROT | NSWF33GF5 | bot | settled NO | $21.0868 | −$21.0868 | 50 | 46/50 | 4 | 0 |
| D25W4_45_PROT | MZNGRATHN | bot | cash-out | $11.4466 | +$364.2675 | 45 | 44/45 | 1 | 0 |
| D25W4_35_PROT | WVSQVM7KR | bot | settled NO | $1.3559 | −$1.3559 | 35 | 33/35 | 2 | 0 |
| D25W5_90PLUS | PSPHSHSCH | bot | cash-out | $4.9840 | +$69.2790 | 50 | 49/50 | 1 | 0 |
| manual NDZJIZTZN | NDZJIZTZN | manual | settled NO | $24.9897 | −$24.9897 | 5 | 4/5 | 1 | 0 |
| manual 34LI2IMEF | 34LI2IMEF | manual | settled NO | $1.4764 | −$1.4764 | 35 | 29/34 | 5 | 1 |
| manual Y7QVJPQEZ | Y7QVJPQEZ | manual | settled NO | $29.9606 | −$29.9606 | 14 | 12/14 | 2 | 0 |

Every one of the 28 tickets has at least one missed leg at the final grade. The three cash-outs are wins only because they were sold before settlement.

## Every unique missed leg

33 unique missed legs, 89 missed slots. "Tickets" is how many tickets carried that leg. For the steal leg, all 3 were cash-outs, so it would have killed them at settlement and did not change the realized cash-out profit.

| Tickets | Leg | Side / tier | Final stat | side_ask | model_p | Why it missed | Root-cause tag |
|---:|---|---|---|---|---|---|---|
| 10 | Giannis Antetokounmpo 8+ rebounds | YES_PROT | 7 reb, 28 min | 0.90 | 0.940084 | One rebound short. MIA lost 85–131. | YES prop short; model above ask; reused on 10 tickets |
| 8 | Derrick Jones Jr. 8+ rebounds | NO_REG | 8 reb, 33 min | 0.85 (0.96 on D25A_250) | 0.858 | Landed exactly on 8. 8+ includes 8, so YES won. | Exact-line NO; model barely above ask |
| 4 | Bennett Stirtz 5+ points | YES_REG | 2 pts, 18 min, 1-7 FG | 0.79–0.80; manual has none | 0.843; manual none | Finished at 2. Also on manual NDZJIZTZN. | Low-minute bench scoring YES; model above ask |
| 4 | Charles Bassey 5+ points | YES_REG | 2 pts, 5 min | 0.75–0.76 | 0.8662 | 5 minutes, 2 points. Model 0.866 vs ask about 0.75. | Low-minute YES; model well above ask |
| 4 | Kenrich Williams 1+ threes | YES_REG | 0 threes, 0-3 3PT, 28 min | 0.76 | 0.7914 | No made three. | YES three short; model above ask |
| 4 | Kenrich Williams 5+ points (Protected) | YES_PROT | 2 pts, 28 min | 0.85 | 0.870866 | Finished at 2. Played 28 min, so protection did not apply. | YES prop short; protected is not a lower line |
| 3 | Aday Mara 2+ assists | YES_REG | 0 ast, 25 min | 0.65 | 0.736 | Zero assists. Model 0.736 vs ask 0.65. | YES assist short; model well above ask |
| 3 | Bennett Stirtz 1+ threes (Protected) | YES_PROT | 0 threes, 0-5 3PT, 18 min | 0.82 | 0.856574 | No made three. | Low-minute YES; model above ask |
| 3 | Bennett Stirtz 1+ threes | YES_REG | 0 threes, 18 min | 0.81 | 0.8566 | No made three. | Low-minute YES; model above ask |
| 3 | Bennett Stirtz 10+ PRA | YES_REG | 5 PRA (2+1+2), 18 min | 0.70 | 0.7913 | Finished at 5. | Low-minute YES; model well above ask |
| 3 | Bennett Stirtz 2+ rebounds | YES_REG | 1 reb, 18 min | 0.66 | 0.6929 | Finished at 1. | Low-minute YES |
| 3 | Bennett Stirtz 5+ points (Protected) | YES_PROT | 2 pts, 18 min | 0.80 | 0.843027 | Finished at 2. | Low-minute YES; model above ask |
| 3 | Davion Mitchell 4+ assists (Protected) | YES_PROT | 2 ast, 20 min | 0.95 | 0.911484 | Finished at 2. Model was below the 0.95 ask and still missed. | YES assist short; high ask |
| 3 | Derrick Jones Jr. 3+ steals | NO_REG | 3 stl, 33 min | 0.90 | 0.90 on the two 45-leg tickets; null on D25W5_90PLUS | Landed exactly on 3. All 3 tickets were cashed out. | Exact-line NO; ask-copied or no model |
| 3 | Jaxon Smith-Njigba 9+ receptions | NO_REG | 9 rec, 11 targets | 0.73 | 0.8185 | Landed exactly on 9. | Exact-line NO; model above ask |
| 3 | Kenrich Williams 5+ points | YES_REG | 2 pts, 28 min | 0.84 | 0.8709 | Finished at 2. | YES prop short; model above ask |
| 3 | Klay Thompson 10+ PRA (Protected) | YES_PROT | 6 PRA (2+2+2), 19 min | 0.87–0.88 | 0.881463 | Finished at 6. MIA lost 85–131. | Blowout / reduced minutes YES |
| 3 | Klay Thompson 2+ threes (Protected) | YES_PROT | 0 threes, 0-4 3PT, 19 min | 0.85 | 0.848681 | No made three. | Blowout / reduced minutes YES |
| 2 | Emanuel Wilson 100+ rushing yards | NO_REG | 113 rush yds, 24 carries | 0.91 | 0.91 | Went past 100. | NO exceeded; ask-copied, has_model false |
| 2 | Emanuel Wilson 90+ rushing yards | NO_REG | 113 rush yds | 0.87 | 0.87 | Went past 90. | NO exceeded; ask-copied, has_model false |
| 2 | Kyren Williams 5+ receptions | NO_REG | 6 rec, 9 targets | 0.86 | 0.86 | 6 receptions, past 5. | NO exceeded; ask-copied, has_model false |
| 2 | Nikola Jokic 14+ assists | NO_REG | 14 ast, 36 min | 0.91 | 0.91 | Landed exactly on 14. | Exact-line NO; ask-copied, has_model false |
| 1 | Bennett Stirtz 10+ PRA (Protected) | YES_PROT | 5 PRA, 18 min | none recorded | none | Manual 34LI2IMEF. Finished at 5. | Manual, no model |
| 1 | Isaiah Hartenstein 20+ PRA (Protected) | YES_PROT | 19 PRA (8+9+2), 32 min | none recorded | none | One short. | Manual, no model; one short |
| 1 | James Cook III 60+ rushing yards (Protected) | YES_PROT | 56 rush yds | none recorded | none | Four yards short. | Manual, no model |
| 1 | Jaylen Brown 25+ PRA (Protected) | YES_PROT | 18 PRA (12+3+3), 26 min | none recorded | none | Finished at 18. | Manual, no model |
| 1 | Jaylen Brown 4+ rebounds | YES_REG | 3 reb, 26 min | 0.93 | 0.93 | One short. Live-priced. | Live-priced ask copy |
| 1 | Josh Allen 30+ rushing yards | YES_REG | 25 rush yds, 4 carries | 0.84 | 0.84 | Finished at 25. Live-priced. | Live-priced ask copy |
| 1 | Matthew Stafford 1+ passing TDs (Protected) | YES_PROT | 0 pass TD, 2 INT | none recorded | none | Manual Y7QVJPQEZ. | Manual, no model |
| 1 | Paul George 10+ points (Protected) | YES_PROT | 6 pts, 25 min | 0.94 | 0.903986 | Finished at 6. Model below the ask. | YES prop short |
| 1 | Sam Darnold 175+ passing yards (Protected) | YES_PROT | 173 pass yds | none recorded | none | Two yards short. | Manual, no model; near miss on the line |
| 1 | Stephen Curry 30+ PRA (Protected) | YES_PROT | 28 PRA (23+3+2), 30 min | none recorded | none | Two short. Still unfinalized on Kalshi; graded from ESPN. | Manual, no model |
| 1 | Ziaire Williams 5+ points | YES_REG | 4 pts, 19 min | 0.88 | 0.88 | One short. Live-priced. | Live-priced ask copy |

Ticket lists for the reused misses:

- Giannis 8+ rebounds YES Protected, 10: D25_100, D25_250, D25_500, D25_1000, D25_50, D25A_100, D25A_250, D25B_100, D25C_MAX, D25B_50.
- Derrick Jones Jr. 8+ rebounds NO, 8: D25A_250, D25W3_500, D25W3L_500, D25W3_1000, D25W4_35, D25W4_50, D25W4_50_PROT, D25W4_35_PROT.
- Derrick Jones Jr. 3+ steals NO, 3 cash-outs: D25W4_45, D25W4_45_PROT, D25W5_90PLUS.

Bennett Stirtz missed on seven distinct markets: 5+ points, 5+ points Protected, 1+ threes, 1+ threes Protected, 2+ rebounds, 10+ PRA, and 10+ PRA Protected (the last only on manual 34LI2IMEF). He played 18 minutes off the bench: 2 points, 1 rebound, 2 assists, 1-7 FG, 0-5 from three.

Of the 7 unique NO misses, 4 landed exactly on the inclusive line: Derrick Jones Jr. 3 steals, Derrick Jones Jr. 8 rebounds, Nikola Jokic 14 assists, Jaxon Smith-Njigba 9 receptions. The other 3 went past the line: Emanuel Wilson 113 rushing yards against 90+ and 100+, and Kyren Williams 6 receptions against 5+.

Of the 33 unique misses, 14 had model_p above the side ask, 4 had model_p below the ask, 8 had model_p equal to the ask, and 7 had no model or no ask (the manual legs, plus the steal leg on D25W5_90PLUS, which has a recorded ask of 0.90 and a null model).

Misses by game, unique legs: OKC@MIN 12, LAR@SEA 6, MIA@BOS 5, DEN@GSW 5, PHI@LAL 3, BUF@DEN 2. No game-line leg missed. No SA@NY or GB@CHI leg is in this set.

Final scores used: NY 91, SA 93; BOS 131, MIA 85; LAL 104, PHI 126; MIN 107, OKC 114; GS 108, DEN 116; CHI 21, GB 19; DEN 20, BUF 24; SEA 20, LAR 13. All STATUS_FINAL.

## Dec 26 takeaways ($5 per slip)

These are selection and pricing findings. A $5 stake does not change which legs miss. They are one slate, so confidence is limited where the sample is small.

1. **YES player props are the weak side.** Ticket-weighted YES_REG props hit 108/138 = 78.3% against an average ask of 81.0% and an average model of 83.9%. YES_PROT props hit 181/218 = 83.0% against an average ask of 88.0% and an average model of 89.1%. NO_REG props hit 390/412 = 94.7% against an average ask of 86.9%. Unique-leg YES_PROT is closer to its ask (85.7% vs 88.5%), because the YES_PROT misses were reused. Confidence: moderate. One day, but the direction is the same ticket-weighted and unique.

2. **Do not treat Protected as a safer stat line.** Protected only fair-prices an early exit. Curry played 30 minutes and finished at 28 PRA, so his protected 30+ PRA YES still lost. Kenrich Williams played 28 minutes and finished at 2 points, so his protected 5+ points YES still lost. Confidence: high on the rule text and these box scores.

3. **Stop copying one missed YES prop across many tickets.** Giannis 8+ rebounds YES Protected missed on 10 tickets. Derrick Jones Jr. 8+ rebounds NO missed on 8. The steal NO sat on all 3 cash-outs. A per-leg reuse cap would have limited how many tickets one miss could kill. It would not have saved a ticket that also had another miss. Confidence: high that reuse multiplied the damage; moderate that a cap is the right Dec 26 control, because some of those tickets had other misses too.

4. **NO on an inclusive N+ loses when the stat lands exactly on N.** Four of the 7 unique NO misses were exact landings: 3 steals, 8 rebounds, 14 assists, 9 receptions. The steal leg is the one that would have wiped the three cash-outs. A discrete check that prices the chance of landing exactly on N, especially for steals and other low counts, would have flagged those NO legs. This is not a recommendation to widen tails, and it is not a leg-level `p_cal > ask` gate. Confidence: high on the settlement rule; moderate that an exact-line check would have kept these legs off, because the recorded model on the steal NO was the 0.90 ask itself.

5. **Ask-copied legs had no independent estimate, and several of the NO misses were ask copies.** Emanuel Wilson 90+ and 100+ rushing yards NO, Kyren Williams 5+ receptions NO, and Jokic 14+ assists NO all had `model_p` equal to the side ask and `has_model` false. The steal NO was the same on the two 45-leg tickets, and null on the 50-leg ticket. Ask-copied slots as a group hit 118/131 = 90.1% against an 88.3% ask, so the group was not bad overall. The problem is that a copied ask cannot disagree with the market on an exact-line or workload risk. Confidence: moderate.

6. **Low-minute and bench YES props missed together.** Bennett Stirtz, 18 minutes, accounts for misses on seven markets. Charles Bassey played 5 minutes and scored 2. Klay Thompson played 19 minutes in a 46-point Miami loss. A minutes or role check before a YES on a low counting line would have caught these. Confidence: moderate. The minutes are verified; whether a minutes filter would have been available before tip is not checked here.

7. **Game lines went 75/75.** Spreads, totals, team totals, and moneylines all hit, ticket-weighted and unique. That is one slate. It is not evidence to drop props entirely, and it is not a reason to change the NCAAB totals tail. Confidence: high that none missed on Dec 25; low that this repeats.

8. **Steals are a small sample and the miss was the exact line.** Steals hit 9/12 slots and 5/6 unique legs. The only missed steal leg was Derrick Jones Jr. finishing on exactly 3. Confidence: low for a steals-specific penalty beyond the exact-line issue.

9. **NFL rushing yards underperformed.** Rushing yards hit 16/22 slots = 72.7% and 9/13 unique = 69.2%, against asks around 88%. The misses are Emanuel Wilson NO twice, Josh Allen 30+ YES, and James Cook 60+ YES Protected. Confidence: low to moderate, small count.

10. **Live-priced legs hit 15/18 = 83.3% against an 88.2% ask.** The misses include Ziaire Williams 5+ points, Jaylen Brown 4+ rebounds, and Josh Allen 30+ rushing yards, all with model equal to ask. Confidence: low, 18 slots.

11. **Manual tickets had no model fields and lost $56.4267 on $56.4267 staked.** Their legs hit 45/53 = 84.9%. They are not a calibration sample for the bot model. Confidence: high on the dollars.

Not recommended, per MR-40: widening NCAAB totals tails, or a leg-level `p_cal > ask` gate.

## Confidence summary

- High: ticket count, stakes, realized P&L, cash-out amounts, live cash <redacted>, 0 ungraded legs, the box-score grades, and the inclusive N+ rule.
- Low: the source of the extra $23.8717.
- Moderate: the Dec 26 selection takeaways, because they come from one slate.
