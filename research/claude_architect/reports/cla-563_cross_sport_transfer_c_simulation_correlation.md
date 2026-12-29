# CLA-563: Cross-Sport Transfer, C. Simulation & Correlation

**Worker 6 · December 28, 2026 · research, spec and prototype only.** No bet was placed and no RFQ was sent. No production code, database or `-wal`/`-shm` file was touched. Every input is a reused jq-readable extract from an earlier brief, and every game in it is dated before 2026-12-27, so the Dec 27+ holdout stays sealed. `python3` is refused in this runner, so every number below came from inline `jq`. The Python prototype in §8 has never been executed.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md` §C. That section lists one remaining gap: SaberSim-style possession simulations that produce *joint* player stat distributions conditioned on game script, for SGP and combo correlation. (Our copulas work at the outcome level.)

---

## 1. Bottom line

1. **A game-script joint simulator does not improve leg hit probability in any of the six sports.** Under the house rule the leg probability is the mid (CLA-274/552), and a simulator only redistributes joint outcomes. Conditioning on the pre-game script, measured here as the closing spread size, did not improve total-tail rates walk-forward in any sport: 0 of 19 arms beat a pooled baseline at |z| ≥ 2 in the right direction. CLA-282 (four-factor copula, Brier worse than the ask product) and CLA-104 (overlay null) already rejected it at the player level.
2. **What does transfer is a structural law about joint misses.** How strongly total and margin are coupled depends on the margin-to-total scale ratio σ_M/μ_T. All six sports fall in rank order (§4.1):
   - **MLB** (0.50): corr(total, |margin|) 0.42
   - **NHL** (0.42): 0.21
   - **NCAAF** (0.38): 0.10
   - **NFL** (0.32): 0.06
   - **NCAAB** (0.13): −0.03
   - **NBA** (0.07): −0.04
3. **Over-tail coupling: MLB and NHL only.** In those two sports, an extreme total Over and a blowout co-occur more often than independence predicts, and the effect is stable in both chronological halves:
   - MLB 1.72× and 1.89× (z 6.4, 7.7)
   - NHL 1.23× and 1.28× (z 3.4, 4.2)

   So a same-game tail-total NO Over plus margin NO pair double-misses about 1.3–2.3× as often as the product predicts. This independently confirms CLA-548's W548_TM from game tables, without Kalshi legs. In NBA, NCAAB and NCAAF the over-tail ratio is 0.34–1.12 with |z| ≤ 1.1. In NFL it is 1.14 pooled, but the two halves disagree (1.48 then 0.88), so no warning there.
4. **Under-tail anti-coupling: MLB, NHL and NFL.** A blowout cannot happen in a very low-total game (|M| ≤ T):
   - MLB: 0 joint vs 36.9 expected
   - NHL: 0.53×, z −7.3, halves 0.63 and 0.41
   - NFL: 0.44×, z −3.15, halves 0.43 and 0.42

   A tail-total NO Under paired with a margin NO in the same game is a natural bracket whose misses almost never stack. This is the mechanism behind CLA-548's L548_BR (0 double misses). Combo eligibility and RFQ pricing for it are still untested and need RFQs that only Blaine can authorize.
5. **The Dabble 16-leg miss count is overdispersed, but not by game script.** Dispersion index D = 1.58 over 54 graded 16-leg slips. Different-game pairs within a slip covary as much as same-game pairs (residual cov 0.0089 vs 0.0073). The factor sits on **side × date**: cross-game same-side ρ is +0.06 to +0.08 and opposite-side ρ is −0.12 to 0.00. A slip factor loaded on side models it, and a game-script simulator does not (§5).
6. **0 promotions.** Four shadow outputs are specified (W563-TM, B563-BR, D563-SIDE, S563-1), each with a forward test and promotion gate (§9). None changes a leg probability. All of them sit in pre-bet audit and post-mortem tagging.

---

## 2. What "Simulation & Correlation" means here and why it matters for legs

A SaberSim-style simulator draws possessions (or drives, shifts, plate appearances), accumulates player stats and keeps whole-game draws. Its outputs are (a) marginal distributions per player stat and (b) joint distributions across legs. Two facts already established in this repo constrain how either can help:

- **The marginals lose to the mid.** The mid is calibrated in every sport we have measured (CLA-103, 273, 545, 555). Model-vs-mid slope is 0 (CLA-552). So a simulator's marginal is at best a tie-breaker and at worst a source of overconfidence (NCAAB 90%+, CLA-555).
- **The joints matter only through the miss geometry.** A ticket's hit probability is the product of leg probabilities plus a covariance term. Under Protected Picks, what decides the ticket is the joint distribution of misses (CLA-548). Cross-game ρ ≈ 0 in all six sports at the mid (CLA-087/548/549). The only dependence units are the same player, the game-line cluster, and (as this brief adds) the total×margin coupling in low-scoring sports.

So the transfer question has two parts. (i) Does a script-conditioned marginal beat the pooled one in any sport? (ii) Where is joint-miss dependence large enough to change how tickets are built?

---

## 3. Data used (all reused, read-only, all games before 2026-12-27)

| Sport | Source extract | Games | Fields used | Pre-game script variable |
|---|---|---|---|---|
| NBA | `CLA-085_scripts/nba_feat.jsonl` | 344 (Oct 20 – Dec 25, 2026) | close total `ou`, close spread `sp`, `tres`, `mres`, `fm` | \|closing spread\| |
| NCAAB | `CLA-044_scripts/analysis_2027.jsonl` | 2,233 lined (Nov 1 – Dec 23) | DK close `ou`, `spread`, `tot`, `mh` | \|closing spread\| |
| NCAAF | `CLA-062_scripts/gx.jsonl` | 311 (Oct 27 – Dec 26) | close `t`, `s`, `tp`, `hm` | \|closing spread\| |
| NFL | `CLA-550_scripts/a3_games_unified.jsonl` (NFL rows) | 4,403 (2010 – Dec 25, 2026) | `L`, `S`, `M`, `r` | \|closing spread\| |
| MLB | `CLA-086_scripts/mlb_feat.jsonl` | 6,352 (2023 – Aug 2025) | close total `tl`, `tot`, home ML prob `mlc`, margin `m` | \|ML prob − 0.5\| (no run-line expectation) |
| NHL | `CLA-084_scripts/g_hist.jsonl` + `g_2026.jsonl` | 4,535 (2023-24 – Dec 22, 2026) | finals only | none (no closing line in these files) |
| Dabble | `CLA-111_scripts/wf_slips.jsonl` | 54 graded 16-leg slips (864 legs; NBA/NHL/NFL) | walk-forward engine `p`, outcome `y`, game `ev`, side | n/a |

Derived per-game rows are in `CLA-563_scripts/u_<sport>.jsonl` (`S` = script magnitude, `r` = final − close total, `mr` = margin − closing expectation, `am` = |final margin|).

**Sign conventions, checked:** the mean of `mr` is −0.32 (NBA), −0.15 (NCAAB), −0.63 (NCAAF) and +0.03 (NFL). Per sport, these are within 0.05 σ_M of 0.

**Caveats:**
- NBA \|spread\| correlates with \|margin\| at only 0.065 (n 344, SE about 0.054), against 0.18–0.67 elsewhere. Early-season NBA spreads are narrow, so NBA spread-conditioned arms have little power.
- NHL has no line, so its rows use the raw total T and raw \|margin\|.
- MLB "r" is the residual against the close, and \|margin\| is raw.

---

## 4. Game-level results

### 4.1 Coupling law: corr(total, |margin|) follows σ_M/μ_T

| Sport | μ_T | RMS margin | σ_M/μ_T | corr(r, \|margin\|) | corr(r, \|margin residual\|) | corr(\|r\|, \|spread\|) |
|---|---|---|---|---|---|---|
| NBA | 226.1 | 15.8 | 0.070 | −0.036 | −0.063 | −0.074 |
| NCAAB | 149.0 | 20.0 | 0.134 | −0.033 | −0.033 | −0.041 |
| NFL | 45.5 | 14.6 | 0.320 | +0.060 | +0.060 | −0.018 |
| NCAAF | 52.2 | 19.9 | 0.382 | +0.102 | +0.023 | −0.005 |
| NHL | 6.21 | 2.63 | 0.423 | +0.212 (raw T) | n/a | n/a |
| MLB | 8.92 | 4.45 | 0.498 | +0.415 | n/a | +0.003 (ML prob) |

The rank order of σ_M/μ_T and of corr(r, \|margin\|) agrees in 6 of 6 sports (Spearman 1.0; with n = 6 the exact one-sided p = 1/720). **Mechanism:** in count sports with few scoring events, a lopsided game *is* a high-scoring game for one side, and |M| ≤ T bounds the left tail. In basketball, margin variance is a small fraction of total level, so blowouts decouple from totals. NBA and NCAAB blowouts lean slightly *under* through garbage-time pace and fewer late fouls, which agrees with CLA-529's fouling-adds-points-not-margin result.

**Last column:** the closing spread size does not predict total dispersion in any sport (|corr| ≤ 0.074). So the pre-game script carries no usable signal about total tails. That is the walk-forward finding in §4.2.

### 4.2 Walk-forward: does spread-conditioned total-tail pricing beat a pooled rate?

**Design:**
- Split each sport chronologically at its median game.
- On the training half, fit σ_r and the \|S\| tercile cuts.
- The baseline p0 is the pooled training tail rate. The challenger is the tercile rate, shrunk toward p0 with 20 pseudo-games.
- Score paired Brier on the test half for four tails: Over and Under at 1.5σ and at 2σ.
- ΔBrier > 0 means the challenger is worse.
- File: `CLA-563_scripts/g2_wf_spread_tercile_tails.jsonl`.

| Sport | split | n test | over 1.5σ ΔB×1e4 (z) | under 1.5σ | over 2σ | under 2σ |
|---|---|---|---|---|---|---|
| NBA | 2026-11-12 | 172 | +11.27 (1.45) | **−23.02 (−1.71)** | −0.20 (−0.04) | +0.11 (0.12) |
| NCAAB | 2026-11-26 | 1,117 | +0.19 (0.10) | +0.19 (0.24) | +1.19 (1.44) | +0.22 (1.52) |
| NCAAF | 2026-11-21 | 156 | −0.22 (−0.86) | +1.51 (1.01) | +2.84 (1.97) | 0 (degenerate) |
| NFL | 2018-11-18 | 2,202 | −0.79 (−0.77) | +0.42 (0.83) | +0.21 (0.40) | +0.06 (0.58) |
| MLB | 2024-05-31 | 3,176 | +1.25 (1.25) | −0.07 (−0.64) | +1.15 (2.34) | 0.00 (2.21) |
| NHL | — | — | no line in extract | | | |

**Verdict:** spread-conditioned total tails do not beat the pooled rate. 13 of 19 scored arms are worse. The two arms with z > 2 (MLB over 2σ, MLB under 2σ) are worse, not better. The only improving arm worth noting is **NBA under 1.5σ in close-spread games (\|S\| ≤ 3.5)**:

| | under-tail rate, \|S\| ≤ 3.5 | 3.5–7.5 | > 7.5 |
|---|---|---|---|
| Train | 11.6% | 5.5% | 3.4% |
| Test | 10.8% (n 65) | 0% (n 49) | 0% (n 58) |

The direction holds in both halves, but the z of −1.71 is far below the Bonferroni bar of 3.26 for this brief's 45 looks. It is logged as shadow lead **S563-1** (one hypothesis, NBA only). A plausible mechanism is evenly matched teams playing deliberate half-court late, with no garbage time. The mirror check fails: blowouts do not raise NBA totals (corr −0.063).

### 4.3 Joint tails: total × margin double-miss multipliers

The multiplier is M = joint count ÷ (n_margin_tail × n_total_tail / n), with a Poisson z. The tails are \|margin residual\| > kσ_M and total residual > kσ_r (Over) or < −kσ_r (Under). For MLB the margin tail is \|margin\| ≥ 5 or 6 runs; for NHL it is \|margin\| ≥ 3 goals and the total tail is T ≥ 8 or 9 (Over) or T ≤ 3 (Under). Files: `g3_joint_total_margin_tails.jsonl` and `g3b_split_half_stability.jsonl`.

| Sport | Over-tail × blowout M (z), full | split halves | Under-tail × blowout M (z), full | split halves |
|---|---|---|---|---|
| MLB (am≥5, 1.5σ) | **1.80 (9.92)**; am≥6 & 2σ **2.33 (9.80)** | 1.72 / 1.89 | **0.00 (−6.08)**, 0 of 36.9 | 0 / 0 |
| NHL (am≥3, T≥8) | **1.25 (5.40)**; T≥9 **1.31 (5.54)**; regulation only 1.19 (4.13) | 1.23 / 1.28 | **0.53 (−7.32)** | 0.63 / 0.41 |
| NFL (1.5σ) | 1.14 (1.01) | **1.48 / 0.88 (flips)** | **0.44 (−3.15)** | 0.43 / 0.42 |
| NCAAF (1.5σ) | 0.59 (−0.75) | n/a (311 games) | 0.00 (−1.42), 0 of 2.0 | n/a |
| NCAAB (1.5σ) | 1.12 (0.53) | n/a | 1.12 (0.52) | n/a |
| NBA (1.5σ) | 0.34 (−1.12) | n/a | 0.66 (−0.60) | n/a |

At k = 1.0σ the basketball and football over and under ratios are 0.85–1.07 (|z| ≤ 1.1). The NHL regulation-only over ratio is 1.19, so empty-net and OT goals explain only part of the coupling, and regulation scoring still carries it.

**What a ticket loses:** take a same-game pair of a 95c tail-total NO Over and a 95c margin NO.

| Sport | Double-miss probability | Extra double misses per 1,000 such pairs |
|---|---|---|
| Independent baseline | 0.25% | — |
| NHL (×1.3) | 0.33% | ≈ 0.8 |
| MLB (×2.3) | 0.58% | ≈ 3.3 |

**What the bracket saves:** the mirror pair, a tail-total NO Under plus a margin NO, has a double-miss probability of about 0 in MLB, about 0.13% in NHL and about 0.11% in NFL. The Under booster's misses fall in games where the margin leg is safest.

---

## 5. Dabble 16-leg results (54 graded slips, `CLA-111_scripts/wf_slips.jsonl`)

| Quantity | Value |
|---|---|
| Mean misses per slip / engine-expected / builder-claimed | 5.52 / 5.83 / 5.49 |
| Dispersion D = Σ(m−E)² / ΣVar (engine p) | **1.58** (bias-centered 1.55; claimed p 1.56) |
| Under a Poisson-binomial null, D ~ χ²₅₄/54 | SE ≈ 0.19 → z ≈ 3.0. Slips share legs on the same date, so this z is optimistic. |
| Same-game within-slip pair residual cov (837 pairs) | 0.0073 |
| Different-game within-slip pair residual cov (5,643 pairs) | 0.0089 |
| Slips spread over more than 5 games (39) / 5 or fewer (15) | D 1.69 / 1.33 |
| Cross-game ρ, same side, same league (3,544) | +0.060 |
| Cross-game ρ, same side, different league (838) | +0.083 |
| Cross-game ρ, opposite side, same league (815) | +0.004 |
| Cross-game ρ, opposite side, different league (446) | −0.116 |
| Miss-count distribution (slips) | 1:2, 2:5, 3:7, 4:7, 5:6, 6:10, 7:4, 8:4, 9:5, 10:2, 11:2; zero 0-miss slips |

**Reading:** the overdispersion does not come from game scripts. Slips that are more spread out are *more* overdispersed, and different-game pairs covary at least as much as same-game pairs. The covariance follows **side**: same-side legs co-miss across games and even across leagues (NBA × NHL, ρ +0.083), and opposite-side legs offset. NBA and NHL scoring cannot share a physical environment, so this is **model error shared by date and side**. The engine's Under lean (663 of 864 legs are "less") drifts by date. It matches CLA-111's fitted slip factor τ = 0.25–0.55 and CLA-550's NHL structural-unders finding.

**Implication:** a game-script simulator would add the wrong factor. The right one is a side-loaded date factor. Fixed exactly at 16 legs, a side-balanced slip (≥ 4 legs on the minority side) cuts the miss-count variance, but not the mean. This is a calibration fix for P(≥ k hits) on flex tiers, not an accuracy gain. It goes into shadow output D563-SIDE.

---

## 6. Player-level joint dependence: carried forward (not re-derived)

| Sport | Same player | Different players, same game | Game-line cluster | Player × margin/script | Source |
|---|---|---|---|---|---|
| NBA | 0.115 (centered binary); latent 0.49 | 0.000 | 0.156 | latent 0.30; stacked same-player legs −3.8 pp vs ask | CLA-549, CLA-282 |
| NFL | 0.129 | 0.009; QB pass-yds NO × own WR NO +0.38 (17 games) | n/a | n/a | CLA-549, CLA-104 |
| NHL | n/a (no `*PROT` YES props, CLA-542) | 0.029; teammates points NO +0.15 | 0.112 | latent 0.51 | CLA-549, CLA-104, CLA-282 |
| NCAAB | n/a (excluded from live tickets) | n/a | 0.208 | n/a | CLA-549 |
| NCAAF | n/a (no YES prop legs) | n/a | 1.000 credit | n/a | CLA-549, CLA-542 |
| MLB | n/a (offseason; no Kalshi props in extracts) | n/a | n/a | n/a | — |

Player dependence is a **same-player** phenomenon in every sport where we can measure it. The standing rule "switch player rather than tighten a rung" (CLA-306) already captures it. A possession simulator would mainly re-learn that rule while importing its own marginals, and CLA-282 showed it then ranks the worst blocks highest (lift ≥ 1.10 blocks hit 15.8% vs 20.7% at the asks).

---

## 7. Per-sport transfer table: analog, data, expected leg effect, test plan

| Sport | Analog of "script-conditioned joint sim" | Data availability | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Possession sim with garbage-time and minutes; star floors conditioned on blowout risk | Kalshi props + `*PROT`, tracker, box, `nba_feat` (344 games) | Marginal: none (starters lose 4.2–4.4 min in 20+ blowouts, already in YES-floor asks, CLA-104). Joint: same-player only. Total×margin coupling ≈ 0. **S563-1:** close-spread under-tail lead | Forward S563-1 on the NBA game table: under-1.5σ rate by \|S\| ≤ 3.5 vs > 3.5 over the next 300 games; promote only at t ≥ 3 and only as a booster *veto* on Under-side tail-total NO legs in close-spread games |
| **NFL** | Drive sim; QB–WR stacks; blowout clock-kill | `nfl_feat`/a3 (4,403 games), weekly player CSVs, `*PROT` YES | Over coupling unstable (halves 1.48/0.88), so no warning. Under×blowout anti-coupling stable (0.43/0.42), so the bracket helps Protected tickets | Forward B563-BR: count same-game TU+MG double misses on tracked Kalshi lines (needs NFL game-line legs in the tracker); QB–WR NO pairs need 60+ games before a ρ is quoted |
| **NHL** | Shift sim with empty-net / score effects | Finals 4,535 games; no closing total in extract; Kalshi NHL lines and NO props | **W563-TM:** same-game tail-total NO Over × margin NO co-miss 1.25–1.31× (stable), so a Protected ticket should hold at most one of the pair. Under×blowout 0.53× → bracket | Join NHL closing totals (CLA-084 lacks them; pull from the forward tracker's Kalshi total mids) and re-run in mid space; Poisson t ≥ 3 on 150+ forward same-game pairs |
| **NCAAB** | Possession sim with fouling | 2,233 lined games; research only (no live NCAAB legs) | None: coupling −0.03, spread-conditioned tails null WF; game-line cluster 0.208 is a line-cluster effect | Research only; no forward test while NCAAB stays excluded from live tickets |
| **NCAAF** | Drive sim with starter pull in blowouts | 311 games; no YES prop legs | Coupling +0.10 raw, but tails n.s. (n 311); under-tail 0 of 2.0 is too thin | Accumulate one more season (or backfill 2023–25 FBS closes) before testing; no leg action |
| **MLB** | PA sim with bullpen/blowout; run-environment | 6,352 games 2023–25; offseason | Strongest coupling: Over×blowout 1.7–2.3× (both halves), Under×blowout 0 of 36.9. Same-game total NO + run-line NO pairs must be treated as one exposure | Re-test on the 2027 opening weeks with Kalshi MLB lines (`KXMLB*`), in mid space; W563-TM as a pre-bet warning from day one |
| **Dabble 16** | Slip-level joint sim | 54 graded slips | Not game script: side × date factor (ρ ±0.06–0.12); D 1.58 | Forward D563-SIDE: compare the miss-variance of side-balanced vs unbalanced slips over the next 40 slips; report the P(≥ k hits) calibration of the side-factor pmf vs independent |

---

## 8. Implementable spec

### 8.1 Feature definitions (exact)

- `r = final_total − closing_total_line` (game). `sigma_r(sport)` is the training-window SD of r. Use the CLA-550 k table as the base-rate layer for rung distance.
- `mr = final_margin − closing_expected_margin`. The expected margin is −spread in book convention (home negative = home favored). For NBA `nba_feat`, `mres` is already this residual.
- `S = |closing spread|`. For MLB use `|p_ml_home − 0.5|`.
- **Pair classes** (same `game_key` only):
  - `TN+MG`: a tail-total NO Over leg (k ≥ 1.5σ above the close) with a margin NO leg (team does not win by ≥ k_m·σ_M).
  - `TU+MG`: a tail-total NO Under leg (total stays above close − kσ, i.e. the leg misses when the game is extremely low) with a margin NO leg.
  - `SAME_PLAYER`.
- **Coupling multiplier** `M(sport, class)`: table in §4.3, frozen from games before 2026-12-27.
- **Dabble side factor:** majority side `s* = argmax count(side)`. A leg's loading is +√τ if side = s*, else −√τ, with τ = 0.06.

### 8.2 Pseudocode (pre-bet audit and post-mortem only)

```
for ticket in candidate_tickets:
    for (a, b) in same_game_pairs(ticket):
        cls = pair_class(a, b)
        if cls is None: continue
        q_ind = (1 - mid_a) * (1 - mid_b)
        M = COUPLING[(sport, cls)]          # MLB TN+MG 2.33, NHL 1.31, others 1.0
        emit ShadowRow(status = WARN if M >= 1.2 and stable_halves
                               else BRACKET if M <= 0.6 and stable_halves else NONE,
                       p_double_indep = q_ind, p_double_adj = q_ind * M)
    # Leg probabilities are NOT changed. Ticket hit-prob display may show both
    # product(mid) and the coupling-adjusted double-miss line for Protected tickets.
