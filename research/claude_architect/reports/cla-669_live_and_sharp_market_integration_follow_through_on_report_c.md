# CLA-669: Live and sharp-market integration follow-through on CLA-636 (booster-leg counts)

**Worker:** Claude Architect, worker 5. **Run:** 2026-12-28, 06:50 to about 07:20 PT. **Mode:** research, spec and prototype only. No bets, no RFQs, no production edits, no SQLite database opened. Dec 27+ results stay sealed: every pass filters to slates that started before Dec 27.
**Parent report:** `cla-636_live_and_sharp_market_integration_2_booster_leg_counts.md` (CLA-636).
**Scripts and outputs:** `research/claude_architect/reports/CLA-669_scripts/`. The `README.md` there holds every jq program verbatim.
- `desk_check_cla636_py.md` is a line-by-line review of the CLA-636 prototype.
- `cla669_booster_count_v21.py` is the corrected stdlib prototype. It has **not been executed**.

**Runner note:** `python3 -c` needed approval and was not used. Every number below comes from inline `jq` over sibling JSONL extracts (CLA-638 `path.jsonl` and `j638.jsonl`, CLA-643 `nc643.jsonl`). The Python is a port of the spec.

---

## 0. Verdict

**SHADOW. Keep "count on the fresh mid" and drop CLA-636's steam-lag DROP rule. Fix the prototype's ten fail-open paths before any shadow wiring. Nothing is promotable.**

1. **CLA-636's main claim survives on real Kalshi legs, but only in direction.** CLA-636's significant cells came from synthetic MLB legs priced off sportsbook lines. Here the count replay is re-run on 27,844 graded Kalshi tracker legs (NBA, NHL and NCAAB, Dec 3–26): one leg per game, the top K games per date, and the ticket rebuilt at the first quote, at T−3h and at the last pre-tip quote.
   - On NBA+NHL tickets ("core"), building on the last mid cut misses per ticket in every K: −0.06 (K = 3, SE 0.11), −0.15 (K = 5, SE 0.15), −0.27 (K = 8, SE 0.20) and −0.75 (K = 12, SE 0.25, **8 dates only**).
   - Across all 20 sport × K cells, 14 favour the fresh build, 5 tie and 1 goes the other way.
   - Nothing reaches t ≥ 3.0 with at least 10 dates.
2. **The stale count overfills, and this is the cleanest replication.** Under a budget rule (add the safest independent leg until ∏p would fall below a target), the stale build's predicted clean rate overstated the realised rate. The fresh build was calibrated.

   | Core NBA+NHL, 18 dates | Stale: realised − predicted clean (SE) | Fresh: realised − predicted clean (SE) |
   |---|---|---|
   | Target 0.75 | −0.188 (0.116) | −0.021 (0.101) |
   | Target 0.60 | **−0.265 (0.114)** | −0.092 (0.118) |

   This matches CLA-636's NBA K = 8 finding: 0.36 predicted against 0.53 realised.
3. **CLA-636's G3 DROP rule does not work. Remove it.** The rule dropped a booster when the sharp line fell 2 pp or more and Kalshi did not follow (`lag_gap ≤ −0.02`).
   - On 3,316 NCAAB total booster legs joined to the DraftKings open and close, the legs it would drop hit **+0.5 pp over their last Kalshi mid** (SE 1.7, 567 legs, 281 games).
   - That holds even though the DK close is look-ahead relative to the last Kalshi quote.
   - The legs where *Kalshi itself* fell at least as much as DK did worse: −5.6 pp (SE 4.3, 167 legs).
   - So the signal is the Kalshi move, not the lag.
4. **The NCAAB down-drift veto holds in both halves. It stays Dabble-only and shadow.**
   - NCAAB booster-band legs whose Kalshi mid fell 2c or more from first to last quote hit 4.7 pp under the last mid (SE 2.8, 263 legs). Every other NCAAB leg sat at +0.2 (SE 0.5, 6,303 legs).
   - Chronological halves: H1 (Dec 3–13) −3.4 (SE 3.2), H2 (Dec 14–23) −6.9 (SE 5.0).
   - When tickets are built from the top of the pool the veto never binds. In all 11 replay rows (three groups, K = 5 to 16), the misses and predicted misses with and without the veto were identical. It matters only for Dabble slips that dig into NCAAB legs below the top of the pool.
5. **Refreshing barely changes leg-level Brier. The count gain comes from the 5–15% of legs that move.**
   - For legs screened tight at the first quote, Brier at first, T−3h and last mid is .0796 / .0797 / .0794 for NBA prop NO (2,865 legs) and .0547 / .0542 / .0544 for NCAAB line NO (657).
   - Swapped legs carry the effect. Legs the stale K = 8 core build would include but the fresh build drops hit **92.3%**, against a stale mid of 95.9 (78 legs, SE 3.0). Legs the fresh build adds instead hit **97.4%** against 95.9 (78 legs, SE 1.8).
6. **News and quiet moves are priced at the last mid in the booster band.**
   - NBA legs whose own injury label changed between the first and last quote (74 legs) are calibrated at the last mid.
   - Quiet down-moves (2c or more, no label change) are calibrated too: NBA −0.6 (SE 1.6, n 335) and NHL +0.4 (SE 1.9, n 321).
   - CLA-653's "no-news down-move" lead does not replicate on booster-band legs. The news freeze (G2) stays a hold-and-requote process gate, not an edge.
7. **Do not apply the 0.97 cap to mids.** NCAAB booster legs at a last mid of 95–97c hit **+1.3 pp over the mid** (SE 0.4, 1,606 legs, 617 games). The mid *understates* the extreme tail there, which is the opposite of CLA-636's residual-CDF trap. The cap stays on model-only and CDF-only probabilities.
8. **The CLA-636 prototype is not safe to wire as written.** The fork desk-check found 25 defects: 2 crashes, 16 wrong decisions (10 of which fail open) and 7 cosmetic. The worst:
   - NCAAB is blocked only for the exact label `ncaab`, while the house extract uses `cbb`.
   - Unprotected YES props pass, because `is_prop` requires a class starting with `prop`.
   - There is no player NO ceiling check, and the selftest KEEPs one.
   - A missing book stamp makes every non-*PROT booster REFRESH forever, then silently drop. CLA-643 found no book stamp on 171 of 171 pool legs.

   `cla669_booster_count_v21.py` fixes all of these. It is unexecuted.
