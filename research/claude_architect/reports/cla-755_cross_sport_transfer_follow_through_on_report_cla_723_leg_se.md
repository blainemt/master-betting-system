# CLA-755: Cross-sport transfer of CLA-723 (leg-selection rules, follow-through on CLA-687 / CLA-655 B: pricing, devigging and execution), pass 2

**Worker 2, 2026-12-28, 09:14–09:50 PT. Research, spec and prototype only.**

- No bets were placed. No RFQs were created or accepted. No production code was edited. No daemon was touched. Nothing was committed or pushed.
- No SQLite database or `-wal`/`-shm` file was opened.
- Every number comes from inline `jq` passes over sibling extracts and the read-only placed-leg ledger, all dated Dec 26 or earlier or from finished past seasons. NFL 2026 week ≥ 16 is dropped and placed legs filter out Dec 27+ tickers (the CLA-748 sealed-ticker trap). The Dec 27+ holdout stays sealed.
- `python3` is not runnable in this runner, so the prototype `CLA-755_scripts/xsport_rungs_755.py` is **unexecuted**. The programs are verbatim in `CLA-755_scripts/README.md`.

**What this pass builds on and does not repeat.**
- CLA-723 turned CLA-687 into rules v723 and tested them on NBA and NHL tracker quotes only: the mid is the leg probability, switch player rather than move to a tighter rung, rank by κ = ln(ask)/ln(mid), Dabble caps protect exposure, re-screen at the current mid, and no new same-team cap.
- CLA-748 already moved the CLA-722 rules across sports: the tracker gate factor by sport, the six-sport dependence map (same player is the dependence unit; NFL teammates ≈ 0; opposing NFL RBs ρ −0.077), Dabble slate feasibility (the D3x cross-sport pool) and placed `*PROT` YES by sport.
- **This pass therefore tests only the four CLA-723 rules CLA-748 did not move:** (1) the tighter-rung cost and switch availability, (2) rung stacking on real waves, (3) the width tax and κ inputs for game-line legs, and (4) re-screen pass-through on game lines. It runs them in every sport where any data exists: **seven tests, C1–C7, 213 looks.**

---

## 0. Verdict

| # | Question | Test and data | Result | Rule consequence |
|---|---|---|---|---|
| 1 | Does a tighter rung cost the same in every sport? | **C1, C2, C4, C5b.** Rung ladders: NCAAB lines (tracker mids, 1,025 spread NO stems), NFL receptions and yards (24.7k walk-forward model player-games), MLB K 3+ to 10+ (15.4k walk-forward rows), six-sport game totals (11.2k test games) | **No. The cost per step runs from 0.6 to 21 pp.** NBA/NHL props 15–17 (CLA-723); NFL yards 7–21; NFL receptions 9; MLB K 4.7 (NO) and 8.8 (YES); NCAAB lines 3–7; game-total boosters 0.6–2.9. Tighter rungs are calibrated wherever they can be tested. | **V_TIGHTER_RUNG stays universal**, but its reason differs by sport. For props in NBA, NHL and NFL it is a probability rule: the next rung almost never clears the floor. For MLB K ceilings, 81% of next rungs still clear 90c, so there it is an **exposure** rule: rungs of one player-stat are nested outcomes. |
| 2 | Is a switch always available? | Supply of other safest rungs at ≥ 90c per slate | NBA/NHL 82 per cell (CLA-723). NFL weekly slate: 136 NO / 30 YES (minimum 9 / 2), but only about **10 NO / 2.4 YES per game**. YES at 96–98c, the `*PROT` band: **10.5 per week, 1.4 per game**. MLB: 20.7 NO / 6 YES per date (minimum 1). | **NFL single-game dates cannot always switch inside the sport.** Order of fallback: next κ leg in the same sport, then the CLA-748 D3x cross-sport pool, then INFEASIBLE. Never a tighter rung. |
| 3 | Did real waves stack rungs of one player across tickets? | **C3:** 3,226 placed stems (unique legs with a numeric threshold), Dec 1–26 | Stems with ≥ 2 rungs across same-date tickets: **NFL 23 of 56 (41%)**, NBA 74 of 1,932 (3.8%), NCAAB 20 of 533 (3.8%), NHL 14 of 705 (2.0%). The tighter placed rungs hit at their ask (+1.8 pp, SE 3.3, n 180), but their asks ran 10–13 pp below the safest rung in NBA and NHL. | **New rule R755-2: the exposure unit is the stem across the whole wave**, not the ticket. CLA-723's `f_stack = 0` held inside each ticket but not across a wave. Thin NFL supply is where it breaks. |
| 4 | Is the width tax the same for game lines? | **C6:** tight tracker books at 85c+ by class | Mean width / log tax per leg: NCAAB moneyline 1.1c / 0.0060, NBA props 1.73c / 0.0096, NHL props 1.75c / 0.0097, NCAAB spreads 2.02c / 0.0109, **NCAAB totals 2.74c / 0.0151**. | Total-line boosters pay about **1.6× a prop's spread tax**, and κ already prices that. Report the class tax per ticket; add no veto. |
| 5 | Does re-screen pass-through hold on game lines? | **C6:** first vs last tight mid, moves of ≥ 2c | Fallers: NCAAB spreads hit 88.0 against a first mid of 92.9 and a last mid of 90.4; totals 85.4 against 91.0 and 88.3. The last mid has the lower Brier in every falling cell. NCAAB fallers land 2–3 pp **below** even the last mid (pooled z ≈ −1.35). | **RESCREEN on the current mid stays, in every class.** No offset. The NCAAB shortfall after moves is one more reason the NCAAB exclusion stays. |
| 6 | Are NCAAB line mids calibrated? | C6 split-half, 85c+ | Spread H1 +0.3 / H2 −1.0; total −0.1 / 0.0; moneyline +0.4 / +0.1 (SE 0.8–4.0) | At the tight mid, NCAAB lines are close to calibrated. The **exclusion still holds**: the fill-ask gap (CLA-723 N4 −3.0 pp; CLA-587 total NO asks 8 pp rich vs book) and the fallers above. No change. |
| 7 | Can NFL and MLB YES floors anchor tickets? | **C7:** YES rungs at 96–98c | NFL: 1,073 legs (98% receptions 2+), hit **96.4** vs model 97.2. MLB K: 477 legs, hit **94.3** vs 96.4 (z ≈ −2.0), 1.9 per date. | NFL `*PROT` YES floors at 96c+ are a real but **scarce** anchor (about 1 per game). MLB has no `*PROT` series (CLA-542), so MLB YES props stay barred, and the model says short starts make 3+ K floors over-claim anyway. |

