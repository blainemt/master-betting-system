# CLA-785: Walk-forward validation of CLA-755 (cross-sport transfer of the CLA-723 leg-selection rules), pass 3

**Worker 5, 2026-12-28, 10:46–11:40 PT. Research, spec and prototype only.**

- No bets were placed. No RFQs were created or accepted. No production code was edited. No daemon was touched. Nothing was committed or pushed.
- No SQLite database or `-wal`/`-shm` file was opened.
- Every number comes from inline `jq` passes over the read-only placed-leg ledger (`research/loss_autopsy/legs_all.jsonl`) and frozen sibling extracts. Placed legs are filtered to `date < 2026-12-27` **and** tickers that do not match `26DEC2[789]|26DEC3` (the CLA-748 sealed-ticker trap). NFL game rows from 2026-12-24 on are dropped (the week-16 holdout trap). The Dec 27+ holdout stays sealed.
- `python3` is not runnable in this runner. The prototype `CLA-785_scripts/w785_wave_tagger.py` is **unexecuted**. The programs are verbatim in `CLA-785_scripts/README.md`.

**What this pass adds to CLA-755 (it does not repeat it).** CLA-755 proposed rules v755 (R755-1 to R755-6) and three shadow leads (S755-1 to S755-3). It ran each test once, on a pooled sample or a single first-half/second-half split. This pass runs **chronological walk-forward tests** of the parts that can be tested:

| # | Test | v755 item | Walk-forward unit |
|---|---|---|---|
| W1 | Wave stem tagger replayed on every placed wave, Dec 1–26 | R755-1, R755-2 | 4 weekly folds (F1 Dec 1–7, F2 8–14, F3 15–21, F4 22–26) |
| W1b | The same with NCAAB removed, plus a rung-nesting check | R755-1, R755-2 | folds × sport |
| W1c/d | Ticket outcomes, one-miss attribution, and stem kill share per wave | R755-2 | 254 tickets, 17 wave dates |
| W4 | Class × price band × fold calibration of placed legs: `*PROT` YES floors, unprotected YES, NO ceilings, tail-total boosters | R755-5, booster admission | folds |
| W5 | Re-screen pass-through by fold, plus a walk-forward NCAAB faller offset | RESCREEN, S755-2 | train on earlier folds, test on the next |
| W6/W6b | Total-ladder residual CDFs refit on **expanding and rolling** windows | R755-3, S755-1 | NFL by season 2013–2026, MLB 2024–25, NHL 2024–26 (no line), NBA/NCAAB/NCAAF by week |
| W7 | κ terciles: does the κ order pick better legs? | κ ordering (v723/v755) | folds |
| W8 | Dabble: one player per slip, 90%+ legs | v723 Dabble caps | 44 slips |

**Defect found in CLA-755 C3.** C3 kept only placed legs with a numeric `thr`. `thr` is null on about 90% of `*PROT` legs and about half of NFL legs, so C3 silently dropped most protected floors. It also treated the `*PROT` and plain series of one stat as different stems, although they settle on the same stat. This pass parses the strike from the last ticker segment, merges `XPROT` with `X`, and includes game lines. The corrected multi-rung stem counts are much larger:

| Sport | CLA-755 C3: multi / stems | CLA-785: multi / stems | Share |
|---|---|---|---|
| NFL | 23 / 56 | **58 / 198** | 29% |
| NBA | 74 / 1,932 | **260 / 3,017** | 8.6% |
| NHL | 14 / 705 | **33 / 782** | 4.2% |
| NCAAB (incl. game lines) | 20 / 533 | **151 / 414** | 36% |

(The stem totals differ from C3 because the corrected parse brings in `*PROT` and game-line legs that C3 never saw, and merges `XPROT` with `X`.)

---

## 0. Verdict

**REJECT any probability or admission change. KEEP R755-1/R755-2/R755-3 as shadow-only exposure audits. Promote nothing.** 287 new looks, 0 promotions. The topic now stands at **910 looks and 0 promotions** (CLA-655 82, CLA-687 192, CLA-723 136, CLA-755 213, CLA-785 287).

