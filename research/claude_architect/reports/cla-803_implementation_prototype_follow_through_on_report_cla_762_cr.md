# CLA-803 — Implementation prototype: follow-through on CLA-762 (cross-sport transfer of live gate v2), pass 3

## Executive summary

1. **NBA team-script coupling does not transfer and does not hold forward.** On the larger CLA-781 tracker panel (2,957 NBA prop legs, 117 games), same-team, same-direction (SS) misses run only 1.11× (z 1.17). That is far below pass 2b's 1.66× on placed legs. A factor model fit on h1 is rejected on h2 in **both** panels: tracker (observed h2 SS 0.95, at the 0.7th percentile of the prediction) and placed (1.42, at the 98.7th percentile). The NBA loading is set to **0**.
2. **NHL coupling is real and stable.** On 1,717 tracker legs, SS runs 1.47× (z 7.57). The h1 fit predicts h2 well (percentile 0.25 on SS, 0.76 on OT), and the null is rejected on h2 (0.997 and 0.007). Fitted λ is 0.6, shrunk to **0.55**. The panel is almost all points-NO ceilings, so this informs Dabble NHL unders and exposure, not Kalshi YES legs.
3. **Ticket-level check: coupling does not lift ticket probability.** On 140 fully graded tickets (4,888 legs), misses per ticket are *underdispersed* against independence: squared deviation 428.5 against variance 572.5, wave-clustered z −2.40. The factor model makes this worse (z −2.6). The deficit comes from **cross-game** leg pairs (z −3.08; −3.11 with the worst wave dropped; similar in both halves) and remains unexplained (sent to Maya). The complete tickets won 1 against 4.29 expected from mids, and the legs missed 0.9 pp more often than their mids. **No ticket-p multiplier is supported.** `ticket_p_factor` stays display-only.
4. **The S762-5 exposure cap fails its own pre-registered bar.** On the h2 reuse waves (25 waves, 142 tickets), a cap cuts the worst-unit wipe share from 0.95 to 0.58–0.77. It lifts P(at least one win) by 12–17% relative under the null model and by −1% to +10% under the factor fits. But it costs **2.8–5.4% of exact expected wins** at a 1c swap cost (null model), and 5–11% under the placed-fit model. The bar was ≤ 2%. The h1 waves (76 waves, 81 tickets, mostly single tickets) cannot be used to tune it. S762-5 stays **flag-only**. The logging setting is (share 0.5, min 3).
5. **Prototype delivered and executed.**
   - Exact factor-model ticket probability. It replaces pass 2b's pairwise product, which overshot to 2.34× at p99.
   - Wave simulator, cap with swap list, a Dabble 16-leg builder with exact P(16/16), and a shadow-writer CLI.
   - 22 unit tests pass.
6. **Ledger and promotions.** 59 new z-cells, 335 cumulative; Bonferroni |z| ≥ 3.792. Only the NHL tracker SS/OT dependence cells clear it, and they are dependence structure, not leg edge. **0 promotions.**

Date: 2026-12-28 PT. Research, spec and shadow prototype only.
- No database (`*.db`, `-wal`, `-shm`, snapshot) was opened. No network call, order or RFQ was made, no production file was edited, nothing was restarted, and no git write was run.
- All graded legs are from games before 2026-12-27 00:00 PT, so the holdout stays sealed.
- Scripts and outputs: `research/claude_architect/reports/CLA-803_scripts/` (README there).

---

## 1. What pass 3 adds to CLA-762 pass 2b

| Pass-2b open item | Pass 3 |
|---|---|
| Pair coupling measured on placed legs (and on tracker NHL points-NO only) | Re-measured on the **CLA-781 tracker universe**, NBA and NHL props on both sides. Split by half and by same or different stat (§2) |
| Ratios r used as fixed constants; no forward check | Fit a **factor model by simulated moments**, then walk-forward h1 → h2 against a null (§3) |
| `ticket_p_coupled` pairwise approximation unreliable outside 0.8–1.25 | Replaced by **exact** quadrature `ticket_p_factor`, then tested against real ticket miss counts (§4) |
| "Tune `cap_share` on Dec 3–26 by simulation" (pass 2b §7.1, §9.1) | Done: 9 policies × 5 tables × 3 swap costs, exact E[wins] plus simulated risk, and a feasibility count (§5) |
| S762-6 (Dabble SO ban) lacked a slip-level look | Checked on the 31 complete 16-leg graded slips: uninformative (§6) |
| One schema per rule | One combined shadow record, `cla803.wave_exposure_audit.v1`, that the parlay builder, Dabble builder and pre-bet audit can read (§8) |