**Bottom line.** Nothing in this pass changes a leg probability: the tight mid stays p_leg in every sport that has quotes. The cross-sport lesson is about **supply and exposure, not accuracy**:
1. The switch-player rule transfers to all six sports. What it costs to break it varies 30-fold by sport. For player props it is a probability rule; for MLB K ceilings and game-line ladders it is an exposure rule.
2. NFL is where the rule breaks in practice: 41% of placed NFL stems carried more than one rung across tickets. The fix is a wave-wide stem cap with a cross-sport fallback.
3. Game-line legs pay a larger spread tax, so they enter through κ, not by default.

Across 213 looks, 0 promotions. This topic now has **623 looks and 0 promotions** (CLA-655 82, CLA-687 192, CLA-723 136, CLA-755 213).

---

## 1. Scope, data and leakage control

**Sports.** Only the six core sports appear: NBA, NFL, NHL, NCAAB, NCAAF and MLB. No soccer, tennis or UFC appears in any input.

| Extract | Rows used | Window | Sports | Price type | Used in |
|---|---|---|---|---|---|
| `CLA-687_scripts/lp687.jsonl` | 13,386 NCAAB line quotes; 17,198 NBA/NHL prop quotes | Dec 3–26 (NCAAB to Dec 23) | NCAAB, NBA, NHL | Kalshi tight mid (first, last) | C1, C6 |
| `CLA-081_scripts/preds.jsonl` | 24,746 NFL player-games × 3 markets | 2022 to 2026 wk 15 | NFL | Walk-forward model rung probability `p2` (no market quotes exist for NFL props in the tracker) | C2, C7 |
| `research/loss_autopsy/legs_all.jsonl` | 3,226 placed stems from unique legs with a numeric threshold | Dec 1–26 | NBA, NHL, NCAAB, NFL | Fill ask | C3 |
| `CLA-748_scripts/mlb_resid.jsonl` | 11,657 starts; tested 2024 and 2025 | 2023–25 | MLB | Empirical walk-forward P(K ≥ k │ as-of mean bucket) | C4, C7 |
| `CLA-550_scripts/a3_games_unified.jsonl` | 18,178 games; second half of each sport's dates tested | NFL 2010–26, MLB 2023–25, NHL 2023–26, NBA/NCAAB/NCAAF 2026-27 | all 6 | Close total + residual CDF from the first half | C5, C5b |

**Timing.**
- Tracker rules use the last tight pregame quote, and the first quote serves as the screen.
- The NFL model is walk-forward by construction (CLA-081).
- The MLB table trains on earlier seasons only.
- The total-ladder residual CDF trains on the first half of each sport's dates and tests on the second.

**Standard errors.** Clustered by game; by date in C5. Placed legs are de-duplicated to unique legs, and a `copies` count is kept alongside.

**Kalshi strike steps** were read from the placed-contract tickers (`CLA-057_scripts/dataset_a_dedup.jsonl`). Totals: NBA 2, NCAAB about 4, NFL 3, NHL 1, MLB 1 (assumed; no MLB total tickers on disk). NCAAF is assumed at 3. Spreads: NBA 2, NHL 1, NFL and NCAAF irregular (3–7).

**Data gaps.**
- NCAAF has **no player-prop markets** in any Kalshi file on disk: the series list is game lines and team totals only. So the NCAAF analog is game lines only.
- NFL and MLB have no Kalshi quote tape, so their ladders use model or empirical probabilities, labelled as such.
- NHL has no close total line in the game table, so C5 uses a constant line of 6 there, labelled crude.

---

## 2. New measurements

### C1. NCAAB game-line ladders (tracker mids)

Tight books (bid > 0, width ≤ 5c, ask < 98c), last mid. A stem is (date, series, event, team, side), and rung 1 is the highest mid.

