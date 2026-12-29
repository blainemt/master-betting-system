# CLA-384 — Leg-Selection Rules: Niche open models / repos

Date: 2026-12-27, about 8:51–9:15 PM PT. Author: Claude Architect, Worker 3. Research and specification only. I opened no database, edited no production code, placed no order, sent or accepted no RFQ, restarted no daemon and made no git commit. I read no result for any game on or after Dec 27, 2026. The Dec 27 pool used for the worked examples holds pre-game quotes only.

Only `jq` ran in this session; every `python3` form was refused. All programs are in `research/claude_architect/reports/CLA-384_scripts/README.md`, exactly as run. The Python port `cla384_leg_rules.py` was written against them and has **not been executed**.

---

## Executive summary

The repos listed under "Niche open models / repos" (`research/discovery/external_models_gap_audit_2026-12-23.md:52-57`) are edge-nba/edge-models (isotonic calibration plus EV), SharpLab (CLV and line shopping), ryanfrigo (forward evidence gate and category auto-block), OctagonAI (edge-vs-book gate, half-Kelly, 5-gate risk engine), and Homerun/ayan-goel (order-book recording and shadow-fill replay). CLA-196 rejected all of them as probability or selection signals, and CLA-286 built the shadow fields. This brief turns those results, plus eight new walk-forward looks, into rules.

1. **No repo signal becomes an inclusion rule.** The leg probability is the tight-quote Kalshi mid, re-quoted just before placement. The production model's gap from the mid is display-only, in both directions.
   - In NBA and NHL, `cal_p` sits within 2c of the mid on 96% of 85–97c legs. Brier is identical to four decimals (T1).
   - Where the model disagrees, it is wrong both ways. In NCAAB, 965 legs the model rated at least 5c below the mid hit at the mid (−0.17 pp, SE 1.06). 475 legs it rated at least 5c above the mid hit 1.4 pp below it.
   - `min(cal_p, mid)` raises Brier by 0.0016 (SE 0.0008), all of it in NCAAB.
2. **No record-based auto-blocks or caps (ryanfrigo).** I flagged sport-and-class cells by their trailing three-slate record (T2). Non-`*PROT` "cold" cells then ran +0.68 pp above ask (SE 1.99, 573 legs) and "hot" cells −0.47 (SE 1.96). The whole `*PROT` deficit is the sub-96c price floor. Cold-cell `*PROT` legs at 96c+ went 72 for 72; under 96c they hit 83.6% against an 88.6c ask.
3. **The `*PROT` YES 96c floor is re-confirmed at ticket level (T3).** 54 placed tickets carried a sub-96c `*PROT` leg. They won 0 times against 1.82 expected at ask, and each had 1.03 more misses than its asks implied, against 0.15 for the other 285 tickets. `NEW_CATEGORY` adds nothing as a ticket veto.
4. **Re-quote rule (SharpLab CLV turned into a pre-bet check, T5).** Admit and price a leg at the smaller of its selection mid and its latest mid. Legs whose price fell by 2c or more before the close (a third of NBA/NHL legs) hit 1.75 pp below their first ask (SE 0.92), with the truth between the first ask and the last mid. CLV stays a post-mortem field only.
5. **New candidate rule R-EFF: rank by spread efficiency, not by mid. Shadow only, not promoted.**
   - The mid is calibrated at every quote width. The ask overstates the hit rate by 0.1 pp on 1c-wide quotes but by 1.7–2.2 pp on 3–5c quotes (T8).
   - On the Dec 27 pool, ranking admitted legs by `ln(mid)/ln(ask)` reaches each ask-product multiplier with about half the legs (T7). True win probability doubles: at 100x, 0.70% against 0.34% (40 legs against 85).
   - Value per $1 at the ask product rises from $0.31–0.37 to $0.69–0.77. The rank-by-mid figure matches the $0.40 per $1 that CLA-290 measured on real large tickets.
   - Promotion needs forward fill-price evidence (§8).
6. **Dabble: rank by the engine's p, never by isotonic.** On 659 test legs the engine is calibrated within its standard error (+2.8 pp under-confident, SE 2.2). Pooled isotonic has a worse Brier score in all five bands (T4). Always exactly 16 legs, one per player.
7. **Capacity on the Dec 27 pool (NBA and NHL only; no game lines or tail totals).**
   - 378 of 1,310 legs pass the vetoes: 9 `*PROT` floors and 369 safest-rung NO ceilings over 176 players.
   - The 9 `*PROT` floors alone reach 1.40x at ask.
   - Every 100x–1000x ticket from this pool is therefore 88–100% player NO ceilings at their safest rung. If Blaine reads "no player NO ceiling traps" as "no player NO ceilings at all", no ladder rung is buildable from this pool.

---

## 1. Scope and prior work

