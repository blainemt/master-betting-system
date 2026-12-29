# CLA-729 — Leg-selection rules: follow-through on CLA-694 (walk-forward validation of CLA-652, live and sharp-market integration), pass 2

**Worker:** Claude Architect, worker 3 · **Written:** Dec 28, 2026, about 08:30–09:30 AM PT · **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only · **Status:** research, spec and shadow prototype only. No bets, no RFQs, no SQLite, no production edits, no daemon changes, no commits.

**Builds on:** CLA-694 (pass 1 of this follow-through: the mid is the leg probability, the mid floor is HOLD as a block, the 5¢ width block is rejected, the bid < 0.30 rule is redundant, fitted haircuts are rejected). This pass does not re-run those tests. It adds **six new tests** (T1–T6), runs a v3 gate on two live pool snapshots and on the prebuilt rung files, and turns the combined evidence into explicit rules for the Kalshi 100x/250x/500x/1000x ladder and the Dabble 16.

**Holdout:** graded rows come from games dated Dec 25 or earlier (tracker panel) and Dec 26 or earlier (placed panels). The Dec 27 08:05 and Dec 28 08:26 pool snapshots and `data/prewarm_pool/rung_*X.json` were read for **quotes only**. No Dec 27+ results were opened.

**Programs and outputs:** `research/claude_architect/reports/CLA-729_scripts/`. The README there has every jq body as run. `python3` needs approval in this runner, so every number comes from inline `jq`. `cla729_leg_select_v3.py` is an **unexecuted** port of the jq gate. The jq gate passes 12/12 fixtures.

---

## 0. Bottom line

1. **The product of mids is the right ticket probability, and caps do not change accuracy.** T4 packed tracker legs into 8-leg and 16-leg slips under five selection rules (6,374 slips in total).
   - In every cell, the realized all-hit rate equals the product of mids (|z| ≤ 1.96; 19 of 20 cells under 1.1).
   - The product of asks overstates all-hit in 19 of 20 cells: by 2.6–6.5 pp at 8 legs and 3.4–9.2 pp at 16 legs under rules A–D. At 16 legs and the 0.90 floor (rule B) that is 0.410 claimed against 0.343 realized, which is 20% relative. The one exception is the small YES-only rule at 16 legs and 0.85 (64 slips).
   - Capping slips at 1 leg per player and 2 per game did not change realized all-hit against the product of mids.
2. **There is no special effect just under a round-number floor.** T3 bucketed the mid in 2¢ steps and found it calibrated in every bucket from 0.80 to 0.98 (NBA+NHL, |hit − mid| ≤ 1.6 pp, |z| ≤ 1.66). T3b then took legs whose ask clears the floor but whose mid does not, at seven floors including three placebo floors. They hit −1.5, −0.2, **−3.9**, +1.2, +0.5, +0.3 and −1.6 pp against their mid. CLA-694's 0.85 cell is the only one at |z| > 2. **Use the mid as-is.** No safety margin above the floor is warranted.
3. **Same-player stacks are the clearest new selection signal.** In T5b, on de-duplicated placed legs (NBA+NHL props, asks 0.80–0.99):
   - Legs whose player had another market on the same day's tickets hit **3.3 pp worse against their ask than solo legs** (n 2,373 vs 1,433, game-clustered **z −3.07**). The sign is the same in both halves of the month (−3.9 and −2.5 pp), on YES (−5.2) and on NO (−2.6).
   - Centered on the mid, the gap is −3.4 pp (z −1.9, quoted subset).
   - T2 shows the dependence is positive (NBA same-player YES+YES ρ 0.159, z 3.95). Stacking therefore does not hurt the joint probability through correlation. The stacked legs are individually worse.
   - **Rule: one player-prop leg per player per ticket.** This is exploratory (the cell was chosen after the descriptive table) and historical, so it goes to the forward test, not straight into the placer.
4. **Different-player, same-game legs are independent in NBA and nearly so in NHL** (T2: ρ 0.001 and 0.041; cross-game 0.000). The only accuracy-backed game cap is **NHL ≤ 2 legs per game**. For NBA, NFL and NCAAF the game cap is an exposure choice, not an accuracy rule.
5. **Payout-first ordering picks the worst legs first.** Under late-slate leg caps the placer sorts by lowest ask (`fast_parlay_placer.py:561`). T6: among placer-admissible legs within 1¢ of the floor, **60–67% have a mid below the floor**, against 0–2% of legs 3¢ or more above it. **Rule: never order by raw ask.** Payout-first may draw only from legs with mid ≥ F, and ask-only admits (`DEMOTE`) go to the back of every queue (§3.4).
6. **At a 0.90 floor, the live pools cannot reach the 100x posted target without breaking the *PROT rule.**
   - Every non-blocked leg in the Dec 28 08:26 pool together gives a posted ceiling of **34x** (66 legs). On Dec 27 08:05 it is **176x** (123 legs). The 100x rung's posted target is 220x.
   - Today's prebuilt `rung_100X.json` reaches 231x only by carrying **30 *PROT YES legs that fail the 96¢/4¢ rule** (mean ask 0.939, mean mid 0.921).
   - **Neither `fast_parlay_placer.py` nor `prewarm_pool.py` enforces the 96¢/4¢ rule** (grep for 0.96 finds nothing). That rule exists only in research shadow gates.
   - On that rung, the product of mids is **0.211×** the product of asks, so the fair multiplier at the mid is about 1,097x against 231x posted.
   - **Rule: `RUNG_INFEASIBLE`.** If the eligible legs cannot reach a rung's posted target, do not build that rung. Never relax the *PROT gate or Blaine's floor to fill it.
