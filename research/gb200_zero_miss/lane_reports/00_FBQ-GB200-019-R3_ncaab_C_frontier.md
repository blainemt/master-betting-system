# GB200-019-R3 — NCAAB C_frontier (Refill Pass 3)

**Lane:** NCAAB only (never pooled with other sports)
**Date:** 2026-12-30
**Work dir:** `research/freebuff_runs/gb200_019_r3_work/`
**Frozen-manifest SHA256:** `2b099669737799e216666e88ec002c3c5b3bc7e6ba62a6164ae67cb7fb0aaf78`
**Holdout scored once:** real 2026-12-29 (1 slate); model-priced U3 2026-12-28/29 (2 dates). No post-holdout tuning.

---

## 1. Summary

- **971 NEW variants** were tested on discovery data only (R1: 698, R2: 1,082; R3: 971; cumulative 2,751 in this lane). Families: `u3_ticket_r3` 338, `kal_ticket_r3` 323, `real_ticket_r3` 242, `real_leg_r3` 23, `u3_leg_r3` 23, `fs_ticket_r3` 22. Prior-rule and prior-ticket-spec collision checks ran with assertions: **0 collisions** against 1,433 prior rule/gate strings and against the R1/R2 `discovery_variants.csv` ticket specs.
- **No R3 variant passes multiplicity correction:** BH q≤0.10 = **0/971** in every family; Bonferroni p≤0.05 = **0/971**; global BH = 0; global Bonferroni = 0. The smallest discovery `p_cons` values are K3-027 0.0111 (q=1.0), K3-316 0.0118 (q=1.0), U3L-005 0.0261 (q=0.414), RL3-006 0.0360 (q=0.829), U3-240 0.0455 (q=1.0), FS3-019 0.1067 (q=0.959).
- **Frozen scoring (604 rules):** 558 tickets + 46 leg rules, scored once on untouched holdout:
  - Tickets: **0 CONFIRMED**, **240 NOT CONFIRMED**, **318 INCONCLUSIVE** (real 109 NC / 77 INC; U3 131 NC / 198 INC; Kalshi 0 NC / 35 INC; FS 0 NC / 8 INC).
  - Legs: **0 CONFIRMED**, **13 NOT CONFIRMED**, **33 INCONCLUSIVE** (real 9 NC / 14 INC; U3 4 NC / 19 INC).
- **Why no ticket CONFIRMED:** the holdout window has only one real slate (2026-12-29) and two U3 dates (12-28/29), so `hold_ticket_n` is at most 1–2 and cannot reach the pre-frozen requirement `n≥5`. Kalshi width/bid/qmin gates have no holdout proxy; `p_home` is absent from U3 holdout; FS has no 2026-12-28+ rows.
- **Priority (right side of 80%+ legs, 80–95% band):** no new verified side edge exists in R3. The only positive holdout leg cells with reasonable n are U3 0.92–0.95 (+1.72pp, n=229), U3 0.85–0.88 (+1.07pp, n=147), and real total 0.92–0.95 (+3.61pp, n=51, p=0.502), while **U3 0.90–0.92 is −6.91pp on holdout (n=128, p=0.064)**. This is a measured warning against treating the 90–92c U3 band as safe. R2's best discovery ticket (K2-346: w1, 0.90–0.93 band, k=3, P0 0.878, ~1.30x payout) remains BH-null and depends on tie order; the best new discovery Kalshi shape K3-027 (`w1_q30_60`, floor 0.90, k=2) is P0 0.953 at only 1.13x median payout and has no Kalshi holdout proxy.

---

## 2. Data and Method

- **NCAAB only.** Discovery rows strictly pre-2026-12-28:
  - Real Kalshi tickets: `real_distinct_legs.parquet` cbb, `is_holdout==0`: 680 legs; 637 pregame priced/hit legs over 15 dates (2026-11-03..12-21), 225 games; 491 legs in 0.80–0.95 (all rows, including 43 live) for leg rules.
  - Kalshi 85–95 universe: `kalshi_legs_85_95.csv.gz` NCAAB: 17,478 legs, 17,471 tickers, 179 dates, 3,012 games (2025-11-03..2026-12-23).
  - Model-priced shadow (U3): `oos_priced_legs.parquet` 0.80–0.95: 5,532 legs, 16 dates (2026-12-01..12-16), 517 games.
  - Real-vig book supporting set: `fs_parlay_legs.parquet` NCAAB ask≥0.85, all `book_game_contract`, fair<ask: 3,126 legs, 268 dates.