| Market / side | Band | Safest: n, hit, mid, gap (SE) | Tighter: n, hit, mid, gap (SE) |
|---|---|---|---|
| Spread NO | 85–90 | 25, 84.0, 88.2, −4.2 (7.2) | 621, 86.0, 87.1, −1.2 (1.4) |
| Spread NO | 90–95 | 662, 91.7, 93.1, −1.5 (1.0) | 358, 91.3, 91.6, −0.3 (1.6) |
| Spread NO | 95–98 | 472, 96.6, 95.6, +1.0 (0.8) | 40, 97.5, 95.5, +2.0 (2.5) |
| Spread YES | 90–95 | 99, 93.9, 92.8, +1.1 (2.4) | 47, 95.7, 91.7, +4.1 (3.0) |
| Total NO | 85–90 | 123, 87.0, 88.7, −1.7 (3.0) | 676, 88.9, 87.4, +1.5 (1.6) |
| Total NO | 90–95 | 422, 93.4, 92.3, +1.0 (1.2) | 399, 92.2, 91.5, +0.8 (1.8) |
| Total YES | 85–90 | 29, 86.2, 87.9, −1.7 (6.4) | 596, 84.9, 87.2, −2.3 (1.7) |
| Total YES | 90–95 | 506, 91.5, 92.4, −0.9 (1.2) | 485, 91.5, 91.6, −0.1 (1.6) |

The cost of one rung, for stems whose safest rung is ≥ 90c:

| Market / side | Stems | Safest mid | Next mid | Step (pp) | Next ≥ 90c |
|---|---|---|---|---|---|
| Spread NO | 1,025 | 94.2 | 88.2 | 6.0 | 34% |
| Spread YES | 133 | 94.1 | 87.3 | 6.8 | 36% |
| Total NO | 497 | 93.0 | 90.1 | 2.9 | 61% |
| Total YES | 629 | 93.0 | 89.6 | 3.4 | 57% |

Switch availability: other games' safest line rungs at ≥ 90c number 64.4 per (date, side) cell, with a minimum of 2.

Readings:
- **Tighter line rungs are calibrated.** The one large cell, spread YES 85–90 tighter at +9.3 (59 legs), is in an excluded sport and has a thin, extreme-band SE.
- **The cost of a line rung is a third to a fifth of a prop rung's** (3–7 pp against 15–17). Dense strike grids against a wide margin or total distribution make steps cheap.
- NCAAB stays research-only. This cell is the only quoted game-line ladder on disk, so it is the template for NBA, NFL and NHL line ladders once those are captured (§5).

### C2. NFL rung ladders (walk-forward model, Kalshi-like strikes)

Strikes: receptions 2, 3, 4, 5, 6, 8, 10; receiving and rushing yards 25, 50, 75, 100, 125. The safest rung is the highest model probability below 98c. H1 is 2022–24 and H2 is 2025–26.

| Market / side / rung | n | Games | Hit | Model p | Gap (SE) | H1 / H2 gap |
|---|---|---|---|---|---|---|
| Receptions NO safest | 9,501 | 1,363 | 94.7 | 94.9 | −0.2 (0.2) | −0.6 / +0.5 |
| Receptions NO tighter | 6,277 | 1,352 | 88.3 | 89.0 | −0.7 (0.4) | −1.8 / +1.1 |
| Receptions YES safest | 4,659 | 1,354 | 90.7 | 90.7 | 0.0 (0.4) | 0.0 / 0.0 |
| Receptions YES tighter | 1,314 | 771 | 90.9 | 90.8 | +0.2 (0.9) | +0.5 / −0.4 |
| Rec. yards NO safest | 9,451 | 1,363 | 94.5 | 94.8 | −0.3 (0.2) | −0.5 / 0.0 |
| Rec. yards NO tighter | 5,231 | 1,342 | 89.1 | 89.0 | +0.2 (0.4) | −0.3 / +0.7 |
| Rec. yards YES safest | 1,156 | 810 | 89.7 | 89.8 | −0.1 (0.9) | −0.3 / +0.1 |
| Rush yards NO safest | 4,947 | 1,363 | 95.6 | 95.3 | +0.3 (0.3) | +0.9 / −0.9 |
| Rush yards NO tighter | 4,506 | 1,319 | 90.7 | 90.1 | +0.6 (0.5) | +1.5 / −1.1 |
| Rush yards YES safest | 1,457 | 1,076 | 91.1 | 90.9 | +0.2 (0.7) | −0.5 / +1.5 |

The cost of one rung, for stems whose safest rung is ≥ 90c:

| Market / side | Stems | Safest | Next | Step | Next ≥ 90c | Next ≥ 85c |
|---|---|---|---|---|---|---|
| Receptions NO | 9,151 | 95.2 | 85.7 | 9.5 | 24.8% | 65.1% |
| Receptions YES | 2,238 | 93.9 | 85.3 | 8.6 | 43.6% | 47.1% |
| Rec. yards NO | 8,998 | 95.2 | 85.8 | 9.4 | 21.0% | 58.0% |
| Rec. yards YES | 557 | 92.0 | 73.6 | **18.4** | 0% | 0% |
| Rush yards NO | 4,697 | 95.6 | 88.5 | 7.1 | 42.7% | 78.0% |
| Rush yards YES | 825 | 93.2 | 72.1 | **21.1** | 0% | 1.5% |

