# CLA-872: Live and sharp-market integration of the CLA-810 leg-selection rules (follow-through on CLA-810 / CLA-786 / CLA-756 / CLA-724), pass 3

Claude Architect, Worker 8 (The Architect/Professor). Written 2026-12-30, about 1:20 to 2:30 AM PT. This is research, specification and an **unexecuted** prototype only.
- No bets were placed and no RFQs were created or accepted.
- No SQLite database was opened, including `odds_hist.db`, and no `-wal`/`-shm` file.
- No production code or daemon was touched, and nothing was committed or pushed. The Dec 27 research-only hold applies.

**Scope.** Six core sports only. NBA is the only sport with joined sharp-book lines in the files on disk, so every new number here is NBA. NHL, NFL, NCAAF and MLB get specifications and thresholds marked untested. NCAAB stays off every live-eligible cell.

**Holdout.** Leg outcomes come from games on Dec 3–26. The DraftKings lines (ESPN `pickcenter`) stop at Dec 25. No Dec 27+ leg, outcome, fill or settlement was opened.

**Method.**
- `python3` needs approval in this runner, so every number comes from inline `jq` over JSONL files already on disk.
- Programs, check values and traps are in `CLA-872_scripts/README.md`.
- The jq work ran locally in seconds, so no heavy compute was sent to Runpod (`cos108_offload.sh` was not needed).

**Personas.** Devon built the tests. **[Maya]** marks red-team notes. **[Sora]** marks cross-domain ideas.

---

## 0. Bottom line

**0 promotions. One new shadow lead, S872-1 (steam-compressed extreme legs). CLA-869's S869-1 is downgraded: it does not replicate on the population at the live floor. Two CLA-810 rules are confirmed under steam: C-NBA (no game cap) and "the mid is `p_leg`". CLA-810's S810-2 band deficit is re-explained: it sits in steam games.** No live behaviour changes. No boost is authorised.

CLA-810 settled the leg card's caps and bands without any live, sharp or news input. This pass joins its 9,298-leg NBA tracker population to the DraftKings open→close spread and total for each game (7,075 legs, 88 games), and to the CLA-868 horizon panel (the T−4.5 h quote and the player's own injury label). It asks whether CLA-810's rules still hold once sharp-book steam and news are known at placement.

1. **The Kalshi mid absorbs sharp-book steam (L1, L2).**
   - With the spread moved ≥ 2 points against the player's team, legs hit at the mid:
     - YES: +1.3 pp (SE 2.2), 237 legs.
     - NO: +0.5 pp (SE 1.6), 535 legs.
   - With the total moved ≥ 4 points, no bucket departs from the mid in the expected direction.
   - A leg selected at T−4.5 h hits at its T−4.5 h mid in every steam bucket. The Kalshi mid then drifts by at most 0.25c on average to the last quote.
   - **Rule: never boost or demote a leg on book steam. Re-read the mid at submit.** This confirms CLA-810 I1 and CLA-868 under steam.
2. **S869-1 (spread against the team, on YES floors) does not replicate on the population at the live floor (L10).**

   | Population family floors (PTS/REB/AST YES), spread moved ≥ 2 against | Legs | Games | Hit − mid |
   |---|---:|---:|---:|
   | Mid 0.85+ | 201 | 29 | **+0.9 pp** (SE 2.4) |
   | Mid 0.80+ | 284 | 29 | −2.0 pp |
   | F3 only | 45 | 5 | −12.3 pp |

   - CLA-869's −12.1 pp was measured on placed legs, and the F3 row is where most of it lives.
   - On placed `*PROT` floors with lines (L9), the cell is 9 misses against 4.4 expected, but it comes from only 5 games.
   - **S869-1 stays a shadow re-quote trigger, not a hold.**
3. **No NBA game cap is needed even in steam games (L3).**
   - Steam games: team D 0.89, game D 0.69.
   - Calm games: team D 1.00, game D 0.99.
   - (One leg per player per date; 577 legs per arm.)
   - **C-NBA stands.** A shared steam shock does not create a within-game miss correlation that the mid fails to price.
4. **New lead S872-1: when a total move pushes a player prop to 94c or more on the side the move favours, the mid overshoots (L6, L7).**
   - The legs are NO ceilings in games whose total fell ≥ 4, and YES floors in games whose total rose ≥ 4.
   - Mid 0.94–0.99: **17 misses against 7.1 expected (167 legs, 22 games; −5.9 pp, SE 2.1)**.
   - The ratio is about 2.4× in every fold (F1 5/2.1, F2 10/4.1, F3 2/0.9).
   - Misses are spread out: at most 2 in any game, and 12 of 15 games have at least one.
   - A walk-forward offset (earlier dates only, shrunk) improves out-of-sample Brier by −20.4 × 10⁻⁴ per leg and wins on **9 of 10 dates**.
   - Every other band × steam cell is calibrated (−0.3 to +1.2 pp).
   - **[Maya]** I found the cell by scanning 24 band × total × side cells, it rests on 22 games, and 153 of its 167 legs are NO. Its z of 2.8 falls well short of the family Holm bar of 4.2. **Shadow only.**
5. **S810-2 re-explained (L6).**
   - CLA-810's 96–98c NBA NO deficit (−1.0 pp) is **+0.2 pp in calm games (186 legs) and −2.7 pp in steam games (195 legs)**. It is S872-1 seen from a different angle.
   - Proposal for the shadow: replace S810-2's flat −1 pp Dabble expectation with the S872-1 flag. Calm-game 96–98c NO legs then get no haircut.
6. **News and the copy tax under live signals (L4, L5).**
   - Own-player injury tags (Day-To-Day or Questionable) on settled legs hit at or above the mid: NO +1.1 (92 legs), YES +6.0 (47 legs). Survivorship applies: players who sat were voided.
   - CLA-810's copy-heavy legs (on 10+ tickets: 7 misses against 4.4 expected) were **not** stale, steamed or late:
     - 1 of 32 had a quote older than 2 h;
     - 0 had Kalshi steam against them;
     - 1 was placed in the final 30 minutes.
   - Their median first-to-last placement span was **279 minutes**. So the fix is to re-read the quote and news **on every copy**, not to add a probability haircut.
