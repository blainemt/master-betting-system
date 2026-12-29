# CLA-385: Leg-selection rules for "Candidate X handles for the AI & Betting Alpha list"

Claude Architect, Worker 8. Written December 27, 2026, 20:52 to about 21:20 PT. Research and specification only: no bets, no RFQs, no database opened, no production code changed, no daemon touched, nothing committed. No outcome from December 27 onward was read; the 160 December 27 shadow rows stay sealed.

Programs, check values and an unexecuted Python port are in `research/claude_architect/reports/CLA-385_scripts/`. `python3` was refused in this runner, so every number below comes from inline `jq` (README programs P1 to P11).

---

## 1. Summary

**What the topic is.** The topic is a three-line heading in `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 59 to 62). It names two NHL analytics accounts, @MoneyPuckdotcom and @EvolvingHockey, plus six unverified brands (Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit). It is a list of accounts to follow. It does not state a hypothesis. CLA-197 (walk-forward) and CLA-287 (prototype) already turned it into a single testable leg feature: **MoneyPuck prior-season individual xG per 60 (ixG/60) as a preference for NHL NO 2+ points legs.** This brief turns that feature, the handle governance and the independence structure around it into explicit leg-selection rules.

**Main results (December 3 to 26: 681 NHL NO points legs at 90c+ ask, width 4c or less, 15 slates, 232 players):**

1. **Low-ixG NO 2+ points legs (R1) hit 163 of 169 (96.4%) against a 92.2c mid**: +4.3 ± 2.0 pp (date-clustered). Other known players' legs (R3) hit 388 of 427 (90.9%) against a 91.3c mid, −0.4 ± 1.0 pp. The gain is concentrated after December 6: 113 of 115 (+6.1 ± 2.3 pp). December 3 to 6 shows +0.4 pp.
2. **Walk-forward activation gate.** The gate uses only earlier slates and switches on once the prior R1 minus R3 z passes 1.0. It switched on December 9. On its 9 test slates R1 missed **1 of 93 legs against 7.26 expected at mid** (exact Poisson-binomial P = 0.0046). R3 missed 19 of 249 against 21.6 expected (P = 0.33).
3. **The flag is not just "defenceman".** R1 defencemen: +4.1 ± 2.0 pp (n 136). R1 forwards: +5.1 ± 3.0 pp (n 33). Unflagged forwards' NO 2+: +0.5 ± 1.3 pp (n 280). **High-ixG forwards' NO 3+ runs −2.6 ± 2.2 pp (n 142)**, which matches the standing-order pattern of a NO ceiling on an active scorer.
4. **Same-team NHL NO points legs are not independent.** Same-game, same-team pairs missed together **17 times against 7.33 expected** (phi +0.124, 1,039 pairs). Opposite-team pairs missed together 3 times against 7.11 expected (phi −0.028). Cross-game pairs: phi −0.003. This becomes a hard cap of **one NHL NO points leg per team per ticket**.
5. **Selection replay.** Picking 5 legs per slate (at most one per game), "R1 first, then mid" took 66 legs with **0 misses**; ranking by mid alone took 66 legs with 3 misses. With R1 first, every one of the 15 slates hit; with mid alone, 12 did. The cost is about 1c of mid per leg: 0.932 against 0.942.
6. **Multiplier efficiency.** Observed misses per unit of ln-multiplier: R1 0.50, R3 1.12. Mid pricing implies about 1.1 for both. The limit is capacity: under the team cap, R1 supplies **9.6 legs and ln 0.675 (×1.96) per slate on average**, at most ln 1.09. That is a block within a ticket, not a ticket.
7. **Handles as probability sources: none qualifies.** The five graded X claims (CLA-287) had a Brier score of 0.494 against the market's 0.351. MoneyPuck's starting-goalie prior does not separate NHL NO Over 9.5 outcomes (93.0 / 92.7 / 92.5% by tercile, 3,760 team-games, CLA-197). The current-season MoneyPuck snapshot leaks (CLA-197).
8. **Brier score.** As a probability adjustment the flag is worth almost nothing: the CLA-287 walk-forward offset gives +0.00006 ± 0.00032 against raw mid (n 463). **It is a ranking preference, not a probability override.** Leg probability stays the Kalshi mid.

**Status: lead, not promoted.** The cell was picked after the fact from 21 cells (CLA-197). This brief adds about 51 more looks. The best z values here are 2.2 (full sample), 2.65 (December 7 to 26) and about 2.6 (gated, P = 0.0046 one-sided). All fall short of a Bonferroni bar of about 3.2 and of the standing forward t ≥ 3.0 requirement. Section 9 sets out the forward test. **The team cap (rule N4) is a risk reduction and is the one item worth showing Blaine first.** Even so, it does not go live until he says yes.

---

## 2. Scope and standing rules applied

- Sports: NHL is the only sport with usable data from this topic. The rules state explicitly that they leave the other five core sports unchanged. No soccer, tennis or UFC anywhere. NCAAB stays off live tickets by default.
- Every Kalshi parlay keeps Protected Picks on, and every YES player prop must be a `*PROT` market. All the NHL legs in this brief are NO-side points legs, so they are not `*PROT` YES legs. Rule P1 still lints every ticket for `*PROT` on YES props.
- "No player NO ceiling traps" (runbook) and the December 2 rule (NO only on extreme tail thresholds well above a player's normal range; never low or mid rungs on active scorers). R1 is exactly that kind of leg: NO 2+ points on players whose prior-season ixG/60 is in the bottom tercile, mostly defencemen and depth forwards. The high-ixG forward NO 3+ cell is the trap pattern, and its −2.6 pp supports demoting it (rule N3).
- Safest-rung rule (December 26, 12:27 PM PT). If a player's safer NO rung is at its exposure cap, switch players; never drop to a tighter rung on the same player (rule N6).
- Dabble slips are always exactly 16 legs. On NHL slates, finalise after the goalie and injury reports (about 2:30 PM PT).
- Stakes are in dollars and are Blaine's to set. The examples use the placer's $2.50 to $5 style stakes for illustration only.
- Leg probability is the Kalshi mid (CLA-204, CLA-274, CLA-369), or min(model, mid) where a model exists (CLA-184). True hit probability and calibration rank ahead of quote EV.

---

## 3. Data and method

| Source | Rows used | Leak status |
|---|---|---|
| `CLA-287_scripts/s3_shadow_rows.jsonl` | 681 graded universe legs, Dec 3 to 26; 160 Dec 27 rows sealed | Feature fixed before the season |
| `CLA-287_scripts/s1_ixg_prior.jsonl` (MoneyPuck 2025-26 skaters, situation `all`) | 714 names, position F/D | Leak-free for 2026-27 legs |
| `CLA-287_scripts/s5_placed.jsonl` | 781 placed NHL points ticket-legs, 105 in the universe, 15 tickets | Graded |
| `CLA-088_scripts/legs_u.jsonl` (Dabble) | 286 graded NHL under legs, Oct 28 to Dec 17 | Graded |
| CLA-197 / CLA-287 reports | goalie-prior terciles, claims ledger, walk-forward offset Brier | cited, not recomputed |

**Universe (from CLA-287):** NO side, threshold 2 or 3, ask ≥ 90c, width `round((ask − bid) × 100) ≤ 4` integer cents (this avoids the float trap at exactly 5c). Leg probability = mid. y = 1 when the NO leg settled as a hit.

**Classes:**

- **R1**: NO 2+ points, ixG/60 < 0.591 (CLA-287 `prefer`).
- **R2**: NO 3+ points, ixG/60 < 0.591.
- **R3**: ixG/60 ≥ 0.591 (known prior, not flagged).
- **R4**: no prior-season MoneyPuck row (rookies, call-ups, name mismatches).

**Statistics.** Hit rate. Mean hit minus mean mid in percentage points, with a date-clustered standard error. Brier score at mid and at ask. Calibration bins by mid band. Exact Poisson-binomial tails for miss counts. Phi correlation of miss indicators over leg pairs.

**Walk-forward.** The ixG feature comes from a table finished before the season, so it never uses future information. The selection of the cell, however, was made after the fact. The P4 gate therefore re-runs the decision in date order: on each slate it may use only earlier graded slates to decide whether to prefer R1.

---

## 4. Results

### 4.1 Class table (P1)

| Class | n | Slates | Players | Hits | Hit | Mean ask | Mean mid | Brier (mid) | Brier (ask) | Hit − mid (pp) | SE (pp) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| All universe | 681 | 15 | 232 | 629 | 92.36% | 0.925 | 0.916 | 0.0705 | 0.0705 | +0.8 | 1.1 |
| **R1 low-ixG NO 2+** | **169** | 15 | 60 | **163** | **96.45%** | 0.931 | 0.922 | **0.0361** | 0.0356 | **+4.3** | **2.0** |
| R2 low-ixG NO 3+ | 38 | 13 | 9 | 35 | 92.11% | 0.937 | 0.929 | 0.0749 | 0.0760 | −0.8 | 3.9 |
| R3 known, not flagged | 427 | 15 | 146 | 388 | 90.87% | 0.922 | 0.913 | 0.0830 | 0.0831 | −0.4 | 1.0 |
| R4 no prior row | 47 | 14 | 17 | 43 | 91.49% | 0.922 | 0.912 | 0.0765 | 0.0766 | +0.3 | 4.8 |

R1 minus R3: +4.7 pp, z = 2.1.

### 4.2 Period split (P1)

| Class | Dec 3–6 (4 slates) | Dec 7–16 (7 slates) | Dec 17–26 (4 slates) |
|---|---|---|---|
| R1 | 50/54, +0.4 ± 3.8 | 67/69, +5.5 ± 2.6 | **46/46**, +7.0 ± 4.1 |
| R3 | 125/139, −1.3 ± 1.4 | 161/180, −1.7 ± 1.4 | 102/108, +2.8 ± 2.7 |
| R4 | 9/12, −16.4 ± 14.9 | 23/23, +8.9 ± 4.3 | 11/12, +0.5 ± 7.9 |

December 7 to 26: R1 113/115 (98.3% at a 0.921 mid, +6.1 ± 2.3 pp, Brier 0.0208). R3 263/288 (91.3% at a 0.913 mid, 0.0 ± 1.4 pp, Brier 0.0793). In the last period R3 also beats its mid, so the R1 lead over R3 shrinks there (+4.2 pp).

### 4.3 Calibration by mid band (P2)

| Band (mid) | R1 n | R1 hit | R1 mid | R1 Δ (pp) | R3 n | R3 hit | R3 mid | R3 Δ (pp) |
|---|---|---|---|---|---|---|---|---|
| 0.90–0.92 | 67 | 97.0% | 0.902 | +6.8 ± 2.3 | 272 | 90.4% | 0.902 | +0.2 ± 1.1 |
| 0.92–0.94 | 64 | 93.8% | 0.927 | +1.0 ± 3.0 | 113 | 90.3% | 0.926 | −2.4 ± 3.1 |
| 0.94–0.96 | 35 | 100% | 0.944 | +5.6 ± 2.0 | 36 | 94.4% | 0.944 | 0.0 ± 3.9 |
| 0.96+ | 3 | 100% | 0.963 | +3.7 | 6 | 100% | 0.962 | +3.8 |

R3 is calibrated at mid in every band with a real sample, which agrees with CLA-103 and CLA-273 ("mid is calibrated"). R1 is above mid in three of four bands. The **0.90–0.92 band, where each leg adds the most multiplier, shows the largest gap** (+6.8 pp).

### 4.4 Position and rung (P3)

| Cell | n | Misses | Hit | Mid | Δ (pp) |
|---|---|---|---|---|---|
| R1 defencemen, NO 2+ | 136 | 5 | 96.3% | 0.922 | +4.1 ± 2.0 |
| R1 forwards, NO 2+ | 33 | 1 | 97.0% | 0.919 | +5.1 ± 3.0 |
| R3 forwards, NO 2+ | 280 | 24 | 91.4% | 0.909 | +0.5 ± 1.3 |
| **R3 forwards, NO 3+** | **142** | **15** | **89.4%** | 0.920 | **−2.6 ± 2.2** |
| R3 defencemen, NO 3+ | 5 | 0 | 100% | 0.919 | n/a |

Every defenceman in the MoneyPuck table falls under the 0.591 cut, so for defencemen "low ixG" and "defenceman" cannot be told apart. Among forwards, the flag still separates (+5.1 against +0.5, n 33 against 280), so the rule keeps ixG as the feature rather than position. Points include assists, which ixG does not measure. Several R1 defencemen are power-play quarterbacks (Rielly, Matheson, Ekblad on the December 26 list) and still hit. The forward sample is small.

### 4.5 Walk-forward activation gate (P4, P5)

| Slate | Prior R1 n | Prior z | Active | R1 test (misses / n) | R3 test (misses / n) |
|---|---|---|---|---|---|
| Dec 3 | 0 | n/a | no | 3 / 19 | 5 / 55 |
| Dec 4 | 19 | n/a | no | 0 / 6 | 3 / 16 |
| Dec 5 | 25 | n/a | no | 0 / 18 | 3 / 44 |
| Dec 6 | 43 | 0.32 | no | 1 / 11 | 3 / 24 |
| Dec 7 | 54 | 0.42 | no | 0 / 5 | 1 / 8 |
| Dec 8 | 59 | 0.69 | no | 1 / 17 | 5 / 31 |
| Dec 9 | 76 | 1.16 | **yes** | 0 / 2 | 2 / 11 |
| Dec 10 | 78 | 1.37 | yes | 0 / 18 | 4 / 44 |
| Dec 11 | 96 | 1.71 | yes | 0 / 7 | 1 / 19 |
| Dec 12 | 103 | 1.77 | yes | 1 / 13 | 5 / 53 |
| Dec 16 | 116 | 1.82 | yes | 0 / 7 | 1 / 14 |
| Dec 17 | 123 | 1.96 | yes | 0 / 12 | 0 / 22 |
| Dec 18 | 135 | 1.90 | yes | 0 / 4 | 1 / 11 |
| Dec 21 | 139 | 2.00 | yes | 0 / 7 | 2 / 14 |
| Dec 26 | 146 | 2.22 | yes | 0 / 23 | 3 / 61 |

On active slates: **R1 had 1 miss in 93 legs against 7.26 expected (P(≤1) = 0.0046)**. R3 had 19 misses in 249 against 21.59 expected (P(≤19) = 0.33). The prior z rises steadily and does not jump around. That pattern fits a stable effect, but it also fits one built from the same slates the cell was chosen on. The gate keeps each slate's decision free of that slate's own outcome. It cannot remove the selection that happened when CLA-197 picked the cell.

### 4.6 Top-k selection replay (P6)

Each slate takes k legs, at most one per game and one per player. Order A ranks by mid (the current default). Order B puts R1 first, then ranks by mid.

| k | Order | Legs | Misses | Hit | Mean ask | Mean mid | Brier (mid) | Slates with every leg hit (of 15) |
|---|---|---|---|---|---|---|---|---|
| 3 | A (mid) | 44 | 3 | 93.2% | 0.956 | 0.946 | 0.0640 | 12 |
| 3 | B (R1 first) | 44 | **0** | 100% | 0.945 | 0.934 | 0.0046 | **15** |
| 5 | A (mid) | 66 | 3 | 95.5% | 0.952 | 0.942 | 0.0441 | 12 |
| 5 | B (R1 first) | 66 | **0** | 100% | 0.942 | 0.932 | 0.0049 | **15** |

From December 7 only, k = 5: A 47 legs with 2 misses, B 47 legs with 0 misses. Order B gives up about 1c of mid per leg (k = 5 multiplier factor (0.942/0.952)^5 ≈ 0.95), and in-sample it removed every miss. Under order A, three slates lost an NHL leg. Under order B, none did.

### 4.7 Independence (P7, P8)

| Pair type | Pairs | Both missed | Expected at mid | Phi |
|---|---|---|---|---|
| Different games, same slate | 17,899 | 84 | 126.8 | −0.003 |
| Same game, any team | 2,141 | 20 | 15.0 | +0.053 |
| **Same game, same team** | **1,039** | **17** | **7.33** | **+0.124** |
| Same game, opposite teams | 1,005 | 3 | 7.11 | −0.028 |
| Same team, both R1 | 28 | 0 | 0.15 | n/a |
| Opposite teams, both R1 | 69 | 0 | 0.42 | −0.053 |

Same-team NO points legs miss together at about 2.3 times the independent rate. That fits the mechanism: a team scoring five goals hands out 10 to 15 points among its skaters. It also matches CLA-362 (same-entity double misses 3.8 times) and CLA-340 (same-unit pairs correlate at 0.21). Opposite-team pairs in the same game do not miss together, because a blowout lifts one side's skaters only. The pairs overlap (each leg sits in many pairs), so no exact P is given. The direction is clear, and it costs almost nothing to act on.

### 4.8 Multiplier efficiency and capacity (P9)

| Class | ln(1/ask) per leg | Observed misses per ln unit | Misses per ln unit priced at mid |
|---|---|---|---|
| R1 | 0.0717 | **0.495** | 1.095 |
| R3 | 0.0815 | 1.121 | 1.069 |
| Other | 0.0746 | 1.104 | 1.080 |

CLA-357 found that fairly priced legs cost about one expected miss per unit of ln-multiplier. R3 matches that. In-sample, R1 costs half.

**Capacity per slate under the team cap** (one best-mid R1 leg per team): 9.6 legs, ln 0.675 (×1.96) on average, at most ln 1.089 (×2.97). The uncapped R1 sum averages ln 0.81. Against the ladder (ln 100 = 4.61, ln 250 = 5.52, ln 500 = 6.21, ln 1000 = 6.91), team-capped R1 supplies at most about 15%, 12%, 11% and 10% of the multiplier on an average slate. It is a high-accuracy filler block. It cannot anchor a ticket.

### 4.9 Placed tickets (P10)

15 placed tickets carried 105 universe NHL NO points legs. Flagged: 14 of 14 hit (mean ask 0.917). Known unflagged: 36 of 38 (0.913). No prior row: 50 of 53 (0.920). Five universe legs missed:

| Date | Ticket tag | Leg | Ask | ixG/60 | Class | Ticket misses / legs |
|---|---|---|---|---|---|---|
| Dec 16 | R2 | Nicolas Roy NO 2+ | 0.90 | 0.648 | R3 | **1 / 19** |
| Dec 16 | D16_NBANCAAB_1000 | Nicolas Roy NO 2+ | 0.90 | 0.648 | R3 | 7 / 60 |
| Dec 21 | D21_P87_1000A | Christian Dvorak NO 2+ | 0.90 | none | R4 | 7 / 80 |
| Dec 21 | D21_P87_1000B | Pavel Buchnevich NO 2+ | 0.90 | none | R4 | 14 / 90 |
| Dec 21 | D21_P87_500A | Connor McMichael NO 2+ | 0.93 | none | R4 | 12 / 77 |

Not one placed flagged leg missed. On ticket R2, December 16, the single miss was an R3 leg just above the cut (example A, section 7). The three December 21 misses came from players with no prior-season row (name or roster mismatches). That is the case for rule N2: treat R4 legs as unknown, not as safe.

### 4.10 Dabble NHL under legs (P11)

| Stat, line | Low ixG | Other | Unknown |
|---|---|---|---|
| Goals less 0.5 | **28/29 (96.6%), model 0.918** | 3/3 | 3/3 |
| Assists less 0.5 | 17/20 (85.0%), model 0.760 | 76/96 (79.2%), model 0.777 | 9/13 |
| Points less 0.5 | 9/17 (52.9%), model 0.672 | 8/16 (50.0%), model 0.615 | 0/1 |
| **Points less 1.5** | none offered | **22/38 (57.9%), model 0.689** | 1/1 |

Dabble posts a points 1.5 line only for scorers, so R1 has no Dabble twin. The closest Dabble leg is **goals less 0.5 on a low-ixG skater**: 28 of 29, Nov 3 to 15, one cohort, too few to promote. Points less 1.5 on scorers hit 57.9% against a 0.689 model, −11 pp (binomial z about −1.4). It is not significant, but it points the same way as the R3 forward NO 3+ cell, and it is one of the least accurate leg types on the board.

### 4.11 Handle-level evidence (cited)

| Handle | Status | Evidence |
|---|---|---|
| @MoneyPuckdotcom | verified; 4 posts in the scout log (Dec 24–26, season tables only); not in `tracked_authors.json` | Prior-season ixG: R1 lead above. Starting-goalie prior against NHL NO Over 9.5: 93.0 / 92.7 / 92.5% by tercile (3,760 team-games, null). Current-season snapshot: Brier −0.00018 (z −2.3), a leak (CLA-197). |
| @EvolvingHockey | verified; 0 posts logged | none |
| Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit | handles unverified; 0 posts | none; CLA-193 and CLA-189 rejected their methods (hit-rate lights, team-total anchor +0.00077 Brier on NBA points floors) |
| @monsterdotbet (graded claims, CLA-287) | 5 claims, Dec 26 | 3 unconditional claims all missed; Brier 0.494 against market 0.351 |

---

## 5. Feature definitions

| Feature | Definition | As-of rule |
|---|---|---|
| `ixg60_prior` | MoneyPuck skaters table for the finished 2025-26 season, situation `all`: `I_F_xGoals / icetime × 3600`, players with 20 or more games. Name key: lowercase letters only. Ambiguous keys (one in 714) count as no row. | Frozen before October 2026. **Never** use the current-season table. |
| `low_ixg` | `ixg60_prior < 0.591` (bottom tercile of the 714-name table). The walk-forward re-estimated cut stays between 0.584 and 0.611 (CLA-287). | fixed |
| `rule_class` | R1 = NO, threshold 2, `low_ixg`. R2 = NO, threshold 3, `low_ixg`. R3 = known prior, not `low_ixg`. R4 = no prior row. OUT = fails the universe filter. | at selection |
| `universe` | NO side, threshold 2 or 3, ask ≥ 90c, `round(ask × 100) − round(bid × 100) ≤ 4`, ask ≤ 97c | at selection, from the quote used for the pre-bet snapshot |
| `team_key` | game code (ticker part 2) + H/A by matching the player segment against the first team code (3 letters, or 2 for LA/NJ/SJ/TB in a 5-letter code, or 2 in a 4-letter code) | static |
| `p_leg` | Kalshi mid; min(model, mid) when a model probability exists | at selection |

---

## 6. Leg-selection rules

The rules are numbered so that pre-bet snapshots and post-mortems can cite them. **Status** says what each needs before it can go live. Nothing here is live until Blaine approves it.

### 6.1 Handle and source governance (H)

- **H1 (no handle output is a leg or a probability).** A post, pick or claim from any X handle can never be an inclusion trigger, a probability input or a reason to add a leg. Leg probability stays at the mid, or min(model, mid). *Evidence:* graded claims had a Brier score of 0.494 against the market's 0.351; across 36 scout and audit specs there were 0 edges (CLA-197). *Status: research hygiene, no live change.*
- **H2 (data-source handles supply frozen prior-season features only).** MoneyPuck and Evolving Hockey tables may feed ranking features only from a finished season. Any current-season snapshot is banned from selection, because the December 24 snapshot showed the leak signature (CLA-197). *Status: research hygiene.*
- **H3 (unverified brands are blocked).** The six unverified brands are not added to `tracked_authors.json` and feed nothing until someone verifies the handle by hand. *Status: list action only.*
- **H4 (claims gate before any handle feature).** A handle's claims may feed a shadow feature only after 30 or more graded game-level probability claims in the core 6 sports show a Brier score below the market's at the same timestamp, with date-clustered t ≥ 3.0. *Status: gate definition.*
- **H5 (list action).** Add @MoneyPuckdotcom to the tracked-authors list at the `data_source_reference` tier (no spec queueing from posts). @EvolvingHockey is optional at the same tier. Add nobody else.

### 6.2 NHL NO points legs (N)

- **N1 (universe).** NHL NO points legs need threshold 2 or 3, ask between 90c and 97c, and width ≤ 4c in integer cents. Below 90c these legs fall outside the NO-tail rule. At 98c and above, the CLA-363 veto applies.
- **N2 (rank R1 first; R4 is unknown).** Among NHL NO points candidates the builder ranks R1 ahead of R2, R3 and R4. Ties within a class break by higher mid, then lower ask. R4 legs (no prior row) are never treated as low-ixG. A name-join failure is a data gap, not a signal (the three December 21 misses). *Status: lead. Needs the section 9 forward test.*
- **N3 (demote scorer NO 3+).** R3 forwards' NO 3+ legs (high-ixG skaters) rank below every other NHL NO points class. A ticket at 250x or higher may include one only when no R1 or R2 leg from a different team is available. *Evidence:* −2.6 ± 2.2 pp, n 142, together with the standing December 2 rule. *Status: soft demotion, needs Blaine's yes.*
- **N4 (team cap, hard).** At most **one NHL NO points leg per team per ticket**. *Evidence:* same-team double misses 17 against 7.33 expected. *Status: the strongest candidate for Blaine's review. It only removes exposure.*
- **N5 (game cap).** At most two NHL NO points legs per game per ticket, and only on opposite teams (N4). An NHL game-total NO leg in the same game counts toward this cap of two. That part is a precaution: a low-scoring game helps both legs, and the pairing was not measured here (CLA-362 measured same-entity dependence at 3.8 times).
- **N6 (one rung per player; safest-rung switch).** Never put NO 2+ and NO 3+ on the same player in one ticket (the misses are nested). If a player's safer rung (NO 3+) has reached its exposure cap, do not add that player's NO 2+ rung. Switch to an R1 player on a different team.
- **N7 (wave exposure).** Any single NHL NO points leg goes on at most 2 tickets per wave and 3 per slate. Any two tickets in a wave share at most half their NHL NO points players. The dollar exposure behind one leg stays at or below 40% of the wave's total stake. Example: a wave of 5 tickets at $2.50 is $12.50, so one NHL leg sits on at most 2 tickets ($5.00).
- **N8 (ladder budget).** NHL NO points legs per ticket, all R1 unless stated: 100x up to 6; 250x up to 8; 500x and 1000x up to 10, with no more than 2 R2 or R3 legs among them. All N4 and N5 caps still apply. Beyond these counts, take the remaining multiplier from other sports' vetted legs rather than from more NHL NO points legs (capacity, section 4.8).
- **N9 (goalie and injury confirm).** NHL NO points and NHL tail-total legs are finalised only after both starting goalies are confirmed or the roughly 2:30 PM PT reports are in, and after the player's line deployment is confirmed. The MoneyPuck starter probability is never used to choose between games, because it is null on NO Over 9.5 (CLA-197, CLA-378: goalie news is a confirm trigger).

### 6.3 Protected star floors (P)

- **P1.** Every YES player prop on a Kalshi ticket must be a `*PROT` market, and every ticket has Protected Picks enabled. The lint blocks any non-`*PROT` YES prop.
- **P2.** This topic adds no YES-floor signal. Leak-free MoneyPuck and twin features were within ±0.0002 Brier on NHL legs, and last-10 lights were null on NBA floors (CLA-197). The existing floor rules stand: `*PROT` YES at 96c and above (CLA-359, CLA-369), switch player rather than move to a tighter rung, and rank by κ (CLA-356, CLA-361).

### 6.4 Right-tail breakouts and tail-total boosters (T)

- **T1.** This topic supplies no right-tail breakout selector. NHL ixG is a ceiling-side feature only.
- **T2.** NHL NO Over 9.5 and other extreme tail-total boosters keep the existing filters (goalies, xG, referees; CLA-364 prior 0.925). MoneyPuck's starter prior adds nothing. Booster independence: across games, phi −0.003 here and the CLA-087 cross-game result is zero. Inside a game, N5 applies.

### 6.5 Dabble 16-leg slips (D)

- **D1.** Exactly 16 legs, every slip.
- **D2.** NHL slot preference: goals less 0.5 on low-ixG skaters (28 of 29 in-sample, unpromoted). Assists less 0.5 stays neutral. At most 3 NHL legs per 16-leg slip and at most 1 per team, the Dabble form of N4.
- **D3 (soft veto).** No NHL points less 1.5 legs (scorers: 57.9% against a 0.689 model, n 38) until a forward sample shows them calibrated.
- **D4.** Wait for the roughly 2:30 PM PT goalie and injury report on NHL slates before finalising (standing order).

### 6.6 Audit hooks (A)

- **A1 (pre-bet snapshot fields).** For every NHL NO points leg the immutable snapshot records `rule_class`, `ixg60_prior`, `ixg_source`, `team_key`, `game_key`, width in cents, p_leg and its source, and the N4 to N7 cap counts at placement.
- **A2 (two-sided post-mortem).** For each missed NHL NO points leg, list the best R1 alternative on the same slate (ask within 2c, different team) and its result. For each R1 leg left off a ticket, record its result. Ticket R2 on December 16 is the template (section 7, example A).
- **A3 (R4 audit).** Any R4 leg on a placed ticket gets a name-join check written into the post-mortem: was the player missing from MoneyPuck 2025-26, or did the key fail to match?

---

## 7. Worked examples

**Example A: the December 16 ticket R2 (placed, 19 legs, lost by one leg).** The only miss was Nicolas Roy NO 2+ points (COL, 90c ask, mid 0.895, ixG/60 0.648, so R3, just above the cut). The same game had Sam Malinski NO 2+ (COL, 92c, mid 0.915, ixG/60 0.266, R1). Swapping Roy for Malinski under N2 keeps N4 satisfied: one COL leg either way. Malinski's leg hit, so with the other 18 legs unchanged this ticket would have won. The multiplier changes by 0.90/0.92 = 0.978: a $5 stake at 100x pays $489 instead of $500. This is one example after the fact, not evidence. It shows what the A2 post-mortem should produce.

**Example B: the NHL block of a December 26 100x protected combo.** December 26 had 23 R1 legs across 17 teams. Applying N4 (best-mid R1 leg per team) leaves 17 legs, ln 0.992 (×2.70), priced expected misses 1.09. For a 100x ticket, N8 allows 6. Taking the six highest-multiplier ones, each from a different team, gives:

| Leg | Team | Ask | Mid | ixG/60 | ln(1/ask) |
|---|---|---|---|---|---|
| Brandt Clarke NO 2+ | LA | 0.90 | 0.895 | 0.299 | 0.1054 |
| Brock Faber NO 2+ | MIN | 0.91 | 0.905 | 0.265 | 0.0943 |
| Owen Power NO 2+ | BUF | 0.93 | 0.920 | 0.205 | 0.0726 |
| Sean Walker NO 2+ | CAR | 0.93 | 0.925 | 0.330 | 0.0726 |
| Martin Pospisil NO 2+ | CGY | 0.93 | 0.925 | 0.492 | 0.0726 |
| Simon Edvinsson NO 2+ | DET | 0.94 | 0.935 | 0.237 | 0.0619 |

(Players as named in the tickers; widths 1 to 2c; six different games, so N5 holds.) Block: ln 0.479 (×1.62). Priced expected misses: 0.495. Expected misses at the in-sample R1 rate (3.55%): 0.21. The rest of the 100x ticket needs ln 4.126 from `*PROT` YES floors at 96c and above and other vetted legs. At about one expected miss per ln unit for fairly priced legs (CLA-357), the NHL block adds roughly 0.5 of the ticket's expected misses at mid pricing, and about 0.2 if the R1 rate holds forward. On the same slate, order A (rank by mid, one leg per game) picks six 95 to 98c legs for ln 0.193 (×1.21). Three of them are scorers' NO 3+ (Byfield 98c, Werenski 97c, Hutson 95c), and the 98c leg falls under the N1 veto. That leaves more of the multiplier to find in other legs elsewhere on the ticket. All six legs above hit on December 26. Those results come from before the holdout, so they are allowed in research.

**Example C: the safest-rung switch (N6, illustrative).** Suppose a wave's exposure cap on Morgan Rielly (TOR) NO 3+ is used up. The builder must not add Rielly NO 2+, which is the tighter rung. It moves to an R1 player on another team. Mike Matheson (MTL, 95c, ixG/60 0.246) is in the same game but on the opposite team, so N4 and N5 allow him, provided no second leg from that game is already on the ticket.

**Example D: the NHL part of a Dabble 16-leg slip (D2, D3).** On an NHL slate, after the 2:30 PM PT report: up to 3 NHL legs, each from a different team. Prefer goals less 0.5 on low-ixG defencemen. Skip points less 1.5 on scorers. Leave 13 or more legs for the other core sports, so the slip still has exactly 16. Illustration only: with 13 other legs at 0.80 and 3 NHL goals-under legs at 0.92, P(16 of 16) = 0.80^13 × 0.92^3 = 0.055 × 0.779 = 0.043. Three 0.80 legs in those slots give 0.80^16 = 0.028.

---

## 8. Pseudocode and shadow schema

```
for leg in slate_candidates where ticker startswith "KXNHLPTS-" and side == "no":
    c = classify(leg)            # N1 universe, then R1/R2/R3/R4 (section 5)
    leg.rank_key = (class_order[c], -leg.mid, leg.ask)   # R1=0, R2=1, R4=2, R3 NO2=2, R3 NO3=3