Switch availability per weekly slate (players with a safest rung ≥ 90c): NO 136.5 (minimum 9) over 13.2 games; YES 29.7 (minimum 2) over 12.2 games.

Readings:
- **The model is calibrated at both rungs, and the tighter rung is never better.** This is model calibration, not a market test: there are no NFL prop quotes on disk.
- **YES yards floors behave like NBA/NHL props.** The next rung is 18–21 pp lower and never clears 90c. **NO ceilings and receptions are cheaper** (7–10 pp), and 21–43% of next rungs still clear 90c.
- **Per game, supply is thin:** about 10 NO and 2.4 YES safest rungs at ≥ 90c. A full Sunday slate always has switches. A Thursday, Saturday or Christmas single-game date often does not, so it needs the cross-sport fallback (CLA-748 D3x). That is the C3 failure below.

### C3. Placed waves: rungs of one player stacked across tickets

Unique placed legs, Dec 1–26. A stem is (date, sport, player, stat, side). "Multi" means at least 2 different rungs of the stem appeared on that date's tickets.

| Sport | Stems | Multi-rung stems | Share | Legs in multi stems | Ticket-leg copies |
|---|---|---|---|---|---|
| NFL | 56 | **23** | **41%** | 64 | 128 |
| NBA | 1,932 | 74 | 3.8% | 155 | 340 |
| NCAAB | 533 | 20 | 3.8% | 56 | 122 |
| NHL | 705 | 14 | 2.0% | 36 | 79 |

Calibration of the safest and tighter rungs inside multi-rung stems, at the fill ask:

| Sport / side | Safest: n, hit, ask | Tighter: n, hit, ask | Ask drop |
|---|---|---|---|
| NBA NO | 38, 97.4, 88.8 | 39, 76.9, 76.0 | 12.8 |
| NBA YES | 36, 88.9, 88.3 | 42, 83.3, 78.0 | 10.3 |
| NHL NO | 11, 100, 87.1 | 15, 80.0, 76.7 | 10.4 |
| NFL NO | 16, 93.8, 90.3 | 28, 89.3, 87.3 | 3.0 |
| NFL YES | 7, 100, 83.7 | 13, 100, 81.9 | 1.8 |
| All tighter | | 180, 83.3, 81.6 (+1.8, SE 3.3) | |

Readings:
- **Tighter rungs hit at their ask, which is lower.** That replicates CLA-723 N2 on real fills. Where waves stacked rungs in NBA and NHL, every stacked leg cost 10–13 pp of probability.
- **NFL multi-rung stems all come from one game.** On a single-game NFL date the builder ran out of distinct players and reused players at other rungs across tickets. Nested rungs share outcomes: if a player's 4+ receptions NO misses, his 5+ NO is at risk on the same play. So the wave's tickets died together.
- CLA-723 found `f_stack = 0` **within** tickets. The gap is **across** the wave. Rule R755-2 (§3) closes it.
- The "safest" cells (NBA NO +8.6, NHL NO +12.9) are small, all-hit selections. They carry no information beyond luck.

### C4. MLB strikeout ladders (empirical walk-forward)

P(K ≥ k │ as-of mean bucket, rounded to 0.5) is fitted on prior seasons only, with buckets of ≥ 40 starts. It is tested on 2024 and 2025; 15,392 side-rows.

| Side / rung | n | Hit | p | Gap (SE) | 2024 / 2025 |
|---|---|---|---|---|---|
| NO safest | 7,696 | 95.0 | 94.9 | +0.1 (0.2) | +0.1 / +0.1 |
| NO tighter | 10,082 | 90.2 | 90.3 | −0.2 (0.4) | −1.0 / +0.6 |
| YES safest | 3,602 | 90.1 | 91.3 | **−1.2 (0.5)** | −1.1 / −1.2 |
| YES tighter | 1,152 | 86.9 | 87.3 | −0.4 (1.0) | −0.3 / −0.5 |

| Side | Stems with safest ≥ 90c | Safest | Next | Step | Next ≥ 90c | Mean safest k |
|---|---|---|---|---|---|---|
| NO | 7,031 | 95.5 | 90.8 | 4.7 | **80.6%** | 9.6 |
| YES | 1,973 | 93.7 | 84.9 | 8.8 | 9.2% | 3.0 |

Supply per date at ≥ 90c: NO 20.7 starters (minimum 1); YES 6.0 (minimum 1).

Readings:
- **MLB K ceilings are the one prop class where a tighter rung usually still clears 90c.** So the standing order is purely an exposure rule there: the 9+ and 8+ NO of one pitcher are nested.
- **YES 3+ K floors over-claim by 1.1–1.2 pp in both test years.** That fits the short-start mechanism (CLA-532 leash, CLA-539 hooks). It is moot for live tickets because MLB has no `*PROT` series (CLA-542), so YES props are barred.
- MLB is out of season. These are base-rate templates for 2027, not a tested market rule.

### C5 / C5b. Six-sport game-total strike ladders (booster rungs)

The residual CDF of (final − close total) is trained on the first half of each sport's dates. Rungs sit on each sport's Kalshi strike grid. C5b caps p at 0.97 (BOOSTER_ADMIT); use C5b.