| # | Question | Result (walk-forward) | Consequence |
|---|---|---|---|
| 1 | Do legs flagged by R755-1/2 hit below their ask, i.e. does the tagger improve calibration? | All sports: flagged −2.5 to −5.5 vs clean −0.4. **Without NCAAB: flagged −1.0 (SE 2.1, n 455) vs clean −0.3 (0.7, n 3,943).** By fold, flagged legs ran **+2.1, +2.4, −10.4, +2.1**: one fold of four. | **No calibration effect.** Tighter rungs hit at their (lower) ask. The cost of R1 is all price: NBA 91.9 → 81.7c, NFL 90.9 → 82.8c, NHL 89.0 → 75.6c per step. |
| 2 | Are stacked rungs really nested (one miss kills both)? | Every placed safest-rung miss came with a miss on the tighter rung of the same stem: **NBA 10 of 10, NFL 6 of 6, NHL 3 of 3**. | **Confirmed.** R755-2's exposure premise holds exactly: a stem is one bet across the wave. |
| 3 | Would v755 have saved tickets in Dec 1–26? | 254 graded tickets; 6 won (9.5 expected at Π ask). 21 tickets lost by exactly one leg, and **0 of those 21 misses were flagged legs.** **84% of tickets (214) hold at least one flagged leg (77% without NCAAB).** | **Realized rescue = 0 tickets.** v755 does not raise hit rate. It changes the shape of a wave's loss: on 4 of 16 multi-ticket dates, one stem killed more than half the wave. |
| 4 | Does the `*PROT` 96c floor hold forward? | `*PROT` YES 96c+: **85 legs, 100% vs ask 97.6 (+2.4)**. Under 96c: 85–90c −3.3 (SE 2.4, n 197); 90–96c **−7.2 (2.7, n 281), −7.3 in F3 and −7.2 in F4**. NBA under 96c −4.9 (1.9); NFL −13.0 (10.3, 41 legs, 4 games). | **Holds in both folds that have `*PROT` legs.** This is the same window as CLA-296/559, so it is a replication, not new forward data. R755-5 stands unchanged. |
| 5 | Are NO ceilings and boosters calibrated walk-forward? | NO ceilings 90–96c: **+0.5 (0.9, n 1,046)**, folds −1.5 to +5.3; 96c+ −1.6 (1.4, n 146). Tail-total NO 90%+ without NCAAB: +5.1 (2.9, n 37). | Calibrated at the ask. The booster NO lead is consistent with CLA-298/550 but small and not fold-stable (incl. NCAAB: −2.3, −3.2, +8.8 by fold). |
| 6 | Does the S755-1 total YES-floor drift survive a rolling CDF? | NFL expanding CDF: **+0.3 (0.3)**, so CLA-755's +1.0 was mostly the 2010–18 era split. By season, 2023–26 run +2.2, +1.0, +1.8, +1.8. MLB: 2024 +3.0, **2025 +0.5**. **NBA in-season expanding: +2.8 (0.8, 34 dates).** NO Over side −0.2 to +0.6 everywhere. | **S755-1 splits.** NFL is mostly an era artefact with a recent residue; MLB is decaying. NBA is the new strongest cell (z 3.5, below the Holm bar of 3.75, model only, one season). It becomes shadow S785-1. |
| 7 | Does RESCREEN (use the current mid) hold fold by fold? | The last mid has the lower Brier in **12 of 16 falling class × fold cells**; pooled NBA props fell −0.0016 Brier. A walk-forward NCAAB faller offset (trained on earlier folds) changes test Brier by **−0.00014** (F2 +0.0006, F3 0.0000, F4 −0.0016). | RESCREEN stands. **Close S755-2 as an offset**: it has no walk-forward value. Keep it only as support for the NCAAB exclusion. |
| 8 | Does κ ordering pick better legs? | Hit − mid for κ terciles at 90c+: NBA lo +0.6 / hi −0.1; NCAAB lo +0.7 / hi −0.3; NHL lo +2.1 / hi +0.5. **High κ never beats low κ in any NBA fold.** The low-κ tercile has the higher mid (NBA 93.8 vs 91.9). | **κ carries no accuracy, and at a fixed width it demotes the safest legs** (with a 0.5c half-width, κ is 0.897 at a 95c mid and 0.947 at 90c). New rule R785-2: sort by mid band first; κ only breaks ties. |
| 9 | Dabble | 44 slips (Nov 28–Dec 11): **1** same-player pair in total; 90%+ legs 13, hit 92.3 vs 92.3. | Untestable; the cap already binds. No change. |

**Bottom line for winning each parlay leg.** The v755 rules do not make any leg more likely to win. They are correct as exposure controls, because rungs of one stem are fully nested on real fills. But in December they would have changed 84% of tickets and rescued none. What does protect leg hit rate here was already known: the `*PROT` 96c floor (re-confirmed in both folds), the current-mid re-screen, and the NCAAB exclusion. One new correction matters for selection: **κ must not outrank the mid**, or the builder drifts toward lower-probability legs.

---

## 1. Data and leakage control

| Extract | Rows used | Window | Sports | Price type | Used in |
|---|---|---|---|---|---|
| `legs_all.jsonl` → `CLA-785_scripts/e785.jsonl` | 9,790 graded ticket-legs; 5,032 unique (date, ticker, side) legs; 254 tickets | Dec 1–26, 17 wave dates | NBA, NHL, NCAAB (`cbb`), NFL, NCAAF | Fill ask | W1, W1b, W1c/d, W4 |
| `CLA-687_scripts/lp687.jsonl` | Tight tracker books (bid > 0, width ≤ 5c, ask < 98c) | Dec 3–26 | NBA, NHL props; NCAAB lines | First and last tight mid | W5, W7 |
| `CLA-550_scripts/a3_games_unified.jsonl` | 18,178 games | NFL 2010–2026-12-23, MLB 2023–25, NHL 2023–26, NBA/NCAAB/NCAAF 2026-27 | all 6 | Close total plus residual CDF | W6, W6b |
| `CLA-055_scripts/legs_graded.jsonl` | 704 Dabble legs, 44 slips | Nov 28–Dec 11 | NBA, NHL, NFL | Dabble model p | W8 |

