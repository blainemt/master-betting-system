# CLA-491 — Follow-through on CLA-458 (failure-mode and post-mortem review 4: all-sport booster engine blueprint)

**Worker:** Claude Architect, worker 8 · **Written:** Dec 27, 2026, 11:33 PM – midnight PT · **Status:** research, spec and prototype only. No bets, RFQs, production edits, daemon restarts or commits.

**Personas.** Devon (Builder) extended the CLA-458 replay with a random-drop null, clustered errors, copy-cap sweeps and a compliant-supply builder, and wrote lint v2. Maya (Red-Team) checked whether each CLA-458 "rescue" survives three tests: the shortening null, slate clustering, and the 38 Dec 26 tickets that CLA-458's ticket table never contained. Her verdicts are inline.

**Inputs.** Only JSONL extracts were used, and every game is dated Dec 26, 2026 or earlier.
- 215 fully priced Dec 1–25 tickets, from `CLA-458_scripts/tk458.jsonl`.
- **38 Dec 26 tickets** (34 fully priced, 1,718 graded ticket-legs), from `CLA-459_scripts/d26_legs.jsonl`. They are rebuilt in the same layout as `CLA-491_scripts/tk491_d26.jsonl`.
- 3,175 unique placed NO-ceiling legs, Nov 8–Dec 26, from `CLA-295_scripts/wf_plc.jsonl`.

No SQLite database was opened, and no Dec 27+ result was read. `python3` needed approval in this runner, so every number comes from inline `jq`. The Python port `cla491_lint_v2.py` is unexecuted; its `--selftest` asserts the jq golden values.

**What is genuinely new here.**
- Dec 26 tickets are **out of sample for CLA-458's ticket replay**: its ticket table ends Dec 25.
- They are **not** out of sample at the leg level. CLA-458's unique-leg panel already contained all 401 Dec 26 unique legs, including the 11 Dec 26 tail-total NO legs.
- The 96c `*PROT` threshold was itself found on Dec 21–26 data (CLA-210/269). So R1 on Dec 26 is partly in sample, and Maya treats it that way.

---

## 0. Bottom line

1. **The CLA-458 standing-order lint (R7: no `*PROT` YES under 96c, no NCAAB, no unprotected YES props) holds up on unseen tickets.**
   - Dec 26: **10 clean tickets of 33** after the lint, against 7.06 expected at the ask and **1.01 under a random-drop null**. As placed, 0 of 34 were clean.
   - Dec 1–25: 22 clean against 12.77 under the same null. That null was not computed in CLA-458.
   - So the lint picks misses far better than random trimming. It is not only a shortening effect.
2. **The lift is not yet statistically promotable at the ticket level.** Tickets share legs and slates.
   - Clustering by slate cuts R7's z from 1.43 to **0.53** on Dec 1–25. Clustering by wave gives 1.57 on Dec 26.
   - Reaching z = 3 at that effect size would take about **450 slates**.
   - **Promotion has to be decided at the leg level** (unique legs, game-clustered). Ticket replays are a sanity check only.
3. **`*PROT` YES under 96c is still the dominant leak on unseen tickets.** On Dec 26 it produced **+43.6 of +54.4 excess ticket-leg misses (80%)**: 115 misses against 71.4 priced on 690 ticket-legs. `*PROT` YES at 96c+ went **201 for 201** ticket-legs (42 of 42 unique) at a mean ask of 98c. Switching to a different player at 96c+, never a tighter rung, remains the single most valuable rule.
4. **Reuse is what kills compliant tickets, not leg mispricing.**
   - After R7, Dec 26 NO ceilings missed **69 times against 53.7 priced** on ticket-legs. As unique legs they were calibrated: 106 legs at +1.9 pp.
   - **Five NBA rebound NO ceilings at 85–87c, each copied onto 8–11 tickets, produced 49 of those 69 misses.**
   - It is not a slate-wide "rebound night". Across 3,175 placed NO ceilings, slate×series misses show **no overdispersion** (variance ratio 0.998; game×series 1.03).
5. **A copy cap does not raise hit probability.** It only redistributes misses across tickets.
   - Caps of K = 2–6 copies per slate keep rho between 1.09 and 1.34, against 1.30–1.42 uncapped.
   - The extra clean tickets track the random-drop null. On Dec 26, K = 2 adds +7 clean against +10.2 null.
   - Results swing with ticket order: return per $1 is $0.74 in forward order and $1.32 reversed.
   - Keep the copy count as a **WARN and dispersion metric**, not a block (§6).