7. **Dabble 16 (L8).** I replayed CLA-810's D1 policy (rank by mid, one leg per player, ≤ 3 per game, top 3 slips per date) on NBA:

   | Variant | Slips | Hits per slip | Expected | All 16 hit (expected) |
   |---|---:|---:|---:|---|
   | Baseline | 27 | 15.44 | 15.46 | 15 (15.65) |
   | S872-1 hold | 27 | **15.56** | 15.43 | **16** (15.26) |
   | S872-1 hold, F2–F3 only (rule learned on F1) | 24 | 15.50 | 15.44 | 13 (13.73) |
   | Baseline, F2–F3 only | 24 | 15.38 | 15.47 | 12 (14.12) |
   | Hold every steam game | **12** | 15.33 | 15.47 | — |
   | Hold injury-tagged players | 27 | 15.41 | 15.46 | — |
   | Select at T−4.5 h | 18 | 15.50 | 15.43 | — |

   - The S872-1 hold builds every slip and adds 1 all-16 slip. The walk-forward split (F2–F3) gives the same +0.12 hits per slip.
   - Holding every steam game loses slips without gaining hits.
   - Holding injury-tagged players does nothing.
   - Selecting at T−4.5 h scores the same as the later mid on the same legs (15.50 against 15.44).
   - **Early selection is free. A blanket steam hold is not.**
8. **Kalshi impact today is nil; the shadow impact is small.**
   - On Kalshi, S872-1 would touch `*PROT` 96c+ star floors in games whose total rose ≥ 4. Placed data has 19 such legs from 1 game (2 misses against 2.4 expected), so there is no placed evidence.
   - In dollars: at the walk-forward offset (−2.2 pp), one flagged 0.975 leg costs **about $0.23 per $10 of expected ticket payout**. At the raw −5.9 pp it costs about $0.60.

---

## 1. What this pass adds (no repeats)

| Earlier brief | What it settled | What CLA-872 adds |
|---|---|---|
| CLA-810 (input) | Caps C1, C3, C-WAVE, X810-1, C-DAB; mid = `p_leg` in every band; S810-1 copy flag; S810-2 96–98c band; reach (N8) | All of these re-tested **conditional on sharp-book steam and news**. S810-2 explained by steam; C-NBA under steam; copy tax against live signals |
| CLA-868 (pass 3, Findings) | Horizon panel; Kalshi drift not a signal; early-game in-play block | The same horizon panel joined to **sportsbook** steam; early selection tested inside steam buckets; Dabble replay at T−4.5 h |
| CLA-869 (pass 3, CLA-807) | S869-1 spread-against hold on placed YES family legs (−12.1 pp); L6 in-game minutes hook | **Population replication of S869-1 at the live floor (null)**; placed `*PROT` floor split |
| CLA-871 (pass 3) | Odds API poll age p90 16.5 min; R8 20-minute booster rule | The staleness rule reused for the steam features S872 needs (§9) |
| CLA-765 / CLA-806 | Re-buy after a rise (RW1); price memory retired | Copy-heavy legs (K ≥ 10) checked for staleness, steam and lateness: none |
| CLA-114 / CLA-708 | Kalshi lags ESPN news by 10–20 min | Lag guard in the gate (§9.3); own-label null on settled legs |

---

## 2. Data and as-of discipline

| Input | Rows used | Role |
|---|---:|---|
| `CLA-810_scripts/t810.jsonl` | 9,298 NBA legs (Dec 3–26; `w1 ≤ 0.05`; `m1` in [0.80, 0.99)) | Population (CLA-810 N4–N7 universe) |
| `CLA-869_scripts/g869.jsonl` | 346 NBA games; DK open/close spread and total (ESPN `pickcenter`) | Steam features; joined on ESPN game id → 7,075 legs, 88 games, Dec 3–25 |
| `CLA-868_scripts/hz868.jsonl` | NBA rows: T−4.5 h quote and own-player injury label at T−4.5 h and last pre-tip | Early selection; news |
| `CLA-765_scripts/l765.jsonl`, `contracts765.jsonl` | 10,953 placed ticket-legs; 5,487 slate × contract rows | Placed classes × steam (L9); copy count × live signals (L4) |

Definitions:
- `mva` = spread move **against the player's team**, close − open of that team's line. Team side: the first team of the Kalshi game code is the away team (verified: `CLECHI` is CLE at CHI).
- `dtot` = DK total, close − open.
- A **steam game** has |`mva`| ≥ 2 or |`dtot`| ≥ 4.
- Residual = hit − mid, in pp, with SE clustered by game.

As-of limits (these govern the live specification in §9):
- DK *close* is the line at tip. `m1` is the last tight Kalshi mid before tip, so comparing them tests whether the market priced the move by its end. It is not a forecast from an earlier time.
- The early-selection test (L2) uses the T−4.5 h mid. The share of the DK move that came after T−4.5 h is **unknown**, because no intraday DK series is on disk. The Kalshi mid moved ≤ 0.25c on average after T−4.5 h, even in steam games.
- The DK *open* is the ESPN opener, whose time is unknown (usually the day before). A live build must define `open` as the first consensus the Odds API 5M feed saw (§9.2) and re-validate the threshold on that definition.
- Injury labels are the player's own. The tracker has no teammate-out field, so teammate news reaches this pass only through the spread and total moves (a star ruled out moves both).

---

## 3. L1 and L2: does the mid absorb sharp-book steam?

### 3.1 Population, mid 0.85–0.99

| Side | Spread toward ≥ 2 | Flat | Spread against ≥ 2 | Total down ≥ 4 | Down 2–4 | Flat | Up 2–4 | Up ≥ 4 |
|---|---|---|---|---|---|---|---|---|
| NO (ceilings): n, hit − mid (SE) | 641, −0.5 (1.2) | 2,481, +0.7 (0.6) | 535, +0.5 (1.6) | 613, −0.9 (1.3) | 275, −0.3 | 1,949, +0.7 | 418, +0.1 | 402, +2.1 (1.5) |
| YES (floors): n, hit − mid (SE) | 243, 0.0 (2.0) | 1,013, +1.7 (1.0) | 237, +1.3 (2.2) | 248, −0.9 (2.2) | 120, +4.5 | 776, +1.7 | 194, +5.4 | 155, **−3.9** (2.4) |

