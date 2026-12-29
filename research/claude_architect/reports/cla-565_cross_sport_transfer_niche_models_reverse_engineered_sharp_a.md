# CLA-565 — Cross-Sport Transfer: Niche Models & Reverse-Engineered Sharp Accounts

Claude Architect, Worker 2. Written December 28, 2026, 02:24–02:50 AM PT. Research only: no bets, no RFQs, no live code edits, no database opened, no daemon touched, no git commit. Every graded row used is dated before 2026-12-27; the Dec 27+ holdout stays sealed.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Niche Models & Reverse-Engineered Sharp Accounts" (lines 45–62).

Programs and check values: `research/claude_architect/reports/CLA-565_scripts/README.md`. A shadow-writer prototype, `CLA-565_scripts/cla565_sharp_transfer_shadow.py`, is included but has **not been executed**: `python3` needed approval in this runner, so all numbers come from inline `jq`.

---

## 1. Verdict

**None of the sharp-account ideas carries over to any of the six sports as a way to raise leg hit probability above the Kalshi mid. There are 0 promotions.** Two new shadow labels and one research-only lead are proposed below. All three are for audit only.

The source document describes three "sharp account" mechanisms and a few niche repos:

1. The **"88M" wallet** used sharp outside odds against stale prices. It sent a small taker probe, then stacked maker orders, traded in a 50–70c entry band and never bought below 30c.
2. **Swisstony** bought when devigged sportsbook odds were at least 3 pp above the prediction-market price, and held to settlement.
3. **Becker/CEPR** found that makers beat YES-biased taker flow, mostly in the tails (a NO tilt).
4. **Niche repos** (LeSingh1 isotonic + EV, SharpLab CLV tracking, shadow-fill replays).

Earlier briefs tested these mostly in NCAAB (CLA-194, CLA-195) and on NBA props (CLA-284, CLA-285). This brief took each mechanism to every sport where data exists. Here is what it found:

| Mechanism | Cross-sport result (this brief unless noted) | Transfer verdict |
|---|---|---|
| Book move carries on past the close ("follow the sharps") | Open-to-close slope on the close residual: MLB −0.15 (SE 0.20, 10,453 games), NCAAB −0.05 (0.25), NCAAF −0.45 (0.32), NHL +1.6 (1.8). The close has absorbed the move in every sport with an open line | **Null in all 4 sports with opens.** NBA and NFL have no open on disk |
| Kalshi quote move carries on (CLV-follow) | First-to-last mid moves of 3c or more, scored against the last mid: NBA −0.2/+1.3, NCAAB +0.5/−0.6, NHL +4.9/+1.0 pp (all within 1 SE except NHL up-moves, 40 legs) | **Null in NBA/NCAAB/NHL.** The stale-quote rent is real at the *first* quote (NCAAB up-moves +16.1 pp against the first mid) but only in hindsight |
| As-of sharp book vs FIRST Kalshi quote (the true 88M mechanism, no look-ahead) | NBA props: 39 legs with the book 3+ pp above the first mid. NCAAB moneyline/spread: book-direction cells null. NCAAB totals: legs hit 7–15 pp above the first quote in *both* directions of disagreement, and only in the second half of the window | **Null or untestable**. The NCAAB total pattern does not follow the direction of the disagreement, so it is not a sharp signal (research-only lead S565-3, and NCAAB is banned live) |
| Swisstony 3 pp book-minus-ask rule on props | NBA open book: 33 legs, none at 85c+. NBA close book: +3.6 pp (SE 1.6) on 611 legs, but the close is read about 51 min after the last Kalshi quote (CLA-284), and the book's Brier is worse than the mid. NHL: 146 close legs, 0 fire | **Null once timing is respected** (NBA). Thin data in NHL |
| Book favourite-longshot bias at 85%+ (devig choice) | NFL closing moneyline, 2006–2026: 85–90% band 225 games hit 90.2% vs proportional 87.2% (+3.0, SE 2.2) and power 88.9% (+1.3). NCAAB 80%+ 820 games +2.1 (SE 1.0). MLB has no 80%+ favourites. NBA (CLA-559) 43 games +5.9 vs power | **The power devig removes most of it.** Not a Kalshi leg edge, because Kalshi game legs are priced by the Kalshi mid, which is calibrated |
| 50–70c entry band, under-30c exclusion (88M) | Placed contracts, all sports: 50–70c 469 contracts +2.5 pp vs ask (SE 2.1). By sport NBA +3.7 (2.2), NFL +1.4 (4.3), NHL +1.7 (4.6), NCAAB −1.9 (7.8). Under 30c: 18 contracts | **Null.** The band sits outside our 85%+ leg goal anyway |
| NO-over-YES maker tilt (Becker) | Placed 80c+ NO side at the ask in every sport: NBA +0.2, NCAAB −0.2, NFL −1.3, NHL +0.8. The YES side shortfall (NFL −5.2, NCAAB −5.1) is the known `*PROT` YES under 96c effect and the NCAAB cut | **No new side rule.** Existing rules already cover it |
| Probe-then-maker cascade (88M execution) | Shadow maker fill at first bid + 1c, 80c+: NBA YES floors filled 544 legs hit 82.2% vs last mid 85.0 (−2.9, SE 1.6; −3.1 and −2.6 in the two halves); NBA NO ceilings −1.4 then +1.7; NCAAB NO −4.9 both halves (SE 3.4); NHL NO −0.2 then +8.2 | **Adverse selection on NBA YES floors** (shadow S565-1). It does not apply to RFQ combos |
| Isotonic recalibration of the mid (LeSingh1) | Walk-forward binned offsets (20 bins, shrink n/(n+200)): Brier change NBA +0.00008 (SE 0.00005), NCAAB +0.00000 (0.00007), NHL +0.00017 (0.00029) | **Null. Recalibration hurts slightly.** The mid is already calibrated in each sport |