| Sport | Side | Safest: hit / p (gap, SE) | Tighter: hit / p (gap, SE) | Step (pp) | Next ≥ 90c |
|---|---|---|---|---|---|
| NFL (2,206 games) | NO Over | 96.3 / 96.7 (−0.4, 0.4) | 94.7 / 95.1 (−0.5, 0.4) | 1.6 | 100% |
| NFL | YES Over (floor) | 97.0 / 95.9 (+1.0, 0.4) | 94.3 / 93.2 (+1.1, 0.5) | 2.7 | 100% |
| MLB (3,190) | NO Over | 96.3 / 96.5 (−0.2, 0.4) | 94.6 / 95.1 (−0.5, 0.4) | 1.4 | 100% |
| MLB | YES Over | 96.9 / 94.9 (**+2.0, 0.3**) | 92.8 / 90.3 (+2.5, 0.5) | 4.6 | 44% |
| NHL (2,277; constant line) | NO Over | 94.7 / 95.6 (−0.9, 0.5) | 92.5 / 92.7 (−0.2, 0.5) | 2.9 | 100% |
| NCAAB (1,121) | NO Over | 96.0 / 96.6 (−0.6, 0.7) | 95.0 / 95.0 (0.0, 0.7) | 1.6 | 100% |
| NCAAB | YES Over | 96.5 / 96.7 (−0.2, 0.4) | 93.8 / 93.8 (0.0, 0.6) | 2.9 | 100% |
| NBA (174) | NO Over | 97.1 / 95.9 (+1.2, 1.1) | 96.0 / 95.3 (+0.7, 1.2) | 0.6 | 100% |
| NCAAF (160) | NO Over | 99.4 / 96.7 (+2.7, 1.3) | 96.3 / 96.0 (+0.2, 2.0) | 0.7 | 100% |

Readings:
- **Booster rungs are cheap.** A step costs 0.6–2.9 pp on the NO Over side in every sport, and the next rung stays in the 90c+ band. A booster's rung is therefore a **κ choice** (more multiplier per leg at a small probability cost), not a stacking question, provided **one rung per game per wave** (R755-3).
- **The YES Over floor runs above an old-era residual CDF** in MLB (+2.0, SE 0.3) and NFL (+1.0, SE 0.4). Training on 2010–18 NFL and 2023–24 MLB understates the left tail's thinness in later data. This is base-rate drift, the same direction as CLA-587's "Under NO above normal in MLB (+3.2 to +4.6)". It is a **model** finding against a stale CDF, not a Kalshi price test, so it is logged and not promoted. The live booster p_leg stays the mid.
- NBA (174 test games) and NCAAF (160) are thin, and the NHL row uses a constant line, so treat their steps as indicative.

### C6. Width tax and re-screen by class (tracker, 85c+ tight books)

| Class | n | Width ≤ 1c | Mean width | Mean tax (log/leg) |
|---|---|---|---|---|
| NCAAB moneyline | 109 | 94.5% | 1.10c | 0.0060 |
| NBA props | 6,476 | 51.6% | 1.73c | 0.0096 |
| NHL props | 1,096 | 47.1% | 1.75c | 0.0097 |
| NCAAB spread | 2,486 | 32.7% | 2.02c | 0.0109 |
| NCAAB total | 3,470 | 13.6% | 2.74c | **0.0151** |

Re-screen, for legs first quoted at ≥ 85c with ≥ 2 quotes:

| Class / move | n | First mid | Last mid | Hit | Hit − first | Hit − last (SE) | Brier first / last |
|---|---|---|---|---|---|---|---|
| NBA props fell ≥ 2c | 336 | 91.5 | 88.8 | 89.0 | −2.5 | +0.2 (1.7) | 0.09829 / 0.09715 |
| NHL props fell | 79 | 91.7 | 89.3 | 87.3 | −4.4 | −2.0 (3.9) | 0.11266 / 0.11103 |
| NCAAB spread fell | 142 | 92.9 | 90.4 | 88.0 | −4.8 | −2.3 (2.8) | 0.10544 / 0.10367 |
| NCAAB total fell | 288 | 91.0 | 88.3 | 85.4 | −5.6 | −2.9 (2.8) | 0.12725 / 0.12485 |
| NBA props rose ≥ 2c | 531 | 88.5 | 91.2 | 90.2 | +1.7 | −0.9 (1.3) | 0.08815 / 0.08834 |
| NCAAB spread rose | 239 | 88.7 | 91.5 | 92.5 | +3.7 | +1.0 (1.8) | 0.07045 / 0.06879 |
| NCAAB total rose | 217 | 89.0 | 91.6 | 89.4 | +0.4 | −2.2 (2.5) | 0.09441 / 0.09453 |
| Flat (all classes) | 9,457 | | | | | −0.1 to +0.8 | equal |

Readings:
- **Fallers track the new mid in every class.** The last mid has the lower Brier in every falling cell, so RESCREEN transfers to game lines.
- **NCAAB line fallers sit 2–3 pp below even the new mid** (pooled about −2.7, SE 2.0). That is an under-reaction in an excluded sport and is consistent with CLA-645's steamed-against legs.
- **Risers are mixed.** NBA props and NCAAB totals land between the two mids, and spreads land at or above the last. No offset in either direction survives (the largest is |z| 1.2 apart from the degenerate 15-leg moneyline cell). The rule stays: use the current mid with no offset.
- **Total lines are the widest books.** A ticket carrying five total boosters pays about 0.075 log of spread tax, against 0.048 for five props. κ handles this; report it per ticket.

