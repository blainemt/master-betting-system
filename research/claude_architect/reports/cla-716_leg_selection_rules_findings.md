# CLA-716 — Leg-Selection Rules: Findings (pass 2)

Worker 4, 2026-12-28, 08:05–08:35 PT. Research and spec only: no bets, no RFQs, no database, no production edits, no daemon restarts, no commits. Reference input: `research/discovery/2026-12-26_discovery.md` (the seven external "Findings" of the Dec 26 discovery scout).

## 0. Summary

**What this pass covers.** CLA-362 was pass 1 of leg-selection rules on a "Findings" heading. It worked from the GB-145 RFQ claims, not from this scout note. CLA-682 then walk-forward tested the scout's seven findings, and CLA-699 built them into a shadow engine. This pass does not repeat either. It turns the seven findings into Kalshi ladder and Dabble selection rules, and adds six new measurements (N1–N5, counting N1b), a replay of the current pool (N6) and an analytic rung model (N7):

| # | Finding mapped | New test | Result |
|---|---|---|---|
| N1 | F2: weighting reverses calibration signs | Our own exposure as the weight: hit − ask per class×band under unique-leg, ticket-row and stake-dollar weights (25 cells, 18,202 placed ticket-leg rows) | **No sign flip survives its SE.** The largest move is NO ceilings 85–90¢, from +0.96 to −3.02 pp (SE 3.87). `*PROT` YES 90–96¢ is −5.7 to −10.2 pp under all three weights. |
| N1b | F2: maker cap and concentration | Hit − ask by how many tickets reused the leg | Reuse does not change hit rate in any class at \|z\| ≥ 2.2. It does concentrate dollars: **69% of `*PROT` YES 85¢+ exposure ($3,615 of $5,251) sat on legs reused in 4+ tickets.** |
| N2 | F4: the market wins on sorting | Build top-6 and top-16 per slate (one leg per game) using 7 sort keys; compare hits with the mid key | **No key beats the mid** at t ≥ 3 with 10+ dates. Isotonic-model ranking *loses* 5 pp on NCAAB top-16 (0.913 vs 0.963, t −3.2). |
| N3 | F1/F3/F4 on Dabble | Murphy decomposition of the Dabble no-vig `p`; an overconfidence cap fit early and scored later | Over the whole sample the Dabble `p` scores **worse than a constant** (Brier 0.2372 vs 0.2351; reliability 0.0069 > resolution 0.0043). The damage is in the early period. A cap fitted on the early period makes the later period worse (0.2326 vs 0.2308). **No cap, no shift.** |
| N4 | F7: favourites roughly calibrated | Class×band hit rates, train before Dec 14, test Dec 14–26, with Wilson bounds | NO ceilings, tail totals and YES props hold their band within 2 pp. Under 96¢, `*PROT` YES runs 3.7–10.3 pp below its ask in test. At 96¢+ it went 99 of 99 (lower bound 0.973). |
| N5 | F1 at ticket level | Does a trailing class×band shift predict ticket outcomes better than the leg asks do? (245 December tickets) | No. All legs hit on 2 tickets, against 7.9 expected at the asks and 8.2 after the shift. As a miss-count diagnostic: **tickets of 21+ legs had ≤1 miss 2 times in 192 against 9.7 expected, and missed 0.8 to 1.35 more legs each than the asks predicted.** The excess is in the legs they carried: `*PROT` <96¢ ran −7.1 pp (SE 0.6), NCAAB −3.3 pp, and a few missed legs were reused. Tickets of 20 or fewer legs missed exactly as the asks predicted. |
| N6 | all | Replay of the Dec 28 04:31 PT pool (prices only) | **0 of 126 `*PROT` YES legs pass** (ask 96¢+ *and* quoted 4¢ wide or less). All 40 rule-compliant game-line legs together reach **10.4x**, so no rung can be built at that snapshot. |
| N7 | multiplier efficiency | Analytic all-hit model (standard combos pay $0 on one miss: CLA-401, 33 of 33 fills) | With fairly priced legs, P(win) = 1/M **whatever the leg price or count**. Leg selection moves it only through Π(p_true/price): one `*PROT` YES leg at 92¢ cuts the win probability by about 8%. |

