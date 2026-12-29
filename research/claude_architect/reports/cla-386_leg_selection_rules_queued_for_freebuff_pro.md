# CLA-386: Leg-selection rules for "Queued for Freebuff Pro" (EXT-001, EXT-002, EXT-003)

**Author:** Claude Architect, Worker 2. **Written:** 2026-12-27, about 20:52–21:20 PST.
**Status:** research and spec only. Nothing is wired or placed, and every shadow stake is $0.00.
**Programs and prototype:** `research/claude_architect/reports/CLA-386_scripts/`. The README holds programs P1–P9 with their check values; `cla386_leg_rules.py` is the rule module.

**How the numbers were made.** `python3` was refused in this session, so every number here comes from the inline `jq` programs in the README. The Python module is a port of those rules and **has not been executed**. Its `selftest()` assertions use values the jq passes produced.

---

## Executive summary

1. **What the topic is.** The heading at `research/discovery/external_models_gap_audit_2026-12-23.md:64-67` lists three Freebuff studies that never reported (CLA-198 §2.1):
   - **EXT-001:** Unabated-style median-to-mean inversion for alt-rung pricing.
   - **EXT-002:** DARKO per-stat decay half-lives, plus an NHL starting-goalie prior.
   - **EXT-003:** sharp-trader execution (probe-then-maker, a 50–70c entry band, a cut below 30c, maker NO against YES-biased flow).

   CLA-189, 194, 195, 198 and 288 have already tested them. This brief turns those verdicts, plus five new measurements, into admission rules, vetoes, caps and independence rules for Kalshi Protected combos (100x/250x/500x/1000x ladders) and for 16-leg Dabble slips.

2. **One idea becomes a real leg rule: EXT-001 for game-total tail boosters.** I set a minimum distance from the market median by walk-forward, then tested it on the following season. Distances are on the 0.25 grid. The gates in §5 sit at or just under the largest distance a recent fold chose: 18 and 24 points for NFL, 6.5 and 8.5 runs for MLB.

   | Sport, class | Target | Min distance | Test games | Predicted | Hit | Brier |
   |---|---|---|---:|---:|---:|---:|
   | NFL NO-over ceiling | 90 | 17.25–18.25 pts | 2,455 (535 dates, seasons 2018–2026) | 90.6% | 90.3% | 0.0879 |
   | NFL NO-over ceiling | 95 | 23.25–24.25 pts | 2,455 | 95.4% | 94.9% | 0.0480 |
   | MLB NO-over ceiling | 90 | 6.25–6.75 runs | 8,665 (685 dates, 2022–2025) | 91.1% | 91.1% | 0.0806 |
   | MLB NO-over ceiling | 95 | 8.75 runs | 8,665 | 95.5% | 95.6% | 0.0416 |

   YES-over floors need less distance: NFL 16.25–17.25 points hit 92.1%, MLB 4.75–5.25 runs hit 91.5%. That is the median-not-mean effect.

3. **New: the live NFL booster envelope does not reach 90% on its own.** `tail_total_boosters.py:46-49` requires a line of at least 58.5 and a margin of at least 12 points.
   - Over 3,256 NFL games, the smallest rung that passes those two gates hit **85.0%**.
   - In games that closed at 47 or more, it hit **81.3%**. There the 12-point margin is what binds, and 12 points is only an 81.6% tail.
   - Today the `ask ≥ 0.90` and `model_p ≥ 0.90` gates are what keep NFL boosters at 90%.
   - **Rule B1:** require at least 18 points from the Kalshi 50% crossing. This makes the envelope match the claim. A fixed distance works the same whether the game closed low or high: at 18.25 points, ceilings hit 90.7 / 90.6 / 91.1% across closing-total bands.

4. **The market already prices this.** On the Dec 26 NFL ladders, the tail engine and the tight mid agree within 0.2–0.8 pp (CLA-288 §5). B1 is a **calibration floor, not an edge**: it keeps short-distance rungs off tickets when the quote is stale or wide. The mid stays the leg probability.

5. **EXT-002 and EXT-003 become tags or explicit non-rules.**
   - **Per-stat half-lives:** a minutes half-life of 2 games beats flat (z −5.9), but the projection still loses to the mid on 90c+ legs (CLA-189).
   - **NHL goalie-start prior:** null at 90c+ (CLA-198). A likely backup goes with more games of 5+ goals against, but not with a game total of 10+ (6.8% against 6.9%; CLA-189). So it is not a veto for NHL NO Over 9.5. It stays a confirmation trigger: wait for the confirmed goalie.
   - **EXT-003 maker NO (new test):** at 85c+ on 14,660 tight legs, NO legs hit **+0.2 pp (SE 0.2)** above the mid and YES legs **+0.4 pp (SE 0.7)**. The sign is the same in both halves of the month, so there is no side to prefer.
   - **50–70c band:** calibrated (CLA-194/198) and outside our 85%+ priority, so there is no band preference.
   - **Maker fills:** they pick worse legs (91.4% against 93.2%; CLA-194), and research workers may not send RFQs. There is no maker path.

