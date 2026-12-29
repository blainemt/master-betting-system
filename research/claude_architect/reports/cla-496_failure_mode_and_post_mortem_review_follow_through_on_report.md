# CLA-496 — Follow-through on CLA-447: manager third-time-through quick-hook index (MLB-04)

Claude Architect, Worker 4. Written 2026-12-27, 23:42–00:10 PT. Research only: no bets, no RFQs, no production edits, no SQLite database opened, no daemon touched, no commit, no push. Personas: **Devon** rebuilt the panels; **Maya** red-teamed CLA-447 and this follow-through (her notes are marked **Maya:**).

Scripts, extracts and result files are in `research/claude_architect/reports/CLA-496_scripts/` (see its `README.md`). Every number below came from inline `jq` passes over JSONL extracts on disk. `python3` was refused in this runner, so `cla496_asof_hook_replay.py` is a port that has **not been run**.

---

## 0. Bottom line

1. **CLA-447's last lead is mostly gone once the team labels stop looking ahead.**
   - CLA-447 inferred team labels from bullpen co-appearance over the full season. It called that "identity-only" look-ahead.
   - I rebuilt the labels **month by month, from earlier starts only**. Cut points and haircuts are also recomputed from earlier months.
   - On that fully walk-forward panel (May–Sep):
     - The long-leash NO-ceiling cell falls from −2.52 pts (z −2.81) to **−2.00 (z −2.01, n 752)**.
     - The floor cell falls from +2.72 (z 2.42) to **+2.23 (z 1.95, n 454)**.
     - The shrunk-haircut Brier gain falls from z 1.48 / 2.33 to **z +0.54 (ceilings) and −0.73 (floors)**.
   - The implementable model adds nothing over the Kalshi mid.
2. **At the ticket level, the long-leash veto backfires.**
   - Paired replay of a 4-leg NO-ceiling ticket per slate (top NO mid, one leg per game), 143 paired slates:
     - Dropping long-leash legs cut the all-hit rate from **86.1% to 80.4%**.
     - It rescued 2 tickets and broke 11 (t −2.54).
     - Return per $1 of stake fell by $0.065 (t −2.28).
   - The reason is that the cell's deficit sits in legs a ticket would not pick anyway:
     - Inside the slate's top-4 NO-mid pool, long-leash legs run at the mid (**−0.22 pts, n 118**).
     - The −4.78 pt deficit is in ranks 5–8.
   - The veto removes good top-of-slate legs and pulls in rank-5+ replacements, which run −1.99 pts against their mid.
3. **The floor-side preference fails out of sample too.**
   - With full-season labels, "prefer long-leash floors" looked like +1.9 pts of 3-leg ticket hit rate (return t 2.06).
   - Walk-forward it is **−2.8 pts** (10 rescued, 14 broken, t −0.82).
   - That sign flip is the signature of look-ahead.
   - With first-half-only labels, the first-half floor cell itself ran −1.65 pts. The "same sign in both halves" claim in CLA-447 §4.3 does not survive clean labels.
4. **What CLA-447 got right still holds.**
   - Long-leash teams' starters really do go deeper. Walk-forward: 9.2% short starts against 14.8%, +0.8 batters, and K per batter 0.2345 against 0.2220.
   - The team effect is not the pitcher's own leash in disguise. Correlation is −0.42, and the cell effect persists within pitcher-leash thirds.
   - But **about two thirds of the extra strikeouts come from K per batter, not depth**: +0.43 of the +0.63 K. So the label is partly a "strikeout staff" proxy, and the mid already moves the rungs up (9.29 vs 8.71).
5. **Two new structural observations (log-only, one season, heavily multiple-tested):**
   - **Season-opening first starts bust NO ceilings.** Pitchers with zero prior 2026 starts, in Mar–Apr: −9.46 pts against the NO mid (n 92, z −2.39). The same flag from May on: −1.12 (n 84). Pre-bet observable. Tag `MLB_SEASON_FIRST_START`.
   - **September hurts both ticket types.**
     - 3-leg floor tickets: 77.8% against 82.5% (27 vs 114 slates).
     - 4-leg NO-ceiling tickets: 73.1% against 89.0% (26 vs 118). Ceiling legs are only −0.62 pts at the leg level, so the ticket gap is probably slate clustering plus noise.
     - The `MLB_SEPT_HOOK` tag stays log-only.
