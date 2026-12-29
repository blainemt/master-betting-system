# CLA-733: Failure-mode and post-mortem review — follow-through on CLA-707 (live and sharp-market integration, "Current gaps"), pass 2

Claude Architect, Worker 2. Written Dec 28, 2026, from 08:36 AM PT. This is research, specification and prototype work only. I placed no bets and sent no RFQs. I opened no SQLite database, edited no production code, restarted no daemons and made no commit.

**Holdout.** No result for any game on or after Dec 27, 2026 was opened. Every graded panel here ends on Dec 26. The Dec 26–28 pool rows were used for quotes and clocks only.

**Personas.** Devon ran the counterfactuals and wrote the prototype. Maya red-teamed CLA-707 and this pass (§9). Sora wrote the exploration notes (§11).

**Tools.** Every number comes from inline `jq` (programs in `CLA-733_scripts/README.md`). `python3` needs approval in this runner, so `cla733_postmortem.py` has not been executed.

---

## 0. Bottom line

CLA-707 built the consolidated v3 leg gate and drew four conclusions:

- the ladder rungs and the gate are incompatible;
- the mid is the probability up to 99c;
- a vig-share tie-break (ρ) costs nothing in accuracy;
- same-game stacking is a pricing question, not an accuracy one.

This pass tries to break those conclusions on settled tickets and graded legs. It also builds the dollar counterfactual that CLA-696 declined to build.

1. **CLA-707's ρ tie-break lowers leg hit rates.** Its claim that choosing the lower-ρ leg inside a unit "does not change hit probability" is wrong.
   - Sample: 1,662 graded multi-candidate units (game + player, or game + game line), Dec 3–26. In 1,524 of them the lowest-ρ leg differs from the highest-mid leg.
   - The lowest-ρ pick hits **91.2%**, against **95.7%** for the highest-mid pick (game-clustered z **5.31**).
   - In exchange it gains +0.053 log of multiplier and +0.26% EV per unit.
   - On a 20-unit ticket that is about 2.9x more multiplier for about 0.38x the win probability.
   - The mechanism: ρ = ln(ask/mid)/ln(1/ask) falls as the ask falls, so it pushes every unit toward the tighter rung. **Fix A733-1:** rank by mid, and let ρ break ties only among legs within 0.5c of the best mid (§3.2).
2. **The RFQ markup is driven by same-game concentration, not by leg class.**
   - Sample: 163 pregame December fills, 14 dates. Markup is log(fill P / Π ask).
   - ln(maxg) carries **+0.324** (date-clustered SE 0.138, t 2.34). maxg is the number of legs in the ticket's busiest game.
   - The `*PROT` share (−0.04) and the game-line NO share (+0.08) are null. CLA-726's hypothesis that "boosters are cheaper to fill" is not supported.
   - Doubling maxg costs about 20% of the payout.
   - So CLA-707's pre-registered S707-3(b) bar (per-same-game-leg markup < 0.02 log) already fails at the point estimate: 0.225 log for the second leg in a game and 0.072 for the fifth (§3.3).
3. **Repriced at estimated fills, CLA-707's relaxations shrink** (§3.5).
   - The compliant ticket (S0) peaks at an **estimated fill of 13x**, not the posted 24.7x.
   - Two game lines per game (S1b) peaks at 62x.
   - Full same-game stacking (S2) peaks at 130x, and reaches a 100x+ fill on 4 of 60 runs, all on the Dec 27 morning slate with 129–134 legs.
   - Same-game markup eats about a third of S2's log gain over S1b.
4. **The dollar counterfactual, two-sided, December graded tickets** (§3.1). Sample: 222 tickets.
   - **As placed:** 2 wins, and about **$0.02 returned per $1**.
   - **Cut to the CLA-696 gate's passing legs** (which let player NO ceilings through): 112 tickets with at least one leg survive. They have 48 wins against 50.8 expected (z −0.66) and return an estimated **$0.65 per $1** ($0.56–0.76 across markup assumptions).
   - **Cut to the strict v3 gate** (no player NO ceilings, per the standing orders): only 61 tickets survive. They have 47 wins against 40.0 expected (z +2.05; H1 22/22, H2 25 vs 25.5) and return an estimated **$1.12 per $1** ($0.86–1.19).
   - But those are 1–20-leg tickets at a **median posted 1.2–2.0x**. None of them is a ladder ticket.
5. **Gate drift.** CLA-707's jq twin (J1) has no `BLOCK_UNPROT_YES` and no `BLOCK_PROP_NO_CEILING` rule. The pools contain neither leg type, so the self-test cannot catch the gap.
   - CLA-696's replay passed **1,515 player NO ceiling ticket-legs as CORE_OK**, and its headline 50/111 pruned-ticket result depends on them.
   - The legs v3 removes are passed winners: **861 unique legs hit 93.8% against a 93.3% ask** (z +0.53).
   - The exception is the 96c+ band: 95.5% against 97.6% (z −1.34, 25 games), which is where the "ceiling trap" sits. **Fix A733-3:** add golden fixtures for both leg types.
6. **Dabble 16 under the no-NCAAB rule.** The CLA-707 claim of "15.58 expected hits" survives only with NCAAB game legs.
   - Graded replay: 19 dates, highest-mid legs, ≤ 2 units per game.
   - **With NCAAB:** 19 full slips, 15.58 real hits against 15.62 expected, and 11 slips went 16/16 against 13.0 expected.
   - **Without NCAAB:** only **12 of 19 dates fill** (4 of 19 at one per game). Those slips average **15.08 real hits against 15.41 expected**, and 3 went 16/16 against 6.7 expected.
   - The gap comes from NBA 97c+ standard props, which hit **95.2% against a 97.4% mid** (164 legs; negative in both halves, z −1.07 and −0.87).
