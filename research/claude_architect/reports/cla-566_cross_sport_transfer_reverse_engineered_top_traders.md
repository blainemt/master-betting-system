# CLA-566 — Cross-Sport Transfer: Reverse-engineered top traders

Worker 8, December 28, 2026 (about 2:25 to 2:45 AM PT). Research only. No bets, RFQs, orders, production edits, daemon restarts, commits or pushes. No SQLite database or `-wal`/`-shm` file was opened. No result dated December 27, 2026 or later was read. Every number below comes from single-line `jq` programs run on JSONL extracts that earlier briefs saved under `research/claude_architect/reports/`. The programs and their outputs are in `CLA-566_scripts/`. Python and DuckDB need approval in this runner, so the prototype in §9 has **never been executed**.

Source heading: `research/discovery/external_models_gap_audit_2026-12-23.md:47-50`, "Reverse-engineered top traders". It describes the "88M" Polymarket wallet (tennis and soccer), Swisstony (Polymarket sports) and the Becker/CEPR Kalshi aggregate flow.

---

## 1. Summary

**Verdict: the top-trader rules do not carry over to winning our legs in any of the six sports. 0 promotions.** Every testable rule, in every sport with data, ties the Kalshi mid or loses to it. About 115 cells were tested, so the Bonferroni bar is |z| ≥ 3.3. Two cells reach it, and neither survives a walk-forward test or applies to a live ticket.

The six rules, and what each one does by sport:

1. **The 50–70c entry band** ("88M": +15% to +31% ROI). In the tracker (game-clustered, against the mid) it gives NBA +0.8 pp (z 0.46, 810 legs), NCAAB +0.8 (z 0.44, 1,478) and NHL −4.0 (z −1.25, 225). Taker ROI after fees is −2.3%, −2.7% and −9.4%. On placed combo legs against the ask: NBA +3.7 (z 1.26), NFL +1.4, NHL +1.7, NCAAB −1.9. MLB sportsbook opening moneylines over 2021–25 (10,453 games) show 50–60c at +0.02 pp and 60–70c at −0.3 pp. The band is not a selector anywhere. It also sits outside the 85%+ legs we build tickets from.
2. **Exclude prices under 30c.** We already do this: only 18 placed legs in all six sports were asked under 30c. On the mirrored side, the YES longshots opposite our 70c+ legs win at the mid in all 16 sport × side × band cells (|z| ≤ 1.65). The longshot bias is a taker-fee effect, not a mispriced mid. Our taker ROI is negative in every cell (−0.2% to −3.1%).
3. **Buy when sportsbook minus Kalshi is 3 pp or more** (Swisstony). The new test this run is NHL points props against the **as-of opening** book line, devigged with the power method and extended to the 2+ and 3+ rungs by Poisson. That covers 347 tight legs in 28 games, all with the book snapshot before the Kalshi quote. The book's Brier is +0.00011 against the mid (z 0.14). The book is 3 pp or more above the ask on only **2** legs. Kalshi NHL points NO is priced at or above the book, so the rule never fires. Earlier results: NCAAB lines failed (CLA-194/195, a close-line look-ahead), and NBA props were null at the open (CLA-285, 30 fires, +1.2 pp, SE 6.6). NFL, NCAAF and MLB have no Kalshi and book quotes at the same time on disk.
4. **Prefer NO over YES at 85c+.** On placed combo legs against the ask, NO minus YES is NBA +1.6 pp, NFL +3.2, NHL −4.3 and NCAAB +4.1. No single side is significant (|z| ≤ 1.42). CLA-195's walk-forward side offset already lost to the mid in NBA, NCAAB and NHL.
5. **Probe, then rest maker orders** (the "88M" cascade). The replay rests one cent above the first bid on legs with a first ask of 90c+. Fill rates are 13–30%, saving 1.3–2.2c. In NBA, filled legs are worth 2.6 pp (no-ceilings, z −2.63) and 4.7 pp (floors, z −2.15) less than the first ask: classic adverse selection that the last mid already prices. NHL no-ceilings go the other way (+3.8 vs mid, z 1.61). That is the known NHL points-NO underpricing, not a maker edge. This matches CLA-562 §6.
6. **Conviction-weighted sizing.** There is no new per-sport evidence: `legs_all.jsonl` has no stake field. The earlier result stands: our top 5% of tickets by stake won 0 of 15 (CLA-194).

**The two cells that clear |z| 3.3, and why neither counts:**
- **NCAAB opening moneyline favourites at 85%+** hit 95.7% against the open's 93.1% (+2.6 pp, z 4.28). The close fixes it (+0.2, z 0.37). This is S558-1, already logged, and NCAAB stays off live tickets.
- **NCAAF opening moneyline favourites at 60–70c** hit 77.0% against 64.4% (+12.6 pp, z 3.21; 74 games, 2026 only). The same cell against the close is +12.1. A walk-forward band offset across all NCAAF favourites gains only ΔBrier −0.0016 (z −1.24, 296 test games). It is logged as shadow lead **S566-1**. Kalshi has almost no NCAAF moneyline legs on disk (53 priced NCAAF legs in total), and only bowls are left this season.

