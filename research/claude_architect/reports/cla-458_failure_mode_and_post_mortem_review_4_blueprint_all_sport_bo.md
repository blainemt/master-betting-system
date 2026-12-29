# CLA-458 — Failure-mode and post-mortem review 4: all-sport booster engine blueprint

**Worker:** Claude Architect, worker 7 · **Written:** Dec 27, 2026, about 11:10 PM PT · **Status:** research, spec and prototype only. No bets, RFQs, production edits, daemon restarts or commits.

**Personas.** Devon (Builder) wrote the component tagger, rule replay and lint. Maya (Red-Team) attacked each result: shortening artefacts, in-sample thresholds, emptied tickets, reuse clustering. Her objections are folded into each verdict.

**Inputs.** Only JSONL extracts were used, and every game is dated Dec 26, 2026 or earlier.
- 224 settled Kalshi tickets, Dec 1–25 (`research/loss_autopsy/legs_all.jsonl`, via `CLA-452_scripts/tickets.jsonl`). 215 are fully priced, with 8,194 graded ticket-legs.
- 7,272 unique placed legs, Nov 8–Dec 26 (`CLA-295_scripts/wf_plc.jsonl`).
- The CLA-269 offered panel and `data/real_kalshi_combos.jsonl`, used for fill multiples only.

No SQLite database was opened. No Dec 27+ result was read. `python3` was refused in this runner, so every number comes from inline `jq`. The Python port in `CLA-458_scripts/` has not been run. Programs and golden values are in `CLA-458_scripts/README.md`.

---

## 0. Bottom line

1. **The blueprint's booster legs did not cause the ticket losses.** Team-level tail-total and team-total NO legs carried **10 misses against 24.6 priced** on 199 ticket-legs. None of the 18 one-miss tickets lost on a booster leg, and no ticket had a booster as its only miss. Of the **+123 excess misses** across all tickets, three groups account for **+140**: `*PROT` YES under 96c (+71.5), non-`*PROT` YES props (+35.0) and NCAAB (+33.7). Boosters and NO ceilings were **−24.9** (better than priced).
2. **The fix that raises ticket hit rates is a compliance lint, not a new model.** Dropping sub-96c `*PROT` YES, NCAAB and unprotected YES props (R7) on the same 215 tickets gives **22 clean tickets instead of 1**, against 16.9 expected at the ask (rho 1.30, z 1.43). Every one of those rules already exists in the standing orders. Adding the spread-NO shadow veto (R8) gives 25 clean against 19.4.
3. **Alt-spread NO is the only blueprint booster that fails.** On unique legs: −5.3 pp (206 legs, z −1.68). It is −2.5 pp before Dec 16 and −7.3 pp after. Keep it **shadow-only**, as CLA-403 proposed.
4. **Tail-total NO at 85–97c is the surviving booster lead.** On unique legs it hit **103 of 107** at an average ask of 0.895 (+6.7 pp, z 2.82), with both halves positive (46/48 and 57/59). This replicates CLA-403 and CLA-452 on the same data, so it is **not** independent confirmation. Admit these legs at the ask, with no edge assumed.
5. **Reuse is the main failure mode left in the NO-ceiling component.** NO ceilings are calibrated overall (514 misses against 518.9 priced). But 7 of the 18 one-miss tickets lost on just **two reused legs**:
   - MIA G. Antetokounmpo 8+ rebounds `*PROT` YES at 90c, on 4 tickets. This leg is also blocked by the 96c rule.
   - DEN D. Jones NO 3+ steals at 90c, on 3 tickets.

   Legs copied onto 4 or more tickets missed 67 times against 53.4 priced, and they produced 385 of the 1,174 ticket-leg misses.
