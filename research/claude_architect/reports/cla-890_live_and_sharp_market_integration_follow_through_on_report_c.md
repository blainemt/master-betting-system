# CLA-890 — Live and sharp-market integration: follow-through on CLA-793 (walk-forward validation of the CLA-748 cross-sport leg rules), pass 3

**Worker:** Claude Architect, Worker 8 · **Date:** 2026-12-30 (PT), started 02:58 AM
**Builds on:** `cla-793_walk_forward_validation_follow_through_on_report_cla_748_cro.md` (rule set `cla793.wf_leg_rules.v1`: XK4 p = tight mid, XK5 Protected YES only at 96c+, XK6 one leg per player, XK8 shared-leg cap, XB1 one total-family leg per game, XD3x Dabble pool).

**What this pass adds (no CLA-793 table is repeated):**
- **T1:** CLA-793 rule status crossed with the placement phase (pregame, in-play, start unknown) on a repaired clock, at leg level (§2).
- **T2:** the same cross at ticket level, with a within-ticket split, a live-share dose-response and a random-drop placebo for ticket rescue (§3).
- **T3:** the open item from CLA-793 §5 (rule-clean tickets missed 1.145× in the last week): resolved, and it is not a live effect (§4).
- **T4:** CLA-793's walk-forward offset design re-run on rule-status × phase cells: gate or haircut? (§5).
- **T5:** XB1 (one total-family leg per game) by phase, the stacked-rung split rate, and a fill-price test of whether makers discount stacked rungs (§6).
- **T6:** Protected 96c+ floors by phase, with the exact all-hit probability (§7).
- **T7:** XD3x Dabble 16: early draft against final rebuild, by date (§8).
- **T8:** a quote-only census of Dec 27–29 fills: rule compliance and feed coverage by rule class (§9).
- **Spec:** `cla890.rule_live_overlay.v1`: timing, staleness checks, gate table, pseudocode, an executed shadow stage and promotion criteria (§10–§11).

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. MLB is off-season and has no rows.
**Limits:** research, spec and prototype only. No bets, RFQs, SQLite, `-wal`/`-shm`, production edits, daemon actions, commits or pushes.
**Holdout:** outcomes are read only for games on or before 2026-12-26 (date filter plus the sealed-ticker pattern `26DEC2[789]|26DEC3`). Dec 27–29 fill rows are used for clocks, quotes, phase and stamps only (§9, §6.3).
**Method:** `python3` needs approval in this runner, so every number is from inline single-line `jq`. Programs are in `CLA-890_scripts/README.md`. Statistics: gap = mean(y − fill ask); `z` is clustered by game; ticket `miss ratio` = Σ misses / Σ(1 − ask); `z_ticket` uses the spread of (miss − expected) across tickets.
**Personas:** Devon built the tests. **[Maya]** notes are the red-team audit. **[Sora]** notes are the mirror and cross-domain angles.

---

## 0. Bottom line

**Verdict: 0 promotions, 2 corrections to CLA-793 (the P793-6 trigger and the scope of the XK8 cap), 3 confirmations, 1 rejection, 1 structural overlay proposed.**

1. **CORRECTION: the "clean tickets missed 1.145× in W4" exception in CLA-793 is one slate and five copied legs, not a live effect (§4).**
   - All 18 rule-clean W4 tickets are from Dec 26 and every one is all-pregame.
   - Ticket-weighted they missed 82 legs against 70.8 claimed (1.158×). On their 136 unique legs they missed 19 against 19.6 (0.97×).
   - Five rebound NO ceilings, each copied onto 8–11 of the 18 tickets, hold 49 of the 82 misses. All five were placed 97–486 minutes before tip on 1–3c books.
   - No clock, steam or news check would have caught them.
   - **XK8 as written did not catch them either.** The 18 tickets come from six wave families, and 133 of their 136 legs sat on at most 2 tickets per family, which is inside XK8's cap of 2 per wave. The concentration is across waves on one slate. XK8 needs a slate-level term (§10.3).
   - **P793-6 must change:** its trigger counts tickets, so one slate can fire it. Amended test in §11 (unique legs, clustered by slate).
2. **CONFIRM: rule-passing legs are calibrated pregame and under-hit in play (§2).**
   - Pregame: 2,889 legs on 151 games, hit 88.7% against an 88.0% ask (+0.7 pp, z 0.95, Brier 0.096).
   - In play: 482 legs on 48 games, 84.2% against 87.6% (**−3.4 pp**, z −1.83, Brier 0.129). The sign is negative in 3 of 3 weeks and on 8 of 9 dates.
   - The loss sits in the first 60 minutes of play (−4.9 and −5.6 pp); after 60 minutes it is −0.6 pp.
   - It does not reach t 3, so it is not a proven selector. It supports a **fail-closed pregame gate**, which the standing order ("prefer pregame tickets") already implies.
3. **CONFIRM: structural rules plus a pregame-only gate leave a kept set that misses at 1.005× its asks (§3).**
   - All 222 complete tickets: 1.178×. Structural rules alone: 1.041×. In-play removal alone: 1.148×. Both: **1.005×**.
   - Ticket rescue against a random-drop placebo: structural rules 37 against 20.1 expected; in-play removal **12 against 12.4** (exactly chance).
   - So the in-play gate improves per-leg accuracy but rescues no tickets by itself. Tickets die on structure and length.
4. **REJECT (again): a probability haircut instead of a gate (§5).** An offset by rule status × phase, learned on earlier weeks, improves Brier by 0.000265 (z −1.80). That is the first offset family on this topic that points the right way, and it is still short of the P793-1 bar (z ≤ −3.0). The legs it would haircut are the ones the gates remove, so it has no decision use.
5. **CONFIRM XB1, with a phase split (§6).**
   - Pregame, 19 games carried stacked total NO rungs and **0 of 19 split** (all rungs hit together). The rungs are one bet.
   - In play, 3 of 13 stacked games split: the tight rung lost and the safe rung held. Safest rung 22/23, tightest 19/23.
   - One leg per game, safest rung: +2.3 pp pregame (z 0.47) and +5.7 pp in play (z 1.23). L793-TT stays a shadow lead.
   - Fill prices show no detectable discount for stacked rungs (residual +0.06 ± 0.12 against −0.16 if makers priced full dependence), but the test is underpowered.
6. **CONFIRM XK5 in every phase (§7).** Protected YES at 96c+: 61/61 pregame, 31/31 in play, 3/3 start-unknown. **[Maya]** P(95/95 | asks) = 0.114, so this is consistent with the asks, not proof of an edge. Under 96c the loss is pregame too (−5.3 pp, z −2.18) and worst in the first 20 minutes of play (−13.9 pp).
7. **Dabble 16 (§8): finalize from a full rebuild.** A slip built on each leg's first quote (mean 9.4 h before tip) went 16/16 on 5 of 18 dates and hit 93.4% of legs. The slip built on the last quote went 16/16 on 11 of 18 and hit 96.9%. The final build won on 11 dates and lost on 3 (sign test p 0.057). The two slips share only 6 of 16 legs.
8. **Forward census, quote-only (§9):** of 94 tickets filled Dec 27–29, 74 carry a Protected YES leg under 96c, 47 stack total-family rungs (314 extra rungs), 30 hold in-play legs and 24 (all Dec 29) hold NCAAB legs. The shadow overlay passes 0 of 94. A sharp price exists on 29–30% of game-line legs and on no player or Protected leg; the steam gate evaluated 0 of 5,522 ticket-legs.

