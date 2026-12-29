# CLA-624 — Live and sharp-market integration: bench depth and continuity

*Claude Architect, Worker 5. December 28, 2026, 05:35–06:00 AM PT.*

Research only. No bets were placed, no RFQs were sent, and no production code, daemon or database was touched. No game from December 27, 2026 onward was opened.

Programs, extracts and an unexecuted Python gate are in `research/claude_architect/reports/CLA-624_scripts/` (see its `README.md`).

Catalog rows: NCAAB-02 (bench depth and continuity) and NCAAB-03 (bench-depth minutes stability) in `research/discovery/niche_micro_stats_catalog.md`. Sports covered: NBA and NCAAB. Section 9 covers why the other four core sports have no bench-depth lane.

---

## 0. Bottom line

1. **The deep-bench star-floor lead is static and pre-game.** Live steam, injury news and quote age do not explain it, and the market does not absorb it.
   - The lead (CLA-250 "flag A") covers YES points and rebounds floors at ask 90c+ for 30+ minute players on teams with as-of competitive bench share ≥ 0.38.
   - These legs hit 79.3% against a 91.4% last mid (92 legs, 43 games; −12.1 ± 4.1 pp).
   - The gap is still there on quotes taken within 2 hours of tip (−6.3 ± 3.3 on 216 flagged legs at all asks).
   - It is there with no DraftKings spread move (−13.6 ± 5.3) and at every closing-spread size (−12 to −16 pp).
   - Kalshi's mid moved 2c or more on only 15 of 267 flagged legs between T−6 h and the last quote.
   - The live layer therefore adds nothing to this flag except the generic re-quote gates. The flag stays a **shadow veto lead**: walk-forward t = 1.79 on the Dec 15–25 test window, below the 3.0 bar.
2. **Injury news × bench depth.** A teammate Out does not rescue a deep-bench star floor. If anything it makes it worse:
   - star legs with a teammate Out hit 76.9% against 90.8 (−13.9 ± 7.6, 39 legs, 18 games);
   - without one, 84.8% against 89.7 (−4.9 ± 3.2).

   The box mechanism points the same way, but weakly. When teammates with 15+ prior points sit, remaining starters gain about +0.4 minutes on deep benches against +2.9 on shallow ones (difference z ≈ 1.4). Deep benches absorb vacated minutes. Kalshi's mid does not react to the news in the last six hours in either case (mean move within ±0.4c in every cell).
3. **Live in-game state is bench-independent.** Blowouts cost stars the same minutes on deep and shallow benches:
   - 15+ at the half: −1.8 (deep) and −2.0 (other) minutes;
   - 20+ after three quarters: −4.3 and −4.6.

   So the live blowout gate needs no bench term. A simple halftime re-price of deep-bench stars' live YES points legs runs −4.2 ± 5.2, which is noise.
4. **NCAAB continuity × DraftKings steam is null.**
   - Totals: 4,133 real Kalshi total legs at 80c+. Steam passes through at every continuity level; no cell is beyond 2.7 SE, and the one that is (NO legs, high continuity, flat line, +4.9 ± 1.8) has no mechanism.
   - Spreads: 3,798 legs, all +0.1 ± 0.6 overall.
   - NCAAB is also barred from live tickets, so this lane is closed for live use.
5. **New watch item (shadow only, do not trade).** On shallow-bench teams (as-of competitive bench share < 0.32) with a rotation teammate Out, NO points/rebounds ceilings at 80c+ hit 95.0% against an 88.0% mid (+7.0 ± 1.9, 100 legs, 14 games, 6 teams).
   - It replicates the direction of CLA-602's VAC6 lead (vacated rebounds are not inherited).
   - It came from slicing, and the game-clustered SE on 14 clusters is too small to trust.
   - NO ceilings are banned on Kalshi player props, so the only use would be ranking Dabble "Less" legs or as a YES-breakout veto.
6. **Projection trap worth fixing in research code.** On shallow benches with nobody out, starters play −2.1 ± 0.7 minutes under their last-10 mean (stars −2.7 ± 0.8). The last-10 window includes games where teammates were out. A minutes reference should be built on roster-matched games, in the same way CLA-160 found that bench share must be measured in competitive games. The YES legs on those players did not miss (92.8% against 89.3), so this is a reference-construction fix, not a veto.

**Nothing in this brief changes a live probability.** The recommended live layer is the existing one: re-quote on stale quotes, news after the quote, or 2c+ drift, and never shift p. The bench-depth flag is logged beside it in shadow until forward evidence clears t ≥ 3.0 and Blaine approves.

---

## 1. Data, scope and constraints