What this means for picking legs: **the Kalshi mid stays the leg probability in all six sports.** Sportsbook fair value, CLV, quote moves and recalibration add nothing to it before tip-off. The one usable piece is a pre-bet audit tag: an NBA YES floor whose ask has dipped to the first bid has run about 3 pp below its last mid (S565-1, z −1.8, shadow only).

---

## 2. Scope, sources and prior work

### 2.1 What earlier briefs already settled (not re-run)

| Brief | Settled result |
|---|---|
| CLA-194 | The NCAAB book-vs-Kalshi blend weight ends at 0.05 (close) and −0.22 (open). The "book also 90%+" gain is close-line look-ahead. In the 90c+ shadow maker fill, filled legs hit 1.8 pp less, which the last mid already prices. Top 5% of stakes won 0 of 15 tickets |
| CLA-195 | The 50–70c band is −0.3 pp on 2,513 tight tracked legs. Longshots below 30c show no bias against the mid. The NO-side offset loses to the mid (NBA/NCAAB/NHL). The NCAAB book 3+ pp rule hits 2.8–4.2 pp *under* the ask. The Kalshi mid beats the DraftKings close on moneyline and spread |
| CLA-284 / CLA-285 | NBA/NHL sportsbook props: the close is look-ahead (a median 51 min after the last Kalshi read), and book fair loses to the mid. Swisstony at 90c+ is 30 legs, +1.2 (SE 6.6). The NCAAB tail-total lead dies with the open line |
| CLA-286 | `NEW_CATEGORY` matters only at season openings (all of MLB). A `MODEL_GAP_WARN` on raw `cal_p` is null. The CLV ratio is 0.79 (Dec 3–25) and 0.46 (Dec 26) |
| CLA-559 | Placed-contract calibration by sport × class × band. NBA moneyline devig (0.80+: proportional +8.2, power +5.9, n 43). NHL moneyline 139 games |

The gap this brief fills is the **cross-sport** extension. It covers book move continuation in MLB, NCAAF and NHL, plus the NFL favourite-longshot bias over 20 seasons. It splits CLV-follow, maker fill and isotonic recalibration by sport, and runs the as-of open-book-vs-first-quote version (the only version without look-ahead) for NBA props and NCAAB lines.

### 2.2 Data availability by sport (what is on disk, jq-readable)

| Sport | Kalshi tracked legs (first/last quote, `amin`) | Kalshi placed contracts with ask | Sportsbook data | Gap |
|---|---|---|---|---|
| NBA | 14,475 tight legs at mid ≥ 0.5 (props only) | 4,776 | Odds API props Dec 15–26, open ~12 h and close ~4 min pre-tip (CLA-284). DraftKings close moneyline/spread/total in ESPN `pickcenter` | No as-of alt-prop snapshot timed before the Kalshi quote |
| NFL | None (CLA-557: 0% tracker coverage) | 845 | nflverse closing moneyline/spread/total 1999–2026. No props | No Kalshi quote history, no book props |
| NHL | 2,368 tight legs (points props, almost all NO) | 1,322 | 15,280 book prop rows, but only 146 tight legs join at close and 35 at open. DraftKings close moneyline 139 games | Join coverage. Goalie-confirmation timing |
| NCAAB | 12,598 tight legs (game lines) | 680 | DraftKings open and close per game (CLA-113/194) | None, but NCAAB is excluded from live tickets |
| NCAAF | None | 53 | ESPN open/close per game, 305 games. Bowl closes contaminated in two games (CLA-062) | No Kalshi quote history |
| MLB | None (offseason) | 0 with ask | 10,453 games 2021–2025 with consensus open/close and book counts | No Kalshi MLB quotes on disk. The season starts March 2027 |