**What this means for each leg type:** *PROT star floors, right-tail breakouts, tail-total boosters, Dabble 16s and combo multipliers should all keep using the quote class plus the mid as the leg probability. None of the top-trader mechanics adds hit probability. What does transfer is a set of four audit tags (§8): band, longshot mirror, book gap, and maker counterfactual. They support pre-bet and post-mortem auditing only and make no accuracy claim.

---

## 2. Data used

| Source (under `research/claude_architect/reports/`) | Content | Sports | Window | Rows used |
|---|---|---|---|---|
| `CLA-174_scripts/panel_ft.jsonl` + `panel_dec26.jsonl` | Last pre-tip tracker quote per leg (ask, bid, result), every price | NBA, NCAAB, NHL | Dec 3–26 | 29,766 tight (≤5c) |
| `CLA-185_scripts/featx.jsonl` | Same legs with first quote, ask min/max, tip, hours to tip | NBA, NCAAB, NHL | Dec 3–26 | 4,818 at first ask 90–99c |
| `CLA-057_scripts/dataset_a_dedup.jsonl` | Settled placed-combo leg contracts (ask, side, result) | NBA, NFL, NHL, NCAAB, NCAAF (MLB 9 rows, no ask) | Sep 25–Dec 25 | 7,676 with ask |
| `CLA-558_scripts/oc_mlb.jsonl`, `oc_ncaaf.jsonl`, `oc_ncaab.jsonl` | Sportsbook open and close moneyline (no-vig) and result | MLB, NCAAF, NCAAB | MLB 2021–25; NCAAF Oct 27–Dec 26; NCAAB Nov 1–Dec 26 | 10,453 / 311 / 2,233 games |
| `CLA-284_scripts/book_props_nhl.jsonl` | Odds API NHL player props by book, open (main line) and close | NHL | Dec 15–26 | 604 open points rows |
| `research/loss_autopsy/legs_all.jsonl` | Placed ticket legs with ask and result | NBA, NHL, NCAAB, NFL | Dec 1–25 | 8,194 graded |

**Coverage gaps, sport by sport:**
- **NFL:** no tracker legs, no sportsbook open lines and no prop book snapshots. Only placed combo legs (845 with ask) are available.
- **NCAAF:** opening and closing book lines, but only 53 Kalshi legs with an ask.
- **MLB:** a book moneyline archive for 2021–25, but no Kalshi quotes on disk (9 legs from Sep 23, all without an ask). The season is over.
- **NHL:** no book game lines on disk. Props exist only from Dec 15 to 26.

No wallet data, Polymarket order book, or Kalshi trade tape with the taker side is on disk (also noted in CLA-195), so the "copy the wallet" form of the idea cannot be tested.

**Conventions:**
- "Tight" means ask − bid ≤ 5c, and the mid is (ask + bid)/2.
- Standard errors are clustered by game (`g`) for Kalshi legs and by date for book moneylines (one row per game side).
- Taker ROI per $1 is y/a − 1 − 0.07·(1 − a), the repo's fee formula 0.07·P·(1−P) divided by the price.
- Maker ROI is shown before any maker fee. No maker-fee formula exists in the repo; CLA-562 assumes 0.0175·P·(1−P).
- Windows: A is on or before Dec 14 and B is Dec 15–26. For the book files: MLB A is before Jul 1, 2023, and NCAAF/NCAAB A is before Dec 1, 2026.

---

## 3. Rule 1: the 50–70c entry band, by sport

### 3.1 Tracker legs, against the mid (`t1_band_by_sport_tracker.jsonl`)