6. **Booster verdicts from CLA-458 stand, but most have no new evidence.**
   - **Spread NO:** Dec 1–25 R4 rescues fall *below* the random-drop null (1 clean vs 1.41). On Dec 26 it was 9 of 13 unique at 83.8c (−14.6 pp, an overlapping sample). It stays **shadow**.
   - **Tail-total NO 85–97c:** 11 of 11 on Dec 26, but those legs were already in CLA-458's 103/107, so this adds nothing independent. **All 11 were placed in the post-5:23 PM window, many of them in-game.** The forward test must therefore be stratified by pregame vs in-game before the lead can mean anything (§5.2).
   - **NFL rushing NO under 95c:** no Dec 26 legs; unchanged.
   - **One game-level leg per game (H5):** mixed. It is *below* the null on Dec 1–25 (+1 clean vs +2.8 null) and well above it on Dec 26 (+6 vs +1.3), where same-game booster ladders were common (CLA-459). It is **demoted to WARN**.
7. **Two compliance failures persisted after CLA-458 was written.** Neither is a research rule: both are already standing orders that the live builder does not enforce.
   - Dec 26 tickets still carried **138 unprotected YES prop ticket-legs** (39 contracts) and **794 sub-96c `*PROT` YES ticket-legs**.
   - Once those are removed, the median Dec 26 ticket shrinks from 106x to 13x, and every ticket that came back clean was only **1.3–7.1x**.
   - **Fix: a rung-feasibility gate (G1).** If compliant legs alone cannot reach the requested rung, skip the rung and report it. Never pad with non-compliant legs.
8. **The CLA-458 Python port has three defects** (§8):
   - its `"ML" in series` test turns every MLB player prop into a "moneyline". An unprotected MLB YES prop would slip past H2 in the spring;
   - an unpriced NO ceiling crashes `lint_ticket` and `shadow_rows`;
   - copy counts are keyed by ticker only, so YES and NO on the same contract share a count.

   `cla491_lint_v2.py` fixes all three and adopts the CLA-470 price anchor: the mid if the bid is at least 30c, else the ask.
9. **Dollars, in sample, posted fills (upper bound), on $5 tickets:**
   - Dec 26 as placed: **$0** back on 34 priced tickets.
   - R7: $3.69 back per $5 ticket.
   - R7 + H5: $5.22.
   - Dec 1–25 R7: $4.34.

   None of these is evidence of edge. **No rule here is ready for promotion.**

---

## 1. Scope and compliance

- **Sports:** NBA, NFL, NHL, NCAAF and MLB, plus NCAAB for research measurement only. There are no MLB legs in either ticket table. Dec 26 has no NCAAB legs. No other sport appears.
- **Protected Picks:** stays on for every Kalshi ticket, and every YES player prop must be `*PROT`. The Dec 26 breach (138 unprotected YES ticket-legs, all placed before 4:30 PM in the `day` window) is reported in §7, and lint H2 blocks it.
- **Ceiling rungs:** when a safer rung is capped, switch players. The lint never proposes a tighter rung. H3's message says "switch player".
- **Dabble:** exactly 16 legs. Nothing new is graded here. Dabble legs readable in this runner end Dec 11, and CLA-458 already covered them. No Dabble change is proposed.
- **Holdout:** results from Dec 27, 2026 onward stay sealed. Every forward test in §10 runs on them only after Blaine opens them.

---

## 2. Two-sided replay with the random-drop null (Dec 1–25, 215 priced tickets)

Definitions:
- **Clean** = every kept leg hit.
- **Exp. ask** = Σ Π ask over kept legs.
- **Null** = expected clean tickets if the same *number* of legs were dropped at random from each ticket. Per ticket this is exactly Π_{i<k} (n−m−i)/(n−i), with n legs, m misses and k kept (CLA-473 formula).
- **Vetoed hits** are the passed winners; **vetoed misses** are the rescues.
- Tickets a rule empties are dropped (the CLA-458 emptied-ticket trap).