**Timing.**
- The wave tagger uses only what a builder knows when it builds: the date's tickets, their legs and their strikes. No outcome enters a flag.
- W5 trains its offset on earlier folds only.
- W6 refits the CDF per test season (NFL, MLB, NHL) from all earlier seasons ("expanding") or from the last 3 NFL seasons / last 1 MLB or NHL season ("rolling"). W6b refits it per calendar week from all earlier games of the season (at least 100). No test game is in its own training set.

**Standard errors.** Placed legs are clustered by event; W6/W6b by date; tracker legs by game. `gap` = hit − price in pp.

**Sports.** Only NBA, NFL, NHL, NCAAB, NCAAF and MLB appear. NCAAB stays research-only (live exclusion), so every placed-leg result is reported both with NCAAB and without it.

---

## 2. Results

### W1. Wave stem tagger replayed on placed waves

The stem is (date, sport, event, entity, base series, side). The entity is the player code for props, the team for spreads and moneylines, and `GAME` for totals. The base series is the market without `PROT`. The safest rung is the highest strike for NO and the lowest for YES. The wave cap is max(1, ⌊n_tickets/2⌋).
- **R1** flags a rung of rank 2 or more.
- **R2** flags a stem carried on more tickets than the cap.

| Flag | Unique legs | Events | Hit | Ask | Gap (SE) | Brier |
|---|---|---|---|---|---|---|
| R1 (tighter rung) | 609 | 183 | 79.0 | 81.5 | −2.5 (2.0) | 0.160 |
| R2 only (over cap, safest rung) | 109 | 36 | 83.5 | 89.0 | −5.5 (3.3) | 0.132 |
| Clean | 4,314 | 355 | 87.3 | 87.6 | −0.4 (0.6) | 0.106 |

By fold (all sports), flagged vs clean gap: F1 +0.3 / +0.6, F2 **−10.2** / −0.2, F3 **−10.5** / −0.3, F4 +2.1 / −1.1.

90c+ legs by class (all sports), flagged vs clean gap: NO ceiling −3.3 (n 48) / +0.4 (n 1,144); `*PROT` YES −1.5 (13) / −5.1 (353); total NO −7.7 (25) / +2.6 (57); total YES −5.0 (31) / −8.1 (72); spread +7.3 (22) / +2.2 (115). Every flagged cell has n ≤ 48, and none has |z| > 2.2.

### W1b. Without NCAAB, and the nesting check

| Cell | n | Hit | Ask | Gap (SE) |
|---|---|---|---|---|
| Clean | 3,943 | 87.3 | 87.6 | −0.3 (0.7) |
| Flagged (R1 or R2) | 455 | 81.8 | 82.8 | **−1.0 (2.1)** |
| R2 only | 66 | 86.4 | 90.5 | −4.1 (4.1) |
| NBA flagged | 345 | 84.1 | 83.3 | +0.8 (2.2) |
| NFL flagged | 63 | 77.8 | 82.1 | −4.3 (7.5), 3 events |
| NHL flagged | 47 | 70.2 | 80.2 | −10.0 (5.8) |

By fold, without NCAAB, flagged: F1 +2.1 (n 48), F2 +2.4 (28), **F3 −10.4 (115)**, F4 +2.1 (264). The negative result comes from one week, and the latest fold, where most flagged legs sit, is positive.

**Rung nesting on real fills** (stems with ≥ 2 placed rungs, without NCAAB):

| Sport | Stems | Ask: safest → next | Realized: safest → next | Safest missed | …and the next rung also missed |
|---|---|---|---|---|---|
| NBA | 255 | 91.9 → 81.7 | 96.1 → 82.7 | 10 | **10** |
| NFL | 55 | 90.9 → 82.8 | 89.1 → 80.0 | 6 | **6** |
| NHL | 33 | 89.0 → 75.6 | 90.9 → 63.6 | 3 | **3** |

Readings:
- **The tighter rung costs what its price says**: 8–13c per step on placed props, the same range as CLA-755 C3. It is not mispriced. R755-1 is a probability rule because the step is expensive, not because the tighter rung is miscalibrated.
- **Nesting is exact.** When the safer rung missed, the tighter one missed every time. A stem across a wave is therefore one exposure, so R755-2's premise is right.

### W1c/d. Tickets, one-miss attribution and kill share

| Tickets | n | Won | Expected at Π ask | Mean legs | Lost by one leg |
|---|---|---|---|---|---|
| All | 254 | 6 | 9.46 | 38.5 | 21 |
| No flagged leg | 40 | 1 | 5.38 | 29.3 | 10 |
| ≥ 1 flagged leg | 214 | 5 | 4.08 | 40.3 | 11 |
| Without NCAAB, clean / flagged | 35 / 117 | 1 / 5 | 4.09 / 2.82 | | 8 / 9 |