| Sport | Band | Legs | Games | Hit | Mid | Hit − mid (z) | Hit − ask (z) | Taker ROI after fee | A / B (hit − mid) |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 50–70 | 810 | 117 | 64.2 | 63.4 | +0.8 (0.46) | +0.1 (0.07) | −2.3% | +0.5 / +1.0 |
| NBA | 70–85 | 6,355 | 117 | 77.1 | 76.8 | +0.4 (0.77) | −0.4 | −2.1% | −0.5 / +1.1 |
| NBA | 85–90 | 2,905 | 117 | 86.6 | 86.2 | +0.3 (0.56) | −0.5 | −1.5% | +1.1 / −0.2 |
| NBA | 90–95 | 2,943 | 117 | 91.7 | 91.1 | +0.7 (1.37) | −0.2 | −0.7% | −0.2 / +1.3 |
| NBA | 95+ | 1,464 | 117 | 94.8 | 95.4 | −0.6 (−1.03) | **−1.7 (−2.75)** | −2.0% | −1.0 / −0.4 |
| NCAAB | <30 | 11 | 10 | 9.1 | 25.1 | −16.0 (−1.78) | −16.7 | −65.7% | — |
| NCAAB | 30–50 | 248 | 175 | 46.4 | 43.0 | +3.4 (0.91) | +2.7 | +2.0% | +2.9 / +3.9 |
| NCAAB | 50–70 | 1,478 | 604 | 61.7 | 60.9 | +0.8 (0.44) | +0.1 | −2.7% | −1.4 / +4.1 |
| NCAAB | 70–85 | 3,232 | 698 | 78.2 | 76.9 | +1.3 (1.55) | +0.4 | −1.0% | +1.9 / +0.4 |
| NCAAB | 85–90 | 1,897 | 670 | 85.8 | 86.0 | −0.3 (−0.32) | −1.3 | −2.4% | −0.4 / 0.0 |
| NCAAB | 90–95 | 2,703 | 670 | 91.1 | 91.0 | +0.1 (0.09) | −1.1 (−1.74) | −1.8% | 0.0 / +0.1 |
| NCAAB | 95+ | 3,323 | 693 | 96.3 | 96.0 | +0.2 (0.57) | −1.0 (−2.49) | −1.2% | +0.7 / −0.5 |
| NHL | 50–70 | 225 | 92 | 60.4 | 64.4 | −4.0 (−1.25) | −4.6 | −9.4% | −7.1 / +3.6 |
| NHL | 70–85 | 933 | 110 | 79.6 | 76.9 | +2.8 (1.67) | +1.9 | +0.7% | +1.9 / +4.6 |
| NHL | 85–90 | 514 | 110 | 86.2 | 86.2 | −0.1 (−0.03) | −0.9 | −1.9% | +0.1 / −0.4 |
| NHL | 90–95 | 574 | 109 | 91.8 | 91.0 | +0.8 (0.61) | −0.1 | −0.6% | −0.1 / +3.2 |
| NHL | 95+ | 122 | 59 | 95.1 | 94.5 | +0.6 (0.29) | −0.6 | −1.0% | −3.3 / +5.2 |

NBA has no tracker legs under 30c and 28 at 30–50c. NHL has 1 leg at 30–50c.

**Reading:** the 50–70c band is ordinary. It is no better than any other band at the mid. At the ask it loses money after fees in all three sports, and in NHL it loses heavily, with the sign flipping between windows. The one consistent cell is the old finding that **95c+ asks run 1–1.7 pp rich** in NBA and NCAAB (CLA-548 reported "95–97c 2 pp under ask"). That is about price, not the band rule.

### 3.2 Placed combo legs, against the ask (`t2_band_side_by_sport_combo.json`)

| Sport | 50–70 (n, hit − ask, z) | 70–85 | 85–90 | 90–95 | 95+ | Under 30c |
|---|---|---|---|---|---|---|
| NBA | 245, +3.7 (1.26); B −2.2 (22 legs) | 1,164, −1.0 | 1,283, +1.2 (1.52) | 1,629, −0.9; B −2.7 (−1.88) | 436, 0.0 | 3 |
| NFL | 95, +1.4 (0.25) | 338, −4.7 (−1.75) | 158, −2.1 | 132, −1.2 | 96, +0.7 | 13 (+1.7) |
| NHL | 87, +1.7 (0.35) | 430, −0.7 | 403, +1.4 | 329, +1.1 | 70, −1.3 | 2 |
| NCAAB | 41, −1.9 | 184, −6.0 (−1.53) | 179, −1.3 | 247, −1.9 | 29, +0.7 | 0 |
| NCAAF | 1 | 7, −15.9 | 15, +4.3 | 30, −8.3 (−1.41) | 0 | 0 |
| MLB | no priced legs | | | | | |

The placed 50–70c NBA cell reproduces CLA-195's "+2.9 (SE 2.4)" in sign. Almost all of it sits in window A, and window B is negative.

### 3.3 Sportsbook opening moneylines, MLB, NCAAF and NCAAB (`t3_book_band_mlb_ncaaf_ncaab.jsonl`)

This is the band idea transplanted onto the market our sharp-vs-stale comparisons would use. One row per game side, clustered by date.

| Sport | <30 | 30–50 | 50–60 | 60–70 | 70–85 | 85+ |
|---|---|---|---|---|---|---|
| MLB, hit − open (z), games | +1.3 (0.50), 296 | +0.1 (0.14), 9,911 | +0.0 (0.04), 7,329 | −0.3 (−0.32), 3,074 | −1.3 (−0.50), 296 | — |
| NCAAB | −1.3 (−1.68), 1,148 | +2.5 (1.30) | −1.5 (−0.55) | −3.6 (−1.70) | −0.6 (−0.37) | **+2.6 (4.28), 674**; close +0.2 |
| NCAAF | −1.4 (−0.91), 142 | −6.9 (−1.95), 164 | +2.2 (0.48), 92 | **+12.6 (3.21), 74**; close +12.1 (3.06) | +4.3 (2.04), 108 | −7.6 (−1.72), 34 |

**Walk-forward** (`t7_book_band_wf.jsonl`). Favourite side only. The band offset is Σ(y − p_open)/(n + 50) on earlier dates. The first 5 dates train (60 for MLB).

| Sport | Test games | Dates | ΔBrier (WF − open) | z |
|---|---|---|---|---|
| MLB | 9,749 | 774 | +0.00023 (worse) | 2.51 |
| NCAAB | 1,889 | 48 | +0.00024 | 0.49 |
| NCAAF | 296 | 31 | −0.0016 | −1.24 |