| Item | Detail |
|---|---|
| NBA leg panel | 12,818 graded Kalshi standard-series player legs (Dec 3–25, 17 slates). These are the CLA-250 `panel` rows (13,215) joined to CLA-607/CLA-602 tracker fields on date, player id, stat, side and strike (97% joined) |
| Tracker fields | Last mid `ml` (the calibrated leg probability; see CLA-103/CLA-274), T−6 h mid `me`, last-quote age `tl`, width `wl` |
| News | ESPN Out events stamped before tip for players who then logged 0 minutes (CLA-114 `ev`, CLA-607 P4). Teammates count if their prior minutes were 20 or more. "Late" means the Out came after the leg's last tracker quote |
| Sharp book | DraftKings open and close spread and total (CLA-113). 10,313 legs have a team-oriented spread |
| Bench state | CLA-250 stage B, strictly earlier slates. `bshc` = competitive-game bench share; `mm10` = player last-10 minutes |
| Live state | ESPN quarter line scores for 344 finished games (`ls624`), joined to CLA-607's halftime leg panel (`ht624`, 2,560 points legs) |
| NCAAB | 11,889 real Kalshi NCAAB legs (CLA-160 `legs_kal`, Nov 3–Dec 23) joined to DK open and close (CLA-044) |
| Placed, `*PROT`, forward, Dabble | CLA-250 `legs250_joined` sources `placed`, `prot`, `fwd26`, `dabble` |
| Holdout | No game on or after Dec 27 was opened. `fwd26` is Dec 26 and was already graded by CLA-250 |

Standing rules respected in every recommendation:
- Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop.
- No NCAAB legs on live tickets.
- No player NO ceilings on Kalshi.
- Dabble slips are exactly 16 legs.
- If the safer rung is at its cap, switch player rather than dropping to a tighter rung.
- Stakes are in dollars.

Tooling: `python3` was refused in this runner, so every number below comes from inline `jq`. The Python gate is unexecuted.

**Independence warning (Maya).** The NBA panel is the same Dec 3–25 panel on which CLA-160 found flag A, so sections 3.1–3.3 are not independent confirmation of the flag. They test whether live, news and steam variables explain the flag away or modify it, which is the question this brief asks. The only data outside the discovery window is the Dec 26 forward day (section 3.7).

---

## 2. What was already known

| Brief | Finding relevant here |
|---|---|
| CLA-160 | Bench share and continuity are not probability inputs: 301 walk-forward tests were null. Two shadow leads were found: A (deep-bench star floors) and B (NCAAB high-continuity Over tails about 2–3 pp under) |
| CLA-161 / CLA-346 | Bench-minute volatility barely persists (r ≈ 0.1). The volatile-starter NO flag holds on the panel and is neutral on placed tickets |
| CLA-250 | Prototype reproduces CLA-160. Flag A: placed 79.4% of 34; `*PROT` 22 of 26; Dec 26 forward 10 of 11 (not confirmed); walk-forward z −1.5. The effect sits at 30–34 minutes and is not a spread proxy |
| CLA-602 / 607 / 609 | Live/sharp family. Kalshi 2c and DK moves pass through; the last mid is calibrated; a quote older than 2 h before tip runs −2 to −3.5 pts; never shift p, re-quote on news |

This brief adds the interactions: does bench depth change how steam, news, quote age and live game state should be handled?

---

## 3. Results

Every cell reports n legs, games, hit rate, mean last mid, and the residual (hit − mid) in percentage points with a game-clustered SE. All cells use width ≤ 5c.

### 3.1 Is flag A a stale-quote or steam artifact? No.

Flag A legs at all asks (296 legs, 54 games): 78.7% hit against 82.9 mid, −4.2 ± 2.8.

| Last-quote age before tip | n | games | hit | mid | resid ± SE |
|---|---:|---:|---:|---:|---:|
| ≤ 2 h | 216 | 53 | 76.9 | 83.2 | **−6.3 ± 3.3** |
| 2–6 h | 51 | 29 | 88.2 | 83.4 | +4.8 ± 4.7 |
| > 6 h | 29 | 21 | 75.9 | 80.2 | −4.3 ± 8.3 |

| Kalshi mid move, T−6 h → last | n | hit | mid | resid ± SE |
|---|---:|---:|---:|---:|
| down 2c+ | 12 | 83.3 | 75.8 | +7.5 ± 9.7 |
| flat | 252 | 78.6 | 83.6 | −5.0 ± 3.2 |
| up 2c+ | 3 | 100 | 82.2 | — |

The gap is largest on the freshest quotes, and the market almost never moves on these legs.

YES points/rebounds at ask ≥ 0.90, by bench depth and star status:

| deep | star (mm10 ≥ 30) | n | games | hit | mid | resid ± SE |
|---|---|---:|---:|---:|---:|---:|
| no | no | 120 | 68 | 96.7 | 91.7 | +5.0 ± 1.5 |
| no | yes | 253 | 83 | 93.7 | 91.4 | +2.3 ± 1.6 |
| yes | no | 102 | 49 | 90.2 | 91.1 | −0.9 ± 2.9 |
| **yes** | **yes** | **92** | **43** | **79.3** | **91.4** | **−12.1 ± 4.1** |