6. **One NO-ceiling series looks weak: NFL rushing yards.** It is −9.1 pp on 55 legs (z −1.85) and negative in both halves. CLA-321 found the same problem on different evidence. It is a **shadow veto below 95c**. A proposed NHL assists-NO veto failed its late half and is rejected.
7. **Dollars, in sample.** On a $5 ticket held to settlement at the posted multiple:
   - As placed: $0.05 back.
   - R8: $4.50 back.
   - R15 (R8 plus the NFL rushing veto): $5.38 back.

   These are in-sample. YES-heavy tickets filled at only 0.67–0.75 of posted (CLA-403), so treat them as upper bounds. **No rule here is ready for promotion.**

---

## 1. Scope and compliance

- **Sports:** NBA, NFL, NHL, NCAAF, MLB, plus NCAAB for research only. No other sport appears in the ticket table. NCAAB legs are shown so their cost can be measured; they stay banned from live tickets.
- **Protected Picks:** every Kalshi ticket keeps Protected Picks on, and every YES player prop must be `*PROT`. The ticket table contains **1,042 unprotected YES prop ticket-legs**. That includes **232 placed on or after Dec 21**, when `*PROT` was already in use. Of those, 189 are NBA (42 misses against 26.7 priced) and the rest are NFL and NHL. This is a standing-order breach that the pre-bet audit did not block (§8, lint H2).
- **Ceiling rungs:** when a safer ceiling rung is at its exposure cap, the order is to switch players. The lint never suggests a tighter rung. CLA-210 measured the next tighter rung at 80.3% against 93.3% for the safe rung.
- **Dabble:** slips stay at exactly 16 legs. Nothing in this report changes the Dabble selector (§5.6).
- **Holdout:** results for Dec 27, 2026 onward stay sealed. Every forward test in §10 is defined to run on that holdout only after Blaine opens it.

---

## 2. Where the tickets died

### 2.1 Excess misses by blueprint component (ticket-legs, 215 fully priced tickets)

Expected misses are Σ(1 − ask). A ticket-leg is one copy of a contract on one ticket.

| Component | Ticket-legs | Misses | Expected | Excess | Hit | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| C6 `*PROT` YES < 96c | 1,087 | 195 | 123.5 | **+71.5** | 82.1% | 88.6c |
| S unprotected YES prop | 1,042 | 206 | 171.0 | **+35.0** | 80.2% | 83.6c |
| X NCAAB (all classes) | 1,173 | 194 | 160.3 | **+33.7** | 83.5% | 86.3c |
| C1 alt-spread NO | 203 | 33 | 28.1 | +4.9 | 83.7% | 86.1c |
| A moneyline YES / spread YES / ML NO | 40 | 12 | 8.8 | +3.2 | — | — |
| C2 prop NO ceiling | 4,249 | 514 | 518.9 | −4.9 | 87.9% | 87.8c |
| C1 total YES / team-total YES | 103 | 10 | 13.1 | −3.1 | — | — |
| C6 `*PROT` YES ≥ 96c | 98 | 0 | 2.3 | −2.3 | 100% | 97.6c |
| **C1 total NO + team-total NO** | **199** | **10** | **24.6** | **−14.6** | **95.0%** | **87.6c** |
| **All** | **8,194** | **1,174** | **1,050.6** | **+123.4** | | |

### 2.2 Which legs actually lost the tickets

- **Base outcome:** 1 clean ticket out of 215, against 6.93 expected at the ask (z −2.81). 18 tickets missed by exactly one leg.
- **Tickets with only one component among their misses:** NO ceiling 39 (7 of them one-miss), `*PROT` < 96c 16 (5), unprotected YES 15 (4), NCAAB 10 (2). **No C1 booster component was ever the only cause of a loss.**
- **The 18 one-miss tickets.** The single miss was:
  - an unprotected YES prop on 4 tickets (Dec 1–10, Adebayo, Dosunmu, Wiggins and Simons);
  - an NCAAB leg on 2;
  - a `*PROT` YES under 96c on 5 (Dec 25: Antetokounmpo 8+ rebounds at 90c on four tickets, Stirtz 5+ points at 80c on one);
  - a NO ceiling on 7 (Vassell 3+ steals at 86c, Raymond 2+ assists at 88c, Roy 2+ points at 90c, Marshall 15+ points at 87c, and D. Jones 3+ steals at 90c on three tickets).