| Rule set | Tickets | Vetoed hits / misses | Clean | Exp. ask | rho | **Null** | Clean − null | $/1 posted | Median mult |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R0 as placed | 215 | 0 / 0 | 1 | 6.93 | 0.14 | 1.00 | 0 | 0.009 | 193x |
| R1 −`*PROT` YES < 96c | 213 | 828 / 182 | 15 | 11.49 | 1.31 | 6.26 | **+8.7** | 0.569 | 117x |
| R3 −unprotected YES | 202 | 732 / 168 | 3 | 8.17 | 0.37 | 3.00 | 0 | 0.089 | 97x |
| R4 −spread NO | 215 | 170 / 33 | 1 | 7.29 | 0.14 | 1.41 | **−0.4** | 0.009 | 185x |
| **R7 = R1 + NCAAB + R3** | 193 | 2,444 / 516 | **22** | 16.88 | 1.30 | 12.77 | **+9.2** | 0.867 | 22x |
| R8 = R7 + spread NO | 193 | 2,614 / 549 | 25 | 19.35 | 1.29 | 15.08 | +9.9 | 0.899 | 19x |
| R15 = R8 + NFL rush NO < 95c | 193 | 2,632 / 556 | 26 | 19.43 | 1.34 | 15.25 | +10.8 | 1.076 | 19x |
| R16 placebo: R7 − tail NO | 193 | 2,633 / 526 | 22 | 18.88 | 1.17 | 14.52 | +7.5 | 0.861 | 19x |
| R7 + H5 (one game-level leg per game) | 193 | 2,650 / 536 | 23 | 20.17 | 1.14 | 15.56 | +7.4 | 0.860 | 19x |
| R8 − game-line YES and moneylines | 191 | 2,656 / 558 | 27 | 20.74 | 1.30 | 16.02 | +11.0 | 0.918 | 18x |
| R8 + copy cap 1 | 159 | 3,450 / 638 | 48 | 40.01 | 1.20 | 35.71 | +12.3 | 1.147 | 7x |

The table reproduces CLA-458's golden values (R0 1 / 6.93, R7 22 / 16.88, R8 25 / 19.35, copy cap 48 / 40.01).

**Marginal checks against R7** (Δclean vs Δnull). A rule earns credit only if Δclean is greater than Δnull:

| Added to R7 | Δclean | Δnull | Δexp ask | Verdict |
|---|---:|---:|---:|---|
| spread NO veto (→ R8) | +3 | +2.31 | +2.47 | at the null; shadow only |
| + NFL rush NO < 95c (R8 → R15) | +1 | +0.17 | +0.08 | one ticket; too thin |
| H5 one game-level leg | +1 | +2.79 | +3.29 | **below the null** |
| remove tail NO (placebo) | 0 | +1.75 | +2.00 | removing tail NO costs; the legs carry their weight |
| remove game-line YES/ML (from R8) | +2 | +0.94 | +1.39 | small; shadow |

**Maya:** R1 is the only single rule with a large lift over the null (+8.7). R3 (unprotected YES) has none on its own (3 vs 3.00). Its value is compliance plus the reuse it removes, as CLA-458 found. R4 is below the null.

---

## 3. Out-of-sample ticket replay: the 38 Dec 26 tickets

### 3.1 Where the Dec 26 misses came from (34 priced tickets, 1,548 ticket-legs)

| Component | Ticket-legs | Misses | Expected | Excess | Hit | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| **`*PROT` YES < 96c** | 690 | 115 | 71.4 | **+43.6** | 83.3% | 89.6c |
| C2 prop NO ceiling | 413 | 69 | 53.7 | +15.3 | 83.3% | 87.0c |
| C1 alt-spread NO | 30 | 9 | 4.3 | +4.7 | 70.0% | 85.7c |
| C1 team-total YES | 34 | 6 | 3.9 | +2.1 | 82.4% | 88.5c |
| Moneyline YES | 6 | 3 | 1.2 | +1.8 | 50% | 80.7c |
| C1 team-total NO | 6 | 1 | 1.1 | −0.1 | 83.3% | 81.8c |
| C1 total YES / spread YES | 6 | 0 | 1.2 | −1.2 | 100% | — |
| **C1 total NO** | 33 | 0 | 3.5 | −3.5 | 100% | 89.4c |
| **`*PROT` YES ≥ 96c** | 201 | 0 | 4.1 | −4.1 | 100% | 98.0c |
| Unprotected YES prop | 129 | 13 | 17.2 | −4.2 | 89.9% | 86.7c |
| **All** | 1,548 | 216 | 161.6 | **+54.4** | | |

### 3.2 Rule replay on Dec 26

