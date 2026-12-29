# CLA-404: Follow-through on CLA-361 (leg-selection rules from the marginal effect of adding one leg)

Worker 7, 2026-12-27, about 9:19–10:00 PM PT. Reference: `research/claude_architect/reports/cla-361_leg_selection_rules_marginal_effect_of_adding_one_leg_best_q.md` (512 lines, unchanged during this run). Cross-references: CLA-394 (tick-grid fills, ladder rules T1–T3, YES-floor regime gate G1), CLA-393, CLA-348, CLA-305, CLA-303, GB-145.

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. NCAAB appears for research and stays excluded from live Kalshi tickets. This is research, spec and prototype work only: no database was opened, no order or RFQ was sent, no production file was edited, nothing was committed.

**Holdout.** I read no result for any game dated December 27 or later. The tracked panel ends December 25, the placed tickets December 26 and the Dabble legs December 25. The `*PROT` quote check uses December 26 pre-game quotes, which carry no outcomes.

**Method.** `python3` is refused in this runner. Every number comes from single-line inline `jq` programs run on extracts already on disk; they are listed in `research/claude_architect/reports/CLA-404_scripts/README.md` (P1–P10). The Python in section 6 is a spec and **was not executed**.

---

## 1. Summary

CLA-361 made five claims and set out rules R1–R12, V1–V8 and D1–D5. This follow-through re-tested each claim on the same extracts with day-clustered uncertainty, split halves and a ticket-build replay. Then I checked the rules against the live pool and against each other. The verdicts:

| # | CLA-361 claim or rule | Verdict | Evidence (this brief) |
|---|---|---|---|
| 1 | 98c+ legs buy multiplier very inefficiently (`kappa_real` 0.31) | **Confirmed, strong** | 85–95c minus 98c+ = 0.65, jackknife SE 0.046 (t 14). 98c+ legs hit 2.4 pp under their mid (−4.0 and −1.3 pp in the two halves): real miscalibration, not just spread. |
| 2 | 95–98c legs are inefficient (`kappa_real` 0.77) | **Weakened: it is a price effect, and it is visible before the bet** | 85–95c minus 95–98c = 0.19, SE 0.11 (t 1.7). Inside 95–98c, legs with `kappa_mid` ≥ 0.80 (1c-wide quotes) ran 0.88, the rest 0.67. Both groups hit their mid (+0.1 and −0.5 pp). Tight 95–98c legs were not distinguishable from 85–95c fillers (difference 0.08, SE 0.20). |
| 3 | Reused legs hit −2.9 pp against single-use legs (lead) | **Reproduced, but weaker after stratifying** | Same sample (950 / 1,428 unique legs, 11 days). Raw −2.9 pp with the SE corrected to 2.1. Stratified by band × class × sport: −2.3 pp (SE 1.7, z 1.35). First half 0.0, second half −4.1. R9 stays as a concentration cap, not a hit-rate rule. |
| 4 | R1 `need_posted = 1/(1/T − f)`: 118x / 404x / 2,105x / above cap | **Defect for 500X and 1000X** | When posted was 1.6–2.5×T, real fills paid at least 95% of T for 100X 13/13, 250X 9/12 and 500X 10/13, consistently in both halves. On the 29 targeted 500X tickets, the floor rule's ~2,100–2,600x was met twice. 1.6×T was met 16 times and paid 13; the 13 tickets below it paid 0. Planning 500X to 2,105x instead of 800x costs 0.97 nats, about 9 extra 90c legs, and cuts ticket survival by about 64%. 1000X is not "above cap": 7 of 162 tickets paid ≥ 950x. It is a low-odds rung: no posted/T band reached it on more than 2 of its 7–11 tickets. |
| 5 | `*PROT` YES under 96c is the weakest class | Not re-tested (CLA-394 reframed it as a YES-floor regime with gate G1) | Kept as V8. |
| 6 | Rules V8 + R6 + R5 + R3 + R8 together | **Conflict with the standing orders** | On the December 26 pool, 14 of 49 `*PROT` YES legs pass V8 (mid ≥ 96c). Only 2 also pass R6 (`kappa_eff` ≥ 0.60), both 99c asks with 1c quotes. The prototype ranks only by `kappa_eff`, so it never chooses an anchor. It blocks the first anchor (ANCHOR_SHARE) and R3 trims the lowest-`kappa` leg first, which is the anchor. **The CLA-361 builder cannot place a protected star floor.** |
| 7 | R7 + R11 (85–95c fillers, at most 4 legs per game) | **Often infeasible from NBA/NHL props alone** | On 7 of 18 tracked days the best 4 legs per game could not reach even 118x posted. They reached 400x on 10 days and 800x on 8. A fallback order is needed. |
| 8 | D2 (every Dabble leg `p_hat` ≥ 0.80) | **Calibrated but not feasible as a hard floor** | `pf` ≥ 0.80 legs hit 88.4% against 87.9% (n 121, 13 days, Brier 0.098). But only 2 of 67 slips had 16 such legs, and the median slip had none. |

**The one-line rule set (v2), shadow only until Blaine approves.**

1. **Anchors.** Choose anchors first, by hit probability. At most 2 per ticket. They are `*PROT` YES star floors with mid ≥ 0.96 and the G1 gate OFF, or vetted independent tail-total/spread NO boosters. Anchors are exempt from the efficiency floor and are never trimmed.
2. **Fillers.** Add fillers by realized-efficiency rank (`kappa_mid`). Admit 85–95c at `kappa_mid` ≥ 0.80, and 95–98c only at `kappa_mid` ≥ 0.80 (in practice a 1c-wide quote). **Never use a 98c+ leg as a filler.**
3. **Sizing.** Plan the posted multiple to `min(1/(1/T − f), 1.6·T)`. Build to 1.25·T first, take the quote, and add only if the quote is short.
4. **1000X.** Flag the 1000X rung `LOW_FILL_ODDS`.
5. **Reuse and same-game caps.** Keep the reuse cap as a concentration rule. Use per-team caps from CLA-403 (NBA 6, NFL 3, NHL 1) in place of the flat 4 per game. When the safer rung is capped, switch to another player, never to a tighter rung on the same player.
6. **Anchor composition check.** Before adding `*PROT` anchors to a 250X+ ticket, check with paired quotes that the maker's price does not punish them (A4, from CLA-403's December 27 fill ratios). Boosters are total NO only.
7. **Dabble.** Rank by `pf` and fill all 16. Report how many legs fall below 0.80 instead of blocking the slip.

Section 4 states the rules exactly, section 5 works through examples, section 6 gives the prototype and section 7 the shadow schema.

---

## 2. Inputs