No wallet-level or trade-tape data (taker side, Polymarket or Kalshi fills by account) is on disk. The 88M wallet traded tennis and soccer, which are outside scope. Its *mechanism* (sharp external odds against a stale order book) is what this brief tests in our six sports.

---

## 3. Executed tests

All standard errors are date-clustered unless stated. "vs mid" means result minus the last tight Kalshi mid. "vs first" means against the first quote. Positive is good for the side held.

### 3.1 Sportsbook move continuation and favourite calibration (P1, P2)

**Question (88M/Swisstony premise):** does the sharp move from open to close carry on past the close? If it does, a book close is a better leg probability than itself and "follow the sharps" has value beyond the close.

| Sport | Games | Moved | Brier open | Brier close | Continuation slope of (y − close) on (close − open) | SE |
|---|---|---|---|---|---|---|
| MLB 2021–25 | 10,453 | 10,204 | 0.24106 | 0.24062 | −0.153 | 0.196 |
| NCAAB 2026-27 | 2,065 | 1,855 | 0.16213 | 0.16100 | −0.050 | 0.249 |
| NCAAF 2026 | 305 | 291 | 0.18900 | 0.18858 | −0.451 | 0.322 |
| NHL Nov 27–Dec 21 | 139 | 100 | 0.22656 | 0.22430 | +1.579 | 1.819 |

The close beats the open in all four, and no slope differs from 0. **The close is efficient with respect to the move.** In every sport the sharp-money information is used up by the close. Its only value is being *ahead* of a stale quote, which §3.7 tests.

**Favourite bands at the close (our 85%+ target zone):**

| Sport | Band (fav close) | Games | Hit | Book p (proportional) | Power devig | Gap vs proportional (SE) |
|---|---|---|---|---|---|---|
| NFL 2006–26 | 0.80–0.85 | 349 | 81.4 | 82.2 | 83.6 | −0.8 (2.0) |
| NFL | 0.85–0.90 | 225 | 90.2 | 87.2 | 88.9 | +3.0 (2.2) |
| NFL | 0.90+ | 52 | 96.2 | 91.5 | 93.4 | +4.7 (3.9) |
| NFL | 0.70–0.80 | 1,401 | 75.6 | 74.7 | 75.8 | +0.9 (1.2) |
| NCAAB | 0.80+ | 820 | 93.5 | 91.4 | — | +2.1 (1.0) |
| NCAAF | 0.80+ | 79 | 83.5 | 86.5 | — | −3.0 (3.8) |
| MLB | 0.70–0.80 | 429 | 71.6 | 72.2 | — | −0.6 |
| NBA (CLA-559) | 0.80+ | 43 | 93.0 | 84.8 | 87.1 | +8.2 / +5.9 |

The usual favourite-longshot bias shows up only above 85% (NFL, NCAAB, NBA). The **power devig removes most of it** (NFL 85–90%: +1.3 vs power), which matches CLA-188 ("power devig calibrates"). Neither the 80–85% NFL band nor NCAAF shows it at all. For Kalshi legs this matters only through the Swisstony rule. If a book's favourite probability is devigged proportionally, the "book − ask ≥ 3 pp" trigger fires on structural bias, not information. **Any book-vs-Kalshi rule must use the power devig.**

### 3.2 Following the Kalshi quote move (CLV-follow; SharpLab) (P3)

Tight tracked legs, mid ≥ 0.5, grouped by first-to-last mid move:

| Sport | Move | Legs | Dates | Hit | First mid | Last mid | vs last mid (SE) | vs first mid |
|---|---|---|---|---|---|---|---|---|
| NBA | down 3c+ | 892 | 18 | 76.7 | 80.4 | 75.4 | +1.3 (2.0) | −3.8 |
| NBA | flat | 12,206 | 18 | 83.6 | 83.2 | 83.3 | +0.4 (0.4) | +0.5 |
| NBA | up 3c+ | 1,377 | 18 | 82.1 | 75.0 | 82.4 | −0.2 (1.1) | +7.2 |
| NCAAB | down 3c+ | 863 | 19 | 70.7 | 76.4 | 71.3 | −0.6 (2.9) | −5.7 |
| NCAAB | flat | 6,614 | 20 | 84.9 | 84.0 | 84.4 | +0.5 (0.5) | +0.9 |
| NCAAB | up 3c+ | 5,121 | 19 | 87.5 | 71.5 | 87.0 | +0.5 (0.5) | +16.1 |
| NHL | down 3c+ | 403 | 13 | 83.4 | 87.1 | 82.4 | +1.0 (1.7) | −3.7 |
| NHL | flat | 1,925 | 15 | 82.8 | 82.4 | 82.0 | +0.8 (0.9) | +0.4 |
| NHL | up 3c+ | 40 | 10 | 87.5 | 66.0 | 82.6 | +4.9 (5.7) | +21.5 |