| Repo (audit line 53–57) | Recipe | Prior verdict | Rule it becomes here |
|---|---|---|---|
| LeSingh1/edge-nba, edge-models | isotonic calibration + EV selection | CLA-196 REJECT. Isotonic EV picks at 90c+ hit 4.1 pp below ask. | §5 R1, R2: admit and rank on the mid; model gap display-only |
| xpoes123/SharpLab | CLV tracking, line shopping | CLA-196: valid post-mortem, not pre-bet | §5 R3 re-quote; §7 post-mortem CLV field |
| ryanfrigo/kalshi-ai-trading-bot | forward evidence gate, category auto-block | CLA-196: auto-block anti-predictive | §5 C-rules: structural caps only, no record-based blocks |
| OctagonAI/kalshi-trading-bot-cli | edge-vs-book gate, half-Kelly, 5-gate risk | CLA-196: EV gate fails; half-Kelly lost $1,137 on $65,450 | §5 S1: flat dollar stakes set by Blaine; the "gates" are the veto list |
| Homerun, ayan-goel bot | L2 recording, shadow-fill replay | not a leg-probability model | §5 R-EFF and §7 fill-quality field; research never sends RFQs |
| polbots / 0xinsider leaderboards | Polymarket wallets | out of scope (tennis and soccer) | none |

The CLA-286 shadow fields carried forward are `NEW_CATEGORY`, `MODEL_GAP_WARN`, `clv_c`, `PROT_FLOOR_OK` and `NEEDS_PROT_TWIN`. CLA-286 corrected CLA-196 on one point. On raw `cal_p`, legs flagged at a 2c gap beat the mid by +0.52 pp (SE 0.77). Do not cite CLA-196's −1.6/−4.1 pp against raw `cal_p`.

---

## 2. Data and method

| Panel | Source extract | Test rows | Dates | Sports |
|---|---|---:|---|---|
| Tracked legs, last pre-game quote, `cal_p`, result | `CLA-196_scripts/wf_trk_iso.jsonl` | 8,375 tight legs at a mid of 85–97c (T1); 7,208 at 85–95c (T8) | Dec 10–26 (14 test dates) | NBA, NHL, NCAAB |
| Tracked legs, first ask and last mid | `CLA-286_scripts/s4_trk_flags.jsonl` | 10,477 tight legs, first ask 85–95c | Dec 3–26 (19 dates) | NBA, NHL, NCAAB |
| Placed ticket legs with sport-class cell | `CLA-286_scripts/s2_wf_placed.jsonl` | 7,265 (date index ≥ 10) | Oct 21–Dec 26 | NBA, NFL, NHL, NCAAB, NCAAF |
| Placed tickets | `CLA-286_scripts/s5_ticket_replay.jsonl` | 339 tickets, 10,914 legs | 42 slates through Dec 26 | same |
| Graded Dabble legs on real slips | `CLA-196_scripts/wf_dabble_iso.jsonl` | 659 (Nov 10 onward) | 29 dates | NBA, NHL, NFL |
| Dec 27 pre-game pool (prices only) | `CLA-286_scripts/shadow_legs_2026-12-27.jsonl` | 1,310 | Dec 27 | NBA 1,201, NHL 109 |

Method:

- **Information set.** Every probability is the quote or score that existed before the prediction time. T2's cell state at slate *t* uses only the three placed slates before *t*.
- **Walk-forward.** Walk-forward isotonic fits come from CLA-196, fitted only on earlier dates.
- **Errors and metrics.** Standard errors are clustered by slate date, with the G/(G−1) factor. Brier differences are paired and clustered the same way.
- **Live sports.** "live5" means NBA and NHL. They are the only live-eligible sports in the tracked panel. NCAAB is reported separately because it is research-only.
- **What a win means.** A ticket "win" in T3 means every leg hit. Protected Picks payouts on partial tickets are not modeled.

**Holdout.** The Dec 27 slate is untouched. I read only its pre-game quotes for the worked examples, and its results stay sealed (CLA-296 lock).

---

## 3. Results

### T1. Does the model's disagreement with the mid select or veto legs? (edge-nba/OctagonAI EV gate)

Tight quotes (width ≤ 5c), mid 85–97c. The band is `cal_p − mid`. "Gap" is hit minus mid.

| Sports | Band | n | Dates | Games | Hit | Mid | `cal_p` | Gap pp (SE) | Brier mid | Brier min(c, mid) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA+NHL | −5 to −2c | 19 | 7 | 14 | 84.21% | 87.55% | 85.01% | −3.34 (10.5) | 0.1305 | 0.1296 |
| NBA+NHL | within ±2c | 4,963 | 12 | 148 | 91.19% | 90.41% | 90.87% | +0.78 (0.42) | 0.0797 | 0.0797 |
| NBA+NHL | +2 to +5c | 165 | 10 | 77 | 86.67% | 88.03% | 90.41% | −1.36 (1.83) | 0.1151 | 0.1151 |
| NBA+NHL | all | 5,147 | 12 | 148 | 91.02% | 90.32% | 90.84% | +0.70 (0.42) | 0.08098 | 0.08098 |
| NCAAB | ≤ −5c | 965 | 12 | 345 | 90.88% | 91.05% | 79.87% | −0.17 (1.06) | 0.0820 | 0.0956 |
| NCAAB | −5 to −2c | 429 | 12 | 223 | 92.07% | 91.77% | 88.35% | +0.30 (1.74) | 0.0727 | 0.0743 |
| NCAAB | within ±2c | 836 | 12 | 292 | 90.55% | 92.04% | 92.24% | −1.49 (1.14) | 0.0836 | 0.0833 |
| NCAAB | +2 to +5c | 523 | 11 | 276 | 93.88% | 91.77% | 95.00% | +2.11 (1.50) | 0.0581 | 0.0581 |
| NCAAB | ≥ +5c | 475 | 12 | 254 | 87.79% | 89.19% | 96.64% | −1.40 (1.63) | 0.1043 | 0.1043 |
| All | all | 8,375 | 14 | 529 | 91.01% | 90.68% | 90.18% | +0.33 (0.20) | 0.08083 | 0.08244 |