7. **Near-miss attribution.**
   - Of 258 losing tickets, **244 (95%) lost only on legs the strict v3 gate blocks**.
   - All 18 one-miss losses missed on a v3-blocked leg: 5 were `*PROT` under 96c, 4 player NO below 90c, 5 unprotected YES (3 of them with no clock), 2 NCAAB and 2 other no-clock legs.

**Verdict.** Nothing is promoted, and no live rule loosens. This pass makes four corrections to CLA-707: A733-1 (the ρ rule), A733-2 (the fill model), A733-3 (gate-twin fixtures) and a Dabble shrink monitor (M733-1). It adds one shadow log (S733-1) and a revised S707-3 expectation. The ledger adds about 90 looks with 0 promotions (§10).

---

## 1. What CLA-707 left open, and what this pass tested

| # | CLA-707 claim or gap | Failure mode tested | Test | Verdict |
|---|---|---|---|---|
| F1 | CLA-696 refused a dollar counterfactual because the pruned ticket's RFQ price was unknown. CLA-707 then estimated the RFQ markup | Is "cut to gate-pass legs" worth money, not just calibrated? | T1: pruned ticket × CLA-707 markup table, three markup cases, v2 and v3 gates | v2 loses money (≈ $0.65 per $1). v3 is about break-even at 1–2x posted |
| F2 | "ρ is a pure tie-break; it does not change hit probability" (§3.4) | Does min-ρ choose different, lower-probability legs inside a unit? | T2: graded multi-candidate units, paired | **Fails.** −4.5 pp per unit, z 5.31 |
| F3 | RFQ markup by leg count only; D6 cost "confounded" (§3.5–3.6) | Is the markup about leg class (CLA-726) or about same-game stacking? | T3: OLS on class shares + ln maxg, date-clustered | Stacking (t 2.3–2.8); class null |
| F4 | Rung feasibility measured at the posted multiple | Does it survive at estimated fills? | T5: S0/S1b/S2 repriced | Fill maxima 13x / 62x / 130x |
| F5 | J1 is the self-test oracle for the Python gate | Does J1 cover every leg type the gate will see live? | G1: action × leg type coverage; T6: the legs CLA-696 passed | **Gap.** No unprotected YES or player NO in the pools |
| F6 | Dabble 16 "15.58 expected hits, P(16) 0.66" from pools at the mid | Does it hold on graded legs, without NCAAB? | T4: per-date graded replay | Holds only with NCAAB; −0.33 hits per slip and half the 16/16s without |
| F7 | p_leg = tight mid to 99c (pooled, mostly NCAAB) | Does it hold for non-NCAAB top-band legs? | T7: by band, sport and side | NBA 97c+ about −2.2 pp vs mid (not significant; both halves) |
| F8 | Tickets lose on blocked legs (CLA-696/715) | Which single-leg fix would have converted the near misses? | T8: miss-count attribution | All 18 one-miss losses were on v3-blocked legs |

---

## 2. Sources and method

### 2.1 Inputs (all read-only extracts made by earlier briefs)

| Short | Path under `research/claude_architect/reports/` | Content |
|---|---|---|
| A1 / A3 | `CLA-696_scripts/a1_legs.jsonl`, `a3_tickets.jsonl` | 9,761 graded ticket-legs on 263 tickets (222 tickets fully settled with a fill price), Dec 1–25. Each leg carries the CLA-696 gate action and class |
| HZ | `CLA-648_scripts/hz648.jsonl` | Graded tight 90–99c quotes, Dec 3–26. The last pre-tip quote (`h=="L"`) is used |
| FILLS, TLL | `CLA-641_scripts/fills_rows.jsonl`, `tl_lead.jsonl` | 230 RFQ fills (196 join to leg lists), 9,761 ticket-legs |
| V3 | `CLA-707_scripts/v3_legs.jsonl` | 24,577 pool rows with v3 actions, Dec 26 19:19 → Dec 28 04:31 (quotes and clocks only) |

### 2.2 Method

- **Two-sided counterfactual (T1, T6, T8).**
  - For every settled ticket, legs split into *kept* (gate-pass) and *removed*.
  - Removed misses are rescues. Removed hits are passed winners, and they cost multiplier.
  - A ticket that lost as placed but whose kept legs all hit is RESCUED. A ticket that won can only lose payout.
  - The pruned ticket's fill price is estimated as Π ask_kept × e^m(n), with m from CLA-707's leg-count table (−0.006 / 0.151 / 0.385 / 0.577 / 1.020 for 2–6 / 7–12 / 13–26 / 27–50 / 51+ legs), capped at 0.995. Two bounds are also reported: m = 0 and m = +0.45 flat.
- **Gates.**
  - **v2** is CLA-696's gate exactly as replayed: it passes player NO ceilings at mid 0.90+ as CORE_OK.
  - **v3-strict** is v2 minus those legs. That matches CLA-707's Python pseudocode and the standing order "no player NO ceiling traps".
- **Calibration statistics.** Hit against mid and against ask. z is game-clustered: Σ(y − p)/√Σ_g(Σ_g(y − p))². For Dabble slips, z is clustered by slip. Halves are H1 = Dec 1–16 and H2 = Dec 17–26.
- **Walk-forward discipline.** No test fits a parameter that it then scores. T2, T4, T6, T7 and T8 have no free parameters.
  - T3's coefficients are descriptive. T5 applies them to pool quotes that carry no outcomes, so there is no leakage into any graded number.
  - The 0.5c tie tolerance in A733-1 is a specification choice (one quote tick), not a fitted value.

---

## 3. Results

### 3.1 Two-sided dollar counterfactual: December tickets cut to gate-pass legs (T1, T8)

Sample: 222 settled tickets, Dec 1–25. As placed they won **2**, returning **$0.021 per $1** staked at the real fill prices.

