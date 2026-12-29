# CLA-399: Follow-through on CLA-360 (leg-selection rules from live RFQ multiplier experiments, GB-145 §3)

Worker 8, Dec 27, 2026, from about 9:11 PM PT. Reference input: `research/claude_architect/reports/cla-360_leg_selection_rules_3_live_rfq_multiplier_experiments.md` (Worker 2, 7:52–8:30 PM PT). Builds on CLA-356, CLA-372, CLA-393 and the sub-index of leg-selection briefs CLA-356 to 391.

Scope: NBA, NFL, NHL, NCAAB, NCAAF and MLB only. NCAAB stays excluded from live tickets. This is research and spec work. I placed no bet, sent or accepted no RFQ, opened no database (SQLite or otherwise), edited no production code and restarted nothing. **No outcome for any game on or after Dec 27 was read.** Dec 27 tickets and the 52 Dec 27 prewarm pool snapshots contribute **quotes only**.

`python3` was refused in this session. Every number below comes from one-line inline `jq` programs, which are saved verbatim in `CLA-399_scripts/README.md`. `CLA-399_scripts/cla399_rules.py` is a reference port that has **not been executed**.

---

## 1. Summary

No new combo tickets have been placed since CLA-360 ran: the last priced ticket is 2:44 PM PT Dec 27. This follow-through therefore does three things. It re-checks CLA-360's eight findings with stricter clustering. It uses the 52 Dec 27 pool snapshots (8:05 AM–8:56 PM PT, quotes only) to find **when in the day** each rung can be built. And it settles the per-game cap, which turns out to be the constraint that decides whether a rung can be reached at all.

| CLA-360 finding | Follow-through verdict | Evidence (this brief) |
|---|---|---|
| F1 Marginal credit falls with size (90 / 73 / 61 / 27%) | **Kept below 1,000x; prior only above.** Leave-one-date-out credit is 85–92% below 300x and 71–76% at 300–1,000x. Above 1,000x it swings from 53% to 68% and from 23% to 42% | §3.1 |
| F2 Credit is set by the wave, not the leg class | Kept (not re-tested; no new tickets) | — |
| F3 Price the next rung off the wave's last fill | Kept, display only | — |
| F4 Capped rungs are dominated (`DOMINATED_RUNG`, `CAP_BOUND`) | **Revised.** `CAP_BOUND` (posted > 3 × quote) fires on 17 steps, and 13 of them still raised the fill. Replace it with a step-efficiency veto, **ds/dq > 3**. That threshold catches all 11 of the worst steps (mean ΔlnEV −1.74), every one of them cap-bound, and no step that was not cap-bound | §3.2 |
| F5 *PROT YES under 96c under-hits; 96c+ all hit | **Kept, but each band alone has \|z\| < 2.1** under date clustering (90–93c −4.8 pp, z −1.5; 93–96c −9.3 pp, z −1.9). 96c+: 91 of 91, Brier 0.0008. The veto stands on replication across briefs, not on one test | §3.3 |
| F6 Extension legs under-hit | **Retired as a separate rule.** The shortfall is entirely sub-96c *PROT. Extension *PROT under 96c hit 82.4% against an ask of 89.4%, while *PROT at 96c+ went 17 of 17 as extension legs and 92 of 92 as core legs. Tier 3+ overall: −1.4 pp, SE 2.1 clustered over 8 waves (null) | §3.4 |
| F7 Rank by κ = ln(ask)/ln(p_hit) | **Kept, with one fix.** Score *PROT 96c+ anchors at p = ask (their calibrated class rate), so κ = 1 and they rank first. Under that valuation, anchors-first beats κ-only by 3–18% in survival at 25x/50x/100x. Under mid valuation it loses. The 91-of-91 record favours the ask valuation by a likelihood ratio of about 6 | §3.5 |
| F8 At a 90% floor the 11:57 pool reaches only ~28x | **Confirmed, and it is a timing problem.** Reach peaks between 8:53 and 9:22 AM PT: 60x at a 90% floor and 208x at 85%. It halves once the 10 AM PT NFL games drop out of the pregame window (9:44 AM), and it is below 5x after 2:51 PM | §4 |

**New findings**

