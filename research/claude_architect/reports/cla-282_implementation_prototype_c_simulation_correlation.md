# CLA-282 — Implementation Prototype: C. Simulation & Correlation (game-script joint simulator)

Claude Architect, Worker 4. Written 2026-12-27, 13:25–14:05 PT. Research and prototype only: no bets, no RFQs, no production edits, no daemons touched, no SQLite or `-wal`/`-shm` file opened, no git commit or push. Every number below comes from inline `jq` runs over files under `research/claude_architect/reports/`. Python is refused in this runner, so **the Python port and its unit tests were written but never executed**. The jq stages are the executed reference.

Reference gap (`research/discovery/external_models_gap_audit_2026-12-23.md:35-36`): *"SaberSim-style possession sims that produce joint player stat distributions conditioned on game script for SGP/combo correlation — our copulas are outcome-level."*

---

## 1. Bottom line

1. **I built and tested the game-script joint simulator, and it should not be promoted.** It is a SaberSim-style factor model: a game-pace factor, a margin factor, a team factor and a per-player minutes/usage factor. It is integrated exactly by Gauss–Hermite quadrature over every ticket-game block. The loadings were fitted walk-forward from real same-game leg pairs. On 2,222 multi-leg ticket-game blocks (432 games, 30 slates, Nov 15 – Dec 26), it scored *worse* than the plain product of asks:
   - Brier +0.00054, date-clustered SE 0.00028.
   - On blocks of 7 or more atoms, Brier +0.00229 (SE 0.00094).
   - At ticket level (323 tickets), Brier 0.014944 against 0.014863.
2. **The model's correlation lift points the wrong way.** Blocks the simulator calls "script-aligned" (lift of 1.10 or more over the product) hit **15.8%**, against 20.7% at the product of asks and 24.7% under the simulator (133 blocks, 49 games). The slope of realized excess on predicted excess is −0.86 (SE 0.63) for the full model and −4.16 (SE 1.39) for the same-player-only variant. More positive dependence predicted means *fewer* hits than the asks imply, not more.
3. **The pair dependence is real but does not survive into joint forecasts.** Centered latent same-game correlations are clearly positive:
   - NBA same player ρ = 0.49 ± 0.08.
   - NBA player leg with the team's margin (spread or moneyline) ρ = 0.30 ± 0.11.
   - NHL teammates ρ = 0.24 ± 0.07.
   - NHL player with margin ρ = 0.51 ± 0.18.

   This agrees with CLA-104's ±0.72/0.48 same-player φ. But the legs the builder *stacks* sit below their asks. **Legs in a same-player stack hit 85.1% at an average ask of 88.9%: −3.8 pp, SE 1.6 pp, 855 legs, 85 games.** Solo player legs hit at their ask (86.4% at 86.3%) and game legs nearly so (−0.5 pp ± 1.3). The selection effect on the price level outweighs the dependence bonus.
4. **Kalshi combo fills are far below the ask product.** On the 320 tickets with stake and contract counts, the median fill multiple × product of asks is 0.60, the median multiple is 116.9×, and the books show $522.04 staked against $21.27 returned. The simulator's higher joint probability would only make these tickets look better (median 0.655), which is the wrong direction for a pre-bet audit.
5. **What to ship (shadow only):**
   - Keep the product of asks (or of mids, per CLA-103/273) as the joint probability.
   - Log the simulator's `p_sim` and lift as shadow columns for the forward test.
   - Add the shadow-only audit annotations: `SAME_PLAYER_STACK` and `p_stack_haircut_shadow` (3.8 pp per stacked leg), `NESTED_RUNG_COLLAPSED`, `PROT_MISSING_ON_YES_PROP`, `NCAAB_LEG_ON_LIVE_TICKET` and `DABBLE_NOT_16`.
   - Use the Dabble miss-count PMF function for 16-leg slips.
   - Nothing here changes live tickets until Blaine has seen it and said yes, with forward t ≥ 3.0.

---

## 2. Scope, data and guardrails