build ticket:
    for leg in sorted(candidates, key=rank_key):
        if count_team(ticket, leg.team_key) >= 1: continue           # N4
        if count_game(ticket, leg.game_key) >= 2: continue           # N5 (game totals count)
        if player_in(ticket, leg.player): continue                   # N6
        if wave_count(leg) >= 2 or slate_count(leg) >= 3: continue   # N7
        if nhl_no_pts(ticket) >= ladder_budget[rung]: break          # N8
        add(leg)
lint: BLOCK on N4/N5/N6 violations and on any non-*PROT YES prop (P1)
snapshot: write the shadow row below for every NHL NO points leg considered, placed or not
```

The port is `CLA-385_scripts/cla385_leg_rules.py` (`classify`, `lint_ticket`, `shadow_rows`, `--selftest`). It has not been run.

**Shadow row, schema `cla385.handle_leg_rules.v1`** (one per NHL NO points leg considered):

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla385.handle_leg_rules.v1` |
| `slate_date`, `leg`, `ticker` | str | `leg` = ticker:side, join key with CLA-287 rows |
| `game_key`, `team_key`, `player_key`, `threshold` | str/int | cap keys |
| `ask`, `bid`, `mid`, `width_c` | num/int | quote at the snapshot; width in integer cents |
| `ixg60_prior`, `ixg_source` | num/str | `moneypuck_2025_26_individual_xg_per60` |
| `rule_class` | str | R1, R2, R3, R4 or OUT |
| `builder_action` | str | prefer, neutral, demote, exclude |
| `reasons` | list | e.g. `ask_below_90c`, `scorer_no3_ceiling`, `no_prior_row` |
| `p_leg`, `p_leg_source` | num/str | mid, `kalshi_mid` |
| `cap_state` | obj | team, game, wave and slate counts at selection |
| `placed_on` | list | ticket labels, empty if skipped |
| `handle_source` | str | `moneypuckdotcom` |
| `live_effect` | str | `none_shadow_only` until Blaine approves |