Star minutes band:

| deep | mm10 band | n | hit | mid | resid ± SE |
|---|---|---:|---:|---:|---:|
| no | 30–34 | 162 | 92.6 | 91.6 | +1.0 ± 2.1 |
| no | 34+ | 91 | 95.6 | 91.0 | +4.6 ± 2.5 |
| yes | 30–34 | 78 | 76.9 | 91.5 | **−14.6 ± 4.8** |
| yes | 34+ | 14 | 92.9 | 91.1 | +1.7 ± 6.3 |

This reproduces CLA-250: the effect sits in the 30–34 minute band.

Team concentration: the 92 flagged legs fall on 10 teams. BOS (15 of 19 hit), GS (19 of 23) and UTAH (10 of 15) hold 13 of the 19 misses. That is still the largest robustness hole.

### 3.2 Injury news × bench depth

**Box mechanism.** Realised minutes minus last-10 mean, one row per player-game, starters with mm10 ≥ 24 (734 player-games, 88 games, overall −0.11 ± 0.28):

| Bench | No teammate out | Out, vacated prior pts < 15 | Out, vacated prior pts ≥ 15 | v_hi − v0 |
|---|---|---|---|---:|
| deep (bshc ≥ 0.38) | +0.16 ± 0.53 (145) | +0.18 ± 0.87 (45) | +0.57 ± 1.04 (56) | **+0.41** |
| mid (0.32–0.38) | −0.70 ± 0.48 (164) | +0.12 ± 0.69 (77) | +0.74 ± 0.45 (104) | +1.44 |
| shallow (< 0.32) | **−2.08 ± 0.68** (87) | +1.52 ± 1.30 (26) | +0.79 ± 1.20 (30) | **+2.87** |

Stars only (mm10 ≥ 30): deep v0 −0.55 ± 0.84 (64), v_hi +0.94 ± 1.24 (16); shallow v0 −2.68 ± 0.80 (55), v_hi +1.19 ± 1.38 (23).

My reading:
- On deep benches, vacated minutes go to the bench, not the starters. On shallow benches the starters take them. The contrast (+2.9 vs +0.4) has z ≈ 1.4, so it is a direction, not a finding.
- The shallow v0 row is the projection trap in §0 item 6: last-10 means on shallow teams are inflated by games played short-handed.

**Leg level** (points and rebounds, width ≤ 5c):

| Cell | n | games | hit | mid | resid ± SE |
|---|---:|---:|---:|---:|---:|
| YES 85c+, deep, no Out | 190 | 41 | 88.4 | 89.1 | −0.7 ± 2.0 |
| YES 85c+, deep, teammate Out | 131 | 26 | 85.5 | 89.9 | −4.4 ± 2.7 |
| YES 85c+, other, no Out | 373 | 70 | 92.8 | 89.4 | +3.3 ± 1.2 |
| YES 85c+, other, teammate Out | 258 | 50 | 91.9 | 89.8 | +2.1 ± 1.6 |
| YES 85c+ star, deep, no Out | 92 | 35 | 84.8 | 89.7 | −4.9 ± 3.2 |
| **YES 85c+ star, deep, teammate Out** | **39** | **18** | **76.9** | **90.8** | **−13.9 ± 7.6** |
| YES 85c+ star, other, no Out | 264 | 66 | 91.7 | 89.4 | +2.2 ± 1.6 |
| YES 85c+ star, other, teammate Out | 157 | 47 | 91.7 | 89.9 | +1.8 ± 2.2 |
| NO 80c+, every deep × Out cell | 351–1,013 | — | — | — | within −1.5 to +0.5 |

News timing among YES 85c+ legs with a teammate Out:
- Deep bench, Out already known at the last quote ("priced"): 83.5% against 89.8 (−6.3 ± 3.1, 109 legs).
- Deep bench, Out after the last quote ("late"): 95.5% against 90.4 (22 legs).
- The other-team cells run +1.9 and +2.1.

The deep-bench gap is on news the market had already seen, so it is not a latency effect.

**Kalshi reaction (P7).** Mean move of the mid from T−6 h to the last quote, YES points/rebounds at 70c+ for 28+ minute players:

| Cell | n | mean move | hit | last mid |
|---|---:|---:|---:|---:|
| deep, no Out | 240 | −0.1c ± 0.1 | 78.3 | 83.0 |
| deep, Out known before the last quote | 110 | +0.1c | 79.1 | 82.8 |
| deep, Out after the quote | 26 | +0.4c | 84.6 | 83.1 |
| other, no Out | 582 | −0.2c | 83.8 | 83.2 |
| other, Out known before the last quote | 357 | +0.1c | 84.3 | 83.6 |
| other, Out after the quote | 29 | −0.3c | 86.2 | 85.1 |