The paired Brier difference, min(c, mid) minus mid, is +0.00161 (SE 0.00078, z = 2.1) over all legs, and 0.00000 in NBA+NHL.

**Reading.**
- In live sports the model has almost nothing to say beyond the mid. No band differs from the mid by more than its standard error, and the one band with more than 100 legs where the model is higher (+2 to +5c) ran *below* the mid.
- In NCAAB, model dissent of 5c or more in either direction carries no information about the outcome.
- **Rule R1:** `p_leg` = mid. The model can never raise it. Model dissent does not lower it automatically either (see R2 for the display flag).

### T2. Category auto-block by trailing record (ryanfrigo)

Each placed leg's sport-and-class cell is labeled by the gap between hits and ask over the previous three placed slates. COLD means a gap of −3 pp or worse, HOT +3 pp or better, and THIN fewer than 30 legs in the window. Test legs are those with date index ≥ 10.

| State | Class | n | Dates | Hit | Ask | Gap pp (SE) | Trailing gap pp |
|---|---|---:|---:|---:|---:|---:|---:|
| COLD | non-`*PROT` | 573 | 11 | 87.78% | 87.10% | +0.68 (1.99) | −5.13 |
| HOT | non-`*PROT` | 569 | 10 | 85.24% | 85.71% | −0.47 (1.96) | +3.72 |
| NEUTRAL | non-`*PROT` | 2,636 | 21 | 87.48% | 87.33% | +0.15 (0.87) | +0.37 |
| THIN | non-`*PROT` | 2,697 | 32 | 84.02% | 84.32% | −0.30 (0.57) | — |
| COLD | `*PROT` | 420 | 4 | 86.43% | 90.16% | −3.73 (3.05) | −4.78 |
| THIN | `*PROT` | 370 | 6 | 78.65% | 86.49% | −7.84 (6.33) | — |

`*PROT` cells split by the 96c floor (T2b):

| State | Ask ≥ 96c | Ask < 96c |
|---|---|---|
| COLD | 72 of 72 (100%, ask 97.6c) | 348 legs, 83.62% against 88.62c |
| THIN | 17 of 17 (100%, ask 96.8c) | 353 legs, 77.62% against 86.00c |

**Reading.** A cell's recent record does not predict its next slate. Cold non-`*PROT` cells ran above ask. The `*PROT` "cold" signal is the sub-96c price floor measured again: above 96c, cold cells went 72 for 72. **Rule C0:** do not auto-block, down-weight or cap any sport, class or market family because of its recent results. Caps are structural only (§5).

### T3. Ticket-level veto replay (placed tickets)

| Group | Tickets | Slates | All-leg wins | Expected at ask | Legs | Misses | Expected misses | Extra misses per ticket | Stake |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 339 | 42 | 6 | 13.75 | 10,914 | 1,687 | 1,590.2 | +0.29 | $584.39 |
| With a sub-96c `*PROT` leg | 54 | 7 | 0 | 1.82 | 2,460 | 331 | 275.6 | +1.03 | $94.48 |
| No sub-96c `*PROT` leg | 285 | 39 | 6 | 11.93 | 8,454 | 1,356 | 1,314.6 | +0.15 | $489.91 |
| …and no `NEW_CATEGORY` leg | 177 | 28 | 4 | 7.38 | 5,662 | 841 | 806.9 | +0.19 | $309.71 |

**Reading.** The sub-96c `*PROT` veto removes the worst tickets: seven times the extra misses per ticket. Dropping `NEW_CATEGORY` tickets as well does not help (+0.19 against +0.15). **Rules:** V5 is a hard veto. `NEW_CATEGORY` stays display-only.

### T4. Dabble engine calibration against isotonic (edge-nba calibrator on Dabble)

| Engine p band | n | Dates | Hit | Mean p | Gap pp (SE) | Brier, engine p | Brier, pooled isotonic |
|---|---:|---:|---:|---:|---:|---:|---:|
| < 50% | 20 | 5 | 45.00% | 47.46% | −2.46 (6.08) | 0.2470 | 0.3461 |
| 50–60% | 211 | 13 | 60.19% | 55.41% | +4.78 (3.98) | 0.2408 | 0.2480 |
| 60–70% | 223 | 18 | 65.92% | 64.03% | +1.89 (3.63) | 0.2251 | 0.2270 |
| 70–80% | 109 | 17 | 77.06% | 76.25% | +0.81 (3.56) | 0.1781 | 0.2100 |
| 80%+ | 96 | 10 | 91.67% | 87.83% | +3.84 (2.02) | 0.0759 | 0.0798 |
| All | 659 | 29 | 69.04% | 66.26% | +2.79 (2.20) | 0.2013 | 0.2131 |

**Reading.** The engine is slightly under-confident and calibrated within its standard error. Isotonic is worse in every band, so it is never used to rank Dabble legs. Only 96 graded slip legs in 10 dates had p ≥ 80%, so a 16-leg slip at 80%+ is not reliably available from what has been on real slips.

### T5. First quote against close (SharpLab CLV as a pre-bet check)

Tight tracked legs with a first ask of 85–95c. `clv` compares the last pre-game mid with the first ask: `neg` ≤ −2c, `pos` ≥ +2c.