6. **New: misses on real placed game-line legs cluster by slate.**
   - Pregame NO game-line legs on the live sports (NCAAB excluded), at an ask of 85–90c, went 52 of 60. **Six of the eight misses came on Dec 21.**
   - At 90c+ they went 35 of 36, against a 91.9c average ask.
   - That supports **cap B2**: at most one tail booster per game, and at most three game-line legs per sport per ticket.

7. **Multiplier efficiency.** Three B1-compliant NFL boosters, each 1–2c wide, multiply the ticket by only **1.20x**. They cost 19% of the win probability, have κ = 0.875 and fill **4% of a 100x budget**. Boosters are there for independent, calibrated diversification, not for multiplier. Prefer 1c-wide rungs: one 1c-wide leg has κ = 0.94.

8. **Promote nothing now.** B1 enters as a shadow **WARN** in the pre-bet audit. Promotion needs a forward test with t ≥ 3.0 on graded legs from Dec 27 onward and Blaine's yes (§9).
   - Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop.
   - Dabble stays at exactly 16 legs.
   - If the safer rung is at its cap, switch game or player; never take a tighter rung.

---

## 1. Topic and prior verdicts carried forward

| Item | Leg-relevant claim | Verdict so far | Source |
|---|---|---|---|
| EXT-001 | The main line is a median, so alt-rung tails differ by side | **True for NFL and MLB totals** (mean above the close by 0.45 pts and 0.42 runs). The market prices it. The live symmetric formula over-rates MLB NO-over ceilings by about 2.5 pp | CLA-198 §4; CLA-288 §4–6 |
| EXT-001, props | Median vs mean reading of a player main line moves tail rungs | Readings tie on floors, and neither beats the rung's own mid | CLA-189 |
| EXT-002a | Per-stat half-lives (minutes 2 games, rates 20–40) | Better projections (RMSE 6.15 against 6.44), still lose to the mid at 90c+ (+0.0052 Brier on YES legs) | CLA-189, CLA-190, CLA-198 |
| EXT-002b | NHL starting-goalie probability prior | Brier vs mid +0.00028 (SE 0.00020) at 90c+. A likely-backup tilt on NO ceilings has the wrong sign (77 of 80 hit) | CLA-198 §5 |
| EXT-003 | 50–70c band; under-30c cut; maker NO; probe then maker | The band is calibrated (−0.1 pp, SE 1.0). Filled maker legs hit 1.84 pp worse (SE 0.76). Stakes concentrated in the top 5% won 0 of 15 | CLA-194, CLA-195, CLA-198 |

The Freebuff sessions for all three were closed by the daemon on Dec 23 without a report. No new Freebuff output exists to translate. The rules below rest on the desk's own tests.

## 2. Data (read-only; no database opened)

| Input | Rows | Span | Use |
|---|---:|---|---|
| `CLA-113_scripts/games_nfl.jsonl` | 3,256 games | 2015 to Dec 25, 2026 | NFL distance rule, envelope audit |
| `CLA-113_scripts/games_mlb.jsonl` | 10,453 games | Apr 2021 to Aug 2025 | MLB distance rule |
| `CLA-113_scripts/games_nba.jsonl` | 344 games | Oct 20 to Dec 25, 2026 | NBA envelope audit |
| `CLA-288_scripts/placed_game_line_legs.jsonl` | 873 legs, 585 pregame graded with ask | Dec 1–25, 2026 | real placed-leg check |
| `CLA-182_scripts/panel.jsonl` | 31,103 tracker legs, 14,660 tight at 85c+ | Dec 3–25, 2026 | EXT-003 side and band test |
| `CLA-288_scripts/ladder_shadow_rows.jsonl` | 294 tight rungs at 85c+ | snapshot Dec 26, 18:25 UTC | worked examples (prices only) |

- **No look-ahead.** No result from a game on or after Dec 27, 2026 was opened. The worked examples use Dec 26 pre-game quotes only.
- **Walk-forward.** Each test season sees only earlier seasons.
- **Residual.** `r = final total − closing total`.
- **Leg classes.** A NO-over **ceiling** at distance `d` hits when `r < d`. A YES-over **floor** hits when `r > −d`. Grid distances sit on x.25, so there are no pushes.

## 3. Feature definitions (exact)