- **ET slate-date joins:** all dates come from pre-derived ET slate-date fields (`slate_date`/`placed_date`/`date`/`gd`); no UTC timestamp slicing was performed. No database was opened; only derived parquet/csv/json extracts were read.
- **Ticket shapes:** one ticket per slate date; top-k by price (or bottom-k where stated), one leg per game unless `max_per_game>1`; new **tiered anchor+rest** shapes (1 anchor from `[anchor_lo,anchor_hi)`, k−1 rest from `[rest_lo,rest_hi)`, distinct games); leg-level **new bands** and **new gates** (Kalshi: w1_q30, w1_q30_60, w1_ML/Spread/Total/notTotal/yes/no, w1_excl090_094, w1_ask91_93, excl090_094, ask91_93, ask_not090/094, ask095, bid_ge088, game_legs_ge3, game_fams_ge2/ge3; U3: ask exclusions, team/home/away side, p_home, delta_p, new abs_mm bins, min_games 8–9, game liquidity, spread home yes; real: not_moneyline_not_total, n_tickets ge3/eq2/le2, price exclusions, not_moneyline_yes/no). Details in `discovery_variants.csv` (971 rows, one per variant).
- **Multiplicity / clustering:** discovery ledger `discovery_ledger.jsonl`; BH q per family and global; Bonferroni per family and global. Ticket `p_cons = max(exact binomial, 2,000-resample date-block bootstrap p)`; leg `p = max(game-cluster t-test, exact binomial)`. Folds: real fixed 3 fold date blocks (F1≤12-03, F2≤12-08, F3 later), Kalshi/U3 date tertiles, FS season folds. Full robust tests are in `research/freebuff_runs/gb200_019_r3_work/discovery_out_v2/000/output/`.
- **Holdout:** manifest frozen and hashed before scoring; holdout rows only: real 263 legs / 49 games / 1 date (2026-12-29), 202 in 0.80–0.95; U3 885 legs / 79 games / 2 dates; `p_home` unavailable; no Kalshi or FS rows. Verdict rules were pre-committed in the manifest; ticket and leg proxies use matching gate/floor/band leg pools where no direct ticket rows exist. Kalshi proxies only for gates expressible in U3 holdout (ask/kind/team/game liquidity); width/bid/qmin gates are INCONCLUSIVE.
- **Held-out caution / guardrails:** FS rows are `book_game_contract` real-vig supporting only (fair<ask); no synthetic-ask ROI claims; no translated_main_fair claims; no maker-priced ROI/EDGE claim was made, so no maker fill simulator run was triggered. No bets, orders, recorders, live services, DB writes, or git commit/push were performed. No raw prediction dumps were created (only eval ledgers/CSVs); the report is a new untracked file (checked with `git ls-files --error-unmatch`, exit 1).

---

## 3. Candidate Filters (discovery → holdout)

**Columns:** discovery ticket n / hits / P0 / median payout (or leg n / hit / ask price / edge); fold stability `positive/valid`; holdout ticket n/hit, holdout matching leg pool n/hit/price/edge. “Holdout n/hit/price” is shown for the direct holdout ticket where available and the matching leg-pool proxy otherwise; a ticket cannot be CONFIRMED on 1–2 slates (rule requires holdout ticket n≥5).

### 3.1 Ticket shapes (top discovery candidates per family; full 558 frozen in `holdout_tickets.csv`)