| Input | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-103_scripts/panel_trk.jsonl` | 12,767 NBA/NHL tracked legs (ask 0.70–0.995, mid present, ask − mid ≤ 2.5c) | Dec 3–25, 18 days | Band efficiency, `kappa_mid` bins, Brier, ticket-build replay, slate feasibility |
| `CLA-361_scripts/tickets.jsonl` | 162 placed, priced, graded tickets; 5,784 ticket-legs; 3,539 unique (day, leg) | Nov 30–Dec 26, 16 days | Reuse contrast, posted→paid sizing |
| `CLA-303_scripts/pool_dec26_last_pregame.jsonl` | 49 `*PROT` YES legs with bid > 0, 24 players | Dec 26 (quotes only) | Anchor admissibility under V8 + R6 |
| `data/prewarm_pool/pool_20261226T1919.json` | 36 `*PROT` YES legs | Dec 26 (quotes only) | Cross-check of the above |
| `CLA-088_scripts/legs_all.jsonl` | 1,040 graded Dabble legs, 67 slips (49 complete) | Oct 28–Dec 25 | D2 feasibility and calibration |

**Trap found in the reference extract.** `CLA-361_scripts/tickets.jsonl` labels NCAAB legs `sp: "cbb"` (series `KXNCAAMB…`), while `panel_trk.jsonl` uses `"ncaab"`. A filter on `"ncaab"` keeps every NCAAB leg; my first reuse pass did exactly that and returned −1.7 pp on 3,018 legs. CLA-361's own reuse numbers did exclude NCAAB, and with `sp != "cbb"` I reproduce them exactly.

---

## 3. Follow-through results

### 3.1 Band efficiency with day-level uncertainty

`kappa_real = ln(mean ask)/ln(hit)` per band, with a leave-one-day-out jackknife over 18 days (P1). A ticket built from one band to posted `X` survives with probability `X^(−1/kappa_real)`.

| Band | `kappa_real` | Jackknife SE | Contrast vs 85–95c | SE | t |
|---|---|---|---|---|---|
| 85–95c | 0.961 | 0.038 | — | — | — |
| 95–98c | 0.767 | 0.113 | 0.193 | 0.115 | 1.7 |
| 98c+ | 0.315 | 0.054 | 0.646 | 0.046 | 14.0 |

The 98c+ result is the only one of CLA-361's efficiency findings that clears t 3. The 95–98c gap is in the right direction but not established on its own.

### 3.2 What drives the 95–98c gap: quote width, which is known before the bet

`kappa_mid = ln(ask)/ln(p_hat)` with `p_hat = min(mid, ask)` is computable from the quote. In the 95–98c band it is almost a direct readout of width. A 96c ask with a 1c spread has `kappa_mid` 0.887; with a 2c spread, 0.796.

Calibration, Brier and realized efficiency by admission class (P2, P3; NBA/NHL tracked, 18 days):

| Class | n | Days | Mean `p_hat` | Hit | Hit − `p_hat` (pp) | H1 / H2 gap (pp) | Brier (`p_hat`) | Brier (ask) | `kappa_real` |
|---|---|---|---|---|---|---|---|---|---|
| 70–85c | 5,844 | 18 | 0.769 | 0.778 | +0.9 | −0.3 / +2.2 | 0.1716 | 0.1715 | ~1.0 |
| 85–95c | 5,640 | 18 | 0.887 | 0.891 | +0.4 | +0.3 / +0.5 | 0.0965 | 0.0965 | 0.96 |
| 95–98c, `kappa_mid` ≥ 0.80 ("tight") | 519 | 17 | 0.949 | 0.950 | +0.1 | −0.4 / +0.5 | 0.0474 | 0.0475 | 0.88 |
| 95–98c, `kappa_mid` < 0.80 ("wide") | 504 | 18 | 0.949 | 0.944 | −0.5 | −0.8 / −0.2 | 0.0520 | 0.0524 | 0.67 |
| 98c+ | 260 | 15 | 0.970 | 0.946 | **−2.4** | −4.0 / −1.3 | 0.0513 | 0.0522 | 0.31 |

Splits at December 14: tight 95–98c ran 0.81 then 0.97; wide ran 0.63 then 0.70; fillers 0.96 then 0.97. Tight minus wide: 0.21 (SE 0.22). Fillers minus tight: 0.08 (SE 0.20).

Reading:

- Tight and wide 95–98c legs have the **same mid (0.949) and both hit it**. Wide legs cost more because their ask sits further above the mid. The mid stays the leg probability, as CLA-184, CLA-273 and CLA-361 found.
- The penalty belongs in the price term (`kappa_mid`), which the builder already sees. A band ban throws away tight 95–98c legs that were as efficient as 85–95c fillers on this panel.
- **98c+ is different**: those legs miss their mid in both halves, so no quote is tight enough. CLA-361's walk-forward offset test (98c+: 7 of 12 days better, Brier −2.6e-4) pointed the same way but did not clear the bar. The v2 rule simply bars 98c+ legs as fillers.

### 3.3 Ticket-build replay: what the filler rules do to a real slate

Per day, one ticket was built greedily from the tracked pool to the target posted multiple, with at most 8 legs per game (P4). No parameter was fitted; the policies are fixed rules.

| Policy | Target | Days built | Legs | Mean ask | Realized misses | Expected misses at `p_hat` | Survival at `p_hat` |
|---|---|---|---|---|---|---|---|
| `SAFE_p` (highest `p_hat` first) | 118x | 9 | 93.3 | 0.947 | 6.33 | 5.51 | 0.33% |
| CLA-361 R7 (85–95c, ≤ 3c, rank `kappa_mid`) | 118x | 15 | 31.2 | 0.856 | 5.40 | 4.65 | 0.65% |
| v2 filler rule (85–98c, `kappa_mid` ≥ 0.80) | 118x | 15 | 31.2 | 0.856 | 5.40 | 4.65 | 0.65% |
| `kappa_mid` rank, no band | 118x | 18 | 14.6 | 0.714 | 3.78 | 4.23 | 0.67% |
| Only 95c+ by `p_hat` | 118x | 0 | — | — | — | — | infeasible |
| `SAFE_p` | 404x | 9 | 104.2 | 0.942 | 7.33 | 6.76 | 0.09% |
| CLA-361 R7 | 404x | 14 | 40.0 | 0.859 | 6.79 | 5.82 | 0.18% |
| v2 filler rule | 404x | 14 | 40.0 | 0.859 | 6.79 | 5.82 | 0.18% |
| `kappa_mid` rank, no band | 404x | 16 | 18.2 | 0.711 | 4.81 | 5.34 | 0.18% |

Reading:

- **Hit-probability-first building is the trap.** Sorting by `p_hat` needs about 100 legs, works on only half the days and halves survival at the same multiple. This is CLA-361's central point and it holds.
- CLA-361 R7 and the v2 filler rule built identical tickets. Ranking by `kappa_mid` exhausts the 85–90c legs before any 95–98c leg ranks. The v2 change matters only when the pool runs short (below).
- Ranking by `kappa_mid` with no band floor drifts to 70–85c legs. That halves the leg count at the same survival (0.67% against 0.65% at 118x; 0.18% both at 404x). So the 85c floor that Blaine's research priority asks for (85%+ legs) **costs no measurable survival**. It does mean more legs, and so more void and scratch exposure. Keep the 85c floor.
- Realized minus expected misses: +0.75 to +0.97 per ticket for the band rules and −0.45 to −0.53 for the unbanded rank, on 14–18 tickets. Rungs of the same player are on these tickets (the panel has no player id) and they move together, so these gaps are noise-level. They are not evidence either way.

**Slate feasibility (P10).** With the CLA-361 R11 cap of 4 legs per game and 85–95c fillers at most 3c wide, the best 4 legs per game summed to at least `ln(118)` on 11 of 18 days, `ln(400)` on 10 and `ln(800)` on 8 (median 12 games a day, minimum 2). These are NBA and NHL props only, so NFL, MLB, NCAAF and game-line boosters would add supply. Even so, a rule that ends with `POOL_EXHAUSTED` on a third of days needs an explicit fallback order. Section 4.4 gives one, and it never passes through a tighter rung on the same player or a 98c+ filler.

### 3.4 Reuse: reproduced, weaker after stratification

Unique (placement day, leg), ex-NCAAB, days with both single-use and reused legs (P5). The SE is the date-clustered SE of the difference in means.

| Cut | Reused n | Single n | Days | Reused hit − ask (pp) | Single (pp) | Difference (pp) | SE | z |
|---|---|---|---|---|---|---|---|---|
| All (CLA-361 sample) | 950 | 1,428 | 11 | −2.2 | +0.7 | −2.9 | 2.1 | 1.4 |
| Stratified band × class × sport | 950 | 1,428 | 11 | | | −2.3 | 1.7 | 1.35 |
| Current-rule classes only (no standard YES props), stratified | 862 | 1,130 | 10 | | | −2.5 | 2.1 | 1.2 |
| Before Dec 14, stratified | 295 | 682 | 6 | | | 0.0 | 1.1 | 0.0 |
| Dec 14 on, stratified | 655 | 746 | 5 | | | −4.1 | 2.2 | 1.9 |

Reused legs carried higher asks (0.878 against 0.840), and higher-ask placed legs ran further under their ask (CLA-361 table 5.1). That explains about 0.6 pp of the gap. The remainder sits entirely in the last five slates, the same Dec 16–26 window in which CLA-394 found a YES-floor regime. CLA-361 reported an SE of 1.7 pp for the raw difference. My date-clustered SE for the same difference is 2.1 pp; the SE formula probably differs.

**Consequence.** R9 survives as an exposure cap because one miss on a reused leg kills several tickets at once. The ticket-leg gap (−1.7 pp) is about three times the unique-leg gap (−0.6 pp), and that is arithmetic, not a hit-rate claim. Do not justify it, or tighten it, on the reuse hit-rate difference.

### 3.5 Sizing: the floor model overbuilds 500X and mislabels 1000X

CLA-361 R1 plans the posted multiple to `1/(1/T − f)` with f = $0.001525 (about 15 ticks of $0.0001). That gives 118x, 404x and 2,105x, and 1000X "above cap" because a constant floor caps payout at `1/f` = 656x. Real fills say otherwise (P6).

**Share of tickets paid at least 0.95·T, by posted/T (162 tickets, Nov 30–Dec 26):**

| Posted / T | 100X | 250X | 500X | 1000X |
|---|---|---|---|---|
| 1.00–1.25 | 4 / 9 | 1 / 4 | 1 / 7 | 2 / 9 |
| 1.25–1.60 | 5 / 8 | 5 / 11 | 2 / 6 | 1 / 11 |
| **1.60–2.50** | **13 / 13** | **9 / 12** | **10 / 13** | 1 / 7 |
| 2.50–4.00 | 14 / 15 | 9 / 10 | 12 / 14 | 1 / 7 |
| 4.00+ | 65 / 66 | 40 / 44 | 17 / 21 | 2 / 10 |
| Ever paid ≥ 0.95·T | 101 | 64 | 43 | 7 |

The 1.6–2.5 band held in both halves: before Dec 14 it was 10/10, 5/6 and 6/8, and from Dec 14 3/3, 4/6 and 4/5. Below 1.6, the halves gave 5/12, 3/8 and 3/7, then 4/5, 3/7 and 0/6.

**Rule check on the 63 tickets with an explicit 100/250/500 target:**

| T | Tickets | Paid ≥ 0.95T | Floor rule: met → paid | not met → paid | 1.6·T rule: met → paid | not met → paid |
|---|---|---|---|---|---|---|
| 100 | 14 | 13 | 12 / 12 | 1 / 2 | 8 / 8 | 5 / 6 |
| 250 | 20 | 11 | 6 / 9 | 5 / 11 | 6 / 9 | 5 / 11 |
| 500 | 29 | 13 | 2 / 2 | 11 / 27 | **13 / 16** | **0 / 13** |

- At 100X and 250X the two rules agree or are equivalent: 118x against 160x, and 404x against 400x.
- At 500X the floor rule asks for about 2,100–2,600x, which almost no ticket met, yet 11 tickets below it were paid. The 1.6·T rule separates paid from unpaid cleanly. Planning 500X to 2,105x instead of 800x adds 0.97 nats: about 9 legs at 90c (73 against 64). At-mid survival drops from 0.083% to 0.030%, a 64% loss for nothing.
- The constant floor is a good *average* price model but a biased *sizing* model. Its walk-forward log error has bias −0.22 under 300x (it over-promises payout) and +0.14 at 300–2,000x and +0.17 above 2,000x (it under-promises). A walk-forward linear model `P = b0 + b1·A` did no better (MAE 0.39 against 0.37 for the floor, 127 test tickets on 12 days; P7). The paid price clusters on a tick grid (CLA-394), so the maker's price is lumpy, and the quote is what decides.
- **1000X** is reachable but unreliable: 7 tickets ever paid ≥ 950x, and no posted/T band reached it on more than 2 of its 7–11 tickets. CLA-361 labelled it `TARGET_ABOVE_CAP`. v2 labels it `LOW_FILL_ODDS` and tells Blaine the odds before building.

**Reconciling with CLA-394 T1** (stop at posted ≥ T, block above 1.25·T). On these fills, stopping at 1.00–1.25·T reached the rung only 6 times in 20 across 100–500X. T1 as written under-builds before the quote, and CLA-361 R1 over-builds 500X. v2 uses the quote as the arbiter, in steps. Build to 1.25·T and quote. If the quote is short, extend to 1.6·T and re-quote. Stop at 2.5·T and report short. Trim per CLA-394 T3 if the first quote already pays ≥ 0.95·T. RFQs belong to a live session only; research workers never send them.

### 3.6 Anchors: the CLA-361 rules cannot place a protected star floor

On the December 26 pool, there were 49 `*PROT` YES legs with a positive bid across 24 players (P8):

| Filter | Legs |
|---|---|
| All `*PROT` YES | 49 |
| Ask ≥ 0.96 | 16 |
| `p_hat` (mid) ≥ 0.96 (V8) | 14 |
| V8 and `kappa_eff` ≥ 0.60 (R6) | **2** (both 99c ask, 1c wide) |
| V8 and `kappa_mid` ≥ 0.80 | 0 |

The single early snapshot (`pool_20261226T1919.json`, 36 legs) agrees: 7 legs at ask ≥ 96c, 2 passing both.

Three prototype defects compound this (CLA-361 section 8):

1. **`build()` ranks only by `kappa_eff`.** A 99c/98c anchor has `kappa_eff` 0.665 against 0.94–0.95 for fillers, so the loop closes the gap before any anchor ranks.
2. **`ANCHOR_SHARE` blocks the first anchor** whenever the ticket has fewer than 3 legs: `hi = 1 > 0.25 × (0 + 1)`.
3. **The R3 surplus trim removes the lowest `kappa_eff` first**, which is the anchor whenever one is present.

Together they contradict the standing order to anchor tickets with safe `*PROT` YES floors. Anchors cost little survival because they are few. Two 99c anchors (mid 0.985) on a 250X ticket change at-mid survival from 0.179% to 0.174% (−3%; section 5.2). So v2 gives anchors their own lane: chosen by hit probability, exempt from the efficiency floor, capped at 2, never trimmed.

Two other notes on the anchor lane:

- V8 itself is under review. CLA-394 found the `*PROT` shortfall under 96c is a Dec 16–26 YES-floor regime shared by standard YES, and that the 96c cliff fails out of period (Nov: 45 of 48 at 96c+). v2 keeps V8 (mid ≥ 0.96) and adds CLA-394's G1 gate: when G1 is ON, no YES-floor anchor at all.
- NHL has no `*PROT` series, so NHL YES player props are inadmissible (V3), and NHL anchors can only be tail-total NO boosters.

### 3.7 Dabble: the 0.80 floor is calibrated but rarely fillable

Graded Dabble legs on 16-leg slips (P9):

| Cut | n | Mean `pf` | Hit | Brier | Days |
|---|---|---|---|---|---|
| `pf` ≥ 0.80 | 121 | 0.879 | 0.884 | 0.0982 | 13 |
| `pf` < 0.80 | 919 | 0.635 | 0.619 | — | — |

- Slips with all 16 legs at `pf` ≥ 0.80: 2 of 67 (both on Nov 1 and Nov 14).
- Median count per slip: 0. Maximum on any date after Nov 23: 3.

The builder's probability is calibrated where it is high, but the boards it saw did not offer 16 such legs. A hard D2 floor would block almost every slip, and Dabble must always be exactly 16 legs. v2 turns D2 into a ranking rule plus a reported shortfall count, `D2_SHORT = 16 − (legs with p_hat ≥ 0.80)`. Survival arithmetic shows what is at stake: 16 legs at 0.86 survive 8.95% of the time; 9 at 0.86 plus 7 at 0.72, 2.58%; 16 at 0.65, 0.10%. (The `pm` field at ≥ 0.80 hit 81.9% against 87.7%, n 72. Rank on `pf` or a Kalshi mid, not on `pm`.)

### 3.8 Cross-check with same-evening follow-throughs (CLA-399, CLA-402, CLA-403)

Three other workers re-tested neighbouring CLA-36x reports the same evening. Where their findings touch these rules:

- **Sizing (CLA-402).** CLA-402 used the same `tickets.jsonl` and found that about 140x, 600x and 1,100x posted give 80–90% attainment at 100X, 250X and 500X. My 1.6·T (160/400/800) corresponds to about 75% attainment (9/12 and 10/13 at 250X and 500X). The two agree once the attainment level is matched. S2's quote steps (1.25·T → 1.6·T → 2.5·T) cover both: 2.5·T is 625x and 1,250x at 250X and 500X. CLA-402 also found that 1000X was reached on 7 of 44 tickets posted ≥ 1,000x, which matches `LOW_FILL_ODDS`.
- **Composition changes the fill (CLA-403).** On December 27 receipts (no outcomes), NO-only NBA tickets filled at 0.99–1.02 of posted at 100–500X, and at 1,869x on a 1000X target. YES/`*PROT`-heavy tickets filled at 0.67–0.75 of posted at 100X and 0.01–0.33 at 500X+. My Nov 30–Dec 26 composition split shows the same direction but much more weakly. Median paid/posted was 0.54 for tickets with any `*PROT` leg against 0.69 for mixed tickets at 100–1,000x posted, and 0.25 against 0.48 above 1,000x. Tickets at least 80% NO were not better than mixed in that window (0.60 and 0.39).
  - **Consequence for the anchor lane.** A `*PROT` anchor may cost more through the maker's price than through its own miss probability. v2 adds rule A4 below, which a live session tests with paired quotes. Until then, at most 2 anchors per ticket and none on 500X+ NO-only tickets.
- **Per-game caps (CLA-399, CLA-403).** CLA-399 found that a 3-per-game cap halves reach with no hit-rate basis. CLA-403 measured same-game miss dispersion of 85–95c NO ceilings at 1.006 for NBA (114 games), 0.92 for NFL and 1.23 for NHL, and proposed caps per team of NBA 6, NFL 3 and NHL 1. These are better grounded than CLA-361's flat 4 per game, so v2's E2 adopts them. That also relieves much of the feasibility problem in section 3.3.
- **Boosters (CLA-403).** Only total NO beat its ask (+6.7 pp at 85–96c, 107 legs); spread NO ran −3.5 pp and should stay shadow. v2's B1 therefore admits **total NO** boosters only; spread NO stays a shadow candidate.

---

## 4. Leg-selection rules v2 (supersede CLA-361 sections 6.1–6.5 where marked)

Rules are checked in this order: hard vetoes, then planning, anchors, fillers, exposure, boosters, Dabble, audit. **Shadow** means the rule writes its verdict to the receipt and changes nothing until Blaine approves.

### 4.1 Definitions (exact)

| Field | Definition |
|---|---|
| `a`, `b` | Side ask and side bid at build time (dollars per $1 contract). |
| `w` | `a − b`. |
| `mid` | `(a + b)/2`. For a `*PROT` YES leg, use the standard twin's mid when the twin is quoted with `w ≤ 0.05`; otherwise its own mid. |
| `p_hat` | `min(mid, a)`. The leg probability. |
| `kappa_mid` | `ln(a)/ln(p_hat)`. Log multiple bought per log survival spent, at the quote. 1.0 = priced at its probability. |
| `credit_sg` | 0.94 if another leg from the same game is already on the ticket, else 1.00 (GB-145). |
| `kappa_eff` | `(ln(1/a) + ln(credit_sg)) / (−ln p_hat)`. |
| `role` | `ANCHOR` or `FILLER`. Assigned by rules A1–A3 and F1–F3. |
| `need_posted(T)` | `min(N_floor, 1.6·T)` with `N_floor = 1/(1/T − f)` if `1/T > f`, else infinity; `f` is the walk-forward dollar floor (CLA-361 `wf_floor_by_day.jsonl`, $0.001525 entering Dec 27). Gives 118x, 400x, 800x, 1,600x. |
| `posted` | `1/Π a` over the ticket's legs. |
| `reuse_count` | Tickets already in this wave that carry the exact ticker and side. |
| `G1` | CLA-394 YES-floor regime gate. ON when the trailing 3 slates of YES floors at 85–96c show hit − ask ≤ −2.5 pp on n ≥ 60. |

### 4.2 Hard vetoes (unchanged from CLA-361 V1–V8, restated)

| ID | Veto code | Check |
|---|---|---|
| V1 | `OUT_OF_SCOPE` | Series not NBA, NFL, NHL, NCAAF, MLB (NCAAB research only). Reject soccer, tennis, UFC and any other sport. |
| V2 | `NCAAB_EXCLUDED` | `KXNCAAMB*` / `KXNCAAWB*` on a live ticket. Note that extracts may label these `cbb`. |
| V3 | `YES_PLAYER_NEEDS_PROT` | A YES player prop whose series name lacks `PROT`. NHL YES player props are therefore inadmissible. |
| V4 | `PROTECTED_OFF` | Ticket-level: Protected Picks must be on before the RFQ. |
| V5 | `SWITCH_PLAYER` | A tighter rung on a player whose safer rung is at its cap. Move to a different player. No player NO ceiling traps. |
| V6 | `SAME_PLAYER` | Second leg on the same athlete on one ticket. |
| V7 | `WIDE_QUOTE` | `w > 0.05` or `b ≤ 0`. |
| V8 | `PROT_LT96` | `*PROT` YES with `p_hat < 0.96`. |

### 4.3 Planning and quote steps (changed: CLA-361 R1, R2, R3)

| ID | Rule |
|---|---|
| S1 (replaces R1) | Compute `need_posted(T)`: 100X → 118x, 250X → 400x, 500X → 800x, 1000X → 1,600x with flag `LOW_FILL_ODDS` (7 of 162 past tickets ever paid ≥ 950x). Tell Blaine about `LOW_FILL_ODDS` before building; never claim 1000X is "above cap". |
| S2 (replaces R2) | Quote in steps. (a) Build to `1.25·T` and request the quote. (b) If best paid ≥ 0.95·T, stop, and run S3. (c) Otherwise extend by the filler rank to `need_posted(T)` and re-quote. (d) If still short, extend to `2.5·T` once. If the quote is still short after that, report `RUNG_SHORT` with the best paid multiple; do not keep adding. |
| S3 (replaces R3) | Trim surplus only when the quote already beats 0.95·T. Remove **fillers only**, lowest `kappa_eff` first, while the modelled paid multiple `1/(A + f_t)` stays ≥ 0.95·T, using the ticket's own residual `f_t = P − A`. Then re-quote (CLA-394 T3: the maker may keep its tick price). Anchors are never trimmed. |
| S4 (= R4) | Re-quote after adding any 99c+ leg (`MAKER_CHECK`). |
| S5 (CLA-394 T2) | WARN at posted ≥ 500x and BLOCK at fair ticks under 5 (posted > 2,000x). Only the 1000X rung's 2.5·T extension can reach this. |

### 4.4 Anchors (new lane; replaces CLA-361 R8)

| ID | Rule |
|---|---|
| A1 | Anchor candidates: (i) `*PROT` YES star floors passing V3 and V8 with `w ≤ 0.03`, only when `G1` is OFF; (ii) vetted independent tail-total or spread NO boosters (B1) at ask ≥ 0.90. |
| A2 | Choose anchors **first**, by `p_hat` descending, at most **2 per ticket**, at most 1 per game, and from games not otherwise used by another anchor. Anchors are exempt from F2 (efficiency floor) but not from V1–V8. |
| A3 | Anchor exposure: at most `max(2, ceil(0.25·W))` tickets per wave (R9), and at most 3 tickets of one rung family. If capped, take the next player's anchor (V5), never a tighter rung on the same player. |
| A4 (shadow; live session only) | Composition check. On a ticket of 250X or more, quote the ticket with and without its `*PROT` anchors (the same fillers re-extended to the same posted). Keep the anchors only if `paid_with × Π p_hat(anchors) ≥ paid_without`, i.e. the value at mid does not fall (CLA-403: YES/`*PROT`-heavy tickets filled at 0.01–0.33 of posted at 500X+). Until 10 paired quotes exist, no `*PROT` anchor on 500X+ tickets that are otherwise NO-only. |

### 4.5 Fillers (changed: CLA-361 R5–R7)

| ID | Rule |
|---|---|
| F1 | Filler band: ask 0.85–0.98. **No filler at ask ≥ 0.98** (`FILLER_GE98`). 98c+ legs hit 2.4 pp under their mid; 85–95c minus 98c+ `kappa_real` = 0.65, t 14. |
| F2 | Efficiency floor: `kappa_mid ≥ 0.80` **and** `kappa_eff ≥ 0.60` (`ADD_INEFFICIENT`). For 95–98c asks this means a 1c spread: 96c/95c gives `kappa_mid` 0.797 and fails; 96c/95.5c mid gives 0.887 and passes. |
| F3 | Rank by `kappa_eff` descending; break ties by higher `p_hat`. Add until the S2 step target is met. |
| F4 | Pool-exhausted fallback, in this order, re-ranking after each step: (1) widen F2's `w` allowance from 3c to 5c (V7 still applies); (2) add NFL, NCAAF and MLB fillers and B1 total-NO boosters; (3) report `POOL_EXHAUSTED` and offer Blaine the next-lower rung. The E2 per-team caps (NBA 6) already give much more room than CLA-361's flat 4 per game (CLA-348: same-game NBA player legs are independent against the mid). **Never** fall back to 98c+ fillers, to 70–85c legs below the 85c research floor, or to a tighter rung on the same player. |

### 4.6 Exposure and independence (CLA-361 R9–R11, rationale corrected)

| ID | Rule |
|---|---|
| E1 (= R9) | Reuse cap: a leg may sit on at most `max(2, ceil(0.25·W))` tickets of a `W`-ticket wave and at most 3 tickets of the same rung family. **Rationale:** one miss kills every ticket that carries it. The hit-rate gap of reused legs is a lead only (−2.3 pp stratified, SE 1.7, concentrated after Dec 14). |
| E2 (changed from R11) | Per-team caps from CLA-403's same-game miss dispersion: NBA 6, NFL 3, NHL 1 player legs per team; at most one game-level leg (total or spread) per game. Not all of a game's legs may depend on one script (for example a star's points floor + team total over + spread). This replaces CLA-361's flat 4 per game, which section 3.3 showed is often infeasible and which CLA-399 found has no hit-rate basis. |
| E3 (= R10) | Same-game credit 0.94 in `kappa_eff`. The real quote decides (S2). |
| E4 | One leg per player per ticket (V6), across anchors and fillers. |

### 4.7 Independent boosters (CLA-361 R12, unchanged)

| ID | Rule |
|---|---|
| B1 (narrowed) | **Total NO only**: NHL NO Over 9.5/10.5 (goalies, xG, referees vetted; CLA-341/343), and NBA, NFL and NCAAF extreme-total NO, from games not otherwise on the ticket. As fillers they need ask 0.85–0.98 and F2; as anchors, A1(ii). GB-145 measured 99–101% payout credit for them; CLA-403 found total NO +6.7 pp at 85–96c. Spread NO stays a shadow candidate (CLA-403: −3.5 pp, −5.6 pp Dec 15–26). |

### 4.8 Dabble 16-leg slips (changed: D2)

| ID | Rule |
|---|---|
| D1 | Exactly 16 legs, always. |
| D2 (changed) | Rank candidates by `p_hat` descending. `p_hat` is the Kalshi mid of the same line where one exists, else the builder's `pf` (not `pm`). Fill all 16. Record `D2_SHORT = 16 − #(p_hat ≥ 0.80)`. If `D2_SHORT > 8`, tell Blaine the slip's at-`p_hat` survival before he places it. |
| D3 | One leg per player, at most 2 per game, no two legs needing the same script. |
| D4 | NHL slates: finalize after goalie and injury reports (about 2:30 PM PT). |
| D5 | Swap a leg only if `p_in − p_out ≥ 0.03` and the new leg passes D3. |