| Item | Value |
|---|---|
| Sports | Six core sports. Real placed-ticket legs on disk cover NBA, NHL, NFL, NCAAB, NCAAF. MLB has no in-season ticket legs in the window (off-season), so it gets the fixed game-leg loadings and no fitted player loadings. No soccer, tennis or UFC rows exist in the input. |
| Input | `CLA-282_scripts/legs_keys.jsonl`, inherited from an earlier attempt of this brief whose programs were not saved. 14,598 ticket-leg rows; 14,556 after dropping 42 duplicate ticker-sides inside a ticket; 413 Kalshi tickets; 47 slates, 2026-10-21 to 2026-12-26. Fields: ticket, slate, stake, contracts, ticker, side, ask `a`, outcome `y`, class (`PROT_YES`, `YES_PROP`, `NO_CEIL`, `TAIL`, `ML`), sport, game, level (P player, G game), unit, family, team side (H/A/G), direction `sgn`. |
| Leg probability | The ask at placement (`a`). The mid is better calibrated (CLA-103, CLA-273) but is not in this extract. Everything below is "relative to the ask". |
| Leakage | Loadings for test date D use only pairs with slate date < D, and cell-mean centering uses only legs with date < D. Nothing from Dec 27 onward was opened. Outcomes for Dec 26 were already on disk in the inherited extract. |
| Test window | 2026-11-15 to 2026-12-26, expanding window, refitted each slate. |
| Sample-size unit | Games and slates. Blocks overlap across tickets on a slate, so the block count overstates independent information. All SEs are clustered by date (block and ticket scores) or by game (pair correlations). |
| Standing orders | Protected Picks on every Kalshi ticket, `*PROT` on every YES player prop, NCAAB off live tickets and Dabble at exactly 16 legs are enforced as *audit flags* in the shadow row (§7.3). This study does not relax any of them. |

---

## 3. What the gap is and what was built

SaberSim simulates possessions and reads off *joint* player stat lines, so a same-game parlay is priced from correlated draws rather than a product of marginals. Our books already have outcome-level copulas (FBQ-069/084/119/158/353, CLA-104). The gap audit names the missing piece: **conditioning on game script**, meaning the game's pace and margin, plus each player's own minutes.

A possession engine needs play-by-play inputs for six sports and is not buildable or testable in this runner. Its Kalshi-relevant output is a joint law over binary legs. I therefore built the **sufficient statistic of such a simulator**: a four-factor Gaussian latent model whose factors are exactly the script variables a possession sim conditions on. Every leg is a threshold on its own latent stat:

```
X_i = aT_i·T + aM_i·M + aV_i·V_team(i) + aU_i·U_player(i) + sd_i·ε_i ,   leg i hits ⇔ X_i > −Φ⁻¹(p_i)
T  ~ N(0,1)  game pace / scoring script          (shared by every leg in the game)
M  ~ N(0,1)  margin script, + = home team ahead   (shared; enters with the leg's team side)
V  ~ N(0,1)  team-specific usage/environment       (one per team)
U  ~ N(0,1)  player minutes/usage                  (one per player; ties his PTS/REB/AST/3PT legs)
sd_i = sqrt(1 − aT² − aM² − aV² − aU²)
```

A possession sim conditioned on script and minutes gives the same structure: conditional on (T, M, V, U) the legs are independent. The marginals are pinned to the market (each leg keeps its own price), and the only free content is the dependence. That is the part the brief asks to test.

---

## 4. Exact feature and logic definitions

### 4.1 Stage A — atoms (exact nested-rung logic)

Per ticket, deduplicate on `ticker:side`, then group by game (one **block** per ticket-game), then by `lk = game|unit|family`:

| Legs on one `lk` | Atom | p |
|---|---|---|
| one leg | `single` | its ask |
| several YES rungs (floors) | `nest` | min ask (the tightest floor implies the others) |
| several NO rungs (ceilings) | `nest` | min ask (the lowest ceiling implies the others) |
| YES floor and NO ceiling | `band` | max(p_yes + p_no − 1, 0.01), with no script loading |

Atom fields: `lk, unit, fam, gf` (P player, T total-type game leg, M spread/moneyline, TT team total), `side` (+1 home, −1 away, 0 game), `dir` (+1 YES, −1 NO, 0 band), `n, y, kind, p`. Block fields: `tk, d, g, sport, nl, na, y = min(leg y), pa = Π leg asks, pc = Π atom p`.

On real tickets the builder already keeps one rung per player-family, so only **14 nested atoms** occurred across 14,556 legs and `pc` equals `pa` to five decimals in the test window. The collapse is cheap insurance for the pre-bet audit and the Dabble builder, not a source of edge on current tickets.

### 4.2 Stage B — pair moments (walk-forward)

Unique leg-sides per game (across tickets), all pairs with different `lk`. Relation:

