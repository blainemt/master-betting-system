# CLA-811 — Leg-selection rules: follow-through on CLA-784 (walk-forward validation of CLA-757 / CLA-716), pass 3

**Run:** Worker 3, 2026-12-28, from 12:00 PT. **Type:** research, spec and prototype only.

**What I did not do:** place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, edit production code, touch a daemon, commit or push.

**Holdout:** no result for any game on or after Dec 27, 2026 was read. Every graded row is dated Dec 26 or earlier, and tickers carrying `26DEC27`+ tokens are dropped by ticker token, not by date (the CLA-748 trap).

**Tooling:** `python3 -c` needed approval in this runner, so every number comes from inline `jq` over earlier briefs' extracts. The programs and outputs are in `CLA-811_scripts/` (see its `README.md`). The Python in §8 is a specification and **was not executed**.

**Evidence tags:** [M] measured here · [R] taken from a named earlier report · [P] proposed, not tested.

**Personas:** Devon builds (§2–§8), Maya red-teams (§9), Sora explores (§10).

---

## 0. Summary

CLA-784 confirmed CLA-757's main rules by walk-forward. Its most important result was that a `*PROT` YES priced at 90–96¢ hits about 0.86. It left four questions open:

- **Maya §8.3:** it scored placed legs against the **ask**, because the placed panel had no bid.
- **Maya §8.6:** its ticket test assumed tickets were independent.
- **Sora §9:** the band inversion inside the protected book, and a faster regime detector for Dabble.
- The R784-2 prior's shrinkage (α = 25) and its single flat ratio were never tested against alternatives.

This pass answers all four. Its new input is CLA-792's `P4_placed.jsonl`, which joins each placed `*PROT` leg to the tracker mid of the **standard (unprotected) series** for the same player and rung. That gives 544 unique NBA `*PROT` legs with a market mid, from Dec 21 to 26.

| # | Question | Test | Result |
|---|---|---|---|
| X1 | Is the `*PROT`<96 shortfall a protected-premium effect? | Unique NBA `*PROT` YES legs at 85–96¢ scored against the PROT ask and against the standard-series mid | **Mostly, yes.** The PROT ask sits **2.5¢ above the standard mid** on average. Against the ask the class runs **−4.34 pp (377 legs, 33 games, z −2.13)**. Against the standard mid it runs **−1.86 pp (z −0.97)**. Brier is 0.1229 at the ask and 0.1219 at the mid. |
| X8 | Where does the remaining gap sit? | Split by series and by premium (ask − standard mid) | When the premium is **≥ 4¢**, the standard mid is exact (−0.06 pp, 53 legs). When it is **≤ 1.5¢**, ask, mid and hit agree (0.902 / 0.898 / 0.900, 60 legs). **Points `*PROT`** is the worst series: −5.4 pp against the mid and −8.0 against the ask (91 legs, z −1.23 / −1.81). 3PT is calibrated (+1.6 against the mid). |
| X2 | Does the standard mid beat the ask walk-forward? | Expanding window, 4 test dates, 221 legs | **No.** Brier is ask 0.12243, mid 0.12242, ask·r 0.12056, mid·r 0.12207. The best t is 0.12, so nothing separates. The mid explains the pooled gap but does not out-predict the ask date by date on this short window. |
| X1b | Anchor gate: ask ≥ 96¢ or standard mid ≥ 93¢? | Exact all-hit probability and Wilson bound | Ask ≥ 96: **42 of 42** (mean standard mid 0.937; P(all hit at the mid) = 0.065). Standard mid ≥ 93: 37 of 37. The union is 50 of 50 (Wilson LB 0.929). The dangerous cell is **ask 93–96¢ with standard mid < 93¢: 76 of 88 = 0.864** against a 0.939 ask. That is 12 misses where the ask implies 5.4 (27 games). |
| X3 | R784-2 prior: shrinkage and band split | Walk-forward on 450 u784 legs, 6 test dates | **A band-split ratio is best** (85–90¢ r ≈ 0.983, 90–96¢ r ≈ 0.933). Brier: ask 0.12408 → flat α = 25: 0.12346 (t −1.64) → α = 100: 0.12320 (t −2.20) → band split: **0.12287 (t −2.51)**. Band split against flat α = 25: t −1.27. α between 25 and 400 hardly matters. α = 5 is worse than the ask. |
| X4 | Does W9 survive slate clustering? | Date-clustered z on the 403 placed tickets | **Directionally, yes.** Tickets with any vetoed leg: 5 wins against 10.88 expected, **z −2.20 date-clustered** (−2.11 independent), z −1.69 after a 1¢ haircut, 42 slates. Excluding Dec 21 changes nothing (z −2.15). Clean tickets: 2 against 3.87, z −1.37. The 4+ `*PROT`<96 tickets: 0 of 77, z −1.70. |
| X5 | Sora's Page CUSUM for Dabble | Slate-step CUSUM, H1 = p − δ, δ 0.10 / 0.15, h 2.5 / 4 | **It fires fast and is still useless.** In NHL it fires on Oct 30, after two slates (−16.7 and −35.5 pp), and stays on. The 159 legs on alarmed slates ran **−0.17 pp**; the 5 quiet slates ran −12.4 pp. NBA: 0 alarms in 16 slates. The miss regime is the **first two slates** of the league's Dabble record. No trailing detector can trim it. |
| X6 | Sora's mirror: game lines at 95¢+ | Placed unique legs | NBA 7/7, NHL 13/13, NFL 4/4: 24 of 24 at a mean ask of about 0.957, so P(all hit at the ask) ≈ 0.35. That is no evidence either way. 90–95¢ game lines: NBA +2.5 pp (113 legs), NHL +0.1 (37), NCAAB −1.9 (246), NCAAF −7.3 (32). |
| X7 | Combo multiplier efficiency by class | keep = 1 + ln(hit/ask) / (−ln ask) | **NBA `*PROT` 90–96¢ keeps 0.09** of the log-multiplier it buys. Every unprotected class keeps 0.84–1.35 (noise around 1). `*PROT` 85–90¢ keeps 0.87. NCAAB TAIL 90+ keeps 0.72. |

**Verdict: 0 promotions.** This pass makes about 109 looks (§9). The pass bar is |z| ≈ 3.50 and the family bar (CLA-757 + 784 + 811, about 531 looks) is about 3.90. The largest non-degenerate statistic is t −2.51.