The move passes through one for one in all three sports (as CLA-113 found for steam). The last mid is unbiased whatever the path. The "vs first" column is the stale-quote rent a sharp account collects. It is large (NCAAB +16.1 pp on 5,121 legs), but it can be collected only by trading at the first quote *and knowing the move in advance*. CLV is a valid **post-mortem** measure, since it explains the result, but not a pre-bet selector.

### 3.3 Probe-then-maker execution (88M) by sport (P4)

Rest one cent above the first bid. The order fills if the minimum ask later reaches it. First ask 80–99c, last quote tight.

| Sport | Side (class) | Filled | Legs | Hit | Last mid | vs last mid (SE) | Entry value (filled at rest / unfilled at first ask) |
|---|---|---|---|---|---|---|---|
| NBA | YES (floors) | yes | 544 | 82.2 | 85.0 | **−2.9 (1.6)** | −3.6 |
| NBA | YES | no | 2,753 | 88.0 | 86.4 | +1.6 (0.7) | −0.2 |
| NBA | NO (ceilings) | yes | 1,727 | 86.0 | 85.9 | +0.1 (0.8) | −0.7 |
| NBA | NO | no | 4,945 | 88.0 | 88.1 | −0.0 (0.5) | −1.7 |
| NCAAB | NO | yes | 223 | 78.5 | 83.4 | −4.9 (3.4) | −6.3 |
| NCAAB | YES | yes | 183 | 85.2 | 83.1 | +2.1 (3.2) | +1.3 |
| NHL | NO (ceilings) | yes | 407 | 87.0 | 85.1 | +1.9 (1.9) | +1.2 |

Split halves (through Dec 14 / after), filled legs only:

| Cell | First half | Second half |
|---|---|---|
| NBA YES floors | 267 legs, −3.1 (SE 2.8) | 277 legs, −2.6 (SE 1.7) |
| NBA NO ceilings | 906, −1.4 (0.9) | 821, +1.7 (1.0) |
| NCAAB NO | 87, −4.9 (5.5) | 136, −4.9 (4.5) |
| NHL NO ceilings | 306, −0.2 (2.0) | 101, +8.2 (1.5) |

Findings:
- **NBA YES floors are adversely selected:** fills save about 2c but hit about 3 pp below the last mid, and the sign holds in both halves. Put another way, an NBA YES floor whose ask dipped to the first bid after listing has done worse than its final price says. That fits news (minutes or role) arriving first to the people who sell to the resting bid. It becomes shadow label **S565-1**.
- NHL NO ceilings flip sign between halves (CLA-194 saw +6.0), so they are unstable and give no rule.
- **Combo relevance:** Kalshi parlays fill through RFQ at a combo price, so a leg-level maker cascade cannot be run. The repo still cannot test the RFQ analog (probe, then re-quote) because no combo was quoted twice (CLA-195).

### 3.4 Isotonic-style recalibration of the mid by sport (LeSingh1 "isotonic + EV") (P5)

Walk-forward bin offsets on the last mid, using only earlier dates:

| Sport | Legs scored | Dates | Brier mid | Brier recalibrated | Diff (SE) | Mid ≥ 85: legs, hit, mid, recalibrated p |
|---|---|---|---|---|---|---|
| NBA | 13,482 | 15 | 0.13273 | 0.13280 | +0.00008 (0.00005) | 6,207, 91.3, 90.6, 91.1 |
| NCAAB | 9,905 | 17 | 0.11449 | 0.11450 | +0.00000 (0.00007) | 5,930, 92.7, 92.5, 92.5 |
| NHL | 1,773 | 12 | 0.12962 | 0.12979 | +0.00017 (0.00029) | 804, 91.7, 89.9, 89.2 |

Recalibration does not help in any sport (worse in NBA at z 1.6). At 85%+ the mid runs 0.2–1.8 pp *under* the realised hit rate. That is the same small direction CLA-545 found for NHL points NO, and it is too small and too unstable for an offset to survive walk-forward. **The mid is the leg probability in each sport** (CLA-274, CLA-545, CLA-555 agree).

### 3.5 Placed contracts: entry band, under-30c, side tilt (88M, Becker) (P6)