- **Reuse.** 7 of the 18 near-misses come from two reused contracts (§7). A copy cap of 1 would have exposed one ticket to each of them instead of seven.

---

## 3. Two-sided counterfactual rule replay

How to read the table:
- Each rule set drops the legs it vetoes, and tickets that end up with no legs are removed.
- **Vetoed hits** are the passed winners, the price paid in multiplier. **Vetoed misses** are the rescues.
- `rho` = clean ÷ expected clean at the ask. rho above 1 means the kept legs beat their prices jointly. `z` uses Σ pa(1 − pa).
- `$/1` is the dollars back per $1 staked, at the posted multiple of the kept legs.

Source: `res_cf_rules.jsonl` and `res_cf_copycap.jsonl`.

| Rule set | Tickets | Vetoed hits / misses | Clean | ≤1 miss | Exp. clean | rho | z | $/1 | Median mult | Early clean/exp | Late clean/exp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R0 as placed | 215 | 0 / 0 | 1 | 19 | 6.93 | 0.14 | −2.81 | 0.009 | 193x | 1 / 4.50 | 0 / 2.43 |
| R1 −`*PROT` YES < 96c | 213 | 828 / 182 | 15 | 33 | 11.49 | 1.31 | 1.29 | 0.569 | 117x | 1 / 4.50 | 14 / 6.99 |
| R2 −NCAAB | 209 | 898 / 168 | 5 | 30 | 10.43 | 0.48 | −1.99 | 0.125 | 101x | 5 / 7.82 | 0 / 2.61 |
| R3 −unprotected YES | 202 | 732 / 168 | 3 | 23 | 8.17 | 0.37 | −2.10 | 0.089 | 97x | 1 / 4.10 | 2 / 4.07 |
| R4 −spread NO | 215 | 170 / 33 | 1 | 20 | 7.29 | 0.14 | −2.88 | 0.009 | 185x | 1 / 4.61 | 0 / 2.68 |
| R6 −NO ceiling ≥ 98c | 215 | 85 / 0 | 1 | 19 | 6.95 | 0.14 | −2.81 | 0.009 | 193x | — | — |
| **R7 = R1+R2+R3 (standing orders)** | 193 | 2,444 / 516 | **22** | 52 | 16.88 | **1.30** | 1.43 | 0.867 | 22x | 6 / 7.84 | 16 / 9.04 |
| **R8 = R7 + spread NO** | 193 | 2,614 / 549 | **25** | 60 | 19.35 | 1.29 | 1.51 | 0.899 | 19x | 6 / 8.21 | 19 / 11.13 |
| R10 = R8 + ML/spread YES | 192 | 2,601 / 556 | 26 | 60 | 19.56 | 1.33 | 1.71 | 0.902 | 19x | 6 / 8.25 | 20 / 11.31 |
| **R15 = R8 + NFL rush NO < 95c** | 193 | 2,632 / 556 | 26 | 62 | 19.43 | **1.34** | **1.75** | **1.076** | 19x | 6 / 8.21 | 20 / 11.21 |
| R16 placebo: R7 − tail NO | 193 | 2,633 / 526 | 22 | 54 | 18.88 | 1.17 | 0.83 | 0.861 | 19x | 6 / 8.52 | 16 / 10.36 |
| R12 = R10 + 98c+ and < 85c NO ceilings | 158 | 2,765 / 557 | 35 | 74 | 35.95 | 0.97 | −0.22 | 0.453 | 9x | 9 / 11.32 | 26 / 24.63 |
| R13 = R8 + copy cap 1 | 159 | — | 48 | 86 | 40.01 | 1.20 | — | 1.147 | 7x | 16 / 14.89 | 32 / 25.12 |
| R14 = R13 + NFL rush / NHL ast veto | 159 | — | 53 | 87 | 40.99 | 1.29 | — | 1.354 | 7x | 17 / 15.31 | 36 / 25.68 |

