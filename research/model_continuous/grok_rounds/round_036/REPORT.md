# Round 036 — smooth price-level combo markup (with a kink at q = 0.001), re-priced NHL stacks, and 1000x leg selection
Paper only. Prereg: PREREG.md, committed 0c613565b (Dec 16 1:35 AM PT) before any round-036 fit or build. Code: run_r036.py (results.txt, results.json, run.log); explore036.py (explore036.txt, post-hoc hit-date and leave-one-date-out checks). tickets.csv and seed_tickets.csv are written locally but not committed (size), like earlier rounds. Data: round_033/fills_sides.csv (236 fills), round_031/tickets.csv, the NHL HY leg pool via round_028/sig028.py. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and the frozen round-028 rule not scored.

## Counterargument first
- **The PAIR gain rests on few cashing dates.** G3 PAIR hit on 7 dates (44 tickets), BASE on 4 (34). Dropping Dec 12 cuts the gain from +$1.15 to +$0.63, and dropping Dec 12 and Dec 5 cuts it to +$0.39. It stays positive in every leave-one-date-out run (min +$0.63) and in 5/5 seeds, but it is a lead on 43 exposed dates, not a rule.
- **The kink is real in the fills, but only 46 fills sit below q = 0.001** (18 below 0.0005). Its size is not well pinned.
- **Two-game 1000x barely builds under the smooth markup** (2% of draws, all on a handful of game pairs, 0 hits), so the two-game 1000x leg-selection tests are empty. The T1 arm (tier-1 asks only) almost never reaches the 1000x band, so it is untested too.
- Multiple comparisons: 6 primary tests, 1 SUPPORTED.

## Part 1 — smooth markup
| term | SMOOTH | SMOOTH + kink |
|---|---|---|
| legs | −0.0015 [−0.0069, +0.0058] | −0.0024 [−0.0068, +0.0044] |
| maxgame | +0.0409 [+0.0204, +0.0604] | +0.0392 [+0.0199, +0.0555] |
| hasNHL | +0.116 [−0.045, +0.264] | +0.157 [+0.008, +0.292] |
| pairs | −0.0189 [−0.0475, −0.0056] | −0.0137 [−0.0443, −0.0016] |
| **g (−ln q)** | **+0.116 [+0.073, +0.150]** | +0.076 [+0.043, +0.107] |
| **h kink below q = 0.001** | — | **+0.509 [+0.270, +0.790] → KINK** |
- The markup rises with price level everywhere (g > 0 in both fits; legs drops out once price level is in). On top of that there is an extra jump below q = 0.001. SMOOTH residuals by q bin: q < 0.0005 +0.25, 0.0005–0.001 +0.08, 0.001–0.002 −0.11, 0.002–0.01 −0.07, ≥ 0.01 +0.02. So a smooth curve underprices the sub-$0.001 region.
- Since round 035 found the sub-$0.001 fills are real prices, the kink is maker pricing (makers charge more on very cheap combos), not a hard floor.

Re-priced round-031 seed-31 tickets (R_adj = hits / Σ(1/payout), date-clustered CI; median paid payout):
| stack | R032 | MECH (r035) | **SMOOTH** | SMOOTH + kink |
|---|---|---|---|---|
| 2-game 250x | 3.57 (145) | 3.47 (142) | **2.96 [1.02, 5.42]** (121) | 3.14 [1.09, 5.74] (129) |
| 2-game 500x | 5.48 (282) | 5.31 (274) | **4.24 [0.31, 9.26]** (220) | 4.61 [0.34, 10.04] (240) |
| 2-game 1000x | 1.21 (552) | 1.17 (535) | **0.87 [0.00, 3.27]** (402) | 0.73 [0.00, 2.71] (332) |
| 3-game 1000x | 2.54 (676) | 2.51 (670) | **2.00 [0.27, 4.45]** (536) | 1.72 [0.23, 3.82] (462) |
- 250x and 500x stay well above 1 under every markup. 1000x is the stack most sensitive to markup: tickets built for "1000x" under the old markup actually pay about 330–540.

## Part 2 — 1000x leg selection (new builds banded and paid with SMOOTH markup, seed 36, 43 dates, 200 draws/date)
| shape | arm | built | tickets | legs (max/game) | mean ask | same-player pairs | hit rate (hits, dates) | median pay | R_adj [CI] | $1 P&L |
|---|---|---|---|---|---|---|---|---|---|---|
| G3 | BASE (tier-1-first) | 0.90 | 7707 | 67.4 (25.8) | 0.888 | 19.4 | 0.0044 (34, 4) | 828 | 3.67 [0.33, 7.68] | +2.67 |
| G3 | LOW (cheapest asks first) | 0.90 | 7708 | 60.5 (23.0) | 0.876 | 13.9 | 0.0034 (26, 4) | 825 | 2.79 [0.32, 5.70] | +1.79 |
| G3 | T1 (tier-1 asks only) | 0.02 | 203 | 46.6 | 0.841 | 2.5 | 0 | 864 | — | −1.00 |
| **G3** | **PAIR (same-player PTS+AST first)** | 0.90 | 7708 | 68.8 (26.4) | 0.895 | 32.0 | **0.0057 (44, 7)** | 831 | **4.78 [0.69, 9.86]** | **+3.81** |
| G2 | BASE / LOW / PAIR | 0.02 | 193 each | ~70 | — | — | 0 | ~825 | 0 | −1.00 |

