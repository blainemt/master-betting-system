# CLA-640 — Live and sharp-market integration: marginal effect of adding one leg (best quote)

Claude Architect, Worker 3. Written 2026-12-28, 06:05 to about 06:40 AM PT. Research only: no bets, no RFQs, no production edits, no database opened, no daemons touched. No result for any game on or after 2026-12-27 was read; the Dec 27+ holdout stays sealed. Python was refused in this runner, so every number comes from inline `jq` programs on saved sibling extracts. Programs, extracts and an unexecuted Python prototype are in `research/claude_architect/reports/CLA-640_scripts/` (see its `README.md`).

Personas: **Devon** built the joins and the gate. **Maya** red-teamed each result; her objections are marked *Maya:* inline and collected in section 9. **Sora**'s exploration note is in section 10.

Source idea: GB-145, "Marginal effect of adding one leg (best quote)" (`research/discovery/all_sport_booster_universe.md` §3). In that test, an independent 85–99c leg added to a roughly 1.3x base was paid 99–101% of its standalone 1/ask. Same-game adds were paid 92–96%, and a 99–100c leg could drive the best maker away. Earlier briefs in this family: CLA-175/176/177 (walk-forward), CLA-266/302 (prototype, dollar floor), CLA-361/404 (leg rules), CLA-455/487 (post-mortems) and CLA-547 (cross-sport). This brief adds the live layer: sharp-book steam, injury news and in-game state.

---

## 0. Bottom line

1. **The break-even rule decides almost every add, and the live layer only changes its inputs.** An added leg raises ticket EV only if its true probability clears `need = c·ask + 1 − c`. Here `c = A/(A + f)` is the multiplier credit, `A` is the base ticket's ask product and `f ≈ $0.0016` per contract is the dollar floor.
   - Credit falls as the base grows: c ≈ 0.98 at 10x posted, 0.86 at 100x, 0.71 at 250x, 0.56 at 500x and 0.38 at 1,000x.
   - So a 90c leg on a 500x base needs 94.4% to break even.
   - On 8,382 placed December ticket-legs, realized hit minus need was −7.2 pp (day-clustered z −2.87). The gap widened steadily as credit fell, from −1.7 pp at c ≥ 0.90 to −13.7 pp at c < 0.40.
2. **The cost model is calibrated walk-forward.** It predicts the EV given up by each add as `1 − p̂/need`, with `p̂ = ask − 1c`. The predicted cost matched the realized cost (`1 − y/need`) to within 1.6 pp in every cost band, in both the Dec 1–14 training half and the Dec 15–25 test half. Example: predicted 1.5% vs realized 1.5% in the test half for legs costing under 2%. That makes the rule usable as a cost meter in dollars at placement.
3. **Steam and news after placement are rare on what we place, and null at placement.** The panel is 3,225 placed NBA/NHL ticket-legs joined to the tracker's quote path.
   - Only 6% of unique pregame legs drifted 2c or more between placement and the last pregame quote.
   - Steam in the 2 hours before placement, tracker quote age, teammate news 60 minutes before or after placement and injury labels all came out null against the ask. Every |z| was 1.9 or less.
   - Placed pregame legs hit +0.7 pp over their ask (n 2,571 ticket-legs, z 0.86).
4. **The sharp-book block is real; the boost is not.** I used CLA-113's walk-forward synthetic tail legs, which cover all six sports, priced at the stale opening line, and asked what happens when books move before the price does.
   - **Against:** a leg whose book probability moved 4c or more against it lost 8.3% EV at credit 0.9 (2026 NBA/NFL/NHL/NCAAF pooled, n 687, 51 days, z −3.39). It was negative in every MLB season from 2022 to 2025 (−5.5% to −9.6%).
   - **Toward:** a 2c+ move toward the leg gained +2.4% (z 2.98) in the 2026 pool. But MLB went +2.5, +0.2, +2.8 and then **−4.2%** in 2025.
   - Outcomes tracked the close in every cell (|z vs close| ≤ 2.5).
   - **Rule:** block an add when the book has moved 4c or more against it and Kalshi has not followed. Never raise p̂ on steam toward the leg.
5. **Live (in-game) adds are the worst marginal legs we place.**
   - 198 unique live-placed NBA legs (21 games) had a mean live ask of 90.5c and hit 86.9%, which is −3.6 pp (game-clustered z −1.43). They hit at the **pregame** mid of 86.2.
   - Where the live ask had risen 5c or more above the pregame mid, the legs hit 82.0% against a 91.5c ask (z −1.54, n 61). Only about 18% of the in-game move showed up in outcomes, with an interval of roughly −0.7 to 1.0 at this sample.
   - Counted against need, live ticket-legs fell 8.1 pp short, against 3.7 pp for pregame legs.
   - This agrees with CLA-605/627, which found halftime re-prices overconfident.
   - Proposed shadow: a 4c live haircut on p̂. Live adds stay off unless Blaine asks for them.