What changes in the shadow spec (nothing goes live without Blaine's yes):
1. **R811-1 (audit column):** carry `std_mid` (the standard-series mid) and `prot_premium = ask − std_mid` on every `*PROT` leg. Score `*PROT` legs at `p̂ = min(ask·r_band, std_mid)` in post-mortems. This replaces "ask" as the reference for `*PROT` legs.
2. **R811-2 (replaces R784-2's flat ratio):** a band-split rolling ratio, 85–90¢ and 90–96¢, with α = 100. It is still lint and post-mortem only, because the V2 veto blocks these legs.
3. **R811-3 (new lint on the anchor class):** `ANCHOR_THIN_STD` when a `*PROT` ≥ 96¢ anchor has `std_mid < 0.93`. Those legs went 13 of 13, so this is a watch, not a veto.
4. **R811-4 (keep ledger):** every pre-bet audit reports Σ ln(r) per ticket, the log-multiplier lost to class priors. Under the current vetoes it is near 0.
5. **Dabble:** retire the "trailing detector" family (D6, D6b, CUSUM). Replace it with a season-opening rule for the post-mortem only. Slips stay exactly 16 legs.

The live standing rules for Kalshi 100x–1000x tickets and Dabble 16-leg slips are **unchanged**. This pass supplies the mechanism behind the 96¢ rule: the protected premium is about 2.5¢ and buys no hit rate, so a 90–96¢ `*PROT` leg is really an 87–91¢ leg sold at the higher price.

---

## 1. What this pass adds over CLA-784

| CLA-784 open item | CLA-784 state | CLA-811 (here) |
|---|---|---|
| Maya §8.3, placed legs scored against the ask | Bounded by an "ask − 1¢" column | Scored against the **standard-series market mid** for 544 NBA `*PROT` legs (X1, X2, X8) |
| Maya §8.6, ticket independence | Poisson-binomial, independent tickets | Date-clustered z (X4) |
| Sora: band inversion | Hypothesis | Mechanism measured: the premium is flat at about 2–3¢ and the hit follows the standard mid (X1, X8). The inversion is the premium's share of a smaller distance to 1 |
| Sora: CUSUM | Hypothesis | Replayed, 12 configurations (X5) |
| Sora: game-line mirror at 95+ | Hypothesis | Counted (X6). Far too few legs |
| R784-2 α and the flat ratio | α = 25, flat | α sweep and band split, walk-forward (X3) |
| Multiplier efficiency | Ticket-level E_prior | Per-class keep ratio (X7), used for the ladder worked examples (§6) |

There is still no graded data after Dec 26 (holdout seal). Like CLA-784, every result here is a stability or mechanism check on dates that earlier briefs have seen.

---

## 2. Data

| Extract (read-only) | Rows used | Notes |
|---|---:|---|
| `CLA-792_scripts/P4_placed.jsonl` → `CLA-811_scripts/p811.jsonl` | 722 unique `*PROT` YES legs (NBA 657, of which **544 have a standard-series mid** `m` and width `w` in cents; NFL 65, no mid) | Dec 21–26. CLA-792 stripped "PROT" from the series to join the tracker, so `m` is the mid of the **unprotected** market on the same player and rung |
| `CLA-784_scripts/u784.jsonl` | NBA `*PROT` YES 85–96¢: 451 legs; TAIL/ML at 90+: 488 | Oct 21–Dec 26 |
| `CLA-784_scripts/tickets784.jsonl` | 403 fully priced placed tickets | Fields `nv`, `np`, `la`, `lh`, `win` |
| `CLA-784_scripts/w6_placed_class_folds.jsonl` | 17 class × band cells with ≥ 40 legs | Pooled |
| `CLA-055_scripts/legs_graded.jsonl` | 536 Dabble legs (NBA 235, NHL 262, NFL 40) | Oct 21–Dec 11 |

Join check: CLA-303 [R] found that the PROT mid equals the standard mid where both books exist. Here the PROT **ask** runs 2.5¢ above the standard **mid** at 85–96¢. The PROT width is not on disk, so this cannot separate "the PROT book is wider" from "the PROT book is shifted". For leg selection the distinction does not matter: what the placer pays is the ask.

---

## 3. Measurements

### 3.1 X1: `*PROT` YES against the PROT ask and the standard mid (NBA, unique legs, ask ≥ 0.80)

z is game-clustered. `prem` is the mean ask minus the standard mid, in cents.

**By PROT ask band**

| Ask band | Legs | Games | Hit | Ask | Std mid | Prem ¢ | Hit − ask (z) | Hit − mid (z) | Brier ask | Brier mid |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 80–85 | 94 | 22 | 0.766 | 0.825 | 0.811 | 1.4 | −5.89 (−0.85) | −4.49 (−0.66) | 0.1829 | 0.1823 |
| 85–90 | 149 | 33 | 0.859 | 0.871 | 0.850 | 2.2 | −1.23 (−0.47) | **+0.93 (0.35)** | 0.1202 | 0.1214 |
| 90–93 | 133 | 27 | 0.850 | 0.912 | 0.889 | 2.3 | **−6.22 (−1.72)** | −3.92 (−1.15) | 0.1318 | 0.1289 |
| 93–96 | 95 | 28 | 0.874 | 0.939 | 0.907 | 3.2 | **−6.57 (−1.66)** | −3.34 (−0.87) | 0.1147 | 0.1129 |
| 96+ | 42 | 20 | 1.000 | 0.974 | 0.937 | 3.7 | +2.56 | +6.26 | 0.0008 | 0.0045 |
| **85–96 all** | **377** | **33** | **0.859** | **0.903** | **0.878** | **2.5** | **−4.34 (−2.13)** | **−1.86 (−0.97)** | **0.1229** | **0.1219** |

**By standard-mid band** (85–96¢ asks plus the others, ask ≥ 0.80)

| Std mid band | Legs | Hit | Ask | Mid | Hit − ask (z) | Hit − mid (z) |
|---|---:|---:|---:|---:|---|---|
| < 85 | 160 | 0.800 | 0.843 | 0.814 | −4.25 (−1.11) | −1.37 (−0.38) |
| 85–90 | 192 | 0.844 | 0.899 | 0.875 | **−5.50 (−2.24)** | −3.15 (−1.41) |
| 90–93 | 122 | 0.893 | 0.934 | 0.913 | −4.06 (−1.37) | −1.97 (−0.68) |
| 93–96 | 28 | 1.000 | 0.960 | 0.941 | +4.01 | +5.88 |
| 96+ | 11 | 1.000 | 0.966 | 0.964 | +3.44 | +3.59 |

**By standard-series width** (85–96¢ asks): ≤ 2¢ (288 legs) −3.79 against the ask and −1.64 against the mid. 3–4¢ (78) −5.58 / −2.54. 5¢+ (11) −9.80 / −2.82.

**Reading (Devon).**
- **About 57% of the `*PROT`<96 shortfall is the protected premium.** Moving the reference from the ask to the standard mid shrinks the gap from −4.34 to −1.86 pp and takes z from −2.13 to −0.97. The rest (−1.9 pp) is not significant here.
- **The band inversion Sora flagged is mostly arithmetic.** The premium is roughly flat (2.2–3.2¢), while the distance to 1 shrinks as the ask rises. At 85–90¢ a 2.2¢ premium is a small share of a 13¢ miss rate. At 93–96¢ a 3.2¢ premium is half of a 6¢ miss rate. Against the standard mid, the 85–90 band is calibrated (+0.9) and the 90–96 band is about 3.5 pp low.
- **The standard mid is the honest leg probability for a `*PROT` leg.** The 96¢ anchors are the exception: their standard mid averages 0.937, and they still went 42 of 42 (§3.3).

### 3.2 X8: series and protected premium (85–96¢ asks, 377 legs)

| Cut | Legs | Games | Hit | Ask | Std mid | Hit − mid (z) | Hit − ask (z) |
|---|---:|---:|---:|---:|---:|---|---|
| 3PT `*PROT` | 79 | 30 | 0.899 | 0.904 | 0.882 | +1.63 (0.45) | −0.53 (−0.15) |
| AST `*PROT` | 65 | 25 | 0.846 | 0.907 | 0.881 | −3.52 (−0.76) | −6.07 (−1.29) |
| **PTS `*PROT`** | **91** | **29** | **0.813** | **0.893** | **0.867** | **−5.36 (−1.23)** | **−7.97 (−1.81)** |
| REB `*PROT` | 142 | 30 | 0.873 | 0.907 | 0.881 | −0.79 (−0.35) | −3.33 (−1.43) |
| premium ≤ 1.5¢ | 60 | 25 | 0.900 | 0.902 | 0.898 | +0.22 (0.07) | −0.15 (−0.05) |
| premium 2–3.5¢ | 264 | 31 | 0.852 | 0.902 | 0.879 | −2.69 (−1.23) | **−4.99 (−2.15)** |
| premium ≥ 4¢ | 53 | 25 | 0.849 | 0.907 | 0.850 | −0.06 (−0.01) | −5.81 (−1.01) |

Per-date hit − mid for the 2–3.5¢ bucket: Dec 21 −1.1 (114 legs), Dec 23 −1.9 (71), Dec 25 −11.0 (21), Dec 26 −3.7 (58). The sign is the same on all four dates. The ≥ 4¢ bucket flips sign from date to date.

**Reading.** A leg whose PROT ask carries a 4¢+ premium hits at its standard mid, and the premium is pure cost. A leg with no premium is priced fairly. The points series repeats CLA-757's finding (0.757 against 0.866 pooled [R]): points floors are the worst `*PROT` series against both references. The rebound series, which makes up 55% of the 96+ anchors (CLA-784 §3.4), is the closest to calibrated against the mid.

### 3.3 X1b: anchor admission (`*PROT` YES, NBA, legs with a standard mid)

| Rule | Legs | Games | Dates | Hits | Mean ask | Mean std mid | P(all hit at ask) | P(all hit at mid) | Wilson 95% LB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ask ≥ 0.96 (live rule) | 42 | 20 | 4 | 42 | 0.974 | 0.937 | 0.335 | **0.065** | 0.916 |
| std mid ≥ 0.93 | 37 | 20 | 5 | 37 | 0.969 | 0.947 | 0.313 | 0.135 | 0.906 |
| std mid ≥ 0.95 | 15 | 11 | 3 | 15 | 0.981 | 0.961 | 0.751 | 0.550 | 0.796 |
| ask ≥ 0.96 **or** std mid ≥ 0.93 | 50 | 23 | 5 | 50 | 0.969 | 0.938 | 0.205 | 0.040 | 0.929 |
| ask ≥ 0.96 **and** std mid < 0.93 | 13 | 9 | 3 | 13 | 0.968 | 0.910 | 0.655 | 0.294 | 0.772 |
| **ask 0.93–0.96 and std mid < 0.93** | **88** | **27** | **5** | **76** | 0.939 | 0.905 | **0.004** | ≈ 0 | 0.777 |

Split of the ask ≥ 96 legs: 31 at 96–98.5¢ (mean standard mid 0.938, premium 3.1¢, 31 of 31) and 11 at 98.5¢+ (mean standard mid 0.936, premium 5.3¢, 11 of 11).

**Reading.**
- The 96¢ anchors out-hit their standard mid (42 of 42 when the mid implies a 6.5% chance of that). This is the only place on disk where the PROT ask carries information the standard mid lacks. It is consistent with CLA-784's G1_WATCH_NBA96 (84 of 84 pooled, Wilson LB 0.956 [R]). This sample is a subset of those 84, not new evidence.
- The **near-miss band** is the trap: 93–96¢ asks look like "anchor-adjacent" legs, but their standard mid is about 0.905 and they hit 0.864. That is the leg class the 96¢ veto exists to stop.
- A standard-mid admission rule (mid ≥ 0.93) is **not** better than the live ask ≥ 96 rule. It admits fewer legs (37 against 42) and has no stronger bound. No change to the anchor rule.

### 3.4 X2: walk-forward predictors for `*PROT` 85–96¢ (544-leg panel, 4 test dates)

| Test date | Legs | Games | Hit | r (ask) | r (mid) | Brier×n ask | mid | ask·r | mid·r |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 22 | 6 | 1 | 6 | 0.960 | 0.983 | 0.069 | 0.242 | 0.120 | 0.269 |
| Dec 23 | 97 | 11 | 84 | 0.965 | 0.990 | 11.349 | 11.232 | 11.220 | 11.215 |
| Dec 25 | 30 | 4 | 25 | 0.963 | 0.988 | 4.325 | 4.207 | 4.226 | 4.179 |
| Dec 26 | 88 | 7 | 75 | 0.960 | 0.984 | 11.314 | 11.374 | 11.077 | 11.315 |
| **Pooled** | **221** | | **190** | | | **0.12243** | **0.12242** | **0.12056** | **0.12207** |

Log loss: ask 0.4174, mid 0.4119, ask·r 0.4057, mid·r 0.4096. Per-date paired t (challenger − ask): mid +0.80, mid·r +0.76, ask·r +0.12. **No predictor separates on 4 dates.** The mid wins on log loss and ties on Brier. The ask·r prior wins on both, consistent with CLA-784 W1.

### 3.5 X3: R784-2 prior variants (u784, NBA `*PROT` 85–96¢, 450 test legs, 6 test dates)

| Variant | Brier | Per-date t vs ask | Log loss |
|---|---:|---:|---:|
| ask (no prior) | 0.12408 | — | 0.4222 |
| flat, α = 5 | 0.12497 | −0.55 (worse in mean) | — |
| flat, α = 25 (R784-2) | 0.12346 | −1.64 | 0.4182 |
| flat, α = 100 | 0.12320 | −2.20 | — |
| flat, α = 400 | 0.12344 | −2.49 | — |
| **band split (85–90 / 90–96), α = 25** | **0.12287** | **−2.51** | **0.4146** |

Learned ratios through Dec 25 (applied to Dec 26): flat 0.950, **85–90¢ 0.983, 90–96¢ 0.933**. Band split against flat α = 25: t −1.27.

**Reading.** α = 5 overfits the first bad slate. α between 25 and 400 gives the same answer within noise, so choose α = 100 for stability. The band split is the best variant on every metric. It matches X1's mechanism (a flat premium is a larger share of the miss rate in the upper band). It is below t 3 and the class is vetoed anyway, so it changes post-mortem accounting, not ticket construction.

### 3.6 X4: W9 with slate-date clustering

| Group | Tickets | Slates | Wins | Expected at ask | Expected at ask − 1¢ | z independent | **z date-clustered** | z clustered, ask − 1¢ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Any vetoed leg | 363 | 42 | 5 | 10.88 | 9.30 | −2.11 | **−2.20** | −1.69 |
| Any vetoed leg, Dec 21 excluded | 336 | 41 | 5 | 10.75 | 9.21 | −2.08 | −2.15 | −1.65 |
| Clean | 40 | 10 | 2 | 3.87 | 3.30 | −1.21 | −1.37 | −1.06 |
| 4+ `*PROT`<96 legs | 77 | 7 | 0 | 1.13 | 0.86 | −1.11 | −1.70 | −1.63 |

The vetoed tickets' wins came on Oct 21, Nov 14, Nov 22 (2) and Dec 16. The highest-expectation slate, Dec 25 (1.32 expected), had 0 wins.

**Reading.** Clustering by slate does not weaken W9; it slightly strengthens the z at the ask, because the expectation is spread across many slates. With a 1¢ haircut it falls to −1.69. Expected wins per slate are below 1.5, so the normal approximation is rough: read this as "the CLA-784 direction holds under clustering", not as a significance claim.

### 3.7 X5: Dabble Page CUSUM (slate-level steps)

S_d = max(0, S_{d−1} + Σ_legs LLR), where LLR = y·ln(p₁/p) + (1 − y)·ln((1 − p₁)/(1 − p)) and p₁ = max(p − δ, 0.05). An alarm on slate d means S ≥ h *before* d.

| δ | h | League | Slates | Alarm slates | Legs on alarmed slates | Gap on alarmed slates | Gap on quiet slates |
|---:|---:|---|---:|---:|---:|---:|---:|
| 0.10 | 2.5 or 4 | NHL | 17 | 12 (from Oct 30) | 159 | **−0.17** | −12.44 (103 legs) |
| 0.15 | 2.5 | NHL | 17 | 12 | 159 | −0.17 | −12.44 |
| 0.15 | 4 | NHL | 17 | 11 | 113 | −3.10 | −6.43 |
| any | any | NBA | 16 | 0 | — | — | −0.66 |
| any | any | NFL | 2 | 0 | — | — | −5.6 |

NHL per-slate gaps (hit − p, pp): Oct 28 −16.7 (11 legs), **Oct 29 −35.5 (28)**, Oct 30 −10.0, Oct 31 +17.4, Nov 1 −9.7, then Nov 28 to Dec 11 mixed (+20.8 to −28.3).

**Reading.** CUSUM reacts within two slates, as Sora predicted, and it still has no trimming value. By the time it fires, the next 159 NHL legs are calibrated (−0.17 pp). The loss is in the first two NHL slates of the Dabble record (39 legs, about −30 pp), before any trailing detector has data. Together with CLA-784's D6 and D6b, this closes the trailing-detector family for Dabble. **The remaining lever is a prior, not a detector:** treat the first two slates of each league's season as uncalibrated (§4.4, post-mortem tag only).

### 3.8 X6: game lines at 90–95¢ and 95+ (placed unique legs, TAIL + ML)

| Sport | Band | Legs | Games | Hit | Ask | Hit − ask (z) | NO share |
|---|---|---:|---:|---:|---:|---|---:|
| NBA | 90–95 | 113 | 53 | 0.947 | 0.922 | +2.46 (0.92) | 42% |
| NBA | 95+ | 7 | 6 | 1.000 | 0.956 | +4.43 | 29% |
| NHL | 90–95 | 37 | 27 | 0.919 | 0.918 | +0.09 (0.02) | 78% |
| NHL | 95+ | 13 | 9 | 1.000 | 0.956 | +4.38 | 69% |
| NFL | 90–95 / 95+ | 7 / 4 | 5 / 4 | 1.000 | 0.91 / 0.97 | — | — |
| NCAAB | 90–95 | 246 | 153 | 0.902 | 0.922 | −1.92 (−0.97) | 57% |
| NCAAB | 95+ | 29 | 25 | 0.966 | 0.958 | +0.76 (0.22) | 59% |
| NCAAF | 90–95 | 32 | 18 | 0.844 | 0.916 | −7.25 (−1.21) | 25% |

The mirror test needs about 300 tight 95+ game-line legs in live-eligible sports, and there are 24. It stays a hypothesis. NCAAF game lines at 90–95¢ are the weakest live-eligible game-line cell (−7.3 pp, 32 legs, 18 games). CLA-784 found the same sign for NCAAF tails at 90+ (−7.8, 31 legs [R]).

### 3.9 X7: multiplier keep by class (CLA-784 W6 cells, pooled, ≥ 40 legs)

keep = 1 + ln(hit/ask)/(−ln ask): the fraction of the log-multiplier a leg buys that survives as win probability. 1 means calibrated, below 1 means the leg costs more win probability than the multiplier it adds, and 0 means a pure tax.

| Class (sport, band) | Legs | Hit | Ask | log-mult/leg | log-cost/leg | **keep** |
|---|---:|---:|---:|---:|---:|---:|
| NBA `*PROT`<96, 90+ | 265 | 0.860 | 0.924 | 0.079 | 0.072 | **0.09** |
| NCAAB TAIL 90+ | 252 | 0.905 | 0.925 | 0.078 | 0.022 | 0.72 |
| NFL NO ceil 85–90 | 100 | 0.850 | 0.869 | 0.140 | 0.022 | 0.84 |
| NBA `*PROT`<96, 85–90 | 186 | 0.855 | 0.871 | 0.138 | 0.019 | 0.87 |
| NCAAB TAIL 85–90 | 165 | 0.861 | 0.874 | 0.135 | 0.015 | 0.89 |
| NBA YES prop (unprot.) 90+ | 645 | 0.924 | 0.928 | 0.075 | 0.004 | 0.94 |
| NBA NO ceil 90+ | 1,087 | 0.932 | 0.931 | 0.071 | −0.001 | 1.02 |
| NFL NO ceil 90+ | 189 | 0.942 | 0.939 | 0.063 | −0.003 | 1.05 |
| NBA NO ceil 85–90 | 601 | 0.882 | 0.872 | 0.137 | −0.011 | 1.08 |
| NHL NO ceil 85–90 | 365 | 0.885 | 0.873 | 0.136 | −0.014 | 1.10 |
| NBA YES prop 85–90 | 416 | 0.885 | 0.872 | 0.137 | −0.015 | 1.11 |
| NHL TAIL 90+ | 46 | 0.935 | 0.926 | 0.077 | −0.010 | 1.13 |
| NBA TAIL 85–90 | 146 | 0.890 | 0.872 | 0.137 | −0.020 | 1.15 |
| NHL NO ceil 90+ | 370 | 0.938 | 0.925 | 0.078 | −0.014 | 1.18 |
| NHL TAIL 85–90 | 50 | 0.900 | 0.868 | 0.142 | −0.036 | 1.26 |
| NBA TAIL 90+ | 119 | 0.950 | 0.924 | 0.079 | −0.028 | 1.35 |
| NBA `*PROT` 96+ | 84 | 1.000 | 0.975 | 0.025 | −0.025 | (2.00, zero-miss artefact; use 1.0) |

**Reading.** Only one class is a near-pure tax: NBA `*PROT` YES at 90–96¢. A 30-leg block of them buys about 2.4 of log-multiplier (about 11x) and gives back about 2.2 of it (0.933³⁰ ≈ 0.12). Every keep above 1 is in-sample noise (no fold is stable, CLA-784 W6). Plan with keep = 1 for calibrated live classes. Player NO ceilings and unprotected YES props are banned live whatever their keep.

---

## 4. Leg-selection rules (Kalshi protected combos and Dabble 16s)

Status key: **LIVE** = a standing rule in force (unchanged). **SHADOW** = computed and logged, with no effect on the ticket. Nothing in the SHADOW rows changes a ticket without Blaine's yes.

### 4.1 Inclusion thresholds (Kalshi, every rung 100x / 250x / 500x / 1000x)

| ID | Leg class | Inclusion rule | Status | Basis |
|---|---|---|---|---|
| I-1 | `*PROT` YES player floor (anchor) | Series ends in `PROT`, Protected Picks on, **ask ≥ 0.96**, pregame, injury check passed, sport ∈ {NBA, NFL} | LIVE (96¢ rule) | CLA-784 §3.4; X1b: 42/42, mid 0.937 |
| I-1a | the same, audit | Log `std_mid`, `prot_premium`; tag `ANCHOR_THIN_STD` if `std_mid < 0.93` | SHADOW (R811-3) | X1b: 13/13, no veto warranted |
| I-2 | Tail-total / spread booster (NO Over / extreme line) | Tail-total NO at ask ≥ 0.85, **at most one tail leg per game** (XB1), NHL after the ~2:30 PM PT goalie check, NBA/NHL/NFL/MLB only (no NCAAB) | LIVE | CLA-793 XB1 [R]; X7 keep ≈ 1 |
| I-3 | Game line (ML / spread YES on the likely winner) | ask ≥ 0.85; NCAAF game lines at 90–95¢ tagged `NCAAF_LINE_SOFT` | LIVE / SHADOW tag | X6: NCAAF −7.3 pp (32 legs) |
| I-4 | Leg probability floor | p̂ ≥ Blaine's requested floor, where **p̂ = mid** for unprotected classes (R757-1) and **p̂ = min(ask·r_band, std_mid)** for `*PROT` legs | p̂ for `*PROT` is SHADOW (R811-1) | X1, X3 |
| I-5 | Right-tail breakout (YES at a high rung) | Only as a `*PROT` series leg at ask ≥ 0.96. In practice that excludes breakouts, because a right-tail rung is never 96¢ | LIVE (consequence) | Unprotected YES props are banned |

### 4.2 Vetoes

| ID | Veto | Status | Basis |
|---|---|---|---|
| V-1 | Any YES player prop that is not `*PROT` | LIVE | standing order |
| V-2 | `*PROT` YES at ask < 0.96 | LIVE | CLA-784 W1/W6; X1 (premium mechanism); X7 keep 0.09 at 90–96¢ |
| V-3 | Player NO ceilings (any rung) | LIVE | standing order |
| V-4 | NCAAB legs on live tickets | LIVE | standing order (X6/X7 agree: NCAAB TAIL keep 0.72–0.89) |
| V-5 | Ask < 0.85 on any leg | LIVE (placer default 0.80; Blaine's floor binds) | CLA-784 W9 veto set |
| V-6 | Tighter rung on the same player when the safer rung is at cap | LIVE: **switch player** | standing order; CLA-306 [R] |
| V-7 | Soccer, tennis, UFC, other sports | LIVE | standing order |

### 4.3 Exposure caps and independence

| ID | Rule | Status | Basis |
|---|---|---|---|
| E-1 | Dependence unit = **player** (all rungs and stats of one player) or **game-line cluster** (total + spread + team total of one game). At most one leg per unit per ticket | LIVE practice / SHADOW lint | CLA-549 [R] (cluster ρ NBA 0.156, NCAAB 0.208; different players in the same game ≈ 0) |
| E-2 | At most one tail-total booster per game | LIVE (XB1) | CLA-793 [R] |
| E-3 | NHL: teammates on the same ticket count against a per-team cap of 2 player legs | SHADOW | CLA-583 [R] (NHL teammate residual correlation 0.13) |
| E-4 | No player leg that is the script-opposite of a same-game line leg (V2x) | SHADOW | CLA-753 [R] |
| E-5 | Cross-ticket reuse: a single leg in at most 3 tickets per wave; vary players across waves (distinct `--label`) | SHADOW | CLA-790 [R] (reuse 4+ −3.4 pp); CLA-784 Y5 |
| E-6 | Ticket keep ledger: **Σ ln r_i ≥ −0.10** (≥ 90% of the multiplier kept) using the class priors in §3.5/§3.9 | SHADOW (R811-4) | X7 |

E-6 cannot bind while V-2, V-4 and V-5 hold, because every allowed class has r ≈ 1. It exists to catch drift, for example if a future change admits a sub-96¢ `*PROT` leg.

### 4.4 Dabble 16-leg slips

| ID | Rule | Status |
|---|---|---|
| D-1 | Exactly 16 legs. Blaine places the slip | LIVE |
| D-2 | NHL slates: finalize after goalie and injury reports (~2:30 PM PT) | LIVE |
| D-3 | Leg p̂ = Dabble no-vig `p` (CLA-552: no-vig, not the minimum [R]) | LIVE practice |
| D-4 | **Trailing detectors (D6, D6b, CUSUM) are retired for trimming.** D6b stays as a post-mortem annotation | SHADOW (X5, CLA-784 W5) |
| D-5 (new) | `SEASON_OPEN_2SLATE`: post-mortem tag on any league's first two Dabble slates of a season. Report the slip's legs from that league separately | SHADOW, post-mortem only |
| D-6 | Exposure: at most 2 legs per player and at most 4 per game across the 16 (same unit logic as E-1) | SHADOW (CLA-762: Dabble pairs independent [R]; the cap protects against script coupling) |

---

## 5. Pre-bet and post-mortem audit fields (additions)

| Field | Definition | When |
|---|---|---|
| `std_mid` | Tracker mid `(bid + ask)/2` of the unprotected series for the same player, stat and rung, at the last pre-placement quote; null if absent | pre-bet, `*PROT` legs |
| `prot_premium_c` | `100·(ask − std_mid)` | pre-bet |
| `p_hat_prot` | `min(ask · r_band(d), std_mid)` when `std_mid` exists, else `ask · r_band(d)` | pre-bet and post-mortem |
| `r_band(d)` | `(Σy + 100)/(Σask + 100)` over unique NBA `*PROT` YES legs settled before d, separately for ask in [0.85, 0.90) and [0.90, 0.96); NFL inherits NBA (tag `PRIOR_INHERITED_FLOOR`) | nightly |
| `ticket_keep_log` | `Σ ln(p̂_i / ask_i)` over the ticket's legs | pre-bet |
| `anchor_thin_std` | `ask ≥ 0.96 and std_mid < 0.93` | pre-bet |
| `season_open_2slate` | Dabble leg's league is within its first 2 slates of the season | post-mortem |

---

## 6. Worked examples

### 6.1 Ladder arithmetic (the reason high-rung tickets must be clean)

For a ticket with multiplier M = 1/Π ask, the legs need Σ(−ln ask) = ln M. If each leg's true probability is r_i·ask_i, then **P(win) = (1/M)·Π r_i**. The class prior only enters through Π r_i.

| Rung | ln M | Legs if all at 0.87 | at 0.925 | at 0.975 | Fair P(win) | P(win) if 25% of ln M comes from `*PROT` 90–96¢ | that many legs | P(win) if 50% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100x | 4.61 | 33 | 59 | 182 | 1.00% | 0.36% (×0.364) | 15 | ×0.133 |
| 250x | 5.52 | 40 | 71 | 218 | 0.40% | 0.12% (×0.298) | 18 | ×0.089 |
| 500x | 6.22 | 45 | 80 | 246 | 0.20% | 0.051% (×0.256) | 20 | ×0.065 |
| 1000x | 6.91 | 50 | 89 | 273 | 0.10% | 0.022% (×0.220) | 22 | ×0.048 |

The same 25% built from `*PROT` 85–90¢ legs (r 0.983) keeps ×0.81–0.87. Anchors at 96¢+ add only 0.025 of ln M each, so a 100x ticket cannot be built from anchors alone (182 legs). **High rungs get their multiplier from calibrated 85–92¢ game lines and tail boosters, with 96¢ anchors used for protected star floors that add safety rather than multiplier.**

### 6.2 Kalshi 250x ticket, pre-bet audit (illustrative prices from §3 class means, not current markets)

Candidate pool (NBA + NHL, pregame, injury-checked):

| # | Leg | Class | Ask | std mid | Rule outcome |
|---|---|---|---:|---:|---|
| 1 | Star A REB 6+ `*PROT` YES | anchor | 0.97 | 0.94 | **admit** (I-1); `ANCHOR_THIN_STD` false |
| 2 | Star B AST 4+ `*PROT` YES | anchor | 0.96 | 0.91 | **admit** (I-1); tag `ANCHOR_THIN_STD` (13/13 class record; watch only) |
| 3 | Star C PTS 20+ `*PROT` YES | sub-96 | 0.94 | 0.905 | **veto** V-2. p̂_prot = min(0.94·0.933, 0.905) = 0.877 |
| 4 | Star C PTS 15+ `*PROT` YES | sub-96, safer rung | 0.985 | 0.95 | admit **if** Star C's unit is free. If row 3 had been the plan, switching to the safer rung of the same player is allowed. Dropping to a *tighter* rung is never allowed (V-6) |
| 5 | NHL game G1 total NO Over 8.5 | booster | 0.91 | — | admit (I-2) after the goalie check; uses G1's tail slot (E-2) |
| 6 | NHL game G1 total NO Over 9.5 | booster | 0.95 | — | **veto** E-2 (second tail leg in G1) |
| 7 | NBA game G2 favourite ML YES | game line | 0.88 | — | admit (I-3) |
| 8 | NBA game G2 spread YES (fav −2.5) | game line | 0.86 | — | **veto** E-1 (same game-line cluster as row 7) |
| 9 | NCAAB favourite ML YES | — | 0.97 | — | **veto** V-4 |
| 10 | Star D REB 8+ unprotected YES | — | 0.92 | — | **veto** V-1 |

To reach 250x (ln M 5.52) the builder fills the remainder with admitted legs from distinct units: about 30–40 legs at 85–92¢ across 20+ games, plus 4–8 anchors. Pre-bet log: `ticket_keep_log` ≈ 0 (all admitted classes have r = 1, anchors r = 1). Had rows 3 and 9 been admitted, `ticket_keep_log` would be ln(0.877/0.94) + ln(r_NCAAB) ≈ −0.069 − 0.02 = −0.09, which is 9% of the ticket's win probability for two legs.

Stake: whatever Blaine specifies, in dollars, passed as `--stake` (for example `--stake 2.50` per ticket). It is never implied by units.

### 6.3 Kalshi 1000x, the same pool

ln M = 6.91 needs about 50 legs at 0.87, or 30 at 0.87 plus 30 at 0.93. Under E-1 and E-2, one slate rarely has 50 independent admitted units (CLA-748 [R]: clean supply was about 39x pooled; CLA-588 [R]: secure supply peaks around 08:50 PT). **Rule:** if the admitted independent supply's Σ(−ln ask) is below ln M, do not fill the gap with vetoed classes. Report "1000x infeasible clean on this slate" and offer the highest feasible rung instead. The audit shows why: filling 25% of 1000x with `*PROT` 90–96¢ legs (22 legs) multiplies P(win) by 0.22, from 0.10% to 0.022%.

### 6.4 Dabble 16-leg slip, NHL + NBA, Dec-type slate

- 16 legs, at most 2 per player, at most 4 per game (D-6). NHL legs are final only after the 2:30 PM PT goalie report (D-2).
- If the slate is NHL's first or second of the season, tag the NHL legs `SEASON_OPEN_2SLATE` (D-5). Do **not** drop or replace them because a trailing monitor fired (D-4: alarmed NHL slates ran −0.17 pp on 159 legs).
- P(16/16) = Π p_i. At a mean p of 0.85 that is 7.4%; at 0.80 it is 2.8%. Leg accuracy compounds, so swapping one 0.80 leg for an independent 0.85 leg raises P(16/16) by 6.25% relative.

### 6.5 Post-mortem of a lost ticket (template)

1. List missed legs with class, `p_hat`, `std_mid`, `prot_premium_c` and unit.
2. Compute `ticket_keep_log` at build time. If it is below −0.10, the loss is attributable to construction (vetoed classes), not variance.
3. For each `*PROT` miss, note whether it was 96+ (counts against `G1_WATCH_NBA96`, CLA-784) or sub-96 (should not exist live: a V-2 breach).
4. Dabble: attach D6b and the `SEASON_OPEN_2SLATE` tags, for annotation only.

---

## 7. Shadow-output schema

`cla811.prot_leg.v1`: one row per `*PROT` YES leg considered at build time.

```json
{"schema":"cla811.prot_leg.v1","asof":"2026-12-26T09:05:00-08:00","ticker":"KXNBAREBPROT-26DEC26INDUTA-INDIZUBAC40-6","sport":"nba","series":"REB","ask":0.99,"std_mid":0.91,"std_width_c":2,"prot_premium_c":8.0,"band":"96+","r_band":null,"p_hat_prot":0.91,"admit_live":true,"tags":["ANCHOR_THIN_STD"],"rule_version":"R811-1/R811-3"}
```

`cla811.ticket_keep.v1`: one row per candidate ticket.

```json
{"schema":"cla811.ticket_keep.v1","asof":"2026-12-26T09:05:00-08:00","label":"D26W1","rung":250,"legs":44,"sum_neg_ln_ask":5.53,"ticket_keep_log":-0.004,"n_prot_lt96":0,"n_anchor_thin_std":1,"units":44,"max_reuse_in_wave":2,"tags":[]}
```

`cla811.dabble_tag.v1`: post-mortem.

```json
{"schema":"cla811.dabble_tag.v1","slate":"2026-10-29","league":"nhl","legs_on_slip":5,"season_slate_index":2,"tags":["SEASON_OPEN_2SLATE"],"d6b_flag":false,"use":"postmortem_only"}
```

(The example rows are illustrative. The first uses a real Dec 26 leg's ask and standard mid; the ticket and Dabble rows show the fields only.)

---

## 8. Prototype (Python, unexecuted specification)

```python
import math
from collections import defaultdict

ALPHA = 100
BANDS = ((0.85, 0.90), (0.90, 0.96))

def band_of(ask):
    for lo, hi in BANDS:
        if lo <= ask < hi:
            return (lo, hi)
    return None

def r_band(prot_legs, asof, sport="nba"):
    """prot_legs: unique *PROT YES legs {sp, d, a, y}. Fit on d < asof only. NFL inherits NBA."""
    src = "nba"  # NFL has < 100 legs; inherit (PRIOR_INHERITED_FLOOR)
    out = {}
    for b in BANDS:
        rows = [x for x in prot_legs if x["sp"] == src and x["d"] < asof and b[0] <= x["a"] < b[1]]
        out[b] = (sum(x["y"] for x in rows) + ALPHA) / (sum(x["a"] for x in rows) + ALPHA)
    tags = ["PRIOR_INHERITED_FLOOR"] if sport != "nba" else []
    return out, tags

def p_hat_prot(ask, std_mid, rb):
    b = band_of(ask)
    if b is None:                  # 96+ anchors (or < 85c): no prior, score at the ask
        return ask
    base = ask * rb[b]
    if std_mid is None:
        return base
    return min(base, std_mid)

def leg_tags(leg):
    t = []
    if leg["prot"] and leg["ask"] >= 0.96 and leg.get("std_mid") is not None and leg["std_mid"] < 0.93:
        t.append("ANCHOR_THIN_STD")
    if leg["sport"] == "ncaaf" and leg["cls"] == "LINE" and 0.90 <= leg["ask"] < 0.95:
        t.append("NCAAF_LINE_SOFT")
    return t

def live_veto(leg):
    """Standing rules only (LIVE). Returns a reason or None."""
    if leg["sport"] not in {"nba", "nfl", "nhl", "ncaaf", "mlb"}:
        return "SPORT"                         # NCAAB barred live; non-core sports never
    if leg["cls"] == "PLAYER_YES" and not leg["prot"]:
        return "V1_UNPROT_YES"
    if leg["prot"] and leg["side"] == "yes" and leg["ask"] < 0.96:
        return "V2_PROT_LT96"
    if leg["cls"] == "PLAYER_NO":
        return "V3_NO_CEILING"
    if leg["ask"] < 0.85:
        return "V5_ASK_LT85"
    return None

def unit_of(leg):
    return ("P", leg["player_id"]) if leg.get("player_id") else ("G", leg["game"])

def build_check(legs, rung, rb):
    """Shadow audit of a candidate ticket. Never modifies the ticket."""
    seen, tail_games, rows = set(), set(), []
    keep_log, need = 0.0, math.log(rung)
    for leg in legs:
        reason = live_veto(leg)
        u = unit_of(leg)
        if reason is None and u in seen:
            reason = "E1_UNIT"
        if reason is None and leg["cls"] == "TAIL" and leg["game"] in tail_games:
            reason = "E2_TAIL_PER_GAME"
        p = p_hat_prot(leg["ask"], leg.get("std_mid"), rb) if leg["prot"] else leg.get("mid", leg["ask"])
        keep_log += math.log(max(p, 1e-6) / leg["ask"])
        if reason is None:
            seen.add(u)
            if leg["cls"] == "TAIL":
                tail_games.add(leg["game"])
        rows.append({"ticker": leg["ticker"], "veto": reason, "p_hat": p, "tags": leg_tags(leg)})
    supply = sum(-math.log(l["ask"]) for l, r in zip(legs, rows) if r["veto"] is None)
    return {"rung": rung, "ticket_keep_log": keep_log, "clean_supply_lnM": supply,
            "feasible_clean": supply >= need, "legs": rows,
            "tags": (["KEEP_LT_090"] if keep_log < -0.10 else [])}

def season_open_tag(league_slates_so_far):
    return ["SEASON_OPEN_2SLATE"] if league_slates_so_far < 2 else []
```

`p_hat_prot` has three cases: `min(ask·r_band, std_mid)` for 85–96¢ legs with a standard mid, `ask·r_band` without one, and `ask` for 96+ anchors. A port should test all three against the X1/X2 rows in `CLA-811_scripts/p811.jsonl`. The jq programs in `CLA-811_scripts/README.md` are the reference implementation.

---

## 9. Red team (Maya) and multiple-testing ledger

1. **Same dates again.** The 544-leg mid panel covers Dec 21–26, the same NBA `*PROT` dates CLA-784 used. X1 is a mechanism split (ask = mid + premium), not a replication. The −1.86 pp residual against the mid is not significant (z −0.97), and the claim "about 57% of the gap is the premium" rests on the same 33 games.
2. **Join validity.** `std_mid` comes from CLA-792's series-stripping join. Some 98.5¢+ PROT asks sit 12–14¢ above their standard mid (for example an AST 2+ at 0.99 against 0.845). That is either a stale tracker quote, a thin PROT book posting a placeholder ask, or a rung mismatch. I did not audit the join leg by leg. The 85–96¢ conclusions use mean premiums of 2–3¢ and are robust to a few bad rows. The 96+ "out-hits its mid" observation is **not** robust to them.
3. **Walk-forward depth.** X2 has 4 test dates (one with 6 legs). X3 has 6, and Dec 21 is effectively training-free (r ≈ 1.01). The band-split t −2.51 is driven by Dec 23–26. Neither is a forward confirmation.
4. **Clustering.** X4's date-clustered z has fewer than 1.5 expected wins per slate. It shows that the CLA-784 direction does not depend on the independence assumption. It is not an exact test.
5. **CUSUM scope.** X5 has one league with a regime (NHL) and one regime episode (period A). The conclusion "trailing detectors cannot trim" rests on the structure (the loss is in the first two slates), and that is a single season-opening event.
6. **Keep ratios.** X7 is pooled and in-sample. Values above 1 are noise. Only the `*PROT` 90–96¢ keep (0.09) has a stable sign across CLA-757, CLA-784 and this pass.
7. **Ledger.**

| Test | Looks |
|---|---:|
| X1 (5 ask + 5 mid + 3 width + 1 pooled, × ask/mid) | 28 |
| X1b (7 rules) | 7 |
| X2 (4 predictors) | 4 |
| X3 (6 variants) | 6 |
| X4 (4 groups × 3 z) | 12 |
| X5 (12 configurations) | 12 |
| X6 (9 cells) | 9 |
| X7 (17 cells, descriptive) | 17 |
| X8 (7 cuts × 2 references) | 14 |
| **Total (this pass)** | **≈ 109** |
| Family (CLA-757 + CLA-784 + CLA-811) | ≈ 531 |

The two-sided 5% Bonferroni bar is |z| ≈ 3.50 for this pass and about 3.90 for the family. The largest non-degenerate statistic is t −2.51 (X3 band split), and zero-miss cells are degenerate by construction. **Nothing is promoted.**

### Promotion criteria (forward, untouched dates after Backtest 05; each needs a ledger entry, a single-contract paper test, and Blaine's yes)

| Rule | Promote when |
|---|---|
| R811-1 `p_hat_prot = min(ask·r_band, std_mid)` (post-mortem reference) | 20 forward NBA `*PROT` dates in which `p_hat_prot` beats the ask on Brier with a per-date t ≤ −3, and the join audited leg by leg on 100 legs. It never relaxes V-2 |
| R811-2 band-split ratio, α = 100 | Same bar against the flat R784-2 ratio. Also requires the 85–90¢ band ratio to stay within ±0.03 of its value at promotion over 10 more dates |
| R811-3 `ANCHOR_THIN_STD` | Stays a watch tag. It becomes a veto only if tagged anchors record a miss rate ≥ 3× the untagged anchors over 150 forward anchors (both counted in G1_WATCH_NBA96) |
| R811-4 keep ledger, threshold −0.10 | Audit-only. It needs no promotion to log. A blocking use needs Blaine's sign-off |
| D-5 `SEASON_OPEN_2SLATE` | Post-mortem only. A pre-slate use (for example a lower NHL leg count in a league's first two slates) needs two more season openings, in two leagues, each showing ≤ −10 pp at z ≤ −2 |
| Any change to the 96¢ anchor rule | Unchanged from CLA-784: 150 forward anchors, Wilson LB ≥ 0.96, and Blaine's sign-off |
| Mirror (game lines 95+ in NBA/NHL/NFL/MLB) | 300 tight legs, hit − mid ≥ +1.5 pp at t ≥ 3 |

---

## 10. Sora: exploration notes (for `research/alpha_scanner/EXPLORATION_LOG.md`; not appended by this worker)

- **The protected premium as a price, not a probability.** The PROT ask runs about 2.5¢ over the standard mid at 85–96¢ and buys no hit rate (X1, X8). Hypothesis for Maya: the premium is a fixed charge for the void protection. If so, it should scale with each player's pre-game void risk (DTD status, back-to-back) and not with the rung. Test on the first forward slates once tracker PROT books are logged: regress the premium on CLA-557's DTD flag [R] and the rung.
- **Season-opening prior instead of detectors.** Every trailing detector (D6, D6b, CUSUM) lags because the NHL Dabble loss sat in the first two slates. A hazard framing: P(league `p` is miscalibrated) is highest at season open and decays. MLB Opening Day 2027 is the next independent test, so freeze `cla811.dabble_tag.v1` before then.
- **Points `*PROT` versus rebounds `*PROT`.** Points floors miss most (−5.4 pp against the mid), while rebounds are calibrated against the mid and dominate the 96+ anchors. A mechanism guess: points floors fail on blowout-minute cuts, while rebounds accrue earlier in the game. That is testable with CLA-529's NBA window extracts [R].
- **Dead end:** a standard-mid admission gate for anchors (mid ≥ 0.93) does no better than the ask ≥ 96 rule (37 against 42 legs, no tighter bound).

---

## 11. Files

`CLA-811_scripts/`:

| File | What |
|---|---|
| `p811.jsonl` | 722 unique placed `*PROT` YES legs with standard-series mid and width (NBA 544 with a mid) |
| `x1_prot_vs_stdmid.json` | X1 |
| `x1b_anchor_rules.json` | X1b |
| `x2_prot_predictor_wf.json` | X2 |
| `x3_prior_variants_wf.json` | X3 |
| `x4_ticket_date_cluster.json` | X4 |
| `x5_dabble_cusum.jsonl` | X5 |
| `x7_class_keep.jsonl` | X7 |
| `x8_series_premium.json` | X8 |
| `README.md` | Every program, inline jq as run (X6 and the ladder arithmetic are printed, not saved) |