- **Of the 21 tickets that lost by exactly one leg, 0 lost on a flagged leg.** Swapping flagged legs out would have rescued none of them. The 5 flagged-ticket wins (all F4) would each have needed their replacement legs to hit as well.
- Expected wins at Π ask overstate realized wins (6 vs 9.5). That is the familiar fill-vs-ask gap (CLA-546/548), not a v755 effect, and it is too thin to test (6 wins).
- **Kill share.** On 8 of 17 dates, one stem was carried by more than 50% of that date's tickets. On 5 dates (4 excluding a one-ticket date), one stem's miss killed more than half the wave: Dec 4 71%, Dec 11 83%, Dec 17 62%, Dec 22 100% of 4 tickets. This is the one thing R755-2 would have changed: it caps a single stem's kill share at 50%, which spreads a wave's losses across more stems. It does not raise expected wins at a fixed leg probability.

### W4. Placed legs by class, price band and fold (the 90%+ leg table)

| Class / band | n | Events | Hit | Ask | Gap (SE) | Brier |
|---|---|---|---|---|---|---|
| `*PROT` YES 85–90 | 197 | 37 | 83.8 | 87.0 | −3.3 (2.4) | 0.136 |
| `*PROT` YES 90–96 | 281 | 38 | 85.1 | 92.3 | **−7.2 (2.7)** | 0.132 |
| `*PROT` YES 96+ | 85 | 30 | **100** | 97.6 | +2.4 (0.5) | 0.0007 |
| Unprotected YES 85–90 | 239 | 74 | 87.0 | 87.3 | −0.3 (2.2) | 0.113 |
| Unprotected YES 90–96 | 302 | 82 | 90.1 | 91.9 | −1.8 (1.7) | 0.090 |
| NO ceiling 85–90 | 742 | 132 | 88.4 | 87.2 | +1.2 (1.2) | 0.102 |
| NO ceiling 90–96 | 1,046 | 131 | 92.7 | 92.2 | +0.5 (0.9) | 0.067 |
| NO ceiling 96+ | 146 | 33 | 95.9 | 97.5 | −1.6 (1.4) | 0.039 |
| Total NO 85–90 | 68 | 61 | 94.1 | 87.1 | +7.0 (3.1) | 0.061 |
| Total NO 90–96 | 78 | 68 | 91.0 | 91.8 | −0.8 (3.2) | 0.082 |
| Total YES 90–96 | 101 | 78 | 85.1 | 92.5 | −7.4 (4.1) | 0.132 |
| Spread 90–96 | 130 | 111 | 95.4 | 92.4 | +3.0 (1.9) | 0.046 |

By fold:
- **`*PROT` YES 90–96: F3 −7.3 (n 106), F4 −7.2 (n 175). 96+: F3 +4.0 (n 9), F4 +2.2 (n 76).**
- NO ceiling 90–96: F1 +5.3, F2 −1.5, F3 +0.9, F4 +0.6. NO ceiling 96+ F4: −0.9 (n 124).
- Total NO 90–96: F2 −2.3, F3 −3.2, F4 +8.8.
- Unprotected YES 90–96: F1 −3.8, F2 −0.8, F3 −1.5, F4 −2.3 (four of four negative, mean −1.8; z 1.1).

By sport, YES props under 96c: NBA `*PROT` −4.9 (1.9, n 437); NFL `*PROT` −13.0 (10.3, n 41, 4 games). Unprotected NBA −1.5 (1.4, n 526).

Without NCAAB, 90c+: NO ceiling +0.3 (0.8, n 1,192); `*PROT` YES −5.0 (2.0, n 366); total NO **+5.1 (2.9, n 37)**; total YES −5.3 (8.9, n 15); unprotected YES −1.7 (1.6, n 311).

Readings:
- **Protected star floors:** the 96c floor is the only `*PROT` rule that separates winners from losers, and it does so in both folds where `*PROT` legs exist. `*PROT` legs first appear Dec 15, so there is no earlier fold to train on. The finding replicates CLA-296/559 on the same window. It is not independent forward evidence.
- **NO ceilings** are calibrated at the ask in every fold. The 96c+ band runs slightly rich (−1.6), which matches CLA-549's "98c+ pad" finding.
- **Unprotected YES** props lose a little in every fold. That is consistent with the standing ban on unprotected YES player props; there is nothing new to act on.
- **Tail-total NO boosters** (without NCAAB) hit above the ask (+5.1), but on 37 legs and with a fold sign flip. This is the CLA-298/550/574 lead again, still below any bar.

### W5. Re-screen by fold

Legs first quoted at ≥ 85c with ≥ 2 quotes; a move is ≥ 2c (4 half-cents).