6. **What this means for each leg type:**
   - ***PROT* star floors at 96c+** cost under 2% EV per add up to about 150x posted (2.8% at 500x). That makes them the cheapest anchors.
   - **Right-tail breakouts (20–50c)** need a real edge over the ask on any base. At 50x a 30c leg needs 37%; at 500x it needs 61%.
   - **Independent tail-total boosters (90c)** stay under 2% cost only on bases under about 30x, and they need a fresh book check.
   - **Dabble** has credit 1 by construction, so the 16th slot goes to the leg with the highest steam- and news-adjusted p̂.
7. **Promotions: 0.** Section 6 specifies the shadow gate G640: freshness, steam block, live haircut, credit and need meter, and a dollar cost per add. Section 7 has the schema and section 8 the promotion criteria. The steam block repeats a known result (CLA-113: steam passes through one for one), so it is the gate I would put first in front of Blaine. Nothing here reaches forward t ≥ 3.0 on real placed legs.

---

## 1. Scope, data, method

**Sports.** Core six only. Placed panels contain NBA, NHL, NFL and NCAAB legs (December). The synthetic steam panel covers NBA, NFL, NHL, NCAAB, NCAAF and MLB. No soccer, tennis or UFC leg appears in any input. NCAAB shows up in research tables only and stays off live tickets.

**Inputs** (existing extracts; no new pull from any live source or database):

| Input | Rows | Window | Used for |
|---|---:|---|---|
| `CLA-176_scripts/tl.jsonl` → `t640.jsonl` | 8,382 priced ticket-legs, 221 tickets, 19 slates | Dec 1–25 | credit, need, realized cost |
| `CLA-114_scripts/ft.jsonl` (tracker quotes) → `j640.jsonl` | 3,225 ticket-legs (NBA 2,535, NHL 690) | Dec 1–25 | mid at placement, quote age, 2 h steam, post-placement drift, last pregame mid |
| `CLA-114_scripts/placed.jsonl` → `j640p.jsonl` | 1,821 matched | Dec 1–21 | model snapshot age, own and teammate status events after placement |
| `CLA-113_scripts/steam_legs.jsonl` | 94,940 synthetic tail legs | MLB 2022–2025; others 2026-27 to Dec 26 | open-vs-close steam on 85–97% legs, all six sports |

**Definitions.**
- **Ticket-leg:** one leg on one placed ticket. **Unique leg:** one `ticker:side`, earliest placement. Leg accuracy is reported on unique legs; need and cost are reported on ticket-legs, because need depends on the ticket.
- `A` is the ticket's product of asks and `P = stake / contracts` is the paid price per contract. `fobs = P − A`; its median was $0.00172 in December, which agrees with the CLA-266 walk-forward floor of $0.0016.
- **Leave-one-out credit** for leg i: `c_i = A_{−i}/(A_{−i} + f)`, with `A_{−i} = A/a_i` and `f = 0.0016`.
- `need_i = c_i·a_i + 1 − c_i = 1 − c_i(1 − a_i)`, which is never below the ask. The EV ratio of adding the leg is `p/need`, so **cost** = `1 − p/need`.
- **Phase:** LIVE if placement was at or after tip (`lead ≤ 0`), else PRE. The tracker holds no in-game quotes (0 of 97,445 rows at or after tip), so for live legs `mp` is the last **pregame** mid.
- **Steam (placed panel):** `mp − m2`, the mid at placement minus the mid 2 hours earlier. **Drift:** `mL − mp`, the last pregame mid minus the mid at placement.
- **Steam (synthetic panel):** `p1 − p0`, the close-line probability minus the open-line probability for the same threshold, built walk-forward from earlier-game residuals (CLA-113 P1).
- **z:** day-clustered, `Σ r_d / sqrt(Σ r_d²)` on residuals; game-clustered where noted.
- **Walk-forward:** Dec 1–14 train, Dec 15–25 test for the placed panels; season by season for MLB. Every threshold in the gate was fixed by an earlier brief (80c floor, 96c `*PROT` floor, 5c width, $0.0016 floor) or set on round numbers before looking (±2c, ±4c steam). Nothing was fitted on the test half.

*Maya:* the synthetic panel is an upper bound on what steam is worth. It assumes Kalshi still shows the opening-line price when the book has moved to the close. CLA-113 found Kalshi moves one for one with steam, and CLA-114 measured a lag of about 10–20 minutes for injury news. So the real window is minutes, and the dollar values in 3.3 apply only inside it.

---

## 2. The price side: credit, need, and a calibrated cost meter

### 2.1 Need by ask and credit (closed form)

`need = 1 − c(1 − a)`. The credit at each ladder rung follows from `c = A/(A + 0.0016)`:

| Base posted (1/A) | 10x | 50x | 100x | 250x | 500x | 1,000x |
|---|---|---|---|---|---|---|
| Credit c | 0.984 | 0.926 | 0.862 | 0.714 | 0.556 | 0.385 |

Need (break-even hit probability) for an added leg:

| Ask | c = 1.0 | 0.9 | 0.75 | 0.6 | 0.4 |
|---|---|---|---|---|---|
| 0.30 (right-tail breakout) | 0.300 | 0.370 | 0.475 | 0.580 | 0.720 |
| 0.50 | 0.500 | 0.550 | 0.625 | 0.700 | 0.800 |
| 0.85 | 0.850 | 0.865 | 0.888 | 0.910 | 0.940 |
| 0.90 | 0.900 | 0.910 | 0.925 | 0.940 | 0.960 |
| 0.95 | 0.950 | 0.955 | 0.963 | 0.970 | 0.980 |
| 0.98 | 0.980 | 0.982 | 0.985 | 0.988 | 0.992 |

The required edge over the ask is `(1 − c)(1 − a)`. That is why near-certain legs are the only adds that stay cheap on big bases: a 98c leg at c = 0.4 needs just 1.2 pp of edge, while a 90c leg needs 6 pp.

### 2.2 Realized hit against need, December placed tickets (P5, `r2_need_by_credit.json`)

| Credit band | Ticket-legs | Tickets | Days | Mean ask | Mean need | Hit | Hit − need (pp) | z (need) | Realized EV lift |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| < 0.40 | 2,253 | 49 | 16 | 86.4 | 97.0 | 83.3 | −13.7 | −2.27 | −14.2% |
| 0.40–0.60 | 1,556 | 44 | 17 | 86.7 | 93.6 | 85.5 | −8.0 | −3.05 | −8.8% |
| 0.60–0.80 | 1,626 | 47 | 15 | 87.6 | 91.5 | 86.0 | −5.5 | −3.08 | −6.2% |
| 0.80–0.90 | 1,399 | 52 | 15 | 85.9 | 88.0 | 84.0 | −4.0 | −2.09 | −5.0% |
| ≥ 0.90 | 1,548 | 68 | 14 | 88.7 | 89.3 | 87.7 | −1.7 | −1.26 | −1.7% |
| All | 8,382 | 221 | 19 | 87.0 | 92.4 | 85.1 | −7.2 | −2.87 | −7.8% |

At credit 0.8 or more, the classes now allowed on live tickets held up: tail NO hit 89.9% against a 89.4% need (+0.5 pp, n 447) and team YES +6.9 pp (n 92, z 1.62). Classes now vetoed lost: standard YES props −6.6 pp, `*PROT` YES of all prices −7.1 pp, total YES −10.4 pp. Player NO ceilings were near break-even at high credit (−0.7 pp) but −8.6 pp at credit under 0.6. At credit 0.8 or more, solo-game adds (−4.1 pp, n 480) were not better than stacked adds (−2.5 pp, n 2,467), which agrees with CLA-547.

### 2.3 Walk-forward calibration of the cost meter (P7, `r4_cost_calibration_wf.json`)

Predicted cost uses `p̂ = ask − 1c` (CLA-103: the ask sits about 1 pp above calibrated); legs 80–99.5c.

| Era | Cost band | n | Predicted cost | Realized cost | p̂ | Hit | z (hit − p̂) |
|---|---|---:|---:|---:|---:|---:|---:|
| Train Dec 1–14 | < 2% | 659 | 1.5% | 3.1% | 90.5 | 89.1 | −0.71 |
| | 2–5% | 1,086 | 3.2% | 1.0% | 88.7 | 90.7 | 1.64 |
| | 5–10% | 875 | 7.1% | 7.6% | 87.8 | 87.3 | −0.31 |
| | 10–20% | 311 | 13.2% | 14.7% | 82.9 | 81.7 | −0.57 |
| | all | 2,931 | 5.1% | 4.9% | 88.2 | 88.4 | 0.16 |
| Test Dec 15–25 | < 2% | 656 | 1.5% | 1.5% | 91.9 | 91.9 | −0.01 |
| | 2–5% | 1,433 | 3.4% | 4.4% | 89.4 | 88.4 | −1.13 |
| | 5–10% | 1,563 | 7.1% | 8.7% | 88.0 | 86.4 | −1.01 |
| | 10–20% | 708 | 13.3% | 14.4% | 83.5 | 82.5 | −0.96 |
| | all | 4,360 | 6.1% | 7.1% | 88.3 | 87.3 | −1.17 |

The meter ranks cost correctly in both halves and is unbiased within noise (all |z| ≤ 1.64). It is the core of the gate: before an add, show Blaine `cost% × stake` in dollars. For example, a $2.50 ticket at 500x adding a 90c leg gives up `1 − 0.89/0.944 = 5.7%`, or about $0.14 of EV, for the extra payout.

*Maya:* realized cost on ticket-legs counts a reused leg once per ticket, so a leg on 30 tickets gets 30 times the weight. The point estimates move with a few heavily reused legs. The ranking and the sign held in both halves, and the unique-leg accuracy (3.1) agrees.

---

## 3. Sharp-market and injury layer

### 3.1 What moves between placement and tip (P4, `r1_calib_drift.json`; unique pregame legs 80–99.5c)