| Cell | Contracts | Dates | Hit | Ask | vs ask (SE) |
|---|---|---|---|---|---|
| 50–70c, all sports | 469 | 28 | 64.0 | 61.5 | +2.5 (2.1) |
| 50–70c NBA | 245 | 19 | 65.7 | 62.0 | +3.7 (2.2) |
| 50–70c NFL | 95 | 12 | 61.1 | 59.6 | +1.4 (4.3) |
| 50–70c NHL | 87 | 14 | 63.2 | 61.5 | +1.7 (4.6) |
| 50–70c NCAAB | 41 | 6 | 61.0 | 62.9 | −1.9 (7.8) |
| Under 30c, all | 18 | 5 | 22.2 | 19.2 | +3.0 (5.8) |
| 80c+ NO, NBA | 2,074 | 23 | 89.9 | 89.7 | +0.2 (0.7) |
| 80c+ NO, NHL | 982 | 20 | 89.0 | 88.2 | +0.8 (1.2) |
| 80c+ NO, NFL | 410 | 9 | 87.6 | 88.9 | −1.3 (1.7) |
| 80c+ NO, NCAAB | 288 | 10 | 89.6 | 89.8 | −0.2 (2.1) |
| 80c+ YES, NBA | 2,005 | 33 | 87.9 | 88.8 | −0.9 (1.0) |
| 80c+ YES, NFL | 141 | 15 | 81.6 | 86.7 | −5.2 (3.2) |
| 80c+ YES, NCAAB | 235 | 12 | 83.8 | 88.9 | −5.1 (2.0) |
| 80c+ YES, NHL | 49 | 9 | 91.8 | 87.5 | +4.4 (4.6) |

The NO side sits at the ask in every sport, so a "maker NO tilt" adds nothing for a taker. The YES shortfalls are already explained and handled: NFL YES includes `*PROT` YES under 96c (CLA-559: 36 legs, 69.4% vs 86.3c), and NCAAB is excluded from live tickets. The 50–70c band is +2.5 (z 1.2). It is the only zone near the 88M claims, and it is irrelevant to an 85%+ leg target.

### 3.6 Swisstony rule on props, by sport (P7)

| Book snapshot | Sport | Tight legs joined | Brier mid | Brier book | Book − ask ≥ 3 pp | Same, ask ≥ 85c | Ask − book ≥ 3 pp, ask ≥ 85c |
|---|---|---|---|---|---|---|---|
| Open (~12 h) | NBA | 498 | 0.20540 | 0.21044 | 33 legs, 72.7% at 56.8c ask, +16.0 (SE 14.0) | 0 | 3 |
| Open | NHL | 35 | 0.21535 | 0.21749 | 0 | 0 | 0 |
| Close (~4 min, post-dates Kalshi) | NBA | 7,780 | 0.13047 | 0.13116 | 611, +3.6 (1.6) | 297, +2.5 (2.0) | 1,517, −1.4 (1.0) |
| Close | NHL | 146 | 0.20724 | 0.20832 | 0 | 0 | 0 |

The book is worse than the mid on Brier in both sports and at both snapshots. The NBA close-book cells point the right way, but the close is read after the Kalshi quote, so they are upper bounds (CLA-284). At the open, the rule barely fires and never at 85c+. **Swisstony does not transfer to props in NBA or NHL**, and NFL/NCAAF/MLB have no prop book data to test.

### 3.7 As-of sharp book against the FIRST Kalshi quote (the 88M mechanism without look-ahead) (P8)

The only non-look-ahead version: the book open is read before the first Kalshi quote is scored, so the trade is "buy the stale first quote when the sharp book disagrees."

**NBA props (open book, 561 legs):** book ≥ 3 pp above the first mid: 39 legs, 76.9% hit vs 61.4c first ask (+15.5, SE 11.6). Book ≥ 3 pp below: 221 legs, +0.8 (SE 3.6). Agreeing legs: 301, +0.4 (SE 2.6). Too few legs, and nothing at 85c+.

**NCAAB game lines (first quote within 5c wide, 2,149 legs):**

| Class | Book ≥ 3 above first mid | Book ≥ 3 below | Agree |
|---|---|---|---|
| Moneyline | 25 legs, −3.1 vs last mid (7.4) | 70, +2.8 (4.7) | 251, −1.3 (1.9) |
| Spread | 98, +3.7 (3.2) | 133, +5.2 (5.5) | 821, −0.3 (1.7) |
| Total | 93, +9.3 (7.2) | 166, +8.3 (2.5) | 492, −1.6 (1.4) |
| First ask 85c+ | 52, +0.7 (2.3) | — | 1,237 (rest), +0.1 (0.6) |

Moneyline and spread show nothing in the book's direction. On totals, legs where the book table *disagrees in either direction* hit well above the price. The pattern does not follow the direction of the disagreement, so the book is not supplying the information. In the split halves, the book-below cell went +4.6 (SE 6.6) in the first half and +10.0 (SE 1.6) in the second. Agreeing legs went −5.8 and −0.8. YES legs make up 151 of the 166. The likely mechanism is that alternate total rungs far from the main line were underpriced in late December, and "disagreement with the empirical table" just marks a far rung. This repeats CLA-195's tail-total pattern, which CLA-285 closed once the open line was used for distance. It is recorded as a **research-only** lead, S565-3. NCAAB is excluded from live tickets.