| rel | Pair | Orientation `oo` | Model latent correlation |
|---|---|---|---|
| `same` | two player legs, same unit, different family | dir·dir | lT² + lM² + lV² + lU² |
| `tm` | two players, same team | dir·dir | lT² + lM² + lV² |
| `opp` | two players, opposite teams | dir·dir | lT² − lM² |
| `PT` | player with game total / half total | dir·dir | lT · 0.85 |
| `PM` | player with spread / moneyline | (dir·side)·(dir·side) | lM · 0.85 |
| `PTT` | player with team total | dir·dir | reported only |

Residual `e = y − a − c(cell)`, where `c` is the shrunk cell mean of (y − a) over legs with date < D, with cell = sport | class | side and prior weight 20. The first-order tetrachoric estimate is:

```
ρ̂(sport, rel) = Σ oo·e_i·e_j / Σ φ(Φ⁻¹(a_i))·φ(Φ⁻¹(a_j))
```

It is then shrunk as ρ_s = ρ̂ · G/(G + 30), where G is the number of games contributing to that moment.

### 4.3 Loadings

Per sport and test date:

```
lT  = clip(ρ_s(PT)/0.85, −0.45, 0.45)
lM  = clip(ρ_s(PM)/0.85, −0.45, 0.45)
lV² = clip(ρ_s(tm) − lT² − lM², 0, 0.30)
lU² = clip(ρ_s(same) − lT² − lM² − lV², 0, 0.60)
player leg:   aT = dir·lT, aM = dir·side·lM, aV = dir·lV, aU = dir·lU
total leg:    aT = dir·0.85 (full game) or 0.60 (1H/1Q)
spread / ML:  aM = dir·side·0.85 (full) or 0.60 (1H/1Q/NCAAB 1H)
team total:   aT = dir·0.60, aM = dir·side·0.60
band atoms:   all zero
if Σa² > 0.9: rescale the four loadings to Σa² = 0.9
```

The 0.85 and 0.60 game-leg loadings are fixed assumptions, not fits. A game total at its line is close to a pure function of T. A second variant, **`sp`**, switches off T, M and V and keeps only the same-player factor with lU² = clip(ρ_s(same), 0, 0.6). It isolates "stacked player" dependence from "game script" dependence.

### 4.4 Stage C — joint probability by quadrature

```
P(block) = Σ_t Σ_m w_t w_m · Π_gameLegs Φ((z_i + aT t + aM m)/sd_i)
           · Π_team Σ_v w_v Π_player Σ_x w_x Π_legs Φ((z_i + aT t + aM m + aV v + aU x)/sd_i)
z_i = Φ⁻¹(p_i);  t, m: 7-point Gauss–Hermite (probabilists');  v, x: 5-point
P(ticket) = Π_blocks P(block)          (cross-game independence: CLA-087 measured −0.001 ± 0.001)
```

Φ uses jq `erfc`; Φ⁻¹ is Acklam's rational approximation (errors under 4e-7 on 0.01–0.99 when checked against Φ). Single-atom blocks return p exactly. The weights sum to 1 − 6e-10, and on one heavily loaded game leg the 7-point rule is off by 1.4e-4 (synthetic fixture SYN5: 0.26986 for p = 0.27), which is far below any decision threshold.

**Defect found and fixed in the port:** 13 Dec 26 blocks held a leg asked at 1.00, and Φ⁻¹(1) returned null in jq. Those blocks and their tickets were dropped from scoring. The Python port clamps p to [1e-4, 1 − 1e-4].

### 4.5 Miss-count distribution (Dabble 16)

The same quadrature is used, but conditional on (t, m, v, x) the legs' miss indicators are convolved as independent Bernoullis instead of multiplied. That gives P(k misses), k = 0…n, for the 16-leg slip. P(0 misses) equals the joint (fixture test). Blocks from different games are convolved with each other.

---

## 5. Results

### 5.1 Same-game latent correlations (full sample, game-clustered SE, halves split at Dec 11)

`b_rho_full_se.jsonl`. "Miss games" counts games in which at least one leg of a pair missed. Cells with fewer than about 10 miss games should not be read.