| Cell | n | Games | Hit | Ask | Mid at placement | Last pregame mid | z vs ask | Brier at ask / mid / last mid |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| All | 1,623 | 123 | 89.2 | 88.7 | 87.8 | 87.9 | 0.97 | 0.0948 / 0.0950 / 0.0949 |
| NBA | 1,366 | 81 | 89.4 | 89.0 | 88.1 | 88.3 | 0.58 | 0.0931 / 0.0933 / 0.0931 |
| NHL | 257 | 42 | 88.3 | 86.7 | 86.0 | 85.8 | 0.64 | 0.1038 / 0.1040 / 0.1044 |
| Drift ≤ −2c after placement | 27 | 20 | 85.2 | 89.3 | 88.7 | 86.0 | −0.74 | 0.1344 / 0.1354 / 0.1313 |
| Drift flat | 1,528 | 122 | 89.4 | 88.7 | 87.8 | 87.9 | 1.15 | 0.0932 / 0.0934 / 0.0933 |
| Drift ≥ +2c after placement | 68 | 29 | 86.8 | 88.5 | 86.8 | 90.1 | −0.57 | 0.1150 / 0.1145 / 0.1161 |
| Lead 0–60 min | 586 | 54 | 90.4 | 89.5 | 88.5 | 88.5 | 0.76 | 0.0846 / 0.0848 / 0.0848 |
| Lead 60–180 min | 549 | 76 | 89.6 | 88.7 | 87.9 | 88.1 | 0.72 | 0.0906 / 0.0908 / 0.0912 |
| Lead 180–600 min | 488 | 45 | 87.3 | 87.6 | 86.9 | 87.0 | −0.20 | 0.1117 / 0.1118 / 0.1113 |

Placed legs are calibrated at the ask, and the three anchors have the same Brier score to the fourth decimal. Only 95 of 1,623 unique legs (5.9%) drifted 2c or more after placement, so waiting until just before tip would have changed very few decisions. Down-drift legs hit 85.2% (−4.1 pp against the ask, n 27). That is in the direction steam pass-through predicts, but it rests on 27 legs. Up-drift legs did not out-hit (86.8%). Placement 3–10 hours before tip ran −0.3 pp against the ask, so placing early after injury checks is not a measurable cost here. This agrees with CLA-182's "early placement safe". CLA-607 found that a Kalshi quote more than 2 hours old at tip runs −2 to −3.5 pts, so the rule is: place early, but on a quote that is fresh at the moment of placement.

### 3.2 Staleness and news at placement (P6, `r3_live_sharp_cells.json`; ticket-legs 80–99.5c)

| Feature at placement | Cell | n | Days | Hit − ask (pp) | z | Hit − need (pp) |
|---|---|---:|---:|---:|---:|---:|
| Phase | PRE | 2,571 | 12 | +0.7 | 0.86 | −3.7 |
| | LIVE | 253 | 7 | −4.7 | −1.44 | −8.1 |
| Tracker quote age | ≤ 15 min | 454 | 11 | −0.6 | −0.38 | −5.1 |
| | 15–60 | 849 | 11 | −0.9 | −0.92 | −5.0 |
| | 60–180 | 706 | 11 | +3.4 | 1.89 | −1.1 |
| | > 180 | 489 | 10 | +1.1 | 0.68 | −3.3 |
| Model snapshot age (`snap_age`, min) | ≤ 15 | 324 | 4 | +1.1 | 0.78 | −3.5 |
| | 15–45 | 901 | 8 | +0.9 | 1.35 | −3.0 |
| | > 45 | 381 | 6 | −3.3 | −1.16 | −8.7 |
| Teammate status event after placement | yes | 41 | 3 | +1.0 | 0.27 | −3.2 |
| Teammate event in the 60 min before | yes | 51 | 3 | +2.2 | 0.68 | −1.9 |
| Own status after placement | NL (listed) | 595 | 9 | +1.1 | 0.53 | −3.1 |
| Steam 2 h before placement | ≤ −2c | 37 | 8 | +4.7 | 0.95 | +1.4 |
| | ≥ +2c | 52 | 7 | +0.7 | 0.21 | −3.2 |
| Projected minutes changed ≥ 2 after placement | | 0 | | | | |

Nothing at placement separates winners from losers once the ask is known. The tracker's own quote age carries no signal because the ticket's ask was fresh when placed; the tracker is a slower sampler. The one directional cell is a model snapshot older than 45 minutes (−3.3 pp, z −1.16). It matches CLA-114's finding that "our model snapshot is the stale input", so it becomes a freshness gate, not a p̂ shift. News flowing through Kalshi pregame was priced: teammate events before or after placement and pre-placement steam were all null. The panel holds only 1 own-player Out and 1 injury-label change after placement, too few to test the own-news block. That block rests on CLA-114 (Kalshi lags ESPN 10–20 minutes) and CLA-396 (voids are multiplier waste).

### 3.3 Sharp-book steam on 85–97% tail legs, all six sports (P10, `r7`, `r8`)

Each synthetic leg is priced as if Kalshi still showed the opening-line probability (`ask = p0 + 1c`). Lift is `mean(hit/need) − 1` at credit c. `l90f` prices at the fresh close instead.

**Pooled 2026-27 NBA, NFL, NHL, NCAAF** (NCAAB excluded, as on live tickets):