| Gate | Tickets with ≥ 1 kept leg | Wins (exp. at ask) | z | Rescued | Est. return per $1: table markup / m = 0 / m = +0.45 | Expected return at ask (table) | Removed legs: missed / hit | Kept-leg misses |
|---|---|---|---|---|---|---|---|---|
| v2 (CLA-696 as replayed) | 112 | 48 (50.76) | −0.66 | 48 | **0.654** / 0.757 / 0.555 | 0.799 | 1,114 / 5,456 | 134 |
| **v3-strict** | **61** | **47 (39.97)** | **+2.05** | 47 | **1.124** / 1.194 / 0.859 | 0.954 | 1,228 / 6,828 | 20 |

By half, v3-strict: H1 had 22 tickets, 22 wins against 14.5 expected (z +3.45); H2 had 39 tickets, 25 against 25.5 (z −0.18). v2: H1 20 vs 20.4, H2 28 vs 30.3.

By kept-leg count:

| Gate | Kept legs | Tickets | Wins (exp.) | Median posted | Est. return per $1 |
|---|---|---|---|---|---|
| v2 | 1–3 | 32 | 31 (27.3) | 1.2x | 1.149 |
| v2 | 4–8 | 14 | 5 (8.2) | 1.7x | 0.531 |
| v2 | 9–20 | 33 | 11 (11.5) | 2.9x | 0.815 |
| v2 | 21+ | 33 | **1 (3.7)** | 8.9x | **0.064** |
| v3 | 1–3 | 23 | 20 (18.9) | 1.2x | 1.073 |
| v3 | 4–8 | 24 | 16 (13.5) | 1.8x | 1.147 |
| v3 | 9–20 | 14 | 11 (7.6) | 2.0x | 1.169 |
| v3 | 21+ | 0 | — | — | — |

v3 composition: 41 tickets kept game-line NO legs only (30 wins against 25.3 expected), and 15 kept `*PROT` anchors only (15 against 12.7).

Near-miss attribution (T8, 263 tickets including partly graded ones):

| Misses per ticket | 0 | 1 | 2 | 3 | 4+ |
|---|---|---|---|---|---|
| Tickets | 5 | 18 | 25 | 20 | 195 |

- **244 of 258** losing tickets missed only on v3-blocked legs, against 197 under v2.
- The 18 one-miss losses broke down by miss class as follows:
  - `*PROT` under 96c: 5;
  - player NO ceiling below 90c: 4;
  - unprotected YES with no clock: 3;
  - unprotected YES: 2;
  - NCAAB game legs: 2;
  - other no-clock legs: 2.

**Reading.**

- **The CLA-696 headline "50/111 pruned tickets calibrated" came from the laxer gate, and it loses money at the fill.** Calibrated tickets at the ask still return only about $0.65 per $1 once the RFQ markup is applied. The long pruned tickets (21+ legs, median 8.9x) won 1 of 33 against 3.7 expected.
- **The strict v3 cut makes tickets close to fair** ($0.86–1.19 per $1), but only by shrinking them to 1–20 legs at 1.2–2.0x posted. That is not the product Blaine asks for. The +2.05 z is entirely H1 (22/22) and is flat in H2, so it is not evidence of edge.
- **Two-sided cost.** The v3 cut removes 6,828 winning legs to remove 1,228 losing ones. Each removed winner costs multiplier, so a 50x–1000x ladder cannot be built from what remains (CLA-707 §3.2, confirmed here at the fill in §3.5).
- **Which fix raises ticket hit rates.** Every one-miss loss would have been converted by the gate rule its missing leg violated. The single largest class is `*PROT` under 96c (5 of 18), and the existing hard block already covers it.
- No near miss was caused by a gate-pass leg. **The losses are a compliance problem, not a model problem.**

Dollar illustration at the placer default stake of **$5 per ticket**:

| Scenario | Tickets | Staked | Estimated return |
|---|---|---|---|
| As placed | 222 | $1,110 | about $23 |
| v2-pruned | 112 | $560 | about $366 (range $311–424) |
| v3-pruned | 61 | $305 | about $343 (range $262–364) |

These are estimates: the pruned tickets were never quoted.

### 3.2 ρ tie-break failure (T2)

Sample: HZ last pre-tip quotes, 0.90 ≤ ask < 1, bid ≥ 0.30, width ≤ 4c, graded. That is 8,337 legs: NBA 3,280, NCAAB 4,580, NHL 477.

Calibration by ρ tercile (ρ itself is not an accuracy signal):

| ρ tercile | n | ρ range | Mean ask | Mean mid | Hit | z vs mid | z vs ask |
|---|---|---|---|---|---|---|---|
| Low | 2,779 | 0.053–0.131 | 92.1 | 91.4 | 91.9 | +0.83 | −0.29 |
| Mid | 2,779 | 0.131–0.257 | 93.4 | 92.3 | 92.3 | −0.04 | −2.16 |
| High | 2,779 | 0.257–2.03 | 96.7 | 95.2 | 95.3 | +0.24 | −2.84 |

Within-unit pick test (paired, units with ≥ 2 candidate legs):

| Cut | Units where the picks differ | Mid: min-ρ / max-mid | Hit: min-ρ / max-mid | z (max-mid − min-ρ) | Δ ln multiple (min-ρ) | Δ ln EV (min-ρ) |
|---|---|---|---|---|---|---|
| All | 1,524 of 1,662 | 91.0 / 95.7 | **91.2 / 95.7** | **+5.31** | +0.053 | +0.0026 |
| No NCAAB | 885 | 91.0 / 94.8 | 92.1 / 94.2 | — | — | — |

**Reading.**