| Sport | ID / rule | Discovery n / hit / price | Discovery payout (median) | Fold stable | Holdout n / hit / price | Holdout leg pool n / hit / price / edge | Verdict |
|---|---|---|---:|---|---|---|---|
| NCAAB | K3-027 Kalshi `w1_q30_60`, floor 0.90, k=2 | 107 / 102 / 0.9533 (implied 0.8834) | 1.132x | 3/3 | n/a (width/qmin unmapped) | n/a | INCONCLUSIVE |
| NCAAB | K3-316 Kalshi `w1_ask91_93`, tiered anchor 0.93 / rest 0.88–0.93, k=3 | 62 / 56 / 0.9032 (implied 0.7844) | 1.270x | 3/3 | n/a (width unmapped) | n/a | INCONCLUSIVE |
| NCAAB | K3-226 Kalshi `w1_excl090_094`, band 0.90–0.94, k=3 | 73 / 65 / 0.8904 (implied 0.7941) | 1.243x | 3/3 | n/a (width unmapped) | n/a | INCONCLUSIVE |
| NCAAB | K3-154 Kalshi `w1_ML`, floor 0.88, k=3 | 118 / 102 / 0.8644 (implied 0.8085) | 1.230x | 3/3 | n/a (width unmapped) | n/a | INCONCLUSIVE |
| NCAAB | U3-240 U3 `p_home≥0.90`, band 0.90–0.94, k=3 | 14 / 14 / 1.0000 (implied 0.8019) | 1.243x | 3/3 | 0 / n/a (`p_home` absent) | 0 / n/a | INCONCLUSIVE |
| NCAAB | U3-302 U3 `team_home`, tiered anchor 0.93 / rest 0.88–0.93, k=4 | 14 / 13 / 0.9286 (implied 0.7341) | 1.352x | 3/3 | 2 / 0 / 0.000 | 164 / 0.9085 / 0.9188 / −1.02pp | NOT CONFIRMED |
| NCAAB | U3-290 U3 `ask_excl090_094`, tiered anchor 0.93 / rest 0.88–0.93, k=4 | 14 / 13 / 0.9286 (implied 0.7398) | 1.352x | 3/3 | 2 / 0 / 0.000 | 389 / 0.9254 / 0.9167 / +0.88pp | NOT CONFIRMED |
| NCAAB | U3-268 U3 band 0.92–0.95, k=4 | 14 / 13 / 0.9286 (implied 0.7807) | 1.281x | 2/3 | 2 / 1 / 0.500 | 229 / 0.9476 / 0.9304 / +1.72pp | INCONCLUSIVE |
| NCAAB | R3-123 real all, band 0.89–0.91, k=3 | 8 / 8 / 1.0000 (implied 0.7270) | 1.372x | 3/3 | 1 / 1 / 1.000 | 42 / 0.8571 / 0.8990 / −4.19pp | NOT CONFIRMED |
| NCAAB | R3-133 real `not_moneyline`, band 0.89–0.91, k=3 | 7 / 7 / 1.0000 (implied 0.7267) | 1.372x | 3/3 | 1 / 1 / 1.000 | 42 / 0.8571 / 0.8990 / −4.19pp | NOT CONFIRMED |
| NCAAB | R3-221 real `n_tickets≥3`, tiered anchor 0.92 / rest 0.85–0.92, k=4 | 4 / 4 / 1.0000 (implied 0.6837) | 1.443x | 3/3 | 1 / 1 / 1.000 | 54 / 0.9444 / 0.9250 / +1.94pp | INCONCLUSIVE |
| NCAAB | R3-048 real `not_moneyline_yes`, floor 0.88, k=4 | 5 / 5 / 1.0000 (implied 0.7633) | 1.281x | 3/3 | 1 / 1 / 1.000 | 89 / 0.9775 / 0.9245 / +5.30pp | INCONCLUSIVE |
| NCAAB | FS3-019 FS all, floor 0.86, k=4 (supporting only) | 209 / 189 / 0.9043 (implied 0.8737) | 1.125x | 3/3 | no holdout rows | n/a | INCONCLUSIVE |

### 3.2 Leg-level candidate filters (`real_leg_r3`, `u3_leg_r3`; all 46 frozen in `holdout_legs.csv`)