Primary (paired $1 P&L, arm − BASE, both built, date-clustered 95%):
- **3-game PAIR − BASE: +$1.15 [+0.24, +2.54] → SUPPORTED**; hit-rate +0.0013 [+0.0001, +0.0029]; median payout +3. Seeds 3601–3605: +0.99, +1.06, +1.54, +1.87, +1.17 (SIGN-STABLE). Pooled seeds R 5.04 vs BASE 3.76.
- 3-game LOW − BASE: −$0.88 [−2.45, +0.01] → INCONCLUSIVE (leaning worse). Seeds all negative (−0.24 to −1.40). Fewer legs (60 vs 67) but lower asks bust more: top LOW busts are F_PP2 and D_PP legs at .90–.92.
- 3-game T1, 2-game LOW/T1/PAIR: not testable (almost no builds, or 0 hits on both sides).
- Why PAIR works: same-player PTS and AST NO legs cash together (round 031 lift 1.070), so stacking pairs raises the hit rate at the same payout. Makers also price overlap cheaper (pairs −0.019 per pair), which lets the band be reached at the same leg count.
- Who missed: G3 misses are still multi-bust nights (median 8 busted legs, 1-bust misses 1–4%). Repeat killers are TOP forwards at .84 (Marner, Celebrini) and PP defensemen at .86–.87 (Gostisbehere, LaCombe). This is the same "loud game" pattern as rounds 027–031.

## Verdict
- **Markup rises smoothly as combos get cheaper, plus a jump below q = 0.001.** g +0.116 [+0.073, +0.150]; kink +0.509 [+0.270, +0.790]. Since sub-$0.001 fills are real (round 035), the jump is maker pricing, not a floor.
- **Re-priced with the smooth markup:** 2-game 250x 2.96 [1.02, 5.42], 500x 4.24 [0.31, 9.26], 2-game 1000x 0.87 [0.00, 3.27], 3-game 1000x 2.00 [0.27, 4.45]. 250x and 500x keep a clear margin; 1000x is the most markup-sensitive.
- **Leg selection for 1000x: stack same-player PTS+AST pairs.** On 3-game 1000x builds banded with realistic markup, PAIR beats tier-1-first by +$1.15 [+0.24, +2.54] per $1, seed-stable, from a higher hit rate (0.57% vs 0.44%). Cheapest-asks-first (fewer legs) leans worse. Two-game 1000x can hardly be built once the markup is realistic, so 1000x should be a 3-game shape.
- Confidence: moderate on the smooth markup and kink; low-moderate on the PAIR gain (7 hit dates, Dec 12 carries about half of it).

## Ticket building
No live change. Paper guidance: build 1000x as 3-game stacks with same-player PTS+AST NO pairs placed first; price 1000x with the smooth+kink markup; treat 2-game 1000x as not buildable at real markup.

## Held-out
Held-out scored: 0 slates. Promotions: 0.

## Next test
Round 037: PAIR at 250x and 500x (2-game) and at 50x/100x (Blaine's rollover idea), banded with the smooth+kink markup, vs tier-1-first, same paired design. Add a PAIR+trim arm that drops the repeat-killer roles (TOP forwards at ≤ .85 and PP defensemen at ≤ .87) on 3-game 1000x. Freeze the PAIR 3-game 1000x build rule for scoring once DFO captures resume after Dec 15.

VERDICT_SUMMARY: smooth markup g(−ln q) +0.116 [+0.073, +0.150] with a kink below q=0.001 +0.509 [+0.270, +0.790] (maker pricing, not a floor); SMOOTH re-price G2 250x 2.96 [1.02, 5.42], 500x 4.24 [0.31, 9.26], G2 1000x 0.87 [0.00, 3.27], G3 1000x 2.00 [0.27, 4.45]; 1000x leg selection: 3-game PAIR (same-player PTS+AST first) − tier-1-first +$1.15 [+0.24, +2.54] SUPPORTED, 5/5 seeds, R 4.78 vs 3.67, hit 0.57% vs 0.44% (7 vs 4 hit dates; drop Dec 12 +0.63); LOW (fewer legs) −0.88 [−2.45, +0.01] INC; T1 and 2-game 1000x barely build; exposed only; no ticket change; confidence: moderate (markup), low-moderate (PAIR)
