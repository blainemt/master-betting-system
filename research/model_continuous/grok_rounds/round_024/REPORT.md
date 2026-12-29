# Round 024 — where the big-band edge comes from (NHL assists NO split) + 10-seed CM/HY stability at real 500x/1000x
Paper only. Prereg: PREREG.md and round_023/HELDOUT_ADDENDUM_HY.md, committed 0e7750096 (Dec 16 12:33 AM PT) before any ticket was built. Code: run_r024.py (main seed 24, seeds 2401–2410). Output: results.txt, results.json, run.log; tickets.csv and seed_tickets.csv on disk, not committed. Exploratory (NOT preregistered, labeled as such): explore_shuffle_r024.py, explore_markup_corr_r024.py, explore_markup_sens_r024.py with their .txt outputs. Data: round_017/rows_exposed.csv (read-only), round_021/combos_markup.csv. Markup: round 021 fit, log M = 0.143 + 0.0097 × legs. No fetches, no orders, no sells, no messages. Blaine's 50x–1000x targets are an idea being tested, not a rule. A miss is a selection problem.

## Counterargument first
- **Everything is EXPOSED** (Oct 9 – Dec 14, 66 slates). Dec 15 NOT scored: no complete settled Dec 15 pool with placement asks on disk (rows_exposed.csv and daily/ end Dec 14). Nothing fetched.
- **The edge is same-game correlation, and the markup fit has never seen tickets like these.** Round 021's 236 fills include only 6 NHL fills inside 3 or fewer games, max 19 legs. HY 1000x tickets are about 58 legs across 1–3 games (about 19+ legs per game). A market maker who prices that correlation could take the whole edge. The real price of these tickets is the deciding unknown.
- **Hits are few and slate-clustered**: 2–8 hitting slates per seed at 1000x. Per-seed CI lower bounds clear 1 in only 5–7 of 10 seeds.
- Many splits and bands, no multiplicity correction. Legs are added in random order: this tests build rules, not player-level picks.

## 1. Leg level: assists legs do NOT beat their asks (CM pool, date-clustered 95% CI)
| legs | n | NO win | ask | R = wins / Σ ask |
|---|---|---|---|---|
| AST k=1 (all) | 1,252 | 80.6% | 84.2% | 0.957 [0.929, 0.987] (below asks) |
| AST k=1 .80–.84 | 842 | 80.2% | 81.4% | 0.984 [0.955, 1.016] |
| AST k=1 .92–.97 | 120 | 76.7% | 95.0% | 0.807 [0.709, 0.892] (worst cell) |
| AST k>=2 (all) | 4,834 | 90.7% | 92.4% | 0.982 [0.969, 0.995] (below asks) |
| AST k>=2 .88–.92 | 1,095 | 90.7% | 90.7% | 1.000 [0.980, 1.018] |
| AST k>=2 .80–.84 | 258 | 76.0% | 82.6% | 0.920 [0.856, 0.973] |
| high-alt NBA (all) | 7,851 | 87.6% | 89.3% | 0.981 [0.972, 0.989] |
| high-alt NHL pts (all) | 7,895 | 89.3% | 90.3% | 0.989 [0.979, 0.999] |
Assists minus high-alt, same ask band: −0.026 to +0.006, every CI includes 0 (all bands −0.008 [−0.018, +0.003]). H1a/H1b/H1c: every leg family is at or slightly below its asks. No leg family has its own edge.

## 2. Tickets (main seed 24, real post-markup prices)
| build | band | built (3-game) | legs | mix A-NBA / A-NHL / AST1 / AST2+ | hits (slates) | R_adj [CI] | $1 P&L [CI] |
|---|---|---|---|---|---|---|---|
| CM | 500x | .32 (.88) | 63.5 | 19 / 25 / 4.5 / 15 | 24 (10) | 2.41 [0.87, 4.23] | +$1.44 [−0.11, +3.26] |
| CM | 1000x | .24 (.69) | 70.8 | 18 / 30 / 5.5 / 18 | 9 (5) | 2.43 [0.54, 4.84] | +$1.35 [−0.48, +3.64] |
| HY | 250x | .48 (.99) | 42.9 | 14 / 17 / 4.2 / 8.1 | 65 (13) | 2.15 [0.85, 3.85] | +$1.15 [−0.15, +2.85] |
| HY | 500x | .36 (.95) | 49.4 | 17 / 18 / 4.8 / 9.2 | 34 (10) | 2.99 [0.96, 5.66] | +$1.97 [−0.04, +4.63] |
| HY | 1000x | .30 (.86) | 57.8 | 20 / 22 / 5.2 / 11 | 21 (11) | 4.45 [1.71, 8.04] | +$3.46 [+0.72, +7.05] |
| HYA (no assists) | 250x / 500x / 1000x | .23 / .14 / .08 | 44–55 | NBA-heavy | 10 / 2 / 1 | 0.68 / 0.45 / 0.82 | −$0.32 / −$0.55 / −$0.16 |
| HY1 (AST k=1 only) | 500x / 1000x | .25 / .16 | 49 / 55 | | 13 (7) / 7 (5) | 1.62 [0.48, 3.08] / 2.77 [0.45, 5.72] | +$0.65 / +$1.79 |
| HY2 (AST k>=2 only) | 500x / 1000x | .28 / .22 | 55 / 63 | | 19 (10) / 14 (7) | 2.10 [0.90, 3.66] / 4.02 [1.17, 7.86] | +$1.10 / +$2.98 [+0.16, +6.82] |