9. **Production observations, re-checked read-only at 06:56 PT Dec 28 (unchanged since CLA-636):**
   - `research/live_snipe/prewarm_pool.py:577` still defaults `prop_max_age_min=720.0`, and `:615` filters prop sharp numbers on it.
   - `research/live_snipe/tail_total_boosters.py:570–605` (`load_consensus_totals`) still reads the last 12 snapshot files from ±1 day and never compares snapshot time with the current time.
   - Nothing was edited. These are proposals for Blaine.

**Dollars (illustrative, not a forecast).** Take a $2.50 core ticket built to a predicted 0.80 clean rate (target 0.75; mean predicted clean 0.799 stale, 0.798 fresh) and priced at fair value, so it pays about $3.13.
- Stale build: realised clean 0.611, an expected return of about **$1.91**.
- Fresh build: realised clean 0.778, about **$2.43**.
- The difference is about $0.52 per $2.50 ticket in hit probability. Posted asks still leave no positive EV (CLA-305, CLA-357), so this is a hit-rate and calibration gain, not quote EV.

---

## 1. What CLA-636 left open, and what this run tests

| CLA-636 open item | Source in CLA-636 | Test here | Section |
|---|---|---|---|
| Refresh gain measured on synthetic MLB legs only | §3.2, Maya 1, 3 | Count replay on real Kalshi tracker legs, NBA/NHL/NCAAB | §3.1 |
| "Refresh" meant refreshing at the close | Maya 2 | Policies at first quote, T−3h and last pre-tip quote (median 60 min before the start) | §3.1 |
| Stale count overfills (NBA K = 8: 0.36 vs 0.53) | §3.2 finding 2 | Budget-rule replay with paired SE | §3.2 |
| Where the count gain comes from | §3.2 finding 1 | Swap-leg decomposition plus leg-level Brier at three times | §3.3 |
| G3 DROP when the sharp line moved and Kalshi lagged | §4.2 G3 | NCAAB totals with DK open/close plus Kalshi first/last mid | §3.4 |
| NCAAB spread NO drift under-reaction | §3.3 | Chronological halves, every NCAAB class, Dabble-16 replay | §3.5 |
| G2 news freeze | §4.2 G2 | Own-label change and quiet moves, at the last mid | §3.6 |
| 0.97 cap on fresh p | §3.2 finding 3 | Last-mid calibration by price band | §3.1b |
| Unexecuted prototype | §4.5 | Fork desk-check, then a corrected port | §3.7, §4.5 |
| Production staleness gaps | §3.7 | Re-read the same lines | §0 item 9 |

---

## 2. Data, timing and leakage controls

**Sports.** NBA, NHL and NCAAB carry tracker quote paths. NFL, NCAAF and MLB have none in December, so their CLA-636 results (synthetic legs, MLB 2021–26) are not re-tested here, and this is stated wherever it matters. No other sport is used. NCAAB results are for research and Dabble. Kalshi tickets keep excluding NCAAB.

| Input | Rows used | Window | What it gives |
|---|---|---|---|
| CLA-638 `path.jsonl` | 32,773 tracker legs | starts Dec 3–26 | First quote (F), last quote at least 180 min before the start (E, "T−3h"), last pre-tip quote (L): ask, bid, width, minutes before the start, injury label at F and L |
| CLA-638 `j638.jsonl` | 32,368 graded legs | same | Outcome `y`, series, side, Kalshi event code, date |
| Join → `CLA-669_scripts/q669.jsonl` | **27,844** legs (NBA 11,603, NCAAB 14,090, NHL 2,151) with F, E and L quotes and an outcome | Dec 3–26 | Main panel |
| CLA-643 `nc643.jsonl` | 7,246 NCAAB total legs; 3,316 in the booster band | Dec 3–23 | Kalshi first/last mid plus DK open/close total and the final total |

**Timing.** At the median leg, the first quote is 1,190 min (about 20 h) before the start, E is 262 min before, and L is 60 min before. The median first-quote width is 7c, and only quotes 5c wide or less count as tight.

**Leakage controls.**
- Every policy p is a quote taken before the start. The outcome is used only as the label.
- **L is the last quote before the start**, not the close. That answers CLA-636's Maya point 2: L is roughly when the spec places tickets (T−90 to T−30 min).
- Calibration by lead time (§3.1b) shows no sign of in-play contamination of L. NBA legs at 95c+ hit 95.7% against a 95.9 mid, and legs quoted under 30 min before the start sit at −0.2 pp.
- The DK close in §3.4 comes *after* the last Kalshi quote (median 50 min). That gives the DROP rule a look-ahead advantage, and it still fails.
- Splits are chronological: H1 is Dec 3–13 and H2 is Dec 14–26 (NCAAB ends Dec 23). No parameter is fitted, so every rule is tested as stated in CLA-636. Standard errors are clustered by game for legs and by date for tickets.

---

## 3. Results

### 3.1 Count replay on real Kalshi legs (P2)

For each sport group and date:
- Each game contributes its safest leg with policy mid in 0.85–0.97 and width ≤ 5c at the policy time.
- The top K games by that mid form the ticket. Legs come from distinct games.

The policies are S (first quote), E (T−3h), L (last pre-tip) and V (S plus a veto of legs whose mid fell 2c or more from F to L, no re-rank). A date counts only when all four policies fill K. "Pred" is Σ(1 − p) at the policy's own p.