---

## 4. Transfer map by sport: analog, data, expected effect, test plan

| Sport | Sharp-account / niche-model analog | Data available now | Expected effect on leg hit probability (vs Kalshi mid) | Test plan |
|---|---|---|---|---|
| **NBA** | (a) Swisstony on props: power-devigged alt-prop fair vs Kalshi ask. (b) 88M maker cascade on floors. (c) Isotonic on the mid | Kalshi tracker props Dec 3–26; Odds API props Dec 15–26 (open/close only); `pickcenter` close for game lines | 0 pp for selection (book Brier worse; recalibration +0.00008). **−2.9 pp** label on dipped YES floors (S565-1) | Add an **as-of alt-prop snapshot** timed before each Kalshi quote (needs Odds API calls at quote time, which an interactive session or Blaine must authorise). Log S565-1 on every candidate NBA YES floor and `*PROT` floor. Grade it forward once the holdout policy allows |
| **NFL** | Swisstony on game legs: power-devigged book moneyline/spread vs Kalshi game and team-total legs. Favourite-longshot bias at 85%+ | nflverse close odds 1999–2026; 845 placed Kalshi contracts with ask; **no tracker quotes, no book props** | +1.3 pp vs power devig in the 85–90% book band (z 0.6). Expected Kalshi-leg effect ≈ 0 | Start tracker coverage for NFL game and prop series (CLA-557 gap). Join Kalshi NFL game legs to the nflverse close by `gameday` + team codes (JAC→JAX trap, CLA-367), and score mid vs power-devig close on ≥ 300 legs. Weeks 17–18 and playoffs are the next sample |
| **NHL** | (a) Swisstony on points props. (b) MoneyPuck starting-goalie probability as a "sharp" prior before confirmation (EXT-002). (c) Maker cascade on NO ceilings | 2,368 tight tracker legs (almost all points NO); book props join only 146 legs; 139 close moneylines | ≈ 0. NO-ceiling maker fills flip sign by half (−0.2 → +8.2) | Fix the NHL prop name join (CLA-284 parses 3/2/4-letter team prefixes) to lift coverage above 1,000 legs. Score open-book gap vs first quote. Separately log goalie-confirmed time vs Kalshi quote time (CLA-110 effect fading) |
| **NCAAB** | All three, most data. Swisstony null (CLA-195), blend ≈ 0 (CLA-194), totals disagreement lead (S565-3) | Full: DraftKings open/close per game, 12,598 tight tracker legs | 0 on moneyline/spread. Totals disagreement +8 pp *research only* (banned live) | Keep S565-3 as a research label. Test it against a power-devigged alt-total *ladder* from Kalshi's own adjacent rungs (no book needed) to see if it is a far-rung underpricing |
| **NCAAF** | Swisstony on bowl game legs. Open-to-close continuation | 305 ESPN open/close games (bowl close contamination, CLA-062); 53 placed contracts | ≈ 0 (slope −0.45, SE 0.32; 80%+ favourites 83.5 vs 86.5) | Bowl and playoff quotes in the tracker. Use the corrected close (CLA-062) and ≥ 100 legs before reading any cell |
| **MLB** | Consensus-book quorum (6+ books) as the sharp anchor (CLA-559 P4). Open-to-close continuation. K-floor props vs book | 10,453 games 2021–25 with open/close and book counts; no Kalshi MLB quotes (offseason) | ≈ 0 (slope −0.15, SE 0.20; no 80%+ favourites exist, so game-line YES 85%+ legs are structurally rare) | Pre-register for Opening Day 2027. Tracker coverage of K and outs props; book K ladders at quote time; score mid vs book on ≥ 500 legs over ≥ 15 slates. `NEW_CATEGORY` fires for all MLB at the season opening (CLA-286), so do not place MLB legs until the cell matures |

**Common expectation:** the Kalshi mid absorbs whatever the sharp book knows by the time we can read both. A gain is possible only where Kalshi lists *before* the books move and we read the book *before* the Kalshi quote updates. That is a latency play (CLA-114: Kalshi lags ESPN injury news by 10–20 min), and it is better captured by the injury-latency work than by book comparison.

---

## 5. Implementable output

### 5.1 Feature definitions

All features are computed at the decision time `t_dec`, using only quotes and book snapshots time-stamped at or before `t_dec`.