Kalshi does not reprice these legs in the last six hours, whatever the bench or the news.

**Shallow-bench split** (P9, mm10 ≥ 24):
- YES 85c+: shallow with no Out 92.8 vs 89.3 (+3.5 ± 2.0, 125 legs); shallow with an Out 93.7 vs 90.3 (+3.4 ± 2.8, 63).
- **NO 80c+ with a teammate Out on a shallow bench: 95.0 vs 88.0 (+7.0 ± 1.9, 100 legs, 14 games, 6 teams).** This is the watch item in §0 item 5. It comes from 14 game clusters and 6 teams, so the SE is optimistic.

### 3.3 DraftKings spread size and steam × bench depth

Spread steam is defined as the team's DK spread moving 1.5 points or more between open and close. YES points/rebounds at ask 90c+, stars:

| Bench | abs close spread < 5 | 5–10 | 10+ |
|---|---|---|---|
| deep | 78.9 vs 91.2, −12.3 ± 6.5 (38) | 75.0 vs 91.5, −16.5 ± 8.3 (24) | 80.0 vs 92.1, −12.1 ± 11.7 (10) |
| other | 95.0 vs 91.3, +3.7 ± 1.9 (119) | 89.5 vs 91.5, −2.1 ± 4.7 (57) | 96.0 vs 91.1, +4.9 ± 3.6 (25) |

| Bench | DK flat | team became bigger favourite (≥ 1.5) | team became smaller favourite (≥ 1.5) |
|---|---|---|---|
| deep | 77.8, −13.6 ± 5.3 (54) | 70.0, −21.7 ± 15.5 (10) | 87.5, −3.9 ± 12.2 (8) |
| other | 96.9, +5.7 ± 1.4 (131) | 86.8, −4.6 ± 6.3 (38) | 87.5, −3.8 ± 5.0 (32) |

Star minutes against the last-10 mean, by spread:
- deep: under 5 points +0.39; 5–10 −1.36; 10+ −0.88 (14 player-games);
- other: −0.21, −0.44, and −2.55 ± 1.04 at 10+.

My reading:
- Flag A is not a spread or steam effect. It holds at every spread size and with a flat line, and deep-bench stars do not lose more minutes in lopsided games.
- Among non-deep stars, legs whose DK spread moved either way ran about −4 pp, against +5.7 when the line was flat. Each moved cell is about 1 SE from the mid. CLA-607 found that DK moves pass through to the mid, and that is what these cells show. The flat cell is above the mid, not the moved cells below it. No gate.

### 3.4 Live in-game state × bench depth

**Box mechanism** (`ht624`, one row per player-game, mm10 ≥ 28, no overtime). Columns are second-half points minus half the forecast mean, and minutes minus mm10.

| Cell | n | games | 2H pts resid | minutes resid |
|---|---:|---:|---:|---:|
| deep, abs margin at half < 8 | 69 | 25 | +0.25 ± 0.54 | +1.15 ± 0.73 |
| deep, 8–14 | 35 | 12 | +0.79 ± 0.82 | −0.39 ± 1.23 |
| deep, 15+ | 37 | 12 | +0.01 ± 0.77 | −1.80 ± 1.16 |
| other, < 8 | 186 | 40 | +0.21 ± 0.34 | +0.11 ± 0.39 |
| other, 8–14 | 94 | 20 | −0.01 ± 0.52 | +0.03 ± 0.75 |
| other, 15+ | 86 | 17 | −1.44 ± 0.57 | −2.01 ± 0.84 |
| deep, abs margin after Q3 ≥ 20 | 28 | 7 | −1.84 ± 0.67 | **−4.28 ± 0.34** |
| other, abs margin after Q3 ≥ 20 | 51 | 11 | −2.24 ± 0.71 | **−4.59 ± 1.11** |

The blowout pull is about the same size on deep and other benches. A live blowout monitor needs the margin and the clock, not bench depth.

**Halftime re-price.** YES/NO points legs still live at half. The price is p = 1 − Φ((need − 0.5 − μ₂)/√(2.9 μ₂)) with μ₂ = 0.5 × forecast mean, as in CLA-607; legs kept where p ≥ 0.80.

| Side | Cell | n | games | hit | re-price | resid ± SE |
|---|---|---:|---:|---:|---:|---:|
| YES | deep, blowout at half | 23 | 10 | 82.6 | 87.7 | −5.1 ± 5.5 |
| YES | deep, not blowout | 75 | 37 | 85.3 | 87.9 | −2.5 ± 4.9 |
| YES | other, blowout | 36 | 17 | 88.9 | 88.6 | +0.3 ± 5.3 |
| YES | other, not blowout | 132 | 51 | 89.4 | 88.5 | +0.9 ± 2.8 |
| YES | stars, deep | 46 | 32 | 84.8 | 89.0 | −4.2 ± 5.2 |
| YES | stars, other | 115 | 60 | 91.3 | 89.5 | +1.8 ± 3.0 |
| NO | deep, blowout | 123 | 13 | 94.3 | 95.6 | −1.2 ± 1.0 |
| NO | other, not blowout | 576 | 60 | 92.2 | 94.6 | −2.4 ± 1.0 |