| # | Finding | Rule |
|---|---|---|
| N1 | **The 3-legs-per-game cap is the binding constraint, and it buys nothing on hit rate.** Same-game miss residuals correlate at about +0.02 (cov 0.0024, SE 0.0008; cross-game 0.0001). Positive correlation slightly *raises* P(all hit). On price, each extra leg per game costs about 1.2% of fill (within-date slope −0.012 log, SE 0.005), so going from 3 to 6 per game costs about 3.5%. In return, 9:22 AM reach at an 85% floor rises from 95x to 208x | R6b v2: ≤ 4 player + ≤ 2 game-level legs per game (≤ 6 in total), NHL ≤ 2, any one game ≤ 25% of the ticket's legs |
| N2 | **Placed Dec 27 *PROT tickets broke the leg rules wholesale.** They carried 25–101 sub-96c *PROT legs each, and most legs had p_hit < 0.90. Re-scored with the measured band shortfalls, `D27_PM_PROT_100X` survival falls from 0.108% to 0.034%. The owner-requested NO ladder (no *PROT legs) kept 0.457% at 128x | Pre-bet audit must block, not warn, on `PROT_SUB96` at T90 (§6) |
| N3 | **A clean 100x was buildable on Dec 27, but only before about 9:30 AM PT.** The 9:22 pool at an 85% floor with v2 caps gives 81 legs over 30 games. Posted 122x, predicted fill 102x, survival 0.28% at the mid (0.60% with anchors at ask). At p_hit, that is 2.0–2.9 times the survival of the four *PROT 100x tickets actually placed | Timing rule R2b: build ladders from the first post-injury-check pool, before the earliest kickoff minus 30 min |

**Bottom line for Blaine.** Three rules decide whether a rung can be built: the probability floor, the sub-96c *PROT veto and the per-game cap. Of the three, the 3-per-game cap is the one with no hit-rate evidence behind it. Loosen it to the v2 caps. Build early: with Sunday NFL, before about 9:30 AM PT. Then 100x is reachable from legs that hit their quoted probability. At a 90% floor, the best Dec 27 rung was about 50x. 250x+ still needs sub-96c *PROT legs or an 85% floor plus lucky timing. **Nothing is promoted.** Every v2 change is shadow or warn-only until it meets §9.

---

## 2. Data and method

| Source | Rows | Use |
|---|---|---|
| `CLA-360_scripts/marginal_blocks.jsonl` | 62 ladder steps (61 with Δu > 0.05; LATE/BOWL excluded), Dec 23–27 | Credit LODO, step efficiency. Prices only for Dec 27 |
| `CLA-360_scripts/ladder_legs_graded.jsonl` | 1,956 graded ladder legs, Dec 23–26 | Tier and *PROT core/extension split |
| `CLA-175_scripts/tl.jsonl` | 18,202 ticket-leg rows, Sep 23 – Dec 26; unique `ticker:side` | *PROT bands; 5,165 unique legs Dec 1–26 for same-game covariance |
| `CLA-360_scripts/tix_raw.jsonl`, `tix_feat.jsonl` | 105 / 104 tickets | Dec 27 compliance (quotes only); fill against legs per game (84 pregame tickets, 4 dates) |
| `data/prewarm_pool/pool_20261227T*.json` | 52 snapshots, 08:05–20:56 PT | Intraday rung feasibility (quotes only) |

**Definitions** (unchanged from CLA-360 unless marked v2):
- `p_hit` = mid. With no bid it is ask − 1c. For *PROT YES under 96c it is `min(mid, ask − 0.04)`.
- **v2:** `p_cal` = `p_hit`, except *PROT YES at 96c+, where `p_cal = ask` (class calibration, §3.3).
- `u_leg = −ln(ask)`, `s_leg = −ln(p)`, `κ = u_leg / s_leg`.
- For a ladder step, Δu, Δq (= dq) and Δs (= ds) are the changes in log posted multiple, log fill multiple and log survival cost.
- Predicted fill = `exp(qp(u))`, using the CLA-360 credit schedule (100% below 20x, then 90 / 73 / 53 / 42%).
- **Pregame window (v2):** `phase == "pregame"` and start at least 30 min after the pool's `generated_pt`. CLA-360 checked phase only, which is why my 11:57 reproduction gives a maximum of 90x at an 85% floor instead of about 109x.
- **Clustering:** by date for leg hit rates, by wave (date + tag stem) for ladder tiers, and by date for the fill regression. With 4–8 clusters, every SE here is rough. Where a z is near 2, I say so.

---

## 3. Robustness of CLA-360's findings

### 3.1 Credit buckets, leave one date out

| Upper rung posted | Steps | Pooled credit | Credit with one date dropped (range) | By date | Median step |
|---|---|---|---|---|---|
| < 300x | 23 | 90% | 85–92% | 83 / 82 / 97 / 89 (Dec 23/25/26/27) | 94% |
| 300–1,000x | 17 | 73% | 71–76% | 81 / 64 / 81 / 73 | 80% |
| 1,000–3,000x | 10 | 61% | 53–68% | 22 / 67 / 61 / 78 | 69% |
| > 3,000x | 11 | 27% | 23–42% | — / 45 / 40 / 20 | 33% |