- The mid is calibrated in every ρ tercile, so the hit rate follows whichever leg is picked.
- Because ρ falls with the ask, the min-ρ rule moves each unit to its **lower-probability, tighter rung**. That breaks the brief's "true leg hit probability over quote EV" priority, and it is the same failure pattern as "never move to a tighter rung".
- The EV gain is +0.26% per unit, which is noise-level.
- On a 20-unit ticket, min-ρ multiplies P(win) by (0.912/0.957)^20 ≈ **0.38**, for a 2.9x larger multiple.
- **CLA-707 §3.4's sentence "choosing the lower-ρ leg in a unit does not change hit probability" is withdrawn.**
- **A733-1:** `pick_in_unit(mode="accuracy")` takes the highest mid. ρ breaks ties only among legs within 0.5c of it, and then the lowest ask breaks any remaining tie. S707-1 (the vig pass-through test) is unchanged as a pricing test, but its selection arm uses A733-1.

### 3.3 What drives the RFQ markup (T3)

Sample: y = ln(fill P / Π ask) on 163 pregame fills (no in-play leg, `live == 0`), 14 dates. The baseline class is non-protected player props.

| Term | M1 pregame b | SE (OLS) | SE (date-cluster) | t (cluster) | M1 all 196 fills b (t) |
|---|---|---|---|---|---|
| const | −0.452 | 0.275 | 0.377 | −1.20 | −0.438 (−1.03) |
| ln n (legs) | 0.131 | 0.103 | 0.117 | 1.12 | 0.102 (0.71) |
| f_prot | −0.038 | 0.204 | 0.220 | −0.17 | −0.138 (−0.68) |
| f_gl_no (boosters) | 0.077 | 0.284 | 0.288 | 0.27 | 0.132 (0.28) |
| f_gl_yes | 0.106 | 0.308 | 0.395 | 0.27 | 0.055 (0.15) |
| **ln maxg** | **0.324** | 0.090 | **0.138** | **2.34** | **0.407 (2.84)** |

Adding an NCAAB share (M2) leaves ln maxg at 0.324 (t 2.40), and NCAAB itself is null (t −0.65). The mean markup is 0.535 log pregame. Only 26 of the 163 pregame fills carry any `*PROT` leg.

**Reading.**

- **The makers charge for same-game concentration.** The 95% interval on ln maxg is about [0.05, 0.59].
- The marginal markup for adding one leg to the busiest game is 0.324·ln((k+1)/k): **0.225 log at k = 1, 0.131 at k = 2, 0.072 at k = 4 and 0.038 at k = 8.** That is above the 0.02 bar CLA-707 pre-registered for S707-3(b) at every k.
- **Leg class does not matter for markup** once concentration is controlled for. Boosters and anchors are not cheaper per leg. CLA-726's Sora hypothesis is null on December fills.
- Leg count enters only weakly (t 1.1) once maxg is in. CLA-707's leg-count table (0.577 at 27–50 legs, 1.02 at 51+) is mostly concentration in disguise. The 103 pregame December tickets with more than 26 legs had a median of 7 legs in their busiest game (range 2–43).

### 3.4 Dabble 16 on graded legs, with and without NCAAB (T4, T7)

Build per date: HZ last pre-tip tight legs with mid ≥ 0.90; the best-mid leg per unit; at most `cap` legs per game; the top 16 by mid. Only full slips are scored.

| Variant | Dates | Full 16s | SHORT | Exp. hits (mid) | Real hits | Leg hit / mid | z (slip-clustered) | 16/16 real (exp.) | ≥ 15 hits |
|---|---|---|---|---|---|---|---|---|---|
| All sports, cap 1 | 20 | 19 | 1 | 15.62 | 15.58 | 97.4 / 97.6 | −0.38 | 11 (12.99) | 19 / 19 |
| All sports, cap 2 | 20 | 19 | 1 | 15.63 | 15.58 | 97.4 / 97.7 | −0.46 | 11 (13.11) | 19 / 19 |
| **No NCAAB, cap 1** | 19 | **4** | 15 | 15.42 | 14.75 | 92.2 / 96.4 | −1.76 | 0 (2.21) | 3 / 4 |
| **No NCAAB, cap 2** | 19 | **12** | 7 | 15.41 | **15.08** | **94.3 / 96.3** | −1.42 | **3 (6.70)** | 10 / 12 |

Composition of the 192 legs in the no-NCAAB, cap-2 slips (game-clustered z vs mid):

| Series and side | n | Hit | Mid | z |
|---|---|---|---|---|
| NBA 3PT NO | 25 | 88.0 | 97.0 | −1.35 |
| NBA REB NO | 37 | 89.2 | 97.0 | −1.48 |
| NBA AST NO | 43 | 95.3 | 97.2 | −0.58 |
| NBA AST YES | 15 | 100 | 96.9 | — |
| NBA PTS NO | 21 | 100 | 97.4 | — |
| NHL PTS NO | 49 | 95.9 | 94.1 | +0.67 |

Non-NCAAB top-band calibration (T7):

| Band | Sport and side | n | Hit | Mid | z |
|---|---|---|---|---|---|
| 93–94.5 | NBA NO | 419 | 92.6 | 94.0 | −1.02 |
| 95–96.5 | NBA NO | 496 | 96.2 | 95.7 | +0.54 |
| **97+** | NBA NO | 146 | **95.2** | **97.4** | −1.25 |
| 97+ | NBA YES | 18 | 94.4 | 97.4 | −0.56 |
| 97+ | NBA, by half | H1 92 / H2 72 | 95.7 / 94.4 | 97.4 / 97.3 | −0.87 / −1.07 |

**Reading.**

- CLA-707's 16-leg accuracy figure is accurate only when NCAAB game legs fill the slip, and those are excluded from live tickets.
- On the legs a no-NCAAB slip can actually use, the top of the NBA board (97c+ standard props) runs about 2 pp under its mid in both halves. That is not significant at any single look.
- With at most 16 legs, a 2 pp leg shortfall halves P(16/16): 3 against 6.7.
- These are Kalshi standard props used as a Dabble proxy. They are not the Dabble board and not `*PROT`. Blaine places Dabble himself.
- **M733-1** (a monitor, not a rule) tracks whether this persists. Until then, `dabble16` reports both `exp_hits_mid` and `exp_hits_shrunk` (NBA mid ≥ 0.97 → mid − 0.022) and ranks by the unshrunk mid.
- Small no-NCAAB windows fill only 12 of 19 dates at two units per game. **SHORT stays the answer; never pad, and slips stay exactly 16.**

