# CLA-840 — Failure-mode and post-mortem review: follow-through on CLA-793 (walk-forward validation of the CLA-748 cross-sport transfer of the CLA-722 leg-selection rules), pass 3

**Worker:** Claude Architect, Worker 3 · **Date:** 2026-12-30 (PT), started 01:00
**Builds on:** `cla-793_walk_forward_validation_follow_through_on_report_cla_748_cro.md` (CLA-793). That report confirmed this rule set:
- XK4: leg probability = tight mid;
- XK5: Protected YES only at 96c or higher;
- XK6: one leg per player;
- the NCAAB exclusion;
- proposal XB1: one total-family leg per game.

CLA-793 tested the rules on **legs**, and tested tickets only as "clean against not clean".

**What this pass adds (no CLA-793 table is repeated):**
1. **Two-sided ticket counterfactuals.** I re-ran every settled ticket with each rule removing its legs. For each rule I count:
   - the misses it would have removed ("saves");
   - the hits it would have removed ("passed winners");
   - the tickets it would have flipped to a win;
   - the fair-ask return per $1.

   Each rule is shown alone and leave-one-out (§2–§3).
2. **Robustness by slate date and by multiplier band** (§4).
3. **A residual failure-mode autopsy:** what still kills tickets that pass every rule (§5).
4. **A walk-forward test of four pre-bet flags** against those residual misses (§6).
5. **Fill multiplier efficiency by rung**, joined to the counterfactual (§7).
6. **A Dabble 16-leg translation** (§8).
7. **Three new ledger traps** that changed the ticket count (§1).

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only.
- NCAAB appears only as the excluded class.
- MLB has no settled tickets in the window (off-season).

**Limits:** research, spec and prototype only. No bets, RFQs, SQLite, `-wal`/`-shm` files, production edits, daemon restarts, commits or pushes.
**Holdout:**
- Every outcome used is from a game on or before 2026-12-26.
- Tickers matching `26DEC2[789]|26DEC3` are dropped.
- Fill records are read for prices only.

**Personas:** Devon built the counterfactual engine. **[Maya]** notes are the red-team audit. **[Sora]** notes cover the mirror/inverse side.
**Method:**
- Every number comes from inline `jq`; `python3` is refused in this runner. Definitions and programs are in `CLA-840_scripts/README.md`.
- `postmortem_cf_840.py` is desk-checked, not executed.

---

## 0. Bottom line

**Verdict: 0 promotions. XK5 confirmed as the dominant ticket fix. XB1 reclassified as a dependence rule with no accuracy value. 1 new pre-registered shadow veto. 3 ledger traps.**

1. **On the same 251 settled tickets, the full rule set would have turned 2 wins into 36, against 28.4 claimed.**
   - The full set is: NCAAB out, `*PROT` < 96c out, unprotected YES props out, one leg per player, one total per game.
   - Fair-ask return rises from **$0.08 to $4.77 per $5 ticket**.
   - Rule-clean legs miss at **0.986×** their price, against 1.144× for the tickets as placed.
   - Clean legs miss less than placed legs in **4 of 4 weeks**:

     | Miss ratio | W1 | W2 | W3 | W4 |
     |---|---:|---:|---:|---:|
     | As placed | 1.04 | 1.22 | 1.20 | 1.12 |
     | Rule-clean | 0.94 | 1.08 | 1.04 | 0.89 |

   - The cost is the multiplier. The median ticket falls from 188× to 16×, because 4,559 of 9,779 legs are removed.
2. **[Maya] The ticket-win gain rests on Dec 25.**
   - Wins against claimed, clustered by date, give z = +0.67.
   - Dec 25 alone gives 15 wins against 4.16 claimed.
   - Without Dec 25 and 26, rule-clean tickets won **10 against 15.5 claimed** (fair return $1.43 per $5). As placed, the same tickets won 0 against 2.2.
   - **What holds up is that the rules make tickets fair (miss ratio about 1.0).** That they make tickets win more often than their price says is not shown.
3. **XK5 (`*PROT` ≥ 96c) is the fix that matters.**
   - Leave-one-out: dropping XK5 from the set cuts wins from 36 to 13 (claimed 17.5) and fair return from 0.953 to 0.360 per $1.
   - Its 642 removed unique legs missed **1.45×** their price (−5.6 pp, z_c −2.44).
   - Next most useful: NCAAB exclusion (removed legs miss 1.20×, z −1.5).
   - Unprotected YES props (1.02×) and duplicate-player tighter rungs (1.06×) are calibrated at the leg level. Their ticket value is structural: the standing order and leg dependence.
4. **XB1 (one total per game) removes legs that hit *above* their ask.** Its removed legs missed 0.77× (68 legs, z +0.96). In the leave-one-out it is neutral to slightly negative (fair return 0.997 without it, 0.953 with it).
   - Keep XB1 only as a **dependence and exposure cap**. Stacked rungs on one game are one bet (CLA-793 W5).
   - Do not claim that it raises the hit rate.