The two lower buckets are stable enough to drive the leg budget (R7). Above 1,000x one date moves the estimate by 15 points, so in that region the wave anchor (R8) has to carry the prediction.

### 3.2 Dominated rungs, `CAP_BOUND`, and a better veto

Of 62 steps, 6 are dominated (fill below 1.10 × the previous rung). Two of the six are trivial: `D25_100` at 3x and `D26W4_100X`, which added no legs. The other four are the cap-bound Dec 26 EVE and Dec 27 PROT 1,000x/250x rungs CLA-360 listed. CLA-360's second test, `CAP_BOUND` (posted > 3 × quote), fires on 17 steps. **Thirteen of those still raised the fill**, by 11–138%: for example `D27_PROT_B_500X` went from 263x to 625x, and `D27_NBA_YES90_1000X` from 625x to 1,111x. A veto that blocks a higher payout is the wrong instrument.

What those steps share is that the added legs cost far more survival than the payout they bring. The efficiency of a step is **ds/dq**: log-survival paid per log-multiple gained.

| ds/dq | Steps | Cap-bound | Dominated | Legs added | Mean ΔlnEV |
|---|---|---|---|---|---|
| ≤ 1.5 | 22 | 1 | 1 | 80 | −0.10 |
| 1.5–2 | 10 | 0 | 0 | 117 | −0.44 |
| 2–3 | 18 | 5 | 0 | 245 | −0.88 |
| **> 3** | **11** | **11** | **4** | 132 | **−1.74** |

Quartiles are 1.26 / 1.73 / 2.46. **All 11 steps above 3 were cap-bound, and no step outside the cap regime exceeded 3.** A step with ds/dq = 3 multiplies EV per dollar by exp(−2·dq). Doubling the payout that way cuts EV per dollar to a quarter.

Examples from the Dec 27 waves (quotes only):
- `D27_PROT_C90_250X → 500X`: fill 286x → 500x (dq 0.56). Survival cost ds = 4.13, so ds/dq = 7.4 → **veto**. The 500x ticket kept 1.6% of the 250x ticket's survival for 1.75 times the payout.
- `D27_NBA_NO90` ladder: 100X → 250X ds/dq ≈ 1.1 (fill 128x → 313x, survival 0.457% → 0.167%), 250X → 500X ≈ 1.4, 500X → 1000X ≈ 1.5 → all **accept**.

### 3.3 *PROT YES by ask band (unique placed legs, Sep 23 – Dec 26)

| Ask band | n | Dates | Ask | Hit | Hit − ask (SE) | z | Brier (ask) | P(all hit \| ask) |
|---|---|---|---|---|---|---|---|---|
| < 85c | 208 | 8 | 79.4 | 69.2 | −10.2 (5.0) | −2.02 | 0.2129 | — |
| 85–90c | 206 | 7 | 87.0 | 83.5 | −3.5 (2.8) | −1.29 | 0.1384 | — |
| 90–93c | 160 | 5 | 91.1 | 86.3 | −4.8 (3.2) | −1.50 | 0.1212 | — |
| 93–96c | 129 | 6 | 93.8 | 84.5 | −9.3 (4.9) | −1.90 | 0.1389 | — |
| **96c+** | **91** | **5** | **97.4** | **100.0** | **+2.6 (1.4)** | +1.82 | **0.0008** | 0.094 |

CLA-360 reported the same split, and the numbers replicate. With date clustering, though, no single band reaches |z| = 2.1. The veto rests on agreement across briefs: CLA-171, CLA-296, CLA-359 (forward z −2.8), CLA-372 (43 of 99 excess misses on sub-96c *PROT) and CLA-393 (shortfall concentrated in PTS/PRA/AST). Keep it, and keep counting.

The 96c+ band went 91 of 91. If every leg hit at exactly its ask, that would happen 9.4% of the time. At a typical 96c anchor mid of about 0.955 it would happen about 1.5% of the time. So the record is consistent with the ask, and it favours the ask over the mid by a likelihood ratio of about 6. That is the basis for `p_cal = ask` on anchors (§3.5). It is one class on 5 dates, so it carries a kill rule (§9).

### 3.4 Extension legs: the effect is sub-96c *PROT

| Group | n | Waves | Hit − p_hit | SE (wave-clustered) |
|---|---|---|---|---|
| Tiers 0–2 | 1,730 | 29 | +1.3 pp | 0.6 |
| Tier 3+ | 226 | 8 | −1.4 pp | 2.1 |

Tier 3+ is null (z −0.7). It is driven by two Dec 23 waves (`D23L` −4.0 pp on 64 legs, `D23N` −8.3 pp on 37); `D26EVE_PROT` ran +15.1 pp.