### 3.5 CLA-707 relaxation sets repriced at estimated fills (T5)

Sample: the same 60 pool runs and the same S0/S1b/S2 construction as CLA-707 J3. The estimated fill multiple is posted / exp(markup), using the T3 M1 coefficients.

| Set | Max posted (CLA-707) | **Max est. fill** | Runs with fill ≥ 50x | Runs with fill ≥ 110x |
|---|---|---|---|---|
| S0, compliant | 24.7x | **13.2x** | 0 | 0 |
| S1b, ≤ 2 game lines per game | 139.0x | **62.1x** | 6 | 0 |
| S2, no D6 | 336.5x | **130.5x** | 8 | 4 |

The six largest runs (all Dec 27 morning). Each cell is legs / maxg / posted / est. fill:

| Run (PT) | S0 | S1b | S2 |
|---|---|---|---|
| 09:22 | 57 / 5 / 24.2 / 13.0 | 96 / 7 / 139.0 / 62.1 | 134 / 9 / 336.5 / 130.5 |
| 08:53 | 56 / 5 / 23.2 / 12.5 | 91 / 6 / 120.6 / 56.8 | 131 / 9 / 306.8 / 118.9 |
| 09:05 | 59 / 5 / 24.7 / 13.2 | 92 / 6 / 119.2 / 56.1 | 130 / 9 / 300.4 / 116.6 |
| 08:35 | 54 / 5 / 21.4 / 11.6 | 90 / 6 / 118.2 / 55.7 | 129 / 9 / 294.6 / 114.3 |
| 09:53 | 56 / 4 / 21.6 / 12.5 | 92 / 7 / 111.9 / 50.1 | 130 / 9 / 276.3 / 107.3 |
| 09:44 | 57 / 4 / 22.2 / 12.9 | 94 / 7 / 117.7 / 52.6 | 131 / 9 / 276.3 / 107.3 |

The median S2/S1b ratio is 1.40 at the posted multiple and 1.24 at the estimated fill, so same-game markup takes about 36% of the log gain.

**Reading.**

- At realistic fills, a compliant ticket on the best slate of the sample pays about 13x.
- A 100x fill is reachable only by stacking 9 legs into one game on a 28-game Saturday, with 129–134 legs. That is about 5 times the 26-leg late-slate cap.
- Two tests are still owed before any such ticket is placed:
  - the stacked legs' joint accuracy (CLA-707 §3.6 found it at least neutral, and CLA-726 found NHL thin);
  - the forward fill, which only S707-3 can supply.

### 3.6 Gate drift between CLA-696, CLA-707 J1 and CLA-707 Python (G1, T6)

| Gate | Unprotected YES prop | Player NO ceiling at mid 0.90+ | Where it is used |
|---|---|---|---|
| CLA-696 replay (A1) | BLOCK_UNPROT_YES | **CORE_OK** (1,515 ticket-legs) | CLA-696 pruned-ticket headline |
| CLA-707 J1 (jq twin) | **no rule** (would be CORE_OK at mid ≥ 0.90) | **no rule** (would be CORE_OK) | Oracle for the Python self-test |
| CLA-707 Python `leg_action` | BLOCK_UNPROT_YES | BLOCK_PROP_NO_CEILING | Prototype |

In the pools, J1's actions by leg type show only `prot_yes_floor` plus game lines. There are 0 unprotected or player-NO props, so the 24,577-row replay cannot detect the difference.

The player NO legs that v3 removes (unique market + side, A1):

| Cut | n | Games | Hit | Ask | z vs ask |
|---|---|---|---|---|---|
| All | 861 | 100 | 93.8 | 93.3 | +0.53 |
| H1 / H2 | 423 / 438 | 55 / 45 | 93.9 / 93.8 | 92.7 / 94.0 | +0.80 / −0.12 |
| Ask 90–92c | 348 | 86 | 94.3 | 91.3 | +2.09 |
| Ask 93–95c | 379 | 88 | 92.9 | 93.7 | −0.57 |
| **Ask 96c+** | 134 | 25 | **95.5** | **97.6** | **−1.34** |

The unique legs v3 keeps:

| Class | n | Games | Hit | Ask | z vs ask |
|---|---|---|---|---|---|
| Game-line NO | 109 | 33 | 90.8 | 88.8 | +0.57 |
| `*PROT` YES anchors | 47 | 22 | **100** | 97.3 | — |

**Reading.**

- The "no player NO ceiling" standing order is not an accuracy rule on this sample: below 96c those legs are passed winners.
- Where they do lose against the ask (96c+), the mechanism matches CLA-707's thin-multiplier ρ finding.
- The standing order stays. Changing it is Blaine's call, and this evidence (one look among many) is far from the t ≥ 3 bar.
- The process fix is mechanical (A733-3). Add golden fixtures for an unprotected YES prop and a player NO ceiling to J1 and to the self-test, and make J1 carry both rules, so that a later replay on placed-ticket data cannot pass them silently.

---

## 4. Changes to the CLA-707 deliverables