| Feature | Definition |
|---|---|
| `mid` | `(yes_bid + yes_ask)/2` on the leg's side; the leg probability (G1) |
| `width` | `ask − bid` on the leg's side |
| `center` | The Kalshi ladder's 50% crossing of the interpolated YES mid (CLA-198 P8 `l50`). Fall back to the consensus closing total when the ladder has fewer than 3 tight rungs |
| `dist` | `abs(rung − center)`, in points or runs |
| `leg_class` | `ceiling` if (side NO and rung > center), else `floor` (game totals) |
| `ext001_class` | The largest q in {0.90, 0.95} with `dist ≥ DIST_GATE[sport, class, q]` (§5 B1); else null |
| `game_share` | The leg's game's share of the ticket's −ln(ask) budget (CLA-372) |
| `kappa` (κ) | `Σ −ln(ask) / Σ −ln(mid)` over the ticket's legs: the share of the true-probability cost that is returned as multiplier. 1.0 for zero-width quotes |
| `expected_misses` | `Σ (1 − mid)` |
| `goalie_start_bucket` | CLA-288 §3.3: P(No.1 starts) under 0.35 is `backup_likely`, 0.35–0.70 `uncertain`, otherwise `no1_likely`. Tag only |

## 4. Evidence

### 4.1 EXT-001 distance rule, walk-forward (README P1, P2)

**NFL residual tail by distance** (3,256 games, pooled; for reading the table, not for picking the gate):

| d (pts) | 12.25 | 14.25 | 16.25 | 17.25 | 18.25 | 20.25 | 21.25 | 22.25 | 24.25 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ceiling hit % | 81.6 | 85.4 | 88.5 | 89.6 | 90.8 | 92.6 | 93.4 | 94.2 | 95.4 |
| Floor hit % | 83.4 | 87.9 | 91.0 | 92.5 | 93.3 | 95.2 | 96.0 | 96.8 | 97.7 |

**Distance chosen on earlier seasons, scored on the next one:**

| Sport | Class | Target | Distances chosen | Test legs (dates) | Mean predicted % | Hit % | Gap (pp) | Brier |
|---|---|---|---|---:|---:|---:|---:|---:|
| NFL | ceiling | 0.90 | 17.25 (2018–20), 18.25 (2021–26) | 2,455 (535) | 90.6 | 90.3 | −0.3 | 0.0879 |
| NFL | ceiling | 0.95 | 23.25–24.25 | 2,455 (535) | 95.4 | 94.9 | −0.5 | 0.0480 |
| NFL | floor | 0.90 | 16.25–17.25 | 2,455 (535) | 90.9 | 92.1 | +1.2 | 0.0726 |
| NFL | floor | 0.95 | 20.25–22.25 | 2,455 (535) | 95.4 | 96.2 | +0.8 | 0.0369 |
| MLB | ceiling | 0.90 | 6.25–6.75 | 8,665 (685) | 91.1 | 91.1 | 0.0 | 0.0806 |
| MLB | ceiling | 0.95 | 8.75 | 8,665 (685) | 95.5 | 95.6 | +0.1 | 0.0416 |
| MLB | floor | 0.90 | 4.75–5.25 | 8,665 (685) | 91.4 | 91.5 | +0.1 | 0.0775 |
| MLB | floor | 0.95 | 5.75–6.25 | 8,665 (685) | 95.6 | 95.4 | −0.2 | 0.0435 |

- **NFL by season, 90% ceilings:** 89.9, 89.5, 88.1, 92.3, 90.1, 89.5, 91.2, 90.5, 91.2. None is below 88%.
- **MLB by season, 90% ceilings:** 92.3, 89.2, 91.8, 91.5.
- **Comparison.** At the formula's own 90% rung, CLA-288 found the live symmetric formula hits 87.5% on MLB ceilings, 93.9% on MLB floors and 92.9% on NFL floors. The distance rule is calibrated on both sides because it reads each tail separately.

**Fixed distance by closing-total band (P5).**

| Band | n | NFL ceiling d 18.25 | NFL ceiling d 24.25 | NFL floor d 16.25 |
|---|---:|---:|---:|---:|
| close < 42 | 717 | 90.7 | 95.3 | 93.9 |
| 42–47 | 1,396 | 90.6 | 95.3 | 90.5 |
| ≥ 47 | 1,143 | 91.1 | 95.7 | 89.9 |

| MLB band | n | ceiling d 6.75 | ceiling d 8.25 | floor d 5.25 |
|---|---:|---:|---:|---:|
| close < 7.75 | 2,529 | 92.2 | 94.9 | 95.5 |
| 7.75–8.75 | 4,412 | 91.9 | 94.8 | 92.5 |
| ≥ 8.75 | 3,512 | 90.6 | 94.4 | 90.5 |

Reading:

