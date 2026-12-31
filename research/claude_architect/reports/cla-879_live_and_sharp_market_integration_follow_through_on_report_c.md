# CLA-879 — Live and sharp-market integration: follow-through on CLA-803 (team-factor and wave-exposure prototype), pass 3

Date: 2026-12-30 PT. Claude Architect worker 8. Research, spec and shadow prototype only.

- No database was opened, no network call, order or RFQ was made, no production file was edited, nothing was restarted, and no git command was run.
- Every graded leg is from a game before 2026-12-27 00:00 PT. The holdout stays sealed.
- All numbers come from inline `jq` programs. `python3` needs approval in this worker, so the Python port in `CLA-879_scripts/` is **unexecuted**.
- Scripts and outputs: `research/claude_architect/reports/CLA-879_scripts/` (README there).

## Executive summary

1. **CLA-803's unexplained cross-game deficit replicates, is not a live-state artefact, and is weaker than CLA-803's z said.** On a rebuilt panel of 166 complete tickets (6,249 ticket-legs, valid two-sided mids), the cross-game residual term is −117.0. It sits in pregame × pregame pairs (−108.0). Pairs involving an in-play leg add only −11.2. A null simulation that draws each shared contract once puts the raw statistic at an empirical one-sided p of about 0.005. CLA-803's wave-clustered z is not standard normal under that null (sd 1.33), so "z −3" corresponds to p ≈ 0.027, not 0.001. It does not clear the multiple-testing bar. It stays open.
2. **The same data say ticket products over-state wins.** The 166 complete tickets won 0 against 4.13 expected from independent mids (simulated P(0 wins) = 0.023; 0.027 if every true probability is 1.13c below its mid). Tickets with at most one miss match (12 against 13.6). This is the same "misses too regular" pattern as item 1. **No upward ticket-probability adjustment is supported; ∏ mid is an upper bound in the audit.**
3. **The price basis decides the sign.** On a wider panel priced at the stored gate price (222 tickets, including legs with no valid two-sided book), the cross-game term flips to +773 and no null draw comes near it. Legs without a valid book carry prices that are not probabilities. Any coupling, dispersion or exposure audit must exclude them (new audit rule G879-1).
4. **The NHL team factor is the team's own goal count.** On 1,505 tracker points-NO legs with scores, the hit rate is 100% when the team scores 0–1, 97.5% at 2, 93.5% at 3, 87.2% at 4 and 68.7% at 5 or more, against a flat 86.6% mid. Centring residuals on the goal bucket removes 92% of the same-team coupling (pair-product sum 83.7, z 4.39 → 7.0, z 0.80). Opposite-team coupling is nil on this estimator (−5.8, z −0.42).
5. **Pregame steam does not reveal that factor.** A leg's own Kalshi move is null. Teammates' moves lean the *opposite* way (teammates' NO mids fell ≥ 0.5c → own leg +4.1 pp over its mid, t 1.84; rose → −2.4 pp, t −0.55). No gate and no boost from steam. The factor becomes observable only in play, as the live score.
6. **Deliverables.** A unit-state audit spec (phase, price basis, NHL goal unit), an executed `jq` dispersion audit with a simulated null, an unexecuted Python port with a self-test, a shadow schema `cla879.unit_state_audit.v1`, and promotion criteria. **0 promotions.**

## 1. What this pass adds to CLA-803

| CLA-803 open item | This pass |
|---|---|
| Cross-game underdispersion "sent to Maya", cause unknown (§4.3) | Replicated on a rebuilt panel, split by placement phase, and tested against a simulated null with shared legs drawn once (§3) |
| Wave-clustered z used as if N(0, 1) | Null distribution of that z measured: mean −0.14, sd 1.33 (§3.3) |
| Complete tickets won 1 against 4.29, no p-value | Simulated P(0 wins) with shared legs (§3.3) |
| NHL λ 0.55 "partly mechanical (assist chains)" | Mechanism identified: own-team goals explain 92% of the coupling (§5.1) |
| ρ_ot −0.21 for NHL from a fixed-M fit | Residual-product estimate is ≈ 0 (§5.1) |
| No link to steam, news or in-game state | Phase split of ticket residuals (§3.2); steam observability of the NHL factor (§5.2); unit-state gate spec with clocks and staleness (§6) |

Not repeated here: CLA-872 already tested NBA team and game dependence in steam games (team D 0.89 steam, 1.00 calm; no NBA game cap needed). CLA-873 already measured leg-level in-play phase cells.

## 2. Data

| Panel | Rows | Source | Price |
|---|---|---|---|
| **B** `tk879b.jsonl` | 166 complete tickets, 6,249 ticket-legs, 3,480 slate-contracts (each used 1.8 times), 95 waves, 15 dates (Dec 3–26) | `CLA-762_scripts/pl762.jsonl` (valid-book legs) joined to ticket leg counts in `CLA-873_scripts/tk873_reverdict.jsonl` and to phase in `CLA-873_scripts/legs873.jsonl` | Tight mid at build (`p`) |
| **A** `tk879.jsonl` | 222 complete tickets, 9,140 ticket-legs, 104 waves | `legs873.jsonl` alone | CLA-806 gate price `p_leg_c` |
| **NHL** `nhl879.jsonl` | 1,717 legs (1,702 NO ceilings), 109 games; 1,505 NO legs in 98 games have scores | `CLA-781_scripts/g781.jsonl` (one leg per game, player and side, mid closest to 0.90 in 0.75–0.98) joined to `CLA-084_scripts/g_2026.jsonl` (scores to Dec 22) | Last pre-tip tight mid (`m`) |

Definitions.
- **Complete ticket:** the ticket's row count equals `n_legs` and every leg is graded. CLA-803 used the `leg_grades` rows and a void check and got 140 tickets; this rebuild gets 166. The NHL panel matches CLA-803 exactly (1,717 legs, 109 games).
- **Wave:** slate date plus the first token of the label (`D16_LIVE_500` → `D16`). This is coarser than CLA-803's label prefix. Date-clustered values are shown beside it.
- **Phase:** `lead2` from the CLA-873 repaired clock. A leg is in play when `lead2 < 0`.
- **Residual:** r = y − p, with y = 1 for a hit.

Panel B check values: 918 misses against 847.6 expected (legs miss 1.13 pp more than their mids; CLA-803 had 0.9 pp). In-play ticket-legs: 284, in 22 tickets, running −5.6 pp against −0.9 pp for pregame legs.

## 3. Ticket-level test: the cross-game deficit

### 3.1 Replication

Decomposition: Σ(M − E)² = Σ r² + 2 · (same-game pair sum) + 2 · (cross-game pair sum).

| Set | Tickets | Σ(M−E)² | Σ p(1−p) | Σ r² | Same-game pairs (wave z) | Cross-game pairs (wave z / date z) |
|---|---:|---:|---:|---:|---|---|
| All | 166 | 566.5 | 706.2 | 748.1 | +26.2 (1.23) | **−117.0 (−2.98 / −2.29)** |
| h1 (to Dec 15) | 78 | 300.8 | 331.1 | 358.3 | +20.6 (1.98) | −49.4 (−2.33 / −1.37) |
| h2 (Dec 16–26) | 88 | 265.7 | 375.1 | 389.8 | +5.6 (0.30) | −67.6 (−2.04 / −1.87) |
| Without Dec 21 | 149 | 497.6 | 600.5 | 633.9 | +27.0 (1.27) | −95.1 (−2.91 / −2.06) |
| All legs pregame | 143 | 500.5 | 582.7 | 617.7 | +26.7 (1.40) | **−85.3 (−2.78 / −2.00)** |
| At least one in-play leg | 22 | 61.8 | 119.0 | 124.1 | −2.8 (−0.48) | −28.4 (−1.76 / −1.75) |

The identity closes: 748.1 + 2 × 26.2 − 2 × 117.0 = 566.5. CLA-803's numbers on its 140 tickets were −96.5 and z −3.08. The effect is present in both halves and without the largest slate.

### 3.2 Phase split (new)

| Cross-game pair type | Pair sum | Wave z |
|---|---:|---:|
| Pregame × pregame | **−108.0** | −2.98 (date z −2.26) |
| Pregame × in-play | −8.1 | −1.85 |
| In-play × in-play | −3.1 | −0.92 |
| Pairs with an unknown-phase leg | +2.2 | — |

Same-game pairs: pregame × pregame +26.4 (z 1.25), in-play × in-play +0.9 (z 0.32).

**Reading.** The deficit is a pregame phenomenon. In-play legs do not create it and do not show extra coupling of their own on a mid basis. The in-play problem remains what CLA-868 and CLA-873 found: a level shortfall early in the game, not a dependence effect.

### 3.3 Simulated null (new)

Method: each of the 3,480 slate-contracts is drawn once per simulation as a hit with probability equal to its mean mid, so a leg shared by several tickets is one event. The same statistics are recomputed on the real ticket structure. 1,000 draws were written per file and the first 640 of each are summarised. A second null lowers every true probability by 1.13c to match the observed miss total.

| Statistic | Observed | Null at mids: mean (sd) | One-sided p | Null at mids − 1.13c: mean (sd) | One-sided p |
|---|---:|---|---:|---|---:|
| Cross-game pair sum | −117.0 | 0.4 (52.5); 2.5% point −92.4, median −4.6, 97.5% point 111.2 | **0.005** | 21.0 (65.7) | 0.005 |
| Wave-clustered z of that sum | −2.98 | −0.14 (**1.33**) | **0.027** | 0.22 (1.33) | 0.009 |
| Date-clustered z | −2.29 | −0.13 (1.00) | 0.016 | 0.14 (1.02) | 0.005 |
| Σ(M − E)² | 566.5 | 706.7 (115.8) | 0.102 | 802.9 (161.1) | 0.038 |
| Tickets with 0 misses (wins) | 0 | 4.13 (2.49) | **0.023** | 3.52 (2.01) | 0.027 |
| Tickets with ≤ 1 miss | 12 | 13.6 (4.5) | 0.44 | 11.4 (4.0) | 0.64 |
| Same-game pair sum | +26.2 | −1.2 (20.0) | 0.086 (upper) | — | — |

**Reading.**
- **The wave-clustered z is over-dispersed under the null.** 8.8% of null draws fall below −1.96 (nominal 2.5%). Pair products are strongly right-skewed and a few large waves dominate, so the self-normalised statistic has heavy lower tails. CLA-803's "z −3.08" is about a 1-in-40 event, not a 1-in-1,000 event. The date-clustered z behaves (sd 1.00).
- **The raw sum is still unusual** (p ≈ 0.005), and the zero-win count points the same way (p ≈ 0.023). They are one phenomenon: misses are spread too evenly across tickets, so there are too few clean tickets.
- **It does not clear the ledger bar** (§12). It is logged as an open audit lead, with the direction "∏ mid over-states ticket wins".
- The plain dispersion statistic is not significant (p 0.10). CLA-803's "z −2.40" on it should be read the same way.

Causes ruled out here: in-play legs (§3.2), a uniform mid bias (the shifted null makes the deficit more unusual, not less), one slate (§3.1). Not tested: nested rung ladders as a constraint on which legs share tickets, and builder selection on fill-book mids.

## 4. Price-basis trap

Panel A repeats the test with the stored gate price on all 222 complete tickets.

| Set | Tickets | Misses obs / exp | Σ(M−E)² | Σ p(1−p) | Cross-game pair sum (wave z / date z) |
|---|---:|---|---:|---:|---|
| All | 222 | 1,296 / 1,334.9 | 3,029.2 | 1,070.9 | **+773.2** (1.67 / 0.88) |
| h1 | 84 | 468 / 534.7 | 2,426.3 | 402.6 | +815.5 (1.77 / 0.93) |
| h2 | 138 | 828 / 800.3 | 603.0 | 668.3 | −42.3 (−1.30 / −1.39) |
| All legs pregame | 163 | 865 / 881.0 | 1,305.7 | 715.1 | +153.8 (1.03 / 0.62) |
| At least one in-play leg | 55 | 393 / 429.8 | 1,656.8 | 334.5 | +614.1 (1.40 / 0.97): in-play × in-play +225.5, pregame × in-play +290.5 |

- None of 600 null draws on this panel reached +773 (null mean 3.5). The same null gives 4.07 expected wins and P(0 wins) = 0.020.
- On legs present in both panels the two prices agree (gate price − mid = −0.3c on average, −0.4c on in-play legs). The difference is the 56 extra tickets, whose legs had **no valid two-sided book**. Their stored prices sit far from the outcome rate in h1, and their residuals move together.
- **Rule G879-1.** A leg enters any coupling, dispersion, factor or exposure calculation only with a two-sided book and a tight mid at the audit timestamp. Otherwise it is tagged `NO_BASIS`, counted, and left out of the statistic. An audit that pools `NO_BASIS` legs can report either sign.

## 5. NHL: what the team factor is, and whether steam shows it

### 5.1 Mechanism (post-hoc on the final score; not a pre-bet feature)

NHL points-NO ceilings, tracker universe, games with scores:

| Own-team goals | Legs | Games | Hit | Mid | Residual (game-clustered t) |
|---|---:|---:|---:|---:|---|
| 0–1 | 264 | 35 | 100.0% | 86.7% | +13.3 pp (5.62) |
| 2 | 283 | 36 | 97.5% | 86.6% | +10.9 pp (4.94) |
| 3 | 324 | 44 | 93.5% | 86.5% | +7.1 pp (4.26) |
| 4 | 273 | 34 | 87.2% | 86.6% | +0.6 pp (0.34) |
| 5 or more | 361 | 43 | 68.7% | 86.5% | **−17.8 pp (−4.58)** |

The mid is flat across buckets, as it must be before the game. Pooled, legs on teams that finish with at most 3 goals hit 96.8% (871 legs).

Pair-product sums (Σ over pairs of r_i r_j, different players, game-clustered z):

| Pair set | Pairs | Sum | z |
|---|---:|---:|---:|
| Same team, all games | 6,155 | +88.4 | 4.59 |
| Same team, h1 / h2 | 4,249 / 1,906 | +69.3 / +19.2 | 4.18 / 1.94 |
| Same team, games with scores | 5,339 | +83.7 | 4.39 |
| Same team, residuals centred on the goal bucket | 5,339 | **+7.0** | **0.80** |
| Opposite teams, all games | — | −5.8 | −0.42 |
| Opposite teams, centred on goal buckets | — | −7.4 | −0.78 |

**Reading.**
- Five goal buckets remove 92% of the same-team coupling. **The NHL factor in CLA-803 (λ 0.55) is the team's goal total.** A stack of same-team points-NO legs is one position: "this team scores 4 or fewer".
- **No opposite-team loading on this estimator.** CLA-803 fitted ρ_ot −0.25 (shrunk to −0.21) by matching fixed-miss-count permutation ratios. Residual products, which do not condition on the game's miss count, give a sum of −5.8 (z −0.42). Proposal: carry ρ_ot = 0 for NHL in the shadow table until a refit on this estimator. This does not change any leg probability.
- All of this is dependence structure. It is not a leg edge: all-games NO legs run +1.9 pp over the mid (t 1.73), as CLA-803 reported.

### 5.2 Is the factor visible before the game? (as-of features only)

Steam is the leg's Kalshi mid change over at least 60 minutes before the decision quote (`st` in g781). "Teammates" is the mean `st` of at least two other same-team, same-side legs, leaving the leg itself out.

| Cell | Legs | Games | Hit | Mid | Residual (t) |
|---|---:|---:|---:|---:|---|
| Own mid fell ≥ 1.5c | 115 | 53 | 88.7% | 86.7% | +2.0 (0.78) |
| Own mid flat | 1,379 | 107 | 88.4% | 86.4% | +2.0 (1.70) |
| Own mid rose ≥ 1.5c | 57 | 39 | 93.0% | 87.4% | +5.6 (1.82) |
| Teammates fell ≥ 0.5c | 336 | 54 | 91.1% | 86.9% | **+4.1 (1.84)** |
| Teammates flat | 1,151 | 103 | 88.4% | 86.5% | +1.8 (1.45) |
| Teammates rose ≥ 0.5c | 179 | 36 | 84.4% | 86.7% | −2.4 (−0.55) |
| Teammates fell, h1 / h2 | 250 / 86 | 40 / 14 | 90.0% / 94.2% | | +3.1 (1.12) / +7.1 (2.15) |
| Teammates rose, h1 / h2 | 129 / 50 | 24 / 12 | 85.3% / 82.0% | | −1.7 (−0.44) / −4.1 (−0.35) |

Same-team coupling is present whether or not teammates' quotes moved: 30.7 over 1,395 pairs where they moved (0.022 per pair, z 2.54) and 43.7 over 3,866 pairs where they did not (0.011 per pair, z 3.43).

**Reading.**
- A team-wide drop in NO mids says the market expects more points. If steam revealed the factor, those legs would miss more. They hit more. The lean is a small reversal, the same sign in both halves, with no cell at t ≥ 3. It is logged as label **S879-2** (rank only, no price change).
- **Steam does not expose the team factor.** This agrees with CLA-678 (teammate quote co-move 0.22 without outcome content), CLA-619 and CLA-870 (1–2.5c moves revert).
- Injury news: the tracker writes no NHL injury labels, so an NHL news split is untestable here. CLA-841 and CLA-791 found NHL absence null on margins and points.
- **The factor is observable only in play**, as the running score. No NHL in-game prop tape is on disk (CLA-618), so the in-play conditional table is a forward item (§10).

## 6. How this combines with steam, injury news and in-game state

### 6.1 Order of operations at build and at submit

```text
INPUT  wave = candidate tickets; each leg: ticker, side, bid, ask, quote_ts
       starts[game]  = min(ESPN start, Odds API commence_time)          # trusted clock (CLA-700)
       score[game]   = live state if in play (period, goals/points by team)
       sharp[game]   = Odds API 5M consensus with OUR first-seen and last-changed stamps
       news[team]    = latest injury snapshot time and any status change since pool build

1. G879-1 PRICE BASIS   two-sided book and width <= class cap at now  -> p = mid
                        else NO_BASIS: leg cannot be placed by the existing mid floor,
                        and is excluded from every joint statistic
2. UNIT                 player legs -> unit = (game, team, sign); game lines -> no unit
3. UNIT PHASE           lead = starts[game] - now
                        start missing or sources differ > 10 min -> START_UNVERIFIED (treated as live)
                        lead >= 0 -> PREGAME;  0-25% elapsed -> LIVE_EARLY;  else LIVE_LATE
4. STALENESS            quote_ts older than 90 s at submit            -> REFETCH
                        sharp last-changed stamp absent               -> steam = NOT_EVALUATED
                        sharp fetch older than 10 min (two 5M polls)  -> steam = NOT_EVALUATED
                        injury snapshot older than 20 min inside T-120 -> HOLD_NEWS (cleared by a fetch)
5. STEAM                move >= 2c against since pool build -> one refetch, re-price on the
                        submit mid (S713-1). Never a veto, never a boost. Steam does not
                        change any unit loading (NBA lambda 0; NHL factor not visible in steam)
6. NEWS                 status change on the leg's player or a same-team starter since build
                        -> REFETCH the whole unit, re-apply the mid floor. No offset
7. LIVE STATE           LIVE_EARLY or START_UNVERIFIED unit -> BLOCK the unit's legs (CLA-868, CLA-873)
                        NHL unit in play: log team_goals_now; shadow flag NHL_GOAL_STATE (6.3)
8. JOINT AUDIT          p_indep = product of p; p_factor display only (CLA-803 table, NHL rho_ot 0)
                        ticket label UPPER_BOUND: product of mids over-states wins (section 3.3)
9. EXPOSURE             S803-5 flag at (0.5, 3) unchanged; NHL same-team unders count as one unit
OUTPUT cla879.unit_state_audit.v1  (shadow; selection_effect = none)
```

Standing rules are enforced before any of this: Protected Picks on every Kalshi ticket, `*PROT` on every YES player prop, no NCAAB on live tickets, no player NO ceilings on live tickets, switch player at a capped rung, stakes in dollars.

### 6.2 Timing and staleness values, with provenance

| Check | Value | Basis |
|---|---|---|
| Kalshi quote age at submit | ≤ 90 s, else refetch | Submit quote binds (CLA-778); `*PROT` 96/4 books fail 18% within 20 min (CLA-801) |
| Sharp consensus age | Our own last-changed stamp; fetch age ≤ 10 min | Odds API `last_update` is a poll stamp and pool `sharp_age_min` is the cache file age (CLA-635, CLA-801) |
| Steam trigger | ≥ 2c against, exact half-cents | Float and rounding defects (CLA-680, CLA-718, CLA-873) |
| Injury snapshot age | ≤ 20 min inside T−120, fail closed | News hazard T−120..T−30 (CLA-767); snapshots stopped on Dec 27 at 16:45 (CLA-808); the prewarm gate fails open on None (CLA-650) |
| Start time | min(ESPN, Odds API); fail closed | Pool start +170 to +180 min defects (CLA-704, CLA-804) |
| Early in-play window | First 25% of nominal game length | −8.4 pp on 256 legs, 6 of 6 dates (CLA-868) |

### 6.3 In-game state for the NHL unit (shadow, not yet testable)

Flag `NHL_GOAL_STATE` on a same-team under stack once play has started:

- `team_goals_now ≥ 3` with at least one period left → `HOLD_UNIT` (every remaining same-team under is one correlated position near its failure state).
- `team_goals_now ≤ 1` after two periods → `UNIT_SAFE_LATE` label (no boost).

These thresholds come from the final-score table in §5.1 and are **not** validated on in-game quotes. They are logged only.

## 7. Impact by leg type

| Leg type | What this pass changes |
|---|---|
| **Protected star floors (`*PROT` YES)** | Nothing in price. NBA units stay independent (λ 0). Early in-play units are blocked as a unit. `*PROT` YES needs the 96c rule from earlier briefs; a floor without a two-sided book is `NO_BASIS` |
| **Right-tail breakouts** | No support for a steam-driven boost. NHL team-wide steam leans the other way (S879-2) |
| **Independent tail-total and spread boosters** | An NHL tail-total NO Over and same-team NHL unders share the goal factor, so they are not independent of each other. One tail-total booster per game (XB1, CLA-793). On Kalshi tickets NHL contributes boosters only, because NHL has no `*PROT` series |
| **Dabble 16** | NHL same-team unders are one unit: "team scores ≤ 4". Stacking them raises P(16/16) and raises the chance several fail together. The slip audit should print units, not legs. Exactly 16 legs or `NOT_BUILDABLE` |
| **Combo multiplier efficiency** | ∏ mid over-states clean tickets (0 wins against 4.13). Shorter tickets remain the only lever with evidence (CLA-670, CLA-796). No multiplier credit for same-team stacking |
| **Pre-bet audit** | Add `NO_BASIS` count, unit phase, clock source, sharp and news ages, and the `UPPER_BOUND` label |
| **Post-mortem audit** | Use the date-clustered z or a simulated p-value for any pair-product statistic. Do not read a wave-clustered z as N(0, 1) |

## 8. Prototype

### 8.1 Executed (`jq`, programs in the README)

- **Dispersion audit with phase split** → `b1_decomposition_mid.json`, `a1_decomposition.json`.
- **Null simulator** (Park–Miller generator, shared contracts drawn once) → `b2_null_sim_mid.jsonl`, `b3_null_sim_mid_shift.jsonl`, `a2_null_sim_s1.jsonl`, `a2_null_sim_s2.jsonl`.
- **NHL goal-factor and steam cells** → `nhl879.jsonl`, `n1_nhl_factor.json`.

### 8.2 Unexecuted Python port: `cla879_unit_state.py`

- `phase_of(lead_min, sport)`, `unit_of(ticker, side)`, `price_basis(bid, ask, cap_c)`.
- `unit_state_audit(wave, now, starts, sharp, news, scores)` → the §9 record.
- `pair_decomposition(tickets)` and `null_sim(tickets, n, seed, shift)`, with the same generator as the `jq` version so the two can be compared number for number.
- `--selftest` holds 10 asserts. It has not been run.

### 8.3 Feature definitions

| Feature | Definition |
|---|---|
| `basis` | `MID` if bid > 0, ask > bid and (ask − bid) ≤ class cap (5c; `*PROT` 4c at 96c+), else `NO_BASIS` |
| `unit` | (game token, team code, sign). Sign +1 for a YES floor, −1 for a NO ceiling or under. Player families only |
| `unit_phase` | `PREGAME`, `LIVE_EARLY` (elapsed < 25% of nominal length: NBA 140, NHL 155, NFL 190, NCAAB 125, NCAAF 210, MLB 180 min), `LIVE_LATE`, `START_UNVERIFIED` |
| `sharp_age_s` | now − our last fetch of the Odds API 5M feed; `sharp_changed_age_s` = now − our last-changed stamp for that game's consensus |
| `steam_c` | Kalshi mid now − mid at pool build, in exact half-cents; `STEAM_AGAINST` at ≤ −2.0c |
| `mate_steam_c` | Mean `steam_c` of ≥ 2 other legs in the same unit (label S879-2) |
| `team_goals_now` | Live team goals (NHL) from the score feed; null before the start |
| `cross_game_sum` | Σ over tickets of ½[(Σ r)² − Σ_g (Σ_{i∈g} r_i)²], on `MID`-basis legs only |
| `p_sim` | Share of null draws at or below the observed statistic |

## 9. Shadow-output schema

```json
{"schema":"cla879.unit_state_audit.v1","slate_date":"2026-12-30","label":"EXAMPLE","asof_utc":"2026-12-31T01:10:00Z",
 "clock":{"source":"min(espn,odds_api)","start_unverified_games":[]},
 "feeds":{"sharp_age_s":140,"sharp_changed_age_s":1260,"injury_age_s":300,"steam":"EVALUATED"},
 "n_tickets":4,"n_legs":31,"n_no_basis":2,
 "units":[{"unit":"26DEC30TORBOS|TOR|under","sport":"nhl","n_legs":3,"tickets":3,"share":0.75,
   "phase":"PREGAME","lead_min":95,"steam_c":-0.5,"mate_steam_c":-1.0,"news_since_build":false,
   "team_goals_now":null,"flags":["NHL_GOAL_UNIT","S803_5_OVER_CAP","S879_2_MATE_STEAM_DOWN"],"action":"LOG"}],
 "leg_actions":[{"leg":"KXNBAPTSPROT-26DEC30LALDEN-DENNJOKIC15-20:yes","basis":"MID","action":"KEEP"},
                {"leg":"KXNBAREBPROT-26DEC30LALDEN-LALADAVIS3-8:yes","basis":"NO_BASIS","action":"EXCLUDE_FROM_AUDIT"}],
 "tickets":[{"ticket":0,"p_indep":0.412,"p_factor":0.415,"label":"UPPER_BOUND","live_early_units":0}],
 "dispersion_audit":{"window":"trailing complete tickets","tickets":166,"cross_game_sum":-116.99,
   "p_sim":0.005,"wins":0,"wins_expected":4.13,"p_sim_wins0":0.023,"z_date":-2.29},
 "selection_effect":"none","promotion_status":"SHADOW_ONLY"}
```

The example values in `units` and `leg_actions` are illustrative. The `dispersion_audit` values are this report's.

## 10. Rules after this pass

| ID | Status | Content |
|---|---|---|
| **G879-1** price basis | Proposed for the audit layer (no bet effect) | Joint statistics use only legs with a valid two-sided tight mid; others are `NO_BASIS` |
| **S879-1** ticket upper bound | Shadow label | Complete tickets won 0 against 4.13; display ∏ mid as an upper bound. No multiplier |
| **S879-2** NHL teammate steam | Shadow label, rank only | Team-wide NO-mid drop ≥ 0.5c: +4.1 pp (t 1.84). Rise: −2.4 pp |
| `NHL_GOAL_UNIT` | Exposure and Dabble display | Same-team NHL unders are one unit. In-play thresholds unvalidated |
| NHL ρ_ot | Proposed 0 in the shadow table | Residual products −5.8 (z −0.42). Refit pending |
| S803-5 cap | Unchanged: flag only at (0.5, 3) | No live-state variant is supported: in-play pairs carry no extra coupling |
| `ticket_p_factor` | Unchanged: display only | — |
| Wave-clustered z | **Retired as a test statistic** for pair products | Null sd 1.33. Use date clustering or simulation |
| In-play early block, one refetch on steam, news refetch | Unchanged from CLA-868, CLA-873, CLA-762 | Applied per unit |

## 11. Promotion criteria (pre-registered; nothing reaches live code without Blaine's yes)

1. **G879-1** is an audit-layer rule and needs only Blaine's okay, because it changes no selection.
2. **S879-1 as a sizing input.** At least 300 forward complete tickets on at least 20 slates; simulated P(wins ≤ observed) ≤ 0.001 with shared legs drawn once; the cross-game sum negative with date-clustered z ≤ −3.0; and a mechanism identified. Then the proposal is a ticket-length cap, not a price change.
3. **S879-2.** At least 400 forward NHL legs in the "teammates fell" cell on at least 25 dates; expanding walk-forward Brier better than the mid with date-block t ≥ 3.0; same sign in both halves. It applies only to Dabble NHL unders, because Kalshi player NO ceilings stay off live tickets.
4. **`NHL_GOAL_STATE` in-play thresholds.** An NHL in-game prop tape with refresh ≤ 60 s, at least 40 games, hit rate by (period, team goals) against the in-game mid, and a walk-forward check. Until then it is log-only.
5. **NHL ρ_ot.** Refit λ and ρ_ot with residual products as the moment on at least 150 games, then an h1 → h2 predictive check with percentile rank inside 0.05–0.95.

Each of these also needs single-contract paper testing, a count in the ledger, and the untouched holdout.

## 12. Multiple-testing ledger

- New cells this pass: 90 (panel A decomposition), 54 (panel B decomposition), 25 (NHL), plus 3 simulated p-value families. That is **169 z-cells**. Cumulative with CLA-762 and CLA-803: 335 + 169 = **504**, so the Bonferroni bar is |z| ≥ **3.89**.
- **Over the bar:** NHL goal-bucket residuals (t 5.62, 4.94, 4.26, −4.58) and NHL same-team pair sums (z 4.59, 4.39, 4.18). All are conditioned on the final score or are dependence structure. None is a pre-bet leg edge.
- **Below the bar, logged for Maya:** the cross-game deficit (simulated p 0.005), zero wins (p 0.023), S879-2 (t 1.84).
- **0 promotions.** Rows are in `CLA-879_scripts/multiple_testing_ledger.jsonl`.

## 13. What I could not verify

- **Simulation size.** The §3.3 table rests on the first 640 draws, so a p of 0.005 is 3 draws. Read it as "between 0.001 and 0.015". A late re-summary on all 1,000 draws agrees: at mids, cross-game sum p 0.007, wave z p 0.026 (null sd 1.34), date z p 0.020, dispersion p 0.116, P(0 wins) 0.019 (mean wins 4.11); at mids − 1.13c, 0.005, 0.010, 0.006, 0.035 and 0.030. No conclusion changes.
- **Panel difference from CLA-803.** 166 complete tickets here against 140 there; I did not apply the `leg_grades` void check. The cross-game sum, halves and wave z agree in sign and size.
- **Wave definition.** Date plus first label token, which pools same-day labels. The date-clustered column does not depend on it.
- **Cause of the deficit.** Still unknown. Nested rung ladders and fill-book selection were not tested.
- **NHL scores** end Dec 22, so 197 NO legs lack a goal bucket. Buckets use final goals, which is look-ahead by design and used only to identify the mechanism.
- **NHL DraftKings open-to-close steam** was not joined (the line table is keyed by ESPN event id with no team key at hand). The steam test uses Kalshi's own move.
- **No in-game NHL prop quotes and no NHL injury labels** are on disk, so §6.3 and the news split are specifications, not results.
- **MLB, NCAAF, NCAAB:** no player-prop panel (off-season, no props on disk, research-only). The unit-state stage is sport-blind and takes their nominal game lengths.
- **Python port and its self-test are unexecuted.** Blocked: `python3` (needs approval).

## 14. Reproduce

Programs are in `CLA-879_scripts/README.md`. Inputs: `CLA-762_scripts/pl762.jsonl`, `CLA-873_scripts/legs873.jsonl`, `CLA-873_scripts/tk873_reverdict.jsonl`, `CLA-781_scripts/g781.jsonl`, `CLA-084_scripts/g_2026.jsonl`.

Standing rules hold throughout: Protected Picks on every Kalshi ticket, `*PROT` on every YES player prop, NCAAB off live tickets, switch player at a capped safer rung, Dabble exactly 16 legs, stakes in dollars, and no live bet or code change without Blaine's sign-off.