7. **The width tax is the main multiplier-efficiency cost, and *PROT legs carry most of it.** *PROT legs that pass 96¢/4¢ sit at mean ask 0.970 and mean mid 0.951 (3.8¢ wide) in both snapshots. That costs about 2.0% of ticket value per leg (ln 0.970/0.951). Across the 66 non-blocked legs of the Dec 28 08:26 pool, the ticket keeps **0.369** of its ask-claimed probability. **Rule:** report `width_tax = Σ ln(ask/mid)` and the fair multiplier `1/Π mid` next to the posted multiplier. Order Kalshi rung legs by τ = ln(mid)/ln(ask), after keeping each player's safest eligible rung (the CLA-721/723 spread-tax ordering). Order Dabble legs by mid.

**Verdicts (§6):**

| Item | Verdict |
|---|---|
| `p_leg = mid`, ticket probability = Π mid | **Supported** (CLA-694 calibration + T4 slip-level calibration). A reporting change for Blaine |
| Order by mid (Dabble) or τ (Kalshi), never raw ask; payout-first only on mid ≥ F; `DEMOTE` ask-only admits | **Shadow.** Ordering only: no leg is blocked, so the CLA-694 HOLD on the mid-floor block stands. Needs Blaine's sign-off |
| One player-prop leg per player per ticket | **Shadow; forward test.** Historical z −3.07, exploratory |
| NHL ≤ 2 legs per game | **Keep** (T2 + CLA-104). Exposure default of 2 per game elsewhere |
| `RUNG_INFEASIBLE` instead of relaxing gates | **Plumbing.** Needs Blaine's sign-off |
| *PROT 96¢/4¢ enforced in the placer path | **Plumbing gap.** Evidence: CLA-276/296/715. Needs Blaine's sign-off |
| Floor safety margin (mid ≥ F + x) | **Reject** (T3/T3b) |
| Switch player rather than take a tighter rung | **Keep.** Tighter rungs are calibrated at their mid (T1 here; CLA-723 N2), but cost 15–17 pp of probability (CLA-723) and add same-player exposure (T5b) |

---

## 1. Data and what is new relative to CLA-694

| Panel | Rows | Use here |
|---|---|---|
| `CLA-694_scripts/wf694.jsonl` | 29,674 graded tracker legs, Dec 3–25 (test window Dec 8–25). Last pre-tip quote: ask `la`, mid `lm`, width `lw` | T1, T2, T3, T3b, T4, T6 |
| `CLA-644_scripts/j644.jsonl` | 7,272 placed legs, **already one row per ticker:side** (`copies` = number of tickets). So CLA-715's copy-inflation trap does not apply | T5, T5b |
| `CLA-715_scripts/placed_asof.jsonl` | 7,358 placed ticket-legs. *PROT YES rows used for an ask-band check on unique legs | §2.6 |
| `data/prewarm_pool/pool_20261227T0805.json`, `pool_20261228T0826.json`, `rung_{100,250,500}X.json` | quotes only | §2.7, §4 |
| `CLA-694_scripts/w6_pool_snapshots.jsonl` | 66 Dec 27–28 snapshots, eligible tickers | stacking frequency (§2.4b) |

**Relation to the sibling leg-rule briefs finished this morning:**
- **CLA-721 and CLA-717** set out the κ/τ ladder-efficiency framework: τ = ln(mid)/ln(ask), P(win at M) = M^−κ. They report same-player r 0.12–0.60 and placed same-player double misses at 23 vs 6.9 expected.
- **CLA-723** finds that tighter rungs are calibrated at their mid but cost 15–17 pp of probability, and that κ ordering keeps R = Π(mid/ask) at 0.82 vs 0.50 for mid ordering at 100x.
- **CLA-727** finds the Dec 28 pool cannot fill the ladder without relaxing rules.

This pass does not re-derive any of that. What it adds:
- (a) a **realized** slip-level calibration test of Π mid (T4), where CLA-721's realized test was directional only;
- (b) the near-floor/placebo null (T3b);
- (c) a game-clustered hit-rate test of stacked vs solo unique placed legs (T5b);
- (d) the code finding that payout-first ordering preferentially picks ask-only admits (T6);
- (e) the code finding that the *PROT 96¢/4¢ rule is absent from the placer and prewarm path, with today's rung files carrying 30–49 failing *PROT legs;
- (f) the rules spec, shadow gate and fixtures.

- **Leg hit:** `y = (result == side)`. **Mid:** (ask + bid)/2. **Width:** ask − bid.
- **Sports:** the tracker holds NBA, NHL and NCAAB only. NFL and NCAAF props are not tracked, and MLB is out of season. "Live" means NBA+NHL. NCAAB numbers are research-only; its betting exclusion stays.
- **Walk-forward:** none of the new rules has a fitted parameter. Thresholds come from Blaine's floors, the placer's 8¢ cap and the CLA-276/296 96¢/4¢ rule, so every test is an out-of-sample evaluation of a fixed rule on Dec 8–25. Nothing was tuned on these data.
- **Significance:** game-clustered z unless stated otherwise. T2 and T4 cluster by date, because slips and pairs span games.

---

## 2. Results

### 2.1 Mid calibration and the near-floor test (T3, T3b)

NBA+NHL, asks 0.80–0.99, width ≤ 8¢, Dec 8–25 (`t3_mid_calibration_2c.jsonl`):