### 4.9 Audit

| ID | Rule |
|---|---|
| AU1 | Pre-bet immutable receipt per candidate (schema in section 7): role, verdict codes, `kappa_mid`, `kappa_eff`, `need_posted`, quote step, reuse. Never `--skip-audit` on a live ticket. |
| AU2 | Post-quote: record each quote step (posted, paid, fair ticks, S3 trim proposal). |
| AU3 | Post-mortem: per graded ticket, the missed legs with role and verdicts. Mark the ticket pivotal (lost by one leg) or multi-miss. Report anchor misses separately from filler misses. |

---

## 5. Worked examples

Assumes f = $0.001525. Quotes are illustrative, in the shape of the December 26 pool and tracked panel; these are not picks for any slate.

### 5.1 100X rung

`need_posted` = min(118, 160) = 118x.

1. S2(a): build to 1.25·100 = 125x. About 46 fillers at 90c/89.5c mid (`kappa_mid` 0.950) reach `ln 118`. At-mid survival is 0.608% at 118x and 0.436% at 160x.
2. Quote. Past tickets at posted 1.25–1.6·T paid ≥ 95x 5 times in 8. If the quote pays ≥ 95x, stop.
3. If short, extend by 3 fillers to 160x and re-quote. At 1.6–2.5·T, 13 of 13 past tickets paid.