**No boost is supported.** Nothing in the live or sharp feeds raises a leg's probability above its tight mid. Feeds gate (clock, phase), trigger a re-read (line move, width, age) or hold (injury fetch). They never add to p.

**Multiple-testing ledger:** about 230 looks on the fill-ask basis plus about 150 on a discarded price basis (§1.2), 0 promotions. Running total for this topic: about 1,600 looks, 0 promotions.

---

## 1. Inputs, price basis and seal

### 1.1 Inputs

| Input | Rows used | Role |
|---|---:|---|
| `CLA-873_scripts/legs873.jsonl` | 10,953 placed ticket-legs, 277 tickets, Dec 3–26 | Repaired placement clock: `lead2` (minutes to verified start), phase bucket, class |
| `research/loss_autopsy/legs_all.jsonl` | 9,140 of those ticket-legs matched on ticket + ticker + side | Fill ask and graded result (the CLA-793 basis) |
| `CLA-688_scripts/p688.jsonl` | 32,356 tracker legs, Dec 3–26 | First and last pre-tip quote per leg (Dabble replay, §8) |
| `CLA-882_scripts/replay882.jsonl` | 9,565 fill-leg rows, slates Dec 23–29 | Quote-only census and shadow stage (§9, §10.5) |
| `CLA-884_scripts/fl.jsonl`, `tk.jsonl` | 185 fills, 167 unique leg sets | Fill multiple and ask product (§6.3) |

Sports in the placed panel: NBA 6,903 ticket-legs, NHL 2,018, NCAAB 1,162, NFL 857, NCAAF 13.

**Phase:** `PRE` when `lead2 ≥ 0`, `LIVE` when `lead2 < 0`, `UNK` when no verified start exists. Buckets: `P_120p`, `P_30_120`, `P_0_30`, `L_0_20`, `L_20_60`, `L_60p`.

**Rule status (CLA-793):** `BLOCK_NCAAB`; `BLOCK_PROT96` = Protected YES with fill ask under 0.96; otherwise `PASS`. A ticket is **clean** when it has no blocked leg and no two non-NCAAB legs on one player (the CLA-793 definition). `clean4` adds XB1 (no two total-family legs on one game).

**Dedup:** leg tables count one row per date × contract × phase group (earliest placement). Ticket tables use each ticket's own legs.

### 1.2 Price-basis trap (first pass discarded)