## 2. Coupling on the tracker universe (new data)

**Data and method**
- **Source:** `CLA-781_scripts/g781.jsonl`, the last pre-tip mid and outcome per tracker leg, Dec 3–26. That is 15,095 NBA and 2,400 NHL prop legs (NHL: 2,339 NO ceilings, 61 YES floors).
- **Leg selection:** one leg per (game, player, direction), taking the rung whose mid is closest to 0.90 within [0.75, 0.98]. Pairs of the same player are excluded.
- **Team labels:** `split_game` / `team_of` from CLA-762 pass 2b.
- **Null:** misses are shuffled within each game with the game's miss count M fixed, 3,000 shuffles per game. This is calibration-free.
- **Code:** `p3_coupling.py`.

| Panel | Games | SS obs/E (ratio, z) | SO (ratio, z) | OT (ratio, z) |
|---|---:|---|---|---|
| Tracker NBA, all (2,957 legs: 1,433 over, 1,524 under; hit 89.65% vs mid 88.74%) | 117 | 89 / 80.4 (1.107, 1.17) | 0.951 (−0.53) | 1.006 (0.12) |
| Tracker NBA, h1 | 48 | 1.321 (2.34) | 0.949 | 0.947 |
| Tracker NBA, h2 | 69 | **0.944 (−0.46)** | 0.950 | 1.054 |
| Tracker NBA, same stat / different stat | 117 | 1.209 (1.03) / 1.062 (0.54) | 0.978 / 0.942 | 1.00 / 1.01 |
| Tracker NHL, all (1,717 legs, 1,702 under; hit 88.47% vs mid 86.55%) | 109 | 175 / 119.5 (**1.465, 7.57**) | — (103 pairs) | 72 / 126.1 (0.571, −7.41) |
| Tracker NHL, h1 / h2 | 79 / 30 | 1.491 (7.09) / 1.368 (2.87) | — | 0.547 / 0.659 |
| Placed NBA, h1 / h2 | 27 / 66 | 1.039 (0.17) / **1.426 (2.91)** | 1.137 / **0.621 (−2.23)** | 0.946 / 0.991 |
| Placed NHL, h1 / h2 | 30 / 24 | 1.21 (2.15) / 1.376 (1.65) | — | 0.803 / 0.646 |
| Placed NFL, h2 only | 12 | 1.924 (3.41) | 0.221 (−2.37) | 0.923 |

**Reading.**
- **NBA.** Pass 2b's placed-leg SS 1.66× comes almost entirely from h2 placed legs (Dec 16–26). The broader tracker universe shows SS 1.11×, with the halves going the opposite way (h1 1.32, h2 0.94). This is not a stable property of NBA teammates; it varies with which legs get selected and which nights are sampled. It matches CLA-348 and CLA-326 (NBA same-game player legs independent against the mid).
- **NHL.** The effect is large and present in both halves and both panels. Almost all of it is points-NO ceilings. One goal credits up to three teammates, so SS misses are partly mechanical (assist chains), not only team script.
- **OT below 1 is not on its own evidence of negative team-factor correlation.** With M fixed per game, an SS excess forces an OT deficit. §3 handles this.

## 3. Factor model fitted by simulated moments, walk-forward

### 3.1 Model (implemented in `cla803_team_factor.py`)

**Structure.** Per game, two team factors T_a, T_h ~ N(0, 1) with corr ρ_ot. A player leg i on team t with direction s_i (+1 for an over or YES floor, −1 for an under or NO ceiling) has latent

  Z_i = λ s_i T_t + √(1−λ²) ε_i, and **hits iff Z_i > Φ⁻¹(1 − p_i)**.

**Properties.**
- Each leg's marginal is exactly its mid p_i. The model never moves a leg's probability.
- Latent correlations: SS +λ², SO −λ², and opposite teams λ² ρ_ot s_i s_j.
- Game-level legs (spread, total, moneyline) and different games are independent (CLA-087).

**Fit** (`p3_fit.py`, `p3_fit_nhl_ext.py`).
- Simulate outcomes from the model on the real panel (its legs, teams, directions and mids).
- Compute the *same* permutation statistic: observed double misses ÷ (N_pairs × M(M−1)/(n(n−1))) per game.
- Choose the (λ, ρ_ot) on the grid that matches the observed SS and OT ratios. The loss is z² summed over SS and OT, from 150 simulations per grid point.
- This removes the OT artefact noted in §2.