On the YES side, deep-bench stars run in the same direction as the pre-game flag, but inside noise. The NO re-price is about 2 pp overconfident in close games, which repeats CLA-607's finding. That is not a bench effect.

Live use is monitoring only. Live auto-cash-out stays locked off, and pregame placement is preferred.

### 3.5 NCAAB continuity × DraftKings steam

Continuity is the lower of the two teams' as-of returning-minute share; low means under 0.22. Steam is the DK total move of 2 points or more toward or against the leg's side.

Real Kalshi total legs at 80c+ (4,133 legs):

| Side, continuity | n | games | hit | mid | resid ± SE |
|---|---:|---:|---:|---:|---:|
| YES (Over), high | 678 | 199 | 86.1 | 89.1 | −3.0 ± 2.3 |
| YES (Over), low | 1,398 | 423 | 88.7 | 89.0 | −0.3 ± 1.4 |
| NO, high | 717 | 197 | 89.8 | 89.5 | +0.3 ± 2.1 |
| NO, low | 1,340 | 410 | 89.4 | 89.1 | +0.3 ± 1.5 |

Twelve continuity × steam cells: every one is within 2 SE except NO / high continuity / flat line (+4.9 ± 1.8). Steam toward the leg is not more informative in low-continuity games:
- YES / low / toward: +2.3 ± 2.0;
- NO / low / toward: −0.4 ± 3.2.

The YES / high-continuity row is CLA-160's lead B, unchanged at −3.0 ± 2.3. Spread legs (3,798): +0.1 ± 0.6 overall, and all 12 cells are within 2 SE.

Verdict: continuity adds nothing to steam handling. NCAAB is also barred from live tickets.

### 3.6 Walk-forward

The training window is Dec 3–14 and the test window Dec 15–25. The flagged-leg residual from training is shrunk by n/(n + 100) and added to the mid on flagged test legs. The statistic is the game-clustered Brier gain against the last mid.

| Flag | train n | train resid | shift | test flagged n | test hit vs mid | t |
|---|---:|---:|---:|---:|---|---:|
| w1: flag A at ask 90c+ | 41 | −10.6 | −3.1 | 51 | 78.4 vs 91.7 | **1.79** |
| w2: flag A (85c+) and a teammate Out | 10 | −11.2 | −1.0 | 29 | 75.9 vs 90.7 | 1.47 |
| w3: deep and star, 85c+ | 57 | −3.9 | −1.4 | 74 | 79.7 vs 90.2 | 1.97 |
| w4: w3 and quote ≤ 2 h | 39 | −7.8 | −2.2 | 54 | 79.6 vs 90.2 | 1.57 |
| w5: deep, any player | 140 | −2.7 | −1.6 | 181 | 87.8 vs 89.6 | 0.42 |

The flag is stronger in the test half than in the training half. The heavy shrinkage keeps t below 2. Neither the news split (w2) nor the fresh-quote split (w4) beats the plain flag (w1/w3), so the live variables earn no place in the rule.

### 3.7 Placed tickets, `*PROT`, Dec 26 forward day and Dabble

YES points/rebounds at ask ≥ 0.90 (P8):

| Source | Flag A | n | hit | mean ask |
|---|---|---:|---:|---:|
| placed (unique ticker and side) | yes | 34 | 79.4 | 91.7 |
| placed | no | 220 | 91.4 | 92.3 |
| `*PROT` series | yes | 15 | 80.0 | 93.5 |
| `*PROT` series | no | 131 | 88.5 | 93.3 |
| `*PROT`, deep bench (any player) | — | 52 | 82.7 | 93.4 |
| `*PROT`, not deep | — | 94 | 90.4 | 93.3 |
| Dec 26 forward | yes | 11 | 90.9 | 94.1 |
| Dec 26 forward | no | 58 | 89.7 | 94.1 |

The `*PROT` legs here are YES legs at 90c+ only, from the CLA-250 `prot` source, so the count differs from CLA-250's 22 of 26.

Dabble has only 26 graded YES points/rebounds legs in the panel and 2 deep-star legs, so it cannot be tested. The Dec 26 forward day did not confirm the flag (10 of 11).

### 3.8 Multiple-testing ledger