| Class / move | F1 | F2 | F3 | F4 |
|---|---|---|---|---|
| NBA props fell: n, Brier first / last | 140, 0.0840 / 0.0868 | 168, 0.1594 / **0.1533** | 100, 0.0958 / **0.0954** | 128, 0.1280 / **0.1265** |
| NBA props fell: hit vs last mid | 90.7 vs 86.4 | 81.0 vs 86.5 | 89.0 vs 86.8 | 85.2 vs 86.2 |
| NHL props fell: n, Brier first / last | 37, 0.1444 / **0.1413** | 38, 0.1175 / **0.1174** | 17, 0.0083 / 0.0127 | 7, 0.0101 / 0.0145 |
| NCAAB spread fell: n, hit vs last | 70, 85.7 vs 88.7 | 78, 83.3 vs 88.4 | 31, 80.6 vs 87.0 | 23, 82.6 vs 87.4 |
| NCAAB total fell: n, hit vs last | 140, 87.1 vs 87.4 | 107, 92.5 vs 86.7 | 68, 79.4 vs 86.3 | 80, 78.8 vs 86.6 |

- The last mid has the lower Brier in 12 of 16 falling cells (NBA, NHL, NCAAB spread, NCAAB total × 4 folds). The four exceptions are NBA props in F1, NCAAB totals in F2 and NHL props in F3–F4 (n 17 and 7). The tiny NCAAB moneyline cells (n ≤ 4) are left out. **RESCREEN holds forward.**
- NBA prop fallers land on both sides of the new mid (+4.3, −5.5, +2.2, −1.0), so no offset is justified.
- **NCAAB spread fallers miss below the new mid in all four folds** (pooled about −4.5 pp, z about −1.7 unclustered). This sample includes legs that fell below 85c, which C6 did not. But the walk-forward offset, learned from earlier folds on all NCAAB fallers and applied to the next fold, changes Brier by −0.00014 in total. **S755-2 is closed as an offset.** It remains a reason the NCAAB exclusion stays.

### W6 / W6b. Booster ladders with refit CDFs (S755-1, R755-3)

Rungs sit on the Kalshi strike grid (NFL 3, MLB 1, NHL 1, NBA 2, NCAAB 4, NCAAF 3). Admitted rungs are those with 0.90 ≤ p ≤ 0.97 (BOOSTER_ADMIT). "Safest" is the highest admitted rung per game and side.

| Sport (test) | Scheme | NO Over safest: n, gap (SE) | YES Over safest: n, gap (SE) | All admitted NO / YES gap |
|---|---|---|---|---|
| NFL 2013–26 (3,631 games) | expanding | −0.1 (0.3) | **+0.3 (0.3)** | −0.2 / +0.2 |
| NFL | rolling 3 seasons | −0.2 (0.3) | +0.2 (0.3) | −0.2 / +0.2 |
| MLB 2024–25 (3,993) | expanding | −0.1 (0.3) | **+2.0 (0.3)** | −0.3 / +2.0 |
| MLB | rolling 1 season | −0.2 (0.3) | +1.5 (0.3) | −0.4 / +1.7 |
| NHL 2024–26 (3,223; no line, unconditional goals CDF) | expanding | +0.1 (0.4) | n/a | +0.1 |
| NHL | rolling 1 season | −0.1 (0.4) | +0.1 (0.8) | 0.0 / +0.1 |
| NBA 2026-27 (223 games) | expanding by week | +0.6 (1.0) | **+2.8 (0.8)** | −0.1 / +2.7 |
| NCAAB 2026-27 (2,083) | expanding by week | −0.1 (0.4) | +0.4 (0.4) | 0.0 / +0.6 |
| NCAAF 2026 (167) | expanding by week | −0.1 (1.9) | +1.9 (1.7) | +2.5 / +2.2 |

Season detail (expanding, safest rung):
- **NFL YES:** 2013 −1.4, 2014 −1.3, 2015 +0.2, 2016 −0.2, 2017 −1.3, 2018 −1.4, 2019 +0.7, 2020 +1.5, 2021 0.0, 2022 0.0, **2023 +2.2, 2024 +1.0, 2025 +1.8, 2026 +1.8**.
- **NFL NO Over:** every season within ±1.4, except 2025 at −2.9 (SE 1.3).
- **MLB YES:** 2024 +3.0, 2025 +0.5. **MLB NO Over:** +0.2, −0.5.
- **NHL NO Over:** 2024 +1.1, 2025 −0.4, 2026 −1.2 (0.8).

Readings:
- **Tail-total NO Over boosters are calibrated against a properly refit CDF in every sport** (safest rung −0.2 to +0.6). The booster probability is not biased. R755-3 (one rung per game per wave, rung chosen inside the admit band) is an exposure rule, and the rung step stays cheap.
- **S755-1 is mostly an era effect in NFL.** With an expanding window the YES floor is +0.3 overall, against +1.0 in CLA-755's split. Since 2023 it runs +1.0 to +2.2 each season, so a rolling CDF still lags the current scoring environment. MLB's drift is decaying (2025 +0.5).
- **NBA is the strongest new cell: YES Over floor +2.8 (SE 0.8, z 3.5) on 34 test dates.** Totals finish above low strikes more often than an expanding in-season residual CDF says. It is one season, model against outcome rather than a Kalshi price test, and below the Holm bar, so it becomes **shadow S785-1**. Placed total YES legs (mostly NCAAB) ran −7.4 against the ask, so the market's YES Over asks are not cheap where we bought them. S785-1 is not a buy signal.
- NHL YES rows exist only in the rolling scheme (600 rows, 2026); the expanding fit admits none in the 90–97 band. NHL has no close line here, so its rows are a goals-distribution check, not a line-conditioned ladder.