| Book move (close − open) | n | Games | Days | p0 | p1 | Hit | z (hit − p1) | Lift c = 1.0 | c = 0.9 | z | c = 0.6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ≤ −4c (against) | 687 | 363 | 51 | 89.9 | 81.9 | 84.3 | 1.42 | −7.4% | **−8.3%** | **−3.39** | −10.9% |
| −4 to −2c | 627 | 383 | 50 | 91.0 | 88.2 | 89.5 | 0.82 | −2.7% | −3.5% | −2.22 | −6.0% |
| flat | 3,250 | 589 | 54 | 91.8 | 91.9 | 92.6 | 1.26 | −0.2% | −1.0% | −1.63 | −3.2% |
| ≥ +2c (toward) | 1,101 | 456 | 52 | 89.9 | 93.9 | 94.0 | 0.09 | +3.5% | +2.4% | 2.98 | −0.6% |

**MLB by season** (walk-forward stability):

| Season | ≤ −4c: lift c 0.9 (z) | ≥ +2c: lift c 0.9 (z) | ≥ +2c: hit vs p1 |
|---|---|---|---|
| 2022 | −9.6% (−2.86) | +2.5% (2.18) | 93.9 vs 92.7 |
| 2023 | −5.6% (−1.79) | +0.2% (0.14) | 91.6 vs 92.6 |
| 2024 | −5.5% (−2.51) | +2.8% (2.96) | 93.6 vs 92.1 |
| 2025 | −9.6% (−2.52) | **−4.2% (−1.89)** | 87.4 vs 92.3 |

By sport (`r7`, c = 0.9, stale price): steam of 4c or more against the leg cost −3.9% to −13.2% in every sport-family cell with more than 40 legs. NBA tail totals −12.1%, NBA spreads −3.9%, NCAAF spreads −8.1%, NCAAF totals −7.1%, NFL totals −10.3%, NCAAB spreads −13.2%, NCAAB totals −9.4%, MLB totals −7.2%; NHL totals −12.0% on only 18 legs. With the fresh close price, the same cells land between −6.7% and +2.3%. In other words, re-pricing to the book is the whole fix.

**Reading.**
- Outcomes follow the close: hit minus p1 is within ±2.5 z in every cell. Steam passes through, which repeats CLA-113.
- For a marginal add this gives one robust rule and one fragile one.
  - **Robust block:** if books have moved 4c or more against the leg and Kalshi's mid has not followed, the leg's real need-adjusted value is about −8%. It has been negative in every season and every sport. Block it.
  - **Fragile boost:** a stale Kalshi price after favourable steam was worth +2.4% in 2026 and about +1% on average in MLB, but it reversed in 2025. It is also worth nothing at credit 0.6 (−0.6%). Log it as a shadow tag only.
- At realistic credit (c ≈ 0.4–0.7 on 250x+ rungs), even a correctly priced favourable steam leg costs EV. Steam can make a leg less bad, but it does not make it profitable on a big base.

*Maya:* the synthetic p0/p1 come from a residual distribution, not a Kalshi quote, and assume a 1c spread. The block threshold (−4c) and the bucket edges were set before looking. The pooled z −3.39 is the only number above |3| in this brief, and it confirms an earlier pass-through result rather than finding a new edge.

---

## 4. Live in-game layer

### 4.1 Live vs pregame placements (P8, `r5_live_vs_pre_wf.json`; ticket-legs with a tracker mid)

| Era | Phase | Ticket-legs | Unique | Games | Days | Ask | Last pregame mid | Hit | Brier (ask − 1c) | Predicted cost at mid | Realized cost |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Train | PRE | 1,099 | 758 | 53 | 6 | 87.7 | 86.9 | 88.4 | 0.1014 | 5.4% | 3.6% |
| Train | LIVE | 56 | 56 | 4 | 1 | 90.1 | 89.2 | 92.9 | 0.0662 | 5.5% | 1.5% |
| Test | PRE | 1,399 | 865 | 70 | 6 | 89.2 | 88.2 | 90.0 | 0.0903 | 5.7% | 3.8% |
| Test | LIVE | 197 | 142 | 17 | 6 | 91.1 | 84.4 | 84.3 | 0.1343 | 10.3% | 10.5% |

All live placements were NBA, mostly player NO ceilings (187 ticket-legs) and standard YES props (66). Both classes are now banned on live tickets. Minutes into the game: 0–30 hit 89.5% (n 124), 30–90 hit 83.8% (n 111), 90+ hit 77.8% (n 18). Against the live ask the shortfall grows with game time. Measured against the last pregame mid, live legs are calibrated (cost predicted 10.3%, realized 10.5% in the test half).

### 4.2 Does the in-game move show up in outcomes? (P9, `r6_live_gap.json`; unique live legs, game-clustered z)

| Live ask − pregame mid | n | Games | Live ask | Pregame mid | Hit | z vs live ask | z vs pregame mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≤ +1c | 52 | 16 | 88.8 | 90.3 | 84.6 | −0.90 | −1.21 |
| +1 to +5c | 85 | 18 | 90.8 | 88.3 | 91.8 | 0.25 | 0.88 |
| ≥ +5c | 61 | 16 | 91.5 | 79.9 | 82.0 | −1.54 | 0.33 |

