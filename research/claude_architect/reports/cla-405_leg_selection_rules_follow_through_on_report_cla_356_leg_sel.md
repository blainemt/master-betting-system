# CLA-405: Leg-selection rules, follow-through on CLA-356 ("what can go into a Kalshi combo right now")

Claude, Chief Quant and Pre-Live Auditor. Written December 27, 2026, 9:19 to about 9:50 PM PT.
Status: **research and spec only.** Nothing here changes live tickets, the placer, the gate or any model. The research-only hold in `CLAUDE.md` (Dec 27, 12:36 PM PT) applies. Every rule tagged NEW needs Blaine's yes before it touches a live ticket. Results for games on or after December 27, 2026 were not opened.

## Executive summary

1. **CLA-356 reproduces exactly.** Python re-ran its core numbers from the same extracts: leg calibration, the κ table, and R2/R3 reach and R. The mid is still the leg probability, and ranking by κ under the caps still roughly doubles ticket win probability compared with ranking by p.
2. **The capacity gate (L1) is defined wrongly in both of CLA-356's versions.** The prototype has no game cap, so it would pass 12–15 of 19 slates at every rung. The text keeps only the 3 *safest* players per game (median 6x, max 33x), which contradicts CLA-356's own R3 reaching 1,000x. The corrected bound passes 7, 5, 3 and 1 slates at 100x, 250x, 500x and 1,000x.
3. **The `*PROT` YES shortfall below 96c is mostly a price-timing effect, not a market regime.** Placed `*PROT` YES legs at 85–96c (Dec 20–26) ran −4.3 pp against their placed ask (n = 376, t −2.0), but only −2.0 pp (t −1.0) against the standard twin's mid 30 minutes before tip. Unselected YES floors on the same slates were calibrated (−0.45 pp, n = 671). CLA-394's regime gate G1 never switches ON on the unselected pool. **Keep the 96c floor.** Also price anchors at min(protected mid, standard-twin mid) on a late re-quote.
4. **NHL teammates are not independent.** Their NO+NO legs miss together about 3× as often as independence predicts (55 double misses against 21.0 expected). CLA-356 pooled NHL with the NBA (NBA teammates: 0.92×) and missed this. Positive co-miss *raises* P(all hit), so this is an exposure rule (teammates count as one unit in wave caps), not a ticket-accuracy veto.
5. **Two CLA-356 leads are retired.** First, F4 ("NBA NO ceilings at 96c+ under-hit"): on tight books the gap is −0.67 pp (n = 477, t −0.8), and 7 wide or empty-book legs, which Q1/Q2 already veto, made up most of the original gap. Second, the κ ≥ 0.75 floor is an efficiency rule only; calibration is flat across κ and width.
6. **The booster lead holds for game and team totals NO, and it is NBA.** Totals NO at 85–96c on placed legs: +5.2 pp against the ask (n = 108, t 1.8; leave-one-date-out +4.1 to +6.9). NBA alone: +6.8 pp (n = 70, t 2.1). NHL: +0.6 pp (n = 32). Spread NO at 85–90c: −4.0 pp. So C4's 0.90 floor stands.
7. **Dabble D1 is calibrated, but its 16/16 count depends on tie order.** Legs hit 95.8% against a 96.3% mean p (n = 240, 15 slips). CLA-356's "7 of 12 clean" becomes 6 of 12 when equal-p ties are broken differently. Re-ranking by walk-forward shrunken p is worse (−3.1 pp, 5 clean). The spec now fixes an explicit tie order.
8. **The live Dec 28 pool (prewarm snapshot 9:20 PM PT) cannot build any rung.** It has 50 legs, all game lines plus six `*PROT` YES legs below 96c. 15 pass the v2 gates, and capacity is 1.57x. The correct output is "no ticket; rungs not built: 100/250/500/1000 (L1)", not a relaxed cap.

Promoted: **0.** The v2 spec, prototype and shadow schema are in Sections 5–9.

---

## 1. What CLA-356 claimed, and what this follow-through found

| CLA-356 claim (section) | Check here | Status |
|---|---|---|
| Tight-book mid is calibrated on NBA/NHL props 85–96c (§3.1) | FT0: identical numbers (NO ceilings, test fold: 91.58% vs 90.86%, n = 1,651) | **Reproduced** |
| κ falls with p at a ~1c half-spread (§3.4) | FT0: identical table (κ 0.926 at 85–90 → 0.672 at 96–98) | **Reproduced** |
| R2 (κ over all rungs) reaches 100x on 11/19 slates, R 0.80; R3 on 6/19, R 0.73 (§3.5) | FT4: 11 / 0.804 and 6 / 0.725 | **Reproduced** |
| "Capacity median 6x, max 33x at ≤3/game" and gate L1 "build only if capacity ≥ M" (§0.6, §3.5, §4.5) | FT4: the jq `CAP_safest_g3` takes the 3 *highest-p* players per game. R3, under the same caps, reached 1,000x on one slate, so this number is not capacity. The prototype's `cap_mult` has no game cap at all (§8, line 447 of the report) | **Corrected** (Section 4, D1) |
| `*PROT` YES < 96c fails; ≥96c holds (§3.2, C1) | FT6: placed legs agree (90–96c: −6.6 pp; 96c+: 92/92). FT7: about half of the gap is the price paid at placement compared with the late mid, the rest is not significant, and the unselected pool shows no shortfall | **Rule kept; mechanism reframed** |
| Teammates independent (0.84–1.04×) (§3.3) | FT3: true for the NBA (0.92–1.03×). **NHL teammates NO+NO: 2.96×** | **Corrected for NHL** |
| P(≤1 miss) "is the relevant quantity when Protected Picks allows one miss (the 1MISS collection)" (§2.2) | Repo notes describe Protected Picks as void protection for scratched players (`cla-114…md:358`), and no placed ticket contains `1MISS` (`cla-176…md:72`) | **Corrected**: P(≤1 miss) is display-only |
| Lead F4: NBA NO ceilings at 96c+ under-hit by 1.9 pp (§3.1, §7) | FT2 split: tight 96.02% vs 96.69% (n = 477, SE 0.86). The 7 wide/empty-book legs hit 1 of 7 | **Retired** |
| C2 requires κ ≥ 0.75 | FT1: κ < 0.75 legs at 85–96c are calibrated (−0.76 pp, SE 1.54, n = 317) | **Kept as an efficiency rule, not an accuracy veto** |
| Lead: tail-total NO at 90–96c, 49/50 (§3.2) | FT6: totals NO (game + team) at 85–96c: +5.2 pp, n = 108; NBA +6.8 pp; NHL +0.6 pp; spread NO negative | **Lead stands, narrowed to NBA totals** |
| Dabble D1: 7 of 12 clean vs 6.86 expected (§3.6) | FT5: 6 of 12 with an explicit tie order (15 slips with the 3-per-game fallback: 6 vs 8.35, z ≈ −1.2) | **Calibrated; clean count fragile** |
| Ladder replay = spec L2 | The jq replay never puts anchors first. The L2 text and the prototype do (§4.5, §8). The +1.8c `*PROT` sensitivity is therefore inert in the replay | **Defect noted**; anchor cost computed (Section 6, Ex. 3) |