**Ticket splits: almost all hits are on NHL-heavy, assists-heavy tickets.**
| build band | NHL-heavy (>=50% NHL legs) | NBA-heavy | ratio [CI] |
|---|---|---|---|
| CM 250x | 46 hits, R 2.50 [0.98, 4.29] | 3 hits, 0.39 [0.00, 1.10] | 6.35 [1.70, 23.9] |
| CM 500x | 22 hits, 3.25 [1.02, 5.96] | 2 hits, 0.63 [0.00, 1.59] | 5.15 [1.15, 16.2] |
| CM 1000x | 9 hits, 3.26 [0.72, 6.46] | 0 hits | — |
| HY 250x | 59 hits, 2.80 [1.01, 5.08] | 6 hits, 0.65 [0.00, 1.64] | 4.30 [1.14, 12.7] |
| HY 500x | 32 hits, 4.33 [1.33, 8.39] | 2 hits, 0.50 [0.00, 1.27] | 8.63 [1.94, 26.8] |
| HY 1000x | 19 hits, 6.29 [2.18, 11.62] | 2 hits, 1.18 [0.00, 2.93] | 5.34 [1.43, 16.0] |
Assists share above vs at-or-below the median (about 30% of legs) tells the same story: CM 1000x 4.33 [1.10, 8.39] vs 0.54, HY 1000x 7.24 [2.11, 14.24] vs 1.69.

**Component survival on the same tickets (raw asks):** the assists part survives BELOW its asks (R_part 0.85–0.96, e.g. HY 1000x 0.93 [0.74, 1.11]); the high-alt part survives ABOVE (1.21–1.50, e.g. HY 500x 1.50 [0.80, 2.46]; HY2 500x 2.44 [1.30, 3.69]). Neither part beats its asks on its own legs; the ticket wins because the legs win *together*.

**Exploratory (not preregistered) within-game shuffle.** Shuffling NO outcomes across games within (date, series, ask band) keeps every leg's win rate and breaks only same-game co-movement. CM/HY R_adj falls from 2.4–4.5 to 0.14–0.39 (3 shuffles, 250x–1000x). **The edge is same-game correlation**: a quiet NHL game sinks points and assists for everyone, so a stack of NO legs from that game cashes together far more often than the product of the asks says. Assists matter because they add many extra correlated NHL legs per game. They don't matter because they are mispriced one at a time.

### H2 (prereg call: "edge comes from the assists legs")
REFUTED at CM 250x (R_part S CI upper 1.00 with A part 1.28); INCONCLUSIVE at the other five cells (R_part S never has CI lower > 1). Plain answer: **no, the big-band edge is not the assists legs being mispriced. It is the NHL-heavy same-game structure they create.** Without them (HYA) tickets are below fair and rarely buildable.

### H3 HY1 (k=1) vs HY2 (k>=2), paired on the same draws: INCONCLUSIVE at every band
250x −$0.15 [−0.92, +0.68]; 500x −$0.10 [−1.66, +1.23]; 1000x −$1.33 [−6.16, +2.20] (HY1 − HY2). HY2 points higher and builds more often (1000x built .22 vs .16), and k=1 legs at .92+ are the worst cell at leg level (0.81).

## 3. Seed stability, 10 seeds (2401–2410), real-price R_adj
| cell | per-seed R_adj | mean (SD) | min–max | points > 1 | CI lower > 1 | hits / hitting slates per seed | pooled over seeds [CI] | call |
|---|---|---|---|---|---|---|---|---|
| CM 500x | 3.23 2.49 2.51 2.49 1.60 2.86 2.00 2.76 2.00 2.80 | 2.47 (0.48) | 1.60–3.23 | 10/10 | 5/10 | 16–32 / 7–14 | 2.48 [1.22, 4.03] | SIGN-STABLE |
| CM 1000x | 3.49 2.67 3.19 3.75 0.53 4.74 2.67 3.14 2.39 4.49 | 3.11 (1.19) | 0.53–4.74 | 9/10 | 6/10 | 2–18 / 2–8 | 3.11 [1.38, 5.17] | SIGN-STABLE |
| HY 500x | 3.86 2.82 2.90 2.36 1.59 3.18 2.37 3.10 2.37 2.61 | 2.72 (0.61) | 1.59–3.86 | 10/10 | 7/10 | 18–44 / 9–12 | 2.72 [1.12, 4.70] | SIGN-STABLE |
| HY 1000x | 3.61 2.53 4.03 4.61 1.27 3.94 2.74 4.33 2.72 2.95 | 3.27 (1.02) | 1.27–4.61 | 10/10 | 5/10 | 6–22 / 3–8 | 3.28 [1.24, 5.91] | SIGN-STABLE |
The sign holds across seeds (39 of 40 seed-cells above 1). Per-seed significance doesn't (5–7 of 10), so any one run's CI is partly draw luck, as round 023 found. HY is a bit steadier than CM at 1000x (SD 1.02 vs 1.19, worst seed 1.27 vs 0.53). Pooling seeds removes draw noise, not slate noise: the pooled CIs still rest on the same 66 exposed slates.