### 3.2 Fits and walk-forward verdicts

| Panel | Fit on all (λ, ρ_ot) | Null loss → best loss | Fit on h1 | h2 observed vs prediction from the h1 fit (percentile rank of observed) | Null on h2 | Verdict |
|---|---|---|---|---|---|---|
| Tracker NBA | 0.2, −0.5 | 1.45 → 0.02 | 0.3, −0.5 | SS 0.945 vs 1.265 [1.05, 1.51]: **0.007**; SO 0.949 vs 0.773: 0.943 | SS 0.297 (fine) | **FAIL** |
| Placed NBA | 0.4, +0.5 | 6.40 → 0.22 | 0.1, +0.25 | SS 1.424 vs 1.037: **0.987**; SO 0.621 vs 0.970: **0.020** | SS 0.987, SO 0.003 (also rejected) | **FAIL** (h1 does not predict h2) |
| Tracker NHL | **0.6, −0.25** (wide grid) | 127.6 → 0.013 | 0.5, −0.75 | SS 1.370 vs 1.481 [1.18, 1.75]: 0.247; OT 0.659 vs 0.556: 0.760 | SS **0.997**, OT **0.007** (rejected) | **PASS** |
| Placed NHL | 0.4, −0.25 | 7.16 → 0.006 | 0.4, −0.25 | SS 1.376 vs 1.230: 0.75; OT 0.647 vs 0.777: 0.28 | SS 0.943, OT 0.063 | **PASS** (weak null rejection) |
| Placed NFL | 0.7, −0.75 (wide grid) | 7.29 → 0.024 | no h1 NFL legs | — | — | **Provisional** (12 games) |

### 3.3 Loadings used by the prototype (`LAMBDA_TABLE`, shrink rule pre-set)

The shrink rule is λ_s = λ_fit · √(G/(G+20)) and ρ_s = ρ_fit · G/(G+20), where G is the number of games in the fit.

| Sport | λ | ρ_ot | Provenance |
|---|---:|---:|---|
| NBA | **0.0** | 0.0 | Walk-forward failed in both panels. A sensitivity value of 0.3 is in the docstring |
| NHL | 0.55 | −0.21 | Tracker, all games (G 109). Points-NO dominated. Applying it to YES floors is untested (only 15 YES legs) |
| NFL | 0.43 | −0.28 | Placed (G 12). Provisional |
| NCAAB / NCAAF / MLB | 0 | 0 | Not measured. NCAAB is research-only on live tickets |

## 4. Ticket-level check: does coupling show up in real ticket outcomes?

### 4.1 Data

- **Ticket selection.** A ticket counts as complete when every leg is in `pl762.jsonl`, the leg count equals `n_legs` in its settled `leg_grades` row (`data/real_kalshi_combos.jsonl`), and it has no voids.
- **Sample.** 140 of 223 tickets, in 80 waves, with 4,888 legs.
- **Sanity check.** The per-ticket miss count equals the settlement record's `n_miss` on **140 of 140** tickets.
- **Code:** `p3_waves.py` C, `p3_extra.py`, `p3_exact.py`.

### 4.2 Dispersion of misses per ticket

| Set | Tickets (waves) | Misses observed / expected from mids | Σ(M − E)² | Σ Var under independence | Σ Var under the factor model | z (vs indep / vs factor), wave-clustered |
|---|---|---|---:|---:|---:|---|
| All, null | 140 (80) | 739 / 695.2 | 428.5 | 572.5 | — | −2.40 |
| All, tracker fit (in-sample) | 140 | | 428.5 | 572.5 | 619.0 | −2.40 / −2.58 |
| All, placed fit (in-sample) | 140 | | 428.5 | 572.5 | 626.3 | −2.40 / −2.61 |
| h2, with tracker h1 fit | 75 (18) | 391 / 378.1 | 235.3 | 311.6 | 324.8 | −1.54 / −1.68 |
| h2, with placed h1 fit | 75 (18) | | 235.3 | 311.6 | 317.2 | −1.54 / −1.58 |

Misses per ticket vary *less* than independence predicts. Every factor variant adds variance and fits worse.

### 4.3 Where the underdispersion comes from

The decomposition is Σ(M−E)² = Σ_i r_i² + 2 Σ_{i<j} r_i r_j, with r = y − p.