### W7. κ ordering

Tight tracker legs at a last mid of ≥ 90c, cut into κ terciles within each class (κ = ln ask / ln mid):

| Class | κ tercile | n | Hit | Mid | Gap (SE) | Brier |
|---|---|---|---|---|---|---|
| NBA props | low | 1,010 | 94.4 | 93.8 | +0.6 (0.8) | 0.053 |
| NBA props | mid | 1,144 | 93.4 | 92.9 | +0.4 (0.7) | 0.062 |
| NBA props | high | 1,217 | 91.8 | 91.9 | −0.1 (0.8) | 0.076 |
| NCAAB lines | low / mid / high | 1,219 / 1,309 / 1,336 | 94.6 / 92.8 / 91.8 | 93.9 / 93.0 / 92.0 | +0.7 / −0.2 / −0.3 | 0.051 / 0.066 / 0.075 |
| NHL props | low / mid / high | 171 / 178 / 194 | 95.3 / 91.6 / 92.3 | 93.2 / 91.9 / 91.8 | +2.1 / −0.3 / +0.5 | 0.046 / 0.077 / 0.072 |

NBA high-minus-low gap by fold: −2.0, −1.0, 0.0, −0.4. It is never positive.

Readings:
- **κ adds no accuracy.** Hit tracks the mid in every tercile.
- **κ is anti-correlated with the mid at a fixed width.** At half-width 0.5c, κ is 0.897 at a 95c mid and 0.947 at a 90c mid. So a builder that sorts candidates by κ first prefers 90c legs over 95c legs that are just as well priced. That conflicts with the brief's rule of true leg probability before quote EV. **R785-2:** sort by mid band (2c bands) first, and use κ only inside a band.

### W8. Dabble

- 44 slips and 704 legs from Nov 28 to Dec 11, all before v755. 34 slips have exactly 16 legs; the other 10 are older builds of 14–20 legs, which the standing order no longer allows.
- Only **one** same-player pair appears across all slips (both hit), so one-player-per-slip already binds and cannot be tested.
- The 13 legs at 90%+ hit 92.3% against a model p of 92.3%. The 27 legs in the 80–90% model band hit only 55.6% against 84.7% (unclustered z about 4.2). That is an old Dabble model, out of v755 scope, and it belongs to the CLA-088/111 Dabble-engine family.
- **No Dabble change.** Slips stay at exactly 16 legs, and Blaine places them himself.

---

## 3. Rules v785: what changes relative to v755

Every item is research or shadow only. Nothing changes a live leg probability.

| Code | Status | Rule | Evidence |
|---|---|---|---|
| R755-1 V_TIGHTER_RUNG | **Keep (process)**; no calibration claim | The stem's safest admitted rung only. The reason is price, 8–13c per step on placed props. | W1, W1b |
| R755-2 STEM_WAVE_UNIT | **Keep as shadow audit; do not wire.** | Stem ≤ 50% of the wave's tickets, one rung. The aim is kill-share control, not hit rate. | W1b nesting 19/19; W1d 0 rescues, 84% of tickets touched |
| R755-3 BOOSTER_GAME_UNIT | Keep (process) | One rung per game per wave inside 0.90–0.97 | W6 booster calibration |
| R755-5 YES_PROP_SERIES | **Keep, re-confirmed** | YES props only on a `*PROT` series at ≥ 96c | W4: 96+ 100% (85 legs); 90–96 −7.2 in both folds |
| RESCREEN | Keep | Current mid, no offset | W5 12/16 cells; offset ΔBrier −0.00014 |
| **R785-1 STEM_PARSE** | New (audit fix) | Stem from the ticker, not from `thr`: 4 segments means a prop (entity = segment 3), the strike is the digits of the last segment, base = series minus `PROT`. Totals use entity `GAME`; spreads and moneylines use the team letters. | CLA-755 C3 dropped ~90% of `*PROT` legs |
| **R785-2 MID_FIRST_ORDER** | New (construction, shadow) | Sort admitted legs by ⌊mid × 50⌋ (2c bands) descending, then κ descending, then width ascending | W7 |
| **R785-3 KILL_SHARE_REPORT** | New (audit) | Every wave reports, per stem, kill_share = tickets carrying the stem / tickets in the wave, plus the wave's maximum | W1d |

### 3.1 Pseudocode: pre-bet wave audit (shadow)