### C7. YES floors in the `*PROT` band (96–98c)

| Sport | Legs | Hit | p | Supply |
|---|---|---|---|---|
| NFL (model) | 1,073 (receptions 1,053, rushing 20) | 96.4 | 97.2 | 10.5 per week (min 1, max 21); 1.38 per game where any |
| MLB K (empirical) | 477 | 94.3 | 96.4 (z ≈ −2.0) | 1.9 per date (min 1, max 6) |

- **NFL `*PROT` YES floors at 96c+ come almost only from receptions 2+.** They are anchors, about one per game, never fillers. Placed NFL `*PROT` YES under 96c ran −16.9 pp (CLA-748), so the 96c floor binds hard in NFL.
- **MLB:** these legs are barred (no `*PROT` series), and the model shows why a 96c "lock" on 3+ K is not one.

---

## 3. Rules v755: cross-sport additions to v723

All thresholds are in integer half-cents. p_leg is the tight mid. The v723 veto table (CLA-723 §4.1) applies unchanged in every sport. The additions:

| Code | Rule | Sports | Evidence |
|---|---|---|---|
| **R755-1 V_TIGHTER_RUNG (universal)** | A (date, sport, player, stat, side) stem may supply only its safest admitted rung. The rationale tag is recorded: `prob` when the measured step is ≥ 7 pp (NBA, NHL, NFL props; MLB YES), `exposure` when it is < 7 pp (MLB K NO, game lines) | all 6 | C1, C2, C4, CLA-723 N2 |
| **R755-2 STEM_WAVE_UNIT** | The stem (all rungs together) is the exposure unit **across the wave**. A stem may appear on ≤ 50% of a wave's tickets, and always at the same rung. A different rung of a used stem counts as the same stem. | all 6 | C3: NFL 41% of stems stacked across tickets |
| **R755-3 BOOSTER_GAME_UNIT** | A game-total or spread ladder is one stem per game. At most one rung per game per ticket, and the same rung across the wave. Inside BOOSTER_ADMIT (mid 0.90–0.97), the rung is chosen by κ, since a step costs only 0.6–2.9 pp. | NBA, NFL, NHL, NCAAF, MLB (NCAAB excluded) | C5b, C1 |
| **R755-4 SWITCH_ORDER** | When a stem is capped: (a) take the next κ leg in the same sport; (b) else take from the CLA-748 D3x cross-sport pool for the same date; (c) else mark the ticket INFEASIBLE. Never use a tighter rung, never pad. | all 6; binds on NFL single-game dates and MLB YES | C2 supply per game, C3, CLA-748 X7 |
| **R755-5 YES_PROP_SERIES** | YES player props are admissible only in sports with a `*PROT` series (NBA, NFL today; check the suffix, not a substring) and at an ask of ≥ 96c. NHL, MLB and NCAAF YES props are barred until a `*PROT` series exists. | all 6 | Standing order, CLA-542, C7 |
| **R755-6 CLASS_TAX_REPORT** | Report Σ ln(ask/mid) per ticket by class, using the C6 constants as a fallback when the width is missing (props 0.0096, ML 0.0060, spread 0.0109, total 0.0151). Flag R < 0.70. | all 6 | C6, CLA-723 N5 |
| RESCREEN | Unchanged from v723 (current mid, ≥ 4 half-cent move, no offset), now validated on game lines | all 6 | C6 |

### 3.1 Pseudocode (wave builder, v755)

```
admitted = [l for l in pool if no v723 veto and not R755-5]
best = {stem(l): max-mid leg}                        # R755-1, wave-wide
cands = sort(best.values(), key=(-kappa, width, -mid))
uses = {}
for t in wave_tickets:
    legs, games, M = [], {}, 1
    for l in cands:
        if uses[stem(l)] >= max(1, floor(0.5 * n_tickets)): continue   # R755-2
        if games[l.game] >= 3: continue
        if l.cls == booster and games[l.game] >= 1: continue           # R755-3
        legs.append(l); games[l.game] += 1; M /= l.ask
        if M >= target: break
    if M < target: legs += next from D3x cross-sport pool (same rules)  # R755-4
    if M < target: emit INFEASIBLE (never pad, never tighter rung)
    else: uses[stem] += 1 for each leg; emit ticket with R, tax_by_class
```

The prototype is `CLA-755_scripts/xsport_rungs_755.py` (unexecuted; it has 4 unit tests for the tighter-rung veto, the MLB YES bar, `*PROT` under 96c and the wave stem cap).

### 3.2 Shadow-output schema `cla755.xsport_rungs.v1`

Leg rows extend `cla723.leg_rules.v1` with:

| Field | Type | Meaning |
|---|---|---|
| `stem` | str | `date│sport│player-or-game│stat│side` |
| `rung_rank`, `rungs_quoted` | int, int | 1 = safest |
| `rung_step_pp` | float | mid(rank 1) − mid(rank 2) when quoted; else the sport-class constant from §2 |
| `tighter_reason` | str | `prob` or `exposure` (R755-1) |
| `stem_wave_uses`, `stem_wave_cap` | int, int | R755-2 |
| `switch_source` | str | `same_sport`, `d3x_cross_sport`, `none` |
| `class_tax` | float | ln(ask/mid) |