MLB opening moneylines are calibrated in every band over five seasons, so there is no band edge to harvest. Fitting band offsets *hurts* (z 2.51). The NCAAF 60–85c favourite underpricing points in the right direction out of sample, but it is not significant. It also comes from one partial season, 74 games in its key cell. This is shadow lead **S566-1** (§8).

---

## 4. Rule 2: excluding longshots under 30c, mirrored to our side (`t6_longshot_mirror_by_sport.jsonl`)

Our legs at a mid of 70c or more sit across from a YES or NO longshot priced under 30c. The top-trader rule says buyers of that longshot lose. If the longshot were priced too high at the mid, our side would hit above the mid.

| Sport | Our side | Longshot band | Legs | Longshot win | Longshot mid | Our hit − mid (z) | Our maker ROI (at bid, before maker fee) | Our taker ROI (after fee) |
|---|---|---|---|---|---|---|---|---|
| NBA | NO | 15–30c | 3,875 | 21.7 | 22.1 | +0.4 (0.55) | +1.7% | −1.9% |
| NBA | NO | 7–15c | 3,290 | 10.1 | 10.9 | +0.8 (1.55) | +1.8% | −0.8% |
| NBA | NO | <7c | 1,401 | 5.3 | 4.7 | −0.6 (−0.88) | +0.4% | −1.9% |
| NBA | YES | 15–30c | 2,883 | 23.0 | 22.5 | −0.4 (−0.48) | +0.6% | −3.1% |
| NBA | YES | 7–15c | 1,684 | 9.9 | 11.1 | +1.3 (1.65) | +2.5% | −0.2% |
| NBA | YES | <7c | 290 | 5.5 | 5.3 | −0.2 (−0.18) | +0.7% | −1.4% |
| NCAAB | NO | 15–30c | 1,870 | 20.0 | 21.5 | +1.5 (1.31) | +3.1% | −0.7% |
| NCAAB | NO | 7–15c | 2,551 | 10.4 | 10.6 | +0.3 (0.35) | +1.6% | −1.6% |
| NCAAB | NO | <7c | 2,515 | 3.8 | 3.9 | +0.1 (0.17) | +1.4% | −1.3% |
| NCAAB | YES | 15–30c | 1,649 | 21.8 | 22.3 | +0.5 (0.35) | +2.0% | −2.0% |
| NCAAB | YES | 7–15c | 1,586 | 11.1 | 10.4 | −0.7 (−0.64) | +0.5% | −2.8% |
| NCAAB | YES | <7c | 822 | 3.5 | 4.2 | +0.7 (0.94) | +1.9% | −0.7% |
| NHL | NO | 15–30c | 957 | 19.8 | 21.8 | +2.0 (1.22) | +3.5% | −0.2% |
| NHL | NO | 7–15c | 940 | 10.6 | 10.9 | +0.2 (0.16) | +1.2% | −1.4% |
| NHL | NO | <7c | 155 | 4.5 | 5.7 | +1.2 (0.71) | +2.4% | −0.2% |
| NHL | YES | 15–30c | 45 | 17.8 | 26.0 | +8.2 (1.56) | +12.2% | +8.2% |

**Reading:** the longshot opposite our legs is priced fairly at the mid in every sport. The taker's loss comes from the half-spread plus the fee, not from a mispriced probability. Our taker ROI on these legs is negative in 15 of 16 cells. The one exception is NHL YES with 45 legs. The maker ROI at the bid is positive in every cell, but §6 shows that real fills adverse-select. For the tail-total booster (NO on an extreme Over), the expected effect is therefore **0 pp of hit probability** against the mid. The booster's value is independence and multiplier, not a longshot bias.

The football and MLB versions of this table cannot be built for Kalshi. The book-moneyline version (§3.3, the <30c column) shows no MLB longshot bias at the open (+1.3, z 0.50). NCAAB and NCAAF underdogs under 30c are slightly overpriced at the open (−1.3 and −1.4), within noise.

---

## 5. Rule 3: sportsbook minus Kalshi of 3 pp or more (Swisstony)

### 5.1 New this run: NHL points props, as-of opening line (`nhl_book_legs.jsonl`, `t4_nhl_book_gap_summary.json`)

**Construction:**
- Open rows (`kind = open`, `fam = points`) from `CLA-284_scripts/book_props_nhl.jsonl` were devigged per book with the power method (k such that p_o^k + p_u^k = 1). The median across books was taken.
- The join key was date + first initial + surname, matched against the Kalshi code with the 2–4 letter team prefix stripped. Keys that map to two or more players on a date were dropped.
- The 0.5 line gives P(1+). The 2+ and 3+ rungs come from Poisson with λ = −ln(1 − P(1+)) (312 legs). A direct book row was used where the rung matched (35 legs).
- **As-of check:** book snapshot ≤ Kalshi quote time (tip − hours-to-tip). It held for 347 of 347 legs.