The extension costs 28% of survival but raises the rung odds from about 0.6 to near 1. That trade is Blaine's to make; the receipt shows both numbers.

### 5.2 250X rung with two protected anchors

`need_posted` = min(404, 400) = 400x (`ln` = 5.9915).

1. Anchors (A2): two `*PROT` YES star floors from different games at 99c ask / 98c bid (mid 0.985, `p_hat` 0.985, `w` 1c, `G1` OFF). They contribute `2 × ln(1/0.99)` = 0.0201 of log multiple. Their `kappa_eff` is 0.665: they would fail CLA-361's ranking but are admitted in the anchor lane.
2. Fillers: 57 legs at 90c / 89.5c mid. At-mid survival is `0.985² × 0.895^57` = **0.174%**. Without the anchors the ticket needs the same 57 fillers and survives 0.179%. The anchors cost 3% of survival.
3. Filler admission checks:

| Candidate | Ask / bid | `p_hat` | `kappa_mid` | Verdict |
|---|---|---|---|---|
| NHL NO Over 9.5, game not on ticket | 0.92 / 0.91 | 0.915 | 0.939 | admit, rank high |
| NBA player NO, 3c wide | 0.90 / 0.87 | 0.885 | 0.86 | admit |
| NBA player NO | 0.96 / 0.95 | 0.955 | 0.887 | admit (tight 95–98c) |
| NBA player NO | 0.96 / 0.94 | 0.95 | 0.796 | reject `ADD_INEFFICIENT` |
| NBA total NO | 0.98 / 0.97 | 0.975 | 0.798 | reject `FILLER_GE98` |
| `*PROT` YES | 0.93 / 0.87 | 0.90 | — | reject `PROT_LT96` (V8) and `WIDE_QUOTE` (V7) |