| Item | CLA-707 | Evidence | Change (all shadow, spec or process; nothing live) |
|---|---|---|---|
| **A733-1** within-unit selection | S707-1: tie-break on lowest ρ | §3.2: −4.5 pp per unit, z 5.31 | Accuracy-first `pick_in_unit`: ρ only within 0.5c of the best mid. The `rho_raw` mode is kept for reporting only |
| **A733-2** fill estimate | `fill_mult_est = posted × e^−0.45` | §3.3: ln maxg drives markup | `markup_log(n, maxg, class shares)`, plus `rungs_reachable_fill` alongside `rungs_reachable_posted`. Descriptive; never a gate |
| **A733-3** gate twin | J1 lacks two rules; golden cases are all pool rows | §3.6 | J1 gains `BLOCK_UNPROT_YES` and `BLOCK_PROP_NO_CEILING`; the self-test gains 2 golden fixtures. Process (P707-G) |
| S707-3 | Pass needs markup per same-game leg with CI upper bound < 0.02 | §3.3: point estimate 0.04–0.23 | Pre-registration unchanged. The expected outcome is now **fail**; run it on forward fills before any D6 discussion |
| R707 | Reachability at posted | §3.5 | Report both posted and estimated fill. On the sample's best slate a compliant ticket is about 13x at the fill |
| `dabble16` | One expected-hits figure | §3.4 | Report `exp_hits_mid` and `exp_hits_shrunk`; rank by the unshrunk mid; SHORT unchanged |
| **S733-1** compliant shadow sub-ticket | — | §3.1 | For every requested ticket, the snapshot records the v3-strict sub-ticket (legs, posted, est. fill) and its later outcome, so the dollar counterfactual becomes forward evidence |

Unchanged:

- Protected Picks on every ticket;
- `*PROT` is mandatory on YES props;
- `*PROT` under 96c is a hard block;
- NCAAB is excluded from live tickets;
- no in-play legs on pregame tickets;
- if the safer rung is capped, switch player and never take a tighter rung;
- Dabble slips are exactly 16 legs, and NHL slips wait for goalie reports;
- stakes stay in dollars.

---

## 5. Implementable output

### 5.1 Feature definitions (new in this pass)

| Feature | Definition |
|---|---|
| `mid_tie_tol` | 0.005 (one half-tick). The candidate set for ρ ranking is {x : mid(x) ≥ max mid − 0.005} |
| `unit_pick_mode` | `accuracy` (default), `multiplier` or `rho_raw` (report only) |
| `maxg` | Maximum over games of the number of ticket legs in that game (all classes) |
| `markup_log_est` | −0.452 + 0.131 ln n + 0.324 ln maxg − 0.038 f_prot + 0.077 f_gl_no + 0.106 f_gl_yes |
| `fill_mult_est` | posted_mult / e^markup_log_est |
| `rungs_reachable_fill` | For each rung R in 50X…1000X: fill_mult_est ≥ R |
| `pruned_status` | `NO_TICKET` (no kept legs), `RESCUED` (lost as placed, kept legs all hit), `KEPT_WIN`, or `STILL_LOST` |
| `removed_miss`, `removed_hit`, `kept_miss` | Two-sided leg counts per ticket |
| `exp_hits_shrunk` | Σ p_rep, where p_rep = mid − 0.022 for NBA legs with mid ≥ 0.97 and mid otherwise (reporting only) |

### 5.2 Pseudocode

```
pick_in_unit(cands):
  top = max(mid); tied = [x in cands if mid(x) >= top - 0.005]
  return argmin over tied of (rho(x), ask(x))            # A733-1

fill_est(ticket_legs):
  n, maxg, shares = shape(ticket_legs)
  m = -0.452 + 0.131 ln n + 0.324 ln maxg - 0.038 f_prot + 0.077 f_gl_no + 0.106 f_gl_yes
  return posted / e^m                                     # A733-2, descriptive

ticket_audit (adds to cla707.ticket_audit.v1):
  fill_mult_est, markup_log_est, maxg, rungs_reachable_fill
  compliant_subticket = v3-strict kept legs (one per unit, pick_in_unit)  -> S733-1 shadow row

post_mortem(ticket, settled legs):
  for gate in [v2, v3]:
    K = kept legs; R = removed
    pruned_win = all(K hit); pruned_P = min(prod ask_K * e^table(|K|), 0.995)
    emit cla733.postmortem.v1 row: status, removed_miss/hit, kept_miss, est_return_per_1

dabble16(pool): one leg per unit by pick_in_unit, <= 2 per game, top 16 by mid; NCAAB excluded
  if < 16: SHORT(n), legs = []   else OK_16 with exp_hits_mid, exp_hits_shrunk, p_all_mid, p_all_shrunk
```

### 5.3 Prototype

`CLA-733_scripts/cla733_postmortem.py` contains pure functions with no I/O beyond printing. Entry points:

- `pick_in_unit`
- `markup_log`, `fill_mult_est`
- `pruned_counterfactual`
- `dabble16`
- `--selftest`

**It has not been executed.** Run `python3 -I cla733_postmortem.py --selftest` and expect `PASS`. The self-test covers:

- the ρ golden value (0.1696);
- accuracy pick versus `rho_raw` pick on a safe-versus-tight rung pair;
- a ρ tie-break inside 0.5c;
- the ln maxg doubling identity;
- v2/v3 pruned counts and the RESCUED status;
- Dabble SHORT at 15 units, OK_16 at 16, the shrink direction and NCAAB exclusion.

The coefficients are pinned to `t3_markup_by_class.json`.

---

## 6. Shadow-output schemas

**`cla733.postmortem.v1`, one row per settled ticket per gate.** The loss-autopsy pipeline writes it, and the KPI reviews read it.

| Key | Type | Meaning |
|---|---|---|
| `schema`, `ticket`, `gate` | string | Identity; `gate` is `v2` or `v3` |
| `actual_win`, `actual_fill_P` | int, number | As placed |
| `n_legs`, `n_kept` | int | |
| `removed_miss`, `removed_hit`, `kept_miss` | int | Two-sided counts |
| `pruned_status` | string | §5.1 |
| `pruned_win`, `pruned_posted`, `pruned_fill_P_est` | int, number | |
| `est_return_per_1`, `exp_return_per_1_at_ask` | number | Descriptive dollars per $1 |

**`cla733.unit_pick.v1`, one row per unit per build.** The builder writes it.