**Rules this pass adds (shadow only; nothing goes live without Blaine's yes):**
1. **Ticket edge budget (new):** E = Σ ln(p̂_leg / mid_leg) ≥ −0.05, where p̂ is the class-calibrated hit rate. It is 0 for a tight, calibrated leg. One `*PROT` YES leg at 92¢ costs about −0.08, so it breaks the budget on its own.
2. **Long-ticket gate (new):** over 20 legs only when every leg is a clean class (`*PROT` YES 96¢+ and tight, or a tight game line), with zero NCAAB, zero `*PROT` legs under 96¢ and zero legs under 85¢.
3. **Dollar exposure cap per leg (new):** a leg may carry at most 3 open tickets per wave, or $7.50 at $2.50 stakes. This cuts concentration only; it is not an accuracy rule.
4. **Rank by tight mid; never by ask, model or isotonic model** (N2). Break ties on narrower quote, then on higher ask (more multiplier for the same probability).
5. **Wide-quote veto on anchors:** a `*PROT` YES leg quoted more than 4¢ wide is vetoed even at a 99¢ ask (CLA-701: −12 pp). For game lines, a wide quote is scored at the bid.
6. **Dabble:** rank by no-vig `p` with no shift or cap. Keep exactly 16 legs, at most 1 per player. CLA-401 retired the per-game cap.

Seven findings have now been tested through three briefs, and none moves the leg probability off the tight mid. The rules that matter are vetoes and exposure caps on known-bad classes, not recalibration.

## 1. Scope, data and guardrails

- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB appears as research context; it is excluded from live tickets by standing order. No MLB data is graded in the panels used here, so MLB rules are inherited from other sports.
- **Holdout:** no result for any game on Dec 27, 2026 or later was opened. Every graded row is dated Dec 26 or earlier. The Dec 28 pool was read for prices only.
- **Data:** no SQLite was opened. All inputs are earlier briefs' JSONL extracts (see `CLA-716_scripts/README.md`):
  - `CLA-175 tl.jsonl`: 18,202 placed ticket-leg rows, 561 tickets, Sep 23–Dec 26;
  - `CLA-699 legs.jsonl`: 20,042 tracked legs from Dec 8–26, each with 10 walk-forward candidate probabilities;
  - `CLA-055 legs_graded.jsonl`: 704 Dabble slip legs;
  - `CLA-699 shadow_2026-12-28.jsonl`: 171 pool legs.
- **Tooling:** the runner asks for approval before `python3`, so every number came from inline `jq` programs. The Python in §7 is a specification and has **not been run**.
- **Walk-forward discipline:** shifts and caps are fit only on dates before the scored date (N3, N5). Class tables split chronologically (N4). The N2 sort keys are pre-game quantities, and their model variants are CLA-682's walk-forward outputs.

## 2. What earlier passes established (not re-tested)

| Source | Settled result | Rule it carries |
|---|---|---|
| CLA-682 | Prior shift, Platt and isotonic all lose to the mid. Choosing a method by in-sample fit picks isotonic about 99% of the time. The NCAAB model's gap is in sorting (resolution 0.0064 vs 0.0174). | The leg probability is the tight mid. A calibrator is chosen by out-of-sample benchmark only. |
| CLA-699 | The board never leaves the mid: 0 of 333 windows pass. A fixed 96¢ `*PROT` floor beats an adaptive one. Exact 5¢ width checks have a float trap. | Round width to 4 dp before comparing it with a threshold. |
| CLA-362, corrected by CLA-401 | Misses cluster by player: same player 0.166, different games 0.000. CLA-401 found that standard combos pay $0 on one miss (33 of 33 fills); "Protected" here means the `*PROT` series exit protection. All-hit survival of stacks was 350 against 351.6 expected, so the double-miss excess does not cost tickets. The share of price the legs explain falls by rung (100X 0.78 down to 1000X 0.48). | One leg per player or game line, as a price and selection-error rule. Fewest legs that reach the rung. CLA-401 retired CLA-362's team caps and its Dabble per-game cap. |
| CLA-701, LLMR 12-28 | 96¢+ YES floors quoted more than 4¢ wide hit −12 pp (z −4). Reused missed legs are variance, not selection. | Veto wide anchors. |
| CLA-276 | `*PROT` YES: 89 of 89 at 96¢+ against 84.8% at 90–94¢. | 96¢ `*PROT` floor. |

## 3. New tests

### 3.1 N1 / N1b — F2 "weighting reverses the favourite–longshot sign", using our own dollars

The Polymarket paper found a −12.3 pp reverse favourite–longshot bias at 90–95¢ under count weighting that became +6.3 pp under volume weighting. No Kalshi volume is on disk; CLA-682 used quote width as a stand-in. Here I use our own exposure: each placed leg is weighted three ways, by unique leg (U), by ticket-leg row (T, so reuse counts) and by stake dollars (USD). The value is hit − ask in percentage points, with date-clustered SE.

| Class \| ask band | Unique legs | Rows | $ staked | Dates | U | T | USD (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO_CEIL 85–90 | 1,097 | 2,074 | 3,552 | 26 | +0.96 | −0.13 | −3.02 (3.87) |
| NO_CEIL 90–93 | 800 | 1,344 | 2,831 | 24 | +1.10 | +0.64 | +2.11 (1.39) |
| NO_CEIL 93–96 | 671 | 1,136 | 2,093 | 23 | −0.17 | −0.68 | −1.32 (1.97) |
| NO_CEIL 96+ | 277 | 356 | 626 | 17 | −2.10 | −2.56 | −3.18 (1.63) |
| PROT_YES 85–90 | 229 | 523 | 1,455 | 7 | −3.31 | −3.28 | −2.15 (1.23) |
| PROT_YES 90–93 | 189 | 587 | 1,666 | 5 | −6.42 | −5.66 | −6.21 (0.37) |
| PROT_YES 93–96 | 144 | 452 | 1,252 | 6 | −9.10 | −10.22 | −8.96 (1.36) |
| PROT_YES 96+ | 101 | 310 | 1,092 | 5 | +2.47 | +2.33 | +2.21 (0.08) |
| TAIL 85–90 | 393 | 598 | 919 | 23 | +0.47 | −0.62 | −1.67 (3.08) |
| TAIL 90–93 | 241 | 435 | 664 | 20 | −1.05 | −1.15 | +1.34 (2.63) |
| TAIL 93–96 | 212 | 409 | 598 | 20 | −0.73 | −1.23 | −0.08 (1.92) |
| YES_PROP 85–90 | 474 | 718 | 1,294 | 29 | +1.49 | +2.80 | +3.12 (2.20) |
| YES_PROP 90–93 | 342 | 457 | 736 | 30 | +0.57 | +0.91 | +0.86 (1.45) |
| YES_PROP 93–96 | 269 | 423 | 756 | 28 | +0.50 | +1.14 | +0.97 (1.20) |
| YES_PROP 96+ | 92 | 153 | 217 | 13 | −4.55 | −3.39 | −3.56 (2.58) |

The ML rows (n ≤ 69 unique legs) and the <85¢ rows are in `n1_weighting.json`. A leg can appear in two bands when its ask differed across tickets, so unique counts are slightly above CLA-699's `calib_tables.json`.

**Reading.** Four cells change sign between U and USD: NO_CEIL 85–90, TAIL 85–90, TAIL 90–93 and ML <85. None of the four moves is more than 1.0 SE of the dollar-weighted estimate. The F2 reversal does not replicate on our exposure. `*PROT` YES under 96¢ is negative under every weight. The clustered SEs on `*PROT` rest on 5–7 dates, so treat them as optimistic; the sign is not in doubt.

**N1b — reuse.** Unique legs at 85¢+, bucketed by how many tickets carried each leg:

| Class | 1 ticket | 2–3 tickets | 4+ tickets | $ on 4+ |
|---|---|---|---|---:|
| PROT_YES | −2.76 (1.66), n 157 | −4.66 (1.96), n 198 | −4.64 (1.65), n 195 | 3,615 |
| NO_CEIL | +0.81 (0.73), n 1,606 | +0.38 (0.87), n 719 | −1.37 (2.13), n 232 | 2,544 |
| TAIL | −0.60 (0.98), n 512 | +1.68 (2.07), n 233 | −3.47 (2.99), n 58 | 339 |
| YES_PROP | −0.27 (0.84), n 750 | +0.90 (1.20), n 250 | +5.21 (2.38), n 58 | 625 |

No consistent reuse effect: the signs go both ways and the largest cell is z 2.2 out of 15. That matches LLMR 12-28, which found reused legs hit like the others. The dollar picture is the finding: 69% of `*PROT` YES 85¢+ dollars sat on legs carried by 4+ tickets. One miss on such a leg ends 4+ tickets at once. That is F2's "maker profit collapses above a capital cap" seen from the taker side, and it justifies an exposure cap (rule X3) that is explicitly *not* an accuracy rule.

### 3.2 N2 — F4 "the market wins on sorting": top-K ticket build by sort key

For each slate, I took legs with mid 0.85–0.97, sorted them by a key, kept the first leg per game and stopped at K. The pools were tracked NBA and NHL props ("PROPS") and NCAAB lines, at K = 6 (Kalshi-like) and K = 16 (Dabble-like). Only slates with K distinct games count. The table gives each key's hits per slate minus the mid key's, as a paired t over dates.

| Pool, K | Dates | Mid key: hit / mean mid | Best other key | Worst key |
|---|---:|---|---|---|
| NCAAB, 6 | 13 | 0.962 / 0.964 (78 legs) | min(model, mid) and mid_iso: 0.974, t 0.56 and 0.37 | ask 0.923, t −1.9 |
| NCAAB, 16 | 10 | 0.963 / 0.960 (160 legs) | bid and min(model, mid): tie at 0.963 | **model_iso 0.913, t −3.21** |
| PROPS, 6 | 9 | 0.889 / 0.963 (54 legs) | model and mid_iso: 0.981, t 2.29 | — |
| PROPS, 16 | 4 | 0.922 / 0.957 (64 legs) | model_iso 0.953, t 1.73 | mid_iso 0.906 |

**Reading.**
- The two positive PROPS cells (t 2.29) rest on 9 dates and 54 legs. That is under the board's 10-date and 300-leg minimum, and these are 2 of 24 comparisons in this test, so they are noise until a forward run says otherwise.
- The one cell past |t| 3 is a *loss*: ranking NCAAB legs by the isotonic model drops 0.8 legs per 16-leg slate. That is F4 exactly. The model sorts worse, and rescaling cannot fix that.
- Ranking by ask was never better than the mid. It picks wide quotes, whose ask overstates the probability.
- The PROPS top-6 by mid hit 0.889 against a 0.963 mean mid. That is 4 misses too many in 54 legs, z about −2. It is a lead on top-of-slate staleness, not a rule.

### 3.3 N3 — Dabble: F1, F3 and F4 together

On 537 unique graded Dabble legs (NBA 235, NHL 262, NFL 40):

| Measure | Value |
|---|---|
| Brier of `p` | 0.2372 |
| Brier of the base-rate constant | 0.2351 |
| Murphy reliability / resolution / uncertainty | 0.0069 / 0.0043 / 0.2351 |
| `p` 0.75–0.80 bin | p 0.773, hit 0.611 (54 legs) |
| `p` 0.80–0.85 bin | p 0.825, hit 0.583 (12 legs) |

Over the whole sample, F4 runs the other way for Dabble: the miscalibration term (0.0069) exceeds the sorting term (0.0043), so `p` loses to a constant. The chronological split shows where:

| Period | Legs / dates | Base rate | Brier p | Brier constant | p 70+ hit − p (SE) | p 60–70 | p <60 |
|---|---|---:|---:|---:|---:|---:|---:|
| A: Oct 21–Nov 2 | 243 / 7 | 0.613 | 0.2450 | 0.2372 | −18.6 pp (10.0) | −3.2 (6.7) | +3.7 (8.4) |
| B: Nov 28–Dec 11 | 294 / 12 | 0.629 | 0.2308 | 0.2333 | −3.3 (5.8) | −0.2 (4.2) | +0.2 (3.3) |

In period B, `p` has small positive skill and is calibrated within 0.3 pp below 0.70.

**Walk-forward cap test (F3).** Fitting on period A says to cap `p` at A's 70+ hit rate, 0.620. Scored on period B, that cap makes things worse: Brier 0.2326 against 0.2308 raw. A fixed 0.72 cap leaves Brier unchanged at 0.2308. This repeats CLA-682's finding that the Dabble league shift was worse (0.2418 vs 0.2289): the early overconfidence did not persist.

**Dabble rule.** Rank by `p`, with no shift and no cap. Over-0.75 legs earn no extra trust: in period A they were no better than 0.60–0.70 legs. If two legs tie within 0.02 of `p` and one is above 0.75, prefer the leg that adds game diversity.

**Lead only:** NHL shots-on-goal legs, p 0.651 against a 0.55 hit rate (111 legs). This is one of 16 stat cells, so it gets a shadow flag and no veto.

### 3.4 N4 — F7 "heavy favourites are roughly calibrated", chronological stability

Unique placed legs, ask = maximum across tickets, TRAIN before Dec 14 and TEST Dec 14–26. Each cell gives hit / ask, with n and the one-sided 95% Wilson lower bound.

| Class \| band | TRAIN | TEST |
|---|---|---|
| NO_CEIL 85–90 | 0.885 / 0.871, n 627, lb 0.863 | 0.880 / 0.873, n 417, lb 0.851 |
| NO_CEIL 90–93 | 0.912 / 0.910, n 376 | 0.930 / 0.911, n 385, lb 0.905 |
| NO_CEIL 93–96 | 0.949 / 0.938, n 335 | 0.926 / 0.938, n 312, lb 0.898 |
| NO_CEIL 96+ | 0.941 / 0.966, n 136 | 0.957 / 0.975, n 141, lb 0.920 |
| TAIL 85–90 (non-NCAAB) | 0.905, n 105 | 0.876, n 121 |
| TAIL 90–93 (non-NCAAB) | 0.914, n 70 | 0.925, n 40 |
| TAIL 93–96 (non-NCAAB) | 0.950, n 60 | 0.926, n 27 |
| YES_PROP 85–90 | 0.894 / 0.871, n 321 | 0.859 / 0.873, n 135 |
| YES_PROP 93–96 | 0.956 / 0.940, n 204 | **0.889 / 0.936, n 54** |
| PROT_YES 85–90 | n 2 | **0.833 / 0.870**, n 192, lb 0.785 |
| PROT_YES 90–93 | — | **0.859 / 0.912**, n 163, lb 0.808 |
| PROT_YES 93–96 | n 1 | **0.836 / 0.939**, n 134, lb 0.777 |
| PROT_YES 96+ | n 2 | **1.000 / 0.976, n 99, lb 0.973** |
| ML 85+ (all bands) | 39 legs | 8 legs |

**Reading.**
- NO ceilings and tail totals hold within about 2 pp of their ask in both halves. The 96¢+ NO ceilings run 1.8–2.5 pp under. Player NO ceilings stay banned by standing order anyway.
- `*PROT` YES is a test-period-only class (Dec 14+). Under 96¢ it is short in every band; at 96¢+ it is clean. LLMR 12-28 put the chance of 91 of 91 from luck alone at about 0.10, so the floor is a veto against known-bad legs, not proof of an edge at 96¢+.
- YES props at 93–96¢ fell from 0.956 to 0.889 in test (n 54). Watch it, but unprotected YES props are not allowed on live tickets anyway.
- ML anchors: 47 legs at 85¢+ in total, too few to set a class threshold. Use the generic game-line rule (G2 below).

### 3.5 N5 — F1 at ticket level: does a base-rate shift predict ticket misses?

For each of 245 fully priced December tickets (Dec 1–26, $429 staked), I computed P(0 misses) and P(1 miss) from the leg asks (A). I also computed them from a trailing class×band shift (C): only unique legs graded on earlier dates, gap shrunk by n/(n+100).

| Segment | Tickets | $ | Mean legs | 0-miss: realized / A / C | ≤1 miss: realized / A / C | Brier ≤1: A / C |
|---|---:|---:|---:|---|---|---|
| All | 245 | 429 | 37.5 | 2 / 7.94 / 8.19 | 18 / 23.13 / 23.48 | 0.0354 / 0.0360 |
| Dec 1–13, no `*PROT` | 105 | 119 | 33.8 | 1 / 4.48 / 4.82 | 9 / 11.07 / 11.73 | 0.0365 / 0.0378 |
| Dec 14–26, `*PROT` | 77 | 137 | 46.7 | 0 / 1.93 / 1.65 | 5 / 6.36 / 5.52 | 0.0345 / 0.0347 |
| Dec 14–26, no `*PROT` | 63 | 173 | 32.6 | 1 / 1.53 / 1.72 | 4 / 5.69 / 6.22 | 0.0345 / 0.0346 |

The payoff-relevant column is 0 misses: standard combos pay $0 on one miss (CLA-401). Assuming independent tickets, its SD at the asks is 2.30, so 2 against 7.94 is z −2.6 (CLA-276 already reported this). The ≤1-miss column is a miss-count diagnostic only (SD 3.69, so z −1.4). **The trailing shift does not help either column** (0-miss expected 8.19, further from the realized 2; Brier for ≤1 miss 0.0360 against 0.0354). It moves the `*PROT` segment the right way (5.52 against 6.36), but there were too few training dates for `*PROT`.

**By ticket length:**

| Legs per ticket | Tickets | Mean ask | Misses: realized / at ask | Excess misses per ticket (SE) | Per leg | ≤1 miss: realized / at ask | Share `*PROT` <96 / NCAAB / <85¢ |
|---|---:|---:|---|---|---:|---|---|
| ≤10 | 12 | 0.784 | 1.42 / 1.62 | −0.20 (0.16) | −2.7 pp | 8 / 7.14 | 6.7 / 17.8 / 45.6% |
| 11–20 | 41 | 0.772 | 3.73 / 3.77 | −0.03 (0.30) | −0.2 pp | 8 / 6.32 | 5.9 / 11.2 / 72.2% |
| 21–35 | 78 | 0.845 | 5.59 / 4.55 | **+1.04 (0.37)** | +3.6 pp | 1 / 6.30 | 11.7 / 19.5 / 43.6% |
| 36–60 | 85 | 0.882 | 6.15 / 5.37 | **+0.78 (0.28)** | +1.7 pp | 1 / 3.13 | 16.3 / 12.6 / 21.2% |
| 61+ | 29 | 0.910 | 8.41 / 7.07 | +1.35 (0.75) | +1.7 pp | 0 / 0.24 | 18.2 / 6.6 / 2.1% |

**Leg-level decomposition for tickets of 21+ legs** (ticket-leg rows; SE clustered by date):

| Leg group | Rows | Unique | Dates | Ask | Hit | Hit − ask (SE) | Unique-leg hit − ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES <96¢ | 1,311 | 606 | 6 | 0.883 | 0.812 | **−7.1 (0.6)** | −6.6 |
| NCAAB | 1,083 | 585 | 9 | 0.871 | 0.837 | −3.3 (2.0) | −3.3 |
| Other | 6,037 | 3,502 | 16 | 0.880 | 0.871 | −1.0 (0.5) | **−0.2** |

**Reading.**
- Short tickets are calibrated to the ask.
- Long tickets are not. About 1.1 of their 2.2 pp per-leg shortfall comes from `*PROT` <96¢ legs, about 0.4 pp from NCAAB, and about 0.7 pp from a few missed "other" legs reused across many tickets. On unique legs, the "other" group is calibrated (−0.2 pp).
- Leg count itself is not what hurts (see N7). Long tickets were how the bad classes got in.
- Independent cross-check: sibling CLA-715 (same morning, a different panel joined to the last quote before placement) puts about 91% of excess ticket misses in the same hard-block classes, with rule-clean legs +0.4 pp against the ask on unique legs. Its copy-inflation warning applies to the row-weighted columns here and in N1. Clustering by date keeps every copy of a leg in one cluster, so those SEs are not inflated by reuse, but they rest on few dates.
- Every class at fault is already outside the standing orders: NCAAB is excluded from live tickets, and `*PROT` under 96¢ is the CLA-276 veto. So the operational rule is a **lint** that refuses a long ticket carrying any of them (rule T2).

### 3.6 N7 — multiplier efficiency: what a ladder rung can deliver

A standard Kalshi combo pays only if every leg hits: 33 of 33 one-miss fills paid $0 (CLA-401). A ticket of n legs at fair price p reaches rung M (on the ask product) with n = ln M / (−ln p), and then P(win) = p^n = 1/M exactly.

| Rung | Legs needed at p = 0.85 / 0.90 / 0.93 / 0.95 / 0.97 | P(win) at fair prices | Expected misses |
|---|---|---:|---|
| 100x | 28 / 44 / 64 / 90 / 151 | 1.0% | 4.3 to 4.5 |
| 250x | 34 / 52 / 76 / 108 / 181 | 0.4% | 5.1 to 5.4 |
| 500x | 38 / 59 / 86 / 121 / 204 | 0.2% | 5.7 to 6.1 |
| 1000x | 43 / 66 / 95 / 135 / 227 | 0.1% | 6.4 to 6.8 |

**Implications for leg selection:**
1. At fair prices, the chance of winning a rung does not depend on leg price or leg count. A 100x ticket of 28 legs at 85¢ and one of 90 legs at 95¢ both win 1% of the time.
2. So the only lever is each leg's **edge ratio**. P(win) = (1/M) × Π(p_true,i / price_i), so every ln(p_true/price) adds straight onto ln P(win). A `*PROT` YES leg at a 92¢ ask that hits 84.5% (N4) costs ln(0.845/0.92) = −0.085, or 8% of the ticket's win probability. Five such legs cost 35%. This becomes ticket edge budget T1. T1 measures each leg against its mid, because the RFQ maker, not the leg asks, sets the combo price.
3. Fewer legs still matter for reasons outside this model:
   - less RFQ haircut, since the share of price the legs explain falls with rung (CLA-362);
   - fewer chances to admit a bad class, as N5 showed.

   Positive correlation between legs raises all-hit survival, but CLA-401 says no builder should count on that.
4. Combo multipliers come from RFQ makers, not from the product of asks. The legs-needed column assumes the maker pays the product of asks. With a 0.5–0.8 log share (CLA-362) you need about 1.3–2x more legs for the same rung.
5. The P(≤1 miss) diagnostic in N5 matters only if a one-miss collection were ever used. For reference, at fair prices it would be about (1 + 1.05 ln M)/M: 5.7% at 100x and 0.8% at 1000x.

### 3.7 N6 — replay on the Dec 28 04:31 PT pool (prices only)

| Leg type | In pool | Ask 96¢+ | Ask 96¢+ and ≤4¢ wide | Mid 0.85–0.95 and ≤4¢ wide |
|---|---:|---:|---:|---:|
| `prot_yes_floor` | 126 | 17 | **0** | 14 (vetoed: under 96¢) |
| `spread_no` | 20 | 11 | 11 | 5 |
| `team_total_no` | 11 | 6 | 6 | 7 |
| `team_total_yes` | 14 | 5 | 5 | 8 |

Putting all 40 rule-compliant non-`*PROT` legs (mid 0.85+, ≤4¢ wide, 14 games) on one ticket gives:

| Measure | Value |
|---|---|
| Ask-product multiplier | 10.4x |
| Expected misses at mid | 2.68 |
| P(0 misses) / P(1 miss) at mid | 0.061 / 0.178 |
| Same, capped at 2 legs per game (27 legs) | 4.5x |

Adding the 14 vetoed `*PROT` 85–95¢ legs reaches only 34.1x. Expected misses then rise from 4.06 at the mid to 4.78 at the class's historical hit rate. **No 100x rung can be built from this snapshot within the rules.** That is the correct output. Prefer pregame tickets placed after the 2:30 PM PT goalie and injury window, when `*PROT` quotes usually tighten. CLA-699 found a mean mid of 94.6¢ on the 17 legs asking 96¢+ in this pool.

## 4. Rule set (shadow specification)

Notation: `ask`, `bid`; `w = round(ask − bid, 4)`; `mid = (ask + bid)/2`; `p̂` is the class-calibrated hit probability from §4.1. Rules marked **[new]** come from this pass; the rest are carried over with their source.

### 4.1 Leg probability

| ID | Rule |
|---|---|
| P1 | `p̂ = mid` when `w ≤ 0.04` (CLA-682/699). |
| P2 | Game line with `w > 0.04`: `p̂ = bid` (conservative); flag `WARN_WIDE`. |
| P3 | `*PROT` YES: `p̂ = mid` only if `ask ≥ 0.96` and `w ≤ 0.04`. Otherwise the class prior applies: 0.845 for asks 90–96¢ and 0.83 for 85–90¢ (N4 test period), used only for linting, since the leg is vetoed anyway. |
| P4 | No prior shift, Platt, isotonic or league shift on any market (F1, F3; CLA-682). No dollar or volume re-weighting of calibration tables (**[new]**, N1). |
| P5 | Dabble: `p̂ = p` (no-vig), no cap or shift (**[new]**, N3). |

### 4.2 Inclusion thresholds (Kalshi ladders 100x / 250x / 500x / 1000x)

| ID | Class | Include when | Notes |
|---|---|---|---|
| G1 | `*PROT` YES player floor (anchor) | `ask ≥ 0.96` and `w ≤ 0.04` and `mid ≥ 0.955` | 99 of 99 test-period hits at 96¢+ (lb 0.973). Every YES player prop must be `*PROT`. |
| G2 | Winning-side game line or ML YES (anchor) | `mid ≥ 0.85`, `w ≤ 0.04` | N4 ML sample too small for its own threshold. |
| G3 | Extreme tail total/spread NO (booster) | `0.85 ≤ mid < 0.97`, `w ≤ 0.04`, sport filters (NHL: goalies, xG, referees) | The 85–95¢ band holds within 2 pp (N4). Above 97¢ a leg adds too little multiplier. |
| G4 | Team-total YES/NO | as G3 | |
| V1 | Veto: NCAAB leg on a live ticket | always | Standing order; −3.3 pp on long tickets (N5). |
| V2 | Veto: `*PROT` YES under 96¢, or wider than 4¢ | always | −7.1 pp (N5); wide −12 pp (CLA-701). |
| V3 | Veto: unprotected YES player prop; any player NO ceiling | always | Standing orders. |
| V4 | Veto: started game in a pregame pool | always | CLA-649/700 pool-clock traps. |
| V5 | Veto: `mid < 0.85` | default | <85¢ legs were 21–72% of long tickets' legs (N5). |

### 4.3 Ranking

| ID | Rule |
|---|---|
| S1 **[new]** | Sort eligible legs by `p̂` descending. Never sort by ask, model, isotonic model or min(model, mid). N2: none beats the mid; isotonic model t −3.2 on NCAAB. |
| S2 **[new]** | Tie-break (`p̂` within 0.005): narrower `w` first, then higher ask (cheaper multiplier), then the game with fewer legs already on the ticket. |

### 4.4 Ticket construction

| ID | Rule |
|---|---|
| T1 **[new] edge budget** | `E = Σ ln(p̂_i / mid_i) ≥ −0.05`. It is measured against the mid, not the ask, because the RFQ maker prices the combo, not the per-leg asks. A P1 leg contributes 0. A wide game line scored at the bid contributes ln(bid/mid), about −0.03 at w = 0.06. A leg scored with a class prior breaks the budget on its own. Log E in the shadow row. |
| T2 **[new] long-ticket gate** | Legs ≤ 20 by default. Over 20 only if every leg is G1, or G2–G4 with `w ≤ 0.02`, and none is <85¢, NCAAB or `*PROT` <96¢. N5: short tickets missed at the ask rate; long tickets ran +0.8 to +1.35 misses per ticket, all from vetoed classes and reuse. |
| T3 | Fewest legs that reach the requested rung (CLA-362). Stop adding legs once the RFQ quote stops moving by one price step (1000x is best effort). |
| T4 | 1 leg per player and per game line, as a price and selection-error rule (CLA-362, CLA-401). No team caps: CLA-401 retired them, since all-hit survival of compliant stacks was unchanged. |
| T5 **[new, exposure only]** | At most 2 legs from one game's line family (spread, total, team totals). This is an exposure preference, not an accuracy rule: correlation cannot lower all-hit survival enough to justify it (CLA-401). In the Dec 28 MIN–DEN game the pool offered 4 compliant lines (MIN 21 NO, DEN 30 NO, DEN 138 NO, MIN 96 YES); keep the top 2 by S1. Blaine's call whether to use it. |
| T6 | Switch player, never a tighter rung, when the safer rung is at its exposure cap. |

### 4.5 Exposure caps (dollars)

| ID | Rule |
|---|---|
| X1 | Stakes in plain dollars as Blaine requests; the placer always gets `--stake`. |
| X2 | Per wave, 1 ticket per rung per label; vary players across tickets (runbook). |
| X3 **[new]** | Per-leg dollar cap across open tickets in a wave: a leg may appear on at most 3 tickets, i.e. at most 3 × stake ($7.50 at $2.50). Reason: N1b showed 69% of `*PROT` 85¢+ dollars on legs carried by 4+ tickets. Reuse does not change accuracy (N1b, LLMR), so the cap only stops one miss from ending many tickets. |
| X4 **[new]** | Per-game dollar cap per wave: the sum of stakes on tickets carrying any leg from one game is at most 50% of the wave's dollars. This is an exposure rule: one game's outcome should not settle most of a wave. It makes no accuracy claim. |

### 4.6 Dabble 16-leg slips

| ID | Rule |
|---|---|
| D1 | Exactly 16 legs, or no slip (`SHORT_NO_SLIP`). Blaine places Dabble slips himself. |
| D2 | Rank by `p` (P5); one leg per player. No per-game cap: CLA-401 retired CLA-362's Dabble game cap, finding that same-game same-side NHL blocks survived 51 against 47.0 expected. |
| D3 **[new]** | `p > 0.75` gets no extra weight in ranking: within 0.02 ties, prefer the leg that adds a game (N3: over-0.75 legs were no better in period A). |
| D4 | NHL slates: finalize after the 2:30 PM PT goalie and injury reports. |
| D5 **[new, flag only]** | `FLAG_NHL_SOG` on NHL shots-on-goal legs (p 0.651 against a 0.55 hit rate, 111 legs, one of 16 stat cells). Not a veto. |

### 4.7 Pre-bet audit and post-mortem

| ID | Rule |
|---|---|
| A1 | Immutable pre-bet snapshot per ticket. Record `bid`, `ask`, `w` and `p̂` per leg; CLA-699 found placed rows lack the bid. |
| A2 **[new]** | Pre-bet row adds E (T1), legs count, the T2 verdict, reuse count per leg (X3) and the share of stake per game (X4). |
| A3 **[new]** | Post-mortem per ticket: misses against expected misses at `p̂` (N5 form). Attribute each miss to a class (`*PROT` <96, NCAAB, wide, reuse, other). Aggregate weekly by legs-per-ticket bucket. |
| A4 | Never `--skip-audit`. Verify fills in `data/real_kalshi_combos.jsonl` and `data/real_bets/`. |

## 5. Worked examples

All five use the Dec 28 04:31 PT pool (prices only) or hypothetical stakes. None is a bet recommendation.

**E1 — 100x ladder request, $2.50, Dec 28 04:31 snapshot.**
1. G1 scan: 126 `*PROT` YES legs. 17 ask 96¢+, but all 17 are quoted 5¢ or wider (for example Jaden McDaniels REB 3+ at 0.99/0.93, mid 0.96, w 0.06), so V2 vetoes them. 0 anchors.
2. G2–G4: 40 tight legs in 14 games, multiplying to 10.4x. After T5 (2 per game line family): 27 legs, 4.5x.
3. Verdict: `NO_TICKET_AT_SNAPSHOT`. Do not top up with the 14 vetoed `*PROT` legs at 85–95¢. They would reach 34.1x and add about 0.7 expected misses beyond the mid estimate.
4. Re-run after 2:30 PM PT. Tell Blaine the ticket was not placed.

**E2 — edge budget on a 30-leg ticket.** 25 compliant legs (P1, w ≤ 0.04) contribute E = 0. Two wide game lines scored at the bid (0.95 against a mid of 0.98) add 2 × ln(0.95/0.98) = −0.062, which already fails T1 at −0.05. Replace them with tight lines.
- Now add 5 `*PROT` YES at 92¢ (mid 0.915): each contributes ln(0.845/0.915) = −0.080, so E = −0.40.
- The win probability is about e^−0.40 = 0.67 of fair. T1 fails, and T2 fails too (over 20 legs with vetoed legs).
- Fix: drop the five and switch to other players' 96¢+ tight floors, or to tail boosters.

**E3 — same-game cap (T5) on MIN–DEN.**

| Leg | Ask / bid | Mid | Kept? |
|---|---|---:|---|
| `KXNBASPREAD-…MIN21` NO | 0.98 / 0.97 | 0.975 | yes |
| `KXNBASPREAD-…DEN30` NO | 0.98 / 0.95 | 0.965 | yes |
| `KXNBATEAMTOTAL-…DEN138` NO | 0.97 / 0.95 | 0.960 | dropped (T5) |
| `KXNBATEAMTOTAL-…MIN96` YES | 0.95 / 0.92 | 0.935 | dropped (T5) |

Both kept legs are "no blowout" legs and cannot both miss, so they pair safely. The `*PROT` legs in this game (McDaniels and others) fall under the one-per-player rule only. T5 is optional (exposure only).

**E4 — exposure cap X3 across a 4-rung wave at $2.50.** The 100x, 250x, 500x and 1000x tickets all want the same tight NHL tail NO, `KXNHLTEAMTOTAL-26DEC28TBCAR-TB6` (0.97/0.93). Its w = 0.04 passes P1. X3 allows it on 3 tickets ($7.50). The fourth ticket takes the next booster by S1, `KXNHLTEAMTOTAL-26DEC28LAVAN-VAN6` NO (mid 0.945), which also adds a different game (X4).

**E5 — Dabble 16 from a hypothetical 22-leg board.**
1. Rank by `p`.
2. Drop the second leg on any player. Suppose 3 legs fall out, leaving 19.
3. Take the top 16. Suppose legs 16 and 17 sit at p 0.78 and 0.765, and 0.78 would be a third leg from one game. They are within 0.02, and the 0.78 leg is above 0.75, so D3 prefers the 0.765 leg if it adds a new game.
4. If fewer than 16 remain, return `SHORT_NO_SLIP`. Never pad with a duplicate player.
5. On NHL nights, re-run after 2:30 PM PT.

## 6. Shadow-output schema

`cla716.leg_rule.v1`, one row per candidate leg per build:

```json
{"schema":"cla716.leg_rule.v1","built_pt":"2026-12-28T04:31:01-08:00","ticker":"KXNHLTEAMTOTAL-26DEC28TBCAR-TB6","side":"no","sport":"nhl","cls":"TAIL","game_key":"26DEC28TBCAR","player":null,"protected":false,"ask":0.97,"bid":0.93,"w":0.04,"mid":0.95,"p_hat":0.95,"p_src":"mid","gate":"G3","vetoes":[],"flags":[],"rank_key":0.95,"tie":[0.04,0.97],"reuse_in_wave":0,"pregame":true}
```

`cla716.ticket_rule.v1`, one row per proposed ticket:

```json
{"schema":"cla716.ticket_rule.v1","label":"D28_100X","rung":100,"stake_usd":2.5,"n_legs":0,"legs":[],"E":0.0,"T2":"PASS|FAIL_LONG_DIRTY","max_game_line_family":0,"leg_reuse_max":0,"game_stake_share_max":0.0,"exp_miss_p_hat":0.0,"p_allhit_p_hat":0.0,"p_allhit_ask":0.0,"verdict":"BUILD|NO_TICKET_AT_SNAPSHOT|LINT_FAIL","reasons":[]}
```

`cla716.dabble_slip.v1`: `slip_date`, `n_legs` (must be 16), `legs[{player, event_id, stat, side, line, p}]`, `max_per_game`, `dup_players` (must be 0), `flags` (`FLAG_NHL_SOG`), `verdict` (`SLIP|SHORT_NO_SLIP`).

`cla716.postmortem.v1`, per settled ticket: `misses`, `exp_miss_p_hat`, `miss_classes{PROT_LT96, NCAAB, WIDE, REUSE, OTHER}`, `legs_bucket`.

## 7. Prototype (Python, unexecuted specification)

```python
import math

def leg_p_hat(leg):
    """P1-P3. Returns (p_hat, src, vetoes)."""
    ask, bid = leg["ask"], leg.get("bid") or 0.0
    w = round(ask - bid, 4) if bid > 0 else None
    mid = (ask + bid) / 2 if bid > 0 else ask
    vetoes = []
    if leg["sport"] == "ncaab":
        vetoes.append("V1_NCAAB")
    if leg.get("player") and leg["side"] == "no":
        vetoes.append("V3_PLAYER_NO_CEILING")
    if leg.get("player") and leg["side"] == "yes" and not leg.get("protected"):
        vetoes.append("V3_UNPROTECTED_YES_PROP")
    if not leg.get("pregame", True):
        vetoes.append("V4_STARTED")
    if leg.get("protected") and leg["side"] == "yes":
        if ask < 0.96 or w is None or w > 0.04:
            vetoes.append("V2_PROT_FLOOR_OR_WIDE")
            prior = 0.845 if ask >= 0.90 else 0.83
            return min(prior, mid), "class_prior", vetoes, w, mid
        return mid, "mid", vetoes, w, mid
    if w is None or w > 0.04:
        return (bid if bid > 0 else ask - 0.03), "bid", vetoes, w, mid
    if mid < 0.85:
        vetoes.append("V5_LT85")
    return mid, "mid", vetoes, w, mid

def edge_budget(legs):
    """T1 corrected: sum ln(p_hat / mid); 0 for P1 legs."""
    return sum(math.log(l["p_hat"] / l["mid"]) for l in legs)

def t2_long_gate(legs):
    if len(legs) <= 20:
        return "PASS"
    dirty = [l for l in legs if l["vetoes"] or l["mid"] < 0.85
             or (l["gate"] != "G1" and (l["w"] or 1) > 0.02)]
    return "PASS" if not dirty else "FAIL_LONG_DIRTY"

def build_ticket(cands, rung, wave_reuse, stake, use_t5=False):
    """Greedy: S1/S2 order, T4 one-per-entity, optional T5, X3 reuse cap,
    stop at rung (ask-product proxy)."""
    order = sorted(cands, key=lambda l: (-l["p_hat"], l["w"] or 1, -l["ask"]))
    out, players, lines, fam_n, logm = [], set(), set(), {}, 0.0
    for l in order:
        if l["vetoes"]:
            continue
        if l.get("player") and l["player"] in players:
            continue                                   # T4 one per player
        line_key = (l["game_key"], l["series"])
        if line_key in lines:
            continue                                   # T4 one per game line
        if use_t5 and not l.get("player") and fam_n.get(l["game_key"], 0) >= 2:
            continue                                   # T5 (exposure only)
        if wave_reuse.get(l["ticker"], 0) >= 3:
            continue                                   # X3: switch, never tighten
        out.append(l)
        if l.get("player"):
            players.add(l["player"])
        lines.add(line_key)
        if not l.get("player"):
            fam_n[l["game_key"]] = fam_n.get(l["game_key"], 0) + 1
        logm += -math.log(l["ask"])
        if logm >= math.log(rung):
            break
    if logm < math.log(rung):
        return {"verdict": "NO_TICKET_AT_SNAPSHOT", "legs": out,
                "mult": round(math.exp(logm), 1)}
    E = edge_budget(out)
    verdict = "BUILD" if E >= -0.05 and t2_long_gate(out) == "PASS" else "LINT_FAIL"
    return {"verdict": verdict, "legs": out, "E": E, "stake_usd": stake}
```

The ask product is a proxy for the RFQ quote. In production, rung attainment is the maker's quote (T3), and the greedy loop should stop when the quote, not `logm`, reaches the rung. `wave_reuse` counts how many already-built tickets in the wave carry each ticker; the caller updates it after each ticket.

## 8. Promotion criteria

| Rule | Shadow metric | Promote when (forward, untouched dates only) |
|---|---|---|
| T1 edge budget | ticket E against realized misses minus `exp_miss_p_hat` | ≥ 10 dates, ≥ 150 tickets; tickets failing T1 miss ≥ 0.5 more legs per ticket than passers, t ≥ 3.0 |
| T2 long-ticket gate | excess misses per ticket, gate-pass against gate-fail long tickets | ≥ 10 dates, ≥ 100 long tickets; gate-pass excess within ±0.3 of 0 and gate-fail ≥ +0.6, t ≥ 3.0 |
| X3 / X4 exposure caps | share of wave dollars lost to single-leg misses | Exposure rules: Blaine's call on risk preference. No t-stat is needed, since they do not claim accuracy. |
| S1 rank by mid | top-K hits, mid against any challenger | Challenger replaces the mid only at t ≥ 3.0 on ≥ 10 dates and ≥ 300 legs (the CLA-682 board rule) |
| D3 / D5 Dabble | slip legs hit per 16 | ≥ 15 slates; D5 needs NHL SOG hit − p ≤ −5 pp at t ≥ 3.0 |

Every promotion also needs: paper-testing on single contracts first; an entry in the multiple-testing ledger; Backtest 05 first; one untouched holdout (Dec 27+ stays sealed for research); and Blaine's explicit yes.

**Multiple-testing ledger for this pass:** about 125 comparisons:

| Test | Comparisons |
|---|---:|
| N1 (25 cells × 2 alternative weights) | 50 |
| N1b | 15 |
| N2 | 24 |
| N3 | 4 |
| N4 | about 20, descriptive |
| N5 | 12 |

The Bonferroni two-sided 5% bar across them is z ≈ 3.5. Nothing new clears it except the `*PROT` <96¢ shortfall, which was already established and whose SE rests on only 6 dates. The isotonic-model NCAAB ranking loss is t −3.2. The long-ticket excess misses are z 2.8 per bucket. No rule here is promoted.

## 9. Open items for Blaine

1. Long-ticket gate T2: under the standing orders, are tickets of more than 20 legs ever wanted? The rungs need them when legs are 95¢+ (N7: 90 legs for 100x at 95¢ on the ask product).
2. Per-leg exposure cap X3 (3 tickets per leg per wave) is a risk preference, not a hit-rate fix. Confirm or adjust.
3. A1: record bid and ask per leg at placement. This needs a placer change, so it is a recommendation only.

## 10. Caveats

- `tl.jsonl` asks are the placement-time asks recorded on tickets, and some legs have several asks across tickets. N4 uses the maximum, N1 the per-row ask, N5 the per-row ask.
- Payout semantics follow CLA-401: a standard combo pays $0 on one miss (33 of 33 fills), and "Protected" means the `*PROT` series exit protection. My first draft used CLA-362's "one miss forgiven" premise. I corrected it before finishing, after reading the CLA-401 note: N5's ≤1-miss column is now a diagnostic, and N7 uses all-hit. Neither change alters a rule, because the edge-ratio argument holds under both payouts.
- N2's one-leg-per-game cap leaves few PROPS slates (4–9 dates), because the tracked panel has no player id.
- Dabble data ends Dec 11; nothing newer is graded on disk.
- `python3` was not run. Every number comes from inline `jq`; the programs and goldens are in `CLA-716_scripts/README.md`.