| Pair category within a ticket | Pairs | Σ r_i r_j | Contribution to Σ(M−E)² | z (by wave) |
|---|---:|---:|---:|---:|
| Diagonal Σ r_i² | 4,888 | | 592.3 | |
| Cross-game | 98,808 | −96.48 | **−192.97** | **−3.08** |
| Same game, SS | 4,090 | +17.78 | +35.55 | +1.78 |
| Same player (different stat or rung) | 400 | +21.44 | +42.87 | +1.99 |
| Same game, SO | 1,503 | −10.09 | −20.17 | −1.38 |
| Same game, OT | 6,032 | −8.76 | −17.51 | −0.80 |
| Game line × game line, same game | 223 | −3.79 | −7.59 | −2.87 |
| Player × game line, same game | 1,003 | −1.99 | −3.98 | −0.82 |

The components sum exactly to 428.5.

**Robustness of the cross-game term:**
- h1 −49.99, h2 −46.49;
- worst wave D21 (−18.94, 12 tickets);
- without D21: −77.55, z −3.11.

**Reading.**
- **Within games, the signs match the coupling mechanism:** SS and same-player pairs positive, SO negative. They are weak (|z| ≤ 2).
- **The dominant term is a negative cross-game residual.** The independence model has no reason to produce it. It is not explained here. Candidate causes for Maya:
  - (a) mids at placement are fill-book mids, and builder selection pairs legs whose mids err in opposite directions;
  - (b) repeated leg pairs across a wave's tickets;
  - (c) a ticket-construction artefact such as rung ladders mixing very safe and marginal legs.
- **Effect on ticket outcomes.** The complete tickets won **1** against Σ p_indep = 4.29 (Σ p_factor 4.39 with the final table). Tickets with at most one miss: 12 against 13.2. Legs missed 0.9 pp more often than their mids (739 against 695 misses on 4,888 legs), which fits CLA-295. So there is nothing at ticket level to support raising P(ticket) for SS stacking.

## 5. Tuning the S762-5 cap (pass-2b §9.1 to-do)

### 5.1 Set-up

- **Waves.** As in pass 2b: slate date plus label prefix, rungs pooled, tickets in build order (first-leg time). There are 101 waves and 223 tickets: h1 has 76 waves and 81 tickets, h2 has 25 waves and 142 tickets.
- **Policy** `exposure_cap(share, min)`. A unit (game, team, direction) may be carried by at most max(min, ⌈share × n⌉) tickets. On every later ticket, that unit's legs are marked SWAP.
- **Counterfactual.** Each swapped leg is replaced by an independent synthetic leg at p − cost, for cost 0, 1c or 2c. This is the ideal switch-player swap.
- **Metrics.**
  - **Exact E[wins]** = Σ `ticket_p_factor` (`p3_exact.py`).
  - **Simulated** P(at least one win), sd(wins) and mean worst-unit wipe share (400 simulations per wave; `p3_waves.py`, with the null rerun in `p3_extra.py` after a metric fix, §10).

### 5.2 Results on the h2 waves (where the cap binds)

| Policy | Swap legs (tickets touched) | Exact ΔE[wins], null, 1c | ΔE[wins], tracker fit, 1c | ΔE[wins], placed fit, 1c | ΔE[wins], placed fit, 0c | Wipe share (null sim) | P(≥ 1 win) (null sim) | sd(wins) (null sim) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| No cap | 0 | 0 | 0 | 0 | 0 | 0.949 | 0.076 | 0.285 |
| 0.5 / 3 | 831 (48) | **−2.8%** | −3.1% | −5.2% | — | 0.768 (−19%) | 0.089 | 0.268 |
| 0.35 / 2 | 1,717 (71) | −5.4% | −6.1% | −11.1% | −6.2% | **0.628 (−34%)** | 0.087 | 0.250 |
| 0.25 / 3 | 1,891 (70) | −4.5% | −5.3% | −9.2% | — | 0.713 (−25%) | 0.087 | 0.265 |
| 0.15 / 2 | 2,797 (88) | −6.1% | −7.1% | −12.4% | −6.8% | 0.579 (−39%) | 0.085 | 0.244 |

At a 2c swap cost the null-model loss is 5.3% (0.5/3) to 11.2% (0.15/2). The factor-model runs give the same wipe and P(≥1 win) pattern (placed fit: wipe 0.944 → 0.578–0.767; P(≥1 win) 0.088 → 0.087–0.093).