| Sport | ID / rule | Discovery n / hit / price | Discovery edge | Fold stable | Holdout n / hit / price | Holdout edge | Verdict |
|---|---|---|---:|---|---|---|---|---|
| NCAAB | RL3-002 real `alt_spread` side=no, 0.90–0.92 | 25 / 1.0000 / 0.9036 | +9.64pp | 3/3 | 17 / 0.8824 / 0.9035 | −2.12pp | INCONCLUSIVE |
| NCAAB | RL3-003 real `alt_spread` side=no, 0.92–0.95 | 68 / 0.9559 / 0.9318 | +2.41pp | 3/3 | 22 / 0.8636 / 0.9295 | −6.59pp | NOT CONFIRMED |
| NCAAB | RL3-015 real `lead_h` null, 0.85–0.90 | 82 / 0.9146 / 0.8766 | +3.80pp | 3/3 | 22 / 0.7727 / 0.8695 | −9.68pp | NOT CONFIRMED |
| NCAAB | RL3-006 real `total` side=yes, 0.92–0.95 | 58 / 0.8103 / 0.9310 | −12.07pp | 0/2 | 27 / 0.9630 / 0.9241 | +3.89pp | NOT CONFIRMED |
| NCAAB | RL3-019 real price not in {0.90,0.94} | 381 / 0.8425 / 0.8810 | −3.85pp | 0/3 | 152 / 0.9013 / 0.8999 | +0.14pp | NOT CONFIRMED |
| NCAAB | RL3-018 real `lead_h` notnull, 0.90–0.95 | 190 / 0.9000 / 0.9233 | −2.33pp | 1/3 | 52 / 0.9231 / 0.9194 | +0.37pp | NOT CONFIRMED |
| NCAAB | U3L-014 U3 `kind=SPREAD`, home, YES | 266 / 0.9060 / 0.8805 | +2.56pp | 2/3 | 129 / 0.8915 / 0.8841 | +0.74pp | INCONCLUSIVE |
| NCAAB | U3L-005 U3 `p_home` 0.70–0.90 | 1624 / 0.8596 / 0.8872 | −2.76pp | 0/3 | 0 (p_home absent) | n/a | INCONCLUSIVE |
| NCAAB | U3L-008 U3 `delta_p≥0.02` | 1679 / 0.8821 / 0.8861 | −0.41pp | 2/3 | 243 / 0.8807 / 0.8777 | +0.30pp | NOT CONFIRMED |
| NCAAB | U3L-009 U3 `delta_p≤−0.02` | 1888 / 0.8506 / 0.8718 | −2.11pp | 1/3 | 326 / 0.9018 / 0.8775 | +2.43pp | NOT CONFIRMED |
| NCAAB | U3L-019 U3 `game_fams≥3` | 1362 / 0.8561 / 0.8859 | −2.99pp | 0/3 | 188 / 0.8936 / 0.8899 | +0.37pp | NOT CONFIRMED |
| NCAAB | U3L-012 U3 `abs_mm≥25` | 625 / 0.8592 / 0.8861 | −2.69pp | 0/3 | 357 / 0.8880 / 0.8807 | +0.73pp | NOT CONFIRMED |
| NCAAB | U3L-003 U3 `p_home` 0.30–0.50 | 708 / 0.9025 / 0.8859 | +1.67pp | 2/3 | 0 (p_home absent) | n/a | INCONCLUSIVE |

Full 971-row discovery variant table and all 604 frozen holdout rows are in the work directory; no candidate was added or tuned after holdout was opened.

---

## 4. Red-Team — Earlier Candidates and Ledgers (discovery-only; not new variants)

**RT1 — R2 K2-346 (Kalshi width ≤1c rounded, band 0.90–0.93, k=3):**
- Reproduced exactly: n=74 tickets, 65 hits, P0=0.8784, mean implied=0.7687, edge=+10.97c, median payout 1.298x.
- Underlying leg pool: 1,215 legs / 835 games, hit 0.9177 vs ask 0.9098 (+0.79pp); mid 0.9048 (+1.29pp); bid 0.8998 (+1.79pp). By season: 2025-26 n=378 edge vs ask +2.36pp; 2026-27 n=837 edge vs ask **+0.08pp** (hit 0.9104 vs ask 0.9095). Ticket P0 by season: 2025-26 0.906 (n=32), 2026-27 0.857 (n=42).
- By family: ML +1.17pp (n=499), Spread +1.01pp (n=272), Total +0.23pp (n=444). By exact ask in-pool: 0.90 n=430 hit 0.8930 **below ask** (−0.70pp); 0.91 n=382 hit 0.9398 (+2.98pp); 0.92 n=403 hit 0.9231 (+0.31pp).
- **Tie-break fragility:** with 200 random tie orders among equal-price legs, P0 mean 0.8589 (range 0.7973–0.9324), edge mean +9.01c (range +2.86c–+16.37c); all 200 edges positive, but exact-binomial p≤0.05 in only 51.5% (median p=0.0289). Leave-one-date-out P0 range 0.8767–0.8904; top-hit date 2025-11-03 contributes only 1.54% of hits; removing it gives P0 0.8767/+10.78c.
- Verdict: R2 BH q=1.0; width gate has no holdout proxy (R2 holdout INCONCLUSIVE). Treat as unconfirmed and tie-sensitive; the positive edge is concentrated in 2025-26, not the current season.