5. **The residual killer is the player NO ceiling, and it is priced right.**
   - After all rules, 31 of the 35 one-miss tickets died on a player NO ceiling.
   - Those NO ceilings are calibrated in every 3–5c ask band (2,327 unique legs, +0.5 pp, z_c 0.65).
   - Four pre-registered pre-bet flags do not predict their misses walk-forward (§6): minutes trend, last-10 side rate, placement lead time and sample size.
   - **At a fixed multiplier, no composition fix raises the win rate, because every class left is fairly priced.** The only ways up are:
     - lower rungs;
     - legs that hit above their price. Only two candidates exist, `*PROT` ≥ 96c (92/92) and tail-total NO (+7.6 pp). Both are shadow leads, not promotable.
6. **Combo multiplier efficiency is the second-largest loss after XK5.**
   - Fills pay **0.95** of the fair-at-ask multiple below 20×, **0.86** at 20–100×, **0.71** at 100–500× and **0.36** at 500× and up (133 fills, median of `fill_multiple / posted_mult`).
   - A 16× rule-clean ticket keeps about 95% of its fair value; a 500×+ ticket keeps about a third.
7. **New shadow veto L840-LN:** spread and moneyline legs with ask < 0.85.
   - After all rules: 78 unique legs, 47 games, hit 70.5% against 77.7% ask (−7.2 pp, z_c −1.27).
   - This agrees with CLA-793's spread NO < 0.90 cell (−4.4 pp). The data overlap, so this is one observation, not two.
   - It is pre-registered for a forward test (§11); not proposed for live use.
8. **Dabble:** the 16-leg failure mode is leg probability, not selection logic (§8). Since Nov 28, final slips averaged market p of 0.56–0.63 and hit 65%, which gives P(16/16) ≈ 0.3%. At the XD3x floor (tight mid ≥ 0.90), Kalshi-calibrated NO legs give P(16/16) of 26% (0.90–0.93), 34% (0.93–0.96) and 51% (0.96+).

**Multiple-testing ledger:** about 150 looks this pass, 0 promotions (§12). The running total for this topic is about 1,365.

---

## 1. Inputs and reconciliation

| Input | Rows used | Role |
|---|---:|---|
| `research/loss_autopsy/legs_all.jsonl` | 10,221 leg rows, Dec 1–26 (sealed tickers dropped) → 267 tickets → **251 complete**, 9,779 graded legs, 1,394 misses | Ticket counterfactuals |
| `data/real_kalshi_combos.jsonl`, `combo_fill` events | 189 fills (133 with both posted and fill multiple) | Leg counts for Dec 26 tickets; multiplier efficiency |
| `research/dabble_tracking/ALL_TIME_AUTOPSY_2026-12-26.md` | 61 settled final 16-leg slips | Dabble translation (cited, not re-graded) |

**Ledger traps found (Maya):**
- **T1. `ticket_won` in `legs_all` means "positive P&L", including in-game cash-outs.** It is not settlement. 6 tickets carry `ticket_won = true`; only **2** settled all-hit:
  - `T3a`, Dec 1, 6 legs, 1.89×;
  - `D26_COS089_10`, Dec 26, 10 legs, 2.30×.

  Three Dec 25 tickets (`D25W4_45`, `D25W4_45_PROT`, `D25W5_90PLUS`, 45–50 legs) lost exactly one leg. That leg was `KXNBASTL-26DEC25DENGSW-DENDJONES5-3` NO, a 0.90 ask; Derrick Jones Jr. finished with 3 steals and "3+" is inclusive. All three tickets were **cashed out by hand**, for +$531 in total. Their `missed_legs_final_regrade` rows carry `realized_result: "cash_out"` and the close notes say "sold the YES position" at 8:50–8:55 PM PT. CLA-842 describes these three as settled wins, which conflicts with these records. `D26_80_250X` was also a cash-out (+$3.28) with 4 misses. This extends the existing memory note that `legs_all` counts cash-outs as wins. All counterfactuals here use graded legs.
- **T2. Every Dec 26 ticket has `ticket_n_legs = null` (43 tickets).**
  - A filter of the form `n == ticket_n_legs` silently drops the whole of Dec 26.
  - CLA-793's 201 "complete tickets" probably lacked Dec 26 for this reason.
  - I recovered 30 of them by matching the fill record's `n_legs`. A further 11 untracked or manual tickets have no fill row; I kept them when nothing was unfinalized.
  - Two were dropped because the counts did not match (`D26LATE_BIG_PROT_5`, `BOWL20_ML`).
- **T3. Eight tickets (untracked, manual or `D23N_100`) have a null ask on every leg.** They cannot be classed against XK5 and were excluded. 46 tickets contain a void leg; the void leg is dropped from the ticket.