- **Ceilings.** An absolute distance holds across bands in both sports; MLB's spread is 1.6 pp at most.
- **Floors.** They depend on the closing level, because low totals cannot fall far. In NFL, floors at 16.25 points hit 93.9% in low-total games and 89.9% in high-total games.
- **So** the floor gates in §5 take a band adjustment: add 1 point (NFL) or 0.5 runs (MLB) when the close is in the top band. A floor class is shadow-only anyway (B4).

### 4.2 Live booster envelope audit (P3, P4)

| Live rule (`tail_total_boosters.py`) | Games | Smallest passing rung hit % | Note |
|---|---:|---:|---|
| NFL: line ≥ 58.5 and margin ≥ 12 | 3,256 | **85.0** (mean distance 14.5) | close < 42: 91.2; 42–47: 85.0; ≥ 47: **81.3**. Where the 12-point margin binds (1,418 games): 81.2 |
| NFL, 2021+ only | 1,652 | 85.4 | stable |
| NBA: line ≥ 255.5 and margin ≥ 25 | 344 (2026-27) | 95.6 (mean distance 30.7) | the 255.5 line floor binds; a 25.25 margin alone gives 93.3 |

- **NFL.** The envelope alone allows rungs that are 81–85% propositions. The live `ask ≥ 0.90` and `model_p ≥ 0.90` gates do the work today.
  - Raising the margin gate to 18 makes the envelope itself a 90% rule. It also removes the dependence on `model_p`, which for NFL NO totals is the symmetric formula (`prewarm_pool.py:801-817`). That formula is about right on NFL ceilings but not on MLB ceilings (CLA-288).
  - The gain is about 1.2 pp per leg at the boundary: 89.6% at 17.25 points against 90.8% at 18.25.
- **NBA.** The envelope is conservative. No change.
- **NHL.** NO Over 9.5 with the consensus at 6.0 or less is at least 3.5 goals of distance, and the 2026-27 prior is 0.925 (CLA-364, n = 592). There is no new NHL distance test: 139 lined games is too few.

### 4.3 EXT-003: side and price band on tight legs (P7, P8)

Hit minus mid at 85c+, width 5c or less, with standard errors clustered by date:

| Side | Window | Legs | Dates | Hit − mid (pp) | SE |
|---|---|---:|---:|---:|---:|
| NO | Dec 3–14 | 5,914 | 12 | +0.1 | 0.2 |
| NO | Dec 15–25 | 4,497 | 8 | +0.4 | 0.4 |
| YES | Dec 3–14 | 2,264 | 12 | +0.5 | 1.2 |
| YES | Dec 15–25 | 1,985 | 9 | +0.3 | 0.7 |
| NO, by sport | all | NBA 4,385 / NCAAB 5,066 / NHL 960 | | +0.3 / +0.2 / −0.2 | 0.4 / 0.5 / 1.0 |
| YES, by sport | all | NBA 1,840 / NCAAB 2,408 | | +1.3 / −0.2 | 0.7 / 1.0 |

- **Sides.** The NO-minus-YES difference is about −0.2 pp, well inside one SE. The "maker NO against YES-biased flow" claim gives **no taker-side leg preference** at our prices.
- **Bands (P8, 24 cells).** Hit is within ±1.0 pp of the mid in 19 of 24 cells. All five exceptions sit above the mid:
  - YES 50–70c, late half: +3.3 (n = 531);
  - YES 95–98c, early half: +1.8 (n = 293);
  - NO 70–85c, late half: +1.4 (n = 2,810);
  - YES 98c+: +1.7 and +1.6 (n = 49 and 59; every leg hit).

  Only the small 98c+ YES cell repeats in both halves. The 98c+ veto (B5) is about wasted multiplier, not accuracy.
- **Ask vs mid.** The mid has the lower Brier score in 12 of 24 cells; every difference is within ±7 ×10⁻⁴.
- **Conclusion.** Admit on the mid (G1). There is no band preference.

### 4.4 Real placed game-line legs, pregame (P6)

| Group (ask ≥ 85c) | Legs | Dates | Hit % | Mean ask % | Misses | Worst date |
|---|---:|---:|---:|---:|---:|---|
| Live sports, NO, 85–90c | 60 | 6 | 86.7 | 87.4 | 8 | **Dec 21: 24 of 30** (6 of the 8 misses) |
| Live sports, NO, 90c+ | 36 | 5 | 97.2 | 91.9 | 1 | Dec 21: 15 of 16 |
| Live sports, YES, 85–90c | 14 | 4 | 100 | 87.4 | 0 | none |
| Live sports, YES, 90c+ | 6 | 2 | 83.3 | 90.7 | 1 | Dec 21 |
| NCAAB, NO, 90c+ | 124 | 7 | 91.9 | 92.3 | 10 | Dec 11: 13 of 16 |
| NCAAB, YES, 85–90c | 54 | 6 | 81.5 | 87.1 | 10 | Dec 2: 14 of 19 |
| NCAAB, YES, 90c+ | 102 | 5 | 87.3 | 92.6 | 13 | Dec 8: 31 of 39 |