**RT2 — R2 RT2-021 (real `not_moneyline`, floor 0.88, k=4):**
- Ticket: n=10, 9 hits, P0=0.900, implied 0.7862, edge +11.38c, median payout 1.288x; LOSO P0 0.889–1.000; 10 dates.
- **Underlying discovery leg pool is negative:** gate `mtype2 != moneyline` and price≥0.88 gives n=314 / 177 games, hit 0.8981 vs price 0.9155 = **−1.74pp** (p=0.379). The positive ticket edge is a top-k selection artifact, not broad leg edge. R2 holdout reported ticket 1/1 and pool n=188 hit 0.9309 vs 0.9209 (+0.99pp) → INCONCLUSIVE. No confirmation.

**RT3 — R2 U3 100% cells:**
- U3T-224 (all, band 0.90–0.93, k=3): n=14, 14/14, implied 0.7787, edge +22.13c, median payout 1.284x; dates 2026-12-01..12-14.
- U3T-076 (`cgap≥0`, floor 0.88, k=4): n=14, 14/14, implied 0.8031, edge +19.69c, median payout 1.228x.
- Small n (14) with every date present; R2 holdout scored both NOT CONFIRMED: holdout ticket 2/0.500 each; leg pools n=197 −2.70pp and n=154 −4.62pp. This remains the clearest small-sample mirage warning.

**RT4 — R2 RL2-002 (`alt_spread`, side=no, 0.90–0.95):**
- Discovery: n=93 / 85 games, hit 0.9677 vs price 0.9242 = +4.35pp; game-cluster p=0.0215 but exact binomial p=0.1427 (p_cons=0.1427); folds F1 +3.13pp (n=23), F2 +5.09pp (n=46), F3 +4.12pp (n=24); 7 dates, all positive (+1.0pp to +8.0pp).
- R2 holdout: n=39, hit 0.872 vs price 0.918 = **−4.64pp** → NOT CONFIRMED. The R3 finer split shows why: 0.90–0.92 discovery 25/25 (+9.64pp) but holdout n=17 −2.12pp; 0.92–0.95 discovery n=68 +2.41pp but holdout n=22 −6.59pp (NOT CONFIRMED).

**RT5 — width-audit check:** In R3 Kalshi data, `ask-bid` raw versus rounded width counts are identical for ≤1c (4,644 both) and ≤2c (9,067 both); R2's float/rounding fix holds. No width-overcount defect is present in R3 gates.

**Sweep-ledger review (prior GB-200 outputs):** Reviewed NCAAB sweep summaries T1–T7 (~4,028 summary files, ~1.02M nested variant rows) and prior lane sweep ledgers. T1 candidate cells are mostly `pband=[0.99,1.01)` (outside the 80–95% band); T2 frontier is dominated by `floor=0.950|k=1..` (near-certain but ~1.03–1.05x payout, not the meaningful-payout target); T4 is live late-lead state; T6 top cells are `floor=0.85|b2b=unk`; T7 calibration-method gains are tiny. These were not propagated as new variants because they are either outside the 80–95% band, previously tested, or duplicate nested sweep cells; R3 instead targeted untested gate/band/tiered shapes and red-teamed the earlier candidates above.

---

## 5. Holdout Calibration (descriptive, holdout only, no selection)

**Real Kalshi tickets — holdout band × mtype2 (2026-12-29, band 0.80–0.95 = 202 legs):**

| Price band | mtype2 | n | hit | price | edge | games |
|---|---|---:|---:|---:|---:|---:|
| 0.80–0.85 | spread | 19 | 0.7368 | 0.8205 | −8.37pp | 19 |
| 0.85–0.88 | alt_spread | 12 | 0.6667 | 0.8583 | −19.17pp | 12 |
| 0.88–0.90 | alt_spread | 9 | 0.8889 | 0.8844 | +0.44pp | 9 |
| 0.90–0.92 | alt_spread | 21 | 0.9048 | 0.9048 | 0.00pp | 21 |
| 0.90–0.92 | total | 47 | 0.9149 | 0.9043 | +1.06pp | 33 |
| 0.92–0.95 | alt_spread | 37 | 0.9189 | 0.9295 | −1.05pp | 30 |
| 0.92–0.95 | total | 51 | 0.9608 | 0.9247 | +3.61pp | 35 |

(Tiny cells omitted: 0.80–0.85 moneyline n=1; 0.85–0.88 moneyline n=1; 0.90–0.92 moneyline n=2; 0.92–0.95 moneyline n=2.)

**Model-priced U3 (2 dates, 885 band legs):**