- Spread moves leave both sides at the mid.
- Total moves run the "wrong" way for a naive steam rule:
  - unders (NO) **gain** when the total rises (+2.1);
  - overs (YES) **lose** when the total rises (−3.9).
- That is the signature of over-reaction, not under-reaction (§5.2). Following steam ("total up → back the over") would have lost.

### 3.2 Selected at T−4.5 h (6,761 legs with a tight T−4.5 h mid)

| Side | Bucket | Legs | Hit − mid at T−4.5 h | Hit − last mid | Mean drift, last − T−4.5 h |
|---|---|---:|---:|---:|---:|
| NO | spread toward ≥ 2 / flat / against ≥ 2 | 398 / 1,706 / 363 | 0.0 / +1.3 / +0.6 | −0.3 / +1.2 / +0.6 | +0.24c / +0.16c / −0.07c |
| NO | total down ≥ 4 / flat / up ≥ 4 | 495 / 1,717 / 255 | −0.9 / +1.2 / +3.4 | −0.9 / +1.0 / +3.2 | +0.06c / +0.15c / +0.25c |
| YES | spread toward / flat / against | 155 / 718 / 159 | −0.3 / +1.1 / +0.1 | −0.2 / +1.2 / +0.3 | −0.12c / −0.05c / −0.11c |
| YES | total down / flat / up | 206 / 735 / 91 | −0.1 / +1.3 / −1.9 | −0.1 / +1.5 / −1.9 | +0.02c / −0.11c / +0.02c |

- The Brier difference between the T−4.5 h mid and the last mid is ≤ 1.2 × 10⁻³ in every cell, and in 10 of 12 cells it is within ±0.5 × 10⁻³.
- **A leg picked 4.5 hours early is priced as well as at the last quote, even in steam games.** This supports the standing order to place early after injury checks.

---

## 4. L3: are CLA-810's caps still right when a game steams?

One leg per player per date (the highest mid), mid 0.85–0.98. D = Σ_u (M_u − E_u)² / Σ_u Σ m(1 − m) over units with ≥ 2 legs.

| Games | Side | Team: units / legs / misses / expected / D | Game: units / D |
|---|---|---|---|
| Calm | both | 88 / 577 / 34 / 33.1 / **1.00** | 44 / 0.99 |
| Calm | NO | 88 / 462 / 29 / 25.8 / 1.14 | 44 / 1.12 |
| Calm | YES | 42 / 92 / 3 / 5.8 / 0.54 | 36 / 0.65 |
| Steam | both | 88 / 577 / 31 / 33.4 / **0.89** | 44 / **0.69** |
| Steam | NO | 85 / 456 / 25 / 25.3 / 1.01 | 44 / 0.85 |
| Steam | YES | 33 / 84 / 3 / 5.4 / 0.60 | 33 / 0.68 |

- A sharp move is a shared shock. If the mid failed to price it, same-game legs would co-miss and D would rise above 1.
- D does not rise above 1 in steam games. **C-NBA (no NBA game cap beyond one per player) holds under steam.**
- NHL C3 (team D 1.66 in CLA-810) could not be conditioned on goalie or total news: there are no NHL lines on disk. NHL stays a specification (§9.4).

---

## 5. L6 and L7: the S810-2 band, and S872-1

### 5.1 The 96–98c NBA NO band split by live context

| Split | Legs | Games | Hit % | Mid | Hit − mid (SE) |
|---|---:|---:|---:|---:|---|
| All (CLA-810 S810-2) | 495 | 113 | 95.6 | 96.6 | −1.0 (0.9) |
| **Calm game** | 186 | 43 | 96.8 | 96.6 | **+0.2 (1.2)** |
| **Steam game** | 195 | 43 | 93.8 | 96.6 | **−2.7 (1.7)** |
| Total down ≥ 4 | 67 | 15 | 88.1 | 96.6 | **−8.5 (3.8)** |
| Total flat | 267 | 62 | 97.4 | 96.6 | +0.8 (0.9) |
| Total up ≥ 4 | 47 | 9 | 93.6 | 96.6 | −3.0 (4.3) |
| Spread against ≥ 2 / flat / toward ≥ 2 | 54 / 262 / 65 | — | — | — | −2.1 / −1.5 / +0.3 |
| Kalshi drift since T−4.5 h: fell ≥ 1c / flat / rose ≥ 1c | 16 / 255 / 69 | — | — | — | −2.4 / −1.3 / −2.2 |
| By market: AST / PTS / REB / 3PT | 136 / 79 / 146 / 134 | — | — | — | +0.4 / +1.0 / −2.7 / −1.8 |

The band deficit lives in steam games, especially those where the total fell. Kalshi's own drift does not separate it.

### 5.2 Band × total move × side (all NBA legs with lines, mid 0.85–0.99)

| Side, band | Total down ≥ 4: n, misses / expected, residual | Flat | Up ≥ 4 |
|---|---|---|---|
| NO 85–90 | 269, 30 / 34.2, +1.6 | 1,118, +0.2 | 157, +3.0 |
| NO 90–94 | 191, 17 / 15.6, −0.7 | 873, +0.9 | 139, +2.5 |
| NO 94–96 | 77, 7 / 4.0, **−3.9** | 367, +0.3 | 53, +3.2 |
| NO 96–99 | 76, 8 / 2.5, **−7.3** | 284, +0.9 | 53, −2.4 |
| YES 85–90 | 132, −1.3 | 623, +3.9 | 80, **−3.7** |
| YES 90–94 | 83, −0.1 | 368, +0.8 | 61, **−3.0** |
| YES 94–99 | 33, 2 / 1.6 | 99, +1.5 | 14, 2 / 0.6 |

The NO residual in total-down games falls steadily with band: +1.6, −0.7, −3.9, −7.3.

Pooled by whether the total move favours the leg's side:

| Side vs total move (\|dtot\| ≥ 4) | Mid band | Legs | Games | Misses / expected | Hit − mid (SE) |
|---|---|---:|---:|---|---|
| Move favours the leg | **≥ 0.94** | **167** | **22** | **17 / 7.1** | **−5.9 (2.1)** |
| Move favours the leg | 0.85–0.94 | 601 | 24 | 67 / 65.0 | −0.3 (1.3) |
| Move opposes the leg | ≥ 0.94 | 139 | 24 | 6 / 5.9 | 0.0 (1.9) |
| Move opposes the leg | 0.85–0.94 | 511 | 24 | 48 / 54.3 | +1.2 (1.3) |

**S872-1 (steam-compressed extreme leg).**

- Definition: `side_with_total_move` and |`dtot`| ≥ 4 and mid ≥ 0.94. "With the move" means NO on a player prop when the total fell, or YES when it rose.
- By fold: F1 5 / 2.1, F2 10 / 4.1, F3 2 / 0.9. By side: NO 15 / 6.4, YES 2 / 0.7.
- Threshold sensitivity (NO, 94c+): `dtot` ≤ −2: −2.1 pp; ≤ −3: −3.5; **≤ −4: −5.6 (z −2.7)**; ≤ −5: −5.3; ≤ −6: −4.5 (5 games).
- Spread split inside the cell (spread against ≥ 2 / flat / toward ≥ 2): 4 / 1.8, 8 / 2.9 and 3 / 1.7 misses against expected. It is not a spread effect.
- Per-game misses: 15 games, 12 with ≥ 1 miss, none with more than 2. The cell is not driven by one game.

**Mechanism hypothesis.**
- Makers (or the sportsbooks they copy) appear to apply a total move as a shift in the player's mean without widening the tail.
- On a leg already near certainty, the shifted log-odds become over-confident.
- The opposing side and the mid bands stay calibrated, which is what a fixed-variance shift predicts.

**[Sora]** This is option-style **vol compression**: an extreme-strike option repriced on a spot move with constant implied volatility goes too cheap or too rich in the tail. Test it in other markets with the same structure: tail-total ladders and alternate spreads.

### 5.3 Walk-forward (L7)

Design: for each date, the cell offset = mean(y − m1) on strictly earlier dates × n/(n + 100); p = clamp(m1 + offset). OOS ΔBrier is relative to the raw mid (negative is better).

| Cell | OOS legs | Dates | ΔBrier × 10⁻⁴ per leg | Dates better | Raw residual |
|---|---:|---:|---:|---:|---:|
| **S872-1, side-symmetric** | 160 | 10 | **−20.4** | **9 of 10** | −5.9 |
| S872-1, NO only (total down ≥ 4, 94c+) | 146 | 9 | −17.4 | 8 of 9 | −5.4 |
| S872-2 mirror: NO 85–94, total up ≥ 4 (positive offset) | 259 | 6 | −4.4 | 4 of 6 | +2.8 |
| Control: NO 94c+, total flat | 626 | 13 | +2.0 | 8 of 13 | +0.6 |
| Control: NO 85–94, total down ≥ 4 | 424 | 9 | +6.3 | 4 of 9 | −0.3 |
| Control: YES, total up ≥ 4 | 136 | 6 | −4.9 | 3 of 6 | −4.5 |
| Control: YES, total down ≥ 4 | 230 | 9 | +7.1 | 2 of 9 | −1.3 |
| Control: YES, spread against ≥ 2 | 225 | 12 | +5.1 | 7 of 12 | +1.3 |

- This is the first learned offset in this rule family to beat the mid out of sample on most dates. (CLA-810 N4: 11 of 12 cells lost.)
- The 9-of-10 sign test gives p ≈ 0.011 one-sided.
- The mean learned offset is −2.2 pp.
- **[Maya]**
  - The cell and the −4 threshold were chosen after the §5.2 scan, so the walk-forward shows stability, not independence.
  - Only 22 games carry it, and it fails Holm (|z| 2.8 against 4.2).
  - The placed set cannot replicate it: placed NO ceilings at 94c+ with lines number 18.
  - **No `p_leg` change. Shadow plus a Dabble expectation note only.**

---

## 6. L4 and L5: news labels and the copy tax under live signals

### 6.1 Own-player injury label (population, mid 0.85–0.99)

| Side | Label at last pre-tip quote | Legs | Hit − mid (SE) | Path T−4.5 h → last: none→none / none→tag / tag→none / tag→tag |
|---|---|---:|---|---|
| NO | Not listed | 4,659 | +0.4 (0.4) | 3,374 +0.6 / 13 +8.7 / 30 −0.4 / 39 +7.5 |
| NO | Day-To-Day or Questionable | 92 | +1.1 (2.9) | |
| YES | Not listed | 1,947 | +0.8 (0.7) | 1,440 +0.2 / 4 +12.1 / 15 −4.3 / 29 +3.2 |
| YES | Day-To-Day or Questionable | 47 | +6.0 (3.7) | |

- On settled legs a tag is not a miss signal. Its risk is the **void or scalar** path (CLA-808: 1.1%) plus the minutes risk CLA-869 L6 handles in game.
- **Rule: a tag change since selection triggers a re-quote after the CLA-114 lag guard. It is not a drop and not a boost.**

### 6.2 Copy count against pre-bet live signals (placed contracts, not NCAAB, placer mid ≥ 0.80)

| Distinct tickets K | Contracts | Misses / expected (last price) | Median first → last span | Quote > 2 h old at last copy | Price rose ≥ 2c | Kalshi steam against ≤ −2c | Last copy < 30 min before start: misses / expected |
|---|---:|---|---:|---:|---|---:|---|
| 1 | 2,115 | 225 / 247.5 | 0 min | 344 (33 / 40.9) | — | 18 | 298: 28 / 33.6 |
| 2–3 | 872 | 92 / 103.6 | 16 min | 139 (12 / 14.6) | 36: 6 / 3.6 | 9 | 148: 12 / 17.0 |
| 4–9 | 435 | 52 / 47.8 | 125 min | 39 (5 / 5.3) | 27: 6 / 2.1 | 0 | 51: 9 / 4.9 |
| **10+** | 32 | **7 / 4.4** | **279 min** | 1 | 2: 1 / 0.2 | 0 | 1 |