| Rule set | Tickets | Vetoed hits / misses | Clean | Exp. ask | rho | Null | $/1 | Median mult |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| R0 as placed | 34 | 0 / 0 | **0** | 0.73 | 0 | 0 | 0 | 106x |
| R1 −`*PROT` < 96c | 33 | 536 / 108 | 9 | 6.41 | 1.40 | 0.73 | 0.523 | 16x |
| R3 −unprotected YES | 34 | 116 / 13 | 1 | 1.38 | 0.73 | 0.28 | 0.208 | 42x |
| R4 −spread NO | 34 | 21 / 9 | 0 | 0.83 | 0 | 0 | 0 | 106x |
| **R7** | 33 | 652 / 121 | **10** | 7.06 | **1.42** | **1.01** | 0.737 | 13x |
| R8 | 33 | 673 / 130 | 10 | 7.69 | 1.30 | 1.41 | 0.686 | 7.7x |
| R16 placebo (R7 − tail NO) | 33 | 690 / 122 | 10 | 7.70 | 1.30 | 1.42 | 0.693 | 7.7x |
| **R7 + H5** | 33 | 708 / 140 | **16** | 9.86 | **1.62** | 2.31 | 1.043 | 5.1x |
| R8 − game-line YES/ML | 33 | 710 / 139 | 15 | 9.67 | 1.55 | 2.52 | 0.980 | 5.1x |
| R8, pregame windows only | 26 | 557 / 92 | 9 | 6.33 | 1.42 | 0.80 | 0.773 | 21x |
| R8 + copy cap 1 | 26 | 794 / 135 | 18 | 15.56 | 1.16 | 12.35 | 1.070 | **1.6x** |

**What it shows:**
- **R7 transfers.** It went from 0 clean to 10 clean, against a null of 1.01. The 108 misses R1 removed were concentrated on the `*PROT` < 96c legs, which a random trim would not find.
- **The 10 R7-clean tickets are short.** Eight were 1.3–2.1x (the D26_PROT and D26EVE waves), one 4.2x and one 7.1x. The tickets were *placed* at 100–1,000x. The lint shows the compliant part of each ticket was a short ticket: the multiplier came from non-compliant legs.
- **H5 helps on Dec 26 but hurt on Dec 1–25.** Dec 26's post-window tickets stacked same-game spreads, team totals and moneylines (CLA-459: ladders on 8 of 11 games). Keeping only the highest-ask game-level leg per game removed the sub-85c lines that failed. Its record across periods is inconsistent, so it is a WARN.
- **The copy cap at 1 is infeasible on a 38-ticket, 5-NBA-game slate.** It leaves about 7 legs per ticket at a median of 1.6x.

### 3.3 What killed the R7-compliant Dec 26 tickets

- Of the 23 non-clean R7 tickets, 0 had exactly one miss. Miss counts were 2 (5 tickets), 3 (3), 4 (8), 5 (5) and 6 (2).
- Kept-leg misses by component: NO ceiling 69 vs 53.7, spread NO 9 vs 4.3, team-total YES 6 vs 3.9, moneyline YES 3 vs 1.2, total NO 0 vs 3.5, `*PROT` ≥ 96c 0 vs 4.1.
- **The most-copied misses (all placed in the `day` window, before 4:30 PM):**

| Contract | Ask | Copies |
|---|---:|---:|
| CHI N. Claxton NO 10+ rebounds | 85c | 11 |
| UTA A. Bailey NO 8+ rebounds | 85c | 10 |
| LAC B. Miller NO 8+ rebounds | 87c | 10 |
| ORL W. Carter NO 12+ rebounds | 86c | 10 |
| ATL D. Daniels NO 12+ rebounds | 86c | 8 |

  These five contracts account for **49 of the 69** NO-ceiling misses. Then come CHA N. Reid NO 25+ points (81c, 4 copies) and the LA −3 NHL spread NO (80c, 4 copies, in-game).
- **Unique KXNBAREB NO legs on Dec 26:** 34 of 42 at 84.8c (−3.8 pp, SE about 5.5 pp). On Nov 8–Dec 26 overall the series is +1.0 pp on 445 legs (CLA-458). **No rebound-family veto is justified.** The damage is copies.

### 3.4 Clustered significance

| Rule | Window | Clusters | Clean | Exp. ask | Clustered z |
|---|---|---:|---:|---:|---:|
| R1 | Dec 1–25 | 16 slates | 15 | 11.49 | 0.42 |
| R7 | Dec 1–25 | 14 slates | 22 | 16.88 | **0.53** |
| R8 | Dec 1–25 | 14 slates | 25 | 19.35 | 0.58 |
| R15 | Dec 1–25 | 14 slates | 26 | 19.43 | 0.66 |
| R7 + H5 | Dec 1–25 | 14 slates | 23 | 20.17 | 0.30 |
| R7 | Dec 26 | 8 waves | 10 | 7.06 | 1.57 |
| R7 + H5 | Dec 26 | 8 waves | 16 | 9.86 | 2.01 |