| Pass | Looks |
|---|---:|
| P1 (age, move, cells, band) | 14 |
| P2 (minutes) | 18 |
| P2b (legs, news timing) | 20 |
| P3 (spread, steam) | 30 |
| P4a (second half) | 12 |
| P4b (halftime re-price) | 13 |
| P5 (NCAAB totals) | 16 |
| P5b (NCAAB spreads) | 12 |
| P6 (walk-forward) | 5 |
| P7 (Kalshi reaction) | 6 |
| P8 (sources) | 10 |
| P9 (shallow split) | 15 |
| **Total** | **≈ 171** |

At a family-wise 0.05, Holm needs |z| ≳ 3.6 for the first rejection.

- **Flag-direction cells.** The strongest deep-star cell is 3.0 (−14.6 ± 4.8 in the 30–34 band, and also −12.1 ± 4.1 overall). These are not new hypotheses, and they sit on the discovery data.
- **Shallow-bench NO watch.** It is at z 3.7, but with 14 clusters the SE is understated, and it was found by slicing.
- **Mechanical cells.** The Q3-blowout minutes loss (z > 4) is a known mechanism, not a test.
- **Complement cell.** The non-deep star flat-spread cell (+5.7 ± 1.4, z 4.1) is the complement of flag A, not an independent hypothesis.

**No new rule clears the bar. Promotions: 0.**

---

## 4. Impact on winning each leg

| Leg role | What this brief changes | Action |
|---|---|---|
| **Protected star floors (`*PROT` YES 90c+)** | Flag A legs are the weakest *PROT anchors in the panel (`*PROT` 12 of 15, placed 27 of 34). Live news and steam do not rescue them; a teammate Out on a deep bench makes them worse | Shadow: log `DEEP_BENCH_STAR_FLOOR`. If promoted, switch to a different player's `*PROT` floor (never a tighter rung on the same player) |
| **Right-tail breakouts** (YES ceilings / alt-overs) | Deep benches do not hand stars vacated minutes (+0.4 vs +2.9 on shallow), so "teammate out → breakout" should be discounted on deep benches. This is a direction, not a test | Shadow tag `DEEP_BENCH_NEWS` on breakout candidates; no price change |
| **Independent tail-total / spread boosters** | NBA: bench depth and live state do not interact with steam. NCAAB continuity × steam null (and NCAAB is barred from live tickets) | None; booster filters stay as they are (goalies, xG, referees for NHL) |
| **Dabble 16-leg accuracy** | Too few graded Dabble legs to test. The shallow-bench NO watch could rank "Less" legs | Ranking-only shadow; slips stay exactly 16 legs, and Blaine places them |
| **Combo multiplier efficiency** | Avoiding a leg that hits 79% at a 91c price raises clean-ticket probability without lowering the multiplier much, because the replacement floor is priced the same | Covered by the switch-player rule above once promoted |
| **Pre-bet audit** | Add the bench and news fields to the immutable pre-bet snapshot so post-mortems can attribute misses | Schema in §7 |
| **Post-mortem** | Miss cause: deep-bench flag, roster-mismatch minutes, blowout pull (live), or rate | §7.4 |

---

## 5. Timing and staleness specification

All times are relative to tip.

| When | Input | Check | Gate |
|---|---|---|---|
| T−24 h to T−6 h (morning build) | Bench state from strictly earlier slates: `bshc`, `ngc`, `mm10`, `pn` | `ngc ≥ 8` competitive games, `pn ≥ 5`; otherwise `BENCH_UNKNOWN` | Shadow flag A computed once; does not change during the day |
| Every 5 min (Odds API 5M feed) | DK spread and total for the game | Move ≥ 1.5 spread points or ≥ 2 total points from open | Log `dk_steam`; **no bench-specific action** (P3 null). Re-quote the Kalshi leg if its own mid has drifted 2c or more |
| Every 5 min (ESPN injuries) | Teammate status changes | Out/Doubtful for a teammate with prior minutes ≥ 20 | If after the leg's last quote: `NEWS_AFTER_QUOTE` → re-quote (CLA-607/609). If the team is deep and the leg is a flag A star floor: add `DEEP_BENCH_STAR_FLOOR_NEWS` (shadow) |
| At placement | Last Kalshi quote | Quote older than 2 h before tip, or width over 5c | `STALE_QUOTE_GT2H` → re-quote before use; `WIDE_QUOTE` → existing width veto |
| Live (half, end of Q3) | Score margin, period | abs margin ≥ 15 at half, ≥ 20 after Q3 | `LIVE_HALF_BLOWOUT` / `LIVE_Q3_BLOWOUT`, monitor only. Stars lose about 2 and about 4.4 minutes, bench depth or not. No cash-out action (locked off) |