for slip in dabble_slips:            # always exactly 16 legs
    pmf_indep = poisson_binomial(p)
    pmf_side  = dabble_miss_pmf(p, sides, tau=0.06)   # prototype §8.4
    emit D563-SIDE row with minority_side_count, P(>=k hits) under both
```

### 8.3 Shadow-output schema `cla563.script_coupling.v1` (JSONL, one row per flagged pair or slip)

| field | type | meaning |
|---|---|---|
| `schema` | str | `cla563.script_coupling.v1` |
| `ticket_id` | str | ticket or slip id (label + wave) |
| `venue` | str | `kalshi` or `dabble` |
| `sport` | str | one of nba, nfl, nhl, ncaab, ncaaf, mlb |
| `game_key` | str | event key shared by the pair |
| `leg_a`, `leg_b` | str | tickers (or Dabble leg keys) |
| `pair_class` | str | `TN+MG`, `TU+MG`, `SAME_PLAYER`, `SLIP_SIDE` |
| `p_miss_a`, `p_miss_b` | float | 1 − mid |
| `p_double_indep` | float | product |
| `multiplier` | float | frozen M from §4.3 (or the side-factor ratio) |
| `p_double_adj` | float | product × M |
| `status` | str | `WARN` / `BRACKET` / `SAME_PLAYER` / `NONE` |
| `source` | str | `CLA-563` / `CLA-549` |
| `asof_utc` | str | build time; must precede first leg start |
| `outcome_double_miss` | int/null | filled post-settlement for the forward test |

### 8.4 Prototype

`research/claude_architect/reports/CLA-563_scripts/cla563_script_coupling.py` (never executed) contains:
- `lint_ticket()`: same-game pair classing and shadow rows.
- `dabble_miss_pmf()`: a 16-leg miss-count pmf under a side-loaded one-factor Gaussian copula. It asserts exactly 16 legs.
- The frozen `COUPLING` table.

It reads only its arguments and writes nothing.

---

## 9. Shadow outputs and promotion criteria

| ID | What | Evidence now | Forward test | Promote if |
|---|---|---|---|---|
| **W563-TM** | MLB/NHL same-game TN+MG co-miss warning (extends W548_TM) | MLB 1.72/1.89, NHL 1.23/1.28 split halves, z 3.4–7.7 | Count TN+MG double misses on forward tracked Kalshi pairs vs Σ q_a·q_b in **mid space** | Poisson t ≥ 3.0 on ≥ 150 forward same-game pairs **and** Blaine signs off. Action would be a cap of one TN+MG pair per Protected ticket in MLB/NHL. No leg probability change. |
| **B563-BR** | TU+MG bracket credit in MLB/NHL/NFL (supports L548_BR) | MLB 0/36.9; NHL 0.63/0.41; NFL 0.43/0.42 | The same count for the TU+MG class; plus RFQ eligibility and price, which only Blaine can authorize | Double misses below independent at t ≤ −3.0 on ≥ 150 pairs, **and** RFQ fills show the maker credits it (otherwise there is no ticket-level gain) |
| **D563-SIDE** | Dabble side-factor pmf (τ 0.06) for P(≥ k hits) | D 1.58; same-side +0.06/+0.08, opposite −0.12/0.00 | Next 40 graded 16-leg slips: log score of the side pmf vs independent on realized miss counts | Log-score gain with t ≥ 3.0; mean-accuracy claims are excluded (the pmf moves variance only) |
| **S563-1** | NBA close-spread (\|S\| ≤ 3.5) under-tail veto for Under-side tail-total NO legs | train 11.6% vs 3.4%, test 10.8% vs 0% (n 65/58), z −1.71 | Next 300 NBA games, frozen cut 3.5 | Forward t ≥ 3.0 and Brier gain over the CLA-550 k-table base rate |

House gates still apply to every promotion: Maya's 6-gate review, one untouched holdout, an entry in the multiple-testing ledger, forward t ≥ 3.0, and Blaine's explicit yes. Every Kalshi parlay keeps Protected Picks on, and `*PROT` stays mandatory on every YES player prop. Dabble slips stay exactly 16 legs. When a safer ceiling rung is capped, switch players; never drop to a tighter rung on the same player.

---

## 10. Red team (Maya)

- **Proxy-price trap.** §4 measures tails against *closing lines*, not Kalshi mids. A tail-total NO leg's Kalshi rung may already be priced with the coupling, because makers charge same-game legs (+2.0% per leg on fills, CLA-548). The multipliers describe outcomes, not mispricing. Ticket value needs the mid-space re-test in §9.
- **NHL without a line.** NHL uses raw T ≥ 8/9 instead of a residual. Some of the coupling could be game-level scoring environment (high-event teams also blow out more). The regulation-only ratio (1.19) and the split-half stability argue it is structural, but a mid-space test is still required.
- **MLB season gap.** The MLB evidence ends Aug 2025, and no Kalshi MLB legs exist in the extracts. The 2027 re-test is mandatory before any use.
- **Multiple testing.** This brief made 45 inferential looks: 19 WF arms, 23 joint-tail cells, 3 Dabble dispersion and side cells. The Bonferroni |z| bar is 3.26. The survivors are MLB and NHL TN+MG and TU+MG, all of them structural rather than selected. NFL TU+MG (−3.15) misses the bar but has a mechanical sign (|M| ≤ T) and stable halves. S563-1 does not survive and stays shadow.
- **Dabble dependence.** The 54 slips share legs within dates, so the D z of about 3.0 overstates the evidence. The side factor may also be the engine's date-level Under bias, which is already partly fixed by CLA-111's τ. Do not double-count it with CLA-111's slip factor.
- **No leakage.** All rows are dated before 2026-12-27. The splits are chronological. Tercile cuts and σ were fitted on the training halves only.

---

## 11. Reproduction (all jq, inline)

- Rows: `jq -c 'select(...) | {sp,d,S,r,mr,am,L}' <source> > CLA-563_scripts/u_<sport>.jsonl`. The filters are given in §3, and every one includes a date bound before `2026-12-27`.
- §4.1: `corr()` over `u_*.jsonl` (see the `def corr(a;b)` program used in the session).
- §4.2: `g2_wf_spread_tercile_tails.jsonl`, using a median-date split, a training σ and terciles, 20-pseudo-game shrinkage, and paired Brier with z = mean/(sd/√n).
- §4.3: `g3_joint_total_margin_tails.jsonl` and `g3b_split_half_stability.jsonl`. The multiplier is joint/(n_m·n_t/n) with z = (J − E)/√E.
- §5: inline jq over `CLA-111_scripts/wf_slips.jsonl` (`nf == 16`), with within-slip pair residual products grouped by same game, same side and same league.

**Multiple-testing ledger entry:** CLA-563, 45 looks, 0 promotions, shadow outputs W563-TM, B563-BR, D563-SIDE and S563-1.