| Cell | Legs | Games | Hit | Mid | Book (our side) | Hit − mid (z) | Book Brier − mid Brier (z) |
|---|---|---|---|---|---|---|---|
| All tight NHL points legs (346 NO, 1 YES; rungs 1/2/3 = 17/287/43) | 347 | 28 | 86.2 | 82.2 | 82.0 | +4.0 (1.71) | +0.00011 (0.14) |
| Mid 80c+ | 221 | 27 | 90.5 | 87.4 | 87.4 | +3.1 (1.38) | −0.00037 (−0.67) |
| Book − ask ≥ +3 pp (Swisstony "buy") | **2** | 2 | 50.0 | ask 73.5 | — | −23.5 vs ask | — |
| Book − ask ≤ −3 pp (book says fade) | 41 | 16 | 82.9 | ask 79.2 | — | +3.8 vs ask (0.62) | — |

The dates are Dec 16, 17, 18, 21 and 26.

**Reading:**
- The opening book and the Kalshi mid are the same forecast for NHL points. The mean difference is 0.25 pp, and the Brier scores are equal.
- The Swisstony buy trigger is essentially silent: Kalshi NHL points NO is priced at or above the book.
- Both forecasts run about 3–4 pp low. That is the known NHL points-NO underpricing (CLA-174, CLA-545 +1.8, S544-2), and the book does not detect it either.
- For NHL legs, the sharp-vs-stale idea adds nothing to hit probability.

### 5.2 By sport, including earlier briefs

| Sport | As-of book and Kalshi join available? | Result | Source |
|---|---|---|---|
| NBA props | Yes (open main lines, Dec 15–26) | 30 fires at 90c+, +1.2 pp vs ask (SE 6.6). Walk-forward calibrated book loses to the mid (+0.00031, SE 0.00040) | CLA-285 |
| NBA *PROT YES 90–96c | Close only (about 3 h after placement) | Close book ≥ ask: 81/85 against 106/130 for the rest. Likely look-ahead; needs an as-of alt-prop snapshot | CLA-285 (lead, not re-run) |
| NHL props | Yes (this run) | Null; the rule fires twice | §5.1 |
| NCAAB lines | Yes (DraftKings open and close) | Open-line book ≥ ask: −0.1 pp (SE 2.3). Close gains are look-ahead. Blend weight 0.05 | CLA-194, CLA-195, CLA-285 |
| NFL | No book snapshots on disk; PFF snapshots leak (CLA-118) | Untestable | — |
| NCAAF | Book open and close (`oc_ncaaf`); 53 Kalshi legs with an ask | Untestable against Kalshi. Book-only band result in §3.3 | — |
| MLB | Book 2021–25; no Kalshi quotes | Untestable. Opening lines calibrated (§3.3) | — |

---

## 6. Rule 5: probe, then rest maker orders (`t5_maker_fill_by_sport.jsonl`)

**Replay:**
- Legs with a first tracker ask of 90–99c and a first quote no wider than 5c.
- Rest a bid at first bid + 1c. Count it filled if the tracker's minimum ask later reaches that price.
- This is the CLA-194 rule. Three-snapshot paths mean the true fill rate is higher, and queue position is unknown.

| Sport | Class | Legs | Fill rate | Filled: hit − last mid (z) | Filled: hit − first ask (z) | Cents saved | Unfilled: hit − last mid |
|---|---|---|---|---|---|---|---|
| NBA | No-ceilings | 2,674 | 29.9% | −0.3 (−0.33) | **−2.6 (−2.63)** | 1.8 | +0.2 |
| NBA | Floors | 889 | 22.5% | −2.5 (−1.14) | −4.7 (−2.15) | 1.6 | −0.5 |
| NCAAB | Moneyline | 110 | 24.5% | +0.9 (0.19) | −1.0 | 1.3 | −0.9 |
| NCAAB | Spread | 376 | 14.4% | +3.3 (1.32) | +1.1 | 1.5 | −0.2 |
| NCAAB | Total | 352 | 13.1% | −0.8 (−0.17) | −4.2 | 2.2 | +0.1 |
| NHL | Points no-ceilings | 417 | 29.0% | +3.8 (1.61) | +1.4 | 1.9 | −3.3 (−1.74) |

**Reading:**
- Resting saves 1.3–2.2c. In NBA, the fills land on legs that have since lost 2.6–4.7 pp against the first ask. That is the classic adverse selection CLA-562 measured (strict fills −0.74 pp vs bid, NCAAB −4.16).
- Against the last mid, filled and unfilled legs agree, so the mid already contains the information.
- The NHL cell is the known points-NO underpricing showing up through the fill filter.
- Our tickets are RFQ combos, so a single-leg maker cascade does not apply to them. Research workers may not place resting orders anyway.
- Expected effect on leg hit probability: **≤ 0**, and negative for NBA floors.

---

## 7. Per-sport transfer map

For each of the six sports: the analog of each top-trader mechanism, the data on disk, the expected effect on leg hit probability, and the test plan.