Staleness rules for the bench inputs themselves:
- **ESPN box coverage.** CLA-250 found every NBA team on Dec 27 missing 8–9 boxes in `data/raw/nba_v2/summary`. A team window whose last box is more than 3 days old, or whose box is missing for more than 2 of the last 10 games, gets `STALE_TEAM_WINDOW`, and flag A is suppressed until it is refreshed.
- **NCAAB continuity snapshots.** Filter out all-zero receipts (2026-12-03T06Z) before taking the latest.

---

## 6. Feature definitions

| Feature | Definition | Source | Leak guard |
|---|---|---|---|
| `bshc` | Team non-starter minutes over team minutes, averaged over the team's games with final abs margin ≤ 12 in the window (CLA-160/250) | ESPN box | Slates strictly before tonight |
| `ngc` | Number of such competitive games | ESPN box | Same |
| `deep` | `bshc ≥ 0.38` and `ngc ≥ 8` | — | — |
| `mm10` | Player mean minutes over his last 10 played games | ESPN box | Strictly earlier slates |
| `star`, `star_band` | `mm10 ≥ 30`; band `30 ≤ mm10 < 34` | — | — |
| `n_out`, `vac_pts`, `vac_reb` | Teammates with prior minutes ≥ 20 listed Out before decision time; the sum of their prior points or rebounds per game | ESPN injuries + box | Status stamp before the decision time |
| `n_out_after_quote` | Of these, Outs stamped after the leg's last Kalshi quote | Tracker + ESPN | — |
| `quote_to_tip_s` | Tip minus the time of the last Kalshi quote used | Tracker | — |
| `dk_spread_move` | Team DK spread now minus open (negative means the team became a bigger favourite) | Odds API 5M | Values at decision time only |
| `live.margin`, `live.period` | Team score margin and period | ESPN live | Monitoring only |
| `mm10_rm` (proposed research fix) | `mm10` over games where the same set of rotation teammates (prior minutes ≥ 20) was available as tonight | ESPN box + injuries | Strictly earlier slates |
| NCAAB `cmin` | Lower of the two teams' as-of returning-minute share | `data/cbb/roster_continuity_snapshots.json` | Latest non-zero receipt before tip |

---

## 7. Gate pseudocode and shadow schema

### 7.1 Pseudocode

```
for leg in candidate_legs:
    b = bench_state(leg)        # deep, star, star_band, known_team
    n = news_state(leg)         # n_out, n_out_after_quote, own_status_after_quote
    q = quote_state(leg)        # quote_to_tip_s, width, mid, dk_steam
    lv = live_state(leg)        # blowout flag if in-game
    flags, actions = [], []
    if q.quote_to_tip_s > 2h:                         flags += STALE_QUOTE_GT2H; actions += REQUOTE
    if n.n_out_after_quote > 0 or n.own_after_quote:  flags += NEWS_AFTER_QUOTE; actions += REQUOTE
    if q.width > 0.05:                                flags += WIDE_QUOTE
    if sport == NBA:
        if not b.known_team:                          flags += BENCH_UNKNOWN
        if b.deep and b.star and side == YES and stat in {pts, reb} and ask >= 0.90:
            flags += DEEP_BENCH_STAR_FLOOR            # shadow
            if b.star_band:  flags += DEEP_BENCH_STAR_BAND_30_34
            if n.n_out > 0:  flags += DEEP_BENCH_STAR_FLOOR_NEWS
            if leg.prot:     flags += DEEP_BENCH_STAR_FLOOR_PROT
            actions += SHADOW_LOG_ONLY
    if sport == NCAAB:                                flags += NCAAB_NOT_LIVE_ELIGIBLE
    if lv.live and lv.blowout_flag:                   flags += LIVE_<flag>; actions += MONITOR_ONLY
    emit row(schema="cla624.benchlive.v1", p_used=q.mid, p_shift=0, flags, actions)
```

The Python version is in `CLA-624_scripts/cla624_bench_live_gate.py`, with 12 self-test cases. It is **not executed**; run `--selftest` first.

**If promoted (not now):** the only change would be in the ticket builder. A leg flagged `DEEP_BENCH_STAR_FLOOR` is not used as a `*PROT` anchor; take the next eligible player's `*PROT` floor instead. Probabilities are never shifted.

### 7.2 Shadow output schema `cla624.benchlive.v1` (one JSON row per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla624.benchlive.v1` |
| `leg_id`, `sport`, `game_id`, `team`, `player_id`, `stat`, `side`, `strike` | str/num | Leg identity |
| `ask`, `prot` | num, bool | Kalshi ask and the `*PROT` series flag |
| `bench` | obj | `bshc`, `ngc`, `mm10`, `known_team`, `known_player`, `deep`, `star`, `star_band` |
| `news` | obj | `n_out`, `n_out_after_quote`, `vac_min`, `own_status`, `own_status_after_quote` |
| `quote` | obj | `quote_age_s`, `quote_to_tip_s`, `width`, `mid`, `dk_spread_move`, `dk_steam` |
| `live` | obj | `live`, `period`, `margin`, `blowout_flag` |
| `flags` | list[str] | Sorted, unique |
| `actions` | list[str] | Any of `REQUOTE`, `SHADOW_LOG_ONLY`, `MONITOR_ONLY` |
| `p_used` | num | The mid; the leg probability is not changed |
| `p_shift` | num | Always 0.0 |

