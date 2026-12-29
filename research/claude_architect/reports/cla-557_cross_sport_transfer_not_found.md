# CLA-557 — Cross-sport transfer: "Not found"

Claude Architect, Worker 2. Written 2026-12-28, 02:11 to about 02:45 AM PT. This is research, specification and prototype work only. No bet, order, RFQ or cash-out was placed. No SQLite database was opened. No production code was edited, nothing was committed and nothing was pushed. No result from a game on Dec 27, 2026 or later was opened.

Every number comes from single-line inline `jq` programs. The runner asked for approval on `python3 -c`, so **the Python in section 9 has not been executed**. Programs, extracts and outputs are in `CLA-557_scripts/` (see its `README.md`; the headline programs are repeated in section 12).

---

## 1. Verdict

**What the topic means.** "Not found" is the closing heading of `research/discovery/2026-12-24_discovery.md`: the scout searched for new subreddits, GitHub repos and Kaggle pages and verified none. Like CLA-465, I read the transferable idea as a state of evidence: **at bet time or audit time, we looked for a piece of information and did not find it.** The question for this brief is whether that state changes how often a leg hits, and whether the answer differs by sport.

I tested it on every placed Kalshi leg from Dec 3–26 (10,953 placements; 5,524 unique contracts; NBA 3,585, NCAAB 576, NFL 496, NHL 861, NCAAF 6; MLB 0 because it is the offseason). Each leg was tagged with seven "not found" flags: no ask, no bid, no fill row, no tracker quote before placement, no model probability, no NBA injury-report row, and no Protected Picks `true` on the ticket. Each flag was then tested four ways: against an as-of class baseline, inside date × class strata, against the leg's own price, and with a walk-forward offset scored by Brier.

**Short answer:**

1. **Missing evidence does not mark losing legs in any sport once price is controlled.** In NBA, legs with no recorded ask, fill row, bid or Protected Picks flag hit within ±1 pp of their price, the same as legs with full evidence (dz −0.2 to −0.5). NHL and NCAAB "not found" legs run *above* price. NFL has too little priced data to say (section 4).
2. **The big raw gaps are composition, not information.** Inside date × class strata, NBA legs on Protected-Picks-off tickets hit 12.6 pp less (SE 2.8), and NBA no-fill-row legs 10.8 pp less (SE 3.8). Against their own price the gaps disappear: Protected-Picks-off legs are +0.7 vs +0.3 pp. They were cheaper legs, not worse-informed ones.
3. **The apparent winners are the quote-quality trap.** "No model probability" legs beat price by +7.1 pp (NBA), +29.6 (NCAAB) and +15.8 (NHL). All of that comes from empty-book and out-of-band quotes in early December (fold A: +35 to +40 pp). By Dec 22–26 it is −0.6 to +1.4 pp. A walk-forward offset makes test Brier worse in every sport where it can be fit (NBA 0.119 → 0.130, NHL 0.114 → 0.138).
4. **Sport-specific "searched, found nothing" states are priced:**
   - **NBA injury report.** "Not listed" legs ran +0.7 pp (n 1,823), the same as legs with no lookup at all (+0.5, n 1,379).
   - **NFL inactives.** Legs placed before the inactives list ran −4.1 pp vs price, against −1.8 after (z −0.45).
   - **Book absence.** Empty-book and no-bid legs beat their as-of baseline by as much as tight-quote legs (NBA +5.7 vs +4.8; NHL +5.5 vs +4.7).
5. **Tickets: no "not found" veto beats random in any sport.** Dropping flagged legs rescues about as many tickets as dropping the same number at random (for example NBA no-ask 6 vs 8.3, NFL no-model 10 vs 9.0, NHL no-tracker 3 vs 5.2). The only lever above random is again `*PROT` YES under 96c (NBA 16 vs 7.9). That lever is already known and already the standing rule.
6. **What does transfer is an audit problem, and it differs sharply by sport.** The forward tracker never quoted an NFL leg (857 of 857 placements had no tracker row). A tracker fallback price can be recovered for 68% of NCAAB missing-ask legs, 23% NBA, 12% NHL, and 0% NFL or NCAAF. Protected Picks `false` appears on NBA (26 tickets), NFL (8) and NHL (12) placements. No NCAAB leg was ever placed on a ticket that recorded Protected Picks `true`.

**Promotions: 0.** I logged about 180 looks in the multiple-testing ledger (`CLA-557_scripts/multiple_testing_ledger.jsonl`). The largest |z| values (3.96, 3.88, 3.49) all fail the stratum, price or walk-forward check.

**What to implement (research → Blaine review; nothing goes live without his yes):**

| ID | Item | Type | Sports | Evidence |
|---|---|---|---|---|
| F557-1 | **FOUND gate as an audit control, not a hit-rate veto.** Refuse or hold a live ticket unless each leg has an ask, a bid or an explicit `bid_absent` tag, a timestamp, and a model or mid probability, and the order carries `protected_picks: true`. | Pre-bet audit | All | §5, §6; CLA-465 F1 |
| F557-2 | **Tracker coverage for NFL and NCAAF series.** Add the KXNFL*/KXNCAAF* series to the forward tracker's research capture so that a pre-placement quote exists. Today 100% of NFL legs lack one. | Data | NFL, NCAAF | §6.2 |
| F557-3 | **Tracker fallback price in the post-mortem.** When the placer record is missing, use the last tracker ask/bid before placement, tagged `price_src: tracker`. Never impute from the class baseline. | Post-mortem | NBA, NCAAB, NHL | §6.1 |
| F557-4 | **Quote-state tag beside every price.** Empty-book and out-of-band prices are not probabilities (NHL empty-book NO ceilings priced at 60c hit 80%). Calibration panels must exclude or tag them. | Calibration hygiene | All | §4.3 |
| S557-1 | Shadow only: **NBA "found on injury report" mirror.** Legs whose player is listed Day-To-Day or Questionable at bet time (n = 11 so far; −7.9 pp, SE 10.2). Log it, do not act on it. | Shadow | NBA (→ NHL/NFL analogs) | §7.1 |

---

## 2. Data and leakage controls