- **"Live sports"** means NBA, NFL and NHL. NCAAB legs are banned on live tickets.
- **NHL spread NO legs at 85c+ went 5 of 8**, against an 88.9c average ask (P6 rows), on at most 5 dates. This is too small to set a rule, so it gets a watch tag, `nhl_puckline_no_watch`.
- **What it supports:**
  1. The live-sport NO game-line legs at 90c+ are fine.
  2. Misses come in slate clusters (Dec 21), so caps by sport and slate matter more than leg-level tweaks.
  3. The NCAAB ban on live tickets is right: YES totals and spreads run 5 pp under their asks, in slate clusters.

## 5. The rules

All thresholds use the **tight mid**. "Floor" in G1 means Blaine's requested probability floor for that run.

### 5.1 Global gates (every Kalshi leg)

| ID | Rule | Kind | Evidence |
|---|---|---|---|
| G1 | Admit only if `mid ≥ floor`. Never admit on the ask, `cal_p` or a model edge | inclusion | CLA-184/273/369; §4.3 |
| G2 | `width ≤ 4c` (BP-87). Recheck the mid within 60 minutes of placement for any quote first seen 12 h or more before start | veto | CLA-125, CLA-363, CLA-375 (12h+ quotes run 1.5 pp short at 90–95c) |
| G3 | Core six sports only. No NCAAB leg on a live ticket | veto | standing orders; §4.4 |
| G4 | Pregame only; no in-play legs and no unverified start times | veto | CLA-375; pool `start_utc` +3 h trap (CLA-303) |

### 5.2 Protected star floors (YES player props)

| ID | Rule | Kind | Evidence |
|---|---|---|---|
| P1 | Every YES player prop must be a `*PROT` market designated protected. Protected Picks stays on for the ticket | mandatory | standing orders |
| P2 | A `*PROT` YES leg needs `mid ≥ 0.96` | veto | CLA-359 (forward z −2.8 under 96c), CLA-369, CLA-377 (96c+ went 79 of 79) |
| P3 | EXT-002a projections (minutes half-life 2, rates 20–40) are display only, never an admission input | tag | CLA-189: they lose to the mid at 90c+ |
| P4 | No player NO ceilings | veto | standing orders |
| P5 | At most one leg per player per ticket. If the player's safer rung is at its exposure cap, **switch players** | cap | CLA-282, CLA-362 (same-entity double misses 3.8x), CLA-306 |

### 5.3 Right-tail breakouts

| ID | Rule | Kind | Evidence |
|---|---|---|---|
| R1 | Do not reprice prop ladders with a median-to-mean inversion (EXT-001 on props). Ladder breakouts are calibrated at the mid | non-rule | CLA-189, CLA-378 |
| R2 | A breakout YES rung on a player is still a YES player prop, so P1 and P2 apply. In practice this keeps unprotected breakout rungs off Kalshi tickets | mandatory | standing orders |

### 5.4 Independent extreme tail-total and spread boosters (EXT-001)

| ID | Rule | Kind | Evidence |
|---|---|---|---|
| **B1** | **NFL NO-over ceiling:** `dist ≥ 18` points from `center` for the 90% class, `≥ 24` for the 95% class. **MLB:** `≥ 6.5` runs (90%) and `≥ 8.5` runs (95%). The leg must also pass G1 at the requested floor. Shadow WARN until promoted (§9) | inclusion threshold | §4.1, §4.2 |
| B2 | At most one tail booster per game. At most three game-line legs (totals, spreads, team totals) per sport per ticket. At most three legs per game in total | exposure cap | §4.4 slate cluster; CLA-374 (line legs rho 0.10–0.17), CLA-377 |
| B3 | If the safer booster rung is at its cap, switch to a different game. Never take the tighter rung (smaller `dist`) on the same game | cap | standing orders; CLA-306 |
| B4 | YES-over floors (NFL `≥ 17` points, `≥ 18` if the close is 47+; MLB `≥ 5` runs, `≥ 5.5` if the close is 8.75+) are a **shadow class only**. The live booster path is NO Over only | shadow | §4.1 |
| B5 | Booster `mid < 0.98` | veto | CLA-363 |
| B6 | NHL boosters (BP-88 vetoes: goalie, xG, crew) need the confirmed starting goalie. The EXT-002b start prior is a tag, not a veto | confirm trigger | CLA-189 (6.8% against 6.9% for totals of 10+), CLA-198, CLA-378 |
| B7 | NBA, NCAAF, NHL totals and all spreads: no distance gate (too little history, or no side effect). Admit on the mid plus the existing BP-88 rules, tagged `ext001_no_distance_history` | tag | CLA-288 §4 |
| B8 | MLB NO-total legs: do **not** grade with `normal_tail_under` when the season starts. That formula's 90% is about 87.5% (CLA-288). Use B1 distances or the mid | veto on the input | CLA-288 §6 |