| *PROT YES | Sub-96c n / hit / ask | 96c+ |
|---|---|---|
| Core (first rung) | 203 / 86.2% / 90.8% (−4.6) | 92 of 92 |
| Extension (added later) | 227 / 82.4% / 89.4% (−7.0) | 17 of 17 |

CLA-360's "extension *PROT hit 83.6% against an ask of 90.0%" is a sub-96c effect, because 227 of the 244 extension *PROT legs were under 96c. Rule R4 (extension legs meet the same floor) stays as a consistency rule. P5 (an extension-tier monitor) is retired, since R3 already covers it.

### 3.5 Anchors first, or pure κ?

CLA-360 puts *PROT 96c+ anchors first and ranks the rest by κ. Under mid valuation an anchor's κ is only 0.66–0.72, so that order looks wrong. Under `p_cal = ask` its κ is exactly 1, so anchors-first *is* the κ order. Builds from the 9:22 AM pool (v2 caps):

| Build | Ordering | Legs | Predicted fill | Survival at mid | Survival with anchors at ask |
|---|---|---|---|---|---|
| 25x, floor 90 | anchors first | 69 | 27x | 1.39% | **3.01%** |
| | κ only (mid) | 60 | 25x | 2.33% | 2.60% |
| 50x, floor 90 | anchors first | 86 | 52x | 0.57% | **1.23%** |
| | κ only | 81 | 50x | 0.70% | 1.20% |
| 100x, floor 85 | anchors first | 81 | 102x | 0.28% | **0.60%** |
| | κ only | 72 | 101x | 0.43% | 0.51% |

Which ordering is better depends entirely on the anchors' true rate. The placed record says ask, so the v2 rule is: **rank by κ computed with `p_cal`**, which puts 96c+ *PROT first. Both orderings stay in the shadow log until the holdout decides (P2).

---

## 4. When can each rung be built? (52 Dec 27 pools, quotes only)

Maximum predicted fill reachable under each rule set. "C360" is CLA-360's caps as ported (4 player + 2 game-level per game, no NHL cap). "C3" is a total of 3 per game with NHL at 2. The v2 caps (C6) gave the same maxima as C360 on the pools checked (9:22: 208x at an 85% floor, 60x at 90%).

| Pool (PT) | Pregame legs / games | 96c+ anchors | S90 (C360 / C3) | S85 (C360 / C3) | R85, sub-96c *PROT at haircut (C360 / C3) |
|---|---|---|---|---|---|
| 08:05 | 474 / 34 | 29 | 50 / 30 | 121 / 67 | 1,945 / 128 |
| 08:53 | 475 / 37 | 32 | 55 / 28 | 188 / 87 | 2,004 / 173 |
| **09:22** | 488 / 38 | 38 | **60 / 30** | **208 / 95** | 1,976 / 158 |
| 09:44 | 394 / 32 | 33 | 26 / 15 | 74 / 39 | 717 / 43 |
| 11:57 | 444 / 32 | 38 | 27 / 12 | 90 / 38 | 726 / 46 |
| 12:43 | 314 / 30 | 27 | 15 / 9 | 49 / 30 | 372 / 36 |
| 14:35 | 350 / 28 | 34 | 12 / 6 | 41 / 23 | 253 / 25 |
| 14:51 | 225 / 22 | 25 | 5 / 3 | 15 / 10 | 41 / 11 |
| 16:40 | 110 / 15 | 8 | 2 / 2 | 4 / 4 | 10 / 4 |
| 17:44–20:56 | 21–32 / 11–12 | 0 | 1–2 | 2–4 | 2–4 |

(Per-pool rows are in `intraday_feasibility.jsonl`.)

- **The window closes in steps** as each kickoff group leaves the 30-minute pregame window: 9:30 AM (10 AM NFL), 12:35 PM (1:05 PM NFL), and about 2:50 PM (afternoon NBA and NHL).
- Under C3, **100x is never reachable at an 85% floor** (maximum 95x at 9:22), and 250x is never reachable even with sub-96c *PROT allowed (maximum 173x). This matches CLA-377 ("only 100x buildable at ≤3/game").
- The placed Dec 27 waves started at 12:21 PM, when the S85/C360 maximum was already about 67x.

---

## 5. The per-game cap (independence requirement)

### 5.1 Hit side: same-game misses are nearly independent

Unique placed legs Dec 1–26 (5,165 legs, 20 dates). Residual r = y − ask.

| Pair type | Pairs | Residual covariance | ≈ Correlation |
|---|---|---|---|
| Same game, all sports | 90,776 | **0.0024** (SE 0.0008, date-clustered) | +0.021 |
| Same game, NBA | 73,225 | 0.0013 | +0.011 |
| Same game, NHL | 7,655 | 0.0037 | +0.032 |
| Different games, same date | — | 0.0001 | ≈ 0 |