The interesting row is the last one. These legs' live prices had risen 11.6c above the pregame mid: the in-game state looked like a cushion. Only 2.1 of those 11.6 points showed up in the hit rate (λ ≈ 0.18, with an interval from about −0.7 to 1.0 at this sample). For a marginal add, chasing a live cushion pays the live ask for a leg that hits closer to its pregame probability. This agrees with CLA-605 (open YES floors at half hit 64% against 0.853), CLA-627 (halftime normal re-price overconfident by 2.7 pts) and CLA-607 (simple halftime re-price overconfident by 1 to 5 pts). Two other results point the other way: CLA-617 found a pregame-mid Poisson live re-price calibrated for NHL, and CLA-124 built the live cushion tables. Those used a model re-price, not the live Kalshi ask.

**Independent cross-check.** CLA-641 landed while this brief was being written. It used its own join on placed legs and found that legs placed after the start ran −4.1 pp against the ask (−10 in the first 20 minutes), with in-play fill asks 5.6c over pregame. That agrees with the −3.6 to −4.7 pp here.

**Shadow rule L1:** for any in-game add, `p̂ = live mid − 4c`, the rounded −3.6 pp shortfall. Re-check it after 300 more live legs. Live adds stay off unless Blaine asks for them.

*Maya:* 21 games and 7 days. The live sample is one style of build (NBA ceilings and floors on in-progress games, mostly Dec 15–25), and no class in it is allowed on today's tickets. The haircut is a placeholder with a wide interval, not an estimate to trade on.

---

## 5. Impact on each leg family

| Family | Credit regime that keeps the add cheap (cost ≤ 2%) | Live/sharp gate | Evidence |
|---|---|---|---|
| ***PROT* YES star floors (96c+)** | Bases up to about 150x (c 0.81 → need 0.968 at a 96c ask, cost about 1.8% with p̂ = ask − 1c); 250x 2.2%, 500x 2.8%. The floor is about 1% even at c = 1, because p̂ sits 1c under the ask | Block on own news after the quote, or an injury edition older than 15 min inside T−90 (CLA-114 T6). Teammate Out unpriced → shadow tag only (CLA-609: mid under-applies, walk-forward t 1.5) | 2.2; CLA-276/296: `*PROT` under 96c −6 pp |
| **Right-tail breakouts (20–50c YES)** | No cheap regime. At c 0.9 a 30c leg needs 37% (7 pp over the ask); at 500x it needs 61%. Add only with an independent edge estimate, on bases under about 50x | Stale-quote and news blocks only. No live chase (4.2) | 2.1 table |
| **Independent extreme tail totals and spreads (NO Over 9.5 NHL, NBA/NFL/NCAAF tails)** | c ≥ 0.95 (bases under about 30x) for 90c legs, cost about 1.6%; at c 0.6 a 92c leg costs about 4.4% | **Steam block at −4c unabsorbed**; −2 to −4c → shift p̂ to the book; +2c → shadow tag. Odds API snapshot must be ≤ 10 min old inside T−90 | 3.3 (z −3.39 pooled; negative every MLB season) |
| **Dabble 16-leg slips** | Credit 1 by construction: pick the 16th slot by highest adjusted p̂, never by payout | Same blocks; NHL slates wait for goalie reports (about 2:30 PM PT) | CLA-547: in-house model ran 5–8 pp above realized; use the mid |
| **Combo multiplier efficiency** | Show `credit` and `cost $` per add; above 250x every non-96c add costs more than 2% | Re-quote after each add; drop the leg if realized credit is more than 0.15 below c (GB-145 maker flight) | 2.1–2.3; GB-145 §3 |
| **Pre-bet / post-mortem audit** | Log need, p̂, cost and the live/sharp tags per leg in an immutable pre-bet snapshot | The post-mortem scores realized `y/need − 1` by tag, so each gate is graded on the same meter | Sections 7–8 |

---

## 6. Gate G640: specification

### 6.1 Timing

| Time to start | Action |
|---|---|
| Morning to T−3 h | Build candidates from the pool. Read the Odds API 5M snapshot for the open (`book_p_open`) and the Kalshi mid at the same timestamp (`kalshi_mid_open`). Place early only if every freshness check passes. |
| T−3 h to T−90 min | Recompute unabsorbed steam `u` on each candidate. NHL: wait for goalie reports before finalizing tail boosters. |
| T−90 min to tip | Freshness gates tighten: injury edition ≤ 15 min old for YES floors, book snapshot ≤ 10 min, Kalshi quote ≤ 5 min. |
| In game | Live adds are blocked unless Blaine asks. If he does: `p̂ = live mid − 4c` (L1), and the steam and need rules still apply. |
| After every add | Re-quote the RFQ, read all quotes, take the best one, and check maker flight. |

### 6.2 Feature definitions