### 5.5 Execution (EXT-003)

| ID | Rule | Kind | Evidence |
|---|---|---|---|
| X1 | No side preference (NO vs YES) at equal mid | non-rule | §4.3 |
| X2 | No 50–70c band preference, and no under-30c logic (outside our 85%+ legs) | non-rule | CLA-194, CLA-198 |
| X3 | No maker accumulation or probe-then-maker path for legs. Research workers never send RFQs | prohibition | CLA-194 (filled legs −1.84 pp), GB-145 control |
| X4 | Stake as Blaine requests, in dollars. Do not concentrate stake by conviction | prohibition | CLA-194 (top 5% by stake won 0 of 15) |

### 5.6 Ladders: multiplier efficiency

- **Win probability.** At a fixed multiplier M, P(win) ≈ R/M, where R is the return ratio, roughly κ applied in log space (CLA-356). Leg selection cannot raise P(win) at fixed M except by raising R. That means calibrated mids and tight quotes.
- **Rank by κ.** Among admitted legs, prefer 1c-wide quotes. A 92/93c leg has κ = 0.94; a 93/95c leg has κ = 0.83.
- **Size of the booster job.** Boosters typically fill about 4–8% of a 100x budget (ln 100 = 4.61). They should never be added to reach a rung.
- **Building to a rung.** Ladder rungs (100x/250x/500x/1000x) are built from anchors and `*PROT` floors. When a rung is not buildable under B2 and P5, skip that rung rather than relaxing a cap. CLA-377 found only 100x buildable on the Dec 27 pool at three or fewer legs per game.

### 5.7 Dabble 16-leg slips

| ID | Rule | Evidence |
|---|---|---|
| D1 | Exactly 16 legs. Blaine places Dabble slips himself | standing orders |
| D2 | NHL legs only after goalie and injury reports (about 2:30 PM PT) | standing orders; B6 |
| D3 | EXT-001 and EXT-003 do not apply: there is no game-line ladder or order book. EXT-002a and the last-10 light are display only. The last-10 light on Dabble legs: green (8+ of 10) went 57% on 28 legs; red went 42% on 24 legs against 57% implied. Both are too small | CLA-189 |
| D4 | One leg per player and at most three legs per game, with the same switch-player rule as P5 | CLA-356 (Dabble D1 calibrated) |

### 5.8 Pre-bet and post-mortem audit

- **Pre-bet**, per leg: `mid`, `width`, `dist`, `ext001_class`, `goalie_start_bucket` and every rule ID that fired.
- **Pre-bet**, per ticket: Protected Picks on, `*PROT` on every YES prop, B2 counts, κ, expected misses at mids, approximate multiplier at asks.
- **Post-mortem**, after settlement only: attribute each miss to a rule class. B1-admitted, B1-WARN, PROT ≥ 96c, anchor.
- **Grouping.** Group misses by slate date and game, because misses cluster by slate (§4.4).
- **Cash-outs.** Do not count cash-outs as wins (`legs_all.jsonl` trap).

## 6. Worked examples (Dec 26, 18:25 UTC quotes; prices only)

### 6.1 Booster admission on NFL totals (P9 rows)

| Ticker | Side | dist | Bid/ask | Mid | Live envelope + gates | B1 (90 class) | Note |
|---|---|---:|---|---:|---|---|---|
| KXNFLTOTAL-26DEC27NENYJ-59 | NO | 17.5 | .89/.92 | .905 | pass (line 58.5, margin 17.5, ask .92, formula .903) | **WARN: dist < 18** | the 17.25 tail is 89.6% historically |
| KXNFLTOTAL-26DEC27LACMIA-60 | NO | 17.5 | .90/.93 | .915 | pass | **WARN** | take LACMIA-63 instead (safer rung, same game) |
| KXNFLTOTAL-26DEC27LACMIA-63 | NO | 20.5 | .93/.95 | .940 | pass | pass, 90 class | |
| KXNFLTOTAL-26DEC27SFKC-67 | NO | 19.375 | .91/.92 | .915 | pass | pass, 90 class | 1c wide |
| KXNFLTOTAL-26DEC27TBATL-64 | NO | 22.5 | .93/.95 | .940 | pass | pass, 90 class | |
| KXNFLTOTAL-26DEC27TENLV-70 | NO | 17.571 | .89/.90 | .895 | pass | **WARN**, and fails a 0.90 floor on mid | |
| KXNFLTOTAL-26DEC26WASMIN-65 | NO | 22.125 | .94/.96 | .950 | pass | pass, 90 class (95 class needs 24) | |