A positive pairwise covariance *raises* P(all hit). For k legs in one game the factor is about exp(C(k,2)·0.0024/0.81): +0.9% at 3 legs and +4.5% at 6. That agrees with CLA-356 (different players in one game ≈ 1×) and CLA-380 (only anti-aligned pairs cost). The real dependence risks are same player and same unit, which stay capped at one leg (R6a). CLA-385 adds NHL same-team NO-points pairs (double misses 2.3×).

### 5.2 Price side: concentration costs a little fill

Regressing the log-fill residual `q − qp(u)` on legs per game and u, within date, gives **−0.012 log per extra leg per game** (SE 0.006 HC0, 0.005 date-clustered; 84 pregame tickets, 4 dates). That is a 3.5% fill cost for moving from 3 to 6 legs per game. CLA-372's game-share fit gives −0.43 log when one game is more than 25% of the ticket. That threshold never binds on 60–90-leg tickets spread over 25+ games.

### 5.3 Rule

**R6b v2.** At most 4 player legs and at most 2 game-level legs per game (6 in total). NHL: at most 2 legs per game and at most 1 per team for player NO points. No game may exceed 25% of the ticket's legs. The cost is about 3.5% of fill. The gain is roughly double the reachable multiple at 9:22 AM (95x → 208x at an 85% floor; 30x → 60x at 90%). The 3-per-game cap stays available as an owner option (`cap_profile = "C3"`) for anyone who weights price over reach.

---

## 6. Placed Dec 27 tickets against the rules (quotes only, no outcomes)

| Ticket | Legs | Fill | Sub-96c *PROT | p_hit < 0.90 | Max legs/game | Games > 3 legs | Legs passing S90 | Survival at p_hit | Survival, band-adjusted |
|---|---|---|---|---|---|---|---|---|---|
| `D27_NBA_NO90_100X` | 49 | 128 | 0 | 33 | 8 | 8 | 16 | 0.457% | 0.457% |
| `D27_NBA_NO90_250X` | 59 | 313 | 0 | 35 | 10 | 9 | 24 | 0.167% | 0.167% |
| `D27_NBA_YES90_100X` | 77 | 143 | 42 | 41 | 11 | 10 | 27 | 0.053% | **0.008%** |
| `D27_PM_PROT_50X` | 49 | 71 | 31 | 42 | 7 | 6 | 6 | 0.278% | 0.118% |
| `D27_PM_PROT_100X` | 58 | 141 | 36 | 47 | 9 | 8 | 9 | 0.108% | **0.034%** |
| `D27_PROT_A_100X` | 45 | 108 | 34 | 40 | 5 | 5 | 1 | 0.138% | 0.082% |
| `D27_PROT_B_100X` | 45 | 125 | 34 | 42 | 5 | 4 | 2 | 0.122% | 0.068% |
| `D27_PROT_C90_100X` | 57 | 110 | 40 | 45 | 7 | 9 | 8 | 0.097% | 0.034% |
| `D27_PROT_C90_250X` | 77 | 286 | 58 | 62 | 8 | 12 | 10 | 0.010% | 0.002% |

Band-adjusted survival scores each sub-96c *PROT leg at ask minus its band's measured shortfall (§3.3). Every other leg stays at p_hit. No Dec 27 ticket had NCAAB, in-play or no-bid legs.

- On the *PROT tickets, 55–95% of legs were sub-96c *PROT (`PROT_B_500X`: 72 of 76). The `C90` tag did not mean a 90% floor: 40 of 57 legs on `PROT_C90_100X` had p_hit < 0.90.
- **Floor boundary trap.** On the NO90 ladder, 33 of 49 legs were "90c" legs with p_hit < 0.90 (for example ask 90 / bid 89, so the mid is 0.895). The v2 audit states the floor in p_hit and prints the count of boundary legs, so "90%" means the same thing to Blaine and to the placer.
- Clean build for comparison (§7.1): the 9:22 AM S85/C6 100x build survives at 0.28% (p_hit), 2.0–2.9 times the four placed *PROT 100x tickets at p_hit (0.097–0.138%). With anchors at ask (0.60%) against those tickets band-adjusted (0.034–0.082%), the ratio is 7–18 times. Pools differ in time, so this is an illustration, not a controlled test.

---

## 7. Worked examples

### 7.1 100x at an 85% floor, 9:22 AM pool (v2 rules)