---

## 2. Data, definitions and method

**Inputs** (read-only extracts; no database, no `data/` scan):
- `research/claude_architect/reports/CLA-356_scripts/asof_slim.jsonl`: 18,607 NBA/NHL player-prop legs priced 30 minutes before the slate's first tip. 16,945 are graded on 19 slates (Dec 3–26). The 1,662 Dec 27 rows were filtered out, never read.
- `research/claude_architect/reports/CLA-305_scripts/ticket_legs_rung.jsonl`: 18,202 placed ticket-legs (Sep 23 to Dec 26), deduplicated by (market, side).
- `data/prewarm_pool/latest_pool.json` and `placer_compat_pool.json`: copied at 9:20 PM PT to `CLA-405_scripts/pool_snapshot_*_2114.json` (the file is rewritten every few minutes, per CLA-397). These hold quotes for Dec 27–28 games only. No outcomes exist in them, and none were looked up.

**Tooling.** Python ran in this session (`python3 -I`). All numbers come from `CLA-405_scripts/ft_analysis.py` (FT0–FT6), `ft7_prot_selection.py` (FT7) and `cla405_rules.py` (prototype and the Dec 28 example). Outputs are the `ft*.jsonl` files beside them.

**Definitions.** These are unchanged from CLA-356 §2.2 unless stated:
- `p_leg`: the own-book mid on tight quotes (bid ≥ 0.30, width ≤ 5c).
- κ = ln(ask)/ln(p_leg).
- R = Π(p/ask); P_win = R/M.
- λ = Σ(1 − p).
- Co-miss ratio = observed double misses ÷ Σ(1−p_i)(1−p_j). The adjusted ratio divides by each class's realized/predicted miss factor.

**Walk-forward.**
- Dev fold: Dec 3–19. Test fold: Dec 20–26.
- Gate G1 uses only slates strictly before the build date.
- Shrinkage ranks (Dabble D5) use only legs graded before the slate.
- SEs are clustered by game: SE = √Σ_g(Σ_i (y−p))² / n.
- Brier scores are in the `ft*.jsonl` cells.
- The holdout from Dec 27 onward stays sealed.

---

## 3. Results

### 3.1 FT0: reproduction (tight books, p ≥ 0.85)

| Cell | n | Games | Hit | Mean p | Gap (pp) | SE | Brier |
|---|---|---|---|---|---|---|---|
| NO ceiling, dev | 3,932 | 167 | 91.38 | 90.56 | +0.82 | 0.48 | .0782 |
| NO ceiling, test | 1,651 | 56 | 91.58 | 90.86 | +0.72 | 0.74 | .0759 |
| Std YES floor, dev | 1,284 | 76 | 90.65 | 89.56 | +1.09 | 0.88 | .0846 |
| Std YES floor, test | 701 | 41 | 89.73 | 90.01 | −0.28 | 1.39 | .0915 |

κ by band, half-spread in cents: 80–85: 0.946 (0.86c); 85–90: 0.926 (0.88c); 90–93: 0.889 (0.92c); 93–96: 0.823 (0.99c); 96–98: 0.672 (1.09c); 98+: 0.508 (0.97c). All match CLA-356 §3.4.

### 3.2 FT1: does κ or width predict misses? (tight, 85–96c, all 19 slates)

| NO ceilings | n | Gap vs mid (pp) | SE |
|---|---|---|---|
| width 1c | 2,366 | +1.08 | 0.58 |
| width 2c | 1,584 | +0.41 | 0.80 |
| width 3c | 701 | +0.49 | 1.04 |
| width 4c | 333 | +2.23 | 1.84 |
| width 5c | 107 | +3.61 | 1.94 |
| κ < 0.75 | 317 | −0.76 | 1.54 |
| κ 0.75–0.85 | 756 | +1.81 | 0.99 |
| κ 0.85–0.92 | 1,621 | +0.57 | 0.74 |
| κ ≥ 0.92 | 2,397 | +1.09 | 0.62 |

Standard YES floors show the same flat pattern; every cell is within 1.5 SE of zero.

**Reading.** Within tight books, neither width nor κ predicts hit rate. So the κ floor in C2 and the κ ranking are *multiplier-efficiency* rules: they raise ticket P_win through R. They do not pick more accurate legs. The width ≤ 5c boundary (Q2) stays where CLA-356 put it, because the >5c and empty-book cells fail (CLA-356 §3.1).

### 3.3 FT2: is there a YES-floor regime in the unselected pool?

Gate G1 is CLA-394's rule. It is ON when the trailing 3 slates of 85–96c YES floors show hit − p ≤ −2.5 pp with n ≥ 60. Here it is re-read on as-of, mid-anchored legs.