```
def audit_wave(tickets):                       # tickets: [{id, legs:[{ticker, side, ask, sport, date}]}]
    n = len(tickets)
    cap = max(1, n // 2) if n >= 2 else None
    for leg in all legs: leg.stem, leg.strike, leg.cls = parse(leg)          # R785-1
    for stem, legs in group(all legs, by=stem):
        strikes = sorted(unique(l.strike for l in legs), reverse=(side == "no"))
        stem_tickets = count(unique ticket ids carrying any rung of stem)
        for l in legs:
            l.rung_rank = strikes.index(l.strike) + 1
            l.r1 = l.rung_rank >= 2                                           # R755-1
            l.r2 = cap is not None and stem_tickets > cap                     # R755-2
            l.kill_share = stem_tickets / n                                   # R785-3
            l.prot_fail = l.cls == "prot_yes" and l.ask < 0.96                # R755-5
    for t in tickets:
        t.n_flagged = count(l.r1 or l.r2 for l in t.legs)
        t.max_kill_share = max(l.kill_share for l in t.legs)
        t.rebuild_required = any(l.r1 or l.r2 or l.prot_fail for l in t.legs)
    return leg rows + ticket rows (schema cla785.wave_audit.v1)
```

Candidate ordering for the builder (R785-2): `key = (-floor(mid*50), -kappa, width)`.

### 3.2 Shadow-output schema `cla785.wave_audit.v1`

Leg rows:

| Field | Type | Meaning |
|---|---|---|
| `stem` | str | `date│sport│event│entity│base_series│side` |
| `cls` | str | `prot_yes`, `yes_unprot`, `no_ceiling`, `total_no`, `total_yes`, `spread`, `ml`, `teamtotal` |
| `rung_rank`, `rungs_in_wave` | int, int | 1 = safest |
| `stem_tickets`, `stem_cap` | int, int | R755-2 |
| `r1_tighter_rung`, `r2_over_cap`, `prot_under_96` | bool | flags |
| `kill_share_if_miss` | float | stem_tickets / n_tickets |
| `ask`, `mid`, `kappa`, `mid_band` | float, float, float, int | R785-2 inputs |

Ticket rows: `n_flagged`, `max_kill_share`, `rebuild_required`, `cross_sport` (bool).

Wave row: `n_tickets`, `max_kill_share`, `stems_over_cap`, `share_tickets_flagged`.

**Post-mortem join.** Join leg rows on `ticker:side` + date to `data/real_kalshi_combos.jsonl` and `data/real_bets/*.json` (read-only). Report by sport and fold:
- the flagged vs clean gap at the ask;
- one-miss tickets whose miss was flagged;
- realized kill share per wave.

The prototype is `CLA-785_scripts/w785_wave_tagger.py` (unexecuted; stdlib only; 5 unit tests).

---

## 4. Promotion criteria

