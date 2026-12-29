# CLA-725 — Leg-selection rules: follow-through on CLA-679 (live RFQ multiplier × steam, news and in-game state), pass 2

- **Worker:** Claude Architect, worker 2. Written 2026-12-28, about 08:23–08:50 AM PT. Research, specification and an unexecuted prototype only.
- **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No soccer, tennis, UFC or other sport appears anywhere. NCAAB stays off Kalshi tickets, and by default off Dabble too.
- **Builds on:** CLA-679's two-layer gate `cla679.rfq_live_gate.v2` (clock, window, width, hidden-spread budget, steam, news and re-read layers) and CLA-717's leg rules `lsr717_v1` (κ ranking, V1–V4 caps, the finding that clean supply can't fill a rung). **None of that is re-run here.** This pass adds what CLA-679 left as rules for the gate but not for *which legs to pick*:
  - what the re-read should do to a leg whose mid moved after build;
  - whether width at build is an accuracy problem or a price problem;
  - how build lead time changes the re-quote workload;
  - clock trust and anchor cost on **today's** pool;
  - whether a Dabble 16 should be drafted early or finalized late.
- **Labels:** **[M]** measured in this run. **[V]** read from a repo file or an earlier report. **[H]** a design choice of mine. **[U]** not verified.
- **What ran:** inline `jq` only. `python3 -c` needed approval in this runner, so the prototype `CLA-725_scripts/lsr725_selector.py` is **unexecuted**. No SQLite database or `-wal`/`-shm` file was opened. No production file was edited. No order, RFQ, API call, daemon or git write was made. **No Dec 27+ outcome was read.** Graded rows are Dec 3–26 tracker legs (`CLA-648_scripts/hz648.jsonl`). Today's pool (`data/prewarm_pool/latest_pool.json`) was read for placement-time fields only. The prewarm loop rewrote it from the 08:10 PT build to the **08:26:23 PT** build during this run. Every pool number below comes from the 08:26:23 snapshot, saved as the per-leg extract `CLA-725_scripts/pool_funnel.jsonl`.

---

## 0. Verdict (read this first)

1. **At the re-read, judge every leg on its current mid, never the build mid. A leg that has fallen below the floor gets swapped.** [M]
   - Tracker panel: 5,826 NBA/NHL legs first quoted at a mid of 85c or more, Dec 3–26. The panel compares each leg's first quote with its last pre-tip quote. Across all sports, the median first quote came 18.8 h before tip and the median last quote 49 min before.
   - **The last mid is calibrated after a move in either direction.** Hit minus last mid was +2.5, +0.6, +0.6, −0.1 and −4.6 pp across the five move buckets (SE 2.7, 1.0, 0.5, 0.9, 4.8).
   - **The build mid isn't calibrated after a move.** Legs that fell 5c or more hit **4.0 pp under their build mid**. Legs that fell 2–4c hit 1.9 pp under it. Legs that rose 2–4c hit 2.1 pp over it.
   - Legs at 90c+ at build that fell below 90c by tip hit **88.9%** (n 395, 159 games). Legs that stayed at 90c+ hit **93.3%** (n 2,757).
   - Re-applying the 90c floor at the re-read raises the selected set's hit rate by **+0.44 pp per leg**: 12 of 18 dates better, paired t 1.4. Over a 20-leg ticket that is about **+11% relative win probability**.
   - This is a consistency rule: it uses the price that is calibrated. It is not an alpha claim, since t is under 3.
2. **Don't weight build-to-now momentum or reversion. Steam that Kalshi has absorbed needs no extra rule.** [M]
   - I fitted p = mid_now + β·(mid_build − mid_now) walk-forward, on expanding windows. β stayed inside [−0.07, +0.05].
   - Brier was unchanged: 0.08392 → 0.08393 for NBA/NHL (5,090 test legs, 14 days) and 0.07441 → 0.07442 for NCAAB.
   - This agrees with CLA-647/655: the Kalshi mid absorbs steam at weight 1.0 [V]. **The operative steam rule for leg selection is therefore the re-read**, not a book-steam feed (none exists on disk; CLA-679 §3.6).
3. **A wide book at build is a price problem, not an accuracy problem. Re-quote rather than swap.** [M]
   - Hit minus build mid by width at build, NBA/NHL: ≤1c +1.2 pp, 2–4c +0.1, 5c+ **−0.3** (SE 0.9, 0.6, 0.8).
   - Hit minus build **ask** at 5c+ is **−4.6 pp**, which is the half-spread.
   - Of 1,594 NBA/NHL legs that were 5c+ wide at their first quote, **only 57 (3.6%) were still 5c+ wide at their last quote**.
   - The rule: leave a wide leg on the candidate list. BLOCK it only if it is still 5c+ wide at the RFQ re-read (CLA-679's W layer).
4. **Building more than 8 h out roughly doubles the swap workload.** [M]
   - Share of 90c+ NBA/NHL legs that end below 90c by tip: **7.7%** for legs first quoted ≤ 8 h out, **16.7%** at 8–12 h and **13.5%** at 12 h+.
   - Mean absolute move: 0.96c, 1.43c and 1.38c.
   - Rule: carry a replacement bench of **≥ 20% of the ticket's legs** when building at 8–12 h, and ≥ 10% inside 8 h [H].
5. **Today's pool, after the time layer, can't build any 100x–1000x rung.** [M] Pool generated 08:26:23 PT, 237 legs:

   | Gate (first failure) | Legs |
   |---|---:|
   | *PROT YES under 96c | 132 |
   | Clock untrusted (Kalshi fallback, all Dec 29 games, no trusted start for any of their 12 games) | 37 |
   | Floor 90 on p_use | 17 |
   | κ > 0.25 (standard legs) | 9 |
   | Over 12 h | 7 |
   | Width 5c+ | 6 |
   | Anchor hidden spread > 2.5% (new R6) | 4 |
   | **Pass** | **25** (22 standard + 3 anchors) |

   - The 22 passing standard legs price at **3.1x** in total (H 0.138, median κ 0.128). With ≤ 2 legs per game, ranked by κ, that falls to 2.7x (18 legs).
   - All 25 passing legs together price at **3.4x** (H 0.19).
   - Without R6, putting all 7 sub-5c *PROT ≥ 96c anchors on the capped 18 still gives only 3.4x, and it uses the whole hidden-spread budget (H = 0.357).
   - **Every rung from 100x to 1000x is `NOT_BUILT_clean_supply`.** This replicates CLA-717's finding on the 08:10 build, now with the clock and window layers added. It is a standing-orders conflict for Blaine to resolve, not something the builder should paper over.
6. **New anchor rule: a *PROT YES ≥ 96c anchor must cost ≤ 2.5% hidden spread.** [H on [M] data]
   - Hidden spread here is ln(ask ÷ p_use).
   - Today 3 of 7 eligible anchors pass: Barrett and Bridges rebounds at 1.5%, Williamson rebounds at 2.1%.
   - Jokic assists costs **5.2%**: ask 99c, model 0.94. That is the price of five standard legs for 1.01x of multiplier.
   - A failing anchor is swapped for a different player, never for a tighter rung.
7. **Dabble 16: drafting early versus finalizing late is unresolved, so finalize on the re-read mids.** [M]
   - Panel: 12 NBA/NHL slates, each built as a 16-leg slip twice, ranked by first mid and by last mid.
     - Ranked by first mid: 9 misses against 8.1 expected (at the last mids), 7 perfect slips.
     - Ranked by last mid: 11 misses against 7.0 expected, 3 perfect slips.
   - The sample is far too small to choose between them. Expected perfect slips were 6.1 versus 6.7, which favours the last-mid draft by 9%.
   - Rule: draft whenever convenient, finalize with re-read mids, and wait for the ~2:30 PM PT goalie reports on NHL slates. Exactly 16 legs.
8. **NCAAB gives one more reason to stay off Kalshi.** After a drop, the NCAAB mid **overstates**: legs that fell 2–4c hit 3.6 pp under their last mid (SE 2.1), and 90c+ legs that fell below 90c hit 5.9 pp under it (SE 3.3). NBA/NHL show no such effect.

Nothing here is promoted. All rules are shadow until Blaine says yes (§9).

---

## 1. What this pass adds

| Topic (from CLA-679) | CLA-679 / CLA-717 left it as | This pass |
|---|---|---|
| K layer: `mid_at_build − mid_now ≥ 5c → REQUOTE` | A cost and freshness rule with no accuracy evidence | **T1**: hit vs build mid and vs last mid by move bucket. **T1b**: floor re-check at the re-read. **WF**: date-paired rule test and fitted β (§3.1–3.3) |
| W layer: 5c+ BLOCK at the RFQ | A price rule (CLA-461 −7 pp vs ask) | **T2**: is a wide book at build miscalibrated at its mid? Does it tighten by tip? (§3.4) |
| Window: T−8 h to T−10 min; 8–12 h WARN | A cost rule (hidden spread) | **T4**: share of selected legs that lose the floor, by build lead (§3.5) |
| Clock layer | Measured on D28_CONV placement records | **T5**: census on today's 08:26 pool, with a per-leg funnel (§3.6) |
| Anchors | κ exemption for *PROT ≥ 96c (CLA-717 V1) | **T6**: hidden cost of today's anchors; cap A1 (§3.7) |
| Dabble | "can be drafted early" (CLA-679 §5) | **T3**: early draft vs late finalize on 12–17 slates (§3.8) |

---

## 2. Data, splits and leakage control

| Source | Rows | Use |
|---|---:|---|
| `CLA-648_scripts/hz648.jsonl` | 81,641 graded quote-horizon rows, Dec 3–26, mid 0.135–0.985 | One leg = its first (`F`) and last pre-tip (`L`, lead ≥ 0) quote → `CLA-725_scripts/legs725.jsonl` |
| `CLA-725_scripts/legs725.jsonl` (built here) | **12,928 legs, 893 games**: NBA 5,497, NHL 881, NCAAB 6,550 | Each leg is in at 85c+ at either quote. 10,452 are at 85c+ at build and 2,476 rose into band |
| `data/prewarm_pool/latest_pool.json` (08:26:23 PT) → `CLA-725_scripts/pool_funnel.jsonl` | 237 legs: NBA 146, NHL 54, NFL 20, NCAAF 17 | Placement-time fields only: ask, bid, model_p, start, start_source, leg_type |

- **Why hz648 and not CLA-679's hz679.** hz679 keeps only rows at mid 0.85–0.99. A leg that fell from 90c to 80c therefore has no last row there, which hides exactly the fallers this pass studies. hz648 has the full mid range.
- **Lead times.** Lead at build ranges 60 to 2,387 min (median 1,128). Lead at the last quote ranges 5 to 179 min (median 49). Only the 26 in-play rows in hz679 had a negative lead; they are excluded, so in-play state isn't tested here. CLA-641/693 cover it [V].
- **Panel limits.** The tracker has no *PROT series, no NFL/NCAAF/MLB, and only standard Kalshi books. Every [M] leg-level number is NBA, NHL or NCAAB.
- **Walk-forward.** The β fit for test date D uses only dates before D, on an expanding window from the 6th date. The re-read rule has no fitted parameter, so it is scored day by day and paired. The first/second-half split is cut at Dec 14.
- **Holdout.** No Dec 27+ outcome was opened. The 08:26 pool is Dec 28–29 games, and no result exists for it. Every variant tested is in `CLA-725_scripts/multiple_testing_ledger.jsonl`.

---

## 3. Findings

### 3.1 T1 — After a move, the last mid is calibrated and the build mid is not [M]

Legs at 85c+ at build, by the change from build mid to last mid. The SE is clustered by game and applies to hit − last mid.

| Group | Move | Legs | Games | Hit | Build mid | Last mid | Hit − build mid | **Hit − last mid** (SE) | Brier build / last |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| NBA/NHL | down ≥ 5c | 212 | 81 | 0.854 | 0.893 | 0.829 | −4.0 | +2.5 (2.7) | 0.1278 / 0.1269 |
| NBA/NHL | down 2–4c | 956 | 193 | 0.885 | 0.904 | 0.879 | −1.9 | +0.6 (1.0) | 0.1001 / 0.0995 |
| NBA/NHL | flat (±1c) | 3,659 | 216 | 0.914 | 0.909 | 0.909 | +0.6 | +0.6 (0.5) | 0.0775 / 0.0776 |
| NBA/NHL | up 2–4c | 939 | 132 | 0.913 | 0.892 | 0.914 | +2.1 | −0.1 (0.9) | 0.0800 / 0.0797 |
| NBA/NHL | up ≥ 5c | 60 | 40 | 0.883 | 0.872 | 0.929 | +1.1 | −4.6 (4.8) | 0.1024 / 0.1037 |
| NCAAB | down ≥ 5c | 90 | 63 | 0.867 | 0.887 | 0.821 | −2.0 | +4.6 (4.3) | 0.1143 / 0.1105 |
| NCAAB | down 2–4c | 445 | 282 | 0.838 | 0.898 | 0.874 | −6.0 | **−3.6 (2.1)** | 0.1379 / 0.1351 |
| NCAAB | flat | 1,891 | 567 | 0.916 | 0.916 | 0.918 | 0.0 | −0.1 (0.8) | 0.0746 / 0.0745 |
| NCAAB | up 2–4c | 1,446 | 527 | 0.934 | 0.906 | 0.933 | +2.7 | +0.1 (0.8) | 0.0617 / 0.0609 |
| NCAAB | up ≥ 5c | 754 | 376 | 0.942 | 0.881 | 0.946 | +6.0 | −0.5 (1.0) | 0.0585 / 0.0548 |

Reading:

- **Moves after build are information, not noise.** In NBA/NHL, the build mid misses on the side of the move: −4.0 and −1.9 pp for fallers, +2.1 pp for risers. The last mid is within about one SE of the hit rate in every bucket.
- **Big risers (up ≥ 5c, n 60): last mid −4.6 pp (SE 4.8).** This matches CLA-717's F2 overshoot sign [V]. It isn't significant, so it stays a last-place tie-break.
- **NCAAB fallers keep falling.** The −3.6 pp is NCAAB-only. NCAAB is not a Kalshi leg anyway.

### 3.2 T1b — Floor re-check at the re-read [M]

The 90c floor applied at build versus at the last quote:

| Group | Class | Legs | Games | Hit | Build mid | Last mid | Hit − last mid (SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA/NHL | stayed ≥ 90 | 2,757 | 212 | **0.933** | 0.933 | 0.934 | −0.1 (0.5) |
| NBA/NHL | **fell below 90** | 395 | 159 | **0.889** | 0.912 | 0.881 | +0.7 (1.6) |
| NBA/NHL | rose into 90 | 438 | 122 | 0.927 | 0.852 | 0.913 | +1.4 (1.2) |
| NBA/NHL | never 90 | 2,788 | 214 | 0.877 | 0.860 | 0.866 | +1.1 (0.6) |
| NCAAB | stayed ≥ 90 | 2,334 | 612 | 0.949 | 0.932 | 0.947 | +0.3 (0.6) |
| NCAAB | fell below 90 | 174 | 136 | 0.822 | 0.912 | 0.881 | **−5.9 (3.3)** |
| NCAAB | rose into 90 | 2,040 | 585 | 0.928 | 0.759 | 0.932 | −0.4 (0.7) |

Date halves, NBA/NHL legs at 90c+ at build:

| Half | Stayed: n, hit, hit − last mid | Fell below: n, hit, hit − last mid |
|---|---|---|
| Dec 3–13 | 1,236, 0.922, −1.1 | 263, 0.871, −1.0 |
| Dec 14–26 | 1,521, 0.943, +0.8 | 132, 0.924, +4.3 |

- Fallers under-hit stayers by **4.4 pp overall**. The gap was 5.1 pp in the first half and 1.9 pp in the second.
- Selecting on the build mid takes 3,152 legs at **0.9275** hit. Selecting on the last mid takes 3,195 legs at **0.9322**.

### 3.3 Walk-forward checks [M]

| Group | Test | Days | Legs | Result |
|---|---|---:|---:|---|
| NBA/NHL | Hit of the ≥ 90 set chosen at the last mid minus the set chosen at the build mid, per date | 18 | 3,144 vs 3,186 | **+0.44 pp, SD 1.32, t 1.4, 12/18 days better** |
| NCAAB | same | 18 | 2,508 vs 4,374 | −0.26 pp, t −0.4, 10/18 |
| NBA/NHL | β momentum weight, expanding window | 14 | 5,090 | β ∈ [−0.069, +0.047]; Brier 0.08392 → 0.08393; better on 7 of 14 days |
| NCAAB | same | 13 | 4,647 | β ∈ [−0.046, −0.014]; Brier 0.07441 → 0.07442; 7 of 13 |

- **β is zero.** The current mid already holds all of the build-to-now information.
- **The re-read floor rule is directionally right but under t 3.** It is filed as an *integrity* rule: it uses the calibrated number, and it never selects a leg on a new signal. CLA-679 §11.4 covers that class, which needs Blaine's yes but no t-stat.

### 3.4 T2 — Width at build is a price problem [M]

Legs at 85c+ at build with bid ≥ 30c, by width at the first quote:

| Group | Width at build | Legs | Games | Hit − build mid (SE) | Hit − build ask | Still 5c+ wide at last quote |
|---|---|---:|---:|---:|---:|---:|
| NBA/NHL | ≤ 1c | 1,275 | 139 | +1.2 (0.9) | +0.7 | 28 |
| NBA/NHL | 2–4c | 2,957 | 205 | +0.1 (0.6) | −1.3 | 92 |
| NBA/NHL | **5c+** | 1,594 | 185 | **−0.3 (0.8)** | **−4.6** | **57 (3.6%)** |
| NCAAB | 5c+ | 3,936 | 626 | +1.0 (0.6) | −5.8 | 370 (9.4%) |

By width at the last quote (NBA/NHL): ≤ 1c −0.1 (0.6), 2–4c +1.0 (0.5), 5c+ −1.1 (2.4) against the mid. Against the ask the figures are −0.6, −0.3 and −4.3.

**The mid is calibrated at every width. The ask overstates by about the half-spread. Wide early books almost always tighten.** So a wide leg at build should be re-quoted, not swapped. Swapping it gives up a leg whose true probability was fine.

### 3.5 T4 — Build lead time and swap workload [M]

NBA/NHL legs at 90c+ at build:

| First quote at | Legs | Games | Fell below 90 by tip | Fell ≥ 1.5c | Mean abs move | Hit − build mid (SE) | Hit − last mid (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≤ 8 h | 1,131 | 151 | **7.7%** | 11.0% | 0.96c | +0.1 (0.9) | +0.2 (0.8) |
| 8–12 h | 1,082 | 136 | **16.7%** | 26.9% | 1.43c | +0.5 (0.7) | +1.1 (0.7) |
| 12 h+ | 939 | 48 | **13.5%** | 19.6% | 1.38c | −1.6 (1.0) | −1.4 (1.0) |

- A ticket built 8–12 h out should expect about 1 in 6 of its 90c legs to fail the floor at a near-tip re-read, against about 1 in 13 inside 8 h.
- That is the cost of building early, alongside CLA-679's hidden-spread cost. It argues for a bench of replacements, not for a veto, since accuracy at the current mid is unchanged.
- The 12 h+ cell is 48 games only. Its −1.4 pp is not significant.

### 3.6 T5 — Today's pool through the time layer [M]

Pool generated 08:26:23 PT Dec 28. Leads are computed from `start_utc` at the generation time. The first failing gate is shown, in order: NCAAB → *PROT < 96c → untrusted clock → > 12 h → < 10 min → bid → width ≥ 5c → floor 90 on p_use → anchor hidden > 0.025 → κ > 0.25 for non-anchors.

| First failing gate | Legs |
|---|---:|
| G0c *PROT YES ask < 96c | 132 |
| R5 clock untrusted | 37 |
| FLOOR 90 (p_use = min(mid, model_p)) | 17 |
| V1 κ > 0.25 (standard legs) | 9 |
| C over 12 h | 7 |
| W width ≥ 5c | 6 |
| R6 anchor hidden > 0.025 | 4 |
| **PASS** | **25** (22 standard, 3 anchors) |

- **Clock.**
  - All 37 untrusted legs carry `start_source = kalshi_occurrence_datetime(unreliable)`: 16 spread NO, 12 team total NO and 9 team total YES.
  - All are Dec 29 games: 11 NHL games and Oklahoma State–Clemson. **None of their 12 game keys has a trusted start anywhere in the pool**, so none can be resolved. They would also fail the 12 h rule.
  - The other 200 legs are Odds API commence times. On the 08:10 build, the trusted legs sat at leads of 2 h (7), 5–11 h (185) and 26–33 h (7).
- **The 22 passing standard legs** are spreads NO, team totals and one NFL tail total: NBA 9, NHL 6, NFL 3 and NCAAF 4. Asks run 91–97c, κ 0.058–0.206 (median 0.128), p_use 0.905–0.965.
- **Price product.** All 22 give 3.1x (H 0.138, Π p_use 0.278). With ≤ 2 per game, ranked by κ: 18 legs, 2.7x, H 0.117.
- **Rung reach.** None. At this pool's prices a 100x rung would need about 90 legs at 95c, or 44 at 90c (§4.4).

### 3.7 T6 — Anchor cost [M]

*PROT YES legs at 96c+ that have a bid, width < 5c, p_use ≥ 0.90 and a trusted clock:

| Anchor | Ask | Width | p_use | Hidden ln(ask/p_use) | A1 (≤ 0.025) |
|---|---:|---:|---:|---:|---|
| Barrett rebounds 2+ (TOR) | 0.98 | 3c | 0.965 | 0.0154 | pass |
| Bridges rebounds 2+ (PHX) | 0.98 | 3c | 0.965 | 0.0154 | pass |
| Williamson rebounds 2+ (NOP) | 0.96 | 4c | 0.940 | 0.0211 | pass |
| Ighodaro rebounds 2+ (PHX) | 0.96 | 4c | 0.927 (model) | 0.0345 | SWAP |
| White assists 2+ (BOS) | 0.96 | 3c | 0.926 (model) | 0.0365 | SWAP |
| Jokic assists (DEN, rung 4) | 0.99 | 4c | 0.940 (model) | **0.0515** | SWAP |
| Edeborg assists 2+ (GSW) | 0.97 | 4c | 0.909 (model) | 0.0651 | SWAP |

- **The seven anchors together give 1.2x for H 0.240.** That is two-thirds of the whole ticket budget, spent on 1.2x.
- The four failures are model-capped: `model_p` sits 2–6 pp under the mid, and p_use takes the minimum (CLA-693 [V]).
- Nine more *PROT ≥ 96c legs fail on width ≥ 5c (McDaniels, Murray, Booker, Fears, Likely at 8c, Podziemski assists at 6c) or on p_use < 0.90 (Podziemski rebounds, Bassey, Quickley).
- The A1 threshold of 2.5% [H] sits just above CLA-679's in-window *PROT hidden spread of 1.7–2.0%.

### 3.8 T3 — Dabble 16: draft early or finalize late [M]

For each slate, a 16-leg slip was ranked by mid with ≤ 2 legs per game, one leg per player (tracker ticker stem), width ≤ 5c (the proxy let 5c books in; the rule set uses < 5c) and bid ≥ 30c. It was built twice: once from first-quote mids ("F") and once from last-quote mids ("L"). Hit is scored on the actual outcome, and the expected count uses the last mids.

| Variant | Slates | F misses / expected | F perfect | L misses / expected | L perfect | Σ P(perfect) F / L | Mean overlap |
|---|---:|---|---:|---|---:|---|---:|
| NBA/NHL, both sides | 12 | 9 / 8.1 | 7 | 11 / 7.0 | 3 | 6.14 / 6.71 | 9.1 of 16 |
| NBA/NHL, YES only | 6 | 6 / 5.9 | 1 | 6 / 5.3 | 2 | 2.20 / 2.44 | 11.5 |
| Core-3 incl. NCAAB (research only) | 17 | 10 / 9.4 | 9 | 9 / 6.2 | 8 | 9.84 / 11.81 | 5.2 |

- **Too few slates to choose.** Realized perfect slips favour F (7 vs 3), and expected perfect slips favour L by 9–20%. With one miss per slip on average, the difference is within noise.
- The leg-level evidence (§3.1–3.3) says the last mid is the calibrated one. So: draft early, finalize on re-read mids.
- This proxy uses Kalshi mids. Dabble's own lines and payouts differ [V CLA-717 §3.5].

---

## 4. Leg-selection rule set `lsr725_v1` (shadow)

It layers on `lsr717_v1` (G0a–G7, V1–V4, CAP-G, CAP-L) and on `cla679.rfq_live_gate.v2`. Only additions and changes are listed.

### 4.1 Feature definitions

| Feature | Definition | Source |
|---|---|---|
| `mid_build` | (side ask + side bid) ÷ 2 when the leg entered the candidate list | pool at build |
| `mid_now` | (side ask + side bid) ÷ 2 from the ≤ 15 s re-read GET | placer re-read (CLA-679 R layer) |
| `move_c` | 100 × (`mid_now` − `mid_build`), rounded to 6 dp | — |
| `p_use` | min(`mid_now`, `model_p` if `prob_source == "model"`) | CLA-693 [V]; **always from `mid_now`** |
| `width_now_c` | round(100 × (ask − bid), 6) at the re-read | — |
| `hidden` | ln(ask ÷ `p_use`) | CLA-679 |
| `κ` | `hidden` ÷ (−ln ask) | CLA-717 |
| `lead_build_min`, `lead_now_min` | trusted start − build time, and − now | trusted clock only (CLA-679 C layer) |
| `start_trusted` | `start_source ∈ {odds_api_commence, tracker_tip, espn}`, or resolved from a trusted source for the same `game_key` | CLA-679 §3.5 |
| `is_anchor` | *PROT YES, ask ≥ 0.96, the `prot_` leg type | standing orders; CLA-693 D2 |

### 4.2 Leg rules

| ID | Rule | Kalshi | Dabble | Evidence | Class |
|---|---|---|---|---|---|
| **R1** | Floor, κ, `hidden` and the A1 cap are evaluated on `p_use` from `mid_now`. If `p_use < floor` at the re-read → **SWAP** to a different player or game at ≥ floor (never a tighter rung on the same player) | yes | yes | §3.1–3.3: fallers hit 88.9% vs 93.3%; WF +0.44 pp, t 1.4 | integrity |
| **R2** | No momentum or reversion term: β = 0. A rise is never a boost; a fall is never penalized beyond the new mid | yes | yes | §3.3 β ≈ 0, Brier unchanged | integrity |
| **R3** | Width ≥ 5c at build → keep as a candidate with `REQUOTE_WIDTH`. BLOCK only if `width_now_c ≥ 5` at the re-read | yes | yes (rank last) | §3.4: hit − mid −0.3 pp at 5c+; 96% tighten | cost |
| **R4** | Bench size: build at `lead_build_min > 480` → candidate list ≥ 1.2 × legs needed; otherwise ≥ 1.1 × | yes | yes (≥ 18 candidates for 16) | §3.5: 16.7% / 13.5% vs 7.7% lose the floor | operational |
| **R5** | `start_trusted == false` after resolution → leg not selectable (`NOT_EVALUATED_CLOCK`). Never infer phase from the pool's `phase` field | yes | yes | §3.6: 37 of 237 today; CLA-649/679 | integrity |
| **R6 (A1)** | Anchor (`is_anchor`) exempt from V1 only if `hidden ≤ 0.025`. Otherwise **SWAP** to a different player's anchor. If none qualifies, the ticket has no anchor; it never drops to a tighter rung | yes | n/a (Dabble has no PROT) | §3.7: 3 of 7 pass; Jokic 5.2% | cost |
| **R7** | Anchor timing: finalize anchors at T−3 h to T−1 h (trusted clock) when possible. Protected books at 8–12 h ran 16–22% 5c+ wide on D28_CONV [V], against 9.5% at 1–3 h on Dec 27 [V] | yes | n/a | CLA-679 §3.1 [V] | cost |
| **R8** | Same-game margin pair: at most one spread leg per game (an opposite-side spread NO pair counts as both sides of the margin, as V2 does for totals) | yes | yes | [H] extension of CLA-717 V2 | exposure |
| **R9** | NCAAB: off Kalshi (G0a). If Blaine ever allows NCAAB on Dabble, also require \|`move_c`\| < 2 | BLOCK | default BLOCK | §3.1–3.2: NCAAB fallers −3.6 / −5.9 pp vs last mid | standing order |
| **R10** | Steam: none of these rules uses a book-steam level. Steam enters only through R1, via `mid_now`. CLA-679's S-layer REQUOTE stays when an unabsorbed read exists (none on disk today) | — | — | §3.3; CLA-679 §3.6 | — |

### 4.3 Exposure caps (unchanged from CLA-717 unless stated)

- **V2:** never both sides of a game total. **R8** adds the same for spreads.
- **V3:** one leg per player per ticket. If the safer rung is capped, switch player.
- **CAP-G:** ≤ 2 legs per game on Kalshi rungs and on Dabble (≤ 4 on light nights, which is inert on accuracy [V CLA-717]).
- **Hidden budget:** H = Σ `hidden` ≤ 0.357 per ticket (CLA-679), computed on `mid_now`.

### 4.4 Rung construction and feasibility (Kalshi protected combos)

Legs needed to reach a posted multiple M at average ask a: n = ln M ÷ (−ln a).

| Average ask | 100x | 250x | 500x | 1000x |
|---|---:|---:|---:|---:|
| 0.95 | 90 | 108 | 121 | 135 |
| 0.92 | 55 | 66 | 75 | 83 |
| 0.90 | 44 | 52 | 59 | 66 |
| 0.85 | 28 | 34 | 38 | 43 |

Maximum mean κ under the budget: 0.357 ÷ ln M = **0.078 (100x), 0.065 (250x), 0.057 (500x), 0.052 (1000x)**.

- Today's clean legs have median κ about 0.13. **Even with unlimited supply, a 90c+ ticket at today's books can't reach 100x within budget.**
- If the mid is calibrated, a ticket's true win probability is about **e^(−H) ÷ M_posted**. At 100x with the budget fully used, that is 0.70%; at 1000x, 0.070%.

```
for M in (100, 250, 500, 1000):
    supply = [leg for leg in candidates if passes_all(leg, now)]          # R1-R9 + lsr717 gates
    anchors = [l for l in supply if l.is_anchor and l.hidden <= 0.025]
    ticket = anchors[:A_MAX]                                              # A_MAX = 4 [H]
    for leg in sorted(supply - anchors, key=(kappa, -p_use)):
        if caps_ok(ticket + [leg]) and H(ticket + [leg]) <= 0.357:
            ticket.append(leg)
        if sum(-ln(ask)) >= ln(M / q_expected): break                     # q from CLA-717/679 RFQ ratio, default 1.0
    if sum(-ln(ask)) < ln(M / q_expected): emit NOT_BUILT_clean_supply(M); continue
    re-read every leg <= 15 s before accept -> apply R1/R3/R5 -> SWAP from bench (R4) -> recheck H and caps
```

### 4.5 Dabble 16 construction

1. Candidates are the lsr717 Dabble column plus R1–R5, R8 and R9. Rank by `p_use` from `mid_now`. A 5c+ width at the re-read ranks last.
2. Apply V2/V3/R8 and ≤ 2 per game. **Take exactly 16.** If fewer than 16 qualify, produce no slip (CLA-717).
3. Timing: draft whenever convenient. Finalize on re-read mids. On NHL slates, finalize after the ~2:30 PM PT goalie and injury reports.
4. Blaine places Dabble slips himself. This produces a list only.

---

## 5. Worked examples (today's 08:26 PT pool; placement-time fields only)

1. **100x rung → `NOT_BUILT_clean_supply`.**
   - Clean supply is 22 standard legs at 3.1x, plus 3 A1 anchors: 25 legs at 3.4x (H 0.19).
   - With ≤ 2 per game the standard legs give 18 legs at 2.7x (H 0.117). The anchors add at most 0.08 of log-multiple before game caps.
   - 100x needs about 30 times more multiplier than exists. The builder must not fill the gap with *PROT < 96c legs (132 in the pool) or untrusted-clock legs (37).
   - The same holds for 250x, 500x and 1000x. Report the shortfall to Blaine; don't place.
2. **R1 re-read swap: standard leg.**
   - Suppose `KXNHLTEAMTOTAL-26DEC28VGKMIN-VGK6` NO was taken at build at 0.94/0.92 (mid 0.93, κ 0.173). At the re-read it shows 0.90/0.88 (mid 0.89).
   - p_use 0.89 < 0.90 → **SWAP** to another game's leg from the bench, for example `KXNHLSPREAD-26DEC28TBCAR-TB3` NO at 0.91/0.90 (κ 0.058).
   - Don't move to a looser VGK line on the same team total. Don't average the two mids either; R2 says β = 0.
   - Evidence: NBA/NHL legs that lose the 90 floor by tip hit 88.9%, against 93.3% for legs that keep it (§3.2).
3. **R1 re-read swap: anchor.**
   - Barrett rebounds 2+ *PROT is taken at 0.98/0.95. If the re-read shows 0.95/0.92, the ask is now under 0.96, so G0c **SWAPs** it.
   - The replacement must be **a different player's** *PROT ≥ 96c floor that passes A1, for example Bridges rebounds 2+ at 0.98/0.95. Never Barrett's own lower rung.
4. **R3 wide book at build.** McDaniels rebounds 2+ *PROT is 0.99/0.94 (5c) at T−11.2 h. Keep it on the bench with `REQUOTE_WIDTH`. Re-quote at T−3 h to T−1 h (R7). Only 3.6% of 5c+ standard books are still wide at tip (§3.4); Protected-book tightening is [V] from Dec 27.
5. **R6 anchor cap.**
   - Jokic assists *PROT: ask 0.99, mid 0.97, model 0.9403, so p_use 0.9403 and hidden 0.0515.
   - It supplies ln(1/0.99) = 0.010 of log-multiple for 0.0515 of the 0.357 budget (κ 5.1).
   - **SWAP** to Barrett or Bridges rebounds (hidden 0.0154).
6. **R5 untrusted clock.** `KXNHLTEAMTOTAL-26DEC29TORANA-*` records a start of 2026-12-30T06:00Z from the Kalshi fallback. No trusted start exists for game `26DEC29TORANA`, so the leg isn't selectable today (`NOT_EVALUATED_CLOCK`). It would also be more than 12 h out.
7. **R8 margin pair.**
   - A Dabble-style top-16 from today's clean legs (p_use ≥ 0.92, ≤ 2 per game) includes both `KXNBASPREAD-26DEC28CLEBOS-CLE17` NO (0.975) and `…-BOS36` NO (0.965). Those are opposite sides of one margin.
   - R8 keeps CLE17 and refills from the bench.
   - That 16-leg draft priced at Π p_use 0.577 with 0.54 expected misses. It held NBA 8, NCAAF 4, NFL 2 and NHL 2 legs, minimum p_use 0.95.
   - Its two NHL legs (VAN 6 NO, TB 6 NO) mean finalizing after 2:30 PM PT. These are Kalshi lines; Dabble may not offer them.
8. **Stakes, in dollars.** A $5.00 100x ticket built at the budget limit (H 0.357) and filled at 100x has expected value $5.00 × 100 × 0.0070 = **$3.50** before the fee, a loss of about $1.50. Adding the 6.4–6.5% fee [V CLA-679] takes it to about $3.27 per $5.00 all-in. That is why H, not the rung, sets the economics.

---

## 6. Shadow-output schema (`cla725.leg_select.v1`)

One JSON line per candidate leg at each re-read, beside CLA-679's ticket row. It never gates until promoted.

```json
{
  "schema": "cla725.leg_select.v1", "mode": "shadow", "promotes": false,
  "as_of_utc": "2026-12-28T16:26:23Z", "slate_date": "2026-12-28", "venue": "kalshi",
  "ticket_id": null, "rung_target": 100,
  "ticker": "KXNBAASTPROT-26DEC28MINDEN-DENNJOKIC15-4", "side": "yes", "sport": "NBA",
  "game_key": "26DEC28MINDEN", "player": "DENNJOKIC", "leg_type": "prot_yes_floor", "is_anchor": true,
  "start_utc": "2026-12-29T03:40:00Z", "start_source": "odds_api_commence", "start_trusted": true,
  "lead_build_min": 673, "lead_now_min": 673,
  "ask": 0.99, "bid": 0.95, "width_now_c": 4, "mid_build": 0.97, "mid_now": 0.97, "move_c": 0.0,
  "model_p": 0.9403, "p_use": 0.9403, "hidden": 0.0515, "kappa": 5.12,
  "rules": {"R1": "PASS", "R3": "PASS", "R4": "BENCH_1.2", "R5": "PASS", "R6": "SWAP", "R7": "WARN_EARLY_ANCHOR", "R8": "PASS", "R9": "n/a"},
  "verdict": "SWAP", "swap_constraint": "different player, *PROT YES >= 0.96, hidden <= 0.025",
  "ticket_context": {"H_running": null, "rung_feasible": false, "shortfall_log": 3.5}
}
```

The ticket-level row adds `rung_status ∈ {BUILT, NOT_BUILT_clean_supply}`, `supply_mult`, `H`, `n_swaps_R1`, `bench_used` and `anchors_failed_A1`.

---

## 7. Prototype

`CLA-725_scripts/lsr725_selector.py` is a stdlib-only set of pure functions: `p_use`, `leg_rules`, `select_rung` and `select_dabble16`. It implements §4 and carries a `--self-check` that asserts the §3.7 anchor numbers and the §4.4 leg counts. **It has not been run**, because python needed approval in this runner. Run `python3 lsr725_selector.py --self-check` from that folder before any use. Every number in this report came from the inline jq programs in `CLA-725_scripts/README.md`.

---

## 8. Impact on each priority

| Area | Finding | Rule |
|---|---|---|
| Protected star floors | Anchors cost 1.5–6.5% hidden each; today only 3 of 16 *PROT ≥ 96c legs are usable | R6 A1 ≤ 0.025; R7 finalize at T−3 h to T−1 h; SWAP player, never rung |
| Right-tail breakouts | Not tested. The tracker has no breakout ladders here, and they are not a live class | log only |
| Tail-total / spread boosters | They supply all of today's clean multiplier: 22 legs, 3.1x | R1, R3 and R8; κ ordering (CLA-717) |
| Dabble 16 | Early vs late is unresolved (12 slates) | Finalize on `mid_now`; NHL after 2:30 PM PT; exactly 16 |
| Multiplier efficiency | 100x+ is infeasible within the budget at today's κ | R7 / §4.4 feasibility check; `NOT_BUILT_clean_supply` |
| Pre-bet / post-mortem | Fallers, wide-at-build and untrusted clocks are now tagged per leg | New post-mortem tags: `FELL_BELOW_FLOOR_AT_REREAD`, `WIDE_AT_BUILD_TIGHTENED`, `ANCHOR_HIDDEN_CAP`, `CLOCK_UNRESOLVED`, `MARGIN_PAIR` |

---

## 9. Promotion criteria

1. Blaine sees it and says yes. No live code changes before that.
2. **Integrity rules (R1, R2, R5)** use the calibrated price and refuse on unknowns. They need Blaine's yes, plus a shadow log showing that the placer's re-read covers every leg. They need no t-stat. R1's accuracy claim stays at t 1.4 until forward data says otherwise.
3. **Cost rules (R3, R6, R7, §4.4)** need CLA-679 E1′/E8-style RFQ evidence on ln(quote ÷ Π anchor) at t ≥ 3, plus a paper test on single contracts. Hit-rate evidence isn't required: §3.4 shows width doesn't change accuracy at the mid.
4. **R4 bench sizing** is operational. Promote it once the shadow log shows observed swap rates within ±5 pp of §3.5 over 10+ slates.
5. **R8** needs nothing beyond Blaine's yes. It only removes legs.
6. **Forward test for R1** (pre-registered): the first 10 core-6 slates after approval. Log every leg's `mid_build`, `mid_now` and outcome. Promote R1 from integrity to alpha only if fallers under-hit stayers by ≥ 3 pp at forward t ≥ 3.
7. No rule may force a tighter rung, drop *PROT, turn off Protected Picks, admit NCAAB to Kalshi, or change Dabble's 16-leg count. Dec 27+ results stay sealed. One untouched holdout is kept.

## 10. Multiple-testing ledger (this brief)

Seven families, 44 cells. All are in `CLA-725_scripts/multiple_testing_ledger.jsonl`.

| Family | Cells | Best \|z\| | Status |
|---|---:|---:|---|
| T1 move buckets × group | 10 | 1.7 (NCAAB down 2–4c vs last mid) | calibration confirmed; no selector |
| T1b floor class × group (+ 4 half cells) | 12 | 1.8 (NCAAB fell below 90) | integrity rule R1 |
| WF re-read rule | 2 | 1.4 | below t 3 |
| WF β | 2 | — | null (β ≈ 0) |
| T2 width at build / at last | 12 | 2.0 (NCAAB ≤ 1c at build, n 66, positive) | price, not accuracy |
| T4 lead | 3 | 1.6 | operational only |
| T3 Dabble timing | 3 variants | — | inconclusive |

## 11. Not verified

- *PROT-book drift and width by lead on more than Dec 26–28 placement legs. The tracker has no *PROT series, and R7 rests on CLA-679's [V] rows.
- NFL, NCAAF and MLB drift. They have no graded tracker rows, so R1–R4 are extrapolated to them from NBA/NHL.
- Whether the placer's re-read refreshes `model_p`. If it doesn't, p_use can stay model-capped at a stale value.
- Dabble's own line availability for the example legs.
- Who authorized the post-override live tickets (CLA-679 §12). Unchanged.

## 12. Files

All in `research/claude_architect/reports/CLA-725_scripts/`:

- `legs725.jsonl`: 12,928 first/last-quote legs, Dec 3–26, with outcomes, all pre-holdout.
- `README.md`: every jq program used, with inputs and check values.
- `lsr725_selector.py`: the prototype (unexecuted).
- `multiple_testing_ledger.jsonl`.