## 2. Counterfactual by rule (`c2_rule_variants_loo.json`)

Each rule removes legs from every settled ticket.
- "Bets" counts tickets with at least 1 leg left. Empty remainders are "no bet".
- **Claimed** = Σ Π ask of the remaining legs.
- **Fair return** = Σ_wins (1/Π ask) / bets: the return per $1 if fills paid exactly 1/Π ask.
- **Refill** = expected wins if each fixed ticket had been topped back up to its original multiplier with legs that hit exactly at their ask, i.e. Σ 1[remainder all hit] × Π ask(original) / Π ask(remainder).

| Rule set | Bets | Legs | Miss ratio | Wins | Claimed (SD) | Refill exp. wins | Fair return / $1 | Median mult |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| As placed | 251 | 9,779 | **1.144** | **2** | 8.10 (2.32) | 2.00 | **0.017** | 188× |
| NC only (NCAAB out) | 245 | 8,606 | 1.134 | 6 | 11.60 (2.90) | 2.21 | 0.116 | 106× |
| **K5 only (`*PROT` < 96c out)** | 248 | 8,002 | **1.059** | **25** | 18.34 (3.24) | **5.92** | **0.568** | 101× |
| PY only (unprotected YES prop out) | 238 | 8,592 | 1.141 | 5 | 10.33 (2.74) | 1.62 | 0.110 | 91× |
| K6 only (one leg per player, safest kept) | 251 | 8,847 | 1.102 | 4 | 9.79 (2.61) | 2.67 | 0.231 | 120× |
| B1 only (one total per game, safest kept) | 251 | 9,672 | 1.148 | 2 | 8.34 (2.37) | 2.00 | 0.017 | 184× |
| **All five** | **228** | **5,220** | **0.986** | **36** | **28.37 (4.36)** | 5.94 | **0.953** | **16×** |
| All but NC | 235 | 6,393 | 1.032 | 31 | 23.70 | 5.86 | 0.863 | 35× |
| **All but K5** | 231 | 6,482 | 1.080 | **13** | 17.47 | 2.09 | **0.360** | 28× |
| All but PY | 242 | 6,311 | 1.014 | 31 | 24.96 | 6.38 | 0.767 | 35× |
| All but K6 | 228 | 5,535 | 0.999 | 33 | 26.00 | 5.70 | 0.842 | 20× |
| All but B1 | 228 | 5,327 | 0.982 | 36 | 27.00 | 6.14 | **0.997** | 18× |

**By week, all five rules against the tickets as placed:**

| Week | Bets | Placed: wins / claimed · miss ratio | All rules: wins / claimed · miss ratio |
|---|---:|---|---|
| W1 Dec 1–7 | 44–61 | 1 / 3.15 · 1.043 | 3 / 3.93 · **0.942** |
| W2 Dec 8–14 | 44–47 | 0 / 1.35 · 1.218 | 4 / 4.77 · **1.077** |
| W3 Dec 15–21 | 60–62 | 0 / 0.72 · 1.200 | 3 / 5.15 · **1.040** |
| W4 Dec 22–26 | 80–81 | 1 / 2.88 · 1.124 | 26 / 14.52 · **0.887** |

Reading:
- **Shortening a ticket always raises its win count, so wins alone prove nothing.** The test is wins against claimed and miss ratio against 1.0.
  - Only K5 lifts wins above claimed on its own (25 against 18.3).
  - NC, PY and K6 alone leave tickets *below* claimed (6/11.6, 5/10.3, 4/9.8), because the remaining legs still include sub-96c `*PROT`.
- **The rules are complementary.** K5 removes the mispriced class. NC removes the second mispriced class. K6 and PY remove dependence and standing-order violations. Together they bring the miss ratio to 0.986, which is the price.
- **Refill view.** If every fixed ticket had been refilled to its original multiplier with fairly priced legs, expected wins would be 5.94 against the 2 actually won at the same multipliers. At equal multipliers, fair return is algebraically identical to the fix-only figure. Fixing the composition is worth about **3× the wins at the same rung**.
- **Dollars (fair asks, $5 stake):**
  - As placed: about $0.08 back per ticket.
  - K5 alone: $2.84.
  - All five: $4.77.
  - Fills pay less than fair; see §7.

## 3. Two-sided leg table: saves against passed winners (`c8_two_sided_unique_legs.json`)

Unique legs (ticker + side) removed by each rule, applied in order: NC, K5 and PY on the raw ticket, then K6, then B1. Claimed = ask.