R7's clean tickets fall on only 7 of 14 slates. At the observed slate-clustered effect, z grows as √slates: 0.53 · √(N/14) = 3 gives N ≈ 449 slates for R7 (about 816 for R1). **The standing-order rules therefore have to be justified on leg calibration (CLA-458 §4: `*PROT` < 96c −6.1 pp, z −3.12, game-clustered) and on policy, not on ticket counts.**

---

## 4. Is reuse a pricing problem or a variance problem? (overdispersion test)

If a hidden common shock existed (a "rebound night", a whistle-heavy slate), NO-ceiling misses of the same series on one slate would co-move. The test uses 3,175 unique placed NO ceilings (Nov 8–Dec 26, ex-NCAAB, ask 0.80–0.99). For each cell, S = Σ(y − ask) and V = Σ ask(1 − ask), and VR = ΣS² / ΣV:

| Cell | Cells | Legs | VR |
|---|---:|---:|---:|
| slate × series | 126 | 3,163 | **0.998** |
| game × series | 580 | 3,011 | 1.03 |
| slate × sport | 43 | 3,173 | 1.08 |

**Verdict:** NO ceilings behave as independent legs at their asks. Copying one onto k tickets does not change its hit probability. It makes the k tickets' outcomes perfectly correlated on that leg: expected clean tickets are unchanged and their variance rises. This agrees with CLA-087 (cross-game correlation is zero) and CLA-471 (miss VR 1.03 at clean mids).

---

## 5. Booster components: follow-through verdicts

### 5.1 What Dec 26 adds (unique legs; overlapping with CLA-458's panel)

| Component | Unique | Hit | Ask | Hit − ask | Game-clustered z |
|---|---:|---:|---:|---:|---:|
| `*PROT` YES < 96c | 170 | 82.9% | 88.2c | **−5.2** | −2.19 |
| `*PROT` YES ≥ 96c | 42 | 100% | 97.8c | +2.2 | (all hit) |
| prop NO ceiling | 106 | 87.7% | 85.8c | +1.9 | 0.77 |
| total NO | 13 | 100% | 87.8c | +12.2 | 2.31 |
| team-total NO | 4 | 75% | 83.3c | −8.2 | −0.64 |
| alt-spread NO | 13 | 69.2% | 83.8c | −14.6 | −1.06 |
| team-total YES | 12 | 83.3% | 88.3c | −4.9 | −0.49 |
| unprotected YES prop | 30 | 80.0% | 84.7c | −4.7 | −0.58 |

### 5.2 Tail-total NO 85–97c (blueprint booster A1)

- **Dec 26:** 11 of 11 at a mean ask of 0.915 (NBA totals 245/247/241, NHL totals 13/10/10/10, NHL team totals VAN 5 and VGK 6, NFL WAS@MIN 50, NCAAF 41).
- **These 11 are already inside CLA-458's 103/107.** The cumulative record stays 103/107 (+6.7 pp, z 2.82), with no independent replication.
- **New trap: all 11 were placed in the post window (6:36–8:15 PM PT).** Most NHL games had started at 4–7 PM, so many of these were in-game NO-Over legs priced off the live score. That is a different instrument from a pregame tail booster.
- Below 85c on Dec 26, tail NO went 5 of 6 (LA team total 4 NO missed at 71c).
- **Verdict: unchanged (admit at the ask, a lead only).** Forward test F1 must now report pregame and in-game separately, and only the pregame stratum counts toward booster promotion.

### 5.3 Alt-spread NO (S1)

Dec 1–25 R4 is below the random-drop null. Dec 26 spread NO went 9 of 13 (misses: MEM 1H 21 at 76c, WAS 5 at 89c, LA 2 at 61c and LA 3 at 80c). **It stays shadow-only.** It is not blocked because the walk-forward rule fixed on Dec 15 data would not have fired (CLA-458 §5.1).

### 5.4 NFL rushing NO under 95c (S2)

There were no KXNFLRSHYDS legs on Dec 26 tickets. It stays a shadow veto with the CLA-458 F3 test.

### 5.5 Game-level stacking (H5)

The two periods disagree: Dec 1–25 is below the null, Dec 26 is above it (§2, §3.2). It is demoted to **W3 WARN**, and in tracking it is merged with CLA-451's "one game-level leg per game" for one-miss-allowed collections.

### 5.6 Dabble 16-leg accuracy

No new graded Dabble slips are readable here. The CLA-458/403 rule stands: p = min(mid, 0.965), with structural unders as the best cells. Slips stay at exactly 16 legs. The overdispersion result in §4 implies Dabble's 16 legs can be treated as independent at their mids. That supports the CLA-055 binomial miss model.