### 7.3 Pre-bet snapshot additions

Add `bench`, `news.n_out_after_quote`, `quote.quote_to_tip_s` and `flags` to the immutable pre-bet snapshot written before placement. No change to the placer's behaviour.

### 7.4 Post-mortem miss causes (stage D extension)

The causes are assigned in this order:
1. `deep_bench_star` — flag set, and minutes within 4 of `mm10`;
2. `minutes_blowout` — abs final margin ≥ 20 and minutes 4+ under `mm10`;
3. `minutes_roster` — a teammate returned, so the roster is not matched, and minutes 4+ under;
4. `minutes_other`;
5. `rate`.

---

## 8. Promotion criteria (all required; Blaine's sign-off last)

1. **Forward data only.** Games opened after Blaine approves the forward test; the Dec 27+ holdout stays sealed until then.
2. **Sample size.**
   - At least 100 flag A legs at ask ≥ 0.90, from at least 40 games and at least 12 distinct teams.
   - No team may contribute more than 20% of the legs.
   - At about 5 flagged legs per NBA slate-day, that takes about 20 slate-days.
   - If the true gap is half the discovery estimate (−6 pp), about 400 legs are needed, roughly 75 slate-days.
3. **Statistic.** Game-clustered forward t ≥ 3.0 on (hit − last mid) with no shift fitted on forward data. The walk-forward Brier gain must also be positive with t ≥ 3.0.
4. **`*PROT` subset.** At least 40 flagged `*PROT` legs with the same sign. A placed-leg check by unique ticker and side must show the same sign.
5. **Robustness.**
   - The effect survives dropping BOS, GS and UTAH.
   - It survives restricting to quotes ≤ 2 h old.
   - It is not explained by `mm10_rm`, the roster-matched minutes reference: re-run with that reference and the gap must remain.
6. **Ledger.** Every version tested is counted in the multiple-testing ledger (this brief adds about 171 looks to the bench-depth family). Holm-adjusted p < 0.05 across the family.
7. **Paper first.** Single-contract paper tracking for at least 2 weeks before any ticket-builder change.

The shallow-bench NO watch item and the deep-bench news split (w2) each need their own pre-registered forward test under the same rules. They are not promoted along with flag A.

---

## 9. Other core sports

| Sport | Bench-depth analogue | Status |
|---|---|---|
| NHL | Fourth-line and third-pair TOI share; backup goalie | Goalie configuration is covered by CLA-110 (the effect is fading). Skater depth has no tested lead; no per-shift data on disk |
| NFL | Snap-share continuity, depth-chart changes after injury | Covered by the NFL receiving and rushing twins (CLA-081, CLA-118, CLA-321): vacated share is priced. No bench-depth lane |
| NCAAF | Bowl opt-outs (who sat) | CLA-062 game table; a different mechanism (opt-outs, not depth). No lane |
| MLB | Bullpen depth and usage | Off-season; no current slate. Out of scope for this brief |

---

## 10. Red-team notes (Maya)

- **Same-sample problem.** Flag A was found on this panel. Sections 3.1–3.3 show that live variables do not explain it away; they do not show it is real. Only the forward criteria in §8 can.
- **Cluster count.** Several cells (shallow NO, deep news) rest on 14–18 game clusters. A clustered SE with that few clusters is biased low, so treat their z values as optimistic by perhaps 10–20%.
- **Selection in the tracker.** The tracker stops quoting players with news (CLA-607 trap), so "late news" cells are small and selected.
- **Complement inflation.** Non-deep YES 90c+ points/rebounds legs run +2 to +5 above the mid. Part of the flag A contrast is the complement running hot, which CLA-103's "mid is calibrated" result does not show at the pooled level. Judge the flag against the mid, not against the complement.
- **Unexecuted code.** The Python gate has not been run. Its thresholds are copied from the jq programs, but parity is not proven.
- **ESPN coverage gaps.** The summaries miss 8–9 boxes per team near the end of the window, so as-of bench share for late-December slates uses older games.

---

## 11. Reproduction

Run the programs in `CLA-624_scripts/README.md` in order: J1–J4 build the extracts, then P1–P9 produce every table in section 3.

| Check | Value |
|---|---|
| Joined NBA legs | 12,818 |
| Flagged at any ask | 307 (296 at width ≤ 5c) |
| Halftime panel | 2,560 |
| NCAAB joined legs | 11,889 (50 without a DK open) |
| Line-score games | 344 (14 with one overtime, 1 with two) |