**h1 waves:** caps touch 3–4 tickets and every policy moves E[wins] by less than 0.1%. h1 is a different wave regime: mostly single tickets until the large rung-ladder waves began on Dec 16. **The cap cannot be tuned on h1 and checked on h2.**

**Monte Carlo caveat:** the simulated E[wins] differs from the exact value by up to ±5% in h2. Only the exact column is used for cost. Simulated P(≥1 win) has an SE of about 0.003 at the wave mean.

### 5.3 Feasibility of swaps (`p3_extra.py`, h2 waves with ≥ 4 tickets)

| Wave | Tickets | Units used | Unit slots | Distinct units needed (0.5/3 · 0.35/2 · 0.25/3) | Approximate slate supply (mid ≥ 0.85) |
|---|---:|---:|---:|---|---:|
| D21 | 27 | 49 | 465 | 34 · 47 · 67 | 97 |
| D16 | 15 | 58 | 242 | 31 · 41 · 61 | 123 |
| D23 | 9 | 58 | 252 | 51 · 63 · 84 | 132 |
| D18 | 6 | 44 | 159 | 53 · 53 · 53 | 98 |
| D26 | 11 | 40 | 187 | 32 · 47 · 63 | 123 |

- The supply column is approximate: tracker NBA/NHL (game, team-prefix, direction) cells plus placed units. NFL has no tracker supply.
- A binding cap needs 1.0–1.5× as many distinct units as the wave used. That is on paper within about 2× supply.
- The supply is counted at mid ≥ 0.85, not at the probability of the leg being replaced, so the real swap cost is likely above 1c. That pushes the cost toward the 2c column.

### 5.4 Verdict against the pre-registered bar (CLA-762 §9.1)

The bar has three parts: wipe share −30% or more, Σ ticket p −2% or less, and no `*PROT` or Protected Picks violation.
- **0.35/2** meets the wipe test (−34%) but costs 5.4% of E[wins], and 11.1% under the placed fit.
- **0.5/3** costs 2.8% (null) but cuts wipe only 19%.

**No policy passes.** The trade is real: a lower wipe share and higher P(≥1 win) against fewer expected wins.

The positive SS coupling also works *against* the cap in E[wins]: placed fit −6.2% even at zero swap cost, because swapping removes within-ticket SS pairs that lift ticket p. Since §3 says that coupling is not stable for NBA, that part of the cost is uncertain. The null-model cost (−2.8% to −6.1% at 1c) is the robust part.

**Decision:** S762-5 stays a **shadow flag**, logged at (0.5, 3) with its swap list. It is not a selection rule. Whether to trade expected wins for lower wave variance is a sizing question for Blaine, not a probability edge.

## 6. Dabble 16-leg slips: SO pairs (S762-6)

`CLA-088_scripts/legs_u.jsonl` holds 31 complete 16-leg graded slips through Dec 26 (`p3_waves.py` E).

| Slips | n | Mean misses | Expected from `pf` | 16 of 16 |
|---|---:|---:|---:|---:|
| With ≥ 1 SO pair (mean 2.85 pairs) | 13 | 6.23 | 6.37 | 0 |
| No SO pair | 18 | 4.22 | 4.11 | 0 |
| With ≥ 1 SS pair (mean 4.13) | 23 | 5.44 | 5.47 | 0 |
| No SS pair | 8 | 4.00 | 3.87 | 0 |

- SO pairs shift a slip's variance, not its mean, so the means are expected to agree, and they do.
- With 0 of 31 slips hitting 16 of 16 and n = 31, the slip data cannot test S762-6.
- The rule still rests on pass 2b's pair evidence: Dabble NHL SO 0.45×, z −2.23. In pass 3 the NHL tracker has only 103 SO pairs, with 0 observed against 1.3 expected.
- `dabble16_factor` now reports the exact P(16/16) under the factor table, next to the independent product.

## 7. Prototype

### 7.1 Files (all executed; 22 tests pass)