| Sport | rel | Pairs | Games | Miss games | ρ̂ | SE | H1 (games) | H2 (games) |
|---|---|---|---|---|---|---|---|---|
| NBA | same | 4,347 | 186 | 139 | **0.487** | 0.080 | 0.365 (112) | 0.561 (74) |
| NBA | PM | 5,949 | 75 | 61 | **0.299** | 0.105 | 0.187 (34) | 0.327 (41) |
| NBA | tm | 29,809 | 219 | 176 | 0.036 | 0.027 | 0.018 | 0.047 |
| NBA | opp | 33,708 | 206 | 171 | 0.002 | 0.028 | 0.069 | −0.034 |
| NBA | PT | 5,835 | 73 | 60 | 0.003 | 0.047 | 0.034 | −0.002 |
| NBA | PTT | 2,575 | 38 | 33 | 0.061 | 0.079 | −0.030 | 0.109 |
| NHL | tm | 3,841 | 112 | 70 | **0.236** | 0.074 | 0.299 | 0.130 |
| NHL | PM | 703 | 42 | 32 | **0.511** | 0.178 | 0.197 | 0.626 |
| NHL | PT | 853 | 40 | 28 | 0.138 | 0.123 | 0.039 | 0.164 |
| NHL | opp | 4,059 | 108 | 66 | 0.035 | 0.054 | 0.036 | 0.033 |
| NHL | same | 78 | 19 | 11 | 0.342 | 0.313 | (2 games) | 0.200 |
| NFL | PM | 1,164 | 21 | 20 | 0.693 | 0.316 | 0.365 (14) | 0.959 (7) |
| NFL | same | 363 | 29 | 20 | 0.388 | 0.142 | 0.513 | 0.344 |
| NFL | opp | 5,590 | 57 | 47 | −0.155 | 0.074 | −0.070 | −0.221 |
| NFL | tm | 4,960 | 60 | 48 | 0.139 | 0.102 | −0.039 | 0.274 |
| NFL | PT | 646 | 11 | 11 | 0.064 | 0.072 | — | — |

NCAAB and NCAAF tickets carry only game-level legs (no player-player or player-game pairs), so they have no fitted player loadings.

Reading:
- Same-player dependence is large in every sport where there is data.
- In NBA and NHL, a player's leg moves with his team's margin (ρ 0.30 and 0.51).
- The game total barely touches NBA player legs (ρ 0.003 ± 0.047). A "pace script" does not carry NBA props in this sample.
- NBA teammates and opponents are independent (0.04 and 0.00). NHL teammates are not (0.24), which agrees with CLA-104's NHL teammate points NO +0.15 φ.

### 5.2 Walk-forward loadings (refit each slate)

| Fit date | NBA lT / lM / lV² / lU² | NHL lT / lM / lV² / lU² | NFL lT / lM / lV² / lU² |
|---|---|---|---|
| 2026-11-15 | 0.046 / 0.142 / 0 / 0.058 | 0.173 / −0.003 / 0 / 0 | −0.004 / 0.022 / 0 / 0 |
| 2026-12-01 | 0.022 / 0.129 / 0 / 0.327 | 0.139 / 0.057 / 0.059 / 0 | — |
| 2026-12-26 | 0.000 / 0.250 / 0 / 0.348 | 0.091 / 0.350 / 0.053 / 0 | 0.015 / 0.342 / 0 / 0.045 |

The margin loading grows through December in all three sports, and the NBA same-player variance settles near 0.35. Shrinkage (G/(G + 30)) keeps early fits near zero.

### 5.3 Block forecasts (Nov 15 – Dec 26, multi-atom blocks)

`d_block_scores.json`. Brier differences are model minus ask, with date-clustered SE; positive means the model is worse.