| Removed by | Unique legs | Games | Saves (misses removed) | Passed winners (hits removed) | Expected misses | **Miss ratio** | Gap pp (z_c) | Brier vs ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **K5 `*PROT` < 96c** | 642 | 39 | **116** | 526 | 79.8 | **1.453** | **−5.6 (−2.44)** | 0.148 |
| NC NCAAB | 634 | 184 | 112 | 522 | 93.1 | 1.203 | −3.0 (−1.50) | 0.138 |
| PY unprotected YES prop | 814 | 108 | 130 | 684 | 127.5 | 1.020 | −0.3 (−0.23) | 0.127 |
| K6 tighter duplicate-player rung | 211 | 42 | 27 | 184 | 25.4 | 1.064 | −0.8 (−0.28) | 0.111 |
| B1 tighter total rung, same game | 68 | 16 | 7 | **61** | 9.1 | **0.768** | **+3.1 (+0.96)** | 0.090 |
| **Kept (pass all five)** | **2,761** | 171 | — | 2,447 hit | 332.6 | **0.944** | +0.7 (+0.93) | 0.0956 |

Reading:
- **Two rules remove mispriced legs: K5 and NC.** K5 is the stronger and clears |z_c| 2.4 on 39 games. This matches CLA-793 W3 (−5.78 pp over 639 legs) on a slightly larger set that now includes Dec 26.
- **Two rules remove fairly priced legs, PY and K6, and both are still right.**
  - PY is the standing order (every YES prop must be `*PROT`). The proper implementation is *convert to `*PROT`, then apply XK5*. Only 9 of the 814 legs had an ask of 96c or more, and that variant gives the same tickets (36 wins, 28.29 claimed; `c9`).
  - K6 counts 1.064× on unique legs but **1.544× when weighted by ticket copies** (181 misses against 117.3 expected over 932 copies). The tighter duplicate rungs that missed were the most-copied ones. The damage is concentration, not price.
- **B1's passed winners outnumber its saves 61 to 7.** Tighter total rungs on an already-used game hit 61 of 68, against 58.9 expected from their asks. **[Maya]** n = 68 on 16 games, so this is direction only. The rule's case is dependence: one low-scoring game pays every rung, one shoot-out kills every rung. It is not accuracy.
- **[Sora] Mirror (EE² axis 3).** The inverse of "block the sub-96c `*PROT` leg" is "back the 96c+ `*PROT` leg". The kept `*PROT` ≥ 96c set went **92/92** at a mean ask of 0.977. Expected misses were 2.1, so P(all hit | asks right) ≈ 0.12. That is the same cell as CLA-793 W7 (largely the same Dec 22–26 legs). It is not new evidence, and a zero-miss cell is not an edge.

## 4. Robustness (`c7_all_rules_by_date.json`, `c10_wins_by_multiplier_band.json`)

**By slate date, all five rules (228 bets, 15 dates, 8 dates with a win):**

| Cut | Bets | Wins | Claimed | Fair return / $1 | Date-clustered z (wins − claimed) |
|---|---:|---:|---:|---:|---:|
| All dates | 228 | 36 | 28.37 | 0.953 | **+0.67** |
| Without Dec 25 | 203 | 21 | 24.21 | 0.355 | −0.95 |
| Without Dec 25–26 | 168 | 10 | 15.48 | 0.285 | — |
| Jackknife over dates (min / max) | | | | 0.355 / 1.035 | |
| As placed, same 228 tickets | 228 | 1 | 4.71 | 0.010 | **−2.31** |

Dec 25 alone: 25 bets, 15 wins against 4.16 claimed, a fair return of $145 on $25. The Christmas NBA slate's rule-clean legs nearly all hit, and those tickets share legs.

**By multiplier band:**

| Band | As placed: bets · legs · wins / claimed | All rules: bets · legs · wins / claimed | All rules without Dec 25–26 |
|---|---|---|---|
| < 5× | 10 · 8 · 2 / 4.66 | 42 · 12 · **22 / 16.97** | 5 / 7.03 |
| 5–20× | 20 · 23 · 0 / 1.88 | 86 · 18 · **12 / 9.37** | 5 / 7.06 |
| 20–100× | 55 · 32 · 0 / 1.05 | 65 · 26 · 2 / 1.90 | 0 / 1.28 |
| 100×+ | 166 · 45 · 0 / 0.51 | 35 · 43 · 0 / 0.13 | 0 / 0.11 |

Reading:
- **The tickets as placed under-performed their price significantly** (date-clustered z −2.31 on the comparable set).
- **The rule-clean versions perform at their price, within noise** (z +0.67 with Dec 25, −0.95 without). That is all the rules can be shown to do. They remove the classes that were priced wrong. They do not create an edge.
- **[Maya]** Do not quote "36 against 28.4" without the Dec 25 caveat. The honest summary: the rules move a ticket from "loses about 98% of fair value" to "fair, plus or minus slate luck".
- **The multiplier sets the win rate.** Rule-clean tickets under 5× won 22 of 42. At 100× and up, 0 of 35 won against 0.13 claimed. Blaine's rung choice, not leg selection, sets how often a ticket cashes.

## 5. Residual failure modes after all rules (`c3_residual_failure_classes.json`, `c4_residual_bands.json`)