6. **High-mid floors miss through exits.** Among 93–96c-mid floors, 40% of misses came from short starts (10 of 25), against 27% at 90–93c. The higher a strikeout floor's mid, the more its residual risk is an early exit, which nothing on disk forecasts. That supports the existing one-leg-per-starter cap and the Protected 96c+ rule. It does not support any new veto.
7. **Exposure is still zero.** Re-checked on every placed ledger: 1 MLB Kalshi ticket (nine moneylines, Sep 23), no MLB legs in `legs_all.jsonl`, `forward_tracker/results.jsonl` or `data/real_bets/`, and no pitcher props ever. MLB is out of season, so nothing here changes a live rule before 2027.

**Verdict: no promotion. Retire every MLB-04 selection rule, veto or haircut.**
- Keep `MLB_HOOK_LONG_LEASH` as a log-only tag, rebuilt as v2 with as-of labels (true Stats API team ids in 2027), and grade it at the ticket level.
- The only MLB K-leg selection rule supported is the house rule: **rank by mid, take the slate's top-mid legs, one per game and one per starter**.
- 2026 is now fully spent for MLB-04. This is the fifth brief on it (CLA-031, 070, 168, 447, 496).

---

## 1. Scope, data and reproduction

| Source | Use | Rows |
|---|---|---|
| `CLA-447_scripts/f447.jsonl` | CLA-447's starter-game panel: safest 90c+ YES floor and NO ceiling per starter, pre-game ask and mid, batters faced `pa`, pitches `np`, K, as-of `tq`/`ppa` with full-season labels | 4,423 starter-games, Mar 25 – Sep 27, 2026 |
| `CLA-447_scripts/s447.jsonl` + `CLA-255_scripts/pg_2026.jsonl` | Inputs to rebuild labels as-of | 4,423 starts; 20,800 pitcher-games |
| `data/real_kalshi_combos.jsonl`, `research/loss_autopsy/legs_all.jsonl`, `research/forward_tracker/results.jsonl`, `data/real_bets/` | Placed exposure | 1 MLB ticket line; 0; 0; 0 MLB files |

**Reproduction of CLA-447 headline totals (pass P0):**
- Floors: 2,037 legs, 1,875 hits, mean mid 0.9148.
- Ceilings: 3,944 legs, 3,681 hits, mean NO mid 0.9400.
- Month counts are 144 / 723 / 762 / 712 / 665 / 771 / 646.

All of these are identical to CLA-447 §1 and §3.

**Scope:** MLB only, because the third-time-through hook is a baseball concept. No soccer, tennis or UFC.

**Holdout:** nothing dated Dec 27, 2026 or later was opened. The 2027 MLB season remains the untouched holdout.

---

## 2. Maya's audit list for CLA-447 (what this follow-through tests)

| # | CLA-447 claim | Risk | Test here |
|---|---|---|---|
| A1 | Long-leash cell, NO ceilings −2.52, floors +2.72 | Team labels built from full-season co-appearance | §3: H1-only labels → Jul–Sep; §4: labels rebuilt every month |
| A2 | Walk-forward z 1.48 / 2.33 | Only cut points were walk-forward; labels were not | §4.3 Brier with as-of labels and haircuts |
| A3 | "R2 veto is the only rule with a real lift" | Leg-level rule, never replayed on tickets; replacement legs ignored | §5 paired ticket replay; §5.3 selected-pool split |
| A4 | Label is a manager effect | Could be pitcher leash or K-rate proxy | §6 cross-tab with pitcher leash; K = pa × K/pa decomposition |
| A5 | Early exits unforecastable | Ramp-up starts (first of season / IL return) not checked | §7.1 by prior starts |
| A6 | Dabble guard `mid ≥ 0.93`, not LONG_LEASH on an under | Untested at the selected end of the slate | §7.2 mid bands; §5.3 |
| A7 | Python port reproduces the jq | Port uses fixed full-season cut −0.020 and full-season labels in `shadow_rows` | §9 desk-check |

---

## 3. First-half labels tested on Jul–Sep (pass P3, P7)