- **Same game.** WASMIN-62 (dist 19.1) and WASMIN-65 (22.1) are on one game, so B2 allows one of them.
- **Cap switch (B3).** If WASMIN-65 is at its exposure cap, the replacement is the best admitted booster from a **different** game, for example TBATL-64. It is not WASMIN-62.

### 6.2 Booster block on a protected combo

Take SFKC-67, TBATL-64 and LACMIA-63: three games, one booster each, all NFL (so B2 allows no fourth NFL line leg). Checked with jq.

| Quantity | Value |
|---|---|
| Σ −ln(ask) | 0.1860, so the approximate multiplier at asks is **1.204x** |
| P(all three hit) at mids | 0.915 × 0.94 × 0.94 = **0.808** |
| Expected misses | 0.205 |
| κ | 0.875 |
| Share of a 100x budget | 4.0% |

The rest of a 100x ticket (ln budget about 4.42) must come from high-conviction winning-side YES anchors and `*PROT` floors at 96c+, at three or fewer legs per game and one leg per player.

The multiplier is the product of asks. Kalshi's combo RFQ price can differ (CLA-290, CLA-311).

### 6.3 Cap switch on a protected star floor

- Suppose a star's `*PROT` points floor at rung 1 (mid .97) is at its exposure cap. The tighter rung 2 (mid .93) is **not** a substitute: it is a tighter rung on the same player, and it also fails P2 at under 96c.
- The builder moves to the next player's admitted `*PROT` rung-1 floor at 96c+. It must be in a different game if that game already has three legs.

### 6.4 Dabble

The builder fills 16 legs from the core sports.

- One leg per player and at most three legs per game.
- NHL legs are left open until the 2:30 PM PT goalie report.
- If only 15 compliant legs exist, the slip is not built. The rule is exactly 16, so the builder never pads it with a non-compliant leg.

## 7. Pseudocode

```
for leg in pool:
    if leg.sport not in CORE6 or (live and leg.sport == ncaab): veto
    if width > 0.04 or mid < floor: veto                       # G1, G2
    if first_seen_hours >= 12 and recheck_age_min > 60: recheck mid    # G2
    if leg is YES player prop:
        require protected and mid >= 0.96                          # P1, P2
    if leg is player NO ceiling: veto                              # P4
    if leg.is_booster:
        if mid >= 0.98: veto                                       # B5
        if sport in (nfl, mlb) and kind == game_total and side == NO:
            q = max{q : dist >= DIST_GATE[sport, ceiling, q]}      # B1
            if q is None: WARN ext001_distance_short (shadow), block once promoted
        if sport == nhl and not goalie_confirmed: hold             # B6
    tag ext002 projections, goalie bucket, price band (display only)
ticket = build from anchors + PROT floors + boosters, ranked by kappa
enforce: <= 1 booster/game, <= 3 line legs/sport, <= 3 legs/game, 1 leg/player   # B2, P5
if a safer rung is capped: replace from another game or player, never a tighter rung   # B3
emit shadow rows; audit Protected Picks on and *PROT on every YES prop
```

The Python port is `CLA-386_scripts/cla386_leg_rules.py`: `admit_leg`, `ticket_checks`, `replace_capped_booster`, `dabble_checks`, `shadow_row` and `selftest`. It has not been executed.

## 8. Shadow-output schema (`cla386.v1`, one row per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `row_type` | str | `"cla386.v1"`, `"leg_rule"` |
| `ts_utc`, `slate_date` | str | quote time; slate |
| `ticker`, `sport`, `kind`, `side` | str | leg identity; kind is `game_total`, `spread`, `team_total`, `player_prop` or `moneyline` |
| `bid`, `ask`, `mid`, `width` | float | quote on the leg's side |
| `leg_class`, `dist` | str or null, float or null | game-line tail class and distance from `center` |
| `protected`, `is_booster` | bool | `*PROT` market; booster role |
| `ext001_class` | 0.90, 0.95 or null | B1 class |
| `admit` | bool | all leg rules passed |
| `reasons` | list[str] | rule IDs that fired, for example `ext001_distance_short`, `prot_yes_mid_lt_96c`, `width_gt_4c` |
| `tags` | list[str] | `ext002_proj_*`, `goalie_start_bucket:*`, `ext001_no_distance_history`, `nhl_puckline_no_watch` |
| `p_leg` | float | always the mid |
| `shadow_only`, `shadow_stake_usd` | bool, float | `true`, `0.0` |