| Item | Type | Forward bar (all on post-holdout-release data, paper only, Blaine's yes before any wiring) |
|---|---|---|
| R755-2 + R785-3 | Exposure audit | 15 waves logged in shadow; report the realized max kill share against a counterfactual v755 build at the same leg probabilities. Promote only if v755 builds keep the same mean leg mid (within 0.5 pp) while cutting the max kill share below 50% on every wave. |
| R785-2 mid-first order | Construction | 10 slates: the mid-first build must raise the mean leg mid by ≥ 1 pp at an equal ticket multiplier, measured on mids, never outcomes. |
| R785-1 stem parse | Audit fix | 0 `*PROT` legs dropped from stem accounting on 5 slates (parity against ticker counts). |
| S785-1 NBA total YES floor | Shadow | Forward z ≥ 3.0 after Holm against the **Kalshi mid** (not the CDF) on ≥ 300 legs over ≥ 20 dates. Model-only evidence never promotes. |
| S755-1 NFL/MLB | Shadow, downgraded | NFL: track the 2026 residual against a 3-season rolling CDF. MLB: re-test in 2027 only. |
| S755-2 | **Closed** as an offset | |
| S755-3 | Carried unchanged (barred class) | |

General: count every version in the ledger, use Holm across families, keep one untouched holdout (Dec 27+ stays sealed), paper-test on single contracts first, and quote stakes in dollars only when Blaine asks.

---

## 5. Multiple-testing ledger (`CLA-785_scripts/multiple_testing_ledger.jsonl`)

| Family | Looks | Largest \|z\| (n ≥ 20) | Note | Promoted |
|---|---|---|---|---|
| W1 placed wave tagger | 38 | 4.06 (spread/flag, 22 legs, all hit, mostly NCAAB) | Flagged legs fall in one fold of four | No |
| W1b without NCAAB + nesting | 24 | 2.04 (F3 flagged) | Nesting exact | No |
| W1c ticket level | 12 | 1.89 (Poisson z on wins) | Underpowered (6 wins) | No |
| W1d one-miss / kill share | 2 | n/a (counts) | 0 rescues | No |
| W4 class × band × fold | 74 | 4.8 (`*PROT` 96+ all-hit cell, degenerate SE); 2.7 (`*PROT` 90–96) | Replicates CLA-296/559 | No (already standing) |
| W5 re-screen folds + walk-forward offset | 41 | n/a (Brier comparisons) | Offset null | No |
| W6 seasonal CDF ladders | 57 | 7.5 (MLB YES 2024, +3.0, SE 0.4) | Model vs outcome; decays by 2025 | No |
| W6b in-season CDF ladders | 12 | 3.5 (NBA YES) | Model only, 34 dates | No → S785-1 |
| W7 κ terciles | 21 | 1.31 | No accuracy | No |
| W8 Dabble | 6 | about 4.2 (80–90 model band, 27 legs, unclustered) | Pre-v755 slips; not a v755 test | No |
| **Total** | **287** | Holm 5% bar ≈ \|z\| 3.75 | The cells above the bar are model-vs-outcome drift (MLB, NBA YES floors), all-hit cells (`*PROT` 96+, NCAAB spreads), or an old Dabble model band. None is a market leg candidate. | **0** |

The values are recomputed by jq from the stored JSON (cells with n ≥ 20 and SE > 0); `multiple_testing_ledger.jsonl` is the reference.

---

## 6. Red team (Maya) and limitations

1. **Every placed-leg result is in-sample to the rule-making window.** CLA-755 and CLA-296/559 used the same Dec 1–26 fills. The fold structure tests stability across weeks, not truly unseen data. The truly forward test needs the Dec 27+ holdout, which stays sealed.
2. **The flagged-leg F2/F3 dips are clustered.** F3's −10.4 comes from 115 legs on 22 events, and most flagged NHL legs sit in it. One bad week is not a calibration effect, and F4 (264 legs) reverses it.
3. **Ticket counterfactuals are crude.** "0 of 21 one-miss tickets died on a flagged leg" is exact, but it does not price what the replacement legs would have done. Six wins make any ticket-level test meaningless.
4. **Fill ask ≠ mid.** W4 grades placed legs against the fill ask, which runs above the mid by about half the width (CLA-545). A −1 to −2 pp gap at the ask is roughly calibration at the mid.
5. **The `*PROT` evidence covers only F3–F4** (protected legs start Dec 15), with 85 legs at 96c+ and 0 misses. An all-hit cell has a degenerate SE. The rule rests on the 90–96c failures (−7.2 in both folds), not on the 96+ cell.
6. **The W6 CDFs are line-conditioned residual CDFs, not market prices.** The NHL rows use no line at all. NBA has one season of 223 test games, so S785-1 is model drift until it is checked against Kalshi mids.
7. **κ terciles use the tracker's tight books only**, so very wide books are excluded and κ's range is compressed. The direction (κ demotes high mids) is arithmetic and holds regardless.
8. **NCAAB dominates the line-class cells.** Every live-relevant conclusion above is restated without NCAAB.
9. **The wave is the slate date, not date × placement tag.** So the R2 cap counts every ticket placed that day and is looser than a true per-wave cap. With a per-tag wave there would be more R2 flags, not fewer.
10. **Total stems are split by side.** YES Over and NO Over on one game are separate stems, so the tagger does not catch an Over/Under bracket (CLA-548 found 0 double misses on brackets anyway).
11. **Π ask leaves out void and unfinalized legs.** 13 combos with no graded legs drop out (267 → 254), and 5 tickets have a miss count that disagrees with `ticket_won`.
12. **W6 NHL uses the raw goal total.** Whether it includes the shootout goal, which Kalshi counts, is unverified, so shootout games may be off by one goal at a strike.
13. **The W7 tercile cut points come from the whole sample.** That is fine as a description of the κ–mid relation, but it is not a forward rule. R785-2 uses fixed 2c bands instead.
14. **The Python port is unexecuted.** A desk check against the jq found no logic difference. The one cosmetic difference: Python's `replace` strips every `PROT` where jq's `sub` strips the first, and no market name contains it twice.

---

## 7. Files

- Report: this file.
- `research/claude_architect/reports/CLA-785_scripts/`:
  - `e785.jsonl`: 9,790 graded ticket-legs with parsed stems, classes and folds.
  - `t785_tagged_legs.jsonl`: 5,032 unique legs with R1/R2 flags, rung ranks and caps.
  - `tk785_tickets.jsonl`: 254 tickets with flags and Π ask.
  - `w1_wave_tagger_legs.json`, `w1b_nocbb_and_nesting.json`
  - `w4_class_band_fold.json`
  - `w5_rescreen_folds.json`
  - `w6_rolling_cdf_seasonal.json`, `w6b_expanding_cdf_inseason.json`
  - `w7_kappa_terciles.json`
  - `multiple_testing_ledger.jsonl`: 287 looks, 0 promoted.
  - `w785_wave_tagger.py`: unexecuted port of the R785-1 parser, the R755-1/2 tagger and the `cla785.wave_audit.v1` audit, with unittest.
  - `README.md`: verbatim programs and golden values.

The research-only hold (Dec 27, 12:36 PM PT) applies: nothing here changes live pools, tickets, Dabble slips or models without Blaine's explicit yes.