| Feature | Definition | Threshold |
|---|---|---|
| `first_bid` | `2 * first_mid − first_ask` at the first logged tight Kalshi quote | — |
| `dip` (S565-1) | `min_ask_since_first ≤ first_bid + 0.01` and `first_bid + 0.01 < first_ask` | Boolean. Compare in integer cents to avoid float ties |
| `book_open_gap` (S565-2) | `p_book_open_power(our side) − first_mid`, where `p_book_open_power` is the power-devigged two-way (or alt-ladder) book probability from a snapshot taken before `first_quote_ts` | ≥ +0.03 → `UP`, ≤ −0.03 → `DN` |
| `tot_disagree` (S565-3) | NCAAB total legs with `book_open_gap ≤ −0.03` | Research label only |
| `clv_c` | `last_mid − first_mid` in cents | Post-mortem only. Never a selector (§3.2) |
| `fav_flb_pow` (S565-4) | Game-line YES leg with power-devigged book close ≥ 0.85 and `ask ≤ p_pow` | Audit tag. Report-only (power devig removes the bias) |

### 5.2 Shadow-output schema `cla565.sharp_transfer_shadow.v1`

```json
{
  "schema": "cla565.sharp_transfer_shadow.v1",
  "leg": "KXNBAREB-26DEC20LALPHX-PHXKDURANT35-6:yes",
  "sport": "nba",
  "date": "2026-12-20",
  "side": "yes",
  "cls": "floor",
  "ask": 0.91, "bid": 0.90, "mid": 0.905,
  "first_ask": 0.92, "first_mid": 0.915, "amin": 0.90,
  "book_open_gap": null,
  "book_snap_ts": null, "first_quote_ts": null,
  "flags": ["S565_1_FLOOR_DIP"],
  "p_use": 0.905,
  "live_effect": "none",
  "y": null
}
```

`p_use` is always the mid, and `live_effect` is always `none`. Rows from Dec 27 onward carry `y: null` until Blaine changes the holdout rule.

### 5.3 Pseudocode (pre-bet audit hook; shadow only)

```
for leg in candidate_pool:                         # after the existing preplacement gate
    q0 = first_tight_quote(leg); qt = last_tight_quote(leg, t_dec)
    if q0 is None or qt is None: continue
    first_bid = 2*q0.mid - q0.ask
    rest_c = cents(first_bid) + 1
    flags = []
    if leg.sport == "nba" and leg.side == "yes" and leg.cls == "floor" \
       and q0.ask >= 0.80 and rest_c < cents(q0.ask) and cents(min_ask(leg, q0.ts, t_dec)) <= rest_c:
        flags.append("S565_1_FLOOR_DIP")
    b = book_snapshot(leg, before=q0.ts)           # None unless an as-of snapshot exists
    if b is not None:
        gap = power_devig(b, leg.side) - q0.mid
        if abs(gap) >= 0.03: flags.append("S565_2_BOOK_GAP_" + ("UP" if gap > 0 else "DN"))
        if leg.sport == "ncaab" and leg.cls == "tot" and gap <= -0.03:
            flags.append("S565_3_NCAAB_TOT_DISAGREE")
    write_shadow(leg, qt, flags, p_use=qt.mid)     # no change to selection, stake or ticket
```

A runnable (unexecuted) port is in `CLA-565_scripts/cla565_sharp_transfer_shadow.py`. It covers S565-1 to S565-3 on the CLA-185/CLA-284/CLA-194 panel layouts and has a `--selftest` that must reproduce the P4 NBA YES-floor values (544 legs, 82.2%, −2.9 pp).

### 5.4 Promotion criteria (pre-registered here, before any forward data)

A label can move from shadow to a live veto or tilt only if it passes **all** of the following gates. Blaine's explicit sign-off is required after that.

1. **As-of integrity:** every flagged row's inputs carry time stamps earlier than `t_dec`. For S565-2 this means `book_snap_ts < first_quote_ts`, checked row by row. A missing time stamp fails the gate.
2. **Forward sample:** ≥ 300 flagged legs over ≥ 10 slates graded after the label was frozen. These must come from the post-holdout window, opened only on Blaine's instruction.
3. **Effect:** a forward t-stat ≥ 3.0 on `y − mid`, clustered by date and by player or game-line cluster (CLA-549 dependence unit).
4. **Probability gain:** a walk-forward Brier improvement over the mid with a clustered SE that excludes 0. Hit rate alone does not count.
5. **Robustness:** same sign in both halves of the forward window and in each sport where it fires, and it survives with NCAAB removed (CLA-486 trap).
6. **Ledger:** every variant tested is counted in the multiple-testing ledger (this brief adds about 95 cells, §7), and one untouched holdout is kept.

The expected forward strength of S565-1 at the measured −2.9 pp (SE 1.6 on 544 legs) is z ≈ −2.2 on 300 legs. On current evidence it is **unlikely to reach t 3.0**. Treat it as an audit and post-mortem label: "dipped floor; check for late news before placing."

---

## 6. Impact on the brief's leg priorities