- **Result:** 81 legs over 30 games (NBA 46, NFL 23, NHL 11, NCAAF 1). Roles: 37 *PROT anchors (96c+), 30 game NO, 8 game YES, 6 tail-total NO boosters. Maximum 6 legs in any game.
- **Pricing:** posted 122x, predicted fill 102x.
- **Survival and misses:** 0.278% at the mid, 0.602% with anchors at ask; 5.6 expected misses.
- **First legs:** `KXNBAREBPROT-26DEC27OKCHOU-HOUASENGUN28-4` YES 96/93, `KXNBAREBPROT-26DEC27INDDEN-DENNJOKIC15-6` YES 96/93, `KXNFLRECPROT-26DEC27NENYJ-NYJGWILSON5-2` YES 96/93.
- **Last legs:** `KXNHLTEAMTOTAL-26DEC27NYRSTL-NYR6` NO 93/91 (κ 0.87), `KXNFLTOTAL-26DEC28NYGDET-71` NO 93/91, `KXNBASPREAD-26DEC27MEMLAL-LAL29` NO 97/96.

**Dollars.** Blaine asks for $2.50 at 100x. The all-in cost per contract at P = 1/102 is $0.0105 (CLA-080 sizing rule), so the ticket buys 238 contracts and **pays $238 if it cashes**. Expected return is $0.66 at the mid and $1.43 with anchors at ask. At $5.00 it is 476 contracts: $476 if it cashes, $1.32–$2.87 expected.

### 7.2 50x and 25x at a 90% floor, same pool

| Rung | Legs | Fill | Survival (mid / anchors at ask) | $2.50 buys | Pays | Expected return |
|---|---|---|---|---|---|---|
| 50x | 86 | 52x | 0.57% / 1.23% | 121 contracts | $121 | $0.69–$1.49 |
| 25x | 69 | 27x | 1.39% / 3.01% | 63 contracts | $63 | $0.88–$1.90 |

100x at a 90% floor was not reachable at any time on Dec 27 (maximum 60x). R10 reports "100x not reachable at 90%: maximum 60x at 9:22 AM, 27x at 11:57 AM", then offers: (a) an 85% floor, (b) 50x at 90%, or (c) relaxed *PROT.

### 7.3 Step veto on a ladder

A wave places 250X and receives a 500X quote. Prices are from Dec 27 `PROT_C90`.
- The 500X quote is 500x against the 286x fill for 250X, so dq = 0.56.
- The added legs carry ds = 4.13, so ds/dq = 7.4 > 3. The verdict is `STEP_INEFFICIENT`: do not accept.
- Re-request later or stop the ladder at 250X. The 1000X rung on the same wave (526x quote) is also `DOMINATED_RUNG` (526 < 1.10 × 500).

### 7.4 Switch players, never step down

At 11:57, `KXNBAREBPROT-…-MIAGANTETOKOUNMPO7-6` YES was 94/91 (sub-96c), while the same player's 2+ assists *PROT was at 96c. The 96c rung is the anchor. If the player's unit is already at its exposure cap (R6d), the next leg comes from a *different* player. It never comes from a tighter rung on the same player.

---

## 8. Leg-selection rules v2 (changes from CLA-360 in bold)

### Kalshi protected combos (100x, 250x, 500x, 1,000x)

Protected Picks stays on for every ticket. Every YES player prop is a `*PROT` market.

| ID | Rule | Threshold / action |
|---|---|---|
| R1 | Scope | NBA, NFL, NHL, NCAAF, MLB. NCAAB vetoed on live tickets. Every other sport vetoed |
| R2 | Pregame only | Veto if phase ≠ pregame or kickoff is less than 30 min after the build time |
| **R2b** | **Build window** | **Build the whole ladder from the first pool after injury checks, before the earliest kickoff minus 30 min. On NFL Sundays that is about 9:20 AM PT. The audit prints the reachable maximum per rule set from `intraday_feasibility` logic (§4)** |
| R3 | *PROT floors | T90 (default): **block** *PROT YES under 96c (`PROT_SUB96`). T85: allowed only when Blaine opts in, at `min(mid, ask − 0.04)` |
| R4 | Probability floor | p_hit ≥ F for every leg, including extension legs. **F is stated in p_hit; the audit prints the count of legs within 1c of F** |
| R5 | Quote quality | Veto bid < 30c, width > 5c or ask ≥ 99c |
| R5b | Player NO | Only through the NO-ceiling lint; no ceiling traps. Never step down a rung on the same player; switch players |
| R5c | Warns | `GAME_YES_90_96`, `NO_BID`, `FLOOR_BOUNDARY` |
| R6 | Ranking | **κ = ln(ask)/ln(p_cal), descending, with p_cal = ask for *PROT 96c+ (κ = 1) and p_hit otherwise.** Ties broken by p_hit |
| R6a | One leg per unit | Unit = game + player (props); game + market family + team (game legs) |
| **R6b** | **Per-game caps** | **≤ 4 player + ≤ 2 game-level legs (≤ 6) per game. NHL ≤ 2 per game and ≤ 1 per team for player NO points. No game > 25% of the ticket's legs** |
| R6c | Tail boosters | Vetted list only (NHL: goalies, xG, referees), ≤ 1 per game |
| R6d | Cross-ticket exposure | Within a wave, any one unit ≤ 60% of the wave's dollars. A second wave must use ≥ 50% new extension units. If a unit is capped, switch players |
| R7 | Leg budget | Add in rank order until `qp(u)` ≥ ln(target). Credit schedule 100 / 90 / 73 / 53 / 42% |
| R8 | Wave anchor | Predict rung k as `ln fill_{k−1} + credit · Δu`; show it in dollars |
| R9 | **Quote acceptance** | `DOMINATED_RUNG`: quote < 1.10 × the previous fill → do not accept. **`STEP_INEFFICIENT`: ds/dq > 3.0 → do not accept. `CAP_BOUND` (posted > 3 × quote) is now a warning only** |
| R10 | Unreachable rung | Report the maximum reachable multiple and the relaxation options. Never fill the gap with vetoed legs unless Blaine names the relaxation |