---

## 6. Copy cap: dispersion, not accuracy

R7 base; walked in file order (fwd) and reversed (rev); a leg is dropped from a ticket once K earlier tickets on the slate hold it.

| Window | K | Tickets | Legs / ticket | Clean | Exp. ask | rho | Null | $/1 | Median mult |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 1–25 | none | 193 | 25.3 | 22 | 16.88 | 1.30 | 12.77 | 0.867 | 22x |
| Dec 1–25 | 6 fwd | 192 | 24.8 | 23 | 19.36 | 1.19 | 15.14 | 0.908 | 20x |
| Dec 1–25 | 4 fwd | 190 | 23.6 | 28 | 23.64 | 1.18 | 20.14 | 0.800 | 18x |
| Dec 1–25 | 3 fwd | 187 | 22.6 | 34 | 26.00 | 1.31 | 22.30 | 0.919 | 16x |
| Dec 1–25 | 3 rev | 188 | 22.5 | 31 | 26.78 | 1.16 | 22.98 | 0.674 | 16x |
| Dec 1–25 | 2 fwd | 182 | 20.4 | 41 | 33.71 | 1.22 | 30.31 | 1.116 | 14x |
| Dec 26 | none | 33 | 22.1 | 10 | 7.06 | 1.42 | 1.01 | 0.737 | 13x |
| Dec 26 | 3 fwd | 33 | 14.7 | 15 | 12.46 | 1.20 | 7.24 | 0.822 | 4.6x |
| Dec 26 | 3 rev | 33 | 14.7 | 16 | 12.16 | 1.32 | 6.26 | 1.226 | 3.8x |
| Dec 26 | 2 fwd | 33 | 11.0 | 17 | 15.66 | 1.09 | 11.24 | 0.744 | 2.1x |
| Dec 26 | 2 rev | 32 | 11.4 | 19 | 14.63 | 1.30 | 9.88 | 1.319 | 2.3x |

- **rho never rises meaningfully above the uncapped value** (best case 1.31 against 1.30). Every gain in clean tickets is shortening plus re-dealing.
- **Return per $1 depends on ticket order** ($0.67–$0.92 on Dec 1–25 at K = 3; $0.74–$1.32 on Dec 26 at K = 2). That is the signature of variance.
- **Keep the copy count as W1 WARN at the third copy**, and track "slates with zero clean tickets" as a dispersion KPI (CLA-458 F5).
- When Blaine wants many tickets on a small slate, **reduce the ticket count** rather than force more distinct legs from a thin compliant pool (§7).

---

## 7. Rung feasibility and compliant supply

On Dec 26, 53% of priced ticket-legs were non-compliant: 690 sub-96c `*PROT` YES plus 129 unprotected YES, out of 1,548. To see what a compliant builder could have done with the same placed supply, Devon built **one safest-first ticket per slate**:
- unique compliant legs only, ask from 0.85 to 0.99, sorted by ask with the highest first;
- one leg per player;
- legs added until the ask product reaches the rung.

| Rung | Slates reached (R8, ≥ 85c) | Clean | Expected at ask | Median legs |
|---|---:|---:|---:|---:|
| 5x | 14 | 3 | 2.71 | 13 |
| 10x | 14 | 1 | 1.33 | 18 |
| 25x | 13 | 0 | 0.49 | 24 |
| 50x | 12 | 0 | 0.23 | 42 |
| 100x | 12 | 0 | 0.11 | 48 |
| 250x | 10 | 0 | 0.04 | 55 |

With a 90c floor, the 50x rung is reachable on only 6 of 14 slates and 250x on 3.

**Reading:**
- **Fairly priced legs cannot make a long ticket likely.** A compliant 100x ticket has about a 1% chance by construction, whatever the selection.
- The lift available from leg selection is the rho of the compliant pool: about 1.0–1.4 (and CLA-473 measured compliant 85c+ legs at +1.8 pp over the mid). It does not change the 1/rung arithmetic.
- **The CLA-459 conclusion generalises to every slate.** When the requested rung needs non-compliant legs, the builder should **skip the rung and report** (G1), not fill it with `*PROT` < 96c or unprotected YES legs. That is the rule that raises the per-leg hit rate of what is actually placed.

---

## 8. Audit of the CLA-458 Python port (`cla458_booster_postmortem.py`)