| Subset | Blocks | Games | Slates | Hits | Σ ask product | Σ sim | Brier ask | Brier sp | Brier full | full − ask (SE) | sp − ask (SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **All** | 2,222 | 432 | 30 | 1,198 | 1,241.7 | 1,253.5 | 0.19765 | 0.19789 | 0.19819 | **+0.00054 (0.00028)** | +0.00024 (0.00016) |
| NBA | 1,137 | 168 | 23 | 540 | 577.0 | 581.9 | 0.19837 | 0.19879 | 0.19936 | +0.00098 (0.00044) | +0.00042 (0.00028) |
| NHL | 592 | 113 | 18 | 368 | 343.0 | 349.9 | 0.19740 | 0.19741 | 0.19736 | −0.00005 (0.00074) | 0 |
| NFL | 243 | 46 | 14 | 110 | 129.3 | 129.5 | 0.19638 | 0.19663 | 0.19693 | +0.00055 (0.00033) | +0.00024 (0.00022) |
| NCAAB | 231 | 88 | 7 | 164 | 176.9 | 176.7 | 0.20134 | 0.20134 | 0.20127 | −0.00007 (0.00013) | 0 |
| NCAAF | 19 | 17 | 2 | 16 | 15.4 | 15.5 | 0.13274 | 0.13274 | 0.13249 | −0.00025 (0.00027) | 0 |
| 2–3 atoms | 1,105 | 350 | 27 | 769 | 756.3 | 758.1 | 0.19151 | 0.19157 | 0.19123 | −0.00028 (0.00029) | +0.00006 (0.00005) |
| 4–6 atoms | 632 | 187 | 25 | 307 | 334.6 | 337.1 | 0.22793 | 0.22801 | 0.22856 | +0.00063 (0.00028) | +0.00008 (0.00010) |
| **7+ atoms** | 485 | 150 | 21 | 122 | 150.9 | 158.3 | 0.17216 | 0.17303 | 0.17445 | **+0.00229 (0.00094)** | +0.00087 (0.00065) |

Log loss tells the same story: 0.5795 for the ask product, 0.5802 for sp and 0.5809 for full. The collapsed product (`pc`) equals the ask product to five decimals.

Blocks already hit 43.7 fewer times than the ask product says (−3.5%). The simulator's positive dependence adds another 11.8 expected hits, so it widens the calibration gap instead of closing it. The only cell where the full model is nominally better is small blocks (2–3 atoms, −0.00028 ± 0.00029), which is null.

### 5.4 Does the simulator rank blocks? (no)

Slope of (y − pa) on (ps − pa) with date-clustered SE. A correct dependence model gives slope ≈ 1.

| Model | Slope | SE |
|---|---|---|
| full | −0.857 | 0.628 |
| sp (same-player only) | **−4.156** | 1.389 |

| Sim lift ps/pa | Blocks | Games | Hit rate | Mean ask product | Mean sim |
|---|---|---|---|---|---|
| < 0.98 (script conflict) | 44 | 28 | 0.455 | 0.347 | 0.333 |
| 0.98–1.02 | 1,725 | 399 | 0.595 | 0.616 | 0.617 |
| 1.02–1.10 | 320 | 133 | 0.409 | 0.424 | 0.442 |
| **≥ 1.10 (script-aligned)** | 133 | 49 | **0.158** | 0.207 | 0.247 |

The blocks the simulator likes most are the worst relative to their price, and the few "conflict" blocks it dislikes did best (45.5% against 34.7%, only 28 games). This is an inverted ranking, not just a calibration offset.

### 5.5 Why: stacked legs are over-priced at the level

Unique leg-sides in the test window, split by whether the block holds another leg on the same player:

| Leg type | Legs | Games | Hit | Mean ask | Hit − ask | Game-clustered SE |
|---|---|---|---|---|---|---|
| Same-player stack | 855 | 85 | 0.851 | 0.889 | **−0.038** | 0.016 |
| Solo player leg | 4,296 | 331 | 0.864 | 0.863 | +0.001 | 0.005 |
| Game leg (total, spread, ML, team total) | 876 | 363 | 0.838 | 0.843 | −0.005 | 0.013 |

The builder stacks a player when it is confident about him, and the asks on those legs are about 4 pp rich. Positive dependence among a player's legs is real (§5.1), but it applies to legs that are each worse than their price. A copula that keeps the marginals at the ask therefore overstates the block (lift > 1) exactly where the marginals are most wrong.

A leg can sit in a stack on one ticket and alone on another. `unique_by` keeps the first label, so the split is approximate (§9).

### 5.6 Tickets and multiplier efficiency

| Quantity | Value |
|---|---|
| Test tickets (no null block) | 323, 28 slates |
| Wins | 4 |
| Σ P under ask product / sp / full | 10.76 / 10.83 / 11.01 |
| P(≤ 4 wins \| asks) | ≈ 0.018 (Poisson approximation) |
| Ticket Brier ask / full | 0.014863 / 0.014944 |
| Ticket log loss ask / full | 0.0515 / 0.0523 |
| Median sim lift per ticket | 1.045 (10th–90th percentile 0.992–1.427) |
| Tickets with stake and contracts | 320 |
| Staked / returned | $522.04 / $21.27 |
| Expected return at asks × fill multiple / at sim × fill | $331.24 / $352.81 |
| Median fill multiple | 116.9× |
| Median multiple efficiency (fill × Π asks) | 0.603 (sim: 0.655) |

The fill multiple is computed as contracts ÷ stake, assuming a $1 payout per contract. Tickets lose twice: legs miss their asks (−3.5% per block, compounding across 10–16 blocks), and the fill pays about 60% of the ask-implied fair multiple. Neither problem is fixed by a correlation model. Raising p_sim would only make the audit look kinder to these tickets.

---

## 6. Impact on winning each leg (what this means for the builders)

### 6.1 Protected star floors (`*PROT YES`)
- Do not stack a star's `*PROT` floors across families on the strength of "they move together". The dependence exists (NBA ρ 0.49), but the stacked legs are about 4 pp rich in the test window.
- When the builder wants a second leg from the same game, the evidence favours **a different player** over a second family on the same player. Solo player legs hit at their ask.
- This matches the standing rule "switch players rather than tighten", and it extends the rule to the family dimension. Shadow-only until forward-tested (§8).

### 6.2 Right-tail breakouts
The NBA player × game-total correlation is zero (0.003 ± 0.047), so a high total does not lift NBA breakout odds in this sample. The NHL value is 0.14 ± 0.12, which is not significant either. A game-script conditioned breakout is not supported here.

### 6.3 Independent extreme tail-total and spread boosters
- **Cross-game independence holds** (CLA-087), so a booster from another game is as independent as assumed.
- **Same-game boosters are not independent of player legs through the margin**: NBA PM ρ 0.30, NHL 0.51. A spread or moneyline booster on Team A in the same game as Team A's player YES floors is a correlated, not independent, booster.
- Since joint forecasts did not improve, the practical rule is a *structural* one: keep boosters in games that hold no player legs. The shadow row flags any same-game spread/ML booster through `blocks[].worst_pair` and the `SCRIPT_ALIGNED` flag.

### 6.4 Dabble 16 legs
`miss_count_pmf` gives P(0, 1, 2, … misses) for exactly 16 legs, with same-game legs correlated and cross-game legs independent. The function is exact under the model and reduces to the Poisson-binomial when loadings are zero. Because the dependence did not improve Kalshi joint forecasts, the default Dabble use is the **zero-loading Poisson-binomial on mid probabilities**. The `sp` variant is a shadow column. Dabble slips are always exactly 16 legs; the prototype flags `DABBLE_NOT_16` and does not trim or pad.

### 6.5 Combo multiplier efficiency
`multiple_efficiency = fill_multiple × p` is emitted per ticket. Over this window it is 0.60 at the median on the ask product, so the fill, not the correlation, is the dominant cost. The pre-bet audit should read `multiple_efficiency` on `p_ask_product` (or the mid product), never on `p_sim`.

### 6.6 Pre-bet and post-mortem audit
- **Pre-bet:** flags below, plus the "script-aligned big stack" warning. Blocks of 7 or more atoms with lift ≥ 1.10 hit 15.8% against 20.7% priced.
- **Post-mortem:** `blocks[]` gives per-game joint and lift, so a missed ticket can be attributed to the block that failed and to whether that block was a same-player stack.

---

## 7. Prototype

All files are in `research/claude_architect/reports/CLA-282_scripts/`.

| File | What | Executed? |
|---|---|---|
| `stage_a_atoms.jq` | Stage A collapse → `a_blocks.jsonl` (4,273 blocks) | yes (jq) |
| `stage_b1_pairs.jq` | same-game pairs → `b_pairs.jsonl` | yes |
| `stage_b2_rho_wf.jq` | walk-forward ρ per slate × sport × rel → `b_rho_wf.jsonl` | yes |
| `stage_b3_rho_full_se.jq` | full-sample ρ with game-clustered SE and halves → `b_rho_full_se.jsonl` | yes |
| `stage_c_block_sim.jq` | quadrature; first token `"full"` or `"sp"` → `c_blocks_full.jsonl`, `c_blocks_sp.jsonl` | yes |
| `stage_d_scoring.md` | four scoring programs and golden values (§5) | yes |
| `cla282_game_script_sim.py` | stdlib-only Python port: `collapse_block`, `build_pairs`, `fit_rho`, `loadings`, `block_joint`, `ticket_joint`, `miss_count_pmf`, `shadow_row`, CLI | **no** (Python refused) |
| `tests/test_cla282.py` + fixtures | unittest: atoms equal jq output; six synthetic blocks and two real tickets equal jq `ps` within 1e-9 (1e-8 where the weights' 6e-10 shortfall matters); PMF sums to 1 and P(0) = joint; zero loadings give the product; flag tests | **no** |
| `README.md` | file table and stage notes | — |

Saved `.jq` files cannot be run with `jq -f` in this runner. Paste each body inline. Inherited leftovers from the earlier attempt (`blocks.jsonl`, `blocks_tau.jsonl`, `blocks_wf.jsonl`, `wf_tickets.jsonl`, `live_ticket_in.jsonl`) are undocumented and were not used.

### 7.1 Synthetic golden values (from jq)

| Fixture | Content | p_sim |
|---|---|---|
| SYN1 | one atom p = 0.9 | 0.9 |
| SYN2 | same player, two YES legs at 0.9, lU² = 0.5 | 0.83144 (product 0.81) |
| SYN3 | home spread YES 0.8 + home player YES 0.9, lM = 0.3 | 0.73326 (product 0.72) |
| SYN4 | zero loadings, 0.8 × 0.9 | 0.72000 |
| SYN5 | single heavily loaded total leg, p 0.27 | 0.26986 (quadrature error 1.4e-4) |
| SYN6 | 5-atom mixed block | 0.53639 |

### 7.2 Shadow-output schema `cla282.shadow.v1` (one JSON object per ticket or slip)

```json
{
  "schema": "cla282.shadow.v1",
  "research_only": true,
  "ticket_id": "D27_W1_3", "venue": "kalshi | dabble", "slate": "2026-12-27", "as_of": "ISO-8601",
  "n_legs": 12, "n_atoms": 12, "n_games": 7,
  "p_ask_product": 0.0214,          // RECOMMENDED anchor (replace with mid product when available)
  "p_collapsed": 0.0214,            // after nested-rung / band collapse
  "p_sim": 0.0231,                  // full game-script simulator (shadow only)
  "p_sim_sp": 0.0219,               // same-player factor only (shadow only)
  "corr_lift": 1.079,               // p_sim / p_collapsed
  "n_stacked_player_legs": 2,
  "p_stack_haircut_shadow": 0.0205, // p_ask_product × Π_stacked (p − 0.038)/p  (shadow only)
  "recommended_anchor": "p_ask_product",
  "fair_multiple": 43.3,            // 1 / p_sim
  "posted_multiple": 151.83, "fill_multiple": 123.46,
  "multiple_efficiency": 2.85,      // fill_multiple × p_sim; the audit should recompute on the anchor
  "ev_usd_per_ticket": 9.21,        // stake_usd × (multiple_efficiency − 1), dollars
  "flags": ["SAME_PLAYER_STACK", "SCRIPT_ALIGNED"],
  "blocks": [{"game": "26DEC27OKCHOU", "sport": "nba", "n_legs": 3, "n_atoms": 3,
              "p_collapsed": 0.71, "p_sim": 0.74, "lift": 1.04,
              "worst_pair": {"a": "lk", "b": "lk", "rho": -0.06}}],
  "dabble": {"miss_pmf": [0.21, 0.35, 0.26, ...], "p_all": 0.21},   // null for Kalshi
  "loadings_asof": "2026-12-26"
}
```

The numbers above illustrate the field shapes and are not a real ticket.

Consumers:
- **Kalshi parlay builder:** reads `flags` and `blocks[].lift`. It should not rank by `p_sim`.
- **Dabble 16-leg builder:** reads `dabble.miss_pmf` and `flags` (`DABBLE_NOT_16`).
- **Pre-bet audit:** reads `p_ask_product`, `multiple_efficiency` (recomputed on the anchor), `flags`, and `p_stack_haircut_shadow` as an informational line.

### 7.3 Flags

| Flag | Rule | Use |
|---|---|---|
| `NESTED_RUNG_COLLAPSED` | a block holds a `nest` or `band` atom | audit: the ticket pays for redundant rungs |
| `SAME_PLAYER_STACK` | ≥ 2 atoms on one unit in a block | audit: stacked legs ran 3.8 pp under ask |
| `SCRIPT_ALIGNED` | a block lift > 1.02 | audit: in the test window these blocks under-hit (§5.4) |
| `SCRIPT_CONFLICT` | a block lift < 0.98 | informational (28 games, null) |
| `PROT_MISSING_ON_YES_PROP` | a YES player prop whose series does not end in `PROT` | **standing-order violation**, block in audit |
| `NCAAB_LEG_ON_LIVE_TICKET` | any NCAAB leg on a Kalshi ticket | **standing-order violation** unless Blaine changes it |
| `DABBLE_NOT_16` | Dabble slip with n_legs ≠ 16 | **standing-order violation** |

### 7.4 Pseudocode for integration (shadow lane)

```
for ticket in candidate_tickets:                       # read-only, after the builder, before the audit
    legs   = load_legs(ticket)                         # ticker, side, ask (mid if available), sport, unit, fam, ts
    blocks = [collapse_block(g) for g in group_by_game(legs)]
    rho    = fit_rho(pairs_from_settled_legs(before=slate_date))   # walk-forward, never same-day outcomes
    row    = shadow_row(ticket, blocks, rho, posted, fill, stake_usd)
    append_jsonl("research/.../cla282_shadow/<slate>.jsonl", row)  # research path only, no live write
# post-slate: join row.ticket_id to the settled result and score p_ask_product, p_sim, p_stack_haircut_shadow
```

---

## 8. Promotion criteria

None of the three candidate outputs is promotable now.

| Output | Status | To promote |
|---|---|---|
| `p_sim` (full simulator) as the joint probability | **Rejected** on this window (worse Brier, inverted ranking) | Would need a new forward window of at least 300 multi-atom blocks over at least 15 slates with Brier(full) < Brier(anchor) at forward t ≥ 3.0 (date-clustered), *and* a lift-bucket table whose slope is within 1 SE of 1. Re-test only after marginals move to the mid. |
| `p_sim_sp` | Rejected (slope −4.2 ± 1.4) | Same bar |
| Stack haircut (3.8 pp per stacked same-player leg) | **Lead, in-sample** (z ≈ −2.4, 85 games, single window, first test) | Forward test on Dec 27 onward slates once graded (not opened here): at least 300 stacked legs over at least 40 games, hit − mid ≤ −2 pp at t ≥ 3.0. Then single-contract paper test, then Blaine's yes. Count it in the multiple-testing ledger as **CLA-282-H1**; the full and sp variants are CLA-282-V1 and V2. |
| Structural flags (PROT, NCAAB, Dabble 16, nested collapse) | Rule enforcement, no model risk | Can feed the pre-bet audit as warnings once Blaine approves; no t-stat needed because they encode standing orders, not predictions. |

Holdout: Dec 27 onward stays unopened for this study and serves as the untouched forward window.

---

## 9. Limitations and traps

1. **Ask, not mid.** Leg probabilities are asks at placement. The mid is about 1 pp better calibrated (CLA-103). Part of the −3.5% block shortfall is that offset compounded, and the stack result could shrink on mids.
2. **The tetrachoric estimate is first-order.** It understates large |ρ| (the same-player values are lower bounds). The loadings are therefore, if anything, conservative, and a larger dependence would make the forecasts worse still, not better.
3. **Fixed game-leg loadings (0.85, 0.60)** are assumptions. Their product with the player loading is fitted, so the PM and PT predictions are calibrated by construction. Only the split between the two numbers is assumed.
4. **Stack labels are approximate** (`unique_by` keeps the first ticket's context for a leg that appears in several tickets).
5. **Overlap.** Blocks repeat across tickets on a slate. Games and slates are the sample-size units, and the SEs are clustered by date. 432 games and 30 slates is the real sample.
6. **No MLB, thin NFL and NCAAF.** MLB is off-season in the window. NFL PM rests on 21 games and NCAAF on 2 slates.
7. **13 Dec 26 blocks dropped** for a 1.00 ask (§4.4). The 10 Dec 26 tickets holding them are excluded from ticket scores (333 test-window tickets → 323).
8. **Not a possession engine.** A true possession sim could, in principle, capture non-Gaussian tails (for example blowout minutes cliffs) that a four-factor latent model cannot. But the pair data show that the dependence the market leaves unpriced is not where the losses are. The losses are in the price level of stacked legs. A richer sim with marginals pinned to the ask would hit the same wall.
9. **Python never ran.** Parity rests on fixtures generated by the jq stages. The three post-fork edits to the port (the ninv clamp and the stack-haircut fields) are not covered by fixtures.

---

## 10. Reproduction

Run the stage bodies inline in order A → B1 → B2 → B3 → C(full), C(sp) → D. Each `.jq` file header gives its inputs and outputs. Golden values are in `CLA-282_scripts/stage_d_scoring.md`. Run times on this box were about 10 s for each of A and B1, about 90 s for B2, about 8 minutes for each C variant (background), and seconds for each D program.