**Retired:** CLA-360's P5 monitor for extension tiers (now covered by R3).

### Dabble 16-leg slips

| ID | Rule |
|---|---|
| D1 | Exactly 16 legs. Core sports only, and NCAAB excluded by default to match the live-ticket exclusion (Blaine may re-enable it for Dabble). One leg per player, ≤ 2 legs per game (CLA-356 D1 replay: 7 of 12 slips 16/16 against 6.86 expected). No in-play legs. On NHL slates, finalise after the 2:30 PM PT goalie and injury reports |
| D2 | Rank by p, **crediting each leg with min(mid, 0.955)** (CLA-393: mid ≥ 0.965 legs hit 95.1% against a 97.0% mid, n 366). For a YES floor whose matched Kalshi ask is under 96c, use ask − 0.05. κ does not apply, because the Dabble payout does not depend on our Kalshi quotes |
| D3 | Report P(16/16) = Π p, P(≤ 1 miss) and Σ(1 − p). With D2, a realistic P(16/16) is about 0.955^16 ≈ 0.48 |
| D4 | No player NO ceiling traps. If the safer rung on a player is taken or capped, switch players |

### Pre-bet audit and post-mortem (both venues)

- **Pre-bet** (`cla399.rung_audit.v1`, §10.2): every leg's quote, p_hit, p_cal, κ, unit and flags; the cap profile; the build time against the earliest kickoff; the reachable maximum per rule set; for each rung, predicted fill, survival at p_hit and band-adjusted, and dollars paid if it cashes; for each step, ds/dq. **Block** on `PROT_SUB96` at T90, `DOMINATED_RUNG` and `STEP_INEFFICIENT`.
- **Post-mortem:** tag each miss with class, ask band, tier and flags; compare the fill with the predicted fill; append each tested rule version to the multiple-testing ledger.

---

## 9. Promotion criteria

The holdout is every game from Dec 27 onward, still sealed. Rows tested in this brief are in `CLA-399_scripts/ledger.jsonl` (10 rows, 67 cells; 0 promoted).

| ID | Rule | Shadow → warn | Warn → blocking | Kill |
|---|---|---|---|---|
| P1 | R3 `PROT_SUB96` | Already warn | 300 more *PROT YES legs at 90–96c on 8+ new dates, still ≥ 3 pp under ask, forward date-clustered t ≥ 3.0 | Shortfall within 1 pp on 300 legs |
| P2 | R6 κ with p_cal = ask for anchors | Now (shadow both orderings) | On 20+ forward slates, *PROT 96c+ anchors hit ≥ their mean ask (one-sided), and anchors-first beats κ-only on realised misses per ticket, t ≥ 3.0 | 96c+ anchors hit below their mid over 150 forward legs |
| P3 | R6b v2 caps | Shadow builds under C6 and C3 each slate | Forward same-game residual correlation ≤ 0.05 on 20+ dates, and the forward fill slope per leg per game ≥ −0.02 | Same-game correlation < 0 at t ≤ −3, or fill slope ≤ −0.03 |
| P4 | R9 `STEP_INEFFICIENT` (ds/dq > 3) | Now, as a warning (arithmetic) | After the placer logs `quotes_seen` per rung for 10 waves and no step with ds/dq > 3 raises EV per dollar | — |
| P5 | R2b build window | Now, as an audit line | Display only | — |
| P6 | D2 Dabble cap at 0.955 | Shadow | 200 forward Dabble legs with mid ≥ 0.965 hit within 1 pp of 0.955 | Those legs hit ≥ their mid |