| Sport | Analog | Data available | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Book vs Kalshi on props (Swisstony); 50–70c band; NO tilt; maker cascade on 90c+ ceilings | Tracker Dec 3–26 (14.5k tight); book props Dec 15–26 (open main lines, close alt ladders); placed combos | 0 at the mid for every rule. Maker fills −2.6 to −4.7 pp vs first ask. 95c+ ask about 1.7 pp rich | Only open item: the *PROT YES 90–96c alt-Over split (CLA-285) needs an **as-of** alt-prop snapshot taken at placement time. Pre-register, then run 10 slates forward; promote at t ≥ 3 |
| **NHL** | Book vs Kalshi on points (done here); band; maker on points NO | Tracker 2.4k tight; book props Dec 15–26; no game-line books | 0. Book = mid (Brier z 0.14). The points-NO underpricing is a Kalshi-wide offset that the book shares | No new test from this family. The NHL points-NO lead stays with S544-2 and CLA-545 |
| **NCAAB** | Book vs Kalshi on lines; open-favourite underpricing | Tracker 12.9k tight; DraftKings open/close 2,233 games; banned on live tickets | 0 on Kalshi legs. The open-favourite effect at 85%+ is real against the book (z 4.28) but the close and the Kalshi mid already contain it | Closed. S558-1 stays shadow, and NCAAB stays off tickets |
| **NFL** | Book vs Kalshi on props and lines; band on placed legs | Placed combos only (845 with ask). No book snapshots, no tracker | Unknown. Placed legs at 70–85c run −4.7 pp vs ask (z −1.75), with no band signal | Prerequisite: an as-of NFL book prop/line snapshot plus tracker coverage (0% in CLA-557). Revisit after the Dec 27+ seal opens |
| **NCAAF** | Opening favourite band (60–85c underpriced) | Book open/close 311 games; 53 Kalshi legs | Book-only: +12.6 pp at 60–70c open (z 3.21). The walk-forward gain is not significant (z −1.24). On Kalshi: untested | **S566-1** shadow. Log Kalshi NCAAF moneyline/spread mids for bowl games and the 2027 season next to the open line. Promote only if Kalshi-mid residuals show the same sign at t ≥ 3 |
| **MLB** | Book vs Kalshi on game lines and K/outs props; band | Book moneylines 2021–25 (10,453 games); mlb_specialist K/outs backtests; no Kalshi quotes on disk | 0: opening lines calibrated in every band over 5 seasons. Band offsets hurt walk-forward (z 2.51). Specialist K/outs taker edge −2.3 to −4.1c per contract (CLA-555) | Closed for the band. Book-vs-Kalshi prop gap: rerun in 2027 if Kalshi MLB prop quotes and as-of book props are logged at the same time |

### 7.1 Effect on each priority

| Priority | Top-trader mechanism that touches it | Expected effect | Action |
|---|---|---|---|
| Protected star floors (*PROT YES) | Book alt-Over ≥ ask (Swisstony on floors) | Unknown, because the only evidence uses a close snapshot taken after placement | Keep *PROT on every YES prop. Keep the 96c+ floor from earlier briefs. Capture an as-of alt-Over snapshot (shadow field `book_gap_pp`) |
| Right-tail breakouts | Under-30c exclusion | We already never buy breakouts as longshots. Rung-1 floors are priced at the ask | No change |
| Independent extreme tail-total and spread boosters | Longshot mirror (we are the NO side) | 0 pp at the mid in all sports. The value is independence, not bias | Keep using the mid. Tag `ls_mirror_band` for post-mortems |
| Dabble 16-leg accuracy | Builder edge over Dabble no-vig ≥ 3 pp (Swisstony on Dabble) | Negative: 47.4% hit vs 65.3% (CLA-195), 51.2% vs 71.5% (CLA-194) | Keep 16 legs, ranked by no-vig probability. Do not use a book-gap rule |
| Combo multiplier efficiency | Probe-then-maker | Not applicable to RFQ combos. Single-leg fills adverse-select | No change |
| Pre-bet and post-mortem audit | All four tags | Process control only | Add the `cla566.top_trader_xsport.v1` shadow tags (§8) |

---

## 8. Shadow output, leads and promotion criteria

### 8.1 Shadow schema `cla566.top_trader_xsport.v1` (one JSON object per candidate leg)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla566.top_trader_xsport.v1"` |
| `slate_date`, `sport`, `ticker`, `side` | str | As in the pool. `sport` is one of nba, nfl, nhl, ncaab, ncaaf, mlb |
| `ask`, `bid`, `mid` | float | Mid = (ask + bid)/2 when ask − bid ≤ 0.05, otherwise null |
| `p_use` | float | **Equals `mid`**. This brief changes no probability |
| `band` | str | `lt30`, `30_50`, `50_70`, `70_85`, `85_90`, `90_95`, `95p` from the ask (§3) |
| `ls_mirror_band` | str | For mid ≥ 0.70: `ls_lt7c` if mid ≥ 0.93, `ls_7_15c` if mid ≥ 0.85, otherwise `ls_15_30c`. Null below 0.70 |
| `book_p_side` | float or null | Power-devigged median book probability for our side. Poisson extension λ = −ln(1 − P(1+)) for counting-stat rungs without a direct line |
| `book_snap_ts`, `quote_ts` | int (epoch) | Book snapshot time and Kalshi quote time |
| `book_asof` | bool | `book_snap_ts ≤ quote_ts`. If false, `book_gap_pp` must be null |
| `book_gap_pp` | float or null | 100·(`book_p_side` − ask) when `book_asof` |
| `swisstony_fire` | bool | `book_gap_pp ≥ 3` |
| `maker_cf_price` | float | First bid + 0.01 (the counterfactual resting price) |
| `maker_cf_saved_c` | float | 100·(first ask − `maker_cf_price`) |
| `taker_fee_c` | float | 100·0.07·ask·(1 − ask) |
| `flags` | list[str] | Any of `S566-1` (NCAAF favourite, open line 0.60–0.85), `ask95_rich` (ask ≥ 0.95), `ncaab_blocked` |
| `y` | int or null | Filled in after settlement only, for grading |