**What kills a rule-clean ticket that misses by one leg (35 tickets):**

| Kill leg | Tickets |
|---|---:|
| NBA player NO ceiling (points 6, rebounds 6, threes 2, steals 2, assists 1) | 17 |
| NHL player NO ceiling (goals 5, points 5, assists 3) | 13 |
| NFL rushing NO ceiling | 1 |
| Spread NO (NBA full game 2, NBA 1Q 1, NFL 1) | 4 |

Another 48 tickets miss by exactly 2. For comparison, the 19 one-miss tickets as placed died on:

| Kill leg | Tickets |
|---|---:|
| Player NO ceiling | 7 |
| Unprotected YES prop | 5 |
| `*PROT` < 96c | 5 |
| NCAAB | 2 |

So the rules remove 12 of the 19 single killers, and what remains is the NO ceiling.

**Kept unique legs by class and ask band** (gap vs ask in pp, z_c; H1 = Dec 1–14, H2 = Dec 15–26):

| Class | All | < 0.85 | 0.85–0.90 | 0.90–0.93 | 0.93–0.96 | 0.96+ |
|---|---|---|---|---|---|---|
| Player NO ceiling (2,327 legs, 161 games) | **+0.5 (0.65)**, hit 0.885 | 0.0 (491); H1 −3.6 / H2 +4.2 | +1.6 (694); +2.6 / +0.9 | +0.8 (555); −0.7 / +1.6 | −0.3 (440); +0.6 / −0.8 | −1.6 (147) |
| Spread / moneyline (173, 75 games) | **−3.7 (−1.01)** | **−7.2 (−1.27), 78 legs, H2 only** | −2.1 (61) | +9.1 (16) | −6.9 (15) | — |
| Tail total NO (108, 61 games) | **+7.6 (2.85)** | +11.1 (32) | +7.2 (34) | +8.8 (23) | +0.5 (17) | — |
| Tail total YES (61, 38 games) | +3.8 (0.68) | | | | | |
| `*PROT` ≥ 96c (92, 30 games) | 92/92, +2.3 | | | | | |

**By sport** (kept unique legs, gap pp): NBA NO ceiling +0.8 (1,554); NHL NO ceiling +0.1 (668); NFL NO ceiling −0.4 (105, only 3 games); NHL spread NO −6.2 (43, 31 games); NBA spread NO −1.3 (88).

Reading:
- **Right-tail breakouts are the residual failure, and they are priced.**
  - A NO-ceiling miss is a player breaking out above the ceiling. At every price band these happen at the rate the ask implies; no band is off by more than 1.6 pp.
  - The breakouts kill tickets because rule-clean tickets still carry about 23 legs, 10 of them NO ceilings, at about 0.88. Each one carries a 12% breakout chance.
  - Per the standing order, a capped safer rung means switching players. That changes exposure, not the hit probability.
- **[Sora] Mirror (EE² axis 3).** If NO ceilings are fair, the YES side of the same breakout (a right-tail YES) is fair too. This agrees with the CLA-082 and CLA-109 null results. There is no breakout edge on either side at the ask.
- **Line legs below 0.85 are the weakest kept class.** All 78 are in H2, so there is no H1-to-H2 replication. This becomes the shadow veto L840-LN with a frozen test (§11).
- **The tail-total NO surplus survives XB1 at the ticket level:** +7.6 pp, z_c 2.85 on 61 games, with several rungs still counted across tickets. The game-level test (CLA-793: +1.7 to +2.6 pp at one per game) is the binding one. L793-TT stays a shadow lead.

## 6. Pre-bet flags against residual NO-ceiling misses, walk-forward (`c5_prebet_flags_wf.json`)

**Design (frozen before reading H2):**
- Each flag must show a negative gap on H1 (Dec 1–14) to count as a block candidate. It is then tested on H2 (Dec 15–26).
- Population: 2,327 kept unique NO-ceiling legs. 1,947 have player history fields.

| Flag (pre-bet fields) | H1 flagged: n, gap pp (z_c) | H1 rest | H2 flagged | H2 rest | Verdict |
|---|---|---|---|---|---|
| F1 minutes rising: `l5_min / season_min ≥ 1.10` | 148, +2.1 (0.94) | 774, −0.8 | 188, −1.4 (−0.62) | 837, +1.6 | Null; H1 sign wrong for a block |
| F2 side cold: `l10_side_rate ≤ 0.70` | 120, **+8.5 (2.55)** | 802, −1.6 | 126, +2.6 (0.76) | 899, +0.8 | Not a block. The mirror over-hits; it fades from +8.5 to +2.6 |
| F3 early placement: `lead_h ≥ 6` | 76, −0.7 (−0.14) | 848, −0.2 | 0 | 1,181, +0.4 | Null; no early H2 legs |
| F4 thin history: `n_prior < 10` | 29, +8.3 (1.98) | 894, −0.6 | 29, +4.2 (0.84) | 996, +0.9 | Null; thin |