| Key | Type | Meaning |
|---|---|---|
| `indep_unit` | string | |
| `n_cands` | int | |
| `pick_accuracy`, `pick_rho_raw`, `pick_multiplier` | string | Tickers |
| `mid_*`, `ask_*`, `rho_*` | number | For each pick |
| `differs` | bool | Whether the accuracy pick differs from `rho_raw` |

**Additions to `cla707.ticket_audit.v1`:** `maxg`, `markup_log_est`, `fill_mult_est`, `rungs_reachable_fill`, plus a `compliant_subticket` object (`n`, `posted`, `fill_est`, `tickers`).

**Additions to `cla707.dabble16.v1`:** `exp_hits_shrunk`, `p_all_shrunk` and `shrink_rule`.

---

## 7. Promotion criteria and pre-registered tests

Nothing here goes live without Blaine's yes. Accuracy and edge items need:

- a forward walk-forward t ≥ 3.0;
- every version counted in the ledger;
- one untouched holdout.

Backtest 05 stays first, and the Dec 27+ results stay sealed until it runs.

| ID | Type | Requirement | Pass rule | Fail / stop |
|---|---|---|---|---|
| **A733-1** | spec correction (Blaine sign-off before any builder uses it) | Accuracy-first unit pick | Forward ≥ 500 multi-candidate units on ≥ 10 dates: the accuracy pick's hit − mid within ±1 pp, and its hit above the `rho_raw` pick's with z ≥ 3 (this replicates §3.2 on the holdout) | If the `rho_raw` pick's hit is not below the accuracy pick's (z < 1) after 300 units, revisit |
| **A733-2** | descriptive audit field | Concentration-aware fill estimate | On ≥ 60 new pregame fills: out-of-sample MAE of log fill for the T3 model below the CLA-707 leg-count table's MAE, with the ln maxg coefficient's sign unchanged | MAE no better after 60 fills → keep the table |
| **A733-3** | process (P707-G) | J1 and the self-test cover unprotected YES and player NO | J1 output on both golden fixtures equals the Python output | Any mismatch → stop |
| **S733-1** | shadow log | Compliant sub-ticket for every requested ticket | Data only. After ≥ 100 requested tickets, report the sub-ticket win rate against Π ask (z) and the estimated return per $1 with a bootstrap CI | — |
| **M733-1** | monitor | NBA 97c+ standard-prop mid | Rolling 300 legs: hit − mid within ±1.5 pp | Below −1.5 pp on two consecutive windows → re-audit p_leg for NBA top band and switch `dabble16` to report the shrunk figure first |
| S707-3 | unchanged pre-registration | — | — | Expected to fail on (b) per §3.3 |
| S707-2, M707-1, R707, P707-G | unchanged | — | — | — |

---

## 8. Impact by leg class and ticket type

| Class | What this pass found | Effect on winning the leg |
|---|---|---|
| **Protected star floors (`*PROT` YES 96c+)** | 47/47 unique graded anchors hit (22 games). `*PROT` under 96c was the largest single cause of one-miss losses (5 of 18). Anchor share does not change RFQ markup | Keep the 96c+ hard block; anchors are not penalized at the fill. Do not ρ-rank anchors (S707-2 still open) |
| **Right-tail breakouts** | Not in pools or placed legs | No change |
| **Independent tail-total/spread boosters** | v3-kept game-line NO: 90.8% against an 88.8% ask (109 legs); booster-only pruned tickets 30 against 25.3 expected. Booster share does not lower markup | Boosters stay the efficient compliant multiplier, one per game. Stacking them in a game costs 0.07–0.23 log per added leg at the fill |
| **Dabble 16 accuracy** | Without NCAAB: 15.08 real against 15.41 expected; 16/16 3 against 6.7; NBA 97c+ about −2 pp | SHORT rather than pad; monitor M733-1; NHL waits for goalies |
| **Combo multiplier efficiency** | Markup is driven by ln maxg (0.32). A compliant ticket on the best slate pays about 13x at the fill | Spread legs across games. A bigger multiple has to come from more independent games, not more legs per game |
| **Pre-bet / post-mortem audit** | Gate twin drift; dollar counterfactual now computable | A733-3 fixtures; `cla733.postmortem.v1`; the S733-1 compliant sub-ticket in every snapshot |

---

## 9. Maya's red-team notes

1. **The markup model is fitted on December fills, which are mostly in-sample for T5.**
   - T5 applies it to Dec 26–28 pool quotes that have no fills, so T5 is a projection, not a test.
   - Pregame fills span maxg 1–43 and 2–150 legs. S2 (maxg 9, 134 legs) is inside that range, but near its upper end in legs.
   - With 14 clusters and 6 parameters, the cluster SE is itself noisy. The t 2.34 is below the bar, and it is a descriptive input, not a gate.
2. **The pruned-ticket fill is hypothetical.**
   - Small tickets (1–3 legs) get the 2–6-leg markup of −0.006, which comes from a handful of Dec 1 fills.
   - Memory note CLA-311 found that small tickets lose on RFQ price. If small-ticket markup is really around +0.2, v3's $1.12 becomes about $0.92.
   - That is why the three-markup range is reported, and why no "v3 would have made money" claim is made.