`legs873.jsonl` carries a price column `p_c` (CLA-806's gate price). I ran the first pass on it and then checked it against the fill ask:

| Phase | Rows with both | Mean fill ask | Mean `p_c` | `p_c` lower than ask |
|---|---:|---:|---:|---:|
| Pregame | 7,905 | 87.9c | 85.6c | 7,760 |
| In play | 982 | 88.1c | 82.3c | 978 |

`p_c` also holds 0.50 placeholders on legs filled at 0.87–0.97. On that basis all tickets looked calibrated (miss ratio 0.982) and in-play legs looked fine. On the fill ask, which is what CLA-793 used and what the ticket paid, the ratio is 1.178. **Every table below uses the fill ask.** The first-pass cells are counted in the ledger and not reported. CLA-873's cells are measured against that gate price, so they are not directly comparable with the fill-ask cells here.

### 1.3 Consistency with CLA-793

| Quantity | CLA-793 | This panel |
|---|---|---|
| Ticket-eligible total NO, all legs | 127/135, +7.22 pp, z 2.78 | 122/130, +7.2 pp, z 2.80 |
| Clean tickets, miss ratio | 0.955 (50 tickets) | 0.967 (46) |
| Non-clean tickets, miss ratio | 1.174 (151) | 1.228 (176) |
| W4 clean tickets | 1.145 (19, z +2.41) | 1.158 (18, z +2.74) |

The panel starts Dec 3, so the two winning tickets CLA-793 counted (Dec 1–2) are outside it: 0 of 222 complete tickets won here against 5.46 claimed.

## 2. T1 — Rule status × placement phase, leg level (`q2_leg_rule_x_phase.json`)

Columns: n legs · games · hit · mean fill ask · gap pp (z) · Brier.

| Status | Pregame | In play | Start unknown |
|---|---|---|---|
| **PASS** | 2,889 · 151 · 88.7 · 88.0 · **+0.7** (0.95) · 0.0960 | 482 · 48 · 84.2 · 87.6 · **−3.4** (−1.83) · 0.1287 | 61 · 11 · 90.2 · 91.1 · −1.0 (−0.24) · 0.0808 |
| BLOCK: Protected YES < 96c | 547 · 38 · 82.4 · 87.7 · **−5.3** (−2.18) · 0.1451 | 113 · 12 · 77.9 · 87.6 · **−9.8** (−1.67) · 0.1751 | 35 · 2 · 74.3 · 87.2 · −12.9 (−1.11) · 0.1955 |
| BLOCK: NCAAB | 499 · 159 · 82.0 · 85.1 · −3.1 (−1.45) · 0.1406 | 56 · 24 · 91.1 · 88.6 · +2.5 (0.70) · 0.0769 | 2 legs |

**PASS legs by lead bucket:**

| Bucket | n · games | Hit | Ask | Gap pp (z) | Brier |
|---|---|---:|---:|---|---:|
| Pregame, 120+ min | 1,322 · 97 | 86.7 | 86.7 | −0.0 (−0.02) | 0.1106 |
| Pregame, 30–120 min | 1,193 · 92 | 90.6 | 89.1 | +1.5 (1.60) | 0.0817 |
| Pregame, 0–30 min | 374 · 29 | 89.6 | 89.4 | +0.2 (0.12) | 0.0904 |
| In play, first 20 min | 146 · 12 | 82.9 | 87.8 | **−4.9** (−1.52) | 0.1361 |
| In play, 20–60 min | 142 · 11 | 85.2 | 90.8 | **−5.6** (−1.49) | 0.1229 |
| In play, 60+ min | 194 · 33 | 84.5 | 85.1 | −0.6 (−0.24) | 0.1274 |

**PASS legs with ask ≥ 0.90:** pregame 1,364 legs, 93.1% against 92.8% (+0.3 pp, z 0.36, Brier 0.064); in play 210 legs on 40 games, 90.5% against 93.9% (−3.4 pp, z −1.61, Brier 0.086).

**PASS legs by class** (gap pp, z; n · games):

| Class | Pregame | In play |
|---|---|---|
| Player NO ceilings | +0.8 (0.90); 2,095 · 147 | −3.5 (−1.33); 223 · 22 |
| Standard player YES | −1.3 (−0.72); 517 · 63 | −2.9 (−0.84); 85 · 22 |
| Alt-spread NO | +0.5 (0.11); 89 · 44 | **−15.5** (−1.66); 42 · 19 |
| Tail-total NO | +7.8 (2.28); 71 · 38 | +6.1 (1.45); 50 · 23 |
| Total YES | +8.1 (1.48); 38 · 28 | −4.8 (−0.47); 35 · 9 |
| Protected YES ≥ 96c | 61/61 | 31/31 |
| Moneyline YES | −2.7; 10 | −25.4 (−1.28); 7 |

**Walk-forward stability (PASS legs, in play against pregame, gap pp):**

| Week | In play (n) | Pregame (n) | Difference |
|---|---|---|---:|
| W2 Dec 8–14 | −6.4 (29) | −0.6 (780) | −5.8 |
| W3 Dec 15–21 | −4.3 (155) | +1.3 (1,110) | −5.6 |
| W4 Dec 22–26 | −2.6 (298) | +1.8 (685) | −4.4 |

By date the in-play PASS gap is negative on 8 of 9 dates that have in-play legs (two-sided sign test p 0.039; the exception is Dec 17, +18.4 pp on 16 legs and 3 games).

Reading:
- **The CLA-793 rules do their job pregame.** Passing legs sit on their ask at every pregame lead, including the last 30 minutes. There is no pregame timing effect to exploit, which matches CLA-868 (pregame timing is free).
- **The same passing legs lose about 4 pp against the ask once the game has started.** The sign holds in every week and on 8 of 9 dates, and the loss is in the first hour of play. This reproduces CLA-745 and CLA-868 on the fill-ask basis and on rule-passing legs only, so it is not a by-product of the blocked classes.
- **Alt-spread NO is the weakest in-play class** (−15.5 pp on 42 legs and 19 games). It is the in-play mirror of CLA-793's "spread NO below 0.90 is the weakest booster". Tail-total NO is the only class that holds in play (§6).
- **Sub-96c Protected YES loses in both phases.** The block does not depend on the clock.
- **[Maya]**
  - The in-play PASS cell is z −1.83 on 48 games. The in-play-minus-pregame difference is about −4.1 pp with a standard error near 2.0, so z ≈ −2.0. Neither clears 3.
  - 194 of the 482 in-play legs were placed after 60 minutes of play, where the gap is −0.6. A rule aimed only at the first hour would be a post-hoc cut; the gate in §10 is the whole in-play phase.
  - NCAAB in-play legs hit above the ask (+2.5 pp on 56 legs). That is one small cell and NCAAB stays excluded by standing order.

## 3. T2 — Ticket level: compliance × live content (`q1_ticket_clean_x_live.json`, `q4_ticket_rescue_placebo.json`)

222 complete tickets (every leg has a fill ask and a grade), Dec 3–26. All 222 lost.

| Group | Tickets | Mean legs | Misses / ticket | Expected | Miss ratio | z_ticket | Claimed wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 222 | 41.2 | 5.84 | 4.96 | 1.178 | +6.24 | 5.46 |
| Clean | 46 | 36.3 | 4.46 | 4.61 | **0.967** | −0.74 | 0.99 |
| Not clean | 176 | 42.4 | 6.20 | 5.05 | **1.228** | +7.02 | 4.48 |
| All legs pregame | 163 | 37.3 | 5.31 | 4.69 | 1.131 | +3.97 | 4.99 |
| Has an in-play leg | 55 | 51.3 | 7.15 | 5.68 | 1.259 | +4.90 | 0.45 |
| Has a start-unknown leg | 4 | 59.0 | 9.50 | 5.87 | 1.619 | +3.09 | 0.01 |
| Clean · all pregame | 39 | 35.1 | 4.38 | 4.47 | **0.981** | −0.42 | 0.93 |
| Clean · has in-play | 7 | 43.3 | 4.86 | 5.37 | 0.904 | −0.70 | 0.06 |
| Not clean · all pregame | 124 | 38.0 | 5.60 | 4.76 | 1.176 | +4.43 | 4.06 |
| Not clean · has in-play | 48 | 52.5 | 7.48 | 5.72 | **1.307** | +5.72 | 0.40 |

**Dose-response in the in-play share of legs:** 0% 1.146 (167 tickets); under 25% 1.203 (25); 25–75% 1.262 (16); 75%+ **1.386** (14, z_ticket +3.72).

**Inside the 55 tickets that hold in-play legs:** the in-play legs missed 167 against 116.6 claimed (**1.433×**); the pregame legs on the same tickets missed 218 against 189.7 (1.149×).

**By week, non-clean tickets (miss ratio):** W2 in-play 1.248 (3 tickets) against pregame-only 1.303 (36); W3 1.271 (17) against 1.380 (25); W4 **1.337** (28) against 0.967 (30).

**Ticket rescue against a random-drop placebo.** For each rule set I remove its legs and count lost tickets whose every miss sat on a removed leg. The placebo is the probability of that event when the same number of legs is dropped at random: Π over i < m of (k − i)/(n − i), for n legs, k removed, m misses.

| Rule set | Legs removed | Misses removed | Expected on removed | Tickets rescued | Placebo | Kept-set miss ratio |
|---|---:|---:|---:|---:|---:|---:|
| Structural (NCAAB, Protected YES < 96c, extra legs on one player, extra total rungs on one game) | 3,333 (36.5%) | 571 (44.1%) | 403.9 | **37** | 20.1 | 1.041 |
| In-play legs | 982 (10.7%) | 167 (12.9%) | 116.6 | **12** | 12.4 | 1.148 |
| Both | 3,910 (42.8%) | 664 (51.2%) | 471.3 | **51** | 34.9 | **1.005** |
| XB1 extras alone | 95 | 11 | 12.3 | 0 | 0.02 | 1.181 |
| W4 only: structural / in-play / both | 1,347 / 637 / 1,675 | 229 / 89 / 263 | | 21 / 7 / 28 | 5.0 / 7.2 / 13.1 | 0.915 / 1.118 / 0.865 |
| W1–W3 only: structural / in-play / both | 1,986 / 345 / 2,235 | 342 / 78 / 401 | | 16 / 5 / 23 | 15.1 / 5.2 / 21.8 | 1.093 / 1.160 / 1.059 |

Reading:
- **Per leg, in-play placement costs accuracy inside the ticket** (1.433× against 1.149× on the same tickets), and the ticket miss ratio rises with the in-play share.
- **Per ticket, removing in-play legs rescues exactly as many tickets as chance (12 against 12.4).** Removing the structural-rule legs rescues 37 against 20.1, and all of that excess is in W4 (21 against 5.0), the week when sub-96c Protected legs were in use. In W1–W3 no rule set beats the placebo.
- **The two rule families together leave a kept set at 1.005×.** In dollars: at fair asks a $5 ticket returns $5 in expectation. The removed legs missed 1.41× their claim, and each in-play rule-pass leg hits 3.4 pp under an 87.6c ask, which is about 3.9% of the ticket's expected value, or **about $0.19 per in-play leg on a $5 ticket**.
- **The ticket-level in-play penalty is not stable by week.** It is present in W4 only; in W2 and W3 tickets with in-play legs did slightly better than pregame-only tickets. The leg-level effect (§2) is the stable one.
- **[Maya]**
  - Tickets share legs (§4), so z_ticket and the placebo comparison overstate independence. A Poisson bound on the placebo count puts the structural excess at z ≥ 3.8 and the in-play excess at z ≈ −0.1; treat the first as "large" and the second as "none".
  - Zero wins in 222 tickets against 5.46 claimed has Poisson probability 0.004, but 4.06 of the 5.46 sit on non-clean pregame tickets.
  - A rescued ticket would have paid a lower multiple, so "rescued" is a hit-probability statement, not a profit statement.

## 4. T3 — The W4 clean-ticket exception is one slate and five copied legs (`q9_w4_clean_drilldown.json`)

CLA-793 §5 left this open: clean tickets missed 1.145× in W4, and "nothing suggests a forward selector". My hypothesis was that the excess sat on in-play or stale legs. It does not.

| Fact | Value |
|---|---|
| Clean, complete W4 tickets | 18, **all dated Dec 26**, all legs pregame |
| Ticket-legs / unique legs | 542 / 136 (4.0 copies per leg) |
| Ticket-weighted misses against claimed | 82 against 70.84 (**1.158×**) |
| Unique-leg misses against claimed | 19 against 19.57 (**0.971×**) |
| Player NO ceilings: ticket-weighted / unique | 69 against 53.65 / 13 against 14.99 |
| Standard player YES: ticket-weighted / unique | 13 against 17.19 / 6 against 4.58 |
| Mean copies: missed legs / hit legs | 4.32 / 3.93 |

The five most-copied misses, all NBA rebound NO ceilings on Dec 26:

| Leg (NO on) | Copies | Fill ask | Lead to tip | Book width |
|---|---:|---:|---:|---:|
| Claxton 10+ rebounds | 11 | 0.85 | 336 min | 2c |
| Bailey 8+ rebounds | 10 | 0.85 | 156 min | 1c |
| B. Miller 8+ rebounds | 10 | 0.87 | 486 min | 3c |
| W. Carter 12+ rebounds | 10 | 0.86 | 276 min | 1c |
| D. Daniels 12+ rebounds | 8 | 0.86 | 97 min | 2c |

These five hold 49 of the 82 ticket-weighted misses.

**Wave families of the 18 tickets (from the ticket tags):** `D26` 5 tickets, `D26W2` 3, `D26W2B` 2, `D26W3` 3, `D26W4` 2, `D26_COS089` 3. The Claxton leg sat on 2 + 2 + 2 + 2 + 2 + 1 tickets across those six families; the Bailey and Miller legs on 2 + 2 + 2 + 2 + 2 across five; the Carter leg on 3 + 2 + 2 + 2 + 1. Of all 136 unique legs, 133 had at most 2 copies in any one family and 3 had 3.

**Copies on the slate:** 38 legs sat on more than 4 of the 18 tickets (342 ticket-legs) and 98 legs on 4 or fewer (200 ticket-legs). Unique-leg miss rates are the same: 5 of 38 (13.2%) against 14 of 98 (14.3%). Ticket-weighted, the 5 heavily copied misses cost 49 ticket-misses and the other 14 cost 33.

Reading:
- **The exception is a copy-weighting artefact on a single slate.** The legs were calibrated (0.97×). Five right-tail rebound nights were each paid for 8–11 times.
- **No live or sharp check applies.** Every one of the five was pregame, on a tight two-sided book, with no tracker steam record.
- **XK8's per-wave cap was almost fully met and still did not help.** Only 3 of 136 legs exceeded 2 copies in a wave family. Six waves built the same evening from the same pool each took their two copies. **The cap must also bind across waves on a slate.** §10.3 adds a slate term: at most 2 tickets per wave and at most 4 per slate (an operating default, not a fitted value). On this slate that cap would have cut the five legs' cost from 49 ticket-misses to 20, before counting whatever replaced them.
- **The heavily copied legs were not worse legs** (13.2% against 14.3% missed). The damage is entirely in how many tickets each miss touched.
- **These are the "player NO ceiling traps" of the standing order in their plainest form:** a right-tail breakout against a ceiling. The standing rule and XK8 both point the same way. Protected YES floors at 96c+ and independent tail totals do not have this failure shape.
- **Consequence for CLA-793's P793-6.** Its trigger ("clean tickets miss ≥ 1.10× for 3 consecutive weeks with ≥ 15 tickets per week") counts tickets. Eighteen tickets from one evening satisfy the ticket count. The amended criterion is in §11 (P890-2): unique legs, clustered by slate, with the copy count reported beside it.
- **[Maya]** One slate cannot show that a slate cap helps in expectation: with a cap of 4 the same five legs would still have missed, on fewer tickets, and their replacements are unobserved. The cap limits how much one breakout costs; it does not change the hit rate. The slate value of 4 is a default with no fit behind it.

## 5. T4 — Gate or haircut? Walk-forward offsets by rule status × phase (`q5_wf_offset_rule_x_phase.json`)

Design copied from CLA-793 W1 and fixed before the test folds were read: for each test week k ∈ {W2, W3, W4} and each cell, δ = mean(y − ask) on earlier weeks, shrunk by n/(n + 300); forecast = clip(ask + δ*). Metric: Brier(corrected) − Brier(ask), game-clustered. Negative means the correction is better.

| Cell | n | Games | Gap pp | Mean learned offset | Brier difference | z |
|---|---:|---:|---:|---:|---:|---:|
| PASS · pregame | 2,575 | 132 | +0.9 | −0.4c | +0.000048 | +0.66 |
| PASS · in play | 482 | 48 | −3.4 | −1.3c | −0.000519 | −1.16 |
| BLOCK · pregame | 875 | 156 | −5.3 | −1.5c | −0.001045 | −1.80 |
| BLOCK · in play | 169 | 36 | −5.7 | −0.7c | −0.000274 | −0.49 |
| **All** | **4,101** | **260** | −1.2 | −0.7c | **−0.000265** | **−1.80** |

By fold-cell the correction is better in 7 of the 10 cells that had a non-zero offset (the two W2 in-play cells had no earlier data, so their offset is 0).

Reading:
- **This is the first offset on this topic that beats the raw price in direction.** CLA-793's sport × class offsets lost in 8 of 8 groups because the gaps flipped sign by week. The rule-status and phase gaps do not flip: blocked legs and in-play legs sit below the ask in every week, so last week's gap does predict this week's sign.
- **It still fails the pre-registered bar** (P793-1: z ≤ −3.0 and better in at least 3 of 4 consecutive weekly folds). Pooled z is −1.80.
- **It has no decision use.** The cells where the haircut helps are exactly the cells the gates remove. On PASS pregame legs, which are what a compliant ticket holds, the offset is slightly worse than the ask (z +0.66). XK4 stays "p = tight mid, no offset", and the blocked and in-play cells stay gates.
- **[Sora] Inverse.** The mirror question is whether an in-play *boost* exists for any class. Tail-total NO is the only class above its ask in play (+6.1 pp, z 1.45, 23 games). It does not survive one-per-game counting (§6), so there is no in-play boost either.

## 6. T5 — XB1 (one total-family leg per game) by phase (`q3_xb1_total_family_x_live.json`, `q10_…json`, `q11_fill_eff_stacked_total_rungs.json`)

Ticket-eligible (non-NCAAB) total-family legs, fill ask.

### 6.1 Calibration by phase

| Set | Pregame | In play | Start unknown |
|---|---|---|---|
| Total NO, all legs | 67/71 on 38 games; 94.4 vs 86.5; **+7.8** (z 2.28) | 46/50 on 23 games; 92.0 vs 85.9; **+6.1** (z 1.45) | 9/9 |
| Total NO, **one per game, safest rung** | 34/38; 89.5 vs 87.2; **+2.3** (z 0.47) | 22/23; 95.7 vs 90.0; **+5.7** (z 1.23) | 9/9 |
| Total NO, one per game, tightest rung | 34/38; 89.5 vs 83.8; +5.6 (z 1.12) | 19/23; 82.6 vs 84.8; **−2.2** (z −0.28) | 9/9 |
| Total NO, ask ≥ 0.90 | 21/21 on 16 games | 13/14 on 12 games; −0.1 | 9/9 |
| Total YES, all legs | 35/38; +8.1 (z 1.48) | 29/35; −4.8 (z −0.47) | 11/13 |

All phases pooled, one per game, safest rung: 57/62, 91.9% against 89.0% (+3.0 pp, z 0.88). CLA-793 had +1.7 pp (z 0.48) on 64 games.

**By lead (total NO, all legs):** 120+ min pregame **41/41 on 21 games** (ask 87.5); 30–120 min 19/22; 0–30 min 7/8; in play 0–20 min 9/9 (3 games); 20–60 min 7/8; 60+ min 30/33.

**By sport and phase (total NO):** NBA pregame 48/51 (+7.0), NBA in play 23/24 (+9.9); NHL pregame 14/15 (+8.8), NHL in play 21/24 (+1.2); NFL 5/5 pregame and 2/2 in play.

### 6.2 Do stacked rungs split?

| Phase | Games with 2+ total NO rungs | Legs | All rungs hit | Split | All rungs missed |
|---|---:|---:|---:|---:|---:|
| Pregame | 19 | 52 | **19** | **0** | 0 |
| In play | 13 | 40 | 10 | **3** | 0 |

Pregame games with a single rung went 15/19 (mean ask 84.3). The stacked games went 19/19 with a mean safest-rung ask of 90.2; P(all 19 | safest asks) = 0.138.

Reading:
- **Pregame, stacking is one bet.** In 19 stacked games the rungs never disagreed. The +7.8 pp all-leg surplus falls to +2.3 pp at one per game, as in CLA-793. XB1 stands unchanged.
- **In play, the ladder comes apart.** Three of 13 stacked games split, and the tightest rung went 19/23 against 22/23 for the safest. In play, a tight total rung is a bet on the remaining minutes with less cushion. **XB1 in play: no total-family leg unless it is the safest rung, and never a second rung.** Under the overlay (§10) in-play legs are excluded from pregame tickets anyway.
- **The early pregame cell (41/41 at 120+ minutes) is post hoc.** It is one of seven lead cells and its legs sit on 21 games over 5 dates (NBA 11 games, NHL 9, NFL 1). At one leg per game on the safest rung (mean ask 88.9) the exact P(21/21 | asks) is 0.081; on the tightest rung it is 0.029. With seven cells examined, neither is evidence. It is logged as shadow lead L890-TT-EARLY and folded into P793-2. It is not a boost.
- **Steam on totals could not be tested on Kalshi paths:** the tracker holds no total markets, so the 60-minute mid move is missing on all 130 legs. CLA-874 found that total steam is absorbed by a re-read; nothing here contradicts it.

### 6.3 Do makers discount stacked rungs? (fill prices only, no outcomes)

CLA-793's [Sora] note asked whether stacked rungs are over-charged in RFQ pricing and said it needed new quote requests. Real fills answer part of it without any request.

- 167 unique fills, Dec 23–29 (top-up fills removed by leg set). `eff` = fill multiple × Π ask.
- Baseline on 112 pregame fills with no stacked rung: ln eff = 0.364 − 0.357·ln(posted multiple) + 0.258·ln(legs); RMSE 0.549.
- S = −Σ ln(ask) over the extra rungs (every rung beyond the tightest in a same-game, same-side total ladder). If makers priced the ladder as one bet, the residual would be about −(1 − 0.357)·S.

| Fills | n | Mean extra rungs | Mean S | Mean residual (SE) | Full-dependence prediction |
|---|---:|---:|---:|---:|---:|
| Pregame, stacked | 19 | 2.7 | 0.243 | **+0.062 (0.120)** | −0.157 |
| Pregame, not stacked (baseline) | 112 | 0 | 0 | 0 | — |
| In play, not stacked | 21 | 0 | 0 | **−0.498 (0.082)** | — |
| In play, stacked | 15 | 2.3 | 0.188 | **−0.739 (0.165)** | — |

Stacked pregame residual by date: Dec 27 +0.336 (12 fills), Dec 29 −0.299 (4), Dec 25 −0.403 (2), Dec 26 −0.862 (1). Non-stacked date means range from −0.477 to +0.340.

Reading:
- **No discount for stacked rungs is detectable** (residual +0.06, slope on S +0.03). The estimate is 1.8 standard errors from the full-dependence value and within 0.5 of zero, and date effects of ±0.4 swamp it. The test cannot separate "makers price the product" from "makers price the ladder".
- **[Sora] Mirror, stated plainly.** If makers do price the product, a stack of nested rungs pays more than a single rung for almost the same hit probability, which is quote EV in favour of stacking. This brief ranks true hit probability and calibration above quote EV, and the standing order asks for *independent* boosters, so XB1 stays. The EV question is logged for Blaine as P890-6 and is not acted on.
- **In-play fills are priced at exp(−0.498) = 0.61× the pregame curve** (21 fills; 0.48× when also stacked). This agrees with CLA-884 and CLA-777 and is a multiplier-efficiency reason for the pregame gate that is independent of the hit-rate reason in §2: on a $5 stake, an in-play ticket returns about $0.61 for each $1 a matched pregame ticket would.

## 7. T6 — Protected YES floors by phase (`q10_prot96_exact_and_live_by_week.json`)

| Protected YES | Pregame | In play | Start unknown |
|---|---|---|---|
| Fill ask ≥ 0.96 | **61/61** (25 games) | **31/31** (5 games) | 3/3 |
| P(all hit \| asks) | 0.207 | 0.591 | 0.932 |
| Fill ask < 0.96 | 82.4 vs 87.7, −5.3 pp (z −2.18), 547 legs | 77.9 vs 87.6, −9.8 pp (z −1.67), 113 legs | −12.9 pp, 35 legs |

All phases: 95/95 on 82 players and 29 games; **P(all hit | asks) = 0.114**.

Sub-96c by lead: 120+ min −5.3 pp (370 legs); 30–120 min −6.7 (146); 0–30 min +0.7 (31); in play first 20 min **−13.9** (65 legs, 7 games, z −2.01); 20–60 min −4.4 (47).

Reading:
- **XK5 holds on both sides of the tip.** The 96c+ cell is unbeaten in every phase, and the sub-96c cell loses in every phase with more than 35 legs.
- **[Maya]** 95/95 has probability 0.114 under the asks. As in CLA-793, the rule's value is in blocking sub-96c legs, not in an edge above 96c. The 31 in-play legs sit on 5 games.
- **The live layer adds one thing to XK5: the price must be 96c at submit, not at selection.** Earlier forward quote work (CLA-801, CLA-881) found that a 96c Protected ask flickers below the threshold within minutes, mostly on width. The overlay therefore re-reads once and then switches player (§10). It never drops to a tighter rung on the same player.

## 8. T7 — Dabble 16 (XD3x): early draft against final rebuild (`q8_dabble_d3x_early_vs_final.json`)

Same rule as CLA-793 W4 (non-NCAAB player legs, tight mid 0.90–0.98, one per player, per-game cap max(3, ⌈16/G⌉), `NO_SLIP` below 16), built twice per date: on each leg's **first** tracker quote (mean 9.4 h before tip) and on its **last** pre-tip quote (mean 1.7 h).

| Build | Dates | Slips | 16/16 slips | Expected (Σ Π mid) | Legs hit | Hit rate | Mean mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| Early draft (first quote) | 19 | 18 | **5** | 8.23 (8.02 at the same legs' last mids) | 269/288 | **93.4%** | 0.952 |
| Final rebuild (last quote) | 19 | 18 | **11** | 8.86 | 279/288 | **96.9%** | 0.956 |

- Paired by date: final better on 11 dates, early better on 3, tied on 4. Two-sided sign test p = 0.057. Mean difference 0.56 legs per slip.
- **Overlap:** the early and final slips share 6.0 of 16 legs on average (range 2–13).
- **Where the early misses are not:** 45 early legs had left the gate by the last quote and hit 42/45 (93.3%); the 243 still inside hit 227/243 (93.4%). The 17 legs whose mid fell 2c or more hit 15/17.

Reading:
- **Finalize from a full rebuild on fresh quotes; never carry a draft.** A draft is a different slip (6 of 16 legs in common), and it hit 3.5 pp fewer legs.
- **A targeted patch does not work.** Draft legs that later left the band hit as often as those that stayed, so "re-check the draft and swap the ones that moved" does not find the misses. This matches CLA-703 (full re-quote beats targeted).
- **[Maya]**
  - Each build is individually consistent with its mids: the early draft is −1.4 SD (269 against 274.2 expected) and the final is +1.0 SD. The difference is suggestive (p 0.057), not t 3. The rule costs nothing, so it does not need that bar; any accuracy claim does.
  - "Last quote" is per leg, so on a staggered slate it uses quotes later than a single finalize time could. It is an upper bound on one finalize pass. On Dec 18, 21 and 22 the first quote was already inside 2.5 h, which dilutes the contrast.
  - The tracker has no NHL goalie-confirmation stamp; the 2:30 PM PT wait still applies to live slips.
- **Planning number unchanged:** at a mean mid of 0.956, Π ≈ 0.49, so about one perfect 16-leg slip in two.

## 9. T8 — Quote-only census of Dec 27–29 fills (`q6_forward_compliance_census.json`, `q7_forward_staleness_by_rule_class.json`)

No outcome is read here. Rows are CLA-882's replay of `combo_fill` records, one row per ticket × leg.

### 9.1 Rule compliance by slate

| Slate | Tickets | Protected YES < 96c | Two legs on one player | Stacked total rungs (extra rungs) | In-play leg | Start unknown | NCAAB leg | `clean4` | `clean4` and all pregame |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 23 | 17 | 16 | 6 | 4 (38) | 10 | 0 | 0 | 0 | 0 |
| Dec 25 | 22 | 12 | 10 | 4 (16) | 4 | 1 | 0 | 0 | 0 |
| Dec 26 | 40 | 14 | 17 | 4 (8) | 16 | 10 | 0 | 22 | 20 |
| **Dec 27** | 28 | **24** | 10 | **13 (104)** | 4 | 0 | 0 | 0 | 0 |
| **Dec 28** | 31 | **30** | 25 | **18 (95)** | 15 | 0 | 0 | 1 | 1 |
| **Dec 29** | 35 | **20** | 0 | **16 (115)** | 11 | 9 | **24** | 1 | 0 |

Dec 27–29 total: 94 tickets; 74 with a sub-96c Protected YES leg; 47 with stacked total rungs (314 extra rungs); 30 with in-play legs; 24 with NCAAB legs; 1 both `clean4` and all pregame.

### 9.2 Feed coverage at fill, by rule class (Dec 27–29, 5,522 unique ticket-legs)

| Rule class | Ticket-legs | In play | Start unknown | Sharp price present | Injury stamp ≤ 15 min | Book width ≤ 4c | Live-state stamp |
|---|---:|---:|---:|---:|---:|---:|---:|
| Protected YES ≥ 96c | 392 | 34 | 0 | 0 | 19 (4.8%) | 233 (59%) | 4 |
| Protected YES < 96c | 2,361 | 183 | 2 | 0 | 131 (5.5%) | 1,968 (83%) | 4 |
| Total-family | 1,023 | 177 | 23 | 298 (29%) | 0 | 981 (96%) | 57 |
| Spread / moneyline | 695 | 130 | 10 | 208 (30%) | 0 | 678 (98%) | 26 |
| Player NO | 368 | 1 | 12 | 0 | 0 | 326 (89%) | 1 |
| NCAAB | 683 | 64 | 408 (60%) | 0 | 0 | 378 (287 with no quote) | 64 |

The steam gate (CLA-882 `g4`) is `NOT_EVALUATED` on all 5,522. The sharp-price cache age is exactly 0 on 82 of the 298 total-family legs that have one, which is a cache-file age, not a poll age (CLA-635, CLA-882).

Reading:
- **Production tickets are far from the CLA-793 rule set.** That rule set is a research proposal that Blaine has not approved, so this is a distance measure, not a compliance failure: 79% of Dec 27–29 tickets carry a sub-96c Protected YES leg and half stack total rungs. On the Dec 3–26 evidence those two structures are where tickets lose (§3).
- **NCAAB on Dec 29 needs Blaine's confirmation.** 24 of 35 Dec 29 tickets carry NCAAB legs (683 ticket-legs, 60% with no verified start). The runbook standing order excludes NCAAB from live tickets unless Blaine changes it directly; CLA-881 recorded that production now allows it. I have seen no direct instruction either way, so this is a question for Blaine, not a finding of fault.
- **The feeds can gate by clock and quote shape, and almost nothing else.** No Protected or player leg has a sharp price, so steam cannot gate or boost the legs that anchor tickets. An injury stamp is present on about 5% of Protected legs. A live-state stamp is present on 32% of in-play total legs and 20% of in-play line legs.
- **Only 59% of 96c+ Protected legs were on a book 4c wide or tighter at fill.** That is the width flicker that removes anchors (CLA-874, CLA-881); the overlay handles it with one bounded re-read.

## 10. Spec: `cla890.rule_live_overlay.v1` (research proposal; needs Blaine's sign-off)

The overlay sits on top of `cla793.wf_leg_rules.v1`. **It never changes a leg's probability.** It only decides whether a leg may be placed now, must be re-read, must be replaced, or must wait.

### 10.1 Timing (all times PT; T = the leg's verified start)

| Step | Window | Source | Evidence |
|---|---|---|---|
| Candidate pool | T − 8 h to T − 10 min | Pool build | §2 (pregame timing is free); CLA-679 |
| Full rebuild | No older than 120 min at submit | Pool build stamp | CLA-675; §8 (draft shares 6 of 16 legs) |
| Verified start | `start_v = min(ESPN start, Odds API commence_time) − 10 min`; never `occurrence_utc` (it is the start + 170 min) | ESPN scoreboard, Odds API 5M feed | CLA-881, CLA-882 |
| Pregame gate | `start_v − now ≥ 0`; no verified start → fail closed | Clock | §2, §3, §6.3 |
| Submit re-read | Every leg re-quoted ≤ 60 s before submit; one extra re-read 60–120 s later for a width or 96c failure | Kalshi GET | §7, §9.2 |
| Injury fetch | Fresh fetch at submit; stamp ≤ 15 min for every player leg | ESPN / official report | §9.2 (stamp on 5% of legs); CLA-881 |
| NHL | No NHL leg and no Dabble finalize before goalie confirmations (about 2:30 PM) | Standing order | — |
| Dabble finalize | F = full rebuild time; F ≤ earliest selected start − 15 min; exactly 16 legs or `NO_SLIP` | Tracker / board | §8; CLA-778 |

### 10.2 Staleness checks (exact definitions)

- `feed_age_s = now − poll_stamp`, where `poll_stamp` is written when the Odds API 5M response is received. **Not** `sharp_age_min` (cache-file age; exactly 0 on 82 of 298 legs) and **not** the book's `last_update` (a poll stamp, per CLA-182…705). Fresh when `feed_age_s ≤ 600` (two cycles).
- `quote_age_s = now − kalshi_read_ts`. Fresh when ≤ 60 at submit. Pool rows carry no quote timestamp (CLA-801), so the pool build stamp is the only age available before the re-read. **CLA-793 §9.1 required `quote_age_s ≤ 900` on the selection quote; that field does not exist in pools, so the check moves to the submit re-read.**
- `width_c = round(100·(ask − bid))`, integer cents (a float comparison drops exact 2c and 5c cases; CLA-718, CLA-328). Tight when `width_c ≤ 5` (production uses 4) and `bid ≥ 0.30`.
- `line_move = main line now − main line at pool build`, from the Odds API 5M feed, same market family only (total move for total-family legs, spread move for spread legs; CLA-686). Trigger when `|line_move| ≥ 1.0` point (NBA, NFL, NCAAF), `≥ 0.5` goal (NHL) or `≥ 0.5` run (MLB). These thresholds are operating defaults, not fitted values; the action is a re-read, which costs nothing.
- `kalshi_move_hc = round(200·(mid_now − mid_60min_ago))`, in half-cents. Flag at `≤ −4` (2c). Log only.
- `inj_age_min = now − injury_fetch_ts`. Fresh when ≤ 15.
- `state_age_s` = age of the score-state read, for any in-play audit row. Fresh when ≤ 60.

### 10.3 Gate table: how each CLA-793 rule combines with the feeds

| Rule | Feed input | Check at submit | Action on failure |
|---|---|---|---|
| XK4 p = tight mid | Kalshi re-read | `width_c ≤ 5`, `bid ≥ 0.30`, `quote_age_s ≤ 60` | `REQUOTE` once, then drop the leg. p is never shifted by steam, news or phase (§5) |
| XK5 Protected YES ≥ 96c | Kalshi re-read | submit ask ≥ 0.96 | One re-read after 60–120 s; still under 0.96 → **switch player**. Never a tighter rung on the same player |
| XK6 one leg per player | — | per ticket | `REPLACE` with another player |
| XK8 shared-leg cap: 2 per wave **and 4 per slate across waves (new term)** | Wave ledger and slate ledger | copies in the wave ≤ 2 and copies on the slate ≤ 4 | `REPLACE` (§4: five legs on 8–11 of 18 tickets while every wave stayed at 2) |
| XB1 one total-family leg per game | Odds API total line | at most one rung per game, the safest; none in play | `REPLACE` with another game. Never a tighter rung on the same game |
| **C5 pregame only (new)** | Verified start | `start_v − now ≥ 0`; start known | `BLOCK` the leg (fail closed on unknown start) |
| NCAAB | Series | — | `BLOCK` (standing order) |
| Injury | Fetch stamp | `inj_age_min ≤ 15` for player legs | `HOLD` and fetch; a listed Out or Doubtful player → `REPLACE` |
| Line move | Odds API 5M | `feed_age_s ≤ 600`; move under threshold | `REQUOTE` the game's same-family legs; feed stale → `REQUOTE` and log `SHARP_STALE` (never `PASS` on a blind gate; CLA-650) |
| Kalshi steam | 60-min mid move | flag at ≤ −4 half-cents | Log only (`STEAM_DN2`); re-read already binds |
| **Boost** | — | — | **None.** Re-quote order is by width (widest first); that is the only use of feed data in ranking |

Ticket verdict: `BLOCK` if any leg is blocked; `REBUILD` if any leg needs `REPLACE`, `REQUOTE` or `HOLD`; otherwise `PASS`. Protected Picks stays enabled on every Kalshi ticket and `*PROT` stays mandatory on every YES player prop.

### 10.4 Pseudocode

```
def overlay(ticket, now, wave_ledger, slate_ledger, feeds):
    reasons = []
    for leg in ticket.legs:
        if leg.sport == "ncaab":                      reasons += [("B_NCAAB", leg)]
        start_v = min_known(feeds.espn_start(leg), feeds.odds_commence(leg))   # never occurrence_utc
        if start_v is None:                           reasons += [("B_START_UNVERIFIED", leg)]
        elif start_v - 600 <= now:                    reasons += [("B_INPLAY", leg)]          # C5, 10-min pad
        q = kalshi_reread(leg)                                                   # GET only
        w = round(100 * (q.ask - q.bid))
        if w > 5 or q.bid < 0.30:
            q = kalshi_reread(leg, wait_s=90); w = round(100 * (q.ask - q.bid))
            if w > 5 or q.bid < 0.30:                 reasons += [("Q_REQUOTE_WIDTH", leg)]
        if leg.is_prot_yes and q.ask < 0.96:
            q = kalshi_reread(leg, wait_s=90)
            if q.ask < 0.96:                          reasons += [("B_PROT_LT96", leg)]       # switch player
        if leg.is_player and feeds.inj_age_min(leg.player) > 15:
                                                      reasons += [("H_INJURY_FETCH", leg)]
        if leg.is_line and (feeds.age_s > 600 or abs(feeds.line_move(leg)) >= thr[leg.sport]):
                                                      reasons += [("Q_REQUOTE_LINE", leg)]
        leg.p = (q.bid + q.ask) / 2                                              # XK4: no offset, ever
    for player, legs in group(ticket.legs, by=entity):
        if len(legs) > 1:                             reasons += [("R_DUP_ENTITY", legs[1:])]
    for game, legs in group(total_family(ticket.legs), by=game):
        if len(legs) > 1:                             reasons += [("R_DUP_TOTAL_FAMILY", sorted(legs, key=ask, reverse=True)[1:])]
    for leg in ticket.legs:
        if wave_ledger.copies(leg) > 2 or slate_ledger.copies(leg) > 4:
                                                      reasons += [("R_COPY_CAP", leg)]        # XK8 + slate term
    verdict = "BLOCK" if any(r.startswith("B_")) else "REBUILD" if reasons else "PASS"
    return shadow_row(ticket, reasons, verdict, action="log_only", would_place=False)
```

Replacement always follows the standing rule: a different player or a different game, never a tighter rung.

### 10.5 Executed shadow stage and schema

The census in §9 is the stage's output. It ran in `jq` on the 173 fill tickets of Dec 23–29 and wrote `CLA-890_scripts/shadow890_tickets.jsonl` (one row per ticket; outcome fields null).

| Slate | Tickets | PASS | REBUILD | BLOCK |
|---|---:|---:|---:|---:|
| Dec 23 | 17 | 0 | 0 | 17 |
| Dec 25 | 22 | 0 | 6 | 16 |
| Dec 26 | 40 | 20 | 0 | 20 |
| Dec 27 | 28 | 0 | 4 | 24 |
| Dec 28 | 31 | 0 | 1 | 30 |
| Dec 29 | 35 | 0 | 0 | 35 |

The 20 Dec 26 `PASS` tickets include the 18 clean tickets of §4. **A `PASS` is a structural statement, not a prediction of a win.** Those tickets still lost on copied NO ceilings; this stage has no wave or slate ledger, so `R_COPY_CAP` was not evaluated.

```json
{"schema":"cla890.rule_live_ticket.v1","slate":"2026-12-26","c":"KXMVECROSSCATEGORY-S20262DCNM4Q4RAERKC4V-U4DDNCSQA",
 "tag":"D26W2_80_250X","placed_utc":1798311145,"n_legs":36,
 "prot_lt96":0,"prot_ge96":0,"ncaab":0,"dup_entity":0,"dup_total_family":0,
 "n_inplay":0,"n_inplay_early":0,"n_start_unknown":0,"n_wide":0,"n_no_quote":0,
 "line_legs":0,"line_sharp":0,"prot_legs":0,"prot_inj_fresh":0,"p_ticket_ask":0.0038,
 "clean4":true,"live_ok":true,"reasons":[],"verdict":"PASS",
 "action":"log_only","would_place":false,"miss":null,"won":null}
```

Per-leg row for the live version (not yet emitted; fields the stage needs at submit):

```json
{"schema":"cla890.rule_live_leg.v1","leg_key":"<ticker>|<side>","sport":"nba","rule_class":"PROT_GE96",
 "start_v_utc":0,"start_source":"min(espn,odds_api)-600","lead_min":0,"phase":"PREGAME",
 "bid":0.0,"ask":0.0,"width_c":0,"quote_age_s":0,"rereads":0,"p_leg":0.0,
 "feed_age_s":0,"line_move":0.0,"kalshi_move_hc":0,"inj_age_min":0,"wave_copies":0,
 "reasons":[],"leg_action":"KEEP","replace_rule":"SWITCH_PLAYER_OR_GAME_NEVER_TIGHTER_RUNG"}
```

**Validator:** core six sports only; `action == "log_only"` and `would_place == false`; `clean4` equals the conjunction of its four counts; `verdict == "PASS"` implies an empty `reasons`; `p_leg` equals the mid of the last re-read; no outcome field is filled for a game on or after 2026-12-27.

## 11. Pre-registered promotion criteria (frozen now; outcomes for Dec 27 onward stay sealed until Blaine opens them)

| ID | Population | Statistic | Bar for Blaine review |
|---|---|---|---|
| P890-1 | C5: rule-passing legs placed in play | gap vs fill ask, game-clustered | t ≤ −3.0 on ≥ 600 legs over ≥ 60 games, negative in both chronological halves. Until then C5 is a fail-closed compliance gate, not a proven selector |
| **P890-2** (replaces P793-6) | Rule-clean shadow tickets | miss ratio on **unique legs**, clustered by slate; ticket-weighted ratio and max copies per leg reported beside it | Audit the passing classes only if the unique-leg ratio is ≥ 1.10 on ≥ 3 distinct slates and ≥ 300 unique legs with slate-clustered z ≥ 2. A ticket-weighted ratio alone never triggers |
| P890-3 | XK8 wave and slate ledgers | share of ticket-legs with more than 2 copies in a wave or more than 4 on a slate; max copies per leg per slate | Report weekly; target 0. No hit-rate claim attaches. The slate value of 4 is a default for Blaine to set |
| P890-4 | XB1 in play | split rate of stacked total ladders by phase | ≥ 40 stacked games per phase before any change to "safest rung only, none in play" |
| P890-5 | Dabble finalize | final rebuild against early draft, paired by date | Any accuracy claim needs t ≥ 3 on ≥ 40 dates. The rebuild rule stays regardless (no cost) |
| P890-6 | Stacked-rung fill pricing | residual of ln eff for stacked against non-stacked fills within the same wave | ≥ 30 within-wave pairs, t ≥ 3. Passive data only; new quote requests need Blaine's approval (GB-145) |
| P890-7 | L890-TT-EARLY: tail-total NO placed 120+ min pregame, one per game, safest rung | gap vs mid | Merged into P793-2: t ≥ 3.0 on ≥ 150 games, positive in both halves |
| P793-1 (unchanged) | Any probability offset, including rule × phase | Brier(corrected − price) | z ≤ −3.0 and better in ≥ 3 of 4 weekly folds. Rule × phase is at z −1.80: not met |

Any rule that changes a leg probability still needs a forward t ≥ 3.0 and Blaine's sign-off. None is proposed.

## 12. Multiple-testing ledger (this pass)

| Test | Looks | Max \|z\| | Result |
|---|---:|---:|---|
| First pass on the gate-price column (discarded, §1.2) | ≈ 150 | — | Wrong price basis; not reported |
| T1 leg cells: status × phase, lead, class, week, date | 75 | 2.18 (sub-96c Protected, pregame) | In-play PASS −3.4 pp, z −1.83 |
| T2 ticket cells and dose-response | 40 | 7.02 (non-clean; shared legs) | Compliance and live share separate tickets |
| T2 rescue against placebo | 12 | ≥ 3.8 (structural, Poisson bound) | In-play removal = chance |
| T3 W4 clean drill-down | 5 | — | One slate, five copied legs |
| T4 walk-forward offsets | 17 | 1.84 | z −1.80 pooled; bar not met |
| T5 total-family by phase, lead, sport, stacking | 48 | 3.6 (zero-miss cell; artefact) | XB1 confirmed; L890-TT-EARLY shadow |
| T5 fill-price residuals (no outcomes) | 10 | — | No detectable stack discount |
| T6 Protected floors by phase | 15 | 2.18 | XK5 holds in every phase |
| T7 Dabble early against final | 6 | sign test p 0.057 | Rebuild at finalize |
| T8 census (no outcomes) | 0 | — | Descriptive |
| **Total** | **≈ 380** | | **0 promotions** |

Running total for this topic: about 1,215 looks through CLA-793 plus about 380 here, roughly 1,600 looks with 0 promotions.

## 13. Limitations [Maya]

- **Clock coverage.** 61 PASS legs and 4 tickets have no verified start. The in-play flag rests on CLA-873's repaired clock (order-created time against ESPN or nflverse starts); I did not rebuild it.
- **Match rate.** 9,140 of 10,953 panel rows matched a fill ask; 55 of 277 tickets are incomplete and are left out of ticket tables.
- **In-play evidence is thin by game.** 482 PASS in-play legs sit on 48 games and 9 dates; the first-hour cells sit on 11–12 games each.
- **Tickets share legs.** Ticket z-scores and the placebo comparison treat tickets as independent. §4 shows how misleading that can be on one slate.
- **Totals have no quote path.** Steam on total-family legs was not testable; §6 uses fill asks only.
- **The fill-price test is underpowered** (19 stacked pregame fills, date effects of ±0.4) and uses a two-regressor baseline.
- **The Dabble replay uses Kalshi tracker mids,** not Dabble's board, and "last quote" is per leg.
- **The forward census uses CLA-882's replay rows as given.** Its phase field comes from the fill row's clocks; 9 Dec 29 tickets have legs with no start at all.
- **Thresholds in §10.2 for line moves are operating defaults,** not fitted or validated values.
- **No Python was executed.** The jq outputs are the reference; the pseudocode in §10.4 has not been run.

## 14. Files (`research/claude_architect/reports/CLA-890_scripts/`)

| File | Content |
|---|---|
| `README.md` | Definitions, traps and program bodies |
| `t890.jsonl` | 10,953 ticket-legs tagged with rule flags and phase (gate-price basis; intermediate) |
| `j890.jsonl`, `j890b.jsonl` | The same rows joined to fill asks; `j890b` recomputes the 96c flags on the fill ask (analysis input) |
| `tk890.jsonl` | 277 ticket rows (fill-ask basis) |
| `q1_ticket_clean_x_live.json` | §3 |
| `q2_leg_rule_x_phase.json` | §2, §7 |
| `q3_xb1_total_family_x_live.json` | §6.1, §6.2 |
| `q4_ticket_rescue_placebo.json` | §3 |
| `q5_wf_offset_rule_x_phase.json` | §5 |
| `q6_forward_compliance_census.json`, `q7_forward_staleness_by_rule_class.json` | §9 |
| `q8_dabble_d3x_early_vs_final.json` | §8 |
| `q9_w4_clean_drilldown.json` | §4 |
| `q10_prot96_exact_and_live_by_week.json` | §2, §6.2, §7 |
| `q11_fill_eff_stacked_total_rungs.json` | §6.3 |
| `shadow890_tickets.jsonl` | §10.5 shadow rows (173 tickets, outcome fields null) |
| `multiple_testing_ledger.jsonl` | §12 |