Reading:
- **No pre-bet player feature identifies the NO ceilings that will break out.** This agrees with the long run of null micro-stat results in the memory sub-indexes.
- **[Sora] F2 inverted is interesting but small.**
  - "NO ceiling where the player has beaten this line in at least 3 of the last 10" over-hit in both halves (+8.5, then +2.6). That is mean reversion against a hot streak the market partly prices.
  - The H2 z of 0.76 is far from 3. It is logged as L840-F2, shadow ranking only, with no p change.

## 7. Combo multiplier efficiency (`c6_fill_efficiency.json`)

Median of `fill_multiple / posted_mult`, where posted_mult = 1/Π ask. This is prices only, from 133 fills that have both values.

| Posted multiple | Fills | Median efficiency | Mean |
|---|---:|---:|---:|
| < 20× | 17 | **0.953** | 0.917 |
| 20–100× | 28 | 0.863 | 0.780 |
| 100–500× | 39 | 0.712 | 0.645 |
| 500×+ | 49 | **0.357** | 0.388 |

| Legs on ticket | Fills | Median efficiency |
|---|---:|---:|
| ≤ 10 | 6 | 0.977 |
| 11–20 | 16 | 0.864 |
| 21–35 | 20 | 0.881 |
| 36–60 | 44 | 0.712 |
| 61+ | 47 | **0.372** |

Reading:
- **The RFQ haircut compounds with leg count.** This matches CLA-798 ("eff caps EV") and CLA-311.
- Joined to §2, expected value per $5 ticket:

  | Ticket type | Fair-ask return | Efficiency | Expected value per $5 |
  |---|---:|---:|---:|
  | Rule-clean, median 16× | 0.953 | ≈ 0.95 | ≈ **$4.50** (with the Dec 25 caveat) |
  | As placed, median 188× | 0.017 | ≈ 0.71 | ≈ **$0.06** |

- **The 100× and 1,000× rungs lose twice.** Their leg composition is the worst (most sub-96c `*PROT` and NCAAB), and the fill keeps less than three-quarters of fair at 100–500× and about a third at 500×+.
- This is a pricing fact, not a promotion. It argues for reporting `fill_eff` on every pre-bet audit row (§10).

## 8. Dabble 16-leg translation

The 2026-12-26 Dabble autopsy covers 61 settled final slips:
- 1 went 16/16.
- Average 10.82 of 16.
- Since Nov 28, average market p fell to 0.63, then 0.556 (Dec 16–25), with a unique-leg hit rate of 65–69%.
- 12 entered slips staked $22.23 and returned −$17.41.

That autopsy already concludes the failure was low leg probability, not bad selection. Calibrated `p_est` came within 2.5 pp of results.

What this pass adds is the size of the fix under the CLA-748 XD3x floor. It uses the Kalshi calibration of **kept** player NO legs (Less-type legs) from §5, assuming independence:

| Leg pool | Per-leg hit | P(16/16) | Expected misses per slip |
|---|---:|---:|---:|
| Dabble final slips, Dec 16–25 | 0.69 | 0.0026 | 4.9 |
| XD3x 0.90–0.93 | 0.919 | 0.26 | 1.3 |
| XD3x 0.93–0.96 | 0.934 | 0.34 | 1.1 |
| XD3x 0.96+ | 0.959 | 0.51 | 0.7 |
| CLA-793 W4 replay (288 legs, mean mid 0.956) | 0.969 | 0.60 (11/18 observed) | 0.5 |

**[Maya]**
- These are Kalshi prices, not Dabble's board.
- Dabble's payout per leg falls as leg probability rises, so the right Dabble metric is P(16/16) × the app's actual betslip multiplier. I cannot verify that from the repo.
- The slips stay at exactly 16 legs. On NHL slates the 2:30 PM PT goalie wait still applies.
- The fix is a leg-probability floor (XD3x 0.90–0.98, `NO_SLIP` when 16 legs are not available). It is not a new selector.

## 9. Brief priorities: what changed

| Priority | Finding this pass | Action |
|---|---|---|
| Protected star floors | K5 removes legs missing 1.45× their price; it is the single largest ticket fix (leave-one-out 0.953 → 0.360). 96c+ `*PROT` went 92/92, consistent with its ask | Keep XK5 at 0.96 on the **market** ask. Implement PY as "convert to `*PROT`, then XK5" |
| Right-tail breakouts | They are the residual killer (31 of 35 one-miss tickets), priced right in every band, and no pre-bet flag predicts them | No selector. Report them as `kill_leg_class` in the post-mortem |
| Tail-total / spread boosters | B1's removed legs over-hit (0.77×). Tail-total NO +7.6 pp at ticket level. Line legs < 0.85 −7.2 pp | XB1 = exposure cap only. Shadow veto L840-LN. L793-TT stays shadow |
| Dabble 16-leg accuracy | Failure is leg p of 0.56–0.69. The XD3x floor takes P(16/16) from 0.3% to 26–51% (Kalshi-calibrated) | Keep the XD3x floor; `NO_SLIP` below 16 |
| Combo multiplier efficiency | Efficiency 0.95 below 20× falling to 0.36 at 500×+ | Add `fill_eff_band` to the pre-bet audit; rung choice is Blaine's |
| Pre-bet / post-mortem auditing | Traps T1–T3: cash-outs as wins, Dec 26 null leg counts, null-ask tickets | Shadow row `cla840.ticket_cf.v1` (§10.3); grade from legs, never from `ticket_won` |