- The copy tax (K ≥ 10) is not explained by stale quotes, Kalshi steam or late placement.
- Its one live feature is **time**: the last copy goes out about 4.6 hours after the first. Any news in that window (a teammate ruled out, a minutes restriction) reaches later copies only if the placer re-reads news for each copy.
- The 4–9 bucket's re-buy-after-rise cell (6 / 2.1) is CLA-765's RW1 again.
- Late copies are null when pooled: 49 misses against 55.5 expected.
- **Rule G-COPY (construction): every copy of a leg re-runs the full submit gate (§9.3) against its own quote, poll and news timestamps.** This adds no `p_leg` change. It complements C-WAVE (≤ 2 tickets per wave) and S810-1.

---

## 7. L9 and L10: the live-eligible Kalshi classes under steam

Placed unique pregame NBA legs with lines, ask 0.85–0.995, against the placer mid:

| Class | All: n, games, misses / expected | Spread against ≥ 2 | Total down ≥ 4 | Total up ≥ 4 |
|---|---|---|---|---|
| `*PROT` YES floors | 199, 12, 27 / 24.1 (−1.4) | 36 legs, 5 games: **9 / 4.4** | 32 legs, 2 games: 7 / 3.9 | 19 legs, 1 game: 2 / 2.4 |
| Tail-total NO | 36, 16, 2 / 5.1 (+8.7) | 9: 0 / 1.1 | 5: 0 / 0.7 | 4: 1 / 0.5 |
| Alternate spread NO | 37, 16, 2 / 5.1 (+8.4) | 6: 0 / 1.5 | 5: 0 / 0.6 | 3: 0 / 0.4 |
| Standard YES (vetoed, V2) | 362, 53, 41 / 39.7 | 46: 6 / 4.8 | 48: 9 / 5.3 | 59: 9 / 6.6 |
| Player NO ceiling (vetoed on Kalshi, V4) | 801, 62, 64 / 92.2 | 110: 13 / 12.1 | 109: 8 / 12.4 | 92: **2 / 9.9** |

What this means for each leg type:

- **Protected star floors.**
  - The `*PROT` spread-against cell points the same way as CLA-869, but it rests on 5 games.
  - The population at the live floor (0.85+) is +0.9 pp on 201 legs and 29 games.
  - Reading: on placed legs, the placer's picks plus a few news games create the gap; the market itself does not.
  - S869-1 stays **REQUOTE plus a forced injury refresh**. It is never a hold.
- **Independent extreme tail-total and spread boosters.** These look fine in steam games: 0 misses against 4.8 expected across all moved cells, on tiny samples.
  - A total move away from a NO-Over booster line is priced into its mid. No boost.
  - Booster gates remain CLA-871's R8 poll age (≤ 20 min) and BP-88 floors.
- **Right-tail breakouts.**
  - None pass the live card: a breakout is a standard YES (V2) or a `*PROT` under 96c (V3).
  - §3.1 adds a reason not to chase them in total-up games: population YES floors run −3.0 to −3.9 pp there, the same over-reaction as S872-1.
- **Mirror (S872-2).** Player NO ceilings at 85–94c in total-up games beat the mid:
  - population: +2.5 to +3.0;
  - placed: 2 misses against 9.9 expected.
  - That matters for Dabble only. Kalshi bars player NO ceilings, and a boost needs promotion. **Shadow only.**

---

## 8. L8: Dabble 16 under live holds

The replay uses CLA-810's D1 policy on NBA tracker legs at mid 0.85–0.99: sort by mid, one leg per player, ≤ 3 per game, disjoint 16-leg slips, the top 3 slips per date.

| Variant | Slips | Hits per slip | Expected | All 16: realized / expected | ≥ 15 hits | Mean mid |
|---|---:|---:|---:|---|---:|---:|
| V0 baseline (mid) | 27 | 15.44 | 15.46 | 15 / 15.65 | 24 | 96.6 |
| **V1 S872-1 hold** (NO 94c+, total down ≥ 4; switch to the next leg) | 27 | **15.56** | 15.43 | **16 / 15.26** | **26** | 96.4 |
| V1 on F2–F3 only (rule learned on F1) | 24 | 15.50 | 15.44 | 13 / 13.73 | 23 | — |
| V0 on F2–F3 only | 24 | 15.38 | 15.47 | 12 / 14.12 | 21 | — |
| V2 hold every steam game | **12** | 15.33 | 15.47 | 5 / 7.0 | 11 | 96.7 |
| V3 hold injury-tagged players | 27 | 15.41 | 15.46 | 14 / 15.64 | 24 | 96.6 |
| V4 select at T−4.5 h (rank and price by the T−4.5 h mid) | 18 | 15.50 | 15.43 | 12 / 10.12 | 16 | 96.4 |
| V4b the same legs priced at the last mid | 18 | 15.44 | 15.44 | 12 / 10.24 | 14 | 96.5 |

Reading:
- V1 removes 45 flagged legs (1.7 per slip) and adds +0.12 hits per slip, both in-sample and on the F1-learned F2–F3 split.
- **V1's 27 slips are too few to distinguish +0.12 from 0. Every top slip still fills, so V1 is cheap. It stays a shadow note until the forward criteria in §12 are met.**
- V2 shows that a blanket steam hold destroys slip supply (12 of 27 slips) and buys nothing.
- V3 is null.
- V4 shows that **selecting at T−4.5 h costs nothing**.
- The NHL rule still applies: wait for the ~2:30 PM PT goalie and injury reports before finalizing.
- In dollars: if each swapped leg moves its hit probability from about 0.938 (the walk-forward price) to a calibrated 0.955, the all-16 probability rises about 1.8% per swapped leg, or about 3% per slip. That is about **$0.30 more expected payout per $10 of expected payout**. Blaine sets his own Dabble stakes.

---

## 9. Integrated live specification (gates, timing, staleness; no boosts)

### 9.1 Placement timeline (all times PT)