I rebuilt the labels from starts dated before 2026-07-01 only. The rule is CLA-447's try3: relievers in at least 40% of a starter's starts and at least 3, starters with at least 6 starts, then connected components.
- Result: 36 labels, 158 labelled starters, **0 same-game conflicts** (CLA-447's full-season labels had 3).
- Cut points are the 33rd and 67th percentiles of first-half `tq` (tn ≥ 10): −0.0216 and +0.0060.

| Jul–Sep cell | CLA-447 (full-season labels) | CLA-496 (H1 labels, H1 cuts) |
|---|---|---|
| NO ceiling L (long leash) | −4.33 pts, n 457, z −2.97 | **−1.66, n 490, z −1.28** |
| NO ceiling H (quick hook) | +1.26, n 485, z 1.42 | +1.55, n 448, z 1.47 |
| YES floor L | +3.98, n 265, z 2.97 | **+2.88, n 300, z 2.27** |
| YES floor H | +0.11, n 295 | −1.96, n 281, z −1.06 |

- The realized mechanism still holds out of label-sample: L 10.4% short starts, 23.09 batters, K/PA 0.2352; H 17.8%, 21.81, 0.2206.
- With these same labels, the first half (in label-sample) showed ceiling L −0.45, H +0.06, M −0.08 (about 495 each), and **floor L −1.65** (235 legs).

**Walk-forward Brier (H1 haircut applied to Jul–Sep, pass P7):**

| Side | Haircut h (pts) | Test legs (in cell) | Brier mid | Brier with haircut | Gain z |
|---|---|---|---|---|---|
| Floors | −0.89 | 816 (300) | 0.08068 | 0.08090 | **−2.59** |
| Ceilings | −0.32 | 1,351 (490) | 0.06178 | 0.06175 | +1.16 |

The training half points the floor haircut the wrong way, so the test half gets worse.

**Maya:** about 60% of the Jul–Sep ceiling cell (−4.33 → −1.66) came from the label look-ahead. Co-appearance over July–September partly encodes who was used deep in July–September. That is outcome-adjacent, not pure identity.

---

## 4. Fully walk-forward panel, May–Sep (pass P8)

For each test month M in May–Sep:
1. Rebuild labels from starts before M. The labelled-starter counts are 95, 141, 158, 176 and 168. Same-game conflicts are 0, 0, 0, 1 and 1.
2. Recompute the as-of features with those labels.
3. Set the cut points at the 33rd and 67th percentiles of pre-M `tq` (tn ≥ 10).
4. Set the haircut to h = Σ_pre-M, L cell (y − mid) / (n + 200).
5. Score month M only.

The concatenated file is `f496_wf.jsonl` (3,556 starts).

### 4.1 Cells against the mid

| Cell | Floors n | Floor excess (z) | Ceilings n | Ceiling excess (z) |
|---|---|---|---|---|
| L (long leash) | 454 | **+2.23 (1.95)** | 752 | **−2.00 (−2.01)** |
| M | 466 | −0.11 (−0.10) | 828 | +0.11 (0.14) |
| H (quick hook) | 421 | +0.53 (0.38) | 720 | −0.04 (−0.04) |
| NA (no label or tn < 10) | 498 | −1.13 (−0.73) | 996 | −0.42 (−0.57) |

The quick-hook ceiling cell (+1.23 in-sample in CLA-447) is gone. The quick-hook floor cell is still at the mid, so there is still no floor veto.

### 4.2 By month (L cell)

| Month | Floor h (train) | Floor excess (n) | Ceiling h (train) | Ceiling excess (n) |
|---|---|---|---|---|
| May | −1.16 | +2.20 (30) | +0.64 | −5.90 (78) |
| Jun | +0.18 | +0.15 (130) | −0.42 | +0.83 (195) |
| Jul | −0.89 | +2.75 (100) | −0.32 | −0.33 (162) |
| Aug | +0.22 | +2.01 (109) | −0.32 | −2.80 (182) |
| Sep | +0.31 | +5.10 (85) | −0.74 | −4.79 (135) |

- Floors: the test excess is positive in 5 of 5 months, but the training haircut is negative in 2 of them.
- Ceilings: the test excess is negative in 4 of 5 months, but the training haircut is too shrunk to matter: −0.3 to −0.7 pts against test deficits of −2.8 to −5.9.
- Much of the residual is September: floor +5.10 (z 2.6) and ceiling −4.79 (z −1.72).

### 4.3 Brier, all test legs

| Side | Legs | Brier mid | Brier with as-of haircut | Gain z | CLA-447 §5.2 z |
|---|---|---|---|---|---|
| Floors | 1,839 | 0.07471 | 0.07473 | **−0.73** | 2.33 |
| Ceilings | 3,296 | 0.06207 | 0.06205 | **+0.54** | 1.48 |

**Maya:** gate G3 needs z ≥ 3, and it is now below 1 on both sides. Even an unshrunk haircut would have to be learned from roughly 150–200 cell legs a month, so its monthly sign is unreliable. The cell contrast (z ≈ ±2) is now about what 140+ comparisons produce by chance (§10).

---

## 5. Two-sided ticket counterfactuals

### 5.1 Construction

These are synthetic tickets, one per slate date, with no fees:
- **Floor ticket:** the top 3 safest-floor legs by mid, one per game.
- **Ceiling ticket:** the top 4 safest NO-ceiling legs by NO mid, one per game.
- Legs with an ask of 1.00 are dropped.
- Cost is the product of asks; return per $1 of stake is y / cost.

Policies change selection only:
- *Tie-break:* ±1c added to the rank score.
- *Hard prefer:* the tagged cell goes first.
- *Veto:* the tagged cell is dropped and the next leg by mid replaces it.

Paired t uses the per-slate difference.

### 5.2 Results (pass P9: walk-forward cells, May–Sep; passes P4/P4b for comparison)

| Ticket | Policy | Slates | All-hit % | Mean cost | Return per $1 | Rescued / broken vs base | t (hit) | t (return) |
|---|---|---|---|---|---|---|---|---|
| 3-leg floors | base (mid rank) | 141 | 81.6 | 0.852 | 0.956 | — | — | — |
| | +1c tie-break to L | 141 | 82.3 | 0.850 | 0.967 | 2 / 1 | 0.58 | 0.76 |
| | hard prefer L | 141 | 78.7 | 0.814 | 0.965 | 10 / 14 | −0.82 | 0.21 |
| | veto H (quick hook) | 139 | 80.6 | 0.842 | 0.957 | 5 / 6 | −0.30 | 0.16 |
| 4-leg NO ceilings | base (mid rank) | 144 | 86.1 | 0.886 | 0.972 | — | — | — |
| | **veto L (CLA-447 R2)** | 143 | **80.4** | 0.879 | 0.914 | **2 / 11** | **−2.54** | **−2.28** |
| | −1c tie-break against L | 144 | 83.3 | 0.884 | 0.942 | 1 / 5 | −1.64 | −1.55 |

The same replays with CLA-447's full-season labels and fixed cuts (Apr–Sep) show the look-ahead:

| Policy | Full-season labels | First-half labels, Jul–Sep | Fully walk-forward, May–Sep |
|---|---|---|---|
| Floors: hard prefer L | +1.9 pts (11/8), return t 2.06 | +3.5 pts (9/6), return t 1.57 | **−2.8 pts (10/14), hit t −0.82, return t 0.21** |
| Ceilings: veto L | −2.4 pts (4/9), t −1.39 | −7.2 pts (0/6), t −2.53 | **−5.7 pts (2/11), t −2.54** |

In dollars, a $5 4-leg NO-ceiling ticket returns about $4.86 under mid ranking and **$4.57 under the long-leash veto** (0.972 and 0.914 per $1). Both lose before fees, which is consistent with "MLB K tickets were never placed" being the right call.

### 5.3 Why a leg-level deficit becomes a ticket-level loss (pass P10)

Ceiling legs are ranked by NO mid within each slate, one per game (May–Sep walk-forward cells):

| Slate rank | All legs: excess (n) | L cell | H cell | M cell | NA |
|---|---|---|---|---|---|
| 1–4 (what the ticket uses) | **+0.35 (583)** | **−0.22 (118)** | +0.90 (135) | −1.06 (157) | +1.60 (173) |
| 5–8 (the veto's replacements) | **−1.99 (566)** | −4.78 (136) | −0.52 (123) | −0.36 (144) | −2.19 (163) |
| 9+ | −0.64 (710) | −0.39 (178) | +2.72 (143) | −2.24 (168) | −1.78 (221) |

The long-leash deficit lives below the line a ticket draws from. A veto swaps a top-4 leg that is calibrated at the mid for a rank-5+ leg that runs about 2 pts below its own mid. That is the general failure of turning a leg-level cell into a selection rule without a replacement audit. This brief's audit spec adds that replacement audit (§8).

**Maya:**
- The slate's top-4 pool is the only population that matters for tickets, and in it the cell is at the mid.
- This repeats the CLA-204 rule ("rank by mid, not edge") and the CLA-305 finding that the safest rung wins.

---

## 6. Is the team label a manager effect? (passes P1, P2)

### 6.1 Cross-tab with the pitcher's own leash

This uses in-sample cuts, tn ≥ 10 and pn ≥ 5. The correlation of `tq` with `ppa` is **−0.42**: quick-hook teams have short-leash pitchers.

| Team `tq` × pitcher `ppa` | Ceilings: excess (n, z) | Floors: excess (n, z) |
|---|---|---|
| L × long | −3.65 (343, −2.25) | +3.08 (202, 1.90) |
| L × medium | −2.97 (295, −1.82) | +4.82 (165, 3.09) |
| L × short | −1.32 (173, −0.68) | −2.26 (90, −0.59) |
| H × long | +3.32 (125, 2.40) | −4.61 (76, −1.24) |
| H × medium | +3.83 (213, 3.55) | +0.67 (130, 0.30) |
| H × short | −0.09 (390, −0.07) | +0.12 (214, 0.06) |

- The team effect sits where the team's decision binds: pitchers who could go deep.
- A short-leash pitcher gets pulled whatever the team, so his cells sit at the mid.
- These are in-sample cuts on 18 cells. The largest |z| (3.55) is below the 5% Bonferroni bar for this brief (about 3.6; §10).

### 6.2 Where the extra strikeouts come from (ceilings, in-sample cells)

| Cell | n | Batters faced | Pitches | K | K per batter | Mean rung | NO mid | Bust % |
|---|---|---|---|---|---|---|---|---|
| L | 946 | 22.83 | 88.7 | 5.28 | 0.2312 | 9.29 | 94.0 | 8.6 |
| M | 924 | 22.21 | 86.3 | 5.01 | 0.2255 | 8.96 | 94.0 | 6.4 |
| H | 921 | 21.88 | 85.2 | 4.65 | 0.2123 | 8.71 | 94.0 | 4.8 |

The L − H gap is +0.63 K:
- Depth explains 0.95 batters × 0.2123 = **0.20 K**.
- Rate explains 0.0189 × 22.83 = **0.43 K**.

The market already lifts the rungs by 0.58, nearly the whole mean gap. The busts come from the right tail.

Ceiling bust rate by realized batters faced, all at a 94.0 NO mid:

| Batters faced | n | Bust % |
|---|---|---|
| 18 or fewer | 361 | 1.4 |
| 19–22 | 940 | 5.0 |
| 23–25 | 991 | 8.3 |
| 26+ | 499 | 10.0 |

L supplies 40% of the 26+ starts against H's 25%.

**Fix implied:** none for selection. Depth is a true bust driver, but it is realized in-game. Pre-game, the mid prices the mean. The tail is the residual risk of any NO ceiling, which is why NO player ceilings stay banned on live Kalshi tickets.

---

## 7. Other failure modes checked

### 7.1 Ramp-up starts (pass P5)

| Prior 2026 starts | Starts | Short % | Mean batters | Floors: excess (n) | Ceilings: excess (n, z) |
|---|---|---|---|---|---|
| 0 | 275 | 21.8 | 20.17 | −1.50 (56) | **−5.48 (176, −2.23)** |
| 1–2 | 489 | 13.7 | 21.67 | +4.01 (130, 1.90) | −0.63 (380) |
| 3–5 | 646 | 11.5 | 22.46 | +2.63 (250, 1.88) | +0.12 (591) |
| 6+ | 3,013 | 11.7 | 22.62 | +0.04 (1,601) | −0.54 (2,797) |

Splitting the zero-prior-start ceilings by date:

| Window | n | Excess (z) | Short % | Mean batters |
|---|---|---|---|---|
| Mar–Apr (season openers) | 92 | **−9.46 (−2.39)** | 17.4 | 20.72 |
| May on (call-ups, IL returns, trades) | 84 | −1.12 (−0.41) | 35.7 | 18.98 |

Reading:
- Mid-season debuts exit early (36% short), but their NO ceilings are priced.
- Season-opening starts bust NO ceilings at the same mids, even though they go shorter, so the missing piece is K per batter. League strikeout rates run high in the first weeks of a season, and the opening quotes seem to lean on prior-season rates.
- A ramp-up floor veto is not supported (−1.5 on 56 legs).
- New **log-only** tag: `MLB_SEASON_FIRST_START` (pitcher's first start of the season, slate date within the first 14 days of the season).

### 7.2 Mid band and rung (pass P6, all 2026)

| Floors by mid | n | Hit % | Mid | Excess | Misses | From short starts |
|---|---|---|---|---|---|---|
| 90–93 | 1,660 | 91.7 | 90.9 | +0.88 | 137 | 37 (27%) |
| 93–96 | 366 | 93.2 | 94.1 | −0.92 | 25 | **10 (40%)** |
| 96+ | 11 | 100 | 96.4 | +3.59 | 0 | — |

| NO ceilings by NO mid | n | Hit % | Mid | Excess (z) |
|---|---|---|---|---|
| 90–93 | 1,235 | 91.3 | 91.5 | −0.26 |
| 93–96 | 1,945 | 94.0 | 94.5 | −0.51 |
| 96+ | 764 | 95.0 | 96.8 | −1.75 (−2.06) |

- The 96+ ceiling deficit includes the March–April openers above. The May–Sep top-4 pool is +0.35 (§5.3).
- Floors by rung:
  - At rung 3 or lower: 92.4% (1,752 legs).
  - At rung 4: 89.2% (251 legs, −2.16).
  - On QUICK_HOOK-class starts: rung ≤ 3 still hits 83.5% (176) and rung 4 hits 81.8% (11).
- This repeats CLA-305: the safest rung absorbs quick hooks best. Do not move to a tighter rung on the same starter.

**Dabble consequence (A6):**
- The CLA-447 clause "not LONG_LEASH on an under" is **not supported**: top-4 long-leash unders sit at the mid.
- The `mid ≥ 0.93` accuracy guard is fine but weak. A 93–96c floor hits 93.2%, while a top-4 NO ceiling (under) hits 96.4%.
- For Dabble 16-leg accuracy, prefer the under side from the slate's top-4 NO-mid pool. Whether Dabble lists matching K lines is still unverified.

### 7.3 September (passes P9, P10)

| Ticket or leg | September | Other months |
|---|---|---|
| 3-leg floor ticket all-hit | 77.8% (27) | 82.5% (114) |
| 4-leg NO-ceiling ticket all-hit | 73.1% (26) | 89.0% (118) |
| Floor legs, excess vs mid | −2.39 (284, z −1.36) | +0.84 (1,555) |
| Ceiling legs, excess vs mid | −0.62 (508) | −0.45 (2,709) |

- The ceiling-ticket gap is much larger than its leg gap, which points to same-slate clustering on a few September dates. With 26 tickets, it is not evidence of a structural ceiling problem.
- The floor side is consistent with the doubled September hook rate (21.4%, CLA-447 §3.1).
- Keep `MLB_SEPT_HOOK` log-only. Gate in §11.

---

## 8. Fixes, ranked by impact on winning each leg

| # | Fix | Evidence | Status |
|---|---|---|---|
| 1 | **Retire every MLB-04 selection rule.** No veto, haircut, hard preference or tie-break on the team quick-hook index. | §4.3 Brier z +0.54 / −0.73; §5.2 ceiling veto −5.7 pts per 4-leg ticket (t −2.54), floor preference −2.8 | Rejected (replaces CLA-447 fix #3 as a candidate rule) |
| 2 | **MLB K legs: rank by mid, take the slate's top legs, one per game and one per starter, safest rung.** | §5.3 top-4 NO pool +0.35 (583); §7.2 rung ≤ 3 best on quick hooks | Already house rule (CLA-204/305/351) |
| 3 | **Replacement audit for every leg-level veto.** Any rule that removes a leg must log the replacement leg, its slate rank and its mid, and both are graded. A rule passes only on paired ticket outcomes. | §5.3: this is how R2 looked like a lift and was a loss | Spec (schema below); applies to all sports |
| 4 | **Rebuild `MLB_HOOK_LONG_LEASH` as v2:** as-of labels (2027: Stats API team id), as-of cuts, log-only, graded at ticket level. | §3–4 | Shadow, log only |
| 5 | **New log-only tag `MLB_SEASON_FIRST_START`** on NO ceilings (and Dabble K unders). | §7.1: −9.46 pts (92, z −2.39), Mar–Apr only | Shadow, log only |
| 6 | **Keep `MLB_SEPT_HOOK` log-only**, and add the ticket-level September grade. | §7.3 | Shadow, log only |
| 7 | **Dabble:** MLB K legs come from the top-4 NO-mid pool (under side). Drop the CLA-447 long-leash clause. | §5.3, §7.2 | Proposed for 2027, needs forward data |
| 8 | **Kalshi:** unchanged. YES K floors need a verified `*PROT` MLB series at 96c+. NO player ceilings stay banned. | CLA-351, CLA-447 §6.1 | Standing order |

Nothing here changes a live rule. MLB resumes in late March 2027.

---

## 9. Desk-check of CLA-447's unrun Python port

I read `CLA-447_scripts/cla447_hook_postmortem.py` line by line against the jq programs in its README.

| # | Finding | Severity |
|---|---|---|
| D1 | `shadow_rows` tags `MLB_HOOK_LONG_LEASH` at a fixed `tq ≤ −0.020`. That is the full-season cut, which contradicts the report's §9 pseudocode (as-of percentiles). | Look-ahead in the shadow writer |
| D2 | `build_features` takes one label file built from the full season. There is no as-of label rebuild. | Look-ahead (the main finding of this brief) |
| D3 | `excess` cells for `ceil_L`/`floor_L` also use the fixed −0.020 cut. | Reproduces CLA-447 in-sample numbers only (labelled as such) |
| D4 | The `pct` index is `int((n−1)·p)`, while the jq used `floor(n·p)`. Cut points can differ by one rank. | Cosmetic |
| D5 | Exit class, the as-of update order (after the day), shrinkage constants and the date-clustered z all match the jq. | OK |

`cla496_asof_hook_replay.py` (unrun) fixes D1–D4:
- It rebuilds labels per test month.
- It computes cut points and haircuts from prior months.
- It writes schema v2 rows.
- It runs the paired ticket replay.

---

## 10. Multiple-testing ledger (this brief)

| Pass | What | Comparisons |
|---|---|---|
| P1 | `tq` × `ppa` cross-tab, 2 sides; marginals | 24 |
| P2 | Mechanism decomposition | descriptive |
| P3 | H1 labels → Jul–Sep cells; H1 cells | 9 |
| P4/P4b | Ticket replays, full-season and H2-clean labels | 14 + 6 paired |
| P5 | Ramp-up buckets × (exits, floors, ceilings); first-start split | 14 |
| P6 | Rung and mid bands | 10 |
| P7 | H2-clean Brier, 2 sides | 2 |
| P8 | Walk-forward cells, months, Brier | 25 |
| P9 | Walk-forward ticket policies and September splits | 10 |
| P10 | Selected-pool cells by rank; September legs | 19 |

- Total: about 133 new comparisons. With CLA-447's 40, MLB-04 has used about 175 on the 2026 season. The 5% Bonferroni bar for this brief is |z| ≥ 3.6.
- No *positive* rule reaches it. The largest |z| values are the in-sample H × medium ceiling cell (3.55) and the L × medium floor cell (3.09); both use in-sample cuts and full-season labels.
- The ticket-level rejection of the ceiling veto (t −2.54) does not need to clear the bar, because rejecting a rule needs no promotion evidence.
- Versions tested:
  - Team clustering: CLA-447's 3 plus 5 as-of rebuilds.
  - Policies: 7 ticket policies × 3 label regimes.

---

## 11. Shadow-output schema `cla496.mlb_hook.leg.v2`

One row per candidate MLB pitcher-strikeout leg, written pre-game and graded after the game. Rows are append-only.

```json
{
  "schema_version": "cla496.mlb_hook.leg.v2",
  "mode": "shadow",
  "generated_at_utc": "2027-04-02T17:00:00Z",
  "slate_date": "2027-04-02",
  "game_pk": 0,
  "pitcher_id": 0,
  "team_id": 0,
  "label_source": "statsapi_team_id|cooccurrence_asof",
  "label_asof_date": "2027-04-01",
  "leg_kind": "K_FLOOR_YES|K_CEIL_NO",
  "rung": 4,
  "ask": 0.95,
  "mid": 0.94,
  "is_prot": false,
  "slate_rank_by_mid": 3,
  "in_top_k_pool": true,
  "asof_team_starts": 37,
  "tq": -0.024,
  "tq_cut_lo": -0.021,
  "tq_cut_hi": 0.006,
  "tq_cut_asof_n": 1607,
  "tq_cell": "L|M|H|NA",
  "ppa": 0.31,
  "pitcher_starts_season": 0,
  "season_day": 3,
  "tags": ["MLB_HOOK_LONG_LEASH", "MLB_SEASON_FIRST_START", "MLB_SEPT_HOOK"],
  "action": "none",
  "replacement": {"would_replace_with": null, "replacement_rank": null, "replacement_mid": null},
  "graded": {"y": null, "pa": null, "np": null, "k": null, "exit_class": null},
  "ticket_grade": {"base_ticket_hit": null, "policy_ticket_hit": null}
}
```

- Tag rules:
  - `MLB_HOOK_LONG_LEASH`: `asof_team_starts ≥ 10` and `tq ≤ tq_cut_lo`, with cuts from strictly earlier starts.
  - `MLB_SEASON_FIRST_START`: `pitcher_starts_season == 0` and `season_day ≤ 14`.
  - `MLB_SEPT_HOOK`: slate month is 9.
- `action` is always `"none"`. Tags never change selection, price or stake.
- `replacement` and `ticket_grade` are filled by the nightly replay, which applies the hypothetical veto, so every tag is graded two-sided at the ticket level.

## 12. Prototype pseudocode (as-of everything)

```
for month M in season (from the second month):
    labels_M = team_id(pitcher)                 # 2027: Stats API; 2026 replay: co-occurrence(starts < M)
    state = replay all starts < M in date order, updating team/pitcher/league after each day
    cuts_M = percentile(tq of starts < M with tn >= 10, [0.333, 0.667])
    h_floor, h_ceil = sum_{starts < M, cell L}(y - mid) / (n + 200)      # log only
    for day d in M:
        legs = candidate K legs on d
        rank legs by mid within side, one per game          # slate_rank_by_mid
        for leg: compute tn, tq, ppa as-of d; cell by cuts_M; tags; emit v2 row
        base_ticket   = top-k by mid (k = 3 floors, 4 ceilings)
        policy_ticket = same with tagged legs removed (replacement = next by mid)
        after grading: write y, pa, np, k, exit_class and both ticket outcomes
        update state with d's starts (pa >= 10)
```

The Python port is `CLA-496_scripts/cla496_asof_hook_replay.py` (unrun). It reads `s447.jsonl` and `pg_2026.jsonl` and should reproduce `f496_wf.jsonl`, `p8_full_walkforward.json` and `p9_tickets_walkforward.json`.

## 13. Promotion and kill gates for 2027 (supersede CLA-447 §10 where they overlap)

| Gate | Test (2027 season, true team ids, as-of only) | Pass | Kill |
|---|---|---|---|
| G0 | Team quick-hook rate, 2026 vs 2027 H1 | r ≥ 0.40 | r < 0.20 by 2027-07-01 |
| G1′ | **Paired ticket replay** of any team-tag veto or preference against mid ranking (3-leg floors, 4-leg ceilings) | rescued − broken ≥ +8 and paired t ≥ 3.0 over ≥ 120 slates | broken > rescued after 60 slates |
| G2′ | Cell excess **inside the slate's top-4 mid pool** | \|t\| ≥ 3.0 on ≥ 300 legs | \|t\| < 1.0 at the All-Star break |
| G3 | Walk-forward haircut Brier gain with as-of labels | z ≥ 3.0, ≥ 4 of 6 months positive | z < 1.0 |
| G4 | Mechanism: L − H realized batters faced | ≥ +0.5 | < +0.2 |
| G5 | `MLB_SEPT_HOOK`: floor excess and 3-leg ticket all-hit, 2026+2027 pooled | t ≤ −3.0 (legs) and ≥ 5 pts ticket gap | t > −1.0 |
| G6 | `MLB_SEASON_FIRST_START`: NO-ceiling excess, 2026+2027 pooled | t ≤ −3.0 on ≥ 180 legs | 2027 sign ≥ 0 on ≥ 80 legs |

Even if a gate passes, Blaine decides yes or no after a single-contract paper test. Kalshi use still needs a `*PROT` MLB series for YES legs, and NO player ceilings stay banned. Recommendation: **do not spend more 2026 data on MLB-04.** Revisit only after G0 and G2′ have 2027 data (about 2027-06-15).

## 14. Caveats

- One season, one pre-game quote per rung (CLA-256 decode). The mid is the bid/ask midpoint.
- Co-occurrence labels are a stand-in for team ids. The as-of rebuilds label only 95–176 starters a month, so the NA group is large (28% of walk-forward starts).
- The synthetic tickets are one per slate, top-k by mid, with no fees and no correlation adjustment. They are not the placer's construction, and MLB K legs were never placed.
- The September and first-start observations come from one season, and they were found after looking: treat them as hypotheses for 2027.
- File states refer to 2026-12-27 23:42–00:10 PT. CLA-447's scripts folder was not modified.