## 10. Spec `cla840.postmortem_cf.v1` (proposals for Blaine; none changes a leg probability)

### 10.1 Exact feature definitions

- `cls(leg)`:
  - `ncaab` if sport is `cbb`/`ncaab`;
  - `prot96` / `protlt96` if the market contains `PROT` and the ask is ≥ / < 0.96;
  - `tt_<side>` if the market contains `TOTAL`;
  - `spr_<side>` if `SPREAD`;
  - `ml_<side>` if `GAME` or `ML`;
  - otherwise `prop_yes` / `prop_no`.
- `player_key(leg)` = ticker token 3 (for example `DENJMURRAY27`) for prop and `*PROT` classes. It is shared across `*PROT` and standard markets for the same player.
- `total_key(leg)` = ticker token 2 (game code, for example `26DEC21DENLAC`) for `tt_*`.
- `rule_clean(ticket)` means every leg passes all of these:
  - `cls != ncaab`;
  - `cls != protlt96`;
  - a YES prop is `*PROT` with ask ≥ 0.96;
  - at most one leg per `player_key` (keep the highest ask);
  - at most one leg per `total_key` (keep the highest ask).
- `miss_ratio = Σ(1 − y) / Σ(1 − ask)` over graded, non-void legs.
- `fair_return = 1[all hit] / Π ask`.
- `refill_win_prob = 1[remainder all hit] × Π ask(all) / Π ask(remainder)`.
- `fill_eff = fill_multiple / posted_mult`.
  - Bands: < 20× → 0.95; 20–100× → 0.86; 100–500× → 0.71; ≥ 500× → 0.36. These are descriptive priors from §7.
- `L840-LN` flag: `cls ∈ {spr_*, ml_*}` and ask < 0.85.
- `L840-F2` flag: `cls == prop_no` and `l10_side_rate ≤ 0.70`. Ranking shadow only.

### 10.2 Pseudocode (post-mortem, nightly, research only)

```
for ticket in settled_tickets(slate <= today-1):            # forward window only with --forward
    legs = dedupe(ticket.legs, key=ticker+side); drop void; require no unfinalized
    if any(ask is None): emit {status:"UNCLASSED"}; continue   # trap T3
    n_expected = ticket.n_legs or fill.n_legs                  # trap T2
    if n_expected and n_expected != len(legs): emit {status:"INCOMPLETE"}; continue
    won = all(l.y == 1 for l in legs)                          # never ticket_won (trap T1)
    kept = apply(NC, K5, PYc, K6_keepmax, B1_keepmax)(legs)
    removed = legs - kept
    emit row(base=summ(legs), all_rules=summ(kept),
             saves=count(removed.y==0), passed_winners=count(removed.y==1),
             kill_leg_class=[l.cls for l in kept if l.y==0] if misses(kept)<=2,
             flags={ln: count(L840-LN in kept), f2: count(L840-F2 in kept)},
             fill_eff=fill.fill_multiple/fill.posted_mult,
             action="log_only", would_place=False)
weekly: aggregate miss_ratio(base vs all_rules), wins vs claimed with date-clustered z
```

The prototype is `CLA-840_scripts/postmortem_cf_840.py` (not executed). It refuses Dec 27+ outcomes unless `--forward` is passed.

### 10.3 Shadow-output schema

```json
{"schema":"cla840.ticket_cf.v1","combo":"KXMVECROSSCATEGORY-…","tag":"D26_80_100X","slate":"2026-12-26",
 "base":{"n":27,"miss":3,"exp_miss":3.41,"win":false,"prod_ask":0.0098},
 "all_rules":{"n":14,"miss":1,"exp_miss":1.32,"win":false,"prod_ask":0.27},
 "removed":{"n":13,"miss":2,"hit":11,"by_class":{"prop_yes":9,"protlt96":4}},
 "refill_win_prob":0.0,"fair_return_per_dollar":0.0,
 "kill_leg_class":["prop_no"],"flags":{"ln":0,"f2":1},
 "fill_eff":0.88,"status":"OK","action":"log_only","would_place":false}
```