| Mid bucket | n | Games | Hit | Mid | Hit − mid (pp) | z | Hit − ask (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.80–0.82 | 757 | 131 | 0.793 | 0.808 | −1.6 | −1.04 | −2.5 |
| 0.82–0.84 | 908 | 139 | 0.836 | 0.828 | +0.8 | 0.67 | −0.1 |
| 0.84–0.86 | 898 | 132 | 0.841 | 0.848 | −0.8 | −0.61 | −1.6 |
| 0.86–0.88 | 997 | 139 | 0.881 | 0.868 | +1.2 | 0.98 | +0.4 |
| 0.88–0.90 | 1,069 | 140 | 0.894 | 0.888 | +0.6 | 0.56 | −0.3 |
| 0.90–0.92 | 1,005 | 138 | 0.921 | 0.908 | +1.3 | 1.66 | +0.4 |
| 0.92–0.94 | 900 | 132 | 0.923 | 0.928 | −0.5 | −0.50 | −1.4 |
| 0.94–0.96 | 632 | 110 | 0.943 | 0.947 | −0.4 | −0.51 | −1.5 |
| 0.96–0.98 | 414 | 86 | 0.964 | 0.966 | −0.2 | −0.24 | −1.3 |

By subgroup: NBA YES is within 2.4 pp in every bucket with n ≥ 100; NBA NO within 1.7 pp except 0.80–0.82 (−4.4, z −2.05). NHL runs above its mid at 0.80–0.86 (+4 to +8 pp, n 73–117). NCAAB is within 1.9 pp.

Near-floor test (`t3b_floor_discontinuity.jsonl`). Width ≤ 5¢. Rows are mids in [F − 3¢, F) whose ask is ≥ F (CLA-694's X1 shape) against those whose ask is < F:

| F | Ask ≥ F: n, hit − mid (z) | Ask < F: n, hit − mid (z) | Just above F: n, hit − mid (z) |
|---|---|---|---|
| 0.80 | 449, −1.5 (−0.72) | 583, +2.0 (1.07) | 1,188, −0.3 (−0.29) |
| 0.82 (placebo) | 448, −0.2 (−0.08) | 676, −2.7 (−1.61) | 1,351, −0.8 (−0.79) |
| **0.85** | **538, −3.9 (−2.26)** | 813, +1.2 (0.98) | 1,425, +1.5 (1.52) |
| 0.87 (placebo) | 569, +1.2 (0.71) | 806, −0.8 (−0.60) | 1,564, +0.7 (0.81) |
| 0.90 | 643, +0.5 (0.42) | 921, +0.8 (0.72) | 1,457, +0.8 (1.16) |
| 0.92 (placebo) | 577, +0.3 (0.28) | 960, +1.5 (1.66) | 1,231, −0.7 (−0.82) |
| 0.95 | 416, −1.6 (−1.22) | 815, −0.2 (−0.23) | 687, 0.0 (−0.01) |

**Reading:** the "ask clears, mid does not" shape averages about −0.7 pp against its own mid across the seven floors, and one floor in seven is at |z| > 2. That is what noise looks like. The CLA-694 headline cell (0.85) is real in-sample but does not generalize to neighboring or placebo floors. So:
- there is no floor-specific veto;
- there is no safety margin above the floor;
- the leg's probability is its mid, wherever the floor sits.

### 2.2 Safest rung vs tighter rung on the same player (T1)

`t1_rung_rank.jsonl`. For each player, market and side on a date, rungs were ranked by mid (rank 0 = safest). The test set is legs with ask ≥ F and mid ≥ F.

| F | Rank 0: n, hit, mid, hit − mid (z) | Rank 1: n, hit, mid, hit − mid (z) | Rank ≥ 2 |
|---|---|---|---|
| 0.85 | 5,174, 0.912, 0.907, +0.5 (1.17) | 315, 0.908, 0.878, +3.0 (1.94) | 0 |
| 0.90 | 2,920, 0.934, 0.932, +0.2 (0.46) | 62, 0.903, 0.914, −1.0 (−0.27) | 0 |

- The tracker logs at most two rungs per player-market-side, and rarely two. NHL and NBA YES have essentially none.
- The tighter rungs it does hold are calibrated to their mid.
- **So the standing order "if the safer rung is capped, switch players rather than drop to a tighter rung" cannot be supported or refuted on calibration from this panel.** Its support is the stacking result in §2.4b: a tighter rung on the same player is a second exposure to the same player.

### 2.3 Pair dependence (T2)

Standardized residual `z = (y − mid)/√(mid(1 − mid))`, asks 0.80–0.99, width ≤ 8¢, Dec 8–25. ρ is the mean pairwise product; SE is a date-clustered ratio estimator (`t2_pair_correlation.jsonl`).

| Group | Same player, same market (rung pairs) | Same player, other market | Same game, other player | Other game, same date |
|---|---|---|---|---|
| NBA all | 0.066 (z 4.05; 3,894 pairs) | 0.036 (z 4.04; 18,378) | **0.001** (z 0.75; 282,097) | 0.001 (z 0.80) |
| NBA YES only | 0.256 (z 1.89; 96) | **0.159 (z 3.95; 2,227)** | −0.006 (z −1.02) | −0.002 |
| NBA NO only | 0.651 (z 6.42; 1,008) | 0.099 (z 8.52; 8,153) | 0.002 (z 0.71) | 0.001 |
| NHL | 0.598 (14 pairs) | none | **0.041 (z 2.76; 5,925)** | 0.007 (z 0.70) |
| NCAAB (game lines) | 0.229 (z 10.05; same game, same market) | −0.001 (same game, other market) | — | −0.001 |

**Reading:**
- Dependence lives inside a player (and inside a game market's own rungs). It does not cross players in NBA, and is small in NHL.
- This matches CLA-104 (different-player ≤ 0.15 on tetrachoric scale) and CLA-282 (same player 0.49 tetrachoric). It is now confirmed **centered on the mid**, which avoids the uncentered-residual trap CLA-104 flagged.
- NCAAB spread × total in the same game is 0.00, which supports CLA-104's finding that booster pairs are independent.
- **Positive dependence raises a ticket's all-hit probability for given marginals.** So caps are not an accuracy fix for correlation. They are justified by T5b (stacked legs are individually worse) and by exposure.

### 2.4 Realized slips (T4): ticket math, caps and the mid gate

Disjoint first-fit slips per date from NBA+NHL tracker legs (Dec 8–25). Legs are de-duplicated to one per player-market-side and only complete slips are scored. Rules:
- **A:** ask ≥ F, ranked by ask, no caps.
- **B:** A plus mid ≥ F, ranked by mid.
- **C:** B plus 1 leg per player and ≤ 2 per game.
- **D:** A plus the C caps.
- **E:** C restricted to YES legs.

Results (`t4_slip_summary.jsonl`):

| F | K | Rule | Slips (dates) | All-hit | Π mid | Π ask | z (all-hit − Π mid) | ≤ 1 miss | Misses vs mid / vs ask (z) |
|---|---:|---|---|---:|---:|---:|---:|---:|---|
| 0.90 | 16 | A ask | 212 (12) | 0.316 | 0.316 | 0.376 | −0.02 | 0.684 | −0.11 / **+1.83** |
| 0.90 | 16 | B mid | 178 (12) | **0.343** | 0.347 | 0.410 | −0.17 | 0.719 | −0.51 / +1.31 |
| 0.90 | 16 | C mid+caps | 142 (8) | 0.324 | 0.351 | 0.416 | −0.51 | 0.718 | −0.44 / +1.23 |
| 0.90 | 16 | D ask+caps | 171 (8) | 0.316 | 0.318 | 0.380 | −0.07 | 0.643 | +0.13 / **+2.05** |
| 0.90 | 16 | E YES only | 27 (6) | 0.333 | 0.311 | 0.362 | 0.33 | 0.593 | 0.25 / 1.58 |
| 0.90 | 8 | A | 435 (13) | 0.547 | 0.547 | 0.596 | −0.01 | 0.892 | −0.38 / +1.62 |
| 0.90 | 8 | B | 360 (13) | **0.581** | 0.578 | 0.627 | 0.10 | 0.914 | −0.51 / +1.32 |
| 0.90 | 8 | C | 342 (11) | 0.570 | 0.581 | 0.631 | −0.42 | 0.927 | −0.76 / +1.20 |
| 0.85 | 16 | A | 343 (13) | 0.245 | 0.235 | 0.279 | 0.50 | 0.577 | −0.77 / **+2.04** |
| 0.85 | 16 | B | 317 (13) | **0.252** | 0.250 | 0.295 | 0.13 | 0.580 | −1.22 / +1.36 |
| 0.85 | 16 | C | 254 (8) | 0.232 | 0.254 | 0.300 | −0.64 | 0.567 | −0.64 / +1.76 |
| 0.85 | 8 | A | 695 (13) | 0.466 | 0.460 | 0.500 | 0.36 | 0.827 | −0.65 / **+2.12** |
| 0.85 | 8 | B | 643 (13) | **0.491** | 0.477 | 0.517 | 1.02 | 0.844 | −1.27 / +1.29 |

(The F 0.85 rows for D and E are in the file: all |z vs Π mid| ≤ 1.96.)

**Reading:**
- **Π mid is calibrated at the slip level.** Leg-level calibration (CLA-694) survives aggregation into 8 and 16 legs, including uncapped slips with up to 5 legs per game. The ask product overstates realized all-hit by **3.4–9.2 pp at 16 legs** and 2.6–6.5 pp at 8 (rules A–D). For the YES-only rule E it is +2.9 and −1.9 pp at 16 legs, on 27 and 64 slips.
- **The mid gate (A → B) lifts realized all-hit by +2.5 to +3.4 pp at 8 legs and +0.7 to +2.7 pp at 16 legs**, consistent with CLA-694's leg-level +0.7 to +1.3 pp. Slip sets differ between rules (B has fewer legs), so this is a descriptive comparison, not a paired test.
- **Caps (B → C, A → D) do not improve accuracy against Π mid.** The capped rules fill fewer complete slips (8–11 dates instead of 12–13), because slates with few games cannot fill 16 legs at 2 per game. For a Dabble 16 on a thin slate, the game cap binds first. That is a feasibility constraint to plan around.

### 2.4b Same-player stacks on placed legs (T5, T5b)

Placed unique legs, NBA+NHL props, asks 0.80–0.99 (`t5_placed_stack_copies.json`, `t5b_stack_diff.json`). "Stacked" means the same player had a second distinct series (points, rebounds, assists, threes…) among that day's placed legs.

| Cut | Stacked: n, hit, ask, hit − ask | Solo: n, hit, ask, hit − ask | Stacked − solo (pp) | z |
|---|---|---|---|---:|
| All | 2,373, 0.890, 0.899, −0.9 | 1,433, 0.910, 0.886, +2.4 | **−3.3** | **−3.07** |
| NBA only | 2,269 | 636 | −3.3 | −2.45 |
| Unprotected YES (banned now; proxy for floors) | 712, 0.868, 0.891, −2.3 | 314, 0.920, 0.892, +2.8 | −5.2 | −2.26 |
| NO ceilings (banned now) | 1,661, 0.899, 0.902, −0.3 | 1,119, 0.907, 0.885, +2.2 | −2.6 | −2.13 |
| Dec 1–14 | 1,146 | 1,024 | −3.9 | −2.86 |
| Dec 15–26 | 1,227 | 409 | −2.5 | −1.44 |
| vs tracker mid (quoted subset) | 1,373, hit − mid +0.6 | 438, hit − mid +4.0 | −3.4 | −1.90 |

Reuse across tickets (`copies`) is null: 1 copy +0.5 pp vs ask (n 2,443), 2–3 copies +0.2 (n 1,029), 4+ copies −0.9 (n 334, z −0.41). The placer's `SHARED_LEG_CAP = 2` is an exposure rule with no accuracy cost or benefit.

**Reading:**
- This replicates CLA-282-H1 (−3.8 pp vs ask on ticket-legs, in-sample) on de-duplicated legs with game clustering, and the effect keeps its sign across halves and leg types.
- The tracker cannot show the same contrast (T5c: 7,187 multi-market vs 34 solo NBA legs), because nearly every tracked player has several markets. So this is a property of **which players the builder stacks**, not of the market as a whole.
- On the live pools the per-player cap would bind on **58 of 882 CLA-694-v1-eligible *PROT leg-instances (6.6%)**, in 23 of 66 Dec 27–28 snapshots, with at most 2 stacked players per snapshot. In the two v3 snapshots here, no player had two eligible *PROT legs.

### 2.5 Payout-first ordering (T6)

Placer-admissible NBA+NHL legs (ask ≥ F, width ≤ 8¢), Dec 8–25 (`t6_payout_first_band.jsonl`):

| F | Ask within 1¢ of F: n, share with mid < F, hit, ask, mid | Ask 1–3¢ above: n, share mid < F, hit | Ask ≥ 3¢ above: n, share mid < F, hit, ask |
|---|---|---|---|
| 0.85 | 899, **0.605**, 0.836, 0.855, 0.846 | 491, 0.014, 0.876 | 4,651, 0.000, 0.917, 0.923 |
| 0.90 | 1,063, **0.602**, 0.912, 0.905, 0.896 | 494, 0.032, 0.905 | 2,082, 0.000, 0.939, 0.952 |
| 0.95 | 616, **0.672**, 0.933, 0.955, 0.945 | 269, 0.063, 0.981 | 281, 0.021, 0.954, 0.983 |

`build_wave` switches to `payout_first` (lowest ask first) whenever a late-slate leg cap applies (`fast_parlay_placer.py:558–578`). The legs it takes first are mostly ask-only admits: the 1¢ band at 0.85 and 0.95 hits 1.9 and 2.2 pp under its ask. Ranking by mid fixes this without blocking any leg.

### 2.6 *PROT YES by ask band (placed, unique legs)

From `CLA-715_scripts/placed_asof.jsonl`, one row per leg, against the ask paid:

| Ask band | n | Games | Dates | Hit | Ask | Hit − ask (pp) |
|---|---:|---:|---:|---:|---:|---:|
| < 0.90 | 213 | 23 | 3 | 0.803 | 0.837 | −3.5 (z −1.06) |
| 0.90–0.95 | 177 | 23 | 3 | 0.853 | 0.923 | **−7.0 (z −2.20)** |
| 0.96–0.97 | 18 | 12 | 2 | 1.000 | 0.964 | +3.6 |
| 0.98–0.99 | 21 | 11 | 1 | 1.000 | 0.984 | +1.6 |

The *PROT record is short (three dates), but it points the same way as CLA-276/296/715: below 96¢ is the losing zone. The 39 legs at 96¢+ all hit. That is too few to estimate a rate, but it is consistent with the rule.

### 2.7 Live pools and the prebuilt rungs under v3 (quotes only)

v3 gate at F = 0.90 (`shadow_v3_pool_*.jsonl`):

| Snapshot (PT) | Legs | BLOCK | ELIGIBLE | HOLD | DEMOTE | Top block reasons | *PROT eligible (mean ask / mid / width) |
|---|---:|---:|---:|---:|---:|---|---|
| Dec 27 08:05 | 588 | 465 | 108 | 14 | 1 | *PROT 96/4: 440; ask < F: 282 | 24 (0.970 / 0.951 / 3.8¢) |
| Dec 28 08:26 | 237 | 171 | 41 | 24 | 1 | *PROT 96/4: 138; ask < F: 109 | 10 (0.969 / 0.951 / 3.6¢) |

On Dec 28 08:26, **13 of the 24 NHL HOLD legs are also ask-only admits** (for example `KXNHLSPREAD-26DEC28LAVAN-VAN3` NO at 0.90/0.89, mid 0.895). Once goalies confirm, the re-quote decides whether they become ELIGIBLE or DEMOTE.

Ladder feasibility. The posted ceiling is 1/Π ask over **all** non-blocked legs, which is the most any rung could reach:

| Set | n | Posted max | Fair at mid (1/Π mid) | Efficiency Π mid / Π ask | Width tax Σ ln(ask/mid) |
|---|---:|---:|---:|---:|---:|
| Dec 27 08:05 non-blocked | 123 | 176x | 715x | 0.246 | 1.40 |
| Dec 27 08:05 ELIGIBLE only | 108 | 65x | 203x | 0.321 | — |
| Dec 27 08:05 ELIGIBLE, width ≤ 2¢ | 76 | 26x | 45x | 0.583 | — |
| Dec 28 08:26 non-blocked | 66 | 34x | 93x | 0.369 | 1.00 |
| `rung_100X.json` as built (96 legs; 30 fail *PROT 96/4) | 96 | 231x | 1,097x | **0.211** | — |
| `rung_250X.json` (40 fail) | 106 | 651x | 3,669x | 0.177 | — |
| `rung_500X.json` (49 fail) | 115 | 1,684x | 11,174x | 0.151 | — |

Two things are wrong with the current path:
- (a) the posted targets (220 / 650 / 1,600) cannot be met from the morning pools without the sub-96¢ *PROT legs;
- (b) nothing in the placer path removes those legs.

The realized record agrees. CLA-715's 131 fully-quoted tickets won **1** time, against **5.2** expected at the asks (mean ask product 0.0394). The Poisson chance of 1 or fewer wins at that expectation is about 3.5%.

---

## 3. Leg-selection rules v3 (shadow; schema `cla729.leg_select.v3`)

All rules apply at the **placer re-fetch quote**, not at the pool snapshot. The pool churns 8–9% per 15–20 minutes (CLA-694 §6). F is Blaine's requested floor (default 0.90).

### 3.1 Leg features (exact definitions)

| Feature | Definition |
|---|---|
| `ask`, `bid` | `side_ask`, `side_bid` at re-fetch (missing bid → 0) |
| `mid` | (ask + bid)/2 |
| `width` | ask − bid |
| `p_leg` | `mid`. Never the ask, a fitted haircut, a steam offset or a model blend |
| `width_tax` | ln(ask/mid) |
| `player_key` | ticker segment 3 (`split("-")[2]`) for `prot_prop` / `player_prop`; null otherwise |
| `game_key` | pool `game_key` |
| `ask_only_admit` | ask ≥ F and mid < F |

### 3.2 Vetoes (BLOCK)

| Code | Condition | Source |
|---|---|---|
| `B_INGAME` | phase ≠ pregame, or now ≥ start_utc | CLA-652/694/715 (in-play −5.1 pp) |
| `B_NONCORE_OR_NCAAB` | sport ∉ {NBA, NFL, NHL, MLB, NCAAF} | standing order |
| `B_WIDE_GT8C` | width > 0.08 | placer cap |
| `B_ASK_GT99` | ask > 0.99 | placer max |
| `B_ASK_BELOW_FLOOR` | ask < F | placer |
| `B_PROT_YES_LT96_OR_GT4C` | `prot_prop` YES and (ask < 0.96 or width > 0.04) | CLA-276/296/715, §2.6. **Not in the placer today** |
| `B_PLAYER_NO_CEILING` | player prop, side NO | standing order |
| `B_YES_PROP_NOT_PROT` | player prop YES that is not *PROT | standing order |

### 3.3 Holds and flags

- **HOLD_REQUOTE:**
  - `H_NHL_GOALIES_UNCONFIRMED`: any NHL leg until both starters are confirmed (about 2:30 PM PT).
  - `H_INJURY_LISTED`: injury label ≠ "Not listed", or changed since the pool build.
- **DEMOTE (new):** `F_ASK_ONLY_ADMIT`. The leg stays eligible but sorts after every non-demoted leg. Under the CLA-694 HOLD it is never blocked.
- **Flags (no verdict change):** `F_WIDE_5_8C`.

### 3.4 Ranking (replaces ask ordering in `build_ladder`, `build_wave` and `prewarm_pool.build_rungs`)

```
step 1 (all products): per player keep only the safest eligible rung (highest mid);
        a capped player is skipped, never tightened
Dabble 16:     order key = (verdict != ELIGIBLE, -mid, width, ticker)
Kalshi rungs:  order key = (verdict != ELIGIBLE, tau, -mid, ticker),
               tau = ln(mid)/ln(ask)     # CLA-721/723 spread-tax ordering; ~1 + (width/2)/(1-ask)
payout-first under a late-slate cap: only legs with mid >= F are candidates; same tau order;
               DEMOTE legs only after every non-demoted leg
```

The order is never by raw ask. Raw ask is what the placer (`build_ladder`, `build_wave`) and `prewarm_pool.build_rungs` use today.

### 3.5 Caps and independence requirements (per ticket)

| Cap | Value | Basis |
|---|---|---|
| Player props per player | **1** (any market, any rung) | T5b z −3.07; T2 ρ 0.16 same-player YES |
| When the player's leg is capped | Skip to the next player's safest eligible rung. **Never** a tighter rung on the same player | standing order; T5b |
| Legs per game, NHL | **2** | T2 ρ 0.041; CLA-104 teammates 0.15 |
| Legs per game, NBA/NFL/NCAAF/MLB | 2 by default (exposure); 3 allowed, since accuracy is unaffected | T2 ρ 0.001; T4 caps null |
| Boosters per game | 1 total or team-total NO; 1 spread NO per team | existing `dedupe_conflicts` |
| Uses of a leg per wave | ≤ 2 (`SHARED_LEG_CAP`) | exposure; T5 reuse null |
| Tail-total NO boosters | line ≥ `TAIL_TOTAL_MIN_LINE` (NHL 9.5, NBA 255.5, NFL 58.5); goalies/xG/referees checked | existing placer + standing order |

### 3.6 Kalshi ladder (100x / 250x / 500x / 1000x)

```
eligible = legs with verdict ELIGIBLE (+ DEMOTE only if Blaine asks to fill)
ceiling  = 1 / prod(ask over eligible)
for rung, target in [(100, 220), (250, 650), (500, 1600), (1000, None)]:
    if target and ceiling < target:  emit RUNG_INFEASIBLE(rung, ceiling); skip
    legs = take from eligible in §3.4 order, applying §3.5 caps, until
           1/prod(ask) >= target (top rung: all eligible)
    report: n_legs, posted = 1/prod(ask), fair_mid = 1/prod(mid),
            efficiency = prod(mid)/prod(ask), width_tax = sum ln(ask/mid),
            p_win_mid = prod(mid)
never: relax B_PROT_YES_LT96_OR_GT4C, lower F, or swap in a tighter same-player rung to fill a rung
```

### 3.7 Dabble 16 (Blaine places these himself)

```
candidates = ELIGIBLE legs (Kalshi-matched mid where available; YES player legs = *PROT-equivalent floors)
exclude NCAAB unless Blaine changes the exclusion
take exactly 16 in §3.4 order with: 1 per player, <= 2 per game (NHL hard; others default)
NHL legs only after goalie/injury confirmation (~2:30 PM PT)
report p_all16 = prod(mid), expected misses = 16 - sum(mid), P(<=1 miss) from the Poisson-binomial
if fewer than 16 legs survive: report the shortfall. Never pad with DEMOTE or blocked legs without Blaine's OK
```

### 3.8 Pre-bet audit and post-mortem fields

- **Pre-bet:** write the shadow row (§5) for every leg at re-fetch, plus a ticket row with `posted`, `fair_mid`, `efficiency`, `width_tax`, `p_win_mid`, `n_demote`, `n_stacked_players` (should be 0) and `rung_feasible`. This is in addition to the immutable snapshot the runbook already requires.
- **Post-mortem** (forward tracker, after settlement): per leg `y − mid`; per ticket realized hits against `Σ mid`. Every miss gets attributed to one of: blocked-rule leg (should not exist), DEMOTE leg, stacked player, NHL same-game pair, or clean leg. This replaces ask-based "excess miss" accounting, which overstates misses on wide legs.

---

## 4. Worked examples (Dec 28 08:26 pool, quotes only, F = 0.90)

1. **Protected star floor that passes.** `KXNBAASTPROT-26DEC28MINDEN-DENNJOKIC15-4` YES, ask 0.99, bid 0.95.
   - Width 4¢ is at the *PROT limit, so the leg is ELIGIBLE.
   - `p_leg` = 0.970 and the width tax is ln(0.99/0.97) = 0.020.
   - This Jokic assists leg is his only allowed leg on the ticket. If a Jokic rebounds *PROT leg also passed, it would be skipped, and the next player's safest *PROT rung would be taken instead.
2. **Protected floor that is blocked.** A *PROT YES at 0.94 / 0.92 (typical of the 30 legs in `rung_100X.json`, mean ask 0.939) is blocked by `B_PROT_YES_LT96_OR_GT4C`. The placer would accept it today at `--min-price 0.80`.
3. **Ask-only admit.** `KXNCAAFTEAMTOTAL-26DEC29OKSTCLEM-CLEM42` NO, ask 0.92, bid 0.87.
   - The ask clears 0.90, but the mid is 0.895, so the verdict is DEMOTE with `F_ASK_ONLY_ADMIT`.
   - Under today's payout-first ordering this is the kind of leg that gets picked **first**, because of its low ask. Under v3 it sorts last.
4. **NHL booster on hold.** `KXNHLSPREAD-26DEC28LAVAN-VAN3` NO, 0.90 / 0.89, mid 0.895. Verdict HOLD_REQUOTE (goalies) plus `F_ASK_ONLY_ADMIT`. After confirmation, if the re-quote mid is ≥ 0.90 it becomes ELIGIBLE; otherwise DEMOTE. At most 2 legs from LA–VAN.
5. **Capped 16-leg reference build** (`worked_16_dec28_0826.json`). Top 16 ELIGIBLE by mid, 1 per player and ≤ 2 per game, covering 9 games:
   - Legs: ARIZ team-total YES 0.99/0.98; CLE+17 NO and BOS+36 NO; GSW+17 NO; NYG team-total YES and NYG+15 NO; DEN+32 NO and MIN+21 NO; SCAR team-total YES; NOP+22 NO and TOR+29 NO; DUKE+15 NO; M. Bridges REB *PROT YES 0.98/0.95; ORE team-total YES; VT+21 NO and VT 38 team-total NO.
   - **Π ask 0.673, Π mid 0.592**, so the ask claims 8 pp more than the mid supports (efficiency 0.879).
   - Expected misses at the mid: 16 − 15.49 = 0.52.
   - As a Kalshi ticket this is only 1.49x posted, which shows why 90%+ legs alone cannot make 100x.
6. **Rung feasibility, in dollars.** At F 0.90 on the Dec 28 08:26 pool, every non-blocked leg together posts 34x, under the 220x target, so the 100x rung is `RUNG_INFEASIBLE`.
   - Suppose Blaine still asked for a $5 ticket on all 66 legs. At the CLA-282 median fill of 0.60 × posted, it pays about $103 if it wins.
   - P(win) at the mid is 1.07% (the ask claims 2.91%). Expected return is about **$1.10 on $5**.
   - The same ticket built at today's prebuilt `rung_100X.json` would claim 0.43% and deliver 0.09% at the mid.

---

## 5. Shadow output schema (`cla729.leg_select.v3`)

One JSONL row per leg per re-fetch:

```
schema, pool_generated_pt, quote_src ("pool"|"refetch"), quote_ts,
ticker, side, kind, sport, game_key, player_key, phase, start_utc,
ask, bid, mid, width, floor, p_leg (= mid), floor_basis ("mid"), width_tax,
block[], hold[], flag[], verdict (BLOCK|HOLD_REQUOTE|DEMOTE|ELIGIBLE),
v2_verdict (CLA-694), placer_would_admit (bool), placed (bool), ticket_label, rung, stake_usd,
cap_skipped ("player"|"game"|null)
```

One row per built ticket:

```
schema "cla729.ticket.v3", ticket_label, rung, target_posted, rung_feasible,
n_legs, n_games, max_legs_per_game, n_stacked_players, n_demote,
posted, fair_mid, efficiency, width_tax, p_win_mid, stake_usd
```

The forward tracker adds `y` after settlement; research does not. Files produced here: `shadow_v3_pool_20261227T0805.jsonl` (588 rows) and `shadow_v3_pool_20261228T0826.jsonl` (237 rows). Pool-only fields (quote_src, placed, ticket_label…) are omitted in these two files.

---

## 6. Promotion criteria and forward test

Unchanged from CLA-694: the mid floor as a **BLOCK** stays HOLD, with CLA-694 §7.3 as its primary endpoint and kill rule. New items:

| Rule | Forward endpoint | Promote when | Kill when |
|---|---|---|---|
| R1 `p_leg = mid`; ticket probability Π mid | Calibration of `p_win_mid` and of `Σ mid` vs realized hits per ticket | Already supported. Promotion is Blaine's reporting decision | — |
| R2 mid/τ ordering + DEMOTE | DEMOTE legs that end up on built tickets: hit − F (same as the CLA-694 primary endpoint) plus the count of DEMOTE legs picked by payout-first | Count only: an ordering change with no block. Blaine's sign-off | — |
| R3 one player prop per player | Placed unique legs: stacked − solo, hit − **mid**, game-clustered, one-sided | t ≤ −3.0 forward, with ≥ 300 stacked unique legs over ≥ 40 games and ≥ 10 slates, the same sign in both halves, and solo legs at or above their mid (t ≥ 0) | t > −1.0 after 600 stacked legs |
| R4 NHL ≤ 2 per game | Same-game NHL residual ρ (forward) | Keep while ρ > 0 | ρ ≤ 0 after 3,000 pairs |
| R5 `RUNG_INFEASIBLE`, R6 *PROT 96/4 in placer | Plumbing; no outcome test needed | Blaine's sign-off | — |

**Holdout:** every third forward slate date is scored only at the end, as in CLA-694. **Volume for R3:** stacked placed legs arrived at about 80 per placing day in December (2,373 over 29 dates). If the forward effect equals the historical −3.3 pp at z −3.07 on 2,373 legs, a forward t of −3 needs a similar count, roughly a month of placing. Under the current research-only hold, placing volume is zero, so R3 can only be tested on shadow-built tickets graded by the forward tracker.

### Multiple-testing ledger (`multiple_testing_ledger.jsonl`)

This brief adds **17** tested versions:
- T1: 2 (rung rank at two floors);
- T2: 1 (the pair-class family);
- T3b: 7 floors;
- T4: 5 selection rules;
- T5b: 1;
- T5 reuse: 1.

T3 and T6 are descriptive. The Holm threshold for the smallest p is 0.05/17 = 0.0029. T5b (one-sided p ≈ 0.0011) and T2's same-player cells pass inside this brief. T5b's primary cell was picked after seeing the descriptive table, so it is **exploratory**. Under the runbook's bar, only a forward t ≥ 3 counts.

---

## 7. Limitations

- **Proxies.**
  - The tracker has no *PROT markets and no NBA/NHL game-total tails, so protected-floor and booster conclusions lean on proxies.
  - The *PROT ask-band table has three dates.
  - NFL, NCAAF and MLB are absent from every graded panel.
- **T4 slips** are built from tracker legs, mostly NO props, which are banned on Kalshi tickets. They are not real Dabble legs. The YES-only rule E has only 27–157 slips. Capped rules fill fewer dates, so rule-to-rule comparisons are descriptive.
- **The stacked-player effect (T5b)** may be partly a player-selection effect: the builder stacks particular players (stars with many high-priced markets). It may not be an effect of stacking as such. The rule removes the exposure either way, but the mechanism is unproven.
- **Pool feasibility** was checked on two morning snapshots. CLA-694 saw 12–43 passing *PROT legs per snapshot during Dec 27 daytime, so midday ceilings will be higher. The `RUNG_INFEASIBLE` rule is meant to handle exactly that variation.
- **Code references** were read about 09:00 PT on Dec 28: `fast_parlay_placer.py` lines 57–80, 342–382, 406–433, 474–494 and 543–578; `prewarm_pool.py` lines 1041–1068. Other agents edit these files, so re-check before acting.
- **The Python port is unexecuted.** The jq gate it mirrors passed 12/12 fixtures and ran on both snapshots.