| Step | When | What runs | Blocks if |
|---|---|---|---|
| S0 pool build | Morning, or ≥ 4.5 h before the first start | `prewarm_pool.py` (GET-only). Rank by mid; apply the CLA-810 card (V1–V6, C1, C3, C-TOT, C-WAVE without exemption) | — |
| S1 sharp snapshot | Every Odds API 5M poll | Per event: `total_open` (the first consensus total seen), `total_now`, `home_spread_open`, `home_spread_now`, `poll_age_min` | — |
| S2 news check | NBA after each official injury report; NHL after ~2:30 PM PT goalies; NFL after inactives (90 min before kickoff); MLB after lineups | Injury snapshot ≤ 15 min old; status change and teammate-out diff since S0 | NHL Dabble finalize waits for goalies (standing order) |
| S3 submit gate (per leg, **per copy**) | Within 2 min of each order | Re-read the Kalshi quote; check poll age; compute `dtot` and `mva`; run `kalshi_gate` / `dabble_gate` | Any REQUOTE reason; HOLD; BLOCK |
| S4 post-fill audit | Immediately | Immutable pre-bet snapshot with the CLA-872 shadow fields; verify the fill against `data/real_kalshi_combos.jsonl` and `data/real_bets/` | — |
| S5 in-game | During games | **G-LIVE-ALL: no in-play legs.** In-game state feeds only (a) the post-mortem elapsed-share tag of each miss (CLA-868) and (b) CLA-869's L6 minutes-deficit shadow note. Cash-out stays locked OFF | — |

### 9.2 Feature definitions

| Field | Definition | Source and staleness |
|---|---|---|
| `dtot` | `total_now − total_open` (consensus median across books in the 5M feed) | `poll_age_min` ≤ 20, else REQUOTE (CLA-871 R8) |
| `mva` | Spread move against the player's team: home `spread_now − spread_open`; away is the negative | Same |
| `side_with_total` | (`side` = NO and `dtot` < 0) or (`side` = YES and `dtot` > 0), player props only | — |
| `sh872_steam_extreme` (S872-1) | `side_with_total` and \|`dtot`\| ≥ T_sport and `p_leg` ≥ 0.94. T_sport: NBA 4.0 (tested); NFL 3.0, NCAAF 4.0, NHL 0.5, MLB 1.0 (**untested**, about 0.3 SD of close−open totals) | — |
| `sh872_tot_up_mid_no` (S872-2) | NO player prop, 0.85 ≤ `p_leg` < 0.94, `dtot` ≥ T_sport | — |
| `sh869_spread_against` (S869-1) | YES player floor and `mva` ≥ 2.0 (NBA). NFL 1.5 and NCAAF 2.5 untested | — |
| `kq_age_min` | Minutes since the Kalshi quote was read | ≤ 2, else REQUOTE |
| `news_age_min` | Minutes since the injury snapshot | ≤ 15, else REQUOTE |
| `news_changed` | Own status changed or a teammate turned Out since S0 | REQUOTE after the 20-min lag guard (CLA-114) |
| `sh810_leg_ticket_count` | Copies of this `ticker:side` on the slate so far, including this one | C-WAVE HOLD at 2 per wave; flag at ≥ 10 |
| `p_leg` | Tight submit mid (width ≤ 5c), else the ask. **Never offset by any CLA-872 flag** | — |

### 9.3 Gate table (Kalshi parlays; `*PROT` mandatory on YES props; Protected Picks on every ticket)

| Code | Action | Condition | Evidence |
|---|---|---|---|
| V1–V6 | BLOCK | CLA-810 card (NCAAB, standard YES, `*PROT` < 96c, player NO ceilings, width > 8c, never relax a veto for reach) | CLA-810 |
| G-LIVE-ALL | BLOCK | The game has started | CLA-763/868 |
| R-KQUOTE | REQUOTE | `kq_age_min` > 2 | CLA-778 (the submit quote is binding) |
| R-SHARP | REQUOTE | Team-line or total booster and `poll_age_min` > 20 | CLA-871 R8 |
| R-NEWS | REQUOTE | `news_age_min` > 15 | CLA-114 |
| N-OUT | HOLD | The player is Out | — |
| N-CHANGED | REQUOTE (≥ 20 min after the news stamp) | `news_changed` | CLA-114; §6.1 |
| N-GOALIE | REQUOTE | NHL team line or total booster with the goalie unconfirmed | Standing order |
| C-WAVE | HOLD (switch player) | `sh810_leg_ticket_count` would exceed 2; no model-gap exemption (X810-1, pending Blaine) | CLA-810 N2/N3 |
| G-COPY | Re-run all of the above for each copy | — | §6.2 |
| S869-1 | Shadow plus a forced R-NEWS refresh | `sh869_spread_against` | §7: population null at 0.85+ |
| S872-1 | Shadow only | `sh872_steam_extreme` | §5 |
| **Boosts** | **None** | No live signal earns a boost: steam passes through (§3), and S872-2 is shadow-only | §3, §5.3 |

Ceiling-rung rule: if the safer rung on a player is capped by C-WAVE, or is HOLD for any reason, **switch to a different player**. Never take that player's tighter rung.

### 9.4 Sport-by-sport notes

- **NBA:** fully specified above. C-NBA (no game cap) holds under steam (§4).
- **NHL:**
  - C3 (one player NO per team) stays for Dabble.
  - S872-1 at T = 0.5 goals is **untested**, because no NHL lines are on disk. First forward test: tail-total NO boosters (NO Over 9.5) with goalie confirmation as a REQUOTE trigger.
- **NFL / NCAAF:** S872-1 at 3.0 / 4.0 points and S869-1 at 1.5 / 2.5 points are untested. Inactives (90 minutes before kickoff) are the news trigger.
- **MLB:** no December Kalshi legs. The specification only: lineups and starting pitchers are the news trigger, and the total threshold is 1.0 run.
- **NCAAB:** never on live tickets. It may be logged as a shadow control only.

### 9.5 Pseudocode