Tickets are not altered by any field. The stage only writes `reports/CLA-566_scripts/shadow/<slate>.jsonl`.

### 8.2 Leads

| ID | Rule | Evidence | Status |
|---|---|---|---|
| **S566-1** | NCAAF opening moneyline favourite at 60–85c: book open underprices the favourite | 182 games: 60–70c +12.6 (z 3.21) and 70–85c +4.3 (z 2.04). Same sign at the close. Walk-forward ΔBrier −0.0016 (z −1.24) | Shadow. Needs Kalshi NCAAF game-line mids next to the open line |
| S566-2 (note) | 95c+ asks rich by 1.0–1.7 pp (NBA, NCAAB) | z −2.75 and −2.49. Duplicates CLA-548 | No new lead. Keep the 95c+ handling decided elsewhere |

### 8.3 Promotion criteria (written before any forward data on S566-1 exists)

1. Forward data only: slates after the shadow stage starts logging. The Dec 27+ holdout stays sealed for this family until Blaine opens it.
2. At least 150 graded Kalshi legs in at least 40 distinct games, game-clustered.
3. Hit minus mid has t ≥ 3.0 (game-clustered). The Brier against the mid must improve, with z ≤ −2.0.
4. The same sign in both halves of the forward window.
5. One entry in the multiple-testing ledger per tested version. This brief counts as about 115 cells. A placebo arm (the 50–60c band) must be null.
6. Blaine sees the result and says yes before any change reaches live tickets, Dabble slips or model code.

---

## 9. Prototype (never executed)

Saved as `CLA-566_scripts/cla566_top_trader_xsport_shadow.py`. Standard library only. It reads a pool JSON and an optional book JSONL. It writes the shadow JSONL. No network, no orders, no database.

```python
# cla566_top_trader_xsport_shadow.py  (NEVER EXECUTED; research shadow only)
import json, math, sys, argparse

SCHEMA = "cla566.top_trader_xsport.v1"
FEE = 0.07

def band(a):
    for hi, lab in ((0.30, "lt30"), (0.50, "30_50"), (0.70, "50_70"), (0.85, "70_85"),
                    (0.90, "85_90"), (0.95, "90_95")):
        if a < hi:
            return lab
    return "95p"

def ls_band(mid):
    if mid is None or mid < 0.70:
        return None
    return "ls_lt7c" if mid >= 0.93 else ("ls_7_15c" if mid >= 0.85 else "ls_15_30c")

def american_to_imp(o):
    return (-o) / (-o + 100.0) if o < 0 else 100.0 / (o + 100.0)

def power_devig(po, pu):
    lo, hi = 0.3, 4.0
    for _ in range(40):
        k = (lo + hi) / 2
        if po ** k + pu ** k > 1:
            lo = k
        else:
            hi = k
    return po ** ((lo + hi) / 2)

def poisson_ge(p1, n):
    """P(X >= n) given P(X >= 1) = p1 under Poisson."""
    if p1 >= 0.999:
        return None
    lam = -math.log(1 - p1)
    s, t = 0.0, 1.0
    for k in range(n):
        s += math.exp(-lam) * t
        t *= lam / (k + 1)
    return 1 - s

def stage(leg, book=None):
    a, b = leg.get("ask"), leg.get("bid")
    mid = (a + b) / 2 if (a is not None and b is not None and a - b <= 0.05) else None
    out = {"schema": SCHEMA, "slate_date": leg.get("slate_date"), "sport": leg.get("sport"),
           "ticker": leg["ticker"], "side": leg.get("side", "yes"), "ask": a, "bid": b,
           "mid": mid, "p_use": mid, "band": band(a) if a is not None else None,
           "ls_mirror_band": ls_band(mid), "book_p_side": None, "book_snap_ts": None,
           "quote_ts": leg.get("quote_ts"), "book_asof": False, "book_gap_pp": None,
           "swisstony_fire": False, "flags": [], "y": None}
    fb = leg.get("first_bid", b)
    fa = leg.get("first_ask", a)
    if fb is not None and fa is not None:
        out["maker_cf_price"] = round(fb + 0.01, 2)
        out["maker_cf_saved_c"] = round(100 * (fa - out["maker_cf_price"]), 1)
    if a is not None:
        out["taker_fee_c"] = round(100 * FEE * a * (1 - a), 2)
    if book:
        pw = sorted(power_devig(american_to_imp(x["o"]), american_to_imp(x["u"]))
                    for x in book["books"] if x.get("o") is not None and x.get("u") is not None)
        if pw:
            p = pw[len(pw) // 2] if len(pw) % 2 else (pw[len(pw) // 2 - 1] + pw[len(pw) // 2]) / 2
            n_leg, n_book = leg.get("rung"), book.get("n")
            p_yes = p if n_leg == n_book else (poisson_ge(p, n_leg) if n_book == 1 and n_leg else None)
            if p_yes is not None:
                p_side = p_yes if out["side"] == "yes" else 1 - p_yes
                out["book_p_side"] = round(p_side, 4)
                out["book_snap_ts"] = book.get("snap")
                q = out["quote_ts"]
                out["book_asof"] = bool(q is not None and book.get("snap") is not None and book["snap"] <= q)
                if out["book_asof"] and a is not None:
                    out["book_gap_pp"] = round(100 * (p_side - a), 2)
                    out["swisstony_fire"] = out["book_gap_pp"] >= 3
    if out["sport"] == "ncaaf" and leg.get("book_open_fav_p") is not None and 0.60 <= leg["book_open_fav_p"] < 0.85:
        out["flags"].append("S566-1")
    if a is not None and a >= 0.95:
        out["flags"].append("ask95_rich")
    if out["sport"] == "ncaab":
        out["flags"].append("ncaab_blocked")
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--books", default=None, help="JSONL keyed by ticker -> book row (optional)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        # must reproduce t4: Poisson P(2+) from P(1+)=0.55 -> 0.1907
        assert abs(poisson_ge(0.55, 2) - 0.19067) < 1e-4
        assert band(0.62) == "50_70" and ls_band(0.94) == "ls_lt7c"
        print("selftest ok")
        return
    pool = json.load(open(args.pool))
    legs = pool["legs"] if isinstance(pool, dict) else pool
    books = {}
    if args.books:
        for line in open(args.books):
            r = json.loads(line)
            books[r["ticker"]] = r
    with open(args.out, "w") as f:
        for leg in legs:
            if isinstance(leg, str):
                leg = {"ticker": leg}
            f.write(json.dumps(stage(leg, books.get(leg["ticker"]))) + "\n")

if __name__ == "__main__":
    main()
```