| Feature | Definition | Source |
|---|---|---|
| `mid` | (best bid + best ask)/2 of the leg's Kalshi market at decision time `t` | Kalshi GET |
| `width` | ask − bid | Kalshi GET |
| `quote_age_s` | `t −` Kalshi quote timestamp | Kalshi GET |
| `book_p_now`, `book_p_open` | Devigged (power devig, CLA-188) book probability of the same outcome and threshold, at the latest snapshot and at the first snapshot of the day | The Odds API 5M feed |
| `kalshi_mid_open` | Kalshi mid at the `book_p_open` timestamp | Tracker / Kalshi snapshot |
| `u` (unabsorbed steam) | `(book_p_now − book_p_open) − (mid − kalshi_mid_open)` | derived |
| `book_age_s` | `t −` latest book snapshot time | feed |
| `own_status_changed_after_quote` | the player's ESPN or official status changed after `quote_ts` | ESPN / official edition |
| `injury_edition_ts` | stamp of the newest official injury edition or confirmed lineup | CLA-114 sidecar |
| `phase` | LIVE if `t ≥ tip` or game status in progress | ESPN scoreboard |
| `A_base` | product of current asks of legs already on the ticket | ticket builder |
| `f_hat` | median `P − A` on 20x+ posted fills from earlier days only | `data/real_kalshi_combos.jsonl` (walk-forward) |
| `credit`, `need`, `cost` | `A/(A + f)`, `c·ask + 1 − c`, `1 − p̂/need` | derived |

### 6.3 Thresholds (all fixed before looking or inherited)

| Name | Value | Why |
|---|---|---|
| Kalshi quote max age | 300 s | CLA-607/629: a stale quote overrates by 2–3.5 pts |
| Width max | 5c | CLA-125 |
| Book snapshot max age | 600 s | two missed 5-minute polls |
| Injury edition max age inside T−90 | 900 s | CLA-114 T6 |
| Steam block | `u ≤ −0.04` | 3.3: −8.3% at c 0.9, z −3.39, negative every MLB season |
| Steam shift | `−0.04 < u ≤ −0.02` → `p̂ = mid + u` | 3.3: hit follows the close |
| Steam tag | `u ≥ +0.02` → `SHADOW_STEAM_FOR` only | 3.3: reversed in MLB 2025 |
| Live haircut | 4c | 4.1–4.2 (shadow) |
| Cost budget τ | 2% of ticket EV per add, unless Blaine's requested rung needs more | 2.3 meter is calibrated |
| Maker-flight tolerance | realized credit < `c − 0.15` → drop | GB-145: 75–89% credit on maker-flight adds |

### 6.4 Pseudocode (implemented in `CLA-640_scripts/cla640_marginal_add_live_gate.py`, unexecuted)

```
for each candidate leg L, in descending-mid order, given base ticket B:
    # 0 standing orders (hard)
    if L.sport not in core6 or L.sport == ncaab: BLOCK
    if L is a YES player prop and not a *PROT series: BLOCK
    if L is *PROT YES and ask < 0.96: BLOCK
    if L is a player NO ceiling: BLOCK
    if Protected Picks off on B: BLOCK
    if safer rung of this player is at exposure cap: switch player (never a tighter rung)
    if phase == LIVE and Blaine did not ask for live: BLOCK
    # 1 freshness
    if quote_age > 300 s or width > 5c: REQUOTE
    if own status changed after quote: REQUOTE
    if YES floor and t > tip - 90 min and injury edition older than 15 min: REQUOTE
    if book feed used and book_age > 600 s: REQUOTE
    # 2 probability
    p = mid
    u = (book_now - book_open) - (mid - kalshi_mid_open)
    if u <= -0.04: BLOCK                       # steam against, Kalshi not caught up
    elif u <= -0.02: p = mid + u
    elif u >= +0.02: tag SHADOW_STEAM_FOR      # never raises p
    if phase == LIVE: p -= 0.04                # shadow L1
    # 3 price
    c = A_base / (A_base + f_hat); need = c*ask + 1 - c; cost = 1 - p/need
    # 4 decide
    if p >= need: ADD
    elif cost <= tau: ADD_COSTED  (report cost in dollars = stake * cost)
    else: REJECT_COST
    # 5 after add
    re-quote RFQ, read every quote, take best
    c_obs = (ln mult_with - ln mult_without) / ln(1/ask)
    if c_obs < c - 0.15: drop L (maker flight)
```

For a Protected Picks (one-miss) ticket, the survival factor of an added leg is `p + (1 − p)·w0/(w0 + w1)`, where w0 and w1 are the base's no-miss and exactly-one-miss probabilities. Protection lowers need in proportion to `w0/(w0 + w1)`. That share falls as tickets lengthen: about 0.18 for 40 legs at 90c. This formula is in the prototype but untested on one-miss fills; none are in the extracts used here.

---