- `cla803_team_factor.py`, the library:
  - `phi_inv`, `both_miss(m1, m2, ρ)`, `solve_rho(r, m)`, `fit_sport(r_ss, r_ot)`: conversions between pair ratios and latent correlation;
  - `ticket_p_factor(legs, table)`: exact P(all legs hit). It uses a 41-node 2-D quadrature per game, memoised; game-level legs and different games multiply;
  - `leg_var_cov(l1, l2)`: Cov(miss₁, miss₂) under the model;
  - `simulate_wave(tickets)`: a leg shared by several tickets is one draw. Returns E[wins], sd, P(≥1 win), worst-unit wipe share and per-ticket hit rates;
  - `exposure_cap(tickets, share, min)`: S803-5 swap proposals; `apply_swaps_synthetic` for research pricing;
  - `dabble16_factor(rows)`: the S762-6 builder plus exact P(16/16); exactly 16 legs or `NOT_BUILDABLE`;
  - `LAMBDA_TABLE` with `LAMBDA_PROVENANCE`.
- `cla803_shadow.py` is the CLI. It parses Kalshi tickers into sport, game, entity and family:
  - `*PROT` + YES → `PROT_FLOOR_YES`;
  - player series, YES → `STD_PROP_YES`, flagged `YES_PLAYER_PROP_WITHOUT_PROT`;
  - player series, NO → `PROP_CEILING_NO`;
  - GAME / SPREAD / TOTAL series → game level.

  It also writes rule flags (`NCAAB_LIVE_BLOCKED`, `NON_CORE_SPORT`, `PROT_BELOW_955_SWAP_PLAYER`), per-ticket audits, the cap proposal and both simulations.
- Tests:
  - `test_cla803_team_factor.py` (18): normal round-trips, the solve-ρ inverse, marginal preservation, λ = 0 equals the product, SS/SO/cross-game signs, the exact two-leg identity P = 1 − m₁ − m₂ + Φ₂, no overshoot with 12 same-unit legs, game legs independent, cap swap order, input not mutated, a shared leg as one event, the independent-wave mean, Dabble exactly-16, the SO rejection, NCAAB exclusion and `NOT_BUILDABLE`;
  - `test_cla803_shadow.py` (4): ticker parsing for NBA, NHL, NFL, NCAAB and NCAAF, rule flags, and the fixture wave.
- The fixture run `shadow_fixture_wave_d21_kc.json` (4 tickets, cap 2) proposes swapping KC-over legs on tickets 2 and 3. Simulated wipe share falls from 0.152 to 0.069 and E[wins] from 3.668 to 3.660.

### 7.2 Feature definitions

| Feature | Definition |
|---|---|
| `unit` | (game token, team code from `split_game`/`team_of`, sign), where sign is +1 for a YES floor or `*PROT` YES and −1 for a NO ceiling. Player families only |
| `p` | Tight mid at build time. The mid is the leg probability (CLA-781, CLA-762) |
| `p_factor` | ∏ over games of ∫∫ ∏ over legs in game Φ((λ s T_team − c)/√(1−λ²)) dΦ₂(T_a, T_h; ρ_ot), times ∏ of independent legs. c = Φ⁻¹(1 − p) |
| `factor_ratio` | p_factor / ∏ p. Display only |
| `cap_tickets_per_unit` | max(cap_min, ⌈cap_share × n_tickets⌉). Logging setting (0.5, 3) |
| `worst_unit_wipe_share` | E over simulations of max over missed units of (tickets carrying that unit ÷ wave tickets) |
| `p_any_win`, `sd_wins` | Simulated wave distribution. Shared legs are one event |

### 7.3 How the three consumers read it (dry-run shadow only)

```text
# parlay builder (dry run)
audit = wave_audit(candidate_tickets)                 # cla803.wave_exposure_audit.v1
for leg flagged PROT_BELOW_955_SWAP_PLAYER: switch player (safer rung, not capped); never a tighter rung
for leg flagged YES_PLAYER_PROP_WITHOUT_PROT or NCAAB_LIVE_BLOCKED: reject (standing orders)
log audit.exposure.swaps; DO NOT apply them (selection_effect = none)

# pre-bet audit (immutable snapshot)
snapshot.cla803 = {p_indep, p_factor, factor_ratio, pair counts, wave sim as built}
p_use is never replaced by p_factor; Protected Picks on every Kalshi ticket is unchanged

# Dabble 16
slip = dabble16_factor(rows)                          # exactly 16 or NOT_BUILDABLE
log slip.p_all16_indep and slip.p_all16_factor beside the production slip
```

## 8. Shadow-output schemas

**`cla803.wave_exposure_audit.v1`** (one per wave check; from `cla803_shadow.py`):