| Group | K | Dates | S clean | S miss (pred) | E clean | E miss | L clean | L miss (pred) | ΔL − S (SE) | ΔE − S (SE) | ΔV − S (SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| core NBA+NHL | 3 | 16 | .750 | .250 (.108) | .938 | .063 | .813 | .188 (.107) | −0.063 (0.111) | −0.188 (0.101) | 0.000 |
| core | 5 | 13 | .769 | .231 (.180) | .923 | .077 | .923 | .077 (.181) | −0.154 (0.154) | −0.154 (0.154) | +0.077 (0.077) |
| core | 8 | 11 | .545 | .545 (.315) | .636 | .455 | .727 | .273 (.315) | −0.273 (0.195) | −0.091 (0.285) | −0.091 (0.163) |
| core | 12 | 8 | .250 | 1.375 (.539) | .375 | .875 | .375 | .625 (.501) | **−0.750 (0.250)** | −0.500 (0.500) | −0.250 (0.164) |
| NBA | 3 | 11 | .818 | .182 (.095) | 1.000 | .000 | .818 | .182 (.094) | 0.000 (0.135) | −0.182 (0.122) | 0 |
| NBA | 5 | 7 | 1.000 | .000 (.154) | .857 | .143 | 1.000 | .000 (.157) | 0 | +0.143 (0.143) | 0 |
| NBA | 8 | 5 | .800 | .200 (.253) | .600 | .600 | 1.000 | .000 (.250) | −0.200 (0.200) | +0.400 (0.400) | 0 |
| NHL | 3 | 12 | .583 | .417 (.162) | .750 | .250 | .750 | .250 (.167) | −0.167 (0.112) | −0.167 (0.112) | −0.083 (0.083) |
| NHL | 5 | 8 | .500 | .750 (.267) | .625 | .375 | .625 | .375 (.266) | −0.375 (0.183) | −0.375 (0.183) | −0.250 (0.164) |
| NHL | 8 | 7 | .571 | .714 (.483) | .714 | .429 | .571 | .571 (.455) | −0.143 (0.143) | −0.286 (0.184) | −0.143 (0.143) |
| NCAAB | 3 | 19 | 1.000 | .000 (.103) | .947 | .053 | 1.000 | .000 (.097) | 0 | +0.053 (0.053) | 0 |
| NCAAB | 5 | 16 | .875 | .125 (.168) | .938 | .125 | 1.000 | .000 (.151) | −0.125 (0.085) | 0.000 (0.158) | 0 |
| NCAAB | 8 | 15 | .800 | .200 (.334) | .867 | .200 | 1.000 | .000 (.240) | −0.200 (0.107) | 0.000 (0.169) | 0 |
| NCAAB | 12 | 10 | .900 | .100 (.436) | .800 | .300 | .700 | .300 (.362) | +0.200 (0.133) | +0.200 (0.249) | 0 |
| NCAAB | 16 | 9 | .778 | .222 (.601) | .778 | .333 | .778 | .222 (.488) | 0.000 (0.236) | +0.111 (0.200) | −0.111 (0.111) |
| all three | 5 | 20 | .800 | .200 (.164) | .900 | .150 | 1.000 | .000 (.151) | −0.200 (0.092) | −0.050 (0.153) | +0.050 (0.050) |
| all three | 8 | 19 | .737 | .263 (.288) | .842 | .211 | 1.000 | .000 (.241) | **−0.263 (0.104)** | −0.053 (0.162) | +0.053 (0.053) |
| all three | 16 | 15 | .600 | .600 (.595) | .667 | .467 | .667 | .333 (.497) | −0.267 (0.284) | −0.133 (0.274) | −0.133 (0.091) |

The full output, including K = 3 and K = 12 for "all three", is `CLA-669_scripts/p2_count_replay.tsv`.

Reading:
1. **Direction matches CLA-636; strength does not.**
   - ΔL − S is negative in 14 of 20 cells, zero in 5, and positive in 1 (NCAAB K = 12, +0.20, SE 0.13).
   - The largest t values are core K = 12 at 3.0 (8 dates, which fails the 10-date floor) and all three at K = 8 at 2.5. With about 180 looks in this brief (§7), neither survives multiple-testing correction.
2. **Stale tickets miss more than their stale price says. Fresh tickets do not.**
   - Core K = 8: S realised 0.545 against 0.315 predicted; L realised 0.273 against 0.315.
   - NHL K = 5: S 0.750 against 0.267; L 0.375 against 0.266.
3. **T−3h is not enough.** E recovers part of the gain at small K (core K = 3 even beats L, −0.188 against −0.063, both within one SE), but not at K ≥ 8. Requote at submission, as CLA-638 found at the leg level (the T−3h mid is off in the direction of the later move).
4. **Veto-only adds nothing.** ΔV − S sits between −0.25 and +0.08 with no consistent sign. This replicates CLA-636 finding 2: the value is in re-ranking on fresh mids.
5. **The "all three" L columns at 1.000 clean are dominated by NCAAB spread NO at 97c:** 96 of 96 hit at L, and 79 of 79 at S (K = 8 pick-mix pass over all dates). That is the §3.1b price-cap effect, not a refresh effect. NCAAB is off Kalshi tickets, so treat the "all three" rows as Dabble evidence only.

**Robustness (P6, `p6_robust_dabble.tsv`).** Allowing S to use first quotes up to 10c wide adds dates but changes the NCAAB picture.

| Group | K | Dates | S10 miss (pred) | L miss (pred) | ΔL − S10 (SE) |
|---|---|---|---|---|---|
| core | 5 | 13 | .154 (.172) | .077 (.181) | −0.077 (0.137) |
| core | 8 | 11 | .455 (.290) | .273 (.315) | −0.182 (0.226) |
| core | 12 | 9 | 1.000 (.464) | .667 (.521) | −0.333 (0.236) |
| NCAAB | 12 | 14 | .071 (.440) | .286 (.366) | +0.214 (0.155) |
| NCAAB | 16 | 12 | .167 (.588) | .250 (.490) | +0.083 (0.193) |
| all three | 16 | 17 | .235 (.561) | .353 (.498) | +0.118 (0.169) |

- Core keeps its sign.
- In NCAAB, wide first quotes are biased low (CLA-643: wide first mids about 11 points under the hit rate), so the stale pick is *conservative*. It realised 0.071 misses against 0.440 predicted.
- In NCAAB, refresh therefore swaps under-priced legs for fairly priced ones and loses a little. That is a reason to **screen on tight quotes only** (width ≤ 5c), not a reason to stay stale.

### 3.1b Last-mid calibration in the booster band (P4)

Legs with last mid 0.85–0.97 and last width ≤ 5c. Hit − mid in pp, SE clustered by game.

| Sport | Legs | Games | Mid | Hit | Hit − mid (SE) | 95c+ band | Last quote under 30 min | Down 2c+ from first | Up 4c+ from first |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 5,073 | 93 | .904 | .909 | +0.5 (0.4) | −0.2 (0.7), n 628 | −0.2 (1.0), n 984 | −0.5 (1.6), n 339 | +2.1 (1.5), n 344 |
| NCAAB | 6,566 | 701 | .916 | .917 | 0.0 (0.5) | **+1.3 (0.4), n 1,606** | −0.7 (1.6), n 584 | **−4.7 (2.8), n 263** | +0.5 (0.7), n 2,678 |
| NHL | 977 | 101 | .898 | .906 | +0.8 (1.2) | +0.5 (3.8), n 26 | +7.4 (2.7), n 39 | +0.4 (1.9), n 321 | +9.1 (1.0), n 14 |

- The last mid is the leg probability in all three sports, as in CLA-097, CLA-274, CLA-638 and CLA-648.
- The NCAAB 95c+ cell shows that the mid *under*-states extreme tails there (z 3.3, the largest |z| in this brief, a descriptive calibration cell).
  - **Spec consequence:** cap only model-only or CDF-only p at 0.97, never a two-sided mid. That keeps CLA-636's trap fix without throwing away NCAAB tail legs for Dabble.
  - This cell is not promoted to a boost. It is one of about 36 calibration cells, and it is NCAAB.
- The NHL cells with n ≤ 39 are noise.

### 3.2 Budget rule: does a stale count overfill? (P3, P7)

The rule follows CLA-636 §4.3. One leg per game, sorted by policy p. Legs are added while the product of p stays at or above the target. "Pred clean" is that product.

| Group | Target | Dates | S legs | S realised − pred clean (SE) | S realised − pred misses (SE) | L legs | L realised − pred clean (SE) | L realised − pred misses (SE) | L − S clean (SE) |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 0.75 | 17 | 4.59 | −0.099 (0.108) | +0.087 (0.109) | 4.65 | −0.038 (0.094) | +0.026 (0.094) | +0.059 (0.135) |
| NBA | 0.60 | 17 | 5.41 | −0.132 (0.114) | +0.109 (0.116) | 5.47 | −0.016 (0.093) | −0.005 (0.094) | +0.118 (0.118) |
| NHL | 0.75 | 14 | 4.07 | −0.219 (0.133) | +0.342 (0.197) | 3.86 | −0.015 (0.111) | −0.003 (0.111) | +0.214 (0.114) |
| NHL | 0.60 | 14 | 5.43 | −0.143 (0.132) | +0.239 (0.191) | 5.79 | −0.059 (0.126) | +0.148 (0.192) | +0.071 (0.071) |
| **core** | 0.75 | 18 | 5.83 | **−0.188 (0.116)** | +0.167 (0.116) | 5.78 | −0.021 (0.101) | 0.000 (0.102) | +0.167 (0.146) |
| **core** | 0.60 | 18 | 8.11 | **−0.265 (0.114)** | **+0.320 (0.152)** | 8.33 | −0.092 (0.118) | +0.033 (0.120) | +0.167 (0.090) |

- In all six cells the stale count's realised-minus-predicted clean rate is negative, from −0.10 to −0.27.
- The fresh count's gap is between −0.02 and −0.09, and every fresh cell is within one SE of zero.
- The two builds use almost the same number of legs (5.83 against 5.78 at core 0.75). The fresh count does not win by placing fewer legs. It wins by putting *different* legs in the same slots, and by pricing them honestly.
- This is the number Blaine's floor and stake decisions rely on. A stale count tells him a ticket is a 0.80 shot when it plays like 0.61.

### 3.3 Where the gain comes from: swapped legs and leg-level Brier (P3b, P5)

**Swap decomposition at K = 8** (`p3b_swap.tsv`). Legs are pooled over dates. "Stale-only" legs are in S but not in L; "fresh-only" legs are in L but not in S. pF is the first-quote mid and pL the last.

| Group | Stale-only n | Hit | pF | pL | Hit − pL (SE) | Fresh-only n | Hit | pF | pL | Hit − pL (SE) |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 58 | .948 | .967 | .965 | −1.7 (2.9) | 58 | .983 | .957 | .968 | +1.5 (1.7) |
| NHL | 41 | .902 | .928 | .920 | −1.8 (4.6) | 41 | .951 | .920 | .936 | +1.5 (3.4) |
| core | 78 | **.923** | .959 | .954 | −3.1 (3.0) | 78 | **.974** | .946 | .959 | +1.5 (1.8) |
| NCAAB | 111 | .973 | .956 | .960 | +1.3 (1.5) | 128 | .992 | **.847** | .970 | +2.2 (0.8) |

- In core, the swapped legs differ by 5.1 pp in hit rate (z ≈ 1.5). Most of the swap is a small re-rank: stale-only legs drifted only 0.5c on average. A few big drops carry the misses.
- In NCAAB, refresh mostly adds legs that **rose into the band** (first mid .847, last .970) and hit 99.2%. That is the BOOST direction. It is measured here on Kalshi's own move, not on a sharp-versus-Kalshi lag (§3.4).

**Leg-level Brier for legs tight and in band at the first quote** (`P5` in the README). These legs have p in 0.85–0.97 and width ≤ 5c at F.

| Family | Legs | Games | Brier F | Brier E | Brier L | H1 → H2 hit − pL |
|---|---|---|---|---|---|---|
| NBA prop NO | 2,865 | 93 | .0796 | .0797 | .0794 | −0.0 / +0.8 |
| NBA prop YES | 1,082 | 90 | .1025 | .1022 | .1024 | −1.6 / −1.2 |
| NCAAB line NO | 657 | 284 | .0547 | .0542 | .0544 | −0.0 / +1.8 |
| NCAAB line YES | 382 | 225 | .0679 | .0669 | .0667 | +1.2 / +0.7 |
| NHL prop NO | 549 | 94 | .0841 | .0844 | .0846 | −0.1 / +5.2 |

At leg level refresh is almost free and almost worthless: most legs never move. A K-leg ticket needs every leg to hit, so the few that do move dominate the ticket. The rule must therefore be "requote every leg at submission", not "refresh the ones that look stale".

### 3.4 G3 test: the sharp line moved and Kalshi lagged (P8, NCAAB totals)

Source: CLA-643 `nc643.jsonl`, booster band (last mid 0.85–0.97, last width ≤ 5c), 3,316 legs.
- Leg probability from DK: a normal on the total, with SD **16.50** fitted to the final total minus the DK close over the sample games. For YES on "total ≥ k", p = 1 − Φ((k − 0.5 − total)/SD).
- d_sharp = p(DK close) − p(DK open) for our side; d_kal = last mid − first mid; lag_gap = d_sharp − d_kal.
- This SD comes from the same games it is applied to, but it only sets the move scale. Nothing is fitted to the outcome.

| Cell | Definition | Legs | Games | Last mid | Hit | Hit − last mid (SE) |
|---|---|---|---|---|---|---|
| DK against | d_sharp ≤ −0.02 | 734 | 318 | .891 | .883 | −0.9 (1.9) |
| DK flat | within ±0.02 | 1,931 | 491 | .914 | .914 | 0.0 (0.9) |
| DK for | d_sharp ≥ +0.02 | 651 | 315 | .904 | .917 | +1.4 (1.5) |
| **CLA-636 G3 DROP** | d_sharp ≤ −0.02 and lag_gap ≤ −0.02 | **567** | 281 | .894 | .899 | **+0.5 (1.7)** |
| Against, Kalshi followed | d_sharp ≤ −0.02 and lag_gap > −0.02 | 167 | 110 | .882 | .826 | −5.6 (4.3) |
| — of which YES side | | 72 | 48 | .890 | .750 | −14.0 (7.6) |
| — of which NO side | | 95 | 62 | .876 | .884 | +0.8 (4.4) |
| CLA-636 G3 BOOST | d_sharp ≥ +0.02 and lag_gap ≥ +0.02 | 140 | 90 | .899 | .921 | +2.3 (2.9) |
| Everything else | | 2,442 | 627 | .912 | .914 | +0.3 (0.8) |

Reading:
- **The DROP rule would have removed 17% of NCAAB booster-band totals that hit at their mid.** Under the G1 guardrail (G1 may drop at most 15% of boosters per slate), that alone would trip the alarm. The rule is removed in v2.1.
- When both books moved against the leg, it did worse than its already-lowered Kalshi mid. This is the same NCAAB down-drift under-reaction as §3.5, seen from the book side.
- The BOOST cell is positive but within one SE. It stays a tie-break tag in shadow only.
- **Scope.** This test is NCAAB totals only. The tracker logs no NBA/NHL team-market quotes (CLA-643). For NBA/NHL props, CLA-638 found DK open→close moves null at the last Kalshi mid. The DROP rule therefore has no supporting evidence in any core sport.

### 3.5 NCAAB Kalshi down-drift veto: chronological halves (P9)

Booster band at L, with DN2 = last mid − first mid ≤ −0.02.

| Class | H1 DN2 n, hit − pL (SE) | H2 DN2 n, hit − pL (SE) | Not DN2, H1 / H2 |
|---|---|---|---|
| Spread NO | 38, −7.3 (6.4) | 11, −15.8 (13.2) | +0.2 / −0.3 |
| Total YES | 42, −2.4 (6.4) | 37, **−17.8 (9.8)** | −1.2 / +0.1 |
| Total NO | 79, −1.9 (4.9) | 40, +0.7 (7.0) | +1.1 / +1.3 |
| Game YES | 5, −6.5 | 4, +12.8 | +0.9 / −0.9 |
| Spread YES | 0 | 7, +10.6 | +5.9 / −0.7 |
| **Pooled** | **164, −3.4 (3.2)** | **99, −6.9 (5.0)** | 6,303 legs, +0.2 (0.5) overall |

- The pooled sign holds in both halves (t ≈ 1.1 and 1.4; pooled t 1.7). The concentrated cells are spread NO, as in CLA-636 (−7.5), and total YES, which matches §3.4's YES-side "Kalshi followed" −14.0.
- Only 4% of NCAAB booster-band legs trip the veto (263 of 6,566).
- In the top-of-pool Dabble replay (P6, all three sports and NCAAB at K = 5, 8, 12 and 16), the veto changed **neither realised nor predicted misses in any of the 11 rows**, so in effect it removed no leg. DN2 legs never rank at the top.
- **Verdict:** keep as a shadow Dabble veto (`NCAAB_DN2`). It matters only when a 16-leg slate has to dig past the top of the NCAAB pool. Kalshi tickets exclude NCAAB anyway.

### 3.6 News and quiet moves at the last mid (P10)

Booster band at L. NEWS means the player's own ESPN label differs between the first and last quote. Of the 74 such NBA legs, the label changes were Day-To-Day → Not listed 40, Not listed → Day-To-Day 21, Questionable → Not listed 8 and Not listed → Questionable 5.

| Sport | Type | Move | Legs | Games | Hit − pL (SE) |
|---|---|---|---|---|---|
| NBA | NEWS | flat | 52 | 16 | +1.3 (4.4) |
| NBA | NEWS | up 2c+ | 18 | 10 | −0.9 (6.3) |
| NBA | NEWS | down 2c+ | 4 | 2 | 4 of 4 hit |
| NBA | quiet | down 2c+ | 335 | 81 | −0.6 (1.6) |
| NBA | quiet | flat | 3,654 | 93 | +0.6 (0.4) |
| NBA | quiet | up 2c+ | 1,010 | 92 | +0.3 (0.9) |
| NHL | quiet | down 2c+ | 321 | 81 | +0.4 (1.9) |
| NHL | quiet | up 2c+ | 36 | 21 | +7.3 (2.6) |

- News that reached the label before the last quote is priced, so the requote handles it.
- What a freeze protects against is news that lands *between* the requote and the fill: Kalshi lags ESPN by 10–20 min (CLA-114). That cannot be measured from tracker paths. It stays a process rule (hold 20 min, then requote at the new mid), with no claim of edge. CLA-643 found legs with news *after* placement hit 19 of 21 on team legs.
- **Teammate news** (a star scratched on the leg's team) is not in this panel. CLA-398 and CLA-654 found it priced at the mid at every timing. G2's teammate re-score is kept only as "re-score at the requoted mid".

### 3.7 Prototype desk-check (fork, `desk_check_cla636_py.md`)

The CLA-636 file was 420 lines as of 06:17 PT Dec 28. The fork traced all 32 selftest checks by hand: all should pass, and none covers a fail-open path.

| Severity | Count | Fail open |
|---|---|---|
| Crash | 2 (ISO `t_start` → `float`, L279; `int("Q4")`, L171) | 0 |
| Wrong decision | 16 | 10 |
| Cosmetic / audit | 7 | 0 |

How the standing rules fared in that code:

| Rule | CLA-636 prototype | v2.1 fix |
|---|---|---|
| NCAAB never on Kalshi | Blocked only for the label `ncaab` (L98); `cbb`, `ncaam`, `ncaamb` and `KXNCAAMB` tickers pass | Any of those labels or the ticker prefix → BLOCK |
| *PROT on every YES player prop | `is_prop` needs `cls.startswith("prop")` (L51–52), so `nba_prop_yes` passes unprotected | Prop if the class contains `prop` or the series is a player-prop series; *PROT if the series ends in PROT or the flag is set; unknown → BLOCK |
| No player NO ceilings | Absent; the selftest KEEPs a rebound NO (L343) | Kalshi player-prop NO → BLOCK; the test is flipped |
| Switch player, not a tighter rung | Caller flag only (L104) | Exposure ledger: if a safer rung of that player is capped, BLOCK every tighter rung |
| Protected Picks on | Not checked | `count_boosters` raises unless `ticket_meta.protected_picks is True` |
| One booster per game | Deduped on `game_unit` (L198, L220–222) | Deduped on the ticker event segment; missing → skip |
| Missing book stamp | REFRESH forever, then silently dropped (L111–116, L209) | `g1_status = NOT_EVALUATED`; count at `k_mid_now`; at most 2 refresh cycles |
| News with unknown age | Skips the freeze (L130–135) | Unknown age → FREEZE |
| Live phase | Flag only (L110, L161) | `live = flag or t_place ≥ t_start`; missing start → BLOCK |
| Anchor without a price | Budget becomes 0, so every booster is added (L197, L202–203) | Raise |

---

## 4. Specification: Booster Count v2.1-LS (changes against CLA-636 v1)

### 4.1 Feature definitions (new or changed)

The CLA-636 §4.1 definitions stand unless listed here.

| Feature | v2.1 definition | Change and evidence |
|---|---|---|
| `k_mid_first` | (ask + bid)/2 on the leg's side at the first tight (≤ 5c) quote of the day | New; needed by the NCAAB veto (§3.5) |
| `k_mid_now` | Same, from a requote ≤ 60 s before submit; width ≤ 5c pregame, ≤ 3c live | Unchanged |
| `d_kal_day` | `k_mid_now − k_mid_first` | New; the Kalshi move is the signal, not the sharp–Kalshi lag (§3.4) |
| `book_stamp_age_min` | Now minus the book's own `last_update` for the leg's market, not the cache-file age | Changed: CLA-635/650 showed the pool's `sharp_age_min` is the cache mtime |
| `g1_status` | PASS if the book stamp is ≤ 20 min (game) or ≤ 30 min (props); NOT_EVALUATED if absent; FAIL if older | New three-state field; NOT_EVALUATED never drops a leg |
| `p_fresh` | Pregame: `min(k_mid_now, s_p_now)` when `g1_status == PASS`, else `k_mid_now`. *PROT YES: `k_mid_now`. Model or CDF only: `min(p, 0.97)`. Live: `k_mid_now`. **Never cap a two-sided mid** | Changed (§3.1b: NCAAB 95c+ mids are +1.3 under the hit rate) |
| `is_ncaab` | Sport in {ncaab, cbb, ncaam, ncaamb} or ticker starts with `KXNCAAMB` | New (desk-check W1) |
| `is_player_prop`, `is_prot` | Series in the player-prop set (`KX…PTS/REB/AST/3PT/SOG/…`) or a class containing `prop`; `is_prot` = series ends in `PROT` or the flag is set | New (W2) |
| `live` | Flag set or `t_place ≥ t_start` (epoch or ISO) | Changed (W11; CLA-650/651) |

### 4.2 Gate order (per leg at `t_place`)

```
G0  STANDING RULES (hard, fail closed)
    ticket.protected_picks must be True, else raise
    is_ncaab and venue == kalshi                       -> BLOCK
    is_player_prop and side == yes and not is_prot     -> BLOCK
    is_player_prop and side == no and venue == kalshi  -> BLOCK   (no player NO ceiling traps)
    safer rung of same player at exposure cap          -> BLOCK tighter rung (switch player)
    event code missing                                 -> BLOCK
G1  FRESHNESS
    requote older than 60 s or width over 5c -> REQUOTE (max 2 cycles, then DROP "G1_requote")
    book stamp: PASS / NOT_EVALUATED / FAIL; FAIL -> REFRESH sharp (max 2 cycles) then NOT_EVALUATED
    tail-total booster (any total class): consensus age over 60 min or unknown -> BLOCK (fail closed)
    report per slate: share of boosters dropped by G1 (alarm if above 15%)
G2  NEWS
    news on either team, age unknown or under 20 min -> FREEZE every booster on that game
    after the freeze: REQUOTE, continue at the new mid; teammate *PROT floors re-scored only at the requoted mid
G3  STEAM (re-price only)
    p_fresh already uses k_mid_now; no DROP on lag_gap (CLA-636 rule removed, Section 3.4)
    venue == dabble and is_ncaab and d_kal_day <= -0.02 -> DROP "NCAAB_DN2" (shadow veto, Section 3.5)
    d_sharp >= +0.02 and d_kal_day >= +0.02 -> tag BOOST (tie-break only, shadow)
G4  LIVE (if live)
    missing t_start -> BLOCK; tape age <= 60 s, no score mismatch, width <= 3c, k_mid_now >= 0.90
    shadow vetoes: NBA spread period 4; NHL total period 1 (digits parsed from Q4/P1)
G5  FLOOR
    p_fresh >= max(requested floor, 0.85); *PROT YES >= 0.96 at k_mid_now
```

### 4.3 Count rule

The rule is unchanged from CLA-636 §4.3 apart from the input checks:

```
require every anchor has p_fresh (else raise); require ticket.protected_picks
target = Blaine's requested ticket hit probability, else prod(p_fresh(anchors)) * 0.75
for b in boosters sorted by (p_fresh desc, BOOST first, drag asc):
    skip if b.event already used, or ask missing, or e(b) = ln(p_fresh/ask)/ln(1/ask) < -0.14
    stop if prod(p_fresh) * b.p_fresh < target
    add b
report expected_misses_fresh = sum(1 - p_fresh)
report expected_misses_stale = sum(1 - k_mid_first)     # audit only
report predicted_clean = prod(p_fresh)
```

§3.2 is the evidence that the reported `predicted_clean` is honest only when it is computed from `p_fresh`. Use it as the shown ticket probability, never Σ(1 − ask) or the morning mid.

### 4.4 Timing protocol (Pacific time)

| When | Action | Evidence |
|---|---|---|
| Morning | Build the pool and record `k_mid_first` (tight quotes only), `s_p_sel` and the book stamp. **Do not size the count yet** | A stale count overstates clean rate by 0.19–0.27 (§3.2) |
| T−3h | Optional pre-screen only | E leaves most of the K ≥ 8 gain on the table (§3.1) |
| Injury window (NHL about 2:30 PM, NBA T−90 to T−30) | Requote every leg, run G0–G5, size the count | §3.1, §3.2 |
| T−30 min to start | Place; final requote ≤ 60 s before submit; G2 freeze waits up to 20 min, else switch to the next independent booster | CLA-114, CLA-636 §3.4 |
| Live | Additions only through G4, counted at the mid | CLA-636 §3.6, CLA-641, CLA-644 |
| After settlement | Post-mortem tags (§6) | |

**Dabble:** exactly 16 legs on 16 different games. Run G0–G3 against the Kalshi mirror (or a sharp mirror with `g1_status == PASS`) and apply `NCAAB_DN2`. Refill every dropped leg from another game so the slip always holds 16. Rank by `p_fresh`. On NHL slates finalise after the 2:30 PM goalie and injury reports. Blaine places Dabble slips himself.

On the measured Dabble-length replay (all three sports, K = 16, 15 dates), fresh ranking cut misses from 0.600 to 0.333 per slate (SE 0.284). That is not significant, but it is now measured rather than extrapolated as in CLA-636.

### 4.5 Prototype

`CLA-669_scripts/cla669_booster_count_v21.py` is stdlib only and has **not been executed**. It implements the §4.1 features, gates G0–G5 as in §4.2, `count_boosters` (§4.3), `dabble_fill16`, `shadow_row` (§6) and `--selftest`, with fixtures for every fail-closed path the desk-check found.

It reads pool rows as data and never calls Kalshi or the Odds API.

- **Size and tests.** 612 lines, with 62 selftest checks traced by hand. Tracing found one fixture bug, now fixed: rows are keyed by the full event code.
- **Desk-check coverage.** It addresses both crashes, all 16 wrong-decision defects and six of the seven audit items. The CLI has `--legs`, `--count` and `--dabble16` modes.

The port resolved these spec ambiguities:
1. A capped rung blocks itself and every tighter rung of that player. A capped player with an unknown rung blocks.
2. A sharp stamp that exists but is too old counts as missing: `NOT_EVALUATED`, the sharp number is ignored, and the leg counts at the Kalshi mid.
3. `NCAAB_DN2` with no first quote keeps the leg and tags it `ncaab_dn2_not_evaluated`. This is the one deliberate fail-open, because the veto is a shadow lead, not a standing rule.
4. Only Dabble legs may be priced off a model. A Kalshi leg with no fresh quote is requoted, then dropped after two cycles.
5. A missing start or placement time BLOCKs at G4. An unknown tape-mismatch flag or period drops a live leg.
6. Anchors go through the full gate, so fresh news on an anchor's game raises an error.
7. `expected_misses_stale` sums `1 − k_mid_sel` over anchors and boosters. Where the pool records both values, use `k_mid_first` (§4.3); the shadow row carries both.

To run it on a box that allows Python: `python3 research/claude_architect/reports/CLA-669_scripts/cla669_booster_count_v21.py --selftest`.

---

## 5. Impact by objective

| Objective | v2.1 effect | Evidence |
|---|---|---|
| **Protected star floors** (*PROT YES) | Counted at `k_mid_now`; floor 96c at the requoted mid; unprotected YES props and mislabelled classes now BLOCK instead of passing | NBA prop YES Brier flat F→L (.1025 → .1024); CLA-276/296 under-96c failures; desk-check W2 |
| **Right-tail breakouts** | Not a booster class. The only hook is the BOOST tie-break (Kalshi up 2c+ *and* book up). Shadow | NCAAB fresh-only legs that rose into the band hit 99.2% at a 97.0 mid (§3.3); NBA up 4c+ +2.1 (SE 1.5) |
| **Independent tail-total / spread boosters** | One per game by event code; consensus-age gate fail closed; CLA-636 lag DROP removed; requote at submit | DROP cell +0.5 (SE 1.7) on 567 NCAAB totals (§3.4) |
| **Dabble 16-leg accuracy** | Fresh ranking on tight quotes; NCAAB_DN2 shadow veto; strict refill to 16 distinct games | K = 16 replay −0.27 misses (SE 0.28); NCAAB DN2 −4.7 (SE 2.8), both halves negative |
| **Combo multiplier efficiency** | Drag computed at `p_fresh`; missing ask skips the leg; the shown clean probability is ∏`p_fresh` | Stale predicted clean off by −0.19 to −0.27; fresh within 0.02–0.09 (§3.2) |
| **Pre-bet audit** | Snapshot must hold `k_mid_first`, `k_mid_now`, requote age, `g1_status`, consensus age, news age, G-gate results, ∏`p_fresh` and ∏`k_mid_first` | Required for the forward test |
| **Post-mortem** | Tags in §6 add `NCAAB_DN2`; `STEAM_IGNORED` now keys on the Kalshi move | §3.4 and §3.5 |

---

## 6. Shadow output schema: `cla669.booster_count.v21`

One JSON line per candidate booster per placement attempt. The proposed path is `research/claude_architect/reports/CLA-669_scripts/shadow/`; nothing is wired. All `cla636.booster_live.v1` fields are kept, and these are added:

```json
{
  "schema": "cla669.booster_count.v21",
  "slate_date": "2026-12-29", "wave": "D29a", "venue": "kalshi", "protected_picks": true,
  "ticker": "KXNHLTOTAL-26DEC29AAABBB-10", "side": "no", "sport": "nhl", "event": "26DEC29AAABBB",
  "is_ncaab": false, "is_player_prop": false, "is_prot": false, "live": false,
  "k_mid_first": 0.915, "k_mid_now": 0.905, "k_width_now": 0.02, "requote_age_s": 35,
  "d_kal_day": -0.010, "book_stamp_age_min": null, "g1_status": "NOT_EVALUATED",
  "s_p_now": null, "cons_total_age_min": 14, "news_age_min": null, "refresh_cycles": 0,
  "p_fresh": 0.905, "p_cap_applied": false, "e_drag": -0.07,
  "gates": {"G0": "pass", "G1": "not_evaluated", "G2": "pass", "G3": "reprice", "G4": "na", "G5": "pass"},
  "g3_tag": null, "decision": "KEEP", "reasons": ["book stamp absent: counted at k_mid_now"],
  "count_rank": 3, "ticket_count_after": 6,
  "predicted_clean_fresh": 0.792, "predicted_clean_stale": 0.811,
  "expected_misses_fresh": 0.231, "expected_misses_stale": 0.207,
  "outcome": null,
  "post": {"k_mid_last_pregame": null, "post_drift": null, "tag": null}
}
```

`post.tag` values are assigned after settlement, first match wins:
1. `STEAM_IGNORED`: `d_kal_day ≤ −0.02` at placement and the leg was placed anyway.
2. `NCAAB_DN2`: a Dabble NCAAB leg that tripped the veto (shadow only).
3. `STEAM_AFTER`: last pregame mid − fill ask ≤ −0.03.
4. `NEWS`: news within 60 min of the start.
5. `LIVE_STATE`: an in-play fill, or tape age over 60 s.
6. `VARIANCE`: none of the above.

---

## 7. Promotion criteria and multiple testing

Promotion needs Blaine's explicit approval after he has seen the forward results. All of these are required:

1. **Forward shadow on at least 30 Kalshi slates** in the core sports (NBA, NHL, NFL, NCAAF; MLB from 2027), after Blaine opens the holdout. The test is the paired per-ticket miss difference between the fresh build (L) and the stale build (S) on the same candidate pools, clustered by slate. It must reach **t ≥ 3.0**, with both forward halves showing the same sign.
2. **Calibration.** On the fresh count, |realised − predicted clean| ≤ 0.05 per ticket at target 0.60–0.75, and |realised − Σ(1 − p_fresh)| ≤ 0.10 misses per ticket at K ≥ 8.
3. **Guardrails.**
   - G1 drops at most 15% of boosters per slate.
   - `NOT_EVALUATED` is reported as such, never as PASS.
   - Removing every NCAAB row does not flip the sign (CLA-486 trap).
4. **Single contracts first.** `p_fresh` against `k_mid_first` must be paper-tested on single legs before any ticket-level use.
5. **NCAAB_DN2** needs its own forward result: at least 150 DN2 legs on Dabble-eligible NCAAB slates, hit − last mid ≤ −3 pp with t ≥ 3.0. Until then it is shadow only.
6. **Logging first.** The tracker logs no NBA/NHL team-market quotes, and pool legs carry no book stamp (CLA-643). Both must be logged before the forward test can cover team-level boosters.

**Ledger.** About 180 looks across 10 programs (P1–P10). None is promoted. The ledger entry is `CLA-669_scripts/ledger_entry_cla669.json`.

The largest |z| values:

| Cell | z | Why it does not qualify |
|---|---|---|
| NCAAB 95c+ last-mid calibration | 3.3 | Descriptive cell, not a rule; it supports "do not cap mids" |
| Core K = 12, ΔL − S | 3.0 | 8 dates |
| All three, K = 8, ΔL − S | 2.5 | Below the bar |

A Bonferroni bar for 180 looks is about |z| ≥ 3.6, and nothing clears it.

---

## 8. Maya (red-team) review

1. **Tracker legs are mostly props.** The NBA and NHL rows are player props, which the booster definitions only partly cover: structural NO ceilings are booster-class, but Kalshi player NO ceilings are BLOCKed by the standing rule. The core replay shows that refresh-versus-stale behaves the same on these legs. It is not a measurement on the team-level NBA/NHL tails that real tickets use. Those need the logging in §7.6.
2. **Few dates.** Core cells run on 8 to 18 dates, so a single bad date moves a cell by 0.05 to 0.1. The consistency across cells is the evidence, not any one cell. The cells share dates and legs, so they are not independent.
3. **The "all three" rows are NCAAB-dominated, at the price cap.** The 100% L clean rates come from NCAAB spread NO at 97c, which hit 175 of 175 across both policies. Drop NCAAB and the core rows are what remains.
4. **The G3 test uses a crude leg probability.** It is a normal with a fixed SD of 16.5, and the DK close is after the last Kalshi quote. Both make the DROP rule look better than it would at placement, and it still fails.
5. **A wide first quote is a different instrument.** §3.1's robustness check shows that allowing 10c first quotes flips NCAAB at K ≥ 12. Every replay result depends on screening tight quotes only. That is part of the spec (`k_mid_first` = first *tight* quote), and it must be part of the forward test.
6. **The news panel covers only the player's own label.** Teammate-out and goalie news are not tested here. The freeze is a process rule.
7. **The prototype is unexecuted.** The desk-check found 25 defects in the earlier port. The v2.1 port was written against that list and also needs a real run before it can serve as a shadow monitor.

---

## 9. Sora (open exploration): three contrarian hypotheses

These are for `research/dreamer/CONTRARIAN_BACKLOG.md`. This worker writes only its report.

1. **The stale ticket probability is an option-pricing error.** A ticket priced off morning mids is like an option marked at an old implied volatility. The S miss excess (§3.2) should scale with the number of legs times the per-leg chance of a 2c+ move. Test: regress the per-date S realised-minus-predicted clean gap on Σ P(move) estimated from earlier dates' move rates by series. If it fits, the morning ticket probability can be shown honestly with a haircut *before* the requote, which helps Dabble when Blaine builds early.
2. **Tick-cap rents at the top of NCAAB ladders (Dabble only).** NCAAB mids at 95–97c under-state hits by 1.3 pp (§3.1b), and spread NO at 97c hit 175 of 175. Bid and ask cannot both sit above 99c, so near-certain rungs are priced at the cap. Test as single contracts: the deepest rung per game with mid ≥ 0.96 and width ≤ 2c, walk-forward by date. It stays research-only because NCAAB is off Kalshi tickets.
3. **Asymmetric reaction by side.** In NCAAB totals, YES legs where both books moved against them ran −14 pp at the mid (§3.4), while NO legs ran +0.8. Over-side money may be retail and under-side money sharp, or the reverse, so Kalshi may follow one direction faster. Test: split CLA-643 `nc643` by side and move direction, and compare against MLB synthetic legs (CLA-113) for the same asymmetry.

---

## 10. Devon: build list (proposals for Blaine; nothing is wired)

| # | Item | File (proposal) | Size |
|---|---|---|---|
| D1 | Log `k_mid_first` (first tight quote) for every pool leg, plus the book's `last_update` per leg | `prewarm_pool.py` pool writer | small |
| D2 | Compare the consensus-total snapshot time with now; fail closed beyond 60 min | `tail_total_boosters.load_consensus_totals` | small |
| D3 | Reduce `prop_max_age_min` from 720 toward 30, or mark older prop sharp numbers `NOT_EVALUATED` | `prewarm_pool.load_sharp_payloads` | small |
| D4 | Show ∏`p_fresh` from the submission requote as the ticket probability; never ∏ask or the morning mid | placer summary / pre-bet audit | small |
| D5 | Run `cla669_booster_count_v21.py --selftest`, then wire it as a shadow writer beside the placer dry-run | research only | medium |
| D6 | Track NBA/NHL team-market quotes in the forward tracker | tracker | medium |

---

## Appendix A: files in `CLA-669_scripts/`

| File | What it is |
|---|---|
| `q669.jsonl` | 27,844 graded tracker legs with F, E and L mids, widths, leads and injury labels (join of CLA-638 path + j638) |
| `p2_count_replay.tsv` | §3.1 fixed-K replay |
| `p3_swap_budget.tsv` | First budget pass (its swap columns had an aggregation bug, fixed in `p3b`) |
| `p3b_swap.tsv` | §3.3 swap decomposition |
| `p6_robust_dabble.tsv` | §3.1 robustness and the Dabble-16 veto replay |
| `p7_budget_se.tsv` | §3.2 budget rule with paired SE |
| `desk_check_cla636_py.md` | §3.7 defect list for the CLA-636 prototype |
| `cla669_booster_count_v21.py` | §4.5 corrected prototype (unexecuted) |
| `ledger_entry_cla669.json` | Multiple-testing ledger entry |
| `README.md` | Every jq program verbatim, with the inputs it reads |