| Price band | n | games | hit | price | edge |
|---|---:|---:|---:|---:|---:|
| 0.80–0.85 | 206 | 78 | 0.8155 | 0.8197 | −0.42pp |
| 0.85–0.88 | 147 | 73 | 0.8707 | 0.8601 | +1.07pp |
| 0.88–0.90 | 103 | 62 | 0.8738 | 0.8848 | −1.10pp |
| 0.90–0.92 | 128 | 67 | 0.8359 | 0.9050 | −6.91pp |
| 0.92–0.95 | 229 | 77 | 0.9476 | 0.9304 | +1.72pp |

Holdout calibration is descriptive and was not used to choose or tune any R3 rule.

---

## 6. Frontier and Priority Assessment (4:30 AM ladder)

- **Measured frontier (discovery, new R3 shapes):** higher leg count raises payout but lowers P0; top P0 shapes at meaningful payout (≥1.25x median) are K3-316 (k=3, 1.270x, P0 0.903 discovery), K3-226/K3-076/K3-228 (k=3, 1.243x, P0 0.890), U3-302/U3-290/U3-278 (k=4, 1.352x, P0 0.929, n=14), R3-221 (k=4, 1.443x, P0 1.000, n=4), R3-123/R3-133 (k=3, 1.372x, P0 1.000, n=7–8), and FS3-019 (k=4, 1.125x, P0 0.904, n=209). None survives BH/Bonferroni; the high-P0 rows with n≤15 are exactly the small-sample cells red-teamed above.
- **Right side of 80%+ legs:** R3 found no new confirmed side rule. The proposed real `alt_spread` side=no 0.92–0.95 and `lead_h` null 0.85–0.90 cells were refuted on holdout (−6.59pp and −9.68pp). U3 `spread home YES` held the same sign on holdout but only +0.74pp (n=129) and failed discovery q (q=0.645, folds 2/3). Treat all these as unconfirmed; do not deploy them as verified side edge.
- **Operational implication:** for the ladder, avoid over-weighting the U3 0.90–0.92 band (holdout −6.91pp), and do not treat the 0.80–0.90 real alt-spread cells as safe (holdout 0.85–0.88 alt_spread −19.17pp on n=12; overall real 0.88–0.95 cells are near zero: 0.88–0.90 +0.44pp, 0.90–0.92 ~0, 0.92–0.95 alt_spread −1.05pp). R2's K2-346 remains the only discovery ticket with >10c claimed edge, but it is current-season-flat (+0.08pp ask-edge in 2026-27) and tie-order sensitive.

---

## 7. Verdict Counts and Limitations

- **Discovery:** 971 variants; BH pass 0; Bonferroni pass 0. Per family: `u3_ticket_r3` 338 (min p 0.0455), `kal_ticket_r3` 323 (min p 0.0111), `real_ticket_r3` 242 (min p 0.0780), `real_leg_r3` 23 (min p 0.0360), `u3_leg_r3` 23 (min p 0.0261), `fs_ticket_r3` 22 (min p 0.1067).
- **Holdout:** 558 frozen tickets: 0 CONFIRMED / 240 NOT CONFIRMED / 318 INCONCLUSIVE. 46 frozen legs: 0 CONFIRMED / 13 NOT CONFIRMED / 33 INCONCLUSIVE.
- **NOT CONFIRMED tickets** are dominated by sign flips on holdout leg pools, all-miss holdout tickets, or both. **INCONCLUSIVE** results are mostly (a) Kalshi width/bid/qmin gates without holdout proxy, (b) U3 `p_home` rules without holdout field, (c) FS with no holdout rows, (d) holdout n<20 leg rules, or (e) ticket confirmation requiring holdout ticket n≥5.
- **Limitations:** single real holdout slate (2026-12-29) and two U3 dates; discovery real window is only 15 dates; U3 holdout has no `p_home` and no Kalshi quote width/bid/qmin; real holdout has no `cal_p`/`model_p` so real `cgap` leg rules are untestable; no FS holdout; model-priced U3 is shadow, not realised Kalshi fills; all results are research-only, not betting advice.
- **Artifacts:** `discovery_variants.csv`, `discovery_ledger.jsonl`, `discovery_summary.json`, `redteam.json`, `frozen_manifest.json` + `.sha256` in `research/freebuff_runs/gb200_019_r3_work/discovery_out_v2/000/output/`; `holdout_eval.json`, `holdout_tickets.csv`, `holdout_legs.csv`, `holdout_stdout.txt` in `research/freebuff_runs/gb200_019_r3_work/holdout_out/000/output/`; scripts in `research/freebuff_runs/gb200_019_r3_work/`.