```
pool = prewarm_pool(min_price = Blaine_floor)                   # S0, GET-only
cands = card810(pool)                                            # V1-V6, C1, C3, C-TOT
for ticket in waves:
    for leg in sort(cands, key=-mid):
        sharp = odds5m[leg.event]; news = injuries[leg.player or leg.team]
        d = kalshi_gate(leg, sharp, news, copies[leg])            # §9.3, per copy (G-COPY)
        if d.action == REQUOTE: requeue(leg, after = max(2 min, lag_guard)); continue
        if d.action in (HOLD, BLOCK): continue                    # switch player, never a tighter rung
        ticket.add(leg, p_leg = d.p_leg)                          # tight submit mid, never offset
        copies[leg] += 1
        write_shadow(cla872.live_leg_shadow.v1, leg, d)
    if sum(-ln p_leg) < ln(rung): report not reachable; post the reachable multiple or skip   # CLA-810 V6
place only on Blaine's explicit request, with --stake in dollars, Protected Picks on, never --skip-audit
```

The prototype `CLA-872_scripts/cla872_live_leg_gate.py` uses the standard library only and was **not executed**. It contains `veto`, `staleness`, `kalshi_gate`, `dabble_gate`, `shadow_flags`, `dabble_expected_hits`, `shadow_row` and a `--selftest` with 12 hand-checked asserts. Examples:
- a `*PROT` YES at 0.95 is BLOCKed;
- a stale quote gives REQUOTE, never a drop;
- a third copy gives HOLD;
- an S872-1 Dabble flag is set;
- an NCAAB leg and an in-play leg are BLOCKed;
- a booster with a 45-minute poll gives REQUOTE;
- a teammate newly Out gives REQUOTE.

It is not wired into the placer or the pool builder.

---

## 10. Shadow-output schema

**`cla872.live_leg_shadow.v1`** (one row per leg per copy):
- Leg and quote: `schema`, `slate_date`, `ticket_label`, `ticker`, `side`, `sport`, `cls`, `game_id`, `player_key`, `ask`, `bid`, `width`, `quote_age_min`.
- Gate: `action` (PASS / REQUOTE / HOLD / BLOCK), `reasons[]`, `p_leg`.
- Steam and copy flags: `sh872_dtot`, `sh872_spread_against`, `sh872_tot_steam_top_no`, `sh872_tot_up_mid_no`, `sh869_spread_against`, `sh810_leg_ticket_count`, `sh810_copy_heavy`, `sh810_band_9698`.
- Feed stamps: `sharp_poll_age_min`, `total_open_src_ts`, `total_now_ts`, `news_snapshot_ts`, `news_changed`.
- `outcome` is filled only after settlement.

**`cla872.ticket_shadow.v1`:**
- `ticket_label`, `rung_target`, `posted_mult` = 1/Π ask, `n_legs`, `E_win` = Π `p_leg`.
- `n_s872_flags`, `n_s869_flags`, `requotes_before_submit`, `max_quote_age_min`, `max_poll_age_min`.
- `outcome_all_hit`, `misses`, and `miss_elapsed_share[]` (post-mortem only).

**`cla872.dabble_shadow.v1`:**
- `slip_id`, `n_legs` (must equal 16), `exp_hits_mid`, `exp_hits_shadow` (S872-1 at mid − 0.022), `p_all16_mid`.
- `n_s872_flags`, `games`, `max_per_game` (≤ 3), `hits`.

**`cla872.monitor.v1`** (weekly):
- `week`, `s872_n`, `s872_misses`, `s872_expected`, `s872_wf_dBrier`.
- `s869_n`, `s869_resid`, `steam_game_D_team`, `steam_game_D_game`, `copy_k10_n`, `copy_k10_misses`, `copy_k10_expected`.

---

## 11. Worked examples

1. **`*PROT` star floor in a total-up game (Kalshi).**
   - Setup: an NBA `*PROT` PTS 20+ at ask 0.97 / bid 0.96 (mid 0.965). The total rose from 226.5 to 231.5 (`dtot` +5), the poll is 4 minutes old, the quote was read 30 seconds ago, and the news snapshot is 6 minutes old with no change.
   - Result: PASS at `p_leg` 0.965, with `sh872_steam_extreme` = true (YES side, total up, 94c+).
   - Nothing changes on the ticket. The shadow records the flag, and the post-mortem scores it.
   - At a $2.50 stake the shadow cost at the walk-forward −2.2 pp is 2.5 × M × Π p × 0.023. For a 20x ticket with Π p ≈ 0.05, that is about **$0.06 of expected payout**.
2. **The fourth wave wants the same leg.**
   - The leg is already on 2 tickets: C-WAVE gives HOLD.
   - Switch to the next player's `*PROT` 96c+ floor. Never take this player's tighter rung.
   - The next player's leg re-runs S3 with its own timestamps (G-COPY).
3. **A teammate is ruled out at 4:05 PM.**
   - All of that team's legs get N-CHANGED, then REQUOTE no earlier than 4:25 PM (the 20-minute lag guard), then a fresh Kalshi read.
   - If the mid has moved, the new mid is used. No boost is given for the beneficiary's floor.
4. **Dabble 16, NBA plus NHL.**
   - Rank by mid with one leg per player, ≤ 3 per game, and C3 on NHL NO. Wait for the 2:30 PM goalie reports.
   - Two candidate NO ceilings at 0.965 and 0.96 come from a game whose total fell from 231 to 226. Both carry S872-1.
   - Policy today: keep the ranking. The shadow expectation is 15.30 − 0.044 hits.
   - If Blaine later approves the V1 hold, switch both to the next best legs from other games. The slip stays exactly 16 legs.
5. **NHL tail-total NO Over 9.5 booster.**
   - Its 5M poll is 27 minutes old: R-SHARP gives REQUOTE.
   - After the re-poll at 3 minutes old, with the goalie confirmed: PASS.
   - A total drop from 6.5 to 6.0 is **not** a boost. The mid already prices it (§3).

---

## 12. Promotion and kill criteria (frozen now; scored only on slates after this report)

1. **S872-1 (steam-compressed extreme leg).**
   - A Dabble hold, or any `p_leg` offset, needs all of the following:
     - ≥ 300 forward flagged legs on ≥ 40 games and ≥ 15 dates;
     - realized misses ≥ 1.5 × expected;
     - walk-forward ΔBrier < 0 at a game-clustered t ≤ −3.0;
     - Holm on the cumulative ledger;
     - Backtest 05 first;
     - Blaine's yes.
   - Kill it if forward misses are ≤ 1.1 × expected after 150 legs.