3. **The v3 +2.05 z is all H1 (22/22).** H2 is flat. The 22 H1 tickets are tiny and correlated within dates. Not evidence.
4. **The ρ pick test is partly mechanical.** The max-mid pick has a higher mid by construction. The test establishes only that the hit rate follows the mid (calibration) and that ρ systematically selects the lower mid. That is exactly the claim being refuted, so the mechanical part is the point, not a flaw. Units that mix stats for the same player are included (CLA-707's unit definition).
5. **The Dabble proxy is Kalshi standard props, not the Dabble board.**
   - Slips use last pre-tip quotes for every game on the date. A real slip built at the first tip would use earlier quotes for later games (CLA-725: build mids are less calibrated than last mids), so this is optimistic.
   - Slips are dominated by NBA player NO ceilings, which are legal on Dabble but not on Kalshi tickets.
   - The NBA 97c+ shortfall is 164 legs in 79 game-clusters, at z around −1.2. It earns a monitor and nothing more.
6. **Gate classes come from CLA-696's classifier (A1 `cls`).** If it mislabels some game-line NO legs as player NO (or the reverse), the v2/v3 split moves. I checked the series list for each class:

   - every `prop_no_ceiling` series is a player stat (3PT, AST, BLK, PRA, PTS, REB, STL, STOCK, NFL passing/receiving/rushing/TD, NHL AST/GOAL/PTS);
   - every `game_*` series is a SPREAD, TOTAL, TEAMTOTAL or GAME market;
   - every `prot_yes` series ends in PROT.
7. **Copy inflation (CLA-715).** T1 and T8 are ticket-level, where copies are the unit of interest. T6 uses unique market + side legs. T2, T4 and T7 use HZ, which is already one row per leg.
8. **Leakage.** All graded data ends Dec 26. Pool rows from Dec 27–28 were read for quotes only. No parameter was fitted on a graded set and then scored on it.

---

## 10. Multiple-testing ledger (this brief)

| Family | Looks | Best statistic | Status |
|---|---|---|---|
| T1 pruned-ticket counterfactual (2 gates × all, 2 halves, anchor split, 4 size buckets, 3 markups) | ~18 | z +2.05 (v3; H1 z +3.45, H2 −0.18) | descriptive; shadow S733-1 |
| T2 ρ calibration (3 terciles) + paired pick (all, no NCAAB) | 5 | z +5.31 (mechanical; refutes a claim) | spec correction A733-1 |
| T3 markup regression (2 models × 2 samples × 6–7 terms) | ~13 | t 2.84 (ln maxg, all fills) | descriptive A733-2 |
| T4 Dabble 16 (4 variants, 8 series cells, 4 widths, 3 universe cuts) | ~19 | z −1.76 | monitor M733-1 |
| T5 relaxation repricing | 3 | descriptive | — |
| T6 player NO legs (all, 2 halves, 14 series, 3 bands, 3 kept classes) | ~23 | z +2.09 (90–92c band) | no change (standing order) |
| T7 top-band calibration (9 band × side cells, 2 halves, 5 series) | ~16 | z −1.25 (excluding n < 25 cells) | monitor M733-1 |
| T8 near-miss attribution | 2 | descriptive | — |
| **Total** | **about 99** | | **0 promoted** |

The live/sharp sub-index stands at CLA-648 with 10 families, CLA-673 with 1, CLA-696 with 4 and CLA-707 with 3. This pass adds 3 more:

- the pruned-ticket dollar counterfactual;
- RFQ markup by concentration;
- top-band Dabble calibration.

Every accuracy family in the sub-index still has 0 promotions.

---

## 11. Sora's exploration notes (15% slot)

These are for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file in this run.

- **Makers price correlation, not composition.** The markup loads on ln maxg, the same shape as a dispersion or correlation premium on a basket option, and is indifferent to whether the legs are anchors or boosters. **Hypothesis (to Maya):** for a fixed leg count and fixed Σ ln ask, a ticket that spreads legs over more games fills at a better price *and* has lower game-script variance. Testable now on December fills: regress markup on the Herfindahl of legs per game instead of maxg. If it holds, the builder's objective becomes "maximize the number of distinct games", which the 16-leg Dabble rule already rewards.
- **ρ is a deep-ITM trap only when it moves the strike.** Options desks use the bid-ask-to-extrinsic ratio to choose between *expiries of the same strike*, not to roll to a riskier strike. A733-1 restores that: ρ compares equal-probability legs only. **Dead end:** using ρ across rungs of the same player.
- **The compliant sub-ticket is a free forward experiment.** Recording it on every requested ticket (S733-1) costs nothing and turns CLA-696's untestable "would the gate have won money" into forward data within about 100 tickets.
- **The NBA 97c+ shortfall might be a microstructure artefact.** At 97–99c, a 1c tick is a third or more of the remaining probability mass, so the posted mid may be rounded upward by makers who quote YES at 99c by default. **Testable:** compare hit − mid for 97c+ legs whose bid moved in the last 60 minutes against stale ones (HZ has `ld`).

---

## 12. What Blaine needs to know

- **The December tickets lost on legs that break your rules, not on good legs.** In 244 of 258 losing tickets, every miss was a leg the strict gate blocks:
  - protected props under 96c;
  - unprotected YES props;
  - player NO ceilings;
  - college basketball;
  - in-play legs.

  All 18 tickets that lost by a single leg lost on one of those.
- **Cutting those tickets down to their rule-compliant legs would have been about break-even, but only as tiny tickets.**
  - At your $5 default stake, the 222 tickets as placed returned about $23 on $1,110.
  - The 61 compliant sub-tickets would have staked $305 and returned an estimated $260–365. But they paid only 1.2x–2x each.
  - These are estimates; those tickets were never quoted.
- **CLA-707's proposed "lowest-vig leg" tie-break would have hurt.** It picks the tighter rung on the same player. Those legs hit about 4.5 points less often (91% vs 96%). I have corrected the spec so it only compares legs of equal probability.
- **Kalshi charges for stacking legs in one game, not for the type of leg.** Each doubling of the legs in your busiest game costs about 20% of the payout.
  - At realistic fill prices, the best fully compliant ticket on the Dec 27 Saturday slate paid about **13x**.
  - A 100x payout needed about 130 legs with 9 in one game.
- **Dabble 16s without college basketball:** they fill on about 2 of every 3 dates. On graded December data they averaged about 15.1 of 16 hits, and 3 of 12 slips went 16/16. The top-of-board NBA props (97c+) ran about 2 points below their price. I am monitoring this, not changing any rule.
- Nothing promoted, no live code touched, no stake changes. Stakes stay in dollars.