### 5.3 500X rung

`need_posted` = min(2,105, 800) = 800x. At 90c that is 64 fillers and an at-mid survival of 0.083%. CLA-361 R1's 2,105x needs 73 fillers and survives 0.030%, which is 64% less. On past fills, 13 of 16 targeted 500X tickets at ≥ 1.6·T were paid and none of 13 below it was. Steps:

1. Build to 625x and quote.
2. If short, extend to 800x and re-quote.
3. If still short, extend to 1,250x (2.5·T) and re-quote once.
4. Then stop, with `RUNG_SHORT` if the quote is still short.

### 5.4 1000X rung

Flag `LOW_FILL_ODDS` first: 7 of 162 past tickets paid ≥ 950x, and no posted/T band reached the rung on more than 2 of its 7–11 tickets. If Blaine keeps the rung:

1. Plan to 1,600x (at-mid survival at 85–95c fillers about 0.046%).
2. S5 WARNs at 500x and above. The 2.5·T step (2,500x) would breach fair ticks of 5 and is BLOCKed.

### 5.5 Exposure cap and switching player

Wave of 8 tickets: the cap is `max(2, ceil(2))` = 2. An 89c NBA rebounds NO (5.5) for player X is on 2 tickets already.

- For ticket 3, the builder may not take X's tighter 4.5 rung (V5 `SWITCH_PLAYER`).
- It takes the next-ranked filler from player Y or from another game.
- The same applies to a capped anchor: take the next player's 96c+ `*PROT` floor, or a B1 booster.