| Class | Gate ON legs | Gate OFF legs | Slates ON |
|---|---|---|---|
| Std YES floors | none | 1,838: 89.77% vs 89.50% (+0.27 pp, SE 0.79) | **0 of 17 eligible** |
| NO ceilings (control) | 314 (Dec 6 only): +1.21 pp | 4,527: +0.94 pp | 1 |

The trailing gap of std YES floors stayed between −0.8 and +7.0 pp on every slate. The test-fold daily gaps were −1.7 (Dec 21), +6.5 (Dec 22), −0.5 (Dec 23), +1.8 (Dec 25) and −3.2 (Dec 26). No run of three slates came close to −2.5 pp.

Top band, tight only:
- Std YES at 96c+: dev 96.77% vs 96.63% (n = 31); test 30 of 30 vs 96.5%.
- NO ceilings at 96c+: dev −0.40 pp (n = 322); test −0.81 pp (n = 170).

NBA NO ceilings at 96c+, split by quote state (all 19 slates):

| Quote state | n | Hit | Mean p |
|---|---|---|---|
| tight | 477 | 96.02 | 96.69 (SE 0.86) |
| wide | 3 | 33.3 | 96.0 |
| empty book | 4 | 0.0 | 96.0 |
| all (CLA-356's cell) | 484 | 94.83 | 96.68 |

**Reading.** In the unselected market, YES floors had no regime break in December. CLA-394's "YES-floor regime" (placed standard and protected YES both short on Dec 16–26) is therefore a property of *the legs we placed*: when they were priced, or how they were chosen. It is not a property of the market's mids. Lead F4 is retired, because the 7 non-tight legs explain nearly all of it.

### 3.4 FT3: dependence inside a game, by sport (tight, p ≥ 0.85)

| Sport | Relation | Class pair | Pairs | Double misses obs / exp | Raw | Adjusted |
|---|---|---|---|---|---|---|
| NBA | same ladder | NO+NO | 371 | 8 / 1.8 | 4.34 | 5.25 |
| NBA | same player | NO+NO | 5,382 | 77 / 44.6 | 1.72 | 2.09 |
| NBA | same player | YES+YES | 1,291 | 34 / 13.4 | 2.54 | 2.87 |
| NBA | same player | YES+NO | 6,022 | 22 / 59.2 | 0.37 | 0.43 |
| NBA | teammates | NO+NO | 39,399 | 250 / 329.5 | 0.76 | 0.92 |
| NBA | teammates | YES+YES | 6,716 | 65 / 71.7 | 0.91 | 1.02 |
| NBA | opponents | NO+NO | 44,356 | 263 / 372.9 | 0.71 | 0.85 |
| **NHL** | **teammates** | **NO+NO** | **2,093** | **55 / 21.0** | **2.62** | **2.96** |
| NHL | opponents | NO+NO | 2,883 | 19 / 29.2 | 0.65 | 0.73 |

This agrees with CLA-385 (NHL NO points, same team: 2.3×).

What the NHL number means for a parlay. Take two NHL teammate NO legs at p = 0.90 each:
- Independent: P(both hit) = 0.810.
- At a 2.96× co-miss ratio: 1 − 0.2 + 2.96 × 0.01 = 0.830, which is **+2.4% relative**.
- Opponents at 0.73×: 0.807.

So for one all-or-nothing ticket, teammate stacks are *slightly better* than independence predicts. They are not an accuracy veto.

The cost shows up elsewhere:
- Correlated legs make the miss count over-dispersed across a wave: when one ticket loses that leg, the others lose together.
- The RFQ maker may price the correlation inside its 92–96% same-game credit (not measurable here; research workers may not send RFQs).

Hence rule I9 (Section 5.4): NHL teammates form one exposure unit for wave caps.

### 3.5 FT4: capacity gate and ladder variants (19 graded slates)

**Capacity, three ways.** Number of slates where each bound reaches ≥ 1.08 × M:

| Bound | 100x | 250x | 500x | 1,000x |
|---|---|---|---|---|
| Prototype `cap_mult` (no game cap) | 15 | 14 | 12 | 12 |
| **v2 bound** (safest rung per player, then the top 3 multiplier contributions per game) | **7** | **5** | **3** | **1** |
| CLA-356 jq `CAP_safest_g3` (3 highest-p per game): median 6x, max 33x | 0 | 0 | 0 | 0 |
| Realized reach, R3 | 6 | 3 | 2 | 1 |
| Realized reach, R2 | 11 | 6 | 4 | 4 |

Example: on Dec 26 the v2 bound is 726x, the no-cap bound is 10.5 million x, and the jq "capacity" is under 33x.

The v2 bound is a necessary condition for R3. It is not a necessary condition for R2, because R2 can use a less safe rung with a larger multiplier. Use it as the L1 gate for the default policy.

**Ladder variants** (mean R over reached slates; leg calibration of the chosen legs against p, clustered SE):

| Variant | M | Slates reached | Mean R | Σ P_win | λ / misses | Chosen legs: n, gap (SE) |
|---|---|---|---|---|---|---|
| R3 (CLA-356 default) | 100 | 6 | 0.725 | 0.041 | 28.2 / 24 | 250, +1.69 (1.84) |
| R3 | 250 | 3 | 0.582 | 0.007 | 17.3 / 9 | 155, +5.38 (1.88) |
| R3 | 500 | 2 | 0.530 | 0.002 | 13.1 / 4 | 118, +7.68 (1.93) |
| R3 | 1,000 | 1 | 0.608 | 0.0006 | 7.0 / 3 | 67, +6.01 (2.59) |
| R2 (efficiency) | 100 | 11 | 0.804 | 0.084 | 50.0 / 44 | 375, +1.60 (1.70) |
| R2 | 250 | 6 | 0.740 | 0.016 | 33.0 / 29 | 246, +1.63 (1.98) |
| R2 | 1,000 | 4 | 0.618 | 0.002 | 28.0 / 19 | 213, +4.20 (1.94) |
| R3 + κ ≥ 0.75 | 100 | 6 | 0.735 | 0.041 | 28.1 / 22 | 247, +2.48 (1.83) |
| R3 + NHL ≤1 per team | 100 | 4 | 0.687 | 0.026 | 19.0 / 10 | 175, +5.15 (1.88) |
| R3 + NHL ≤1 per team | 1,000 | 0 | — | — | — | — |
| R3 + posted ≤ 1.25 × M | any | same as R3 | | | | |
| R3 / R2 + `*PROT` ask +1.8c | any | same as base | | | | |

**Reading.**
1. Chosen legs hit at or above their mid under every policy (no negative gap). The large positive gaps at 250x+ come from 1–3 slates (Dec 10 and Dec 26) and are not evidence of an edge.
2. R2's chosen legs are calibrated (+1.6 pp, n = 375). That half of CLA-356's F2 promotion condition is already met before the holdout. The other half is Blaine's yes.
3. An NHL team cap costs reach (100x: 6 → 4 slates; 1,000x: 1 → 0) and, by FT3, slightly *lowers* single-ticket P_win. Do not make it a ticket rule.
4. The T1 posted-overshoot check (CLA-394) never binds in these replays: each leg's step is at most about 1.18×, so the last leg cannot overshoot 1.25 × M. It matters only for prebuilt rungs and very high-p boosters.
5. The `*PROT` +1.8c sensitivity is inert because κ-ranking never reaches 96c+ anchors (κ ≈ 0.67) before the target. The jq replay does not implement "anchors first" (spec L2a); see Section 6, Ex. 3, for its exact cost.

### 3.6 FT5: Dabble 16 (tight, p ≥ 0.90, lint not BLOCK, one leg per player, ≤2 per game, fallback 3)

| Variant | Slips | 16/16 obs / exp | ≥15/16 obs / exp | Legs: hit vs p (n, SE) |
|---|---|---|---|---|
| D1: rank by p | 15 | 6 / 8.35 | 14 / 13.21 | 95.83 vs 96.31 (240, 1.25) |
| D1b: D1 + one NHL leg per team | 12 | 6 / 6.81 | 10 / 10.64 | 95.83 vs 96.44 (192, 1.42) |
| D5: rank by walk-forward band-shrunk p | 15 | 5 / 8.02 | 11 / 12.99 | 92.92 vs 96.05 (240, 1.69) |
| D4 (p capped at 0.965) and D6 (NO ceilings only) | — | identical selections to D1 | | |

D4 and D6 picked the same legs as D1. D4 is a monotone transform of p, and D1 never picked a std-YES twin on these slates. Both are counted in the ledger as tested; neither is evidence of anything.

Per slip under D1:
- Cap 2 filled 12 slates; cap 3 filled 3 more (Dec 4, 7, 13).
- Cleans on the 12 cap-2 slates: Dec 3, 5, 10, 17, 18, 23, which is **6**.
- CLA-356 reported 7. Its replay had Dec 21 clean and Dec 23 one miss; this replay has the reverse. Both slates have P(16/16) = 0.65 and many legs tied at the same mid. That swap is pure tie order.

**Reading.**
- Rank by raw mid. Shrinkage re-ranking hurts: it promotes 90–93c legs whose historical residual was positive, and the legs then hit 3 pp under their mid.
- The 16/16 count from 12–15 slips cannot separate policies. Expected-versus-observed clean slips (6 vs 8.35, z ≈ −1.2) is within noise.
- Thin slates load up on NHL legs: 10–12 of 16 on Dec 3, 4, 5, 8 and 17. Under FT3 these are positively dependent, which widens the spread of outcomes but does not lower P(16/16).

### 3.7 FT6: placed legs by class (ask-anchored; deduplicated; Sep 23 to Dec 26)

| Class / band | n | Games | Hit vs ask | Gap (SE) |
|---|---|---|---|---|
| `*PROT` YES 85–90c (test) | 208 | 38 | 83.2 vs 87.1 | −3.95 (2.65) |
| `*PROT` YES 90–96c (test) | 281 | 42 | 85.8 vs 92.3 | −6.56 (2.64) |
| `*PROT` YES 96c+ (test) | 92 | 31 | 100 vs 97.4 | +2.56 (0.58) |
| Std YES prop 96c+ (all, now banned) | 80 | 41 | 92.5 vs 97.0 | −4.46 (3.32) |
| NO ceiling 85–90c (all) | 1,066 | 232 | 88.0 vs 87.2 | +0.77 (0.93) |
| NO ceiling 90–96c (all) | 1,393 | 227 | 93.0 vs 92.3 | +0.64 (0.77) |
| NO ceiling 96c+ (all) | 253 | 77 | 96.1 vs 97.1 | −1.08 (1.14) |
| **Game + team total NO, 85–96c** | **108** | **66** | **94.4 vs 89.3** | **+5.18 (2.88)** |
| — NBA | 70 | 34 | 95.7 vs 88.9 | +6.79 (3.30) |
| — NHL | 32 | 28 | 90.6 vs 90.0 | +0.64 (6.40) |
| — NFL | 5 | 3 | 5 of 5 | — |
| — leave-one-date-out (14 dates) | | | | +4.09 to +6.86 |
| Spread NO 85–90c | 67 | 43 | 83.6 vs 87.5 | −3.95 (4.45) |
| Spread NO 90–96c | 42 | 35 | 90.5 vs 91.8 | −1.29 (4.63) |
| Team total YES 85–90c | 42 | 35 | 83.3 vs 87.4 | −4.07 (5.72) |
| Game total YES 85–90c | 52 | 43 | 96.2 vs 87.4 | +8.73 (3.88): 33/33 dev, then 17/19 test; noise |

At 96c+, P(92/92 | ask) = 0.974⁹² ≈ 9%, so the `*PROT` 96c+ row is not significant on its own.

### 3.8 FT7: placed YES floors joined to their unselected as-of twin

- 2,383 unique placed NBA YES-prop markets. 1,098 joined to an as-of standard quote of the same event, with zero outcome mismatches. Unjoined legs are mostly dates or markets the as-of replay did not price.
- "Drift" = as-of standard mid (30 minutes before first tip) − placed ask.

| Set | n | Hit | vs placed ask | vs as-of std mid | Mean drift | Unselected pool, same slates and band |
|---|---|---|---|---|---|---|
| `*PROT` YES 85–90c | 153 | 86.3 | −0.84 (2.55) | +1.28 (2.62) | −2.13c | +0.07 (n 354) |
| `*PROT` YES 90–96c | 223 | 85.7 | −6.71 (3.05) | −4.28 (2.89) | −2.42c | −1.03 (n 317) |
| `*PROT` YES 96c+ | 46 | 100 | +2.68 | +6.32 | −3.64c | 27/27 |
| **`*PROT` YES 85–96c, test** | **376** | **85.9** | **−4.32 (2.11), t −2.05** | **−2.02 (2.02), t −1.0** | ≈ −2.3c | **−0.45 (1.46), n 671** |
| Std YES 85–96c, dev | 351 | 88.6 | −1.21 (1.78) | −0.46 (1.78) | ≈ −0.8c | +1.29 (n 894) |
| Std YES 85–96c, test | 54 | 81.5 | −8.08 (5.80) | −5.06 (5.19) | ≈ −3.0c | −1.01 (n 621) |

**Reading.** The −4.3 pp shortfall of protected YES floors against their placed ask splits into:
- about **2.3 pp of price**: the placed protected ask sat about 2.3c above the late standard mid. That is roughly 1c of half-spread plus drift and any protection premium. CLA-375 found that quotes 12h+ before tip run 1.5 pp short.
- about **2.0 pp of residual selection**, which is not significant (t −1.0).

The market's own YES floors on those slates were calibrated. Two consequences:
- Judge anchors against the **late standard-twin mid**, not the protected ask.
- Re-quote anchors close to tip.

The 96c floor survives as a conservative hard veto: its legs went 46/46 even though their late standard mid averaged only 93.7%. Why the late twin mid is so much lower for 96c+ protected legs is **unverified**. Possible causes: the protection premium on scratch-prone players, a stale protected quote, or a mismatch in the standard twin.

---

## 4. Defects in the CLA-356 prototype and replay (desk check against its §8 code)

| ID | Where | Defect | Effect | Fix in `cla405_rules.py` |
|---|---|---|---|---|
| D1 | `build_ticket`, the `cap_mult` line | The capacity bound ignores the 3-per-game cap and the booster rule | L1 passes 12–15/19 slates at every rung, so it never blocks; the ticket then fails silently with `built: False` | `capacity()`: safest rung per player, top 3 contributions per game, or one booster alone |
| D2 | Report §0.6/§3.5 vs `CAP_safest_g3` | Text capacity = the 3 highest-p players per game | Would block slates R3 actually builds (Dec 3: "14x" vs R3 102x) | Same as D1 |
| D3 | `build_dabble16` | `veto == ["C2"]` admits lint-BLOCK and lint-WARN NO ceilings (the known gap) | Unsafe ceilings can enter Dabble | `gate(..., dabble=True)` lifts only the 96c and κ parts; lint PASS stays |
| D4 | `build_ticket` | No tie order; `max` keeps the first-seen equal-p rung | Non-reproducible picks (Dabble 16/16 swapped Dec 21/23) | Sort key (−κ, −p, half-spread, ticker); Dabble (−p, −bid, half-spread, ticker) |
| D5 | `gate` | No veto at 98c+ | Booster spreads at 98c (κ 0.80, adding 1.02×) pass | `K1_ask_ge_98_kalshi` (CLA-363's walk-forward veto) |
| D6 | `gate` | `*PROT` p from its own mid only | Anchors read up to 2–4c high against the late standard twin (FT7) | p = min(protected mid, `std_twin_mid`) when the twin is quoted |
| D7 | Spec §2.2 / L3 | P(≤1 miss) presented as the Protected Picks quantity | Overstates ticket value; Protected Picks voids scratched legs and is not a one-miss product | Field renamed `p_le1_display`; never used for selection |
| D8 | Replay vs spec L2 | The jq replay omits "anchors first" | Replay R and reach ignore the anchor cost | Prototype applies L2a; cost quantified (Section 6, Ex. 3) |
| D9 | `build_ticket` I5 | A core leg could still join a game after a booster from that game | Not reachable in the CLA-356 group order, but fragile | Explicit check both ways |
| D10 | `gate` | Boosters not split into total vs spread evidence | Spread NO 85–90c (−4 pp) and total NO (+5 pp) share a floor | Floor 0.90 kept for both; booster rank prefers totals NO (B-rank, Section 5.3) |

The prototype self-check (`_selfcheck()`) covers the booster floor, the wide veto, the `*PROT` 96c veto, the twin-mid anchor, the NCAAB scope veto, the YES-only NO veto and the capacity arithmetic. It passes.

---

## 5. Leg-selection rules v2 (Kalshi protected combos)

Tags:
- **STANDING**: an existing order.
- **CONFIRMED**: supported here and in earlier briefs; still needs Blaine's yes to change live code.
- **NEW**: needs Blaine's yes and a forward test.
- **LEAD**: shadow only.

Rules not listed are unchanged from CLA-356 §4.

### 5.1 Universe (hard)

| ID | Rule | Tag |
|---|---|---|
| U1 | Sport ∈ {NBA, NFL, NHL, NCAAF, MLB}. NCAAB is excluded from live tickets (research scope still includes it). Never soccer, tennis, UFC or any other sport. | STANDING |
| U2 | The event is in the current combo collection. Never the NO side of `KXNBAGAME`, `1H`, `1Q` or `RACE`. | STANDING |
| U3 | Every YES player prop is a `*PROT` market designated protected. No standard YES props. No NHL YES player props (no NHL `*PROT` series exists). | STANDING |
| U4 | Protected Picks is on for every ticket. | STANDING |
| U5 | Pregame only. The injury check is timestamped. NHL: both starting goalies confirmed. | STANDING |

### 5.2 Quote and probability

| ID | Rule | Evidence | Tag |
|---|---|---|---|
| Q1 | Veto when bid < 0.30. | CLA-356 §3.1 (29–48% hit) | CONFIRMED |
| Q2 | Veto when width > 5c. Widths of 1–5c are fine. | FT1: 4–5c legs hit +2 to +4 pp | CONFIRMED |
| Q3 | `p_leg` = tight own-book mid. **For `*PROT` YES: p = min(protected mid, standard-twin mid)** when the twin is quoted tight. Check Blaine's floor against `p_leg`, never the ask. | FT7 | CONFIRMED (mid) / NEW (twin min) |
| Q4 | `p_leg` ≥ max(0.85, Blaine's floor). | CLA-356 | CONFIRMED |
| Q5 | Re-quote at build time, at most 90 minutes before the leg's own start. Recompute every gate if any ask moved by 2c or more. | FT7 drift 2.1–3.6c; CLA-375 | NEW |
| K1 | Veto at ask ≥ 0.98 on Kalshi tickets. Each such leg adds ≤ 1.02× and can drive the best maker away (GB-145). | CLA-363 walk-forward | CONFIRMED |

### 5.3 Classes

| ID | Class | Admit when | Rank within class | Tag |
|---|---|---|---|---|
| C1 | `*PROT` YES anchor (protected star floor) | Protected ask ≥ 0.96, and p (Q3 min) ≥ 0.95. At most 2 per ticket. | By p | CONFIRMED (96c) / NEW (twin p ≥ 0.95) |
| C2 | Player NO ceiling (core) | Lint PASS; 0.85 ≤ p < 0.96; κ ≥ 0.75 (efficiency); cushion lints pass (no ceiling traps) | By κ, then p | CONFIRMED |
| C3 | Game or team total NO (booster) | p ≥ 0.90. The game has no other leg. NHL: goalies confirmed and backup flag logged. | **B-rank: NBA totals NO first** (lead +6.8 pp), then other sports' totals NO, then κ | CONFIRMED admit / LEAD edge |
| C4 | Spread NO (booster) | p ≥ 0.90. One per margin unit. The game has no other leg. Never two spreads of one game. | After C3 | CONFIRMED (85–90c −4 pp) |
| C5 | Total YES, team total YES, ML YES | p ≥ 0.90. One per game, alone in its game. | After C4 | NEW (thin samples) |

### 5.4 Independence and exposure

| ID | Rule | Evidence | Tag |
|---|---|---|---|
| I1 | Never two rungs of one ladder. | 5.25× co-miss | STANDING |
| I2 | One leg per player per ticket. | 2.1–2.9× same-side co-miss | CONFIRMED |
| I3 | At most 3 player legs per game. A booster game holds nothing else. | CLA-356; GB-145 credit 92–96% | CONFIRMED |
| I4 | One leg per margin unit (ML + spread). | CLA-305 | STANDING |
| I6 | **Switch player, never a tighter rung.** When a player's safer rung is at its exposure cap, take the next player's safest admitted rung. | CLA-306: 96.0% vs 87.7% | STANDING |
| I7 | Each (ticker, side) on at most 2 tickets per wave. Each exposure unit on at most ⌈T/3⌉ of T tickets. | CLA-305 | STANDING / NEW |
| **I9** | **Exposure unit:** NBA/NFL = player. **NHL = team for player NO legs** (teammates co-miss 2.96×). Game-line boosters = game. I7 and I8 count units, not tickets' players. | FT3 | NEW |
| I8 | Dollars at risk on any one exposure unit ≤ 50% of the wave's stake; on any one game ≤ 60%. | Policy choice | NEW |

Not adopted: a per-ticket NHL "one per team" cap (CLA-385). By FT3 it slightly *lowers* single-ticket P_win, and it cuts 100x reach from 6 to 4 slates (FT4). The exposure concern is covered by I9.

### 5.5 Ladder construction (100x, 250x, 500x, 1,000x)

| ID | Rule | Tag |
|---|---|---|
| L1 | **Capacity gate (v2 bound).** C = Π over games of max(top-3 values of 1/ask among each player's safest admitted rung; best single booster). Build rung M only if C ≥ 1.08 M. Otherwise report "rung M not built (L1, capacity C)". Never relax I1–I4 or I6 to reach it. | NEW (corrects CLA-356) |
| L2 | Fill order: (a) up to 2 C1 anchors (standing order: anchor with safe `*PROT` floors); (b) C2 core legs, safest rung per player, players by κ (R3); (c) boosters from untouched games by B-rank; (d) stop when posted ≥ M. Skip a leg whose step would take posted above 1.25 M if a smaller step still reaches M (T1). | NEW |
| L2' | Shadow R2 (κ over all rungs) beside R3. Its chosen legs are already calibrated (FT4: +1.6 pp, n = 375). Swap only on Blaine's yes. | LEAD |
| L3 | Ticket metrics on every build: posted_mult, P_win = Π p, R, λ, fair ticks (1/posted/0.0001, must be ≥ 5, so posted ≤ 2,000x), legs per game, exposure units, and `p_le1_display` (never a selection input). | NEW |
| L4 | Read every RFQ quote and take the best. Remove a 99c+ addition that drives the best maker out. | STANDING |

Typical outcomes from the 19-slate replay. Mean R per ticket, from the v2-equivalent R3:

| Rung | Slates buildable | Mean R | A $5 ticket at posted prices | Per-ticket P_win |
|---|---|---|---|---|
| 100x | 7 of 19 | 0.73 | $3.63 | ≈ 0.73% |
| 250x | 5 | 0.58 | $2.91 | ≈ 0.23% |
| 500x | 3 | 0.53 | $2.65 | ≈ 0.11% |
| 1,000x | 1 | 0.61 | $3.04 | ≈ 0.06% |

Every rung is expected to lose money at posted prices. No leg class here is +EV against the mid, except the unpromoted NBA totals-NO lead.

---

## 6. Worked examples

**Ex. 1: the live Dec 28 pool (prewarm snapshot generated 9:20:32 PM PT Dec 27; quotes only, no outcomes).** The pool has 50 legs: 20 spread NO, 10 team total NO, 13 team total YES, 1 total NO, 6 `*PROT` YES. By sport: NBA 13, NFL 10, NHL 21, NCAAF 6.

Vetoes:
- 11 wide quotes.
- 11 at ask ≥ 98c (e.g. NBA `TOR33` spread NO at .97/.98).
- All 6 `*PROT` YES legs fail C1 (asks .80–.92). For example, Gibbs REC 2+ at .85/.92 also fails Q2. The pool's own `model_p` for Nabers REC 3+ is 0.835.
- 15 boosters below 0.90.
- 12 below 0.85.

15 legs pass, all boosters. Examples:

| Leg | Bid / ask | p | κ |
|---|---|---|---|
| NFL NYG@DET total NO 71 | .92/.93 | .925 | 0.93 |
| NFL DET spread NO 28 | .93/.94 | .935 | 0.92 |
| NHL VGK team total NO 6 | .91/.93 | .92 | 0.87 |
| NBA BOS team total NO 135 | .93/.97 | .95 | 0.59 |

Applying "one booster per game" (NYG@DET keeps the total NO and drops the two spreads; ARMY@VT keeps one of three) leaves a capacity of **1.57x**. L1 blocks 100x, 250x, 500x and 1,000x. Dabble cannot fill 16 from 23 admitted game-line legs at one per game.

Correct output: "No Kalshi rung built for Dec 28 from this pool: no player NO ceilings or 96c+ `*PROT` floors were in it. Capacity 1.57x." The fix is upstream: the pool needs player NO ceilings and late `*PROT` quotes. It is not a relaxed cap.

**Ex. 2: switch player (I6).** On a 3-ticket wave, Booker NO 5+ 3PM (p .885) is on 1 ticket, and ⌈3/3⌉ = 1 is the unit cap. Do not add Booker NO 4+ (a tighter rung with lower p). Take the next player's safest admitted rung (CLA-356 Ex. 4: Alexander-Walker NO 6+ 3PM, .885, κ 0.95). For an NHL leg, the unit is the team: once one TB skater NO ceiling is at cap, the next pick must come from another team.

**Ex. 3: cost of an anchor-first slot (L2a).** One `*PROT` anchor with p .965 at ask .97 adds ln(1/.97) = 0.0305 of log-multiplier. That is 0.25 of a typical core leg (p .875, ask .885, 0.1222). Its R factor is .965/.97 = 0.9948; the displaced quarter core leg's would have been (.875/.885)^0.25 = 0.9972. Net P_win factor: 0.9977, so **−0.23% per anchor**. Two anchors cost about 0.5% of ticket win probability. That is cheap enough to honor the standing order. Anchors with p < .95 against the standard twin are refused (C1), because FT7's −4 pp would cost far more.

**Ex. 4: NHL teammates.** Two TB skaters on NO 2+ points at p .90 each:
- P(both hit) = 0.830 against 0.810 independent: the ticket is slightly better than independence predicts.
- Across a 3-ticket wave, though, they lose together about 3× as often. So under I9 they count as one exposure unit: one TB unit per ticket and per ⌈T/3⌉ tickets.

**Ex. 5: booster choice.** Two candidate boosters from untouched games at similar prices:
- NBA team total NO at .93/.94: B-rank 1, NBA totals-NO lead.
- NHL spread NO at .89/.90: p .895 is below the C4 floor of 0.90.

Take the NBA total NO. A same-game NBA total NO, when that game already has a leg on the ticket, is refused (I3/I5: credit 93–96% in GB-145).

**Ex. 6: Dabble 16 tie order.** On Dec 21 and Dec 23, more than 16 legs had mids between .97 and .98. CLA-356's arbitrary order and this replay's order exchanged which slip went 16/16. v2 sorts by mid, then the higher bid, then the narrower half-spread, then ticker. Report the slip as P(16/16) = 0.65. Do not report the realized clean count as a property of the rule.

---

## 7. Dabble 16-leg rules v2

| ID | Rule | Tag |
|---|---|---|
| D-1 | Exactly 16 legs. Never 15 or 17. Blaine places Dabble slips himself. | STANDING |
| D-2 | Scope as U1. No NCAAB on live slips. | STANDING |
| D-3 | Use a Kalshi mid as p only for the identical event (Dabble "under 19.5" ≡ Kalshi NO 20+). | CONFIRMED |
| D-4 | Tight book, p ≥ 0.90, lint PASS for NO ceilings. 96c+ allowed. Rank by raw mid with the explicit tie order. **No shrinkage re-ranking** (FT5 D5: −3.1 pp). | CONFIRMED |
| D-5 | One leg per player; at most 2 per game, then 3 per game only if 16 cannot be filled. Game-line legs alone in their game. NHL teammates allowed, but report the count. | CONFIRMED |
| D-6 | NHL slates: finalize after the goalie and injury reports (about 2:30 PM PT). | STANDING |
| D-7 | Report P(16/16), P(≥15/16), the number of NHL legs and of NHL teammate pairs. Flag to Blaine when P(16/16) < 0.40. The leg count never changes. | NEW |

---

## 8. Pre-bet audit and post-mortem additions

**Pre-bet.** CLA-356 §6.1 stands. Add:
1. The `std_twin_mid` for every `*PROT` leg, and the twin's quote time.
2. The L1 capacity number for every rung considered, with the reason for each rung not built.
3. Exposure-unit counts per wave (I9).
4. Fair ticks (≥ 5).
5. The tie-order key used.
6. Never use `--skip-audit`. Immutable snapshot before any order.

**Post-mortem.** CLA-356 §6.2 stands. Add:
1. For each `*PROT` leg, decompose the result as (y − placed ask) = (y − late twin mid) + (late twin mid − placed ask). Track the two parts separately in the rolling calibration (CLA-116 tracker), so price timing is not mistaken for selection.
2. Count NHL teammate double misses against expectation each week.
3. Watch for the ledger traps: cash-outs counted as wins in `legs_all.jsonl`, and voids.

---

## 9. Shadow-output schema v2 and promotion criteria

`cla405.leg_rules.leg.v2` is one line per candidate leg per build. Emitted by `leg_row()`; a real example is in `CLA-405_scripts/pool_snapshot_latest_2114_cla405_shadow_legs.jsonl`:

```json
{"schema":"cla405.leg_rules.leg.v2","built_at":"2026-12-27T21:20:32-08:00","slate":"2026-12-28",
 "ticker":"KXNFLTOTAL-26DEC28NYGDET-71","side":"no","sport":"nfl","series":"KXNFLTOTAL",
 "class":"C3_TOTAL_NO","tier":"BOOSTER","is_prot":false,"bid":0.92,"ask":0.93,"width":0.01,
 "quote_state":"tight","mid":0.925,"std_twin_mid":null,"p_leg":0.925,"kappa":0.9309,
 "game_key":"26DEC28NYGDET","player_key":null,"exposure_unit":"KXNFLTOTAL-26DEC28NYGDET-71",
 "veto":[],"admit_kalshi":true,"outcome":null}
```

`cla405.leg_rules.ticket.v2` has the CLA-356 ticket fields plus:

```json
{"capacity_mult":726.1,"capacity_rule":"v2_top3_per_game_or_one_booster","rungs_not_built":[{"M":1000,"reason":"L1_capacity"}],
 "fair_ticks":98.8,"p_le1_display":0.061,"exposure_units":{"26DEC26TBCAR|TB":1},"anchors":[{"ticker":"...","prot_mid":0.965,"std_twin_mid":0.955}],
 "tie_key":"(-kappa,-p,half_spread,ticker)","policy":"R3","shadow_policy":"R2"}
```

**Forward tests.** The window is Dec 27 onward. Read each test only at its stated sample. Promotion needs t ≥ 3.0 with game-clustered SE, plus Blaine's yes.

| Test | Hypothesis | Metric | Sample | Act if |
|---|---|---|---|---|
| F1' (replaces F1) | Protected YES 85–96c under-hits the **late standard-twin mid**, i.e. selection rather than price | hit − twin mid, pool legs (not only placed) | ≥ 300 legs, ≥ 60 games | t ≤ −3 → keep C1 and add a selection veto. If the gap is within ±1 pp, the 96c floor is a price rule: allow p ≥ 0.93 anchors when twin mid − protected ask ≥ −1c |
| F2 | R2 vs R3 | R per ticket at equal M, plus chosen-leg calibration | ≥ 20 buildable slates | Chosen legs within 1 pp of p (pre-holdout: +1.6 pp already) **and** Blaine's yes → swap L2(b) |
| F3 | NBA totals NO beat the mid | hit − mid (late quote), game-clustered | ≥ 150 legs, ≥ 100 games | t ≥ 3.0 → keep B-rank 1 as an edge. NHL totals NO tracked separately (≥ 100 legs) |
| F4 | Retired | — | — | — |
| F5 | Dabble D-4/D-5 calibrated | leg hit − p; Σ P(16/16) vs clean | ≥ 30 slips | Leg gap ≥ −1 pp and clean z within ±2 |
| F6 | Same-game credit check (I3) | multiplier with vs without the second same-game leg | ≥ 30 RFQ pairs, **requested by Blaine only** | Mean credit < 97% → keep I3 |
| F7 (new) | NHL teammate co-miss holds | double misses vs expectation, NHL NO pairs | ≥ 1,500 pairs | Ratio ≥ 1.8 → keep I9's team unit. Ratio ≤ 1.2 → units revert to players |
| F8 (new) | L1 v2 bound is a reliable necessary condition | share of slates with C ≥ 1.08 M where R3 reaches M | ≥ 20 slates | ≥ 80% → keep L1. Lower → raise the margin |
| F9 (new) | Late re-quote (Q5) removes drift | (late twin mid − placed ask) on placed `*PROT` | ≥ 100 legs | Mean drift within ±1c → Q5 working |

---

## 10. Multiple-testing ledger entry (CLA-405)

Versions examined, all counted:
- 4 reproduction cells.
- 18 width/κ cells (FT1).
- 2 regime-gate runs plus 4 top-band cells (FT2).
- 1 quote-state split (F4).
- 14 dependence cells (FT3).
- 3 capacity definitions × 4 rungs.
- 7 ladder variants × 4 rungs (FT4).
- 5 Dabble variants, including 2 degenerate ones (FT5).
- About 60 placed-leg cells (FT6).
- 10 join cells (FT7).
- 10 prototype rule changes (D1–D10).

Promoted: **0.** Retired: F4 and the κ-as-accuracy reading. Holdout from Dec 27 onward untouched.

## 11. Caveats and what I could not verify

1. The as-of set covers only NBA/NHL props. `*PROT`, totals and spreads come from placed legs, which are ask-anchored and selected, mostly Dec 20–26, and overlap CLA-210/276/296/306/394. The FT7 join covers 1,098 of 2,383 placed YES markets.
2. The +2.3c gap between placed protected ask and the late standard mid mixes half-spread, drift and the protection premium. They cannot be separated without timed protected quotes.
3. How Protected Picks settles a void inside a combo, and whether Kalshi's RFQ makers price NHL teammate correlation, were not verified (no RFQs sent; research workers may not).
4. Ticket-level outcomes at 100x+ remain untestable (Σ P_win < 0.1 per policy). Every ticket claim rests on leg calibration plus exact multiplier algebra.
5. Fees and the $0.0001 fill grid (CLA-394) are not in R. They lower realized multipliers slightly at high rungs.
6. Dabble uses Kalshi mids as stand-ins for Dabble line probabilities. Dabble's own lines were not checked.
7. The Dec 28 pool was a single snapshot taken while the prewarm loop was rewriting it (9:14 to 9:20 PM PT). Later snapshots may differ.
8. Line references to CLA-356 point to the report as read at 9:19 PM PT (538 lines). No production file was read for line-level claims, and none was changed.

Files: `research/claude_architect/reports/CLA-405_scripts/` (`ft_analysis.py`, `ft7_prot_selection.py`, `cla405_rules.py`, `ft*.jsonl`, pool snapshots and their shadow rows).