A ticket row (`row_type: "ticket_rule"`) adds:

- the B2 `fails`;
- `approx_multiplier_at_asks`, `p_all_hit_at_mids`, `expected_misses_at_mids` and `kappa`;
- `protected_picks_on`;
- `prot_on_all_yes_props`.

## 9. Promotion criteria and testing ledger

**Promotion.** Nothing is promoted by this brief.

| Candidate | Forward test (graded legs from Dec 27, 2026 on; never reuse the holdout) | Promote if |
|---|---|---|
| B1 NFL distance gate as a BLOCK | Kalshi NFL NO-total legs at 85c+ that pass the live gates, split by B1 pass vs WARN | ≥ 150 legs on ≥ 12 dates. WARN legs hit below their mid with **t ≥ 3.0**, or below the B1-pass legs by a gap with t ≥ 3.0. B1-pass legs are calibrated within 1.5 pp of the mid. Blaine says yes |
| B1 MLB distance gate, plus the B8 formula removal | MLB 2027 NO-total legs (none placed yet) | the same thresholds, from the start of the 2027 MLB season; the whole season is untouched |
| B4 YES-over floor class | shadow only | a separate hypothesis, counted as a new version |
| B2 slate caps | ticket-level miss clustering, at least 20 slates | already a standing-order-compatible cap; it tightens only with Blaine's yes |
| EXT-002/003 tags | none proposed | they would need a new hypothesis |

**Multiple-testing ledger** (to be added to the desk ledger by its owner):

| ID | Hypothesis | Versions / cells | Result |
|---|---|---|---|
| CLA-386-A | Walk-forward minimum distance is calibrated for NFL and MLB total tails | 1 rule × 2 sports × 2 classes × 2 targets = 8 cells | All within 1.2 pp. NFL floors run 0.8–1.2 pp conservative |
| CLA-386-B | Fixed-distance hit does not depend on the closing band | 2 sports × 3 bands × 3 distances = 18 cells | Ceilings: yes. Floors: no (band adjustment in B4) |
| CLA-386-C | The live NFL and NBA booster envelope reaches 90% | 2 | NFL no (85.0%); NBA yes (95.6%) |
| CLA-386-D | NO side out-hits YES at equal mid at 85c+ (EXT-003) | 2 sides × 2 halves + 5 sport cells | null |
| CLA-386-E | Price-band calibration by side and half | 24 cells | null except two single-half cells |

That is 57 cells in total. None is claimed as an edge; CLA-386-A is a calibration rule.

**Untouched holdout:** all games from Dec 27, 2026 on, and the 2027 MLB season.

## 10. Impact by priority area

| Priority | Effect |
|---|---|
| Protected star floors | P1, P2 and P5 restate the proven rules: `*PROT` mandatory, 96c+, switch players at the cap. EXT-002 adds tags only |
| Right-tail breakouts | No repricing. Ladders are calibrated at the mid (R1) |
| Independent tail-total and spread boosters | **B1** makes the NFL envelope itself a 90% rule, where the live envelope alone gives 85.0% (81.3% on high totals). B8 blocks the MLB formula over-rating. B2 caps slate exposure |
| Dabble 16-leg accuracy | No new input. Exactly 16, NHL after goalies, one leg per player |
| Combo multiplier efficiency | Rank admitted legs by κ, and prefer 1c-wide quotes. Boosters supply about 4% of a 100x budget, so they are for diversification, not for reach |
| Pre-bet and post-mortem audit | Shadow rows carry rule IDs and tags. Post-mortems group misses by slate and game |

## 11. What I could not verify

- **Real-leg evidence for B1 at the boundary.** Only 7 placed NFL total legs exist (Dec 1–25), and none is MLB. B1 rests on history plus the market agreeing with it.
- **NHL, NBA and NCAAF distance rules.** There are too few lined games in the readable files: 139 NHL, 344 NBA and 309 NCAAF.
- **The prototype.** `cla386_leg_rules.py` is unexecuted (`python3` refused); its assertions use jq-verified numbers (§6.2).
- **Combo prices.** The approximate multiplier is the product of asks, not an RFQ quote.

## 12. Safety record

- No database, `-wal` or `-shm` file was opened, and `data/` was not scanned. Inputs were earlier CLA extracts and one production file read: `tail_total_boosters.py`, lines 25–75.
- No bets, RFQs or orders. No production edits, no daemon touched, no git operations. No secrets read or printed.
- Files written:
  - this report;
  - `research/claude_architect/reports/CLA-386_scripts/README.md`;
  - `research/claude_architect/reports/CLA-386_scripts/cla386_leg_rules.py`.