### 5.6 Dabble slip

The board offers 9 legs at `p_hat` ≥ 0.80 (mean 0.86) and the best 7 others average 0.72.

- The slip is still 16 legs, with `D2_SHORT` = 7 and at-`p_hat` survival 2.58%.
- Sixteen legs at 0.86 would survive 8.95%; the 67-slip history (mean 0.65) implies 0.10%.
- Swap only at a gain of at least 3 points (D5). A 0.62 → 0.64 swap is noise.

---

## 6. Prototype v2 (Python spec, not executed)

```python
# cla404_leg_admission_v2.py  (spec only: python3 is refused in the research runner; never run)
import math
from dataclasses import dataclass

F_FLOOR = 0.001525            # walk-forward floor entering 2026-12-27 (CLA-361 wf_floor_by_day.jsonl)
RATIO_NEED = 1.6              # posted/T at which 100X/250X/500X were paid in 32 of 38 past fills
STEP1, STEP_MAX = 1.25, 2.5
SAME_GAME_CREDIT = 0.94
KAPPA_MID_MIN, KAPPA_EFF_MIN = 0.80, 0.60
FILLER_LO, FILLER_HI = 0.85, 0.98          # FILLER_HI exclusive
PROT_MIN, ANCHOR_W_MAX, WIDTH_MAX = 0.96, 0.03, 0.05
MAX_ANCHORS = 2
CORE = ("KXNBA", "KXNFL", "KXNHL", "KXNCAAF", "KXMLB")
NCAAB = ("KXNCAAMB", "KXNCAAWB")

@dataclass
class Leg:
    ticker: str; side: str; series: str; game: str; player: str | None
    ask: float; bid: float; is_player_prop: bool = False
    twin_mid: float | None = None; twin_w: float | None = None; is_booster: bool = False

    @property
    def w(self): return self.ask - self.bid
    @property
    def mid(self):
        if "PROT" in self.series and self.twin_mid is not None and (self.twin_w or 1) <= WIDTH_MAX:
            return self.twin_mid
        return (self.ask + self.bid) / 2
    @property
    def p_hat(self): return min(self.mid, self.ask)
    @property
    def kappa_mid(self): return math.log(self.ask) / math.log(self.p_hat)
    def key(self): return f"{self.ticker}:{self.side}"

def need_posted(T, f=F_FLOOR):
    n_floor = 1 / (1 / T - f) if 1 / T > f else math.inf
    return min(n_floor, RATIO_NEED * T)

def rung_flags(T):
    return ["LOW_FILL_ODDS"] if T >= 1000 else []

def kappa_eff(leg, legs):
    credit = SAME_GAME_CREDIT if any(l.game == leg.game for l in legs) else 1.0
    return (math.log(1 / leg.ask) + math.log(credit)) / -math.log(leg.p_hat)

def hard_vetoes(leg, legs, reuse, W, safer_rung_capped=False, live=True):
    v = []
    if not leg.series.startswith(CORE + NCAAB): v.append("OUT_OF_SCOPE")
    if live and leg.series.startswith(NCAAB): v.append("NCAAB_EXCLUDED")
    if leg.is_player_prop and leg.side == "yes" and "PROT" not in leg.series: v.append("YES_PLAYER_NEEDS_PROT")
    if leg.w > WIDTH_MAX or leg.bid <= 0: v.append("WIDE_QUOTE")
    if "PROT" in leg.series and leg.side == "yes" and leg.p_hat < PROT_MIN: v.append("PROT_LT96")
    if leg.player and any(l.player == leg.player for l in legs): v.append("SAME_PLAYER")
    if safer_rung_capped: v.append("SWITCH_PLAYER")
    if reuse.get(leg.key(), 0) >= max(2, math.ceil(0.25 * W)): v.append("REUSE_CAP")
    return v

def game_cap(leg, legs, cap):
    return sum(l.game == leg.game for l in legs) >= cap

def pick_anchors(pool, reuse, W, g1_on):
    anchors = []
    cands = [c for c in pool if not hard_vetoes(c, anchors, reuse, W)]
    prot = [c for c in cands if "PROT" in c.series and c.side == "yes" and c.w <= ANCHOR_W_MAX and not g1_on]
    boost = [c for c in cands if c.is_booster and c.ask >= 0.90]
    for c in sorted(prot + boost, key=lambda c: -c.p_hat):
        if len(anchors) >= MAX_ANCHORS: break
        if any(a.game == c.game for a in anchors) or any(a.player and a.player == c.player for a in anchors): continue
        anchors.append(c)
    return anchors

def filler_ok(c, legs, reuse, W, cap, w_allow):
    v = hard_vetoes(c, legs, reuse, W)
    if not (FILLER_LO <= c.ask < FILLER_HI): v.append("FILLER_GE98" if c.ask >= FILLER_HI else "BELOW_85")
    if c.w > w_allow: v.append("FILLER_WIDTH")
    if c.kappa_mid < KAPPA_MID_MIN or kappa_eff(c, legs) < KAPPA_EFF_MIN: v.append("ADD_INEFFICIENT")
    if game_cap(c, legs, cap): v.append("GAME_CAP")
    return v

def extend(legs, pool, target_posted, reuse, W, log):
    A = math.prod(l.ask for l in legs)
    # F4 step 1 (width 3c -> 5c). E2 per-team caps (NBA 6 / NFL 3 / NHL 1) are approximated
    # here by a per-game cap; a real port needs the team of each player leg.
    for w_allow, cap in ((0.03, 6), (0.05, 6)):
        while 1 / A < target_posted:
            scored = []
            for c in pool:
                if c in legs: continue
                v = filler_ok(c, legs, reuse, W, cap, w_allow)
                log.append({"ticker": c.ticker, "side": c.side, "role": "FILLER", "verdicts": v,
                            "kappa_mid": c.kappa_mid, "kappa_eff": kappa_eff(c, legs)})
                if not v: scored.append(c)
            if not scored: break
            best = max(scored, key=lambda c: (kappa_eff(c, legs), c.p_hat))
            legs.append(best); A *= best.ask
        if 1 / A >= target_posted: return "OK"
    return "POOL_EXHAUSTED"                                         # F4 steps 3-4 are human/pool decisions

def build_plan(pool, T, reuse, W, g1_on):
    """Pre-quote plan. A live session then runs the S2 quote steps; research workers stop here."""
    anchors = pick_anchors(pool, reuse, W, g1_on)
    legs, log = list(anchors), []
    status = extend(legs, pool, STEP1 * T, reuse, W, log)
    A = math.prod(l.ask for l in legs)
    return {"T": T, "flags": rung_flags(T), "need_posted": need_posted(T), "step": "1.25T",
            "status": status, "posted": 1 / A, "anchors": [a.key() for a in anchors],
            "legs": [l.key() for l in legs], "survival_p_hat": math.prod(l.p_hat for l in legs), "log": log}

def s3_trim(legs, anchors, P_quote, T):
    """Only after a quote paying >= 0.95T. Fillers only, lowest kappa_eff first; then re-quote."""
    A = math.prod(l.ask for l in legs); f_t = P_quote - A
    for l in sorted([x for x in legs if x not in anchors], key=lambda l: kappa_eff(l, [x for x in legs if x is not l])):
        if 1 / (A / l.ask + f_t) >= 0.95 * T:
            legs.remove(l); A /= l.ask
    return legs

def dabble_fill(cands):
    ranked = sorted(cands, key=lambda c: -c.p_hat)
    slip, per_game = [], {}
    for c in ranked:
        if len(slip) == 16: break
        if c.player and any(s.player == c.player for s in slip): continue
        if per_game.get(c.game, 0) >= 2: continue
        slip.append(c); per_game[c.game] = per_game.get(c.game, 0) + 1
    assert len(slip) == 16, "Dabble slips are always exactly 16 legs: widen the candidate list"
    return {"legs": slip, "D2_SHORT": sum(c.p_hat < 0.80 for c in slip),
            "survival_p_hat": math.prod(c.p_hat for c in slip)}
```