| # | Defect | Effect | Fix in `cla491_lint_v2.py` |
|---|---|---|---|
| P1 | `component()` tests `"GAME" in s or "ML" in s`. Every `KXMLB*` series contains "ML". | MLB player-prop YES legs become `A_ml_yes`, so **an unprotected MLB YES prop escapes H2** and NO props escape C2. Latent: there are 0 MLB legs in Dec, but the spring season will hit it. The jq `comp` has the same bug. | `market_kind()` strips `KX` + league + `PROT` + the period prefix, then matches the remainder exactly against GAME / SPREAD / WINMARGIN / TOTAL / TEAMTOTAL |
| P2 | `VETO["rush"]`, `VETO["n98"]` and the S3 check compare `l["a"]` directly. | An unpriced NO ceiling raises `TypeError` in `lint_ticket` and `shadow_rows`. Dec 26 had 72 unpriced ticket-legs on 4 tickets. | None-safe `_lt` / `_ge` |
| P3 | Copy counts keyed by `l["t"]` | YES and NO on one contract share a count | key `ticker|side` |
| P4 | `p_leg = (ask + bid)/2` whenever a bid exists | Empty-book mid trap (CLA-470: a 1c bid fakes a 50c mid) | `p_leg` = mid if bid ≥ 0.30, else ask |
| P5 | H4 copy cap 1 and H5 are hard BLOCKs | Neither beats the random-drop null on Dec 1–25 (§2, §6), and cap 1 empties Dec 26 tickets | demoted to W1 / W3 WARN |
| P6 | Unpriced `*PROT` YES classed as `C6_protlt96` | Correct and conservative (it closes the CLA-468 "unpriced PROT copies escape the 96c replay" hole); kept | kept, with comment |

---

## 9. Fix specification: shadow lint v2 (implementable)

### 9.1 Features (per candidate leg, at build time, before game start)

| Feature | Definition |
|---|---|
| `league, kind, prot` | `market_kind(series)`: league prefix after `KX`; `kind` ∈ {ml, spread, total, tt, prop}; `prot` = series ends in `PROT` |
| `component` | as CLA-458, using `kind` instead of substring tests |
| `ask, bid` | pregame quote at build time |
| `p_leg` | mid if bid ≥ 0.30, else ask (CLA-470) |
| `player_key` | `game|ticker segment 3` for props; `game|GL|series` for game lines |
| `copies_slate` | earlier tickets on this slate holding `ticker|side` |
| `gl_per_game` | game-level legs (C1 or A) from one game on this ticket |
| `compliant_mult` | 1 / Π ask over the legs that survive H1–H3 |
| `target_mult` | the requested rung |
| `pregame` | `built_at_utc` < scheduled start (required for A1 credit) |

### 9.2 Rules

| ID | Type | Rule | Evidence |
|---|---|---|---|
| H1 | BLOCK | NCAAB leg | standing order; +33.7 excess (CLA-458) |
| H2 | BLOCK | YES player prop without `PROT` (MLB-safe parser) | standing order; 138 ticket-legs on Dec 26 |
| H3 | BLOCK → **switch player** | `*PROT` YES with ask < 0.96 or unpriced | +43.6 of +54.4 Dec 26 excess; Dec 26 R1 9 clean vs 0.73 null; 96c+ 201/201 |
| G1 | **SKIP_RUNG** | H1–H3 fire and `compliant_mult < target_mult` | Dec 26 compliant tickets 1.3–7.1x; §7 |
| W1 | WARN | third or later copy of `ticker|side` on the slate | dispersion only (§6); five rebound NO legs ×8–11 = 49 misses |
| W2 | WARN / shadow | alt-spread NO | below null Dec 1–25; 9/13 Dec 26 |
| W3 | WARN | more than one game-level leg from one game | mixed across periods |
| W4 | WARN / shadow | KXNFLRSHYDS NO, ask < 0.95 | CLA-458/321 |
| W5 | WARN | two or more legs on one player | same-player rho 0.32 (CLA-457) |
| A1 | admit at `p_leg` | total / team-total NO, 0.85 ≤ ask ≤ 0.97, at most one per game, **pregame only for credit** | 103/107, lead only; in-game stratum separate |

### 9.3 Pseudocode

```
for slate in slates:
    copies = Counter()
    for ticket in build_order(slate):                       # existing builder, unchanged
        r = lint_ticket(ticket.legs, copies, ticket.target_mult)
        write_shadow(slate, ticket, r)                      # schema 9.4; never alters a live ticket
        if r.verdict in ("PASS", "WARN"):
            copies.update(f"{l.t}|{l.sd}" for l in ticket.legs)
        # BLOCK: builder's own switch-player path (never a tighter rung); SKIP_RUNG: report, place nothing
nightly: evaluate(settled_shadow_tickets, rules) -> clean, Σ Π p_leg, random-drop null, slate-clustered z
```