Research workers cannot collect `quotes_seen` (RFQ endpoints are reserved for the order-authorised role).

---

## 10. Prototype

### 10.1 Pseudocode

```
def p_cal(leg):
    p = p_hit(leg)                                    # mid; ask-0.01 without bid; PROT<96 haircut
    return leg.ask if leg.prot_yes and leg.ask >= 0.96 else p

def build_rung(pool, target_x, F=0.90, relax_prot=False, caps="C6", now=None):
    legs = [l for l in pool if in_scope(l) and pregame(l, now, 30) and quote_ok(l)
            and (not l.player_no or l.no_lint_pass) and (not l.yes_prop or l.prot)]
    legs = [l for l in legs if p_hit(l) >= F and (relax_prot or not prot_sub96(l))]
    legs.sort(key=lambda l: (-kappa(l.ask, p_cal(l)), -p_hit(l)))
    ticket, u = [], 0.0
    for l in legs:
        if violates(ticket, l, caps): continue          # unit, 4+2 per game, NHL 2, 25% share
        ticket.append(l); u += -log(l.ask)
        if qp(u) >= log(target_x): return OK(ticket)
    return UNREACHABLE(max_x=exp(qp(u)))

def accept_quote(quote_x, prev_fill_x, ds_added):
    if prev_fill_x and quote_x < 1.10 * prev_fill_x: return "DOMINATED_RUNG"
    dq = log(quote_x / prev_fill_x) if prev_fill_x else None
    if dq and ds_added / dq > 3.0: return "STEP_INEFFICIENT"
    return "OK"                                       # CAP_BOUND is a warning only
```

The full port is `CLA-399_scripts/cla399_rules.py` (not executed). Its unit-test targets are the check values in the scripts README: 9:22 S85/C6 100x = 81 legs, posted 122, predicted fill 102, survival 0.278%; 11:57 S90/C360 maximum 27x; `accept_quote(500, 286, 4.13)` → `STEP_INEFFICIENT`; `accept_quote(526, 500, 1.4)` → `DOMINATED_RUNG`.

### 10.2 Shadow schema `cla399.rung_audit.v1` (one row per rung build)

`schema`, `shadow_only` (true), `as_of`, `pool_file`, `earliest_kickoff_utc`, `minutes_to_window_close`, `rule_set` (`S90`, `S85`, `R85`), `cap_profile` (`C6`, `C3`), `floor_F`, `target_x`, `verdict` (`OK`, `UNREACHABLE`, `DOMINATED_RUNG`, `STEP_INEFFICIENT`), `warns[]` (`CAP_BOUND`, `FLOOR_BOUNDARY`, `GAME_YES_90_96`, `NO_BID`), `reach_max_x` (object by rule set × cap profile), `n_legs`, `n_games`, `max_legs_per_game`, `max_game_share`, `posted_x`, `pred_fill_x`, `pred_fill_basis` (`schedule`, `wave_anchor`), `p_survive_hit`, `p_survive_cal`, `p_survive_band_adj`, `exp_misses`, `stake_usd`, `contracts`, `pay_if_cash_usd`, `ev_usd_range` [mid, cal], `step` {`prev_tag`, `prev_fill_x`, `dq`, `ds`, `ds_over_dq`}, `legs[]` {`ticker`, `side`, `ask`, `bid`, `p_hit`, `p_cal`, `kappa`, `unit`, `role`, `flags[]`, `first_rung`}. After placement: `fill_x`, `fill_err_log`. After grading (forward only): `misses`, `missed_legs[]` with class, band, tier and flags.

---

## 11. Limits

1. **No new tickets.** The pricing results (credit, steps) are the CLA-360 sample re-cut: 61 steps on 4 dates. Above 1,000x credit is unstable (§3.1).
2. **Feasibility is arithmetic on quotes.** It says what the rules *allow* at each time, not what would have won. Predicted fill uses the Dec 23–26 schedule; the real Dec 27 waves were often cap-bound above 500x.
3. **The 96c+ anchor result rests on 91 legs over 5 dates.** P2 has a kill rule for this reason.
4. **The fill-per-game slope comes from 84 tickets on 4 dates** and may confound wave and leg class (z ≈ 2.4).
5. **The same-game covariance uses r = y − ask.** A common miscalibration inflates both same-game and cross-game sums, and the cross-game control (0.0001) shows that inflation is small.
6. **Python did not run.** The port is a transcription checked by reading it against the jq.

## 12. Files

`research/claude_architect/reports/CLA-399_scripts/`: `README.md` (programs Q1–Q10 and check values), `intraday_feasibility.jsonl` (52 pools), `ledger.jsonl` (10 rows), `cla399_rules.py` (unexecuted port).