**Unit-test vectors** (computed with jq in this run):

- `need_posted`: 118.0 (T 100), 400 (T 250), 800 (T 500), 1,600 (T 1000).
- `kappa_mid`: 0.950 for (0.90, 0.895); 0.939 for (0.92, 0.915); 0.887 for (0.96, mid 0.955); 0.796 for (0.96, mid 0.95); 0.798 for (0.98, mid 0.975), rejected anyway by `FILLER_GE98`; 0.665 for (0.99, mid 0.985), an anchor only.
- 250X with two 99c anchors: 57 fillers, survival at mid 0.174% (0.179% without the anchors).
- 500X fillers at 90c: 64 legs at 800x against 73 at 2,105x; survival 0.083% against 0.030%.
- Dabble: 16 × 0.86 → 8.95%; 9 × 0.86 + 7 × 0.72 → 2.58%; 16 × 0.65 → 0.10%.

**Fixes relative to the CLA-361 prototype:**

- Anchors get their own lane: chosen first, exempt from the efficiency floor, never trimmed.
- The `ANCHOR_SHARE` check is removed; it blocked the first anchor.
- R3 trims fillers only, using the ticket's own `f_t` after a quote rather than the planning floor.
- The twin mid is used only when the twin quote is at most 5c wide.
- The rung-family reuse cap is still a TODO, as it was in CLA-361; it needs the wave's rung labels.
- `need_posted` no longer returns `None` for 1000X.

---

## 7. Shadow output schema `cla404.leg_admission.v2`