## 7. Shadow-output schema (`cla640.marginal_add_live.v1`, one JSON line per candidate decision)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla640.marginal_add_live.v1` |
| `ticker`, `side`, `sport`, `cls` | str | leg identity and class |
| `t` | int | decision epoch (s) |
| `phase` | str | `PRE` / `LIVE` |
| `ask`, `mid`, `width` | float | Kalshi at `t` |
| `quote_age_s`, `book_age_s` | int / null | staleness |
| `unabsorbed_steam` | float / null | `u` |
| `credit`, `need`, `p_hat` | float | section 6 |
| `margin_pp` | float | `100·(p̂ − need)` |
| `cost_pct`, `cost_dollars` | float | `100·(1 − p̂/need)`, `stake × cost` |
| `same_game_legs` | int | legs already on the ticket from this game |
| `tags` | list | e.g. `STEAM_SHIFT`, `SHADOW_STEAM_FOR`, `SHADOW_TM_OUT_UNPRICED`, `LIVE_HAIRCUT`, `SAME_GAME_ADD`, block reasons |
| `action` | str | `ADD`, `ADD_COSTED`, `REQUOTE`, `BLOCK`, `REJECT_COST` |

Post-game join (written only after settlement, outside the sealed window): `y` (1/0/void), `realized_ratio = y/need`, `c_obs`, `maker_id_best`.

---

## 8. Promotion criteria and multiple testing

**Looks counted for the ledger:** about 150 cells across r1–r8 (12 + 20 + 27 + 10 + 10 + 3 + 48 + 20). With Holm across about 150 looks, nothing survives at the forward bar. The pooled steam-against cell (z −3.39) is a confirmation of CLA-113, not a new family.

| Gate | Shadow minimum | Promote to Blaine if |
|---|---|---|
| G640-S (steam block, `u ≤ −4c`) | 10 slates, at least 100 blocked legs across at least 3 core sports | Blocked legs' realized `y/need − 1` ≤ −3% with forward day-clustered t ≤ −3.0, and negative in each sport with 30+ blocked legs |
| G640-F (freshness requotes) | 10 slates | Requoted legs' mid moved by 2c or more in at least 15% of cases, and legs that passed after requote are calibrated (|z| < 2) |
| G640-C (cost meter shown in dollars) | Already calibrated (2.3) | Show-only, no gating: can go to Blaine now as a display item |
| G640-L1 (live 4c haircut) | 300 more unique live legs from at least 40 games | Live hit − live mid ≤ −2 pp with t ≤ −3.0 on legs from allowed classes only |
| SHADOW_STEAM_FOR (boost) | Never raises p̂ | Only if a forward real-Kalshi panel (not synthetic) shows hit > mid with t ≥ 3.0 in two separate months |

Holdout: Dec 27+ stays sealed. The first unseal must score G640-S and G640-C on it once, pre-registered here, before any threshold change.

---

## 9. Maya's red-team summary

1. **Reused legs** weight the ticket-leg tables (2.2, 2.3). The unique-leg tables (3.1, 4.2) give the same signs.
2. **The synthetic steam panel is an upper bound** on lag value. Real Kalshi follows books within minutes (CLA-113/114). The block matters only when our pool snapshot is older than Kalshi's re-price, or when Kalshi is genuinely slow on a thin market.
3. **The live panel is small and all in banned classes.** Treat L1 as a placeholder.
4. **No real placed tail-booster legs were joined to Odds API paths** here. Game-level steam on placed legs (NBA 175, NHL 65 unique tail NO legs in December) needs the team-code map from CLA-602 `gm.jsonl` and DK open/close from CLA-113 `games_nba.jsonl`. That is the next brief's join (section 10).
5. **`f` is fixed at $0.0016.** Late December fills agree (median $0.00172), but CLA-311 found small tickets get worse RFQ prices, so credit at small bases may be lower than shown.
6. **The tracker covers only NBA props and NHL points.** NFL, NCAAF and MLB placed-leg staleness was not tested on real quotes.

---

## 10. Sora: exploration note (logged for `research/alpha_scanner/EXPLORATION_LOG.md`)

- **Hypothesis H640-1 (for Maya):** live cushion legs are overpriced by the live Kalshi ask, with λ ≈ 0.2 of the in-game move realized. Test it on NHL tail totals in progress, using CLA-617's pregame-mid Poisson as the fair line, from ESPN in-game goal extracts.
- **Hypothesis H640-2:** the credit curve makes the ladder's top rungs a "length tax". Splitting one 1,000x ticket into two 30x tickets at the same total stake keeps credit above 0.95 on every add. Compare expected log return on the Dec 1–25 tickets, using the CLA-455 survival haircut beyond 10 legs.
- **Dead end:** steam on placed NBA props. 94% of placed legs saw no 2c move after placement, and steam in the 2 hours before placement was null against the ask. There is nothing left to catch at placement.
- **Join to build next:** placed NBA/NHL tail NO legs × DK open/close (CLA-113 `games_nba`/`games_nhl`) via the CLA-602 team map. That turns 3.3 from a synthetic upper bound into a real-leg test.

---

## 11. Files

- `CLA-640_scripts/README.md`: inputs, programs P1–P10 as run, file list.
- Extracts: `t640.jsonl`, `j640.jsonl`, `j640p.jsonl`.
- Results: `r1_calib_drift.json` … `r8_steam_pooled_wf.json`.
- Prototype: `cla640_marginal_add_live_gate.py` (not executed; first tests listed in the README).