| Priority | What this brief changes |
|---|---|
| **Protected star floors (`*PROT` YES)** | No rule change. The 96c+ `*PROT` YES floor (CLA-276/296) still stands. Add the S565-1 dip tag to the pre-bet audit for NBA `*PROT` floors. A dipped floor should trigger an injury and minutes re-check (CLA-114 latency) before it goes on a ticket. It never drops to a tighter rung: if the safer rung is capped, switch players |
| **Right-tail breakouts** | Nothing transfers. Book alt-Overs at 85c+ are one-sided and over-confident on floors (CLA-284), and no book "fade" cell beats the mid |
| **Independent extreme tail-total/spread boosters** | The NCAAB totals disagreement lead (S565-3) is research only, and NCAAB stays banned on live tickets. For NBA/NHL boosters, the F550-1 tail-total NO shadow (CLA-550) is still the only lead. No book-gap filter improves it |
| **Dabble 16-leg accuracy** | No new evidence. The CLA-195 result stands: Dabble no-vig 80%+ legs hit 91.9% (99 legs), and builder-over-no-vig legs underperform. Keep 16-leg slips built from mid-ranked legs. Do not add sharp-book "edge" legs |
| **Combo multiplier efficiency** | The maker cascade does not apply to RFQ combos. The fill price is A+f and sport-blind (CLA-547). Because maker fills on NBA YES floors are adversely selected, resting leg orders would buy the worst floors. Keep taking combos via RFQ |
| **Pre-bet / post-mortem auditing** | Add `clv_c`, `dip`, and (when available) `book_open_gap` with its time stamp to the post-mortem rows. CLV explains outcomes after the fact but is not a selector |

---

## 7. Red-team (Maya) and multiple-testing ledger

- **Look-ahead:** every close-book cell (P7 close, CLA-194/195 close) post-dates the Kalshi quote. Only P1 (book vs book), P3–P6 (Kalshi only) and P8 (book open before first quote) are free of look-ahead. Even P8's NCAAB open line was fixed about 12 h before tip and could be later than some first Kalshi quotes. The table carries no per-row time stamp, so S565-3 cannot pass gate 1 yet.
- **Devig method:** the CLA-113 README calls `pc`/`po` "no-vig" without naming the method. The §3.1 table labels them proportional on the assumption that they are, which is unverified. If they are proportional, the NCAAB/NCAAF favourite gaps overstate the bias that a power devig would leave (as the NFL rows show).
- **Sample size:** NHL up-moves (40 legs), NBA open-book gap (39), and NCAAF everything (≤ 79 games) are anecdotes.
- **Selection in the placed table:** Dataset A contracts are legs we chose to place. Their hit-vs-ask reflects selection plus the `*PROT` and NCAAB composition (CLA-551), not market bias.
- **Maker-fill simulation:** the fill rule assumes a resting order at first bid + 1c fills when the *ask* touches it. This ignores queue position, so the fill rate is an upper bound. The adverse-selection direction does not depend on the fill rate.
- **Float ties:** the jq stage compares `amin <= rest` in floats. The Python port compares integer cents, and its self-test may differ by a few legs. Report both and do not tune.
- **Multiple testing:** about 95 cells were read (README). Under the null, the expected largest |z| is about 2.9. The strongest cells here are NCAAB totals disagreement in the second half (z ≈ 6, but the pattern does not follow the disagreement's direction, it is a far-rung artifact, and NCAAB is banned), NCAAB favourites 80%+ vs proportional (z 2.1), and NBA YES floor dip (z −1.8). Only the first exceeds the multiplicity bar, and it fails on mechanism and policy.
- **Holdout:** no row dated Dec 27 or later was used. The forward seed for the labels is the ungraded candidate pool only.

## 8. Reproduction

All programs, inputs and check values: `research/claude_architect/reports/CLA-565_scripts/README.md` (P1–P8). Inputs are earlier briefs' extracts (CLA-113, CLA-185, CLA-057, CLA-284, CLA-194) plus `data/raw/nfl_games.csv`. No new extract files were written. The Python shadow writer has not been run.

## 9. Freebuff / Claude follow-ups (research only)

1. **NFL tracker coverage plus nflverse join** (Devon build, Maya audit). This unlocks every NFL row in §4.
2. **NHL prop name-join fix** in the CLA-284 stage, to bring joined legs above 1,000.
3. **S565-3 mechanism test** against Kalshi's own adjacent-rung ladder (no book), to confirm or kill the far-rung underpricing reading.
4. **MLB Opening Day pre-registration:** K/outs props tracker plus book K ladders at quote time.

A sibling brief that finished during this run, CLA-567 (cross-sport transfer of the niche-repo recipes), independently rejects isotonic + EV, CLV and Kelly recipes in every sport. That agrees with §3.2 and §3.4 here.

This family (sharp-book comparison, maker cascade, CLV-follow, recalibration of the mid) is **closed for leg selection** in all six sports until an as-of book snapshot timed before the Kalshi quote exists.