```json
{"schema":"cla803.wave_exposure_audit.v1","slate_date":"2026-12-21","label":"FIXTURE_KC","table":"placed_all",
 "lambda_table":{"nba":{"lam":0.0,"rho_ot":0.0},"nhl":{"lam":0.55,"rho_ot":-0.21},"nfl":{"lam":0.43,"rho_ot":-0.28}},
 "n_tickets":4,
 "tickets":[{"schema":"cla803.ticket_factor_audit.v1","ticket":0,"n_legs":3,"p_indep":0.893952,"p_factor":0.895694,
   "factor_ratio":1.00195,"same_team_same_dir_pairs":1,"same_team_opp_dir_pairs":0,"leg_flags":{},
   "use":"AUDIT_DISPLAY_ONLY","selection_effect":"none"}],
 "exposure":{"cap_tickets_per_unit":2,"cap_share":0.25,"cap_min":2,
   "swaps":[{"ticket":2,"unit":"26DEC21NEKC|KC|over","legs":["KXNFLRSHYDSPROT-26DEC21NEKC-KCIPACHECO10-30:yes"]}],
   "n_swap_legs":2,"tickets_touched":[2,3]},
 "sim_as_built":{"n_tickets":4,"e_wins":3.6675,"sd_wins":0.6435,"p_any_win":0.9985,"worst_unit_wipe_share":0.1522},
 "sim_with_ideal_swaps_pcost_0.01":{"e_wins":3.6595,"sd_wins":0.5698,"p_any_win":0.9995,"worst_unit_wipe_share":0.069},
 "action":"SHADOW_ONLY","selection_effect":"none","promotion_status":"NOT_PROMOTED"}
```

The example values are from the synthetic fixture. The `table` field is a label; the loadings applied are in `lambda_table`.

**`cla803.dabble16_factor.v1`:**

```json
{"schema":"cla803.dabble16_factor.v1","status":"BUILT","n_legs":16,"legs":["..."],"expected_hits":12.71,
 "p_all16_indep":0.0213,"p_all16_factor":0.0219,"rejected_same_team_opp_dir":3,"promotion_status":"SHADOW_ONLY"}
```

These supersede pass 2b's `cla762.team_script_exposure.v1` and the `ticket_p_coupled` block. The pass-1 and pass-2b leg schemas stand.

## 9. Rules after pass 3

| ID | Status | Change |
|---|---|---|
| S713-1 / S762-1 (refetch once on a move, never veto) | Unchanged | — |
| S762-3 (`*PROT` YES mid ≥ 0.955, else switch player) | Unchanged | Emitted as the flag `PROT_BELOW_955_SWAP_PLAYER` |
| S762-5 → **S803-5** (team-script exposure) | **Flag only, not promotable as specified** | Logging setting (0.5, 3) with a swap list. It failed the ≤ 2% E[wins] bar (§5.4) |
| S762-6 (Dabble: no SO pair, ≤ 2 legs per game, exactly 16) | Shadow | Adds P(16/16) under the factor model. The slip data is too small to test (§6) |
| `ticket_p_coupled` (pairwise) | **Retired** | Replaced by exact `ticket_p_factor`, display only. Ticket outcomes do not support any upward ticket-p adjustment (§4) |
| NBA team-script coupling constant | **Retired** | Walk-forward failed. λ_NBA = 0 |
| NHL team-script coupling | Kept as an exposure and Dabble input | λ 0.55. It rests mainly on points-NO, a banned Kalshi player-NO family |

## 10. Transfer map update (6 core sports)

| Sport | Pass-3 status |
|---|---|
| NBA | Coupling unstable (tracker 1.11×; walk-forward fails both ways). Treat legs as independent at the mid. Wave exposure is a sizing choice |
| NFL | Placed SS 1.92× on 12 h2 games, λ 0.43 provisional. Forward: ≥ 20 games with an h1/h2-style split before any use beyond logging |
| NHL | Stable coupling (walk-forward passes), mostly points-NO. Relevant to Dabble NHL unders and wave exposure. Not tested on YES floors |
| NCAAB | Not measured (no prop legs in g781). Research-only on live tickets |
| NCAAF | No player-prop legs on disk. Bowl tape (pass 2b) is game-level only. Dec 27+ stays sealed |
| MLB | Off-season. Plan unchanged: once `KXMLB*` prop paths are tracked, rerun `p3_coupling.py` and `p3_fit.py` with `sport = "mlb"` (same-lineup hitters SS, pitcher K against opposing hitters SO) |

## 11. Promotion criteria (pre-registered; nothing reaches live code without Blaine's yes)