| Sports | CLV | n | Dates | Hit | First ask | Last mid | Hit − first ask pp (SE) | Hit − last mid pp (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA+NHL | flat | 3,933 | 19 | 89.30% | 89.49% | 89.05% | −0.20 (0.42) | +0.24 (0.45) |
| NBA+NHL | neg | 2,057 | 19 | 87.80% | 89.55% | 86.24% | −1.75 (0.92) | +1.56 (0.81) |
| NBA+NHL | pos | 183 | 17 | 87.98% | 87.78% | 90.58% | +0.20 (1.84) | −2.60 (2.10) |
| NBA+NHL | all | 6,173 | 19 | 88.76% | 89.46% | 88.16% | −0.70 (0.46) | +0.60 (0.49) |
| NCAAB | neg | 2,259 | 19 | 86.14% | 90.29% | 86.99% | −4.14 (1.56) | −0.85 (0.72) |
| NCAAB | all | 4,304 | 19 | 87.83% | 90.14% | 88.20% | −2.32 (0.94) | −0.38 (0.52) |

**Reading.** When a leg's price falls after selection, the selection price overstates it. The final mid understates it a little in NBA/NHL (+1.56, SE 0.81) and is about right in NCAAB. Taking the lower of the two is conservative by about 1.6 pp on falling legs and exact on flat ones, which is what CLA-375 adopted. **Rule R3** stands as written in §5. Rising prices (`pos`, only 183 legs) do not justify raising `p_leg`.

### T7. Multiplier efficiency: ranking by mid against ranking by spread efficiency

Dec 27 pool, the 378 admitted legs. Single tickets are built greedily until the product of asks reaches the target. `*PROT` floors come first, then NO ceilings. Caps: ≤ 5 legs per game, one leg per player. Spread efficiency is `e = ln(mid)/ln(ask)` (1.0 means paying the mid; lower is better).

| Ranker | Target (ask product) | Legs | Reached | P(win) at mid | Value per $1 at ask product | Expected misses | Mean width | Mean mid |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| by mid | 100x | 85 | yes (106.5x) | 0.343% | $0.366 | 5.48 | 2.22c | 0.936 |
| by mid | 250x | 93 | yes | 0.126% | $0.316 | 6.42 | 2.31c | 0.931 |
| by mid | 500x | 95 | no (334.5x cap) | — | — | — | — | — |
| by efficiency | 100x | 40 | yes (110.0x) | 0.696% | $0.765 | 4.64 | 1.20c | 0.884 |
| by efficiency | 250x | 47 | yes | 0.273% | $0.735 | 5.51 | 1.17c | 0.883 |
| by efficiency | 500x | 53 | yes | 0.131% | $0.711 | 6.20 | 1.15c | 0.883 |
| by efficiency | 1000x | 59 | yes | 0.064% | $0.687 | 6.88 | 1.14c | 0.883 |

Calibration support (T8, tracked legs, mid 85–95c):

| Sports | Width | n | Dates | Hit | Mid | Ask | Hit − mid pp (SE) | Hit − ask pp (SE) | Mean e |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA+NHL | 1c | 2,315 | 12 | 90.32% | 89.73% | 90.23% | +0.59 (0.51) | +0.09 (0.45) | 1.059 |
| NBA+NHL | 2c | 1,428 | 12 | 90.76% | 89.48% | 90.48% | +1.28 (0.70) | +0.28 (0.62) | 1.122 |
| NBA+NHL | 3–5c | 861 | 12 | 89.90% | 89.89% | 91.59% | +0.01 (1.25) | −1.69 (1.55) | 1.246 |
| NCAAB | 1c | 726 | 11 | 89.67% | 90.15% | 90.65% | −0.48 (1.57) | −0.98 (1.66) | 1.062 |
| NCAAB | 3–5c | 791 | 12 | 89.63% | 90.15% | 91.86% | −0.52 (1.34) | −2.23 (1.77) | 1.251 |
| All | 1c | 3,041 | 13 | 90.17% | 89.83% | 90.33% | +0.34 (0.45) | −0.16 (0.42) | 1.060 |
| All | 2c | 2,515 | 13 | 90.34% | 89.76% | 90.76% | +0.58 (0.45) | −0.42 (0.41) | 1.126 |
| All | 3–5c | 1,652 | 14 | 89.77% | 90.02% | 91.72% | −0.25 (0.86) | −1.95 (1.18) | 1.248 |

**Reading.**
- **Why it works.** The mid is the right probability at every width. So the cost of a leg is the half-spread you pay, and that cost compounds across 40–90 legs. A 3–5c quote costs about 1.7–2.2 pp of overstatement per leg; a 1c quote costs about 0.1 pp. Ranking by mid fills tickets with 93–96c legs whose half-spread is a large share of their small log-odds, so more legs are needed and more spread is paid.
- **Concordance, not independent evidence.** CLA-382 was written the same evening on the same Dec 27 seed. It ranked by κ = ln(ask)/ln(mid), which is 1/e and gives the same order. It reached 100x with 46 legs at P(win) 0.74%, against 84 legs and 0.41% ranked by mid. The two builders agree, but they share the pool, so this is one piece of evidence, not two.
- **The caveat.** The value figures assume the combo is priced at the product of leg asks. CLA-290 found real tickets of 21–50 legs filled at about 1.58 times that product ($0.40 per $1), and ≤ 8-leg tickets at the product ($0.92 per $1). Whether RFQ quotes pass the narrower spread through is the open question, and it is why R-EFF is shadow-only.

### T6. Capacity under the rules (Dec 27 pool)

- **`*PROT` floors only.** The 9 admitted floors reach 1.53x at mid and 1.40x at ask.
- **At ≤ 3 legs per game.** Using the safest NO rung per player, one leg per player, ranked by mid, the pool reaches a fair multiplier of 63x (57 legs, 19 games).
- **At ≤ 5 legs per game.** All four fair-multiplier rungs are reachable (S2 below).
- **Ranked by efficiency.** At ≤ 5 per game, all four ask-product rungs are reachable with 40–59 legs (T7).
- **Comparison.** CLA-377 measured ln capacity 6.08 (437x fair) at ≤ 3 per game on the Dec 27 8:53 AM pool of 38 games. This pool (1,310 legs, 19 games, no NFL) is thinner.

---

## 4. What the repo recipes become (verdict table)

| Recipe | Evidence | Rule status |
|---|---|---|
| Isotonic-calibrate the model and select on calibrated p − ask ≥ τ | CLA-196 (isotonic EV −4.1 pp at 90c+); T1 | **Rejected as an inclusion rule.** Display-only `model_gap`. |
| min(model, mid) as the leg probability | T1: +0.0016 Brier (z 2.1), NCAAB only | **Rejected.** Use min(selection mid, latest mid) (R3). |
| CLV as proof of edge | CLA-196; T5 | **Post-mortem only.** The re-quote rule R3 is its pre-bet form. |
| Category auto-block on negative record | CLA-196 (+1.5 pp); T2 | **Rejected.** Structural caps only. |
| `NEW_CATEGORY` (< 30 prior placed legs) | CLA-286; T3 | **Display-only.** Not a veto. |
| Half-Kelly sizing | CLA-196 (−$1,137) | **Rejected.** Flat dollar stakes set by Blaine (S1). |
| Edge-vs-book gate | CLA-196 | **Rejected.** |
| Risk "gates" | — | **Kept as the deterministic veto list V1–V8.** |
| L2 shadow-fill replay | — | **Becomes R-EFF**, the spread-efficiency ranker, plus the fill-quality post-mortem field. Shadow only. |

---

## 5. Leg-selection rules

The rules are listed in the order the pre-bet audit applies them. "Hard" means automatic. "Display" means printed on the leg card and never used to admit, rank or veto.

### 5.1 Leg probability and admission

- **R1 Leg probability (hard).** `p_leg` = mid of a quote no wider than 5c, taken at selection and again at placement. Never use `cal_p`, isotonic, devigged book or any repo score to raise `p_leg`. Rank and price on `p_leg`.
- **R2 Model dissent (display).** `MODEL_DISSENT = |cal_p − mid| ≥ 0.05`. Print it; do not veto (T1). In NBA/NHL it fired on 0 of 5,147 tight 85–97c legs.
- **R3 Re-quote (hard).** At placement, `p_leg = min(mid_selection, mid_now)`. Re-run V2–V5 on the current quote. If the leg now fails, drop it and refill from the next ranked leg. Never relax a veto to keep a rung's multiplier (CLA-377 rule L1).
- **R4 Rank (hard for the order of anchors; candidate R-EFF for fillers).** Anchors (`*PROT` floors, high-conviction winning-side YES game lines, vetted tail-total boosters) are placed first. Fillers are ranked by `p_leg` today. Under R-EFF (shadow), fillers would be ranked by `e = ln(mid)/ln(ask)` ascending, with ties broken by higher mid.

### 5.2 Vetoes (any one removes the leg)

| Code | Condition | Evidence |
|---|---|---|
| V1_SPORT | sport not in {NBA, NFL, NHL, NCAAF, MLB} for live tickets. NCAAB is research-only; soccer, tennis, UFC and others never. | standing orders |
| V2_WIDE | width > 5c or missing | CLA-125, CLA-363; T8 |
| V3_BAND_LOW | mid < 0.85 | brief (85%+ legs), CLA-357, CLA-361 |
| V4_PRICE98 | ask ≥ 0.98 (multiplier waste, w ≈ 0.9) | CLA-363, CLA-374 |
| V5_PROT_SUB96 | YES player prop whose `*PROT` twin ask is < 0.96. Every YES player prop must be the `*PROT` twin. | T3; CLA-286, CLA-359, CLA-377 (96c+ 79 of 79) |
| V6_TIGHTER_RUNG | a ceiling or floor rung that is not the safest rung passing V2–V5 for that player and stat. If the safest rung is at its exposure cap, switch player; never step to a tighter rung. | standing orders; CLA-306 |
| V7_START | in-play, or start time not verified | CLA-375; CLA-303 (pool start time +3 h trap) |
| V8_STALE_NEWS | NHL leg before the starting goalie is confirmed; any leg whose player injury status changed since selection and has not been re-checked | CLA-114, CLA-378 |
| V9_NFL_RUSH_NO | NFL rushing NO ceilings | CLA-321 (8 pts under ask) |

### 5.3 Exposure caps and independence (per ticket unless stated)

| Code | Cap | Why |
|---|---|---|
| C1 | One leg per player per ticket (floors, ceilings and breakouts combined) | Same-player stacks −3.8 pp (CLA-282); same-entity double misses 3.8× (CLA-362) |
| C2 | ≤ 5 legs per game and ≤ 25% of the ticket's legs from one game | Game share > 25% costs 0.43 log in fill price (CLA-372); same-game player props are independent against the mid (CLA-348, CLA-374 ρ 0.003–0.016) |
| C1b | NHL points NO ceilings: at most one per team per ticket | Same-team double misses 2.3× (CLA-385, written the same evening) |
| C3 | One game-line leg per game (moneyline, spread or game total) | Same-game lines correlate ρ 0.10–0.17 (CLA-374) |
| C4 | One tail-total booster per game; boosters only from vetted families (for example NHL NO Over 9.5 goals after goalie and referee checks) | CLA-364 (NHL NO 9.5 prior 0.925); per-source isotonic worse on 14 of 18 tail tables (CLA-196) |
| C5 | Within one wave, a player may appear on at most 2 tickets, and no two tickets may share more than 50% of their leg ids | Wave duplicate exposure (CLA-293, CLA-305). The cap value is structural and untested here. |
| C0 | No cap or block based on a sport's, class's or family's recent record | T2 |

Independence is checked two ways. Across games, residual correlation is 0 (CLA-087, CLA-374). Within a game, C1–C3 must pass. There is no copula overlay (CLA-104 null).

### 5.4 Ladder rungs (100x, 250x, 500x, 1000x)

- **L1 Capacity gate.** Build a rung only if the admitted, capped pool reaches the rung's fair multiplier plus 0.5 in log terms (CLA-377). With R-EFF the check is on the ask product, adjusted by the measured RFQ factor.
- **L2 Expected misses.** Report `Σ(1 − p_leg)` on the card. At fixed multiplier M, P(win) = R/M, where R is the true-to-priced ratio (CLA-356). Leg selection can only raise R.
- **L3 Right-tail breakouts.** These are YES legs on high rungs. They are not combo legs: as YES player props they must be `*PROT` at 96c+, which a breakout never is. Paper-test them on single contracts only (CLA-378: ladder breakouts are calibrated at the mid).
- **S1 Stakes.** Blaine sets the dollars per ticket. Never use Kelly or units. Always pass `--stake`.

### 5.5 Dabble 16-leg slips

- **D1.** Exactly 16 legs, one per player, ≤ 4 per game.
- **D2.** Rank by the engine's p (T4), or by the tight Kalshi mid where a twin market exists (CLA-290: mid 230 of 240 legs, the best of the rankers tested). Never use isotonic or edge.
- **D3.** Shadow floor p ≥ 0.70 for every leg. If 16 qualifying legs are not available, report that and do not pad.
- **D4.** NHL legs only after the 2:30 PM PT goalie and injury reports.
- **D5.** The card shows expected hits `Σp` and `P(16/16) = Πp`. Blaine places the slip.

---

## 6. Worked examples (Dec 27 pre-game pool; results sealed)

Stakes are illustrative ($2.50 per ticket). No ticket was or will be placed from this.

### 6.1 One player, every market (V5, V4, V6, C1)

Dylan Harper (SAS, game 401910202):

| Leg | Ask / mid / width | Rule outcome |
|---|---|---|
| REB 2+ YES | 0.97 / 0.96 / 2c | **Admit** as its `*PROT` twin, if the twin's ask is ≥ 0.96 at placement (R3). CLA-303: the `*PROT` mid equals the standard mid. |
| AST 2+ YES | 0.98 / 0.965 / 3c | V4_PRICE98 |
| PTS 15+ YES | 0.90 / 0.895 / 1c | V5_PROT_SUB96. Do not "light-rescue" it (CLA-377). |
| AST NO 10 (fewer than 10) | 0.92 / 0.905 / 3c | Admitted as a leg, but C1 allows one Harper leg per ticket, and his REB floor anchor takes the slot. |
| 3PT, REB and PTS NO at lower rungs | 0.56–0.79 mid | V3_BAND_LOW |

Kevin Durant (HOU, game 401910195) has three admitted safest-rung NO ceilings, all 1c wide: 3PT under 4 (0.885), REB under 8 (0.885) and PTS under 30 (0.875). C1 keeps one. Rank-by-mid keeps 3PT or REB (0.885). R-EFF keeps PTS under 30 (e = 1.045 against 1.048), because the same 1c spread is a smaller share of a lower price. Durant's AST YES 2+ at 0.87 is V5. His AST NO 8 at 0.98 is V4. The next AST rung (NO 6, mid 0.825) is V3, so he has no AST leg.

### 6.2 Pool funnel (S1)

1,310 candidates (NBA 1,201, NHL 109; no NCAAB, no game lines, no tail totals, no NFL):

| Veto | Legs |
|---|---:|
| V3_BAND_LOW | 733 |
| V5_PROT_SUB96 | 437 |
| V4_PRICE98 | 21 |
| V6_TIGHTER_RUNG | 7 |
| V2_WIDE | 2 |

A leg can carry more than one veto.

Admitted: 378 legs, of which 9 are `*PROT` floors (9 players, 5 games) and 369 are NO ceilings (176 players, 19 games).

Booster gap: the pool held no NHL game tail-total legs (CLA-377 saw the same on the 8:53 AM pool). So the booster slots C4 stay empty. Do not substitute player NO ceilings and call them boosters.

### 6.3 A four-rung wave ranked by mid (S2; targets are fair multipliers at mid)

Caps: C1, C2 (≤ 5 per game), C5 (player on ≤ 2 tickets). `*PROT` floors first.

| Rung (fair) | Legs | `*PROT` floors | Fair multiplier at mid | Multiplier at ask product | P(all hit) at mid | Expected misses | Games | Reused players | Fair payout on $2.50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100x | 75 | 9 | 105.0x | 45.3x | 0.953% | 4.51 | 18 | 0 | $262.43 |
| 250x | 84 | 9 | 260.7x | 98.0x | 0.384% | 5.37 | 18 | 75 | $651.68 |
| 500x | 65 | 0 | 514.4x | 268.3x | 0.194% | 5.95 | 18 | 9 | $1,285.95 |
| 1000x | 69 | 0 | 1,091.7x | 533.2x | 0.092% | 6.64 | 18 | 56 | $2,729.18 |

**What the example shows.**
- **Spread compounding.** Ranked by mid, a ticket at 105x fair prices at only 45x on the ask product, because 75 half-spreads compound. That is before any RFQ markup (CLA-290: about 1.58× on 21–50 legs).
- **The C5 cap reshapes the wave.** The cap is two tickets per player. The 100x and 250x tickets use up the 9 `*PROT` floors and the top-ranked ceilings, so the 500x and 1000x tickets carry no `*PROT` floor. They also share fewer players with the earlier tickets.
- **What Blaine sees.** The card he would see for the 100x rung reads: "75 legs, 18 games, max 5 per game, 9 `*PROT` floors at 96–97c, expected misses 4.5, P(win) at mid 0.95%, posted multiplier must be ≥ 105x for fair value."

### 6.4 The same pool ranked by spread efficiency (T7; targets are ask products)

At 100x ask product, R-EFF needs 40 legs (mean width 1.2c, mean mid 0.884) against 85 legs ranked by mid. That makes P(win) 0.70% against 0.34%, and the $2.50 ticket's fair value $1.91 against $0.92 before RFQ markup. At 1000x ask product, R-EFF needs 59 legs, with P(win) 0.064%, while rank-by-mid cannot reach the rung.

R-EFF's first fillers are 1c-wide NO ceilings at the bottom of the band (e = 1.039), for example:
- Austin Reaves 3PT under 5 (ask 0.86, mid 0.855)
- Ivica Zubac PTS under 20 (0.86/0.855)
- Jalen Suggs AST under 10 (0.86/0.855)
- Klay Thompson 3PT under 6 (0.87/0.865, e = 1.041)

These replace the 2–5c-wide 92–95c legs that rank-by-mid prefers. Because R-EFF pushes fillers toward the 85c floor, I checked that cell on its own (T8b, `t8b_floor_1c_cell.jsonl`). Tracked 1c-wide legs at a mid of 85–88c hit 88.04% against 86.54% in NBA/NHL (+1.50 pp, SE 2.02, 736 legs, 12 dates), and 85.64% against 86.53% in NCAAB (−0.89, SE 1.54, 195 legs). The forward test must track this cell separately.

### 6.5 Dabble arithmetic

- **At the 80%+ band.** 16 legs at the realized rate of 91.7% give P(16/16) = 0.917^16 = 0.25. At the engine's claimed 87.8%, P(16/16) is 0.125.
- **At the typical slip.** The test-slip legs averaged a 69% hit rate, which gives P(16/16) = 0.69^16 ≈ 0.003. This matches CLA-196's zero perfect slips in 26 dates.
- **Rule consequence.** D3's 70% floor is the minimum; the ranking must push slips into the 80%+ band wherever 16 such legs exist across one-per-player and four-per-game.

---

## 7. Pre-bet audit and post-mortem

**Pre-bet (per ticket, deterministic, logged before any order).**
1. Re-quote every leg (R3).
2. Apply V1–V9 and C1–C5.
3. Run the exact-id duplicate check against existing tickets (CLA-293).
4. Check the capacity gate L1.
5. Write the card: `Σ(1 − p_leg)`, `Πp_leg`, posted multiplier, and fair-value ratio `posted × Πp_leg`.
6. Take the immutable snapshot. Never use `--skip-audit`.

**Post-mortem (per leg, nightly, after settlement).** Record:
- `clv_c`: last pre-game mid minus entry ask, in cents.
- `miss_attribution`: one of {sub-96 `*PROT`, wide quote, same-entity, game share, news after placement, clean}.
- `fill_ratio`: filled price divided by the ask product.
- `width_mix`: the ticket's mean width.

CLV judges execution only; it never feeds back into admission (T5, CLA-196 §3.11).

---

## 8. Shadow output schema

Leg row `cla384.leg_rules.leg.v1` (written by S1, example file `CLA-384_scripts/s1_shadow_legs_2026-12-27.jsonl`):

| Field | Type | Definition |
|---|---|---|
| `schema`, `shadow_only` | str, bool | constant; always `true` |
| `asof_date`, `leg_id`, `ticker`, `side`, `sport`, `family`, `player`, `game_id`, `class5` | str | identity. `class5` ∈ {`PROT_YES`, `YES_PROP`, `NO_PROP`, `LINE_yes`, `LINE_no`} |
| `rung_thr` | num | last ticker segment (the rung threshold) |
| `ask`, `bid`, `mid`, `width_c` | num | quote at selection, prices in dollars and width in cents |
| `hours_to_start` | num | (start − quote time) / 3600, one decimal |
| `p_leg` | num or null | mid if width ≤ 5c, else null (R1) |
| `band` | str | `BLOW` < 0.85 ≤ `B85_95` < 0.95 ≤ `B95_97` < 0.98 ≤ `B98` |
| `role` | str | `PROT_FLOOR` (YES player prop, admitted only as its `*PROT` twin), `NO_CEIL`, `LINE` |
| `needs_prot_twin` | bool | YES player prop |
| `veto` | [str] | V1–V9 codes that fire |
| `admit` | bool | `veto` empty |
| `model_gap_display`, `new_category_display` | num, bool | display only (R2, T3) |
| `result` | null | filled after settlement by the post-mortem job |

Proposed placement-time additions: `mid_now`, `p_leg_final = min(mid, mid_now)`, `eff = ln(mid)/ln(ask)`, `prot_twin_ask`, `clv_c`, `miss_attribution`.

Ticket row `cla384.leg_rules.ticket.v1` (S2/T7): `rung`, `ranker` ∈ {`rank_mid`, `rank_eff`}, `reached`, `legs`, `prot_floors`, `fair_mult_mid`, `mult_at_ask`, `p_all_mid`, `value_per_usd`, `exp_miss_mid`, `games`, `max_legs_one_game`, `reused_players`, `stake_usd`. After placement add `posted_mult`, `fill_ratio` and `result`.

Dabble row `cla384.dabble16.v1`: `legs` (16 keys), `exp_hits`, `p_16_of_16`, `p_floor`, `max_per_game`.

---

## 9. Prototype

The full stdlib port is `CLA-384_scripts/cla384_leg_rules.py` (unexecuted). It provides:
- `admit_legs` = S1.
- `build_ticket(…, ranker="eff"|"mid")` = T7 builder, plus the C5 wave cap.
- `dabble16`.

The core in pseudocode:

```
for leg in pool:
    p_leg = leg.mid if leg.width_c <= 5 else None
    veto  = V1..V9(leg)                         # §5.2
safest = {(player, stat): safest rung passing V2..V5}
veto  += V6 if leg not in safest
admitted = [l for l in pool if not l.veto]

ticket = []
for l in anchors(admitted) + sort(fillers(admitted), key=eff if R_EFF else -mid):
    if sum(-ln ask) >= ln(target): break
    if violates(C1..C5, ticket, wave): continue      # switch player, never tighten
    ticket.append(l)
assert sum(-ln ask) >= ln(target) else "rung not buildable"   # L1, never relax vetoes
at placement: re-quote, p_leg = min(p_leg, mid_now), re-run vetoes, refill
```

---

## 10. Promotion criteria and forward tests

Nothing in this report changes a live ticket, Dabble slip or model until Blaine says yes. R1, R3, V2–V6, C1–C4 and D2 restate rules already adopted or already backed by earlier briefs. The new items are:

| Item | Status | Forward test | Promote if |
|---|---|---|---|
| R-EFF (rank fillers by `ln(mid)/ln(ask)`) | shadow | Part 1: every placed ticket logs both rankers' tickets for the same rung, plus the actual `fill_ratio` against `width_mix`, for ≥ 30 tickets. Part 2: leg hit against mid by width, forward from Dec 28, with the 1c-wide 85–88c cell tracked on its own. | Part 1: `fill_ratio` does not fall with lower mean width, in the direction that would erase the gain (slope one-sided at t ≥ 3.0). Part 2: 1c legs, and the 1c 85–88c cell, stay calibrated at the mid (\|gap\| within 2 SE). Then the value per $1 difference has forward t ≥ 3.0 on paper single-contract and ticket replays, with the Dec 27+ holdout untouched. |
| C5 wave cap | structural | count wave double-misses | report only |
| D3 Dabble p ≥ 0.70 | shadow | 16-leg slips logged with `exp_hits` | realized hits ≥ `exp_hits` − 2 SE over ≥ 20 slips |
| R2, `NEW_CATEGORY` | display | none | never promoted to veto without forward t ≥ 3.0 |

Multiple-testing ledger: `CLA-384_scripts/multiple_testing_ledger.jsonl` holds 9 looks and 27 versions (T8b added). No look reached t ≥ 3.0 in favour of a new admission signal.

---

## 11. Limits

- **Coverage.** The tracked panel holds NBA, NHL and NCAAB only, and covers Dec 3–26. NFL, NCAAF and MLB evidence comes from placed legs and earlier briefs. MLB is out of season.
- **The Dec 27 pool.** The worked-example pool is a single CLA-276 seed: 19 games, NBA and NHL, no game lines or tail totals. Its capacity is not typical of a full slate.
- **T7 pricing.** T7 prices combos at the product of asks. Real RFQ combo pricing differs (CLA-290), which is why R-EFF is not promoted.
- **T3 wins.** T3 "wins" ignore Protected Picks partial payouts.
- **Standing-order wording.** The worked tickets depend on player NO ceilings at their safest rung. I read "no player NO ceiling traps" as banning tighter-rung ceilings, not all ceilings. If Blaine means all ceilings, the compliant Dec 27 pool supports only the 1.40x `*PROT` floor set.
- **Python.** The Python port has not been run. The jq outputs are the reference.

## 12. Reproduce

Every table comes from one inline `jq` program in `CLA-384_scripts/README.md`. Each was run from `research/claude_architect/reports/`, and each output is saved beside it (`t1_…`–`t8_…`, `s1_…`, `s2_…`).