### 9.4 Shadow-output schema (`cla491.lint_v2.ticket.v1`, one row per candidate ticket)

| Field | Type | Notes |
|---|---|---|
| `schema`, `slate_date`, `built_at_utc`, `ticket_label`, `target_mult` | str / float | build time must precede every leg's start for pregame credit |
| `legs` | list | `{ticker, side, sport, league, kind, component, ask, bid, p_leg, player_key, copies_slate, pregame}` |
| `verdict` | str | PASS / WARN / BLOCK / SKIP_RUNG |
| `hard`, `soft` | list[str] | rule keys with the ticker |
| `compliant_mult`, `posted_mult` | float | |
| `n_legs`, `n_compliant` | int | |
| `y_legs`, `clean`, `rand_drop_null` | filled by the grader **after settlement only** | |

---

## 10. Promotion criteria and forward tests (Dec 27+ holdout, only after Blaine opens it)

| Test | Unit | Metric | Pass |
|---|---|---|---|
| F1a tail NO 85–97c, **pregame** | unique legs | game-clustered t of (y − p_leg) | t ≥ 3.0 for a price edge; otherwise keep at ask if hit − ask ≥ −1 pp on ≥ 100 legs |
| F1b tail NO 85–97c, in-game | unique legs | same | reported separately; never counted toward F1a |
| F2 `*PROT` YES 0.90–0.96 | unique legs | game-clustered t of (y − p_leg) | H3 stays while t ≤ −2 on ≥ 150 legs; revisit only if t ≥ 0 on ≥ 300 |
| F3 spread NO | unique legs | hit − p_leg | stays shadow if ≤ −2 pp on ≥ 100 legs; re-admit if ≥ 0 |
| F4 lint replay | shadow tickets | clean − random-drop null and rho, by slate | sanity only: PASS/WARN tickets need rho ≥ 1.0 and clean ≥ null on ≥ 20 slates. Not a promotion test (needs about 450 slates for z = 3) |
| F5 copy dispersion | slates | share of slates with zero clean tickets, W1-capped vs uncapped | report only |
| F6 G1 skip-rung | rungs | compliant reach rate by rung and slate size | report only; it is a compliance gate |
| F7 MLB parser | unit test | `KXMLB*` props never classed as `A_ml_*` | must pass before any MLB slate |

Promotion also needs Blaine's explicit sign-off. Every variant goes in the multiple-testing ledger.

**Ledger entry for this brief** (about 90 looks):
- 12 rule sets × 2 windows;
- 5 marginal checks;
- 7 clustered fits;
- 11 copy-cap runs × 2 windows;
- 3 overdispersion cells;
- 11 Dec 26 component cells;
- 18 builder cells.

Nothing with nominal |z| below 3 is carried forward except the standing-order rules (H1–H3, which are policy) and the tail-NO lead (shadow).

---

## 11. Limitations and traps

- **Leg-level overlap.** Dec 26 unique legs were already in CLA-458's panel. Only the *ticket* replay is out of sample, and the 96c threshold used Dec 21–26 data.
- **Dec 26 is one slate**, mostly NBA, in 8 waves of heavily overlapping tickets. The wave-clustered z (1.57) rests on 8 clusters.
- **Dec 26 asks:** `a` is CLA-459's `a2`: the ask, or the mean ask of the same ticker+side on other Dec 26 tickets when the row had none. Four tickets with no ask at all are excluded. Post-window asks are often in-game quotes.
- **Returns assume posted-multiple fills.** CLA-403/470 show YES- and `*PROT`-heavy tickets fill at 0.64–0.75 of posted, so every $/1 figure is an upper bound.
- **Copy-cap order.** `tk458` file order is not guaranteed to be placement order. Both orders are reported, and the spread between them is the point.
- **The builder uses placed legs only.** Offered-but-unplaced legs (true passed winners) are not in a readable extract for Dec 26, so compliant supply is understated.
- **Python.** `cla491_lint_v2.py` is unexecuted; its self-test encodes the jq golden values.

---

## Appendix: files

All under `research/claude_architect/reports/CLA-491_scripts/`:
- `tk491_d26.jsonl`: the Dec 26 ticket table;
- `results.jsonl`: every table above;
- `cla491_lint_v2.py`: unexecuted;
- `README.md`: programs and golden values.

Upstream inputs: `CLA-458_scripts/tk458.jsonl`, `CLA-459_scripts/d26_legs.jsonl`, `CLA-295_scripts/wf_plc.jsonl`.