What the table shows (Maya's reading):
- **Shortening a ticket always makes more tickets clean.** The test for real lift is rho, not the clean count.
- **R1 is the only single rule that moves rho:** from 0.14 to 1.31. All of that lift is in the late half, because `*PROT` legs only appear from Dec 21. The 96c cut was found on Dec 21–26 data (CLA-210 and CLA-269), so R1 is in sample.
- **R2 and R3 each look bad alone.** Their rho is below 1 because the `*PROT` < 96c leak still dominates the tickets they leave. They pay off once combined in R7. Both are policy rules, not fitted ones.
- **The R16 placebo removes tail NO from R7 and lowers rho from 1.30 to 1.17.** The tail NO legs being removed hit 189 of 199. That makes them net contributors, not a source of loss.
- **R12 shows that vetoing more NO ceilings does not help.** Removing sub-85c and 98c+ NO ceilings drops rho to 0.97. Those legs were contributing at the ticket level, so no NO-ceiling ask-band veto is proposed.
- **The copy cap (R13) adds clean tickets mainly by shortening them.** rho falls from 1.29 to 1.20. Its value is the slate-level dispersion CLA-269 measured (no slate without a clean ticket at cap 1), not leg accuracy.
- **Even R15 returns only $1.08 per $1, in sample and at posted fills.** That is fair, not edge.

---

## 4. Walk-forward calibration by component (unique placed legs, Nov 8–Dec 26, ask 0.80–0.99)

The walk-forward haircut is the per-component mean of (ask − y) over earlier slates, used once 50 or more earlier legs exist. The z is clustered by game.

| Component | n | Games | Hit | Ask | Hit − ask | z | Brier ask | Brier WF | Early (≤ Dec 15) | Late | Ask ≥ 85c |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 tail NO (total + team total) | 177 | 104 | 90.4% | 86.5c | +3.9 | 1.35 | 0.0838 | 0.0838 | −0.7 (79) | +7.6 (98, z 2.56) | **+6.7 (107, z 2.82)** |
| C1 floor YES (total + team total) | 193 | 104 | 87.6% | 86.8c | +0.8 | 0.22 | 0.1083 | 0.1112 | +2.6 | −1.4 | −0.7 (119) |
| C1 alt-spread NO | 206 | 130 | 80.6% | 85.9c | **−5.3** | −1.68 | 0.1554 | 0.1550 | −2.5 (86) | **−7.3** (120) | −2.8 (111) |
| C2 prop NO ceiling | 3,175 | 292 | 89.9% | 89.4c | +0.4 | 0.73 | 0.0888 | 0.0889 | +0.2 | +0.7 | +0.7 (2,692) |
| C6 `*PROT` YES ≥ 96c | 90 | 34 | 100% | 97.4c | +2.6 | (all hit) | 0.0008 | 0.0005 | 2/2 | 88/88 | — |
| C6 `*PROT` YES < 96c | 649 | 47 | 82.1% | 88.3c | **−6.1** | −3.12 | 0.1485 | 0.1460 | −9.9 (8) | −6.1 (641) | −5.5 (495) |
| S unprotected YES prop | 1,072 | 166 | 88.3% | 89.0c | −0.7 | −0.65 | 0.1001 | 0.1003 | +0.3 | −2.6 | −0.1 |
| A moneyline / spread YES | 27 | 21 | 88.9% | 85.0c | +3.9 | 0.50 | 0.0993 | 0.0993 | — | — | — |
| X NCAAB | 503 | 191 | 86.7% | 89.4c | −2.7 | −1.46 | 0.1128 | 0.1124 | −3.3 | −0.5 | −1.7 |

Notes:
- **The all-hit cell has no valid z.** For `*PROT` YES ≥ 96c (90 of 90), the exact chance of all hits at the ask is Π ask ≈ e^(90·ln 0.974) ≈ 0.09. That is only weak evidence the band beats its price. It mainly shows the band is safe.
- **The walk-forward haircut barely moves Brier** in any component. The largest gain is `*PROT` < 96c, from 0.1485 to 0.1460. Apart from the 96c block, nothing calls for a learned per-component offset.
- **Unprotected YES props look roughly fair as unique legs (−0.7) but cost +35 misses as ticket-legs.** The gap is reuse: on Dec 3, unprotected YES legs at 75–77c were copied onto 12 tickets each (§7). Their removal rests on the standing order and on reuse, not on leg calibration.

---

## 5. Verdicts on the six blueprint components (GB-145 §4)

### 5.1 Independent tail totals and alt spreads (with sport veto filters)

- **Tail-total NO 85–97c: ADMIT at the ask; a lead, not promoted.**
  - By series (unique legs at 85c+): NBA total 41/43, NBA team total 26/27, NHL total 28/29, NFL total 4/4, NFL team total 1/1, NHL team total 2/2, NCAAF total 1/1.
  - The four misses: DEN team total 135 (86c, Nov 22), CHI@PIT Over 8 (93c, Dec 8), UTA@BOS 244 (85c, Dec 18) and SAC@ORL 237 (88c, Dec 21).
  - By ask band: 85–89c 52/55 (47.7 expected), 90–94c 44/45 (41.4), 95–99c 7/7 (6.7).
  - Copies: 203 ticket-legs from 107 contracts.
- **Total YES floors: neutral filler.** +0.8 pp overall, −0.7 at 85c+.
- **Alt-spread NO: SHADOW ONLY.** It is the worst-calibrated booster class, and its late half is worse than its early half. Under a walk-forward rule fixed on Dec 15 data (−2.5 pp, z −0.57), it would **not** yet have been blocked. So the veto is justified on the combined record plus CLA-403's independent panel, not on a clean forward test.
- **Offered NFL team-tail sides** (CLA-269 panel, width ≤ 5c) are a "passed winners" denominator, but they cover only 2–3 late-December games (42 sides in total). That is too few to test. They hint at the same order: alt-spread NO 85–89c went 2 of 5, while tail NO sides hit 8 of 8.
- **Sport veto filters named in the blueprint, with their status from earlier briefs:**
  - NHL goalie configuration: fading (CLA-110).
  - NHL xG twin: fails on tail totals (CLA-120).
  - Referee crews: null (CLA-148/238/341).
  - NBA pace and defensive rating: null; fast-pace floor misses are blowouts (CLA-347/441).
  - NFL wind 15+ mph under-tail: +5.1 / +5.6 pp, train and test (CLA-364). **This is the only filter to keep, as a shadow tag.**
  - MLB park factors: the season is not under way; nothing to test.

### 5.2 Role-locked structural NO ceilings

The role lock itself was rejected in CLA-210. Calibration by series, on unique legs ex-NCAAB, ask 0.80–0.99 (`res_no_ceiling_by_series.jsonl`):

| Series | n | Hit − ask | z | Early | Late | Ask ≥ 95c | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| KXNBAPTS / REB / 3PT / AST / STL / PRA | 31–496 each | −2.0 to +2.7 | within ±1.2 | mixed | mixed | within ±1.7 | calibrated filler |
| KXNFLRECYDS / REC | 169 / 31 | +1.6 / +1.4 | 0.77 / 0.38 | + | + | −1.8 (53) | calibrated |
| **KXNFLRSHYDS NO** | 55 | **−9.1** | −1.85 | −7.0 (44) | −17.6 (11) | 13/13 (+3.7) | **shadow veto below 95c** (CLA-321 agrees) |
| KXNFLTD NO | 110 | −3.9 | −1.69 | −5.0 | +0.7 | 5/5 | watch only (late half reversed) |
| KXNHLAST NO | 68 | −6.4 | −1.37 | −10.7 | −1.0 | 4/6 | **veto rejected** (fails late half) |
| KXNHLPTS NO | 657 | +2.4 | 1.77 | +2.6 | +1.4 | 17/17 | calibrated, slightly cheap |
| KXNHLGOAL NO | 175 | +1.8 | 0.91 | +0.2 | +3.3 | 21/22 | calibrated |

On tickets, NO ceilings were the only miss on 39 losing tickets (7 of them one-miss). At the leg level they hit exactly as priced, so those losses are variance plus reuse, not mispricing. The fix is the copy cap and switching players, not a price veto.

### 5.3 Live cushion scanner

This **cannot be tested from settled tickets**: the ticket table has no in-game timestamps against the score. CLA-124 recorded a stale-score trap in the live tape. It stays unbuilt and shadow-only.

### 5.4 RFQ haircut map

Research workers may not send RFQs (GB-145 control). The only evidence available here is fills (§6). The map stays a spec.

### 5.5 Game-script stacking

Most placed booster legs sat beside another booster from the same game. Those same-game pairs were calibrated per leg:
- total NO in a same-game booster pair: 5 misses against 10.9 priced;
- team-total NO: 0 against 5.2;
- spread NO: 21 against 17.3.

The cost of stacking is joint, not marginal. CLA-451 measured 33 double misses against 15.2 expected (z 1.96). For one-miss-allowed collections, keep **one game-level leg per game** (CLA-403/451).

### 5.6 Integration and Dabble

`*PROT` stays on every YES prop, NCAAB stays off Kalshi, and Dabble stays at 16 legs. Graded Dabble legs (CLA-088/452, 902 legs on 74 slips) hit 66.9% against a logged p of 67.1%, so the selector is calibrated. The structural unders the blueprint calls for are the best Dabble cells: NHL goals less 31/32, NBA double-double less 39/42. Keep the CLA-403 rule p = min(mid, 0.965). No Dabble change is proposed.

---

## 6. Combo multiplier efficiency

Joining `tk458` to `data/real_kalshi_combos.jsonl` on market ticker matched only **38** of the 215 priced tickets ($47.38 staked). The fill multiple divided by the posted multiple had these medians:

| Booster share of legs | Tickets | Staked | Median fill ÷ posted | Median posted | Median legs |
|---|---:|---:|---:|---:|---:|
| < 30% | 11 | $14.29 | 0.713 | 188x | 38 |
| 30–59% | 14 | $17.02 | 0.456 | 1,470x | 46 |
| 60–89% | 13 | $16.07 | 0.251 | 1,093x | 55 |

The fill ratio is **confounded with posted size and leg count**: higher-booster tickets in December were also the 1,000x+ tickets. These tickets cannot separate booster share from target size. CLA-403's Dec 27 receipts are the better evidence: NO-only tickets filled at posted, YES- and `*PROT`-heavy ones at 0.67–0.75. The proposal is a forward F3 test, not a rule.

---

## 7. Leg reuse (copies of one contract across tickets)

| Copies of the contract | Unique legs | Misses | Expected | Ticket-leg misses |
|---|---:|---:|---:|---:|
| 1 | 3,033 | 416 | 413.2 | 416 |
| 2–3 | 1,144 | 153 | 141.9 | 373 |
| 4–6 | 365 | 52 | 42.1 | 236 |
| 7+ | 82 | 15 | 11.3 | 149 |

- Legs with 4 or more copies are 9.7% of contracts but produced 33% of ticket-leg misses.
- The most-copied misses were all Dec 3 or Dec 25 legs:
  - McDavid NO 3+ points at 75c, on 13 tickets;
  - George 4+ assists YES, Cissoko 5+ points YES, Okoro and P. Williams 2+ rebounds YES, all at 75–77c and unprotected, on 12 tickets each;
  - O'Reilly NO 2+ points, on 12;
  - Antetokounmpo `*PROT` 8+ rebounds at 90c, on 10.
- The worst offenders already break other rules (unprotected YES, `*PROT` < 96c, sub-80c asks). A copy cap still matters for legs that pass the class rules: D. Jones NO 3+ steals at 90c killed three otherwise-clean tickets.

---

## 8. Fix specification (shadow lint; implementable)

### 8.1 Features (per candidate leg)

| Feature | Definition |
|---|---|
| `series` | `ticker.split("-")[0]` |
| `game` | `ticker.split("-")[1]` (date + teams) |
| `component` | the jq `comp` function in README / `component()` in the Python port |
| `ask`, `bid`, `p_leg` | pregame quote at build time; `p_leg = (ask + bid)/2` (the mid is the leg probability; CLA-274/403) |
| `copies_slate` | number of tickets already built on this slate containing the same ticker |
| `game_level_count` | number of C1 legs (total, team total, spread) from the same game already on the ticket |

### 8.2 Rules

| ID | Type | Rule | Evidence |
|---|---|---|---|
| H1 | hard block | `sport == ncaab` | standing order; +33.7 excess misses |
| H2 | hard block | YES player prop whose series lacks `PROT` | standing order; 232 placed after Dec 21; +35 excess misses |
| H3 | hard block | `*PROT` YES with ask < 0.96: **switch to another player**, never a tighter rung | +71.5 excess; R1 rho 0.14 → 1.31 (in sample) |
| H4 | hard block | `copies_slate ≥ 1` (copy cap 1 per slate) | 7 of 18 near-misses from 2 reused legs; CLA-269 dispersion |
| H5 | hard block | `game_level_count ≥ 1` (one game-level leg per game) | CLA-451 double misses 2.2x |
| S1 | WARN / shadow | alt-spread NO | −5.3 pp, late −7.3 |
| S2 | WARN / shadow | KXNFLRSHYDS NO with ask < 0.95 | −9.1 pp, both halves; CLA-321 |
| S3 | WARN | NO ceiling ask ≥ 0.98 (filler adds ≤ 2% of payout; CLA-269 watch tier −2.5 pp) | ticket effect nil |
| A1 | admit | tail-total or team-total NO with 0.85 ≤ ask ≤ 0.97, at most one per game, priced at `p_leg` | 103/107; lead only |
| T1 | tag only | NFL tail total with forecast wind ≥ 15 mph → under side tagged | CLA-364 |

### 8.3 Pseudocode

```
for slate in slates:
    copies = {}
    for ticket in build_order(slate):              # existing builder; unchanged
        verdict = lint_ticket(ticket.legs, copies) # H1–H5 BLOCK, S1–S3 WARN
        write_shadow(slate, ticket, verdict)       # schema §9; never alters the live ticket
        if verdict != "BLOCK":
            for leg in ticket.legs: copies[leg.ticker] += 1
```

`cla458_booster_postmortem.py` implements `component()`, `replay()`, `lint_ticket()` and `shadow_rows()`. It is unexecuted. Its first test must reproduce `res_cf_rules.jsonl`, for example R8: 193 tickets, 25 clean, 19.35 expected.

---

## 9. Shadow-output schema (`cla458.booster_postmortem.leg.v1`)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | constant |
| `slate_date`, `built_at_utc` | str | build time; must precede the game start |
| `ticker`, `side`, `sport`, `series`, `game` | str | |
| `component` | str | one of C1_total_no, C1_tt_no, C1_total_yes, C1_tt_yes, C1_spread_no, C1_spread_yes, C2_no_ceiling, C6_prot96, C6_protlt96, C6_prot_no, S_std_yes, A_ml_yes, A_ml_no, X_ncaab |
| `ask`, `bid`, `p_leg` | float | p_leg = mid |
| `tail_no_band` | bool | A1 eligibility |
| `flags` | list[str] | veto keys that fire (prot, ncaab, std, spread, rush, n98) |
| `ticket_id`, `ticket_verdict`, `hard`, `soft` | str / list | ticket-level, from `lint_ticket` |
| `y` | int or null | **filled by the grader after settlement only** |

---

## 10. Promotion criteria and forward tests (all on the sealed Dec 27+ holdout, after Blaine opens it)

| Test | Metric | Pass |
|---|---|---|
| F1 tail NO 85–97c | unique legs, game-clustered t of (y − p_leg) | t ≥ 3.0 for a price edge. Otherwise keep as an at-ask booster if hit − ask ≥ −1 pp on ≥ 100 legs |
| F2 spread NO veto | hit − p_leg on shadowed spread NO legs | stays blocked if ≤ −2 pp on ≥ 100 legs; re-admit if ≥ 0 |
| F3 NFL rushing NO < 95c | hit − p_leg | block if ≤ −3 pp on ≥ 40 legs over ≥ 3 weeks; drop the flag if ≥ 0 |
| F4 lint ticket replay | rho = clean ÷ Σ Π p_leg on lint-PASS/WARN tickets versus BLOCK | PASS/WARN rho ≥ 1.0 with a 90% interval excluding the BLOCK rho; ≥ 60 tickets |
| F5 copy cap | slates with no clean ticket; ticket-leg misses from multi-copy legs | cap-1 shadow has fewer zero-clean slates than as-placed on ≥ 10 slates |
| F6 fill vs composition | fill ÷ posted by NO share, holding posted size fixed (bands 50–150x, 150–500x, 500x+) | NO share ≥ 0.9 fills ≥ 0.95 of posted in every size band |

Promotion also needs Blaine's explicit sign-off. Each variant goes in the multiple-testing ledger.

**Ledger entry for this brief:**
- 14 ticket-level rule sets;
- 9 unique-leg component cells × 3 cuts;
- 13 NO-ceiling series × 3 cuts;
- 12 offered NFL cells;
- 3 fill bands.

That is about 100 looks, so nominal z near 2 here is about what chance produces. Only the standing-order rules (H1–H3) and the tail NO lead (replicated across three briefs on overlapping data) are carried forward.

---

## 11. Limitations and traps

- **One shared panel.** Every result is from Dec 1–26 data that CLA-179, 210, 269, 364, 403, 451 and 452 have already examined. Agreement with them is not independent replication.
- **The ticket table ends Dec 25.** Dec 26 tickets are not in `legs_all.jsonl`.
- **Return per $1 assumes posted-multiple fills.** That overstates YES- and `*PROT`-heavy tickets by 25–33% (CLA-403).
- **An earlier draft of the rule table counted emptied tickets with an ask product of 1.** That inflated expected clean counts (R8 showed 41.35 instead of 19.35). Rule sets that can empty a ticket must drop it.
- **Unprotected YES ticket-legs** come mostly from December 1–18 tickets placed before `*PROT` adoption. The breach after Dec 21 (232 ticket-legs) is the one the lint must stop.
- **Ticket-level z** treats tickets as independent. Reused legs make them correlated, so the R7/R8 z values (1.4–1.8) are optimistic.
- **Python was refused in this runner.** The port's parity with the jq outputs is untested.

---

## Appendix: files

All under `research/claude_architect/reports/CLA-458_scripts/`: `tk458.jsonl`, `res_cf_rules.jsonl`, `res_cf_copycap.jsonl`, `res_unique_wf.jsonl`, `res_no_ceiling_by_series.jsonl`, `res_offered_nfl_tails.jsonl`, `res_fill_by_share.json`, `cla458_booster_postmortem.py` (unexecuted) and `README.md` (programs and golden values).