---

## 9. Promotion criteria and multiple-testing ledger

**Holdout and order.** Backtest 05 stays first. Forward NHL slates from December 27 are split in date order: every third slate goes to an untouched holdout that is opened once, at the promotion decision. The rest form the forward evaluation set. The December 27 rows (12 R1, 26 R3) were sealed before this brief, and they stay sealed until the research policy opens them.

**N2 (R1 preference) is promoted only if all of these hold:**

1. Forward evaluation set: at least 150 R1 legs over at least 10 slates. If the in-sample +6.1 pp holds, t = 3 needs about 160 legs. If it shrinks to +4.3 pp, about 330 legs. At about 11 R1 legs per slate, that is roughly 15 to 30 NHL slates.
2. R1 hit minus mid ≥ +2.0 pp with date-clustered t ≥ 3.0.
3. R1 minus R3 ≥ +2.0 pp. Tested on the same slates.
4. Holdout slates: R1 hit minus mid above zero.
5. A paper test on single contracts first, as the standing order requires. Each R1 leg is shadow-logged at its snapshot ask. No tickets.
6. Blaine's explicit yes.

**N4 and N5 (caps):** forward same-team phi above zero on at least 500 forward same-team pairs, plus Blaine's yes. These only remove exposure, so they need no t ≥ 3 evidence of a hit-rate gain.