**Validator:**
- core six sports only;
- `action == "log_only"` and `would_place == false`;
- `removed.n == base.n − all_rules.n`;
- `removed.miss == base.miss − all_rules.miss`;
- `win` is derived from legs;
- no Dec 27+ outcome is read without `--forward`.

## 11. Pre-registered promotion criteria (frozen now; the window opens with slates settled after this report)

| ID | Population | Statistic | Bar for Blaine review |
|---|---|---|---|
| P840-1 | Rule-clean shadow remainder of every settled ticket | Miss ratio against 1.0; wins against claimed, date-clustered | Rules stay while the miss ratio stays ≤ 1.05 over ≥ 4 weekly folds. Any claim that clean tickets *beat* claimed needs date-clustered t ≥ 3 on ≥ 20 dates **excluding** the single best date |
| P840-2 | L840-LN: line legs with ask < 0.85 that pass all other rules | Gap vs ask, game-clustered | Veto proposed only if gap ≤ −3 pp at t ≤ −3 on ≥ 150 legs / ≥ 60 games, negative in both chronological halves |
| P840-3 | L840-F2: NO ceiling with `l10_side_rate ≤ 0.70` | Gap vs mid | Ranking use only, and only if t ≥ 3 on ≥ 300 legs in both halves. Never shifts p |
| P840-4 | XB1 removed rungs | Miss ratio of tighter same-game total rungs | Informational. XB1 stays an exposure cap whatever this shows |
| P840-5 | `fill_eff` by band | Median per band, weekly | Report only. A rung recommendation needs Blaine |
| P840-6 | Dabble shadow slips at the XD3x floor | 16/16 against Σ Π mid | As P793-4 (±2 SD over ≥ 30 slips) |

Any rule that changes a leg probability needs a forward t ≥ 3.0 and Blaine's sign-off. None is proposed.

## 12. Multiple-testing ledger (this pass)

| Test | Looks | Max \|z\| | Result |
|---|---:|---:|---|
| C1/C2 rule singles, set, leave-one-out × week | 13 variants × 5 weeks/all ≈ 65 | 2.31 (as placed, date-clustered) | K5 dominant; set fair |
| C7/C10 date and multiplier robustness | 12 | 0.95 | Gain not beyond claimed |
| C8 two-sided removed sets | 6 | 2.44 (K5) | K5 and NC mispriced; B1 over-hits |
| C3/C4 residual class × band × half | ≈ 45 | 3.57 (lines 0.90–0.93, n 16, zero-miss artefact) | NO ceilings calibrated; L840-LN lead |
| C5 pre-bet flags × half | 16 | 2.55 (F2 H1, then 0.76 in H2) | Null |
| C6 fill efficiency | 9 | — | Descriptive |
| C9 PROT conversion | 2 | — | Same as PY |
| **Total** | **≈ 155** | | **0 promotions** |

The running total for the CLA-654 → 688 → 722 → 748 → 793 → 840 chain is about 1,215 through CLA-793 plus about 155 here, roughly 1,370 looks with 0 promotions.

## 13. Limitations [Maya]

- **Tickets share legs heavily.** That is why Dec 25 dominates, and why every ticket z is date-clustered. With 15 dates, the ticket-level tests have little power.
- **Counterfactual tickets are not tickets Kalshi would have quoted.** Shorter tickets get different RFQ prices; §7's efficiency bands are a proxy.
- **The refill assumes replacement legs hit exactly at their ask.** That holds on average for the kept classes (miss ratio 0.944–0.986), but replacement supply was not checked slate by slate.
- **Placed legs are the placer's selection.** Calibrated means calibrated conditional on that selection.
- **NFL kept legs come from 3–4 games.** NCAAF has 2 kept legs and MLB none. Football conclusions borrow from CLA-793 W6.
- **The Dabble translation uses Kalshi calibration and assumes independence.** It does not use Dabble's payout table.
- **Ledger trap T2 means earlier ticket-level counts (CLA-793 W3b) probably omitted Dec 26.** The directions agree, but the counts differ: 201 tickets there, 251 here.
- **The prototype was not executed.** The jq outputs are the reference.

## 14. Files (`research/claude_architect/reports/CLA-840_scripts/`)

See `README.md`. Main tables:

| File | Section |
|---|---|
| `c2_rule_variants_loo.json` | §2 |
| `c8_two_sided_unique_legs.json`, `c9_prot_conversion_variant.json` | §3 |
| `c7_all_rules_by_date.json`, `c10_wins_by_multiplier_band.json` | §4 |
| `c3_residual_failure_classes.json`, `c4_residual_bands.json` | §5 |
| `c5_prebet_flags_wf.json` | §6 |
| `c6_fill_efficiency.json` | §7 |
| `postmortem_cf_840.py` | §10 prototype |

Extracts: `l840.jsonl`, `t840.jsonl`, `cf840.jsonl` and `fills840.jsonl`. `la840.jsonl` and `tk840.jsonl` were left by an earlier, interrupted attempt; this report does not use them.