Golden value for the self-test: with P(1+) = 0.55, λ = 0.7985 and P(2+) = 1 − e^−λ(1 + λ) = 0.1907.

---

## 10. Multiple testing, limitations and traps

**Cells:**

| Table | Cells |
|---|---|
| §3.1 | 19 |
| §3.2 | 31 |
| Side table | 10 |
| §3.3 | 17 |
| Walk-forward | 3 |
| §4 | 16 |
| §5.1 | 6 |
| §6 | 12 (6 × 2) |
| **Total** | **about 115** |

The Bonferroni bar at α 0.05 is |z| ≥ 3.3. The two cells that cross it are explained in §1.

**Limitations:**
- The NHL book join covers only 5 dates and 28 games. Poisson extension from the 0.5 line ignores over-dispersion, which biases P(2+) a little low. That is the same direction as the realized surplus, yet the book still tied the mid.
- The maker replay uses three tracker snapshots, and the maker fee is unknown.
- Book moneyline rows are mirrored (two per game). The band tables put the two sides in different bands, except at exactly 50c.
- `legs_all.jsonl` carries no stake, so conviction sizing was not re-tested per sport. At 90c+, placed legs hit below the ask in NCAAB (88.9 vs 92.4, 539 legs), NBA (90.4 vs 92.8, 2,381) and NHL (91.8 vs 92.6, 697), and above it in NFL (92.6 vs 92.0, 136). Those are leg results, not ticket results (see the cash-out trap in memory).

**Traps:**
- jq's `exp` takes no arguments. Write `(x)|exp`, not `exp(x)`.
- Some NHL legs in `featx.jsonl` have a null bid. Guard `.b != null` before `.a - .b`.
- In `dataset_a_dedup.jsonl`, college basketball is `cbb` and college football is `cfb`.

## 11. Files

`research/claude_architect/reports/CLA-566_scripts/`:

| File | Content |
|---|---|
| `nhl_book_legs.jsonl` | 349 NHL legs with as-of open book probability (347 tight) |
| `t1_band_by_sport_tracker.jsonl` | Tracker band table (§3.1) |
| `t2_band_side_by_sport_combo.json` | Placed combo legs, band and side (§3.2) |
| `t3_book_band_mlb_ncaaf_ncaab.jsonl` | Book moneyline bands (§3.3) |
| `t4_nhl_book_gap_summary.json` | Swisstony test for NHL (§5.1) |
| `t5_maker_fill_by_sport.jsonl` | Maker replay (§6) |
| `t6_longshot_mirror_by_sport.jsonl` | Longshot mirror (§4) |
| `t7_book_band_wf.jsonl` | Walk-forward band offsets (§3.3) |
| `cla566_top_trader_xsport_shadow.py` | Prototype, never executed |
| `README.md` | Programs |