| Item | Source | Notes |
|---|---|---|
| Placed legs, Dec 3–26 | `CLA-465_scripts/legs465b.jsonl` (built from the CLA-453/457 graded panels, the CLA-054 tracker snapshot and CLA-465's tracker rows for every placed ticker) | 10,953 placements, 277 tickets. CLA-465 checked ticker date tokens: 0 sealed Dec 27+ legs. |
| Ticket and fill metadata | `CLA-465_scripts/fillmeta465.jsonl`, `tickets465.jsonl` | Protected Picks flag read with `has()`, so `false` is kept. The jq `//` form folds `false` into "absent". My first build made that mistake and was rebuilt. |
| NFL kickoffs | `data/raw/nfl_games.csv` (2026 rows, `gameday` + `gametime` ET) | Used only for placement hours-to-kickoff |
| Not used | `master.db`, `pm.db`, `snapshots.db`, any `-wal`/`-shm`, the `:8787` app | Never opened |

**Baseline.** `base` = (prior hits + 17) / (prior legs + 20) for the same sport × class, from **strictly earlier dates**. It is shrunk toward 0.85 with 20 pseudo-legs. Tests that use `base` keep legs with at least 30 prior class legs.

**Price.** `p2` = the placer mid if recorded, else the placer ask, else the audit ask, else the **last tracker mid (or ask) logged before the placement timestamp**. Every input exists before placement. Side check: where both a placer price and a tracker ask exist, the mean gap is −0.5 to −4.2c by sport × side, so the tracker quote is on the leg's own side.

**Unit.** Unique contract (ticker × side). A flag is 1 if every placement of that contract had it, 0 if none did, and null (excluded) if mixed. Placement-level results are shown only in §3.1.

**Periods.** A = Dec 3–15, B1 = Dec 16–21, B2 = Dec 22–26. Walk-forward fits use d < Dec 22 and test on Dec 22–26.

**Flags (exact definitions).**

| Flag | Definition (per placement) | Sport coverage |
|---|---|---|
| `fA` no ask | placer ask `a` is null | Equals "untracked ticket" exactly in this panel |
| `fB` no bid | ask present and bid null or 0 | All |
| `fF` no fill row | quote class `qc == "NO_FILL_ROW"` | All |
| `fT` no tracker quote | zero tracker rows strictly before the placement timestamp | NFL and NCAAF: all legs |
| `fM` no model | `cal_p`, `model_p` and the tracker `cal_p` all null | All |
| `fI` no injury row | NBA leg whose last pre-placement tracker row has no injury field | NBA only; identical to `fT` in NBA here |
| `ppnt` / `ppf` | ticket Protected Picks not `true` / recorded `false` | NBA, NFL, NHL (NCAAB: never `true`) |

---

## 3. Results without a price control (why they mislead)

### 3.1 Placement level vs as-of class baseline (`p1_sport_flag.json`)

Each cell is n, hit %, residual vs base (pp), game-clustered SE (pp). "dz" compares flagged with unflagged.

| Sport | Flag | Flagged | Unflagged residual | dz |
|---|---|---|---|---|
| NBA | `fA` no ask | 749, 85.2%, −1.0 (2.0) | +0.3 | −0.57 |
| NBA | `fF` no fill row | 641, 83.6%, −2.7 (1.7) | +0.5 | −1.58 |
| NBA | `fT` no tracker | 3,406, 86.3%, −1.3 (1.6) | +1.8 | −1.50 |
| NBA | `ppnt` PP not true | 4,361, 85.4%, −1.4 (1.3) | +3.7 | **−2.77** |
| NCAAB | `fA` no ask | 78, 92.3%, +9.0 (3.1) | −9.5 | **+3.96** |
| NCAAB | `fT` no tracker | 84, 78.6%, −7.6 (5.1) | −7.7 | 0.02 |
| NFL | `fA` no ask | 188, 68.1%, −1.4 (5.0) | +4.5 | −0.77 |
| NFL | `fM` no model | 269, 70.3%, −1.2 (5.1) | +5.9 | −0.81 |
| NHL | `fA` no ask | 128, 91.4%, +5.2 (2.2) | +1.4 | 1.17 |
| NHL | `fT` no tracker | 1,119, 87.7%, +3.1 (2.7) | −2.6 | 1.29 |

### 3.2 Unique contracts within class × date strata (`p2_strat.json`)

| Sport | Flag | n flagged / unflagged (strata) | Flagged − unflagged, pp (SE) |
|---|---|---|---|
| NBA | `ppnt` | 199 / 879 (12) | **−12.6 (2.8)** |
| NBA | `fF` | 184 / 728 (13) | **−10.8 (3.8)** |
| NBA | `fA` | 227 / 1,372 (19) | −5.7 (3.3) |
| NBA | `fM` | 261 / 1,361 (17) | −4.8 (2.5) |
| NBA | `fT` | 481 / 1,612 (21) | +1.7 (1.8) |
| NCAAB | `fA` | 8 / 10 (1) | +17.5 (19.7) |
| NCAAB | `fT` | 66 / 288 (17) | −10.1 (5.1) |
| NFL | `ppf` | 26 / 22 (4) | +18.4 (13.2) |
| NHL | `fT` | 170 / 153 (4) | +2.6 (4.1) |

Read literally, the NBA rows say "no fill row" and "Protected Picks off" cost 11–13 pp. Every flagged NBA stratum falls in Dec 16–26, so these cells cannot be walk-forward tested on fold A. They also carry no price control. Section 4 adds one.

---

## 4. Results against the leg's own price (`p3_price.json`)

### 4.1 Main table: unique contracts with a pre-placement price

Columns: n, hit %, mean price %, hit − price (pp), binomial SE (pp), Brier.

| Sport | Flag | Flagged | Unflagged | dz |
|---|---|---|---|---|
| NBA | `fA` no ask | 115, 85.2, 85.6, **−0.3** (3.2), 0.122 | 2,896, 87.9, 86.8, +1.1 (0.6), 0.104 | −0.43 |
| NBA | `fB` no bid | 39, 87.2, 87.8, −0.6 (5.2), 0.103 | 3,135, +0.6 | −0.23 |
| NBA | `fF` no fill row | 115, 85.2, 85.8, −0.5 (3.2), 0.118 | 2,884, +1.0 | −0.46 |
| NBA | `fT` no tracker | 1,413, 86.9, 86.5, +0.4 (0.9), 0.111 | 1,828, +0.7 (0.8), 0.105 | −0.25 |
| NBA | `fM` no model | 180, 90.0, 82.9, **+7.1** (2.7), 0.106 | 2,877, +0.4 | 2.42 |
| NBA | `ppnt` PP not true | 2,317, 86.6, 85.9, **+0.7** (0.7), 0.114 | 861, 89.5, 89.3, +0.3 (1.0), 0.092 | 0.33 |
| NBA | `ppf` PP false | 155, 82.6, 83.0, −0.4 (3.0), 0.139 | 3,052, +0.6 | −0.33 |
| NCAAB | `fA` no ask | 10, 100, 75.0, +25 (13.3) | 511, +1.4 (1.7) | 1.76 |
| NCAAB | `fT` no tracker | 69, 76.8, 68.7, +8.1 (5.2), 0.200 | 491, +1.3 (1.6), 0.145 | 1.25 |
| NCAAB | `fM` no model | 38, 92.1, 62.5, **+29.6** (7.4), 0.182 | 518, +0.2 (1.6) | **3.88** |
| NFL | `fB` no bid | 16, 56.3, 85.8, **−29.5** (8.6), 0.331 | 223, −4.1 (2.5) | **−2.84** |
| NFL | `fF` no fill row | 8, 75.0, 89.5, −14.5 (10.8) | 198, −2.9 | −1.04 |
| NFL | `fM` no model | 39, 61.5, 74.7, −13.2 (6.7), 0.250 | 173, −1.7 (2.8) | −1.58 |
| NFL | `fT` no tracker | 289 (all), 78.9, 82.8, −3.9 (2.2), 0.157 | none | n/a |
| NFL | `ppf` PP false | 26, 92.3, 80.7, +11.7 (7.5) | 226, −7.0 (2.5) | 2.37 |
| NHL | `fT` no tracker | 410, 87.3, 81.6, +5.7 (1.8), 0.122 | 365, +1.5 (1.9), 0.125 | 1.60 |
| NHL | `fM` no model | 121, 84.3, 68.5, **+15.8** (4.0), 0.182 | 622, +1.0 (1.4), 0.117 | **3.49** |
| NHL | `ppf` PP false | 21, 100, 89.6, +10.4 (6.7) | 757, +3.5 | 1.01 |
| NCAAF | any | 2 priced contracts, both hit (91c) | none | n/a |

**NBA: the composition explanation holds.** Protected-Picks-off legs averaged 85.9c against 89.3c for Protected-Picks-on legs. Each group hits at its own price. The −12.6 pp stratum gap in §3.2 is a price gap.

### 4.2 Period splits: the "winners" are early-December artifacts

Each cell is the flagged n and hit − price in pp.

| Sport | Flag | A (Dec 3–15) | B1 (Dec 16–21) | B2 (Dec 22–26) | Unflagged B2 |
|---|---|---|---|---|---|
| NBA | `fM` | 14, +40.4 | 105, +7.1 | 61, **−0.6** | −0.4 |
| NBA | `fT` | 50, +14.1 | 508, +0.3 | 855, −0.4 | −0.1 |
| NCAAB | `fM` | 30, +34.7 | 8, +10.8 | 0 | n/a |
| NCAAB | `fT` | 34, +26.6 | 35, **−9.9** | 0 | n/a |
| NHL | `fM` | 50, +39.1 | 41, −2.0 | 30, +1.4 | +6.2 |
| NHL | `fT` | 149, +12.6 | 201, +1.7 | 60, +2.3 | +10.4 |
| NFL | `fM` | none | 19, −6.2 (unflagged −6.2) | 20, −19.8 | +5.8 |
| NFL | `fB` | none | none | 16, −29.5 | +0.3 |

### 4.3 Where the "no model" excess comes from: the price is not a probability

No-model legs cluster in quote states where the recorded ask or mid carries no information:

- **NHL `PROP_CEILING_NO`, no model: 137 placements**, mean price 60c, hit 80%. 87 of the 137 are `EMPTY_BOOK` and 23 are `OUT_OF_BAND`.
- **NCAAB `TAIL_TOTAL_NO`** (31; price 66c, hit 97%; 16 empty books) and **NCAAB `MONEYLINE_NO`** (48; price 79c, hit 100%; 12 empty books).
- **NBA `TAIL_TOTAL_NO`** (27; price 78c, hit 100%; 23 empty book or no fill row).
- **Inside tight quotes only**, the NBA no-model excess shrinks to +6.5 pp (n 66, SE 3.8) against +1.1 for the rest (z about 1.4). NHL is 10 legs (+14.2, SE 11). NCAAB is 2 legs and NFL none.

This is the CLA-125/CLA-545 quote-width finding seen through a different flag. The leg is not better because the model was missing. Its recorded "price" was a stale or empty-book number. Hence F557-4: tag the quote state beside every price and keep untagged empty-book prices out of calibration panels.

### 4.4 The NFL no-bid cell is the known `*PROT` < 96c failure

All 16 NFL no-bid contracts are Dec 26 `*PROT` YES passing, receiving or rushing floors priced 76–88c, from two games (CIN–IND, WAS–MIN). Among NFL `PROT_FLOOR_YES` contracts under 96c, legs with a bid ran −17.3 pp (n 57) and legs without one ran −8.4 (n 25). The missing bid adds nothing beyond the price band. NBA shows the same: under 96c, −2.1 pp with a bid (598) and −3.4 without (63); at 96c and above, 33 of 33 hit. The standing rule (*PROT YES needs 96c+, CLA-276/296) already covers this cell.

### 4.5 Walk-forward offset test (`p5_wf_brier.json`)

The test fits an additive offset δ (flagged minus unflagged hit − price) on d < Dec 22 and applies it to flagged legs on Dec 22–26.

| Sport | Flag | n train / test | δ (pp) | Test Brier at price | With offset | Verdict |
|---|---|---|---|---|---|---|
| NBA | `fA` | 95 / 20 | −2.6 | 0.0986 | 0.1000 | worse |
| NBA | `fF` | 95 / 20 | −2.6 | 0.0772 | 0.0779 | worse |
| NBA | `fT` | 558 / 855 | +0.5 | 0.1045 | 0.1046 | tie |
| NBA | `fM` | 119 / 61 | +10.1 | 0.1193 | 0.1303 | **worse** |
| NFL | `fM` | 19 / 20 | 0.0 | 0.2719 | 0.2719 | tie |
| NHL | `fT` | 350 / 60 | +5.3 | 0.0848 | 0.0852 | worse |
| NHL | `fM` | 91 / 30 | +20.0 | 0.1144 | 0.1381 | **worse** |
| All other sport × flag cells | | < 10 legs in a cell | | | | thin, untestable |

---

## 5. Ticket-level counterfactual: dropping "not found" legs vs dropping at random (`p7_ticket_cf.json`)

"Rescued" counts tickets with at least one miss where every miss was a flagged leg of that sport. "Random" is the expected count if the same number of legs per ticket were dropped at random.

| Sport | Flag | Tickets touched | Legs dropped | Rescued | Random |
|---|---|---|---|---|---|
| NBA | `fA` no ask | 34 | 828 | 6 | 8.33 |
| NBA | `fF` no fill row | 31 | 785 | 5 | 6.36 |
| NBA | `fM` no model | 56 | 979 | 6 | 6.73 |
| NBA | `fT` no tracker | 180 | 3,638 | 29 | 24.32 |
| NBA | `ppnt` PP not true | 195 | 4,800 | 65 | 61.91 |
| NBA | **`*PROT` YES < 96c (control)** | 85 | 1,836 | **16** | **7.93** |
| NCAAB | `fA` / `fM` / `fT` | 11 / 35 / 48 | 78 / 119 / 151 | 0 / 0 / 0 | 0.08 / 0.04 / 0.05 |
| NCAAB | `ppnt` | 103 | 1,160 | 10 | 9.80 |
| NFL | `fA` | 27 | 307 | 9 | 7.70 |
| NFL | `fM` | 38 | 408 | 10 | 8.95 |
| NFL | `fT` | 87 | 857 | 10 | 9.22 |
| NHL | `fA` | 16 | 164 | 2 | 1.84 |
| NHL | `fM` | 34 | 401 | 2 | 2.82 |
| NHL | `fT` | 82 | 1,271 | 3 | 5.20 |
| NHL | `ppnt` | 138 | 1,930 | 10 | 10.29 |

Every "not found" flag lands within about 1.3× of random in every sport. The `*PROT` < 96c control is 2.0× random in NBA, matching CLA-465's pooled 26 vs 8.85.

---

## 6. What does transfer: audit coverage differs sharply by sport

### 6.1 Fallback recovery: how much "not found" evidence the tracker can find again

| Sport | Placements with no ask | Tracker price recovered | Placements with no model p | Tracker or placer price present |
|---|---|---|---|---|
| NBA | 900 | 208 (23%) | 1,054 | 362 |
| NCAAB | 78 | 53 (68%) | 121 | 96 |
| NHL | 180 | 22 (12%) | 420 | 262 |
| NFL | 307 | **0 (0%)** | 408 | 101 |
| NCAAF | 7 | 0 (0%) | 13 | 6 |

Missing-ask placements equal untracked-ticket placements exactly in this panel (NBA 900, NCAAB 78, NFL 307, NHL 180, NCAAF 7). That is CLA-465's finding B (45 tickets rebuilt from `GET /portfolio/fills`), now split by sport.

### 6.2 Structural "not found" by sport

| Sport | Structural gap | Size | Consequence |
|---|---|---|---|
| NFL | Forward tracker carries no KXNFL series | 857 / 857 placements without a pre-placement tracker quote | No independent pre-bet price; post-mortems depend on the placer record alone. 0% fallback. |
| NCAAF | Same | 13 / 13 | Same; only 3 games, so no statistics possible |
| NCAAB | No ticket ever recorded Protected Picks `true` | 104 tickets, 1,162 legs | Compliance unknown. NCAAB is now excluded from live tickets, so this is historical only. |
| NBA | Protected Picks `false` | 26 tickets, 696 legs | Zero `*PROT` legs on those tickets (CLA-465 C) |
| NFL | Protected Picks `false` | 8 tickets, 86 legs | Same failure crossing into NFL legs |
| NHL | Protected Picks `false` | 12 tickets, 21 legs | Same failure; NHL legs are NO ceilings and lines, so no *PROT market was needed |
| MLB | No December legs | 0 | Untestable until the 2027 season |

---

## 7. Sport-by-sport transfer: analog, data, expected effect, test plan

Each sport gets the same four headings. "Expected effect" is the effect on true leg hit probability given everything above.

### 7.1 NBA

- **Analog.** (a) Placer and fill evidence not found (ask, bid, fill row, Protected Picks flag). (b) Player not found on the ESPN injury report at bet time ("Not listed"). (c) No tracker quote and no model probability.
- **Data.** Complete. 3,585 unique contracts, tracker rows for 5 NBA series, and the injury field on 3,190 placements.
- **Result.** (a) Null vs price (−0.3 to −0.6 pp, dz −0.2 to −0.5). (b) "Not listed" +0.7 pp (n 1,823, SE 0.8) vs "no lookup" +0.5 (n 1,379, SE 0.9). (c) No-model +7.1 is a quote-state artifact that fades to −0.6 by B2.
- **Mirror (being found).** Players **listed** Day-To-Day ran 8 of 10 vs 88c average (−7.9 pp, SE 10.2), and the one Questionable leg missed. This is the opposite of "not found" and the only direction with a mechanism (minutes risk). It is far too small to act on: shadow S557-1.
- **Expected effect.** 0 ± 1 pp for "not found". For "listed", −3 to −8 pp on YES floors, unproven.
- **Test plan.** Keep F557-1 as an audit gate. Log S557-1 forward, and require 150 or more listed YES legs and a price-controlled t ≥ 3.0 on unseen dates before any proposal.

### 7.2 NFL

- **Analog.** (a) No tracker quote (structural, 100%). (b) Placement before the inactives list (about 90 minutes before kickoff), when the "who is out" evidence does not yet exist. (c) No bid on `*PROT` floors.
- **Data.** 496 unique contracts in 35 games; only 289 priced; kickoffs from `nfl_games.csv`.
- **Result.** (b) Legs placed 1.5 h or more before kickoff (203 contracts, 32 games, 81 priced) ran −4.1 pp vs price (SE 4.4). Legs placed later (275 contracts, 10 games, 182 priced; includes a few placed after kickoff) ran −1.8 (SE 2.5). The difference is −2.3 pp, z about −0.45, so null. CLA-465 found time-to-tip null pooled as well. (c) This is the *PROT < 96c lever, already covered (§4.4).
- **Expected effect.** 0 to −2 pp for early placement, which is within noise. The standing order to place early after injury checks stands.
- **Test plan.** F557-2 (tracker coverage) is the prerequisite: without pre-placement NFL quotes, no NFL leg test can be price-controlled. Re-test (b) once there are 300 or more priced NFL legs on each side of the 1.5 h line, with the inactives timestamp taken from the ESPN game summary rather than a fixed 90 minutes.

### 7.3 NHL

- **Analog.** (a) Starting goalie not confirmed at bet time. This is the NHL version of "searched, found nothing", and the one with a real mechanism. (b) Tracker quote or model probability not found.
- **Data.** (b) 861 unique contracts. (a) The CLA-110 goalie table has pre-game role, slot and quality for three seasons, but it is not joined to placed legs here. Placement time vs goalie confirmation time has no on-disk source; confirmation news is not archived with timestamps.
- **Result.** (b) No-tracker legs ran +5.7 pp vs price (SE 1.8) against +1.5 for the rest, but period A carries it (+12.6) and B2 is +2.3 against +10.4 for the rest. No-model +15.8 is the empty-book NO-ceiling artifact. The walk-forward offset worsens Brier.
- **Expected effect.** (b) 0. (a) CLA-110 found the backup-goalie effect on tails fading. The direct effect of *unconfirmed* status on placed legs is unknown and probably under 2 pp on NO ceilings.
- **Test plan.** Add a `goalie_confirmed_at_bet` field to the shadow schema (§8), sourced from the existing goalie-report capture at about 2:30 PM PT. After 200 or more NHL tail-total NO and team-total legs, compare confirmed vs unconfirmed inside 5c price buckets. Promote only at t ≥ 3.0 forward. The standing Dabble rule (wait for goalie and injury reports on NHL slates) stays as process, not as a measured edge.

### 7.4 NCAAB

- **Analog.** (a) No public injury report exists, so this is permanent "not found" for player status. (b) Untracked fills and empty books.
- **Data.** 576 unique contracts, Dec 3–23. 68% tracker fallback recovery.
- **Result.** Untracked legs hit 10 of 10 (price 75c). No-model legs +29.6 pp, all from early-December empty-book tail-total and moneyline NO quotes (fold A +34.7; B1, 8 legs, +10.8). No-tracker legs flip from +26.6 in A to −9.9 in B1. No walk-forward cell has 10 or more legs.
- **Expected effect.** 0. NCAAB is excluded from live tickets by standing order, so this is research only.
- **Test plan.** None for live use. If NCAAB is ever reconsidered, the precondition is a quote-state-tagged calibration panel (F557-4), because NCAAB has the highest share of empty-book prices.

### 7.5 NCAAF

- **Analog.** Bowl opt-outs not announced at bet time, and no tracker coverage.
- **Data.** 13 placements, 6 unique contracts, 3 games. All 13 lack tracker quotes and model probabilities. Fill rows are missing on 10.
- **Result.** Untestable (2 priced contracts, both hit).
- **Expected effect.** Opt-outs are a real mechanism for player props. CLA-531 found opt-outs priced on game lines.
- **Test plan.** F557-2 tracker coverage. Then log `optout_status_found` per leg through the bowl window. There is no realistic sample before the 2027 season.

### 7.6 MLB

- **Analog.** (a) Lineup not posted at bet time. (b) Probable pitcher listed TBD. (c) Home-plate umpire not assigned (umpire composition was null in CLA-541).
- **Data.** No December legs. Stats API schedules (`research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json`) carry probable pitchers but no lineup-post timestamps. Lineup-post time would need a forward capture.
- **Expected effect.** (a) Real for batter props: a batter not in the posted lineup voids or misses. On Kalshi K/outs floors, priced once the lineup posts. (b) Large for pitcher legs: never bet a K floor on a TBD starter.
- **Test plan.** Spring 2027: capture `lineup_posted_at`, `probable_status` and `ump_assigned_at` with every shadow row. Compare K-floor and hits-floor legs placed before vs after lineup post inside 5c price buckets. Pre-commit the same t ≥ 3.0 forward bar.

### 7.7 Priority areas named in the brief

| Area | Does "not found" matter? | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | Missing bid or fill adds nothing beyond the price band. Protected-Picks-off tickets held zero `*PROT` legs (CLA-465 C). | Keep *PROT YES ≥ 96c. F557-1 blocks any ticket without `protected_picks: true`. |
| Right-tail breakouts | No not-found flag tested at a right-tail rung. Standard YES props off Protected Picks hit at price. | None |
| Independent extreme tail-total boosters | Empty-book tail-total NO prices understate hit rates (NBA 27 for 27, NCAAB 30 of 31). That is quote noise, not edge. | F557-4: never size a booster from an empty-book price; use the as-of class baseline or wait for a tight quote. |
| Dabble 16-leg accuracy | CLA-465: 38 Dabble legs with no event id hit 26 vs 23.5 expected. Not a failure mode. | Keep the event cap keyed by player when the event id is not found. Dabble slips stay exactly 16 legs. |
| Combo multiplier efficiency | Untracked tickets have no leg prices, so multiplier efficiency cannot be audited for them (16% of stake in CLA-465). | F557-1 and F557-3 |
| Pre-bet / post-mortem auditing | This is where the topic transfers (§6). | F557-1 to F557-4 |

---

## 8. Shadow output schema: `cla557.found.v1`

One JSON line per candidate leg at build time (pre-bet), plus one per placed leg after the fill read-back (post-bet). Written beside the existing shadow feeds. It never changes leg selection.

```json
{
  "schema": "cla557.found.v1",
  "stage": "prebet | postfill",
  "ts_utc": "2026-12-28T20:15:03Z",
  "slate_date": "2026-12-28",
  "ticket_label": "D28W1",
  "ticket_id": null,
  "ticker": "KXNBAPTSPROT-26DEC28XXXYYY-...",
  "side": "yes",
  "sport": "nba",
  "leg_class": "PROT_FLOOR_YES",
  "found": {
    "ask": true, "bid": true, "fill_row": null, "tracker_quote": true,
    "model_p": true, "injury_row": true, "protected_picks_true": true,
    "event_id": true, "goalie_confirmed": null, "lineup_posted": null
  },
  "quote_state": "TIGHT | WIDE_5_7C | WIDE_BID_BACKED | NO_BID | EMPTY_BOOK | OUT_OF_BAND | NO_FILL_ROW",
  "price": 0.965,
  "price_src": "placer_mid | placer_ask | audit_ask | tracker_mid | tracker_ask | none",
  "price_age_s": 41,
  "injury_status": "Not listed | Day-To-Day | Questionable | Doubtful | Out | null",
  "flags": ["S557-1_LISTED"],
  "gate": "PASS | HOLD_NOT_FOUND | BLOCK_PP_FALSE",
  "gate_reasons": [],
  "notes": "shadow only; no selection effect"
}
```

Rules:

- `found.*` is `true`, `false`, or `null` when not applicable to the sport (for example `goalie_confirmed` outside NHL, or `injury_row` in NCAAB).
- `gate` is computed but **not enforced** until Blaine approves F557-1.
  - `BLOCK_PP_FALSE` if `protected_picks_true` is false, or (post-fill) the read-back flag is not `true`.
  - `HOLD_NOT_FOUND` if `ask`, `model_p` (or a tight mid), or the timestamp is missing.
  - Missing `bid` gives `HOLD` only for `*PROT` YES under 96c, which the price rule rejects anyway.
- `price_src: tracker_*` is allowed only in post-mortems (F557-3), never as a live sizing input.

---

## 9. Prototype (Python, **unexecuted**)

It is written against the jq stages in §12. It reads only JSONL files passed in by path, and opens no database or network connection.

```python
"""cla557_found_audit.py - shadow FOUND audit (research prototype, unexecuted).

Reads candidate/placed legs, tracker rows and fill metadata from JSONL paths;
writes cla557.found.v1 rows. No DB, no network, no order calls.
"""
from __future__ import annotations

import json
import sys
from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable

SCHEMA = "cla557.found.v1"
PROT_MIN_PRICE = 0.96          # standing rule (CLA-276/296)
SPORT_NA = {                  # found.* fields not applicable per sport
    "ncaab": {"injury_row", "goalie_confirmed", "lineup_posted"},
    "ncaaf": {"goalie_confirmed", "lineup_posted"},
    "nfl": {"goalie_confirmed", "lineup_posted"},
    "nba": {"goalie_confirmed", "lineup_posted"},
    "nhl": {"lineup_posted", "injury_row"},
    "mlb": {"goalie_confirmed"},
}


def _ts(s: str | None) -> float | None:
    """Parse '2026-12-26T12:00:45-08:00', '2026-12-25 16:50:59-08:00' or '... PT'."""
    if not s:
        return None
    s = s.replace(" PT", "-08:00")
    if len(s) > 10 and s[10] == " ":
        s = s[:10] + "T" + s[11:]
    try:
        return datetime.fromisoformat(s).astimezone(timezone.utc).timestamp()
    except ValueError:
        return None


def _iter_jsonl(path: str) -> Iterable[dict]:
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


@dataclass
class TrackerIndex:
    """Last tracker row strictly before a timestamp, keyed by 'ticker:side'."""
    rows: dict[str, list[tuple[float, dict]]] = field(default_factory=dict)

    def add(self, r: dict) -> None:
        t = _ts(r.get("t"))
        if r.get("l") is None or t is None:
            return
        self.rows.setdefault(r["l"], []).append((t, r))

    def finalize(self) -> None:
        for v in self.rows.values():
            v.sort(key=lambda x: x[0])

    def last_before(self, key: str, t: float | None) -> dict | None:
        v = self.rows.get(key)
        if not v or t is None:
            return None
        i = bisect_left([x[0] for x in v], t)   # strictly before t
        return v[i - 1][1] if i > 0 else None


def price_and_source(leg: dict, trk: dict | None) -> tuple[float | None, str]:
    if leg.get("mid") is not None:
        return leg["mid"], "placer_mid"
    if leg.get("a") is not None:
        return leg["a"], "placer_ask"
    if leg.get("a_aud") is not None:
        return leg["a_aud"], "audit_ask"
    if trk and trk.get("a") is not None and trk.get("b") is not None:
        return (trk["a"] + trk["b"]) / 2.0, "tracker_mid"
    if trk and trk.get("a") is not None:
        return trk["a"], "tracker_ask"
    return None, "none"


def found_block(leg: dict, trk: dict | None, pp: object, sport: str) -> dict:
    na = SPORT_NA.get(sport, set())
    f = {
        "ask": leg.get("a") is not None,
        "bid": leg.get("b") not in (None, 0),
        "fill_row": None if leg.get("qc") is None else leg.get("qc") != "NO_FILL_ROW",
        "tracker_quote": trk is not None,
        "model_p": any(leg.get(k) is not None for k in ("cp", "mp")) or bool(trk and trk.get("cp") is not None),
        "injury_row": bool(trk and trk.get("inj") is not None),
        "protected_picks_true": pp is True,          # explicit: False and "absent" both fail
        "event_id": leg.get("event_id") is not None if "event_id" in leg else None,
        "goalie_confirmed": leg.get("goalie_confirmed"),
        "lineup_posted": leg.get("lineup_posted"),
    }
    for k in na:
        f[k] = None
    return f


def gate(found: dict, leg: dict, price: float | None, stage: str) -> tuple[str, list[str]]:
    reasons: list[str] = []
    if found["protected_picks_true"] is not True:
        reasons.append("protected_picks_not_true")
        return "BLOCK_PP_FALSE", reasons
    if not found["ask"]:
        reasons.append("ask_not_found")
    if not found["model_p"] and leg.get("qc") != "TIGHT":
        reasons.append("no_model_and_no_tight_mid")
    if _ts(leg.get("ts")) is None and stage == "postfill":
        reasons.append("timestamp_not_found")
    is_prot_yes = "PROT-" in (leg.get("tk") or "") and leg.get("sd", "yes") == "yes"
    if is_prot_yes and not found["bid"] and (price is None or price < PROT_MIN_PRICE):
        reasons.append("prot_yes_no_bid_under_96c")
    return ("HOLD_NOT_FOUND" if reasons else "PASS"), reasons


def build_rows(legs_path: str, tracker_path: str, fillmeta_path: str, stage: str) -> Iterable[dict]:
    idx = TrackerIndex()
    for r in _iter_jsonl(tracker_path):
        idx.add(r)
    idx.finalize()
    pp_by_ticket: dict[str, object] = {}
    for r in _iter_jsonl(fillmeta_path):
        if r.get("id") is not None:
            pp_by_ticket[r["id"]] = r.get("pp")            # keep False distinct from missing
    for leg in _iter_jsonl(legs_path):
        sport = leg.get("sport", "")
        key = f'{leg.get("tk")}:{leg.get("sd", "yes")}'
        trk = idx.last_before(key, _ts(leg.get("ts")))
        pp = pp_by_ticket[leg["ticket"]] if leg.get("ticket") in pp_by_ticket else "absent"
        price, src = price_and_source(leg, trk)
        found = found_block(leg, trk, pp, sport)
        g, why = gate(found, leg, price, stage)
        inj = (trk or {}).get("inj")
        flags = ["S557-1_LISTED"] if sport == "nba" and inj in ("Day-To-Day", "Questionable", "Doubtful") else []
        yield {
            "schema": SCHEMA, "stage": stage,
            "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "slate_date": leg.get("d"), "ticket_label": leg.get("tag"), "ticket_id": leg.get("ticket"),
            "ticker": leg.get("tk"), "side": leg.get("sd", "yes"), "sport": sport,
            "leg_class": leg.get("cls"), "found": found, "quote_state": leg.get("qc"),
            "price": price, "price_src": src,
            "price_age_s": None if trk is None or _ts(leg.get("ts")) is None
                           else round(_ts(leg["ts"]) - _ts(trk["t"])),
            "injury_status": inj, "flags": flags, "gate": g, "gate_reasons": why,
            "notes": "shadow only; no selection effect",
        }


if __name__ == "__main__":
    legs, trk, fm, stage, out = sys.argv[1:6]
    with open(out, "w", encoding="utf-8") as fh:
        for row in build_rows(legs, trk, fm, stage):
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")
```

**Parity tests to write when Python is available.** These are specified, not written.

1. On `CLA-465_scripts/legs465b.jsonl` + `trk_rows.jsonl` + `fillmeta465.jsonl`, the count of `price_src == "tracker_*"` among `ask == false` rows should equal §6.1 (NBA 208, NCAAB 53, NHL 22, NFL 0). Small differences are possible because the prototype keys on `ticker:side` where the jq used the tracker `leg` field.
2. `gate == "BLOCK_PP_FALSE"` should cover every leg of the 26 NBA, 8 NFL and 12 NHL Protected-Picks-false tickets, and every leg of tickets with `pp` absent.
3. `found.protected_picks_true` must be `false` (not null) for a ticket whose fill metadata says `false`. This is the regression test for the jq `//` trap.
4. Timestamps with a space separator and a `" PT"` suffix both parse (this run hit the space form in the NFL pass).

---

## 10. Promotion criteria

The F557 items are audit and data controls. They make no hit-rate claim, so they need Blaine's review, not a t-stat:

- **F557-1 FOUND gate.** Replayed on Dec 3–26, it must block every Protected-Picks-false or absent ticket and every untracked ticket. It must pass every ticket that has full evidence. Show Blaine the block list and its dollars, and the 0 false blocks on compliant tickets, before he decides.
- **F557-2.** Research-side tracker capture of NFL/NCAAF series is GET-only. It needs only a check that it adds no betting credentials to research workers.
- **F557-3 / F557-4.** Post-mortem and calibration-panel tagging only; nothing feeds live sizing.

Any **hit-rate use** of a not-found or found flag (S557-1 or a future NHL goalie or MLB lineup flag) needs all of the following:

1. Pre-registration in the multiple-testing ledger before data collection.
2. At least 150 flagged legs per sport on dates after Dec 26 that were never used here.
3. Price-controlled (5c bucket) hit − price, with forward t ≥ 3.0 (player- or game-line-clustered, per CLA-549).
4. A walk-forward Brier improvement over the mid on the later half.
5. A ticket counterfactual that beats the random-drop control by at least 1.5×.
6. One untouched holdout window.
7. Blaine's explicit yes.

Nothing in this brief meets any of these.

---

## 11. Multiple-testing ledger

Saved as `CLA-557_scripts/multiple_testing_ledger.jsonl`, nine pass entries and about 180 looks:

| Pass | Looks | Largest \|z\| (cell) | Survives? | Why not |
|---|---|---|---|---|
| p1 as-of baseline | 32 | 3.96 (NCAAB untracked) | No | Stratum +17.5 (SE 19.7) |
| p2 strata | 45 | about 4.5 (NBA PP not true) | No | Price residual +0.7 vs +0.3 |
| p3 price | 45 | 3.88 (NCAAB no model) | No | Empty-book fold A only; B fades |
| p4 book state | 20 | about 1.7 | No | Below bar |
| p5 walk-forward Brier | 6 | n/a | No | Every offset worse or tied |
| p6 NFL inactives | 1 | 0.45 | No | Null |
| NBA injury status | 4 | about 0.8 | No | n 10 listed |
| `*PROT` no-bid check | 4 | about 1.0 | No | Subsumed by the < 96c band |
| p7 ticket rescue | 22 | n/a | No | Only the known *PROT < 96c lever beats random |

A Bonferroni bar at 5% two-sided over 180 looks is |z| ≥ 3.6. The three cells above it all fail a later control.

---

## 12. Appendix: headline programs (as run; absolute paths shortened to `S/` = `research/claude_architect/reports/CLA-557_scripts`)

The stage 1–3 builds are in `CLA-557_scripts/README.md`.

**p3: price residual by sport × flag with period splits**
```
jq -s -c 'def c: if length==0 then [0] else (length) as $n | [$n, ((map(.y)|add/$n)*1000|round/10), ((map(.p2)|add/$n)*1000|round/10), ((map(.y-.p2)|add/$n)*1000|round/10), (((map(.p2*(1-.p2))|add)|sqrt)/$n*1000|round/10), ((map((.y-.p2)*(.y-.p2))|add/$n)*10000|round/10000)] end; def cmp(f): (map(select(.p2!=null and f==1))|c) as $x | (map(select(.p2!=null and f==0))|c) as $o | {x:$x, o:$o, dz:(if $x[0]>0 and $o[0]>0 and ($x[4]+$o[4])>0 then (($x[3]-$o[3])/(($x[4]*$x[4]+$o[4]*$o[4])|sqrt)*100|round/100) else null end), per:(group_by(.per)|map(. as $P | [$P[0].per, ($P|map(select(.p2!=null and f==1))|c|.[0,3]), ($P|map(select(.p2!=null and f==0))|c|.[0,3])]))}; group_by(.sport) | map(. as $S | {s:$S[0].sport} + ([["fA","fB","fF","fT","fM","unt","ppnt","ppf","anyf"][] as $f | {key:$f, value:($S|cmp(.[$f]))}] | from_entries))' S/ulegs557b.jsonl > S/p3_price.json
```

**p4: book-not-found state vs as-of baseline; no-model inside tight quotes**
```
jq -s -c 'group_by(.tk+"|"+.sd) | map(.[0] + {qcs:(map(.qc)|unique), fMall:(map(.fM)|all), fManyx:(map(.fM)|any)}) | map(. + {q:(if (.qcs|index("EMPTY_BOOK")) or (.qcs|index("NO_BID")) then "NOBOOK" elif (.qcs==["TIGHT"]) then "TIGHT" elif (.qcs|index("NO_FILL_ROW")) and (.qcs|length)==1 then "NOFILL" else "OTHER" end)}) | map(select(.np>29)) | group_by(.sport) | map(. as $S | {s:$S[0].sport, q:($S|group_by(.q)|map((length) as $n | [.[0].q, $n, ((map(.y)|add/$n)*1000|round/10), ((map(.base)|add/$n)*1000|round/10), ((map(.y-.base)|add/$n)*1000|round/10), (((map(.base*(1-.base))|add)|sqrt)/$n*1000|round/10)])), tightM:($S|map(select(.q=="TIGHT" and .p2!=null))|group_by(.fMall)|map((length) as $n | [.[0].fMall, $n, ((map(.y)|add/$n)*1000|round/10), ((map(.p2)|add/$n)*1000|round/10), ((map(.y-.p2)|add/$n)*1000|round/10), (((map(.p2*(1-.p2))|add)|sqrt)/$n*1000|round/10)]))})' S/rows557b.jsonl > S/p4_book.json
```
Output (NBA): NOBOOK 228, 89.9%, base 84.2, +5.7 (2.4); NOFILL 239, −0.6 (2.4); OTHER 868, −4.9 (1.1); TIGHT 1,926, +4.8 (0.8). NCAAB: NOBOOK 19, −1.3; NOFILL 26, +5.6; OTHER 114, −15.6 (3.2); TIGHT 224, −4.2 (2.2). NFL: NOBOOK 46, −5.3 (6.6); NOFILL 91, +7.7 (4.9); OTHER 103, −2.7; TIGHT 43, +9.6 (6.6). NHL: NOBOOK 87, +5.5 (3.8); NOFILL 12, −0.9; OTHER 169, −9.8 (2.7); TIGHT 369, +4.7 (1.9). The "OTHER" group (wide or out-of-band, often cheap) is the worse one against a class baseline. That is price composition again and repeats CLA-125/545.

**p5: walk-forward additive offset, Brier on Dec 22–26**
```
jq -s -c 'map(select(.p2!=null)) | group_by(.sport) | map(. as $S | {s:$S[0].sport, wf:([["fA","fB","fF","fT","fM","ppnt","ppf","anyf"][] as $f | ($S|map(select(.[$f]!=null))) as $X | ($X|map(select(.d<"2026-12-22"))) as $tr | ($X|map(select(.d>"2026-12-21"))) as $te | ($tr|map(select(.[$f]==1))) as $t1 | ($tr|map(select(.[$f]==0))) as $t0 | if ($t1|length)<10 or ($t0|length)<10 or ($te|map(select(.[$f]==1))|length)<10 then [$f, ($t1|length), ($te|map(select(.[$f]==1))|length), "thin"] else ((($t1|map(.y-.p2)|add)/($t1|length)) - (($t0|map(.y-.p2)|add)/($t0|length))) as $dl | ($te|map(select(.[$f]==1))) as $e1 | [$f, ($t1|length), ($e1|length), ($dl*1000|round/10), (($e1|map((.y-.p2)*(.y-.p2))|add/length)*10000|round/10000), (($e1|map(((.p2+$dl)|if .>0.995 then 0.995 elif .<0.005 then 0.005 else . end) as $q | (.y-$q)*(.y-$q))|add/length)*10000|round/10000)] end])})' S/ulegs557b.jsonl > S/p5_wf_brier.json
```

**p6: NFL placement before or after the inactives window**
```
cat data/raw/nfl_games.csv S/rows557b.jsonl | jq -R -c -n '[inputs] | (map(select(startswith("2026_"))|split(",")|{gd:.[4], gt:.[6], aw:(if .[7]=="LA" then "LAR" else .[7] end), hm:(if .[9]=="LA" then "LAR" else .[9] end)}|select(.gd[5:7]=="12"))) as $G | (reduce $G[] as $g ({}; .[($g.gd[8:10])+$g.aw+$g.hm] = (($g.gd+"T"+$g.gt+":00Z"|fromdateiso8601)+18000))) as $M | map(select(startswith("{"))|fromjson|select(.sport=="nfl" and .ts!=null)) | map(. as $r | ($r.game[5:]) as $key | ($M[$key] // null) as $k | $r + {k:$k}) | map(select(.k!=null)) | map(. + {hk:((.k - ((.ts[0:10]+"T"+.ts[11:19]+"Z"|fromdateiso8601)+28800))/3600)}) | group_by(.tk+"|"+.sd) | map(.[0] + {hk:(map(.hk)|min)}) | map(. + {after:(.hk<1.5)}) | group_by(.after) | map((length) as $n | [.[0].after, $n, ((map(.y)|add/$n)*1000|round/10), (map(select(.p2!=null))|(length) as $m | if $m==0 then null else [$m, ((map(.y-.p2)|add/$m)*1000|round/10), (((map(.p2*(1-.p2))|add)|sqrt)/$m*1000|round/10)] end), ((map(.hk)|min)*10|round/10), ((map(.hk)|max)*10|round/10), (map(.game)|unique|length)])' > S/p6_nfl_inactives.json
```
Output: `[[false,203,70.4,[81,-4.1,4.4],1.7,165.5,32],[true,275,79.6,[182,-1.8,2.5],-1.8,1.3,10]]`. The ET offset is −5 h and PT is −8 h, both correct for December. Earliest placement per contract is used.

**p7: per-sport ticket rescue vs random drop**
```
jq -s -c 'group_by(.ticket) | map(select(map(.y)|any(.==0))) as $T | [["nba","ncaab","nfl","nhl"][] as $s | ["fA","fF","fM","fT","ppnt","prot_lt96"][] as $f | ($T | map(. as $L | ($L|map(select(.sport==$s and (if $f=="prot_lt96" then (.prot and .p2!=null and .p2<0.955) elif $f=="ppnt" then (.pp!=true) else .[$f] end))) | length) as $k | ($L|length) as $n | ($L|map(select(.y==0))|length) as $m | ($L|map(select(.y==0 and .sport==$s and (if $f=="prot_lt96" then (.prot and .p2!=null and .p2<0.955) elif $f=="ppnt" then (.pp!=true) else .[$f] end)))|length) as $mf | {k:$k, n:$n, m:$m, res:(if $k>0 and $mf==$m then 1 else 0 end), exp:(if $k<$m then 0 else (reduce range(0;$m) as $i (1; . * ($k-$i)/($n-$i))) end), drop:$k}) | {s:$s, f:$f, tickets_touched:(map(select(.k>0))|length), legs_dropped:(map(.drop)|add), rescued:(map(.res)|add), random_exp:((map(.exp)|add)*100|round/100)})]' S/rows557b.jsonl > S/p7_ticket_cf.json
```

**NBA injury-report status at bet time**
```
jq -s -c 'map(select(.sport=="nba" and .tl_inj!=null or (.sport=="nba" and .tpre==0))) | group_by(.tk+"|"+.sd) | map(.[0] + {iv:(map(.tl_inj)|map(select(.!=null))|first // "NO_ROW")}) | map(select(.tl_a!=null or .a!=null)) | map(. + {pp2:(if .mid!=null then .mid elif .a!=null then .a else .tl_a end)}) | group_by(.iv) | map((length) as $n | [.[0].iv, $n, ((map(.y)|add/$n)*1000|round/10), ((map(.pp2)|add/$n)*1000|round/10), ((map(.y-.pp2)|add/$n)*1000|round/10), (((map(.pp2*(1-.pp2))|add)|sqrt)/$n*1000|round/10)])' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```
Output: Day-To-Day 10, 80.0%, 88.0c, −7.9 (10.2); NO_ROW 1,379, 87.0, 86.5, +0.5 (0.9); Not listed 1,823, 87.8, 87.1, +0.7 (0.8); Questionable 1, 0%, 85c.

**Limits of this brief.**

- All flagged NBA, NFL and NHL placer-evidence gaps fall on Dec 16–26, so their walk-forward tests have one short test window.
- NFL and NCAAF price controls rest on placer prices alone.
- Binomial SEs on unique contracts ignore same-player clustering across rungs. CLA-549 puts that dependence at about 0.16–0.21 within a player or game-line cluster, so true SEs are perhaps 10–20% wider. No conclusion here depends on it.
- The NHL goalie-confirmation and MLB lineup analogs are test plans, not tests.