**N3, D2, D3:** each needs its own forward cell at t ≥ 3.0. None is close today.

**Demotion trigger (after any promotion):** if a rolling 60 R1 legs ever run below mid by 2 pp or more, or the forward R1 hit rate falls below 93%, N2 goes back to shadow.

**Ledger entries added by CLA-385** (on top of CLA-197's 21 cells and CLA-287's re-cut):

| Look | Count |
|---|---|
| Class cells R1 to R4, full sample | 4 |
| Class × period | 12 |
| Class × mid band | 8 |
| Position × rung | 5 |
| Walk-forward gate (one rule) | 1 |
| Top-k replay (k = 3, 5; full and from Dec 7) | 4 |
| Pair dependence (cross-game, same game, same team, opposite team, two R1 pairs) | 6 |
| Dabble NHL under cells | 11 |
| **Total** | **51** |

The family is now about 72 looks. The Bonferroni one-sided bar at 0.05 is z ≈ 3.2. Nothing in this brief clears it in-sample.

---

## 10. What changes now and what does not

- **No live change.** The research-only hold (Dec 27, 12:36 PM PT) is in force. This brief writes no production code and no pool file.
- **For Blaine's review, in order:** (1) N4 team cap and N5 game cap for NHL NO points legs; (2) H5 list action (MoneyPuck at the data-source tier only); (3) N2 R1 preference as a shadow ranking with the forward test in section 9.
- **No change:** `*PROT` YES floors, tail-total booster filters, the 98c+ and width vetoes, Dabble 16-leg structure, and the five non-NHL core sports.

---

## 11. Limitations

- The R1 cell was chosen after the fact (CLA-197, from 21 cells). Every in-sample number here, including the gated one, carries that selection.
- There are 6 R1 misses in total, so every R1 interval is wide. One additional miss moves the December 7 to 26 lead by about 0.9 pp.
- 15 slates; December 13 to 15, 19, 20 and 22 to 25 have no graded NHL points legs in the shadow file.
- Among defencemen, the effect cannot be told apart from position. The forward sample (n 33) carries the separation.
- Same-team pair counts overlap, so no exact P value is given.
- Dabble NHL cells are small, come from November and early December, and are a single cohort.
- The Python port was not executed. The jq programs in README P1 to P11 are what produced the numbers.

---

## 12. Reproduction

`research/claude_architect/reports/CLA-385_scripts/README.md` holds programs P1 to P11 exactly as run (single-line inline jq), the input list and the check values. `cla385_leg_rules.py --selftest` asserts the same values once Python is allowed.