Ticket rows add `tax_by_class` {cls: Σ}, `cross_sport` (bool), `infeasible_reason`, and `stem_overlap_max` (the largest share of the wave's tickets carrying one stem).

The post-mortem joins `leg` + `decided_at` to `data/real_bets/*.json` and `data/real_kalshi_combos.jsonl` (read-only). It reports, by sport, the stacked-stem share and the misses per ticket from stacked stems versus clean ones.

---

## 4. Transfer by sport: analog, data, expected effect, test plan

| Sport | CLA-723 analog | Data available now | Expected effect on leg hit probability | Test plan (forward, paper) |
|---|---|---|---|---|
| **NBA** | Props tested directly (CLA-723). Totals and spreads are boosters. | Tracker props; placed legs; 344-game total table | Tighter prop rung −15 to −17 pp; booster step 0.6 pp. Stacking is 3.8% of stems, at −10 to −13 pp per stacked leg. | Capture KXNBATOTAL/KXNBASPREAD ladders in the tracker (bid/ask per strike). Confirm the step and width on ≥ 300 legs over ≥ 10 dates. Log R755-2 on every wave. |
| **NFL** | Receptions and yards ladders; `*PROT` YES 96c+; total and spread boosters | Walk-forward model ladders (24.7k player-games); 56 placed stems; 4,403-game total table | Tighter step 7–10 pp (NO and receptions), 18–21 pp (YES yards). **Wave stacking 41% of stems**, so R755-2 removes the main NFL failure. `*PROT` YES supply about 1 per game. | Add NFL prop quotes to the tracker (CLA-748 P748-1: ≥ 200 legs / ≥ 30 games). Re-run C2 against the mid. Shadow R755-2/4 on the remaining regular-season and playoff slates, which are single-game-heavy. |
| **NHL** | Points NO ceilings (tested); total NO 9.5 booster | Tracker props; 2,277 test games (no close line) | Prop step about 15 pp; total NO step 2.9 pp; stacking 2.0% | Capture KXNHLTOTAL ladders with the close; re-run C5 with a real line (CLA-585 Poisson fit as the base). Keep CLA-385's one NHL NO points leg per team. |
| **NCAAB** | Line ladders (tested directly in C1); excluded live | Tracker lines 13.4k; placed 533 stems | Line step 3–7 pp; mids near calibrated; fallers −2 to −3 vs the new mid; placed −3.0 vs the ask | Research only. Keep the exclusion. Monitor the fallers shadow (S755-2) until ≥ 1,000 moved legs. |
| **NCAAF** | Game lines and team totals only (no Kalshi player props on disk) | 311 games (2026) in the total table; 347 placed-contract rows, 53 with an ask | Booster step 0.7–2.0 pp; YES props barred (R755-5) | Capture KXNCAAFTOTAL/SPREAD ladders on bowl slates; re-run C5b on the mid. Bowl dates are single-game-heavy, so R755-4 binds. |
| **MLB** | K ladders (out of season); totals boosters | 11.7k starts 2023–25; 6,352 games | K NO step 4.7 pp (81% of next rungs clear 90c, so an exposure rule); YES 3+ K over-claims 1.2 pp (barred anyway); total YES floor drift +2.0 vs an old CDF | In 2027: capture Kalshi K ladders and totals; test C4/C5b against the mid with rolling 1-season CDFs; SPRT on the total YES floor (H1 = mid + 2 pp). |

**Objective-by-objective impact.**
- **Protected star floors:** `*PROT` YES at 96c+ exists in NBA and NFL only. NFL supply is about 1 per game, mostly receptions 2+. Treat them as anchors (R755-5).
- **Right-tail breakouts:** a tighter YES rung costs 18–21 pp in NFL yards and 15–17 in NBA. A breakout enters only as a player's safest rung, never as a second rung on an exposed player.
- **Independent tail-total / spread boosters:** steps are cheap (0.6–2.9 pp), so choose the rung by κ inside 0.90–0.97, with one rung per game per wave (R755-3). Total lines pay 1.6× a prop's spread tax.
- **Dabble 16-leg accuracy:** no new accuracy effect. R755-2 applies to Dabble as one player per slip (already in v723). On NFL single-game dates, D3x or `NO_SLIP` (CLA-748). Exactly 16 legs, never padded. Blaine places Dabble slips himself.
- **Combo multiplier efficiency:** κ ordering transfers structurally, since it depends only on width and price. The class tax table lets the builder price game-line legs correctly.
- **Pre-bet and post-mortem audit:** the stem-wave overlap and stacked-stem miss attribution go into the shadow schema. In C3, stacked NFL stems alone carried 128 ticket-leg copies.

---

## 5. Shadow leads

| Lead | Status |
|---|---|
| S755-1: MLB/NFL total YES-floor drift (+2.0 / +1.0 vs a first-half residual CDF) | **New shadow, model-level only.** It replicates CLA-587's direction. The forward test is against the Kalshi mid in 2027 (MLB) and on NFL slates: SPRT with H1 = mid + 2 pp, about 500 legs. |
| S755-2: NCAAB line fallers below the new mid (−2.3 / −2.9, pooled z ≈ −1.35) | **New shadow; excluded sport.** Act only if z ≤ −3.0 over ≥ 1,000 moved legs, and then only as further support for the exclusion. |
| S755-3: MLB YES 3+ K floor over-claim (−1.2 in both test years; −2.1 at 96–98c) | Record only (barred class). It feeds the CLA-532/539 short-start family. |
| S723-1, S723-2 | Carried unchanged (CLA-723 §7). |

---

## 6. Promotion criteria

No item changes a leg probability. All need Blaine's yes before any live wiring.

| Item | Type | Forward bar |
|---|---|---|
| R755-1 rationale tags | Audit | 5 slates: every rejected tighter rung carries a tag, and the measured step matches the §2 table within ±3 pp in each sport with quotes |
| R755-2 stem wave unit | Exposure | 10 waves: 0 stems at more than one rung across a wave, and the stem overlap ≤ 50%. Report P(at least one ticket wins) at the mid against the v723 builder. |
| R755-3 booster game unit | Construction | 10 slates: 0 games with two booster rungs on one wave; booster κ choice reported |
| R755-4 switch order | Construction | NFL/NCAAF single-game dates: share filled from D3x, share INFEASIBLE; never a tighter rung |
| R755-5 YES series bar | Process | 0 admitted YES props outside `*PROT` series |
| S755-1/2/3 | Shadow | t or z ≥ 3.0 after Holm, forward-only, untouched holdout |

General rules: count every version in the ledger; use Holm across families; paper-test on single contracts first; keep the Dec 27+ holdout sealed; stakes in dollars when Blaine asks.

---

## 7. Multiple-testing ledger (`CLA-755_scripts/multiple_testing_ledger.jsonl`)

| Family | Looks | Largest \|z\| | Note | Promoted |
|---|---|---|---|---|
| C1 NCAAB line ladder | 29 | 3.4 (spread YES 85–90 tighter, 59 legs, excluded sport) | Tighter rungs calibrated | No |
| C2 NFL model ladder | 41 | about 1.75 | Model, not market | No |
| C3 placed stacking | 26 | 2.8 (all-hit selection) | Exposure finding | No |
| C4 MLB K ladder | 16 | 2.4 | Barred class | No |
| C5 / C5b total ladders | 36 + 34 | 6.7 (MLB YES vs old CDF) | Model drift, not a price test | No |
| C6 width / re-screen | 27 | 3.7 (15-leg all-hit cell) | Pass-through holds | No |
| C7 YES 96c supply | 4 | 2.0 | Supply | No |
| **Total** | **213** | Holm 5% bar about \|z\| 3.7 | The cells above the bar are model-vs-outcome drift or degenerate all-hit cells, not market leg candidates | **0** |

---

## 8. Red team (Maya) and limitations

1. **NFL and MLB ladders are model probabilities, not Kalshi mids.** The rung cost is a property of the outcome distribution and the strike grid, so it transfers to the market. The calibration rows do not. They show only that a tighter rung is not systematically better under a calibrated model.
2. **The C3 NFL stacking rests on one game.** All 23 multi-rung NFL stems come from one date's single game. That is exactly the predicted thin-supply case, but it is n = 1 game. The rule is a process control, justified by nesting (same-player binary ρ 0.62, CLA-748), not by this sample.
3. **The C5 total ladders use a first-half/second-half split** that spans eras (NFL 2010–18 to 2018–26). The YES-floor drift is partly that era gap; rolling CDFs are the fix. The NHL row uses a constant line of 6.
4. **The strike grids are inferred from placed tickers** (NBA 2, NCAAB about 4, NFL 3, NHL 1). The MLB and NCAAF steps are assumed.
5. **The tracker has no NBA, NHL or NFL game-line ladders**, so the line width tax comes from NCAAB only. NBA and NFL total books may be tighter. The C6 constants are a fallback, not a measurement for those sports.
6. **Placed legs use the fill ask**, and the safest/tighter labels come from the rungs that were placed, not all rungs quoted.
7. **The Python port is unexecuted.**
8. **Other agents may edit the reference extracts.** All inputs here are frozen sibling files plus the placed-leg ledger, which was read once.

---

## 9. Files

- Report: this file.
- `research/claude_architect/reports/CLA-755_scripts/`:
  - `c1_ncaab_line_ladder.json`
  - `c2_nfl_rung_ladder.json`
  - `c3_placed_rung_stacking.json` (the corrected run; the first run had a `length`-inside-`to_entries` bug that set every rung count to 2)
  - `c4_mlb_k_ladder.json`
  - `c5_total_strike_ladder.json`, `c5b_total_strike_ladder_97cap.json` (**use C5b**)
  - `c6_width_rescreen_by_class.json`
  - `c7_nfl_yes96_supply.json`, `c7_mlb_yes96_supply.json`
  - `multiple_testing_ledger.jsonl`: 213 looks, 0 promoted
  - `xsport_rungs_755.py`: rules v755 and schema `cla755.xsport_rungs.v1`, with unittest. Unexecuted.
  - `README.md`: verbatim programs, strike sets and golden values.

The research-only hold (Dec 27, 12:36 PM PT) applies: nothing here changes live pools, tickets, Dabble slips or models without Blaine's explicit yes.