## Exploratory markup sensitivity (concentration)
On the 236 real fills, log M = 0.161 + 0.0065 legs + 0.040 hasNHL − 0.163 [<=3 games] + 0.0246 legs-per-game (se 0.012). Concentration raises the markup. Applying it (far past the data) adds about ×1.15–1.29: pooled CM 500x 1.94 [0.96, 3.15], CM 1000x 2.38 [1.06, 3.97], HY 500x 2.28 [0.94, 3.93], HY 1000x 2.68 [1.01, 4.84]. Points stay above 1. A quote that priced the full same-game correlation would not be captured by this fit.

## Verdict
- **The big-band edge does not come from mispriced assists legs.** Every leg family is at or below its asks. It comes from **same-game correlation in NHL-heavy stacks** (shuffle kills it: 2.4–4.5 → 0.14–0.39). Assists NO is how a ticket gets enough correlated NHL legs to reach 250x–1000x. NBA-heavy tickets are at or below fair.
- **CM and HY at 500x/1000x are SIGN-STABLE across 10 seeds** (pooled R_adj 2.5–3.3, CIs above 1 on exposed data), but not seed-robust per run.
- **k split: INCONCLUSIVE**; k>=2 leans better and builds more often; avoid AST k=1 at .92+.
- For Blaine's 250x/500x/1000x idea, the most promising build is concentrated NHL same-game NO stacks, built HY-style. The selection problem to solve is *which* NHL games go quiet.
- Confidence: low–moderate. Exposed data, extrapolated markup that probably underprices correlation, and few hitting slates.

## Ticket building
No live change (exposed result; nothing promoted). Paper guidance if big tickets get built anyway: keep them NHL-heavy (>=50% NHL legs) in 1–3 games, HY ordering, assists k>=2 preferred, no AST k=1 at .92+, no NBA-heavy 250x+ stacks.

## Held-out
HY added as a separate held-out arm (round_023/HELDOUT_ADDENDUM_HY.md, commit 0e7750096, before any Dec 15+ scoring; seed 2416; primary 3-game HY real 1000x). Held-out scored: 0 slates. Promotions: 0.

## Next test
Round 025: (a) **Real price of correlated stacks.** Mine the on-disk real_kalshi_combos.jsonl / round 021 fills for any same-game NHL stacks. Fit markup against the stack's empirical same-game correlation (joint-hit / product of asks from the exposed data), not only leg count. If no fills look like these tickets, report that one real quote on a concentrated NHL stack is needed before any trust. Getting a quote needs Blaine's go-ahead; no fill. (b) **Selection: which NHL games go quiet.** Using on-disk game lines (read-only), test whether the pregame total, the goalie and the pace pick the NHL games where an all-NO stack cashes. Prereg an NHL-only "quiet-game stack" build (1–2 games, low total) vs random-game HY at 250x–1000x. Score the frozen held-out (CM, F/FM, HY arm) once a complete settled Dec 15+ pool with placement asks is on disk.

VERDICT_SUMMARY: big-band edge is NOT from mispriced NHL assists NO legs (leg R: AST k=1 0.957 [0.929, 0.987], k>=2 0.982 [0.969, 0.995], AST−alt −0.008 [−0.018, +0.003]); it is same-game correlation in NHL-heavy stacks (exploratory shuffle drops CM/HY R_adj 2.4–4.5 → 0.14–0.39; NHL-heavy vs NBA-heavy HY 1000x 6.29 [2.18, 11.62] vs 1.18 [0, 2.93]; no-assists HYA 0.45–0.82); H2 REFUTED at CM 250x, INC elsewhere; HY1 vs HY2 INC (1000x −$1.33 [−6.16, +2.20]); 10-seed stability SIGN-STABLE all four cells: pooled CM 500x 2.48 [1.22, 4.03], CM 1000x 3.11 [1.38, 5.17] (seed SD 1.19, min 0.53), HY 500x 2.72 [1.12, 4.70], HY 1000x 3.28 [1.24, 5.91] (SD 1.02, min 1.27), per-seed CI>1 only 5–7/10; concentration-aware markup trims to 1.9–2.7, fills never cover 50+ leg same-game NHL stacks; HY held-out arm frozen (0e7750096); Dec 15 not scored; exposed only; no ticket change; confidence low–moderate