2. **S872-2 (mirror).** Never a boost without the same bar. Kill it if the forward residual is ≤ 0 after 300 legs.
3. **S869-1.**
   - Upgrade it to HOLD only if both hold:
     - the population (not placed) floors at ≥ 0.85 with `mva` ≥ 2 run ≤ −4 pp over ≥ 300 legs and 40 games;
     - placed `*PROT` floors agree in sign.
   - Retire it if the population cell is ≥ 0 after 300 legs.
4. **C-NBA under steam.** Re-open it if forward steam-game team or game D > 1.3 over ≥ 100 units.
5. **G-COPY.** This is a construction rule with no probability change. It needs Blaine's yes, not a t-stat.
   - Supporting check: on forward copies placed ≥ 60 minutes after first use, the share whose news or quote changed between copies.
6. **Staleness thresholds** (2 min Kalshi, 20 min sharp, 15 min news, 20 min lag guard) are operational. Review them if the REQUOTE rate is > 30% of legs on any slate, because supply would be choked.
7. Every probability promotion still needs a forward t ≥ 3.0, an untouched holdout, a ledger entry and Blaine's yes. Stakes are flat dollars at Blaine's request; always pass `--stake`.

---

## 13. Multiple-testing ledger (this pass)

| Family | Cells | Best cell | Max \|z\| |
|---|---:|---|---:|
| L1 steam passthrough | 28 | YES total up 2–4: +5.4 (SE 2.5) | 2.2 |
| L2 T−4.5 h selection | 12 | NO total up ≥ 4: +3.4 | 1.7 |
| L3 D under steam | 12 | calm NO team D 1.14 | — |
| L4 copy × live signals | 20 | K 4–9, last copy < 30 min: 9 / 4.9 | 1.8 |
| L5 injury labels | 12 | NO tag→tag +7.5 | 2.4 |
| L6 band splits, band × total, thresholds, folds | 63 | NO 94c+ total down ≥ 4 | 2.7 |
| L7 walk-forward offsets | 7 | S872-1: 9 of 10 dates | (sign p 0.011) |
| L8 Dabble variants | 8 | V1 +0.12 hits | — |
| L9 placed classes | 41 | `*PROT` spread against: 9 / 4.4 | 1.2 |
| L10 S869-1 replication | 9 | F3 −12.3 | 1.2 |
| S872-1 side-symmetric pooling | 4 | 17 / 7.1 | 2.8 |
| **Total** | **≈ 216** | | |

- The running family total is about 1,190 (through CLA-810) + 216 ≈ **1,410**. Holm at that size needs |z| ≥ 4.2.
- **No cell is promotable.** File: `CLA-872_scripts/multiple_testing_ledger.jsonl`.

---

## 14. Maya and Sora

**[Maya]**

1. *"Close-line steam is known only at tip, and you compare it with a pre-tip mid."* Correct. L1 tests whether the market priced the move by its end, not whether it forecast it. L2 (selection at T−4.5 h) is the as-of test, and it is null. The NO half of S872-1 survives at T−4.5 h too: −6.2 pp against the T−4.5 h mid on 130 legs, with a mean later drift of only +0.3c. The live definition of `dtot` must come from the 5M feed at submit, and the threshold must be re-validated on that definition (README trap 5).
2. *"S872-1 is a post-hoc cell."* Yes. The walk-forward shows the sign is stable once chosen, and it rests on 22 games. It goes to shadow with frozen thresholds (§12). I logged every cell scanned (§13).
3. *"S869-1's population null may be because the tracker lacks the specific stars Blaine plays."* Partly. CLA-808 says the `*PROT` mid equals its standard twin's mid, so the population floor is the right market proxy. The placed `*PROT` cell has only 5 games, and its direction agrees. It stays a re-quote trigger.
4. *"The Dabble replay uses tracker props, not Dabble's own board."* Correct, as in CLA-810 N7. Dabble grades end Dec 11.
5. *"Injury tags on settled legs are survivorship-biased."* Yes. The test says a tag does not predict a miss given the player played. It does not measure void risk.

**[Sora]: three contrarian hypotheses** for `research/dreamer/CONTRARIAN_BACKLOG.md`. They are listed here only, because this brief allows writes to the report folder only.

1. **Vol-compression map.** Treat each player prop ladder as an option chain. After a total move, fit the implied mean and the implied SD from all rungs of the ladder. S872-1 predicts the implied SD *shrinks* on total moves when it should not. Test: compare the ladder-implied SD before and after moves of ≥ 4 points against realized dispersion, using pre-bet quotes only. If confirmed, the fix is a variance-preserving re-price, which beats a cell offset.
2. **Hazard view of the copy window.** The K ≥ 10 legs live on the slate for about 4.6 hours. Model news arrival as a Poisson hazard per team (injury report times), and the copy-tax miss rate as a function of the news hazard integrated over the first-to-last span. If misses scale with the integrated hazard, G-COPY is the complete fix.
3. **Mirror booster: under-reacted opposite side.** In total-up games, player NO ceilings at 85–94c beat the mid (S872-2). On Kalshi the analogous live-eligible leg is a **team-total NO on the opponent** of the steamed team. Check whether team-total NO legs in steam games beat their mid on December placed and tracker data, then forward-shadow it as a booster candidate (BP-88 floors apply).

---

## 15. Files

- `research/claude_architect/reports/cla-872_live_and_sharp_market_integration_follow_through_on_report_c.md` (this report)
- `research/claude_architect/reports/CLA-872_scripts/README.md` (joins, programs, check values, traps)
- `research/claude_architect/reports/CLA-872_scripts/j872.jsonl` (9,298 NBA legs × DK lines × horizon and injury fields)
- `research/claude_architect/reports/CLA-872_scripts/q7_placed_steam.jsonl` (placed classes × steam cells)
- `research/claude_architect/reports/CLA-872_scripts/multiple_testing_ledger.jsonl`
- `research/claude_architect/reports/CLA-872_scripts/cla872_live_leg_gate.py` (prototype, not executed)

Inputs were read only. No database, network call, production file or Dec 27+ outcome was used.

Related briefs: CLA-114, 708, 724, 756, 763, 765, 769, 781, 786, 801, 806, 807, 808, 810, 868, 869, 871.