1. **`ticket_p_factor` as a display field** needs only Blaine's okay. As a **sizing or ladder input** it needs all of:
   - ≥ 300 forward complete tickets on ≥ 20 slates;
   - wave-clustered Brier and log loss of p_factor better than ∏ p, with date-block t ≥ 3.0;
   - the §4.3 cross-game underdispersion explained, or absent forward.
2. **S803-5 as a selection rule.** On ≥ 15 forward slates of large waves (≥ 6 tickets), using **real** switch-player swaps from the live pool (never a tighter rung, Protected Picks on every ticket, `*PROT` YES ≥ 0.955), all must hold:
   - worst-unit wipe share −30% or more;
   - exact E[wins] −2% or less;
   - P(≥ 1 win) at least as high as without the cap.

   Either way, Blaine decides whether lower variance is worth expected wins.
3. **NFL λ.** It may move from provisional only after an h1-fit → h2 predictive check on ≥ 20 NFL games with placed props (percentile rank in 0.05–0.95) and null rejection.
4. **NHL λ for YES floors.** Needs ≥ 300 NHL YES-floor same-team pairs with a calibration-free SS ratio and a walk-forward check.
5. **S762-6.** Unchanged: ≥ 300 forward Dabble SO pairs with ratio ≤ 0.7 and |z| ≥ 3.0, and expected hits falling by ≤ 0.05.

## 12. Multiple-testing ledger

- `p3_ledger.jsonl` holds 102 rows: 59 z-cells (permutation, dispersion and decomposition), 9 fit-grid version rows, 9 walk-forward predictive rows, 5 cap-policy version rows (25 policy and cost versions each) and 1 Dabble row.
- Cumulative with CLA-762: 163 + 113 + 59 = **335 z-cells**, so Bonferroni needs |z| ≥ **3.792**.
- **Over the bar:** only the tracker NHL SS and OT cells (all games, h1, and the duplicate same-stat cell, since NHL is all points). That is dependence structure, already known in kind (CLA-751, CLA-583, pass 2b), and **no leg-probability edge**.
- Below the bar but noted for Maya: the cross-game residual (z −3.08 and −3.11) and ticket underdispersion (−2.40).
- **0 promotions.**

## 13. What I could not verify, and what was blocked

- **Wave universe.** It uses valid-book legs only (`pl762`, as in pass 2b). 83 of 223 tickets are missing at least one leg, so wave simulations use shortened tickets. The dispersion test (§4) uses only the 140 complete tickets.
- **Swap pricing.** It is synthetic: an independent leg at p − 1c or 2c. Supply was counted at mid ≥ 0.85 from tracker NBA/NHL cells and placed units, with no NFL tracker supply and no check of the exposure caps on the substitute rungs.
- **Permutation ratios.** They are relative to a within-game exchangeable null. The factor fit matches them by simulation on the real panel. The grids are coarse (steps of 0.1 in λ and 0.25 in ρ), and the NFL fit sits near the edge of its grid.
- **The cross-game underdispersion is unexplained.** I did not test the hypotheses in §4.3.
- **Metric fix.** The first `p3_waves.py` run had a wipe-metric bug for λ = 0 sports: the null table read 0.0. It was fixed in `simulate_wave`, and the null study was rerun in `p3_extra.py`. The factor-table runs were unaffected, because every player sport there had λ > 0.
- **Stale process.** A first, slow `p3_exact.py` process could not be stopped (`pkill` denied). It writes the same deterministic output file.
- **Blocked commands:** a `cd … > file` compound, a wait loop and `pkill` needed approval and were denied. No result depended on them.
- **Files.** Nothing was written outside this report and `CLA-803_scripts/`. CLA-762's files are unchanged.

## 14. Reproduce

```bash
cd /workspace/master-betting/research/claude_architect/reports/CLA-803_scripts
python3 test_cla803_team_factor.py && python3 test_cla803_shadow.py
python3 p3_coupling.py && python3 p3_fit.py && python3 p3_fit_nhl_ext.py
python3 p3_waves.py && python3 p3_extra.py && python3 p3_exact.py && python3 p3_ledger.py
```

Standing rules hold throughout:
- Protected Picks stay on every Kalshi ticket, with `*PROT` on every YES player prop.
- NCAAB stays off live tickets.
- At a capped safer rung, switch player rather than drop to a tighter rung.
- Dabble slips are exactly 16 legs or `NOT_BUILDABLE`.
- Stakes are in dollars.
- No live bet or code change without Blaine's sign-off.