One row per candidate considered, per ticket, per quote step. Fields carried over from CLA-361's `cla361.leg_admission.v1` keep their names.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla404.leg_admission.v2` |
| `ts_pt`, `wave`, `ticket_label`, `rung_T` | string / number | Receipt time (PT), wave, placer label, target |
| `rung_flags` | array | `LOW_FILL_ODDS` |
| `f_used`, `need_posted`, `step`, `step_target_posted` | number / string | Floor, planned posted, `1.25T` / `need` / `2.5T`, posted target for this step |
| `ticker`, `side`, `series`, `game`, `player`, `sport` | string | Identity (`sport` from the series prefix, never from an extract label) |
| `ask`, `bid`, `w`, `mid`, `twin_mid`, `twin_w`, `p_hat`, `p_src` | number / string | Quote and probability |
| `kappa_mid`, `credit_sg`, `kappa_eff` | number | Efficiency |
| `role` | string | `ANCHOR`, `FILLER`, `NONE` |
| `g1_state` | string | `ON` / `OFF` / `UNKNOWN` |
| `reuse_count`, `wave_size`, `game_legs_on_ticket`, `fallback_step` | number | Exposure and F4 step (0–2) |
| `verdicts` | array | V1–V8 codes, `FILLER_GE98`, `BELOW_85`, `FILLER_WIDTH`, `ADD_INEFFICIENT`, `GAME_CAP`, `REUSE_CAP`, `POOL_EXHAUSTED`, `RUNG_SHORT` |
| `admitted`, `rank` | bool / number | Shadow decision |
| `ticket_posted`, `ticket_survival_p_hat` | number | After this step |
| `quote_paid`, `quote_fair_ticks`, `quote_ticks`, `s3_trim_keys` | number / array | Filled by a live session only; null in research |
| `result` | 0 / 1 / null | Filled after grading, never before the holdout is released |

Dabble rows use `schema = cla404.dabble_slip.v2` with `slip_id`, `legs[16]` (`ticker_or_line`, `p_hat`, `p_src`), `D2_SHORT`, `survival_p_hat` and later `hits`.

---

## 8. Promotion criteria

These follow the standing orders: single-contract paper tests first, every look counted, one untouched holdout, forward t ≥ 3.0, and Blaine's yes.

| ID | Claim | Forward test | Promote if | Kill if |
|---|---|---|---|---|
| Q1 | No 98c+ filler (F1) | Tracked 98c+ legs, 14 new days | `kappa_real(85–95) − kappa_real(98+)` ≥ 0.3 with t ≥ 3 (jackknife by day) **and** hit − mid ≤ −1 pp | Hit − mid within ±0.5 pp on 500 legs |
| Q2 | `kappa_mid` ≥ 0.80 replaces the 95c band edge (F2) | Tracked 95–98c legs, 14 new days | Tight minus wide `kappa_real` ≥ 0.10 with t ≥ 3, and tight within 0.10 of 85–95c | Tight below 85–95c by ≥ 0.15 with t ≥ 2 |
| Q3 | 1.6·T sizing (S1/S2) | Every live quote's posted, paid and T, logged by a live session | Paid ≥ 0.95·T on ≥ 75% of tickets at 1.6–2.5·T over 30 tickets, and on ≤ 50% at 1.00–1.25·T | ≥ 50% paid at 1.00–1.25·T (then CLA-394 T1 is right) |
| Q4 | Anchor lane (A1–A3) | Anchors vs same-ticket fillers, 30 tickets | Anchor hit ≥ `p_hat` − 1 pp (n ≥ 60 anchors) | Anchor hit − `p_hat` ≤ −3 pp with t ≥ 2 |
| Q5 | Reuse cap rationale (E1) | Stratified reuse contrast, 14 new days | Difference ≤ −2 pp with t ≥ 3: then the cap can tighten | Above −0.5 pp: keep the cap as a pure concentration rule |
| Q6 | Dabble D2 as ranking (D2) | 30 new complete slips | Mean hits ≥ 13 on slips with `D2_SHORT` ≤ 4 | Admitted `p_hat` ≥ 0.80 legs hit under 0.75 |

Logging can start immediately in shadow for S1, S2, S5, AU1 and AU2. They are arithmetic or record-keeping and change no ticket. S2 and S3 need RFQs, which only a live session acting for Blaine may send. Research workers never do.

### 8.1 Multiple-testing ledger (this brief)

| Look | Variants | Result |
|---|---|---|
| Band `kappa_real` jackknife | 2 contrasts | 98c+ t 14; 95–98c t 1.7 |
| `kappa_mid` bins within band | 13 cells | Descriptive |
| Tight vs wide 95–98c (threshold 0.80 chosen in-sample) | 1 threshold, 2 folds | +0.21 (SE 0.22); same sign in both folds |
| Calibration and Brier by admission class | 5 classes, 2 halves | 98c+ only miscalibrated |
| Ticket-build replay | 5 policies × 2 targets | Descriptive; no fitting |
| Slate feasibility, cap 4 | 3 targets | 11 / 10 / 8 of 18 days |
| Reuse contrast | 5 cuts (raw, stratified, current classes, two halves) | −2.9 raw, −2.3 stratified, z ≤ 1.9 |
| Posted/T → paid | 5 bands × 4 rungs, 2 halves | 1.6–2.5·T reliable for 100–500X (ratio 1.6 chosen in-sample) |
| Sizing rule comparison | 2 rules × 3 rungs | 500X floor rule overbuilds |
| Walk-forward price model | 3 models | Floor ≈ linear; both ≫ posted |
| `*PROT` admissibility | 2 snapshots | 2 of 49 and 2 of 36 pass V8 + R6 |
| Dabble D2 | 2 cuts | Calibrated; infeasible as a floor |

That makes 12 looks and 41 variants, with 0 promotions. Running total with CLA-361: 25 looks.

---

## 9. Limitations

- **Thin sizing samples.** The sizing evidence (section 3.5) is 162 tickets from one maker regime. CLA-394's December 27 receipts show a 19-tick maker price on long `*PROT` tickets, which could shift the posted/T curve. I did not open those receipts (they belong to the sealed period). Q3 is the forward check.
- **Thresholds chosen in-sample.** Both the 0.80 `kappa_mid` threshold and the 1.6 ratio were chosen on the same data that support them. Each was stable across the December 14 split, but neither is a walk-forward fit. They are listed as in-sample in the ledger.
- **Tracked-panel coverage.** The panel has NBA and NHL props only. It has no player id (so V6 could not be enforced in the replay), no `*PROT` quotes and no NFL, NCAAF, MLB or game-line legs. Thresholds for the other sports are carried over.
- **Anchor sample.** The anchor check covers one slate (December 26) with 24 players. The anchor lane's hit-rate case rests on earlier briefs (CLA-361: 5 unique `*PROT` legs at 96c+ went 5 of 5; CLA-394: 96c+ YES went 45 of 48 in November). It is not established; Q4 tests it.
- **Dabble boards.** The Dabble high-probability counts come from slips the builder made, not from the full board, so the board may have offered more ≥ 0.80 legs than were used. `data/dabble_board` ends November 14, so this could not be checked.
- **Wins.** Two wins in 162 tickets. No rule here is validated on realized ticket wins.

---

## 10. Files

- Report: `research/claude_architect/reports/cla-404_leg_selection_rules_follow_through_on_report_cla_361_leg_sel.md`
- Programs and golden values: `research/claude_architect/reports/CLA-404_scripts/README.md`
- Inputs (read only): `CLA-103_scripts/panel_trk.jsonl`, `CLA-361_scripts/tickets.jsonl`, `CLA-303_scripts/pool_dec26_last_pregame.jsonl`, `data/prewarm_pool/pool_20261226T1919.json`, `CLA-088_scripts/legs_all.jsonl`
- Related: CLA-361 (reference), CLA-394 (tick grid, T1–T3, G1), CLA-393, CLA-348, CLA-305, CLA-303, CLA-302, CLA-266, GB-145 (`research/discovery/all_sport_booster_universe.md`)
