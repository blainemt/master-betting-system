# CLA-685 — Walk-forward validation: follow-through on CLA-657 (live and sharp-market integration, D. picks-site features), pass 2

Claude Architect, worker 6. Written December 28, 2026, from 7:11 AM PT. Research, spec and prototype only. I opened no SQLite database, edited no production code, sent no RFQ or order, and read no result for any game on or after December 27. Every outcome comes from extracts that end on December 26: tracker legs end Dec 26, and placed tickets are filtered to `ld ≤ 2026-12-26`, with legs ending Dec 25. Programs are in `CLA-685_scripts/README.md`. All of them are inline `jq`, because `python3` is refused in this runner.

Personas: **Devon** writes the revised spec (§6–§8). **Maya** red-teams it (§9). **Sora** writes the exploration note (§10).

---

## 1. Bottom line

CLA-657 concluded that the fresh Kalshi mid is the leg probability. It said card features (light, grade, injury status, no-history) should stay display-only, and it proposed process gates: G1 re-quote floor, G2 stale-discount label, G3 in-play block. CLA-657 tested on NBA tracker legs and NBA placed legs only. This pass adds three things: NHL and NCAAB tracker legs, all placed legs across NBA, NHL and NCAAB, and a **ticket-level dollar replay** of the gates on 263 real December tickets. It then scores CLA-657's own pre-registered promotion criteria.

1. **The fresh mid still wins. Every haircut on top of it is rejected walk-forward.** I tested three arms on 6,427 legs at 85c+ over 15 expanding-window test dates:
   - a linear drift slope;
   - an against-steam-only slope;
   - a shrunk offset on stale-discount legs.

   They move Brier by +0.35, +0.20 and −0.14 ×10⁻⁴, with date-clustered SEs of 0.26, 0.15 and 0.21. The stale screen mid is worse than the fresh mid by +2.64 ×10⁻⁴. **Verdict: REJECT any probability adjustment. Re-quote instead.**
2. **G2 (stale discount) replicates across sports, but on a small sample, and the fresh mid absorbs most of it.** All-sport tracker legs that were 90c+ at the screen and whose ask fell 3c or more below the screen mid:
   - 86 legs, hit **82.6%** against a screen mid of 92.3c: **−9.8 pp**, z −1.97;
   - same sign in both halves (H1 −6.6 pp on 50 legs, H2 −14.3 pp on 36);
   - against the fresh mid, −5.0 pp (SE 5.0);
   - 70 of the 86 fail a fresh 90c floor.

   On real placed legs the result splits by sport. NBA NO legs placed at a stale discount hit 79.7% against a 91.5c screen (74 legs, 28 games). NHL NO legs at a stale discount hit 90.1%, +2.1 pp vs their ask (101 legs, but only 19 games, all before Dec 15). **Verdict: keep G2 as a label plus re-quote (process gate). Reject it as a model feature.**
3. **G1 fails CLA-657's criterion 1 as written, and the placed legs show why the floor belongs on the fresh mid, not the ask.**
   - **Tracker replay.** Of the screened 90c+ legs, 325 (7.0%) are dropped at placement (fresh mid below 90c, or the book is gone). They hit 89.2% against a screen mid of 90.9c: −1.7 pp, z −0.88. In NBA, dropped legs hit their screen price (−0.1 pp), so the drop removes fairly priced legs that are now below the floor. It does not remove losers. In NCAAB the drop is −13.3 pp (49 legs, z −2.02). NCAAB is research-only for live tickets.
   - **Placed legs.** 220 placed legs had a ticket ask of 90c or more while the fresh tight mid was below 90c. These are legs the placer's ask floor let through. They hit **83.6% against an ask of 90.4c (−6.8 pp, SE 4.8)**, with the same sign in both halves. NBA YES legs in this group ran −15.2 pp (24 legs).
4. **G3 (block in-play) is the only gate with ticket-level dollar evidence.** 209 placed legs taken after tip hit 86.6% against an ask of 91.9c (−5.3 pp, SE 2.6, z −2.04). 14 of the 263 December tickets were placed with **every** leg in play. They staked $52.96 and returned $6.66. Skipping them moves December P&L from **−$331.71 to −$285.41 (+$46.30)** on $482.61 staked.
5. **On 40-leg tickets, leg gates barely move ticket win rate.** 160 tickets carried flagged legs (mean 7.9 flagged out of 43.1 legs). None of them won. Dropping the flagged legs would have rescued exactly one: a $1.00 ticket on Dec 17 whose post-drop payout is at most $12.00. Together, all the gates improve P&L by at most **+$58.30**, and $46.30 of that is the G3 skip. Per dropped flagged leg, the EV factor (mean ask ÷ realized hit) is 1.03–1.10. That is real, but it compounds only on short tickets.
6. **CLA-657's promotion criteria, scored on December data** (a pseudo-shadow, not the forward run they require):
   - **Criterion 1 (blocked legs at least 3 pp below the screen price, z ≤ −2):**
     - G1: fails (−1.7 pp, z −0.88).
     - G2: borderline (−9.8 pp, z −1.97).
     - G3, on placed legs against the ask: passes (z −2.04).
   - **Criterion 2 (KEEP legs calibrated to the fresh mid within ±1.5 pp):** pooled −0.0 pp (SE 0.4); H1 −1.1, H2 +0.5. **Passes** pooled and by half. NHL alone fails by half (−3.7 / +3.9 on about 100–200 legs).
   - **Criterion 3 (at most 10% of screened 90c+ legs lost):** 7.0% pooled. **Passes.** NBA H1 (10.1%) and NHL (10.5%) are marginal.
7. **Dabble 16:** the gates are inert. Over 19 all-sport slates, the top 16 by fresh mid (best leg per game) never included a stale-discount or against-steam leg: 0 of 304 picks. Hits were 297 against 294.4 expected, and 13 of 19 slates went 16/16. Ranking stays on the fresh mid. Note that 214 of the 304 picks were NCAAB legs, so this pool is not live-ticket eligible as-is.
8. **Protected floors and tail-total boosters stay untested for G1/G2.**
   - The tracker has no quote path for `*PROT` tickers: 0 of the 4,470 placed rows with quotes are `*PROT`, against 1,664 `*PROT` ticket-legs in `tl_lead`.
   - NCAAB total NO at 90c+ has 111 screen-pass legs (hit 91.0% vs mid 92.1c) and fewer than 10 discount legs.
   - NFL, NCAAF and MLB have no tracker quote path in these extracts.

**Overall verdict:**
- **REJECT** every probability adjustment: drift slope, against-only slope, discount offset, light, grade.
- **PROMOTE-ELIGIBLE, after a forward shadow and Blaine's yes:**
  - **G3** (skip all-in-play tickets and block in-play legs);
  - **G1′**, a re-specified G1: the leg floor applies to `min(ask, fresh tight mid)`, not the ask alone.
- **G2** stays a label and re-quote trigger.
- Nothing changes in live code. The research-only hold applies.

---

## 2. What this pass adds over CLA-657

| CLA-657 (pass 1) | This pass (CLA-685) |
|---|---|
| NBA tracker legs only (2,864 screened 90c+) | NBA + NHL + NCAAB tracker legs (4,631 screened 90c+), by class and half |
| One in-sample G2 cut (2c+ below the "worst" price) | Threshold sweep k = 1–8c by half (§4.5); walk-forward haircut arms (§4.2) |
| Placed NBA legs × phase × light | All placed legs (NBA, NHL, NCAAB) × G1/G2/G3 flags, by side |
| No ticket-level test | 263 December tickets: as-placed vs gated P&L in dollars (§4.4) |
| Promotion criteria stated | Criteria scored on December data by sport × half (§4.3) |
| NBA 16-pick replay (9 of 18 slates full) | All-sport 16-pick replay (19 of 19 slates full) with gate exclusions |

Overlap warning (Maya, §9): the NBA tracker rows here are a superset of CLA-657's. The NBA part of every tracker table is therefore **not** an independent replication. The new evidence is the NHL/NCAAB tracker rows, the placed-leg flags and the ticket replay.

---

## 3. Data and definitions

| Extract | Rows | Content | Source |
|---|---:|---|---|
| `e685.jsonl` | 32,356 | Tracker legs Dec 3–26: NBA 15,312, NCAAB 14,615, NHL 2,429. First (screen) and last pre-tip quote, outcome | `CLA-645_scripts/e645.jsonl` |
| `pl685.jsonl` | 4,470 | Placed ticket-legs Dec 3–25 with a tracker quote path: NBA 2,745, NCAAB 1,009, NHL 716. Ticket ask `a`, first tracked mid `mfirst`, last mid at or before placement `mnow` with age, `lead` = minutes from placement to tip | `CLA-641_scripts/pl_join.jsonl` |
| `tickets.jsonl` | 263 | December tickets: stake, payout (`contracts`, in dollars), legs, misses | `CLA-177_scripts/tl.jsonl` |
| `tickets_flags.jsonl` | 263 | Tickets × leg flags (all 263 tickets have full leg coverage in `tl_lead`) | join |

Definitions (identical to CLA-657 where it defined them):
- **Tight:** width (ask − bid) ≤ 5c and bid ≥ 30c. **Mid** = (ask + bid)/2. `m0` is the first pre-tip mid (the screen) and `m1` the last pre-tip mid (placement).
- **G2 stale discount (tracker):** screen tight with `m0` in [0.90, 0.99], and `round(100·a1) ≤ round(100·m0) − 3`.
- **G2 stale discount (placed):** pregame, at least one quote before placement, and `round(100·a) ≤ round(100·mfirst) − 3`. Here `a` is the ask recorded on the ticket.
- **G1 drop (tracker):** screened as above, then at placement the book is not tight (`DROP_BOOK`) or `m1 < 0.90` (`DROP_REQUOTE`).
- **G1_FLOOR (placed):** pregame, ticket ask ≥ 0.90, last quote within 60 minutes and tight, and `mnow < 0.90`. In other words, the ask cleared a 90c floor but the fresh mid did not.
- **LIVE (placed):** `lead < 0` (placed after the tracker tip time).
- **Halves:** H1 = Dec 3–14, H2 = Dec 15–26.
- **SE:** game-clustered (square root of the summed squared per-game residual sums, divided by n). Walk-forward SEs are clustered by date.

---

## 4. Results

### 4.1 G2 stale-discount buckets, all sports — `q1_g2_buckets_allsport.json`

Screen tight and 90–99c (4,631 legs). The table shows the decision a stale card would make at placement. Cells with fewer than 10 legs are omitted.

| Class | Bucket | n | Games | Hit | Screen mid | Fresh mid | y − m0 (SE) | y − m1 (SE) | Fail fresh 90c |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **ALL** | pass (ask > screen − 1c) | 4,023 | 630 | 0.940 | 0.937 | 0.940 | +0.3 (0.4) | +0.1 (0.4) | 83 |
| **ALL** | within 1–2c | 488 | 206 | 0.918 | 0.932 | 0.917 | −1.4 (1.2) | +0.1 (1.2) | 138 |
| **ALL** | **discount 3c+** | **86** | **51** | **0.826** | **0.923** | **0.875** | **−9.8 (5.0)** | **−5.0 (5.0)** | **70** |
| **ALL** | book gone | 34 | 23 | 0.941 | 0.922 | 0.924 | +1.9 (5.1) | — | 0 |
| nba_no | pass | 2,043 | 117 | 0.942 | 0.934 | 0.937 | +0.8 | +0.4 | 41 |
| nba_no | within | 268 | 82 | 0.922 | 0.934 | 0.918 | −1.2 | +0.3 | 66 |
| nba_no | discount | 60 | 31 | 0.867 | 0.924 | 0.872 | −5.8 (5.1) | −0.5 (5.1) | 49 |
| nba_yes | pass | 603 | 105 | 0.912 | 0.924 | 0.925 | −1.2 | −1.3 | 20 |
| nhl_no | pass | 259 | 90 | 0.915 | 0.924 | 0.924 | −0.9 | −0.9 | 9 |
| nhl_no | within | 66 | 45 | 0.909 | 0.929 | 0.914 | −2.0 | −0.5 | 20 |
| ncaab_total_no (tail-total NO) | pass | 111 | 94 | 0.910 | 0.920 | 0.921 | −1.0 (3.9) | −1.1 | 7 |
| ncaab_total_yes | pass | 170 | 124 | 0.929 | 0.931 | 0.931 | −0.1 | −0.2 | 5 |
| ncaab_spread_no | pass | 641 | 327 | 0.969 | 0.962 | 0.964 | +0.7 | +0.5 | 1 |
| ncaab_spread_no | within | 21 | 21 | 0.857 | 0.940 | 0.924 | −8.3 (7.6) | −6.6 | 4 |
| ncaab_moneyline_yes | pass | 127 | 127 | 0.969 | 0.958 | 0.964 | +1.1 | +0.4 | 0 |

Read:
- The discount bucket is the only cell that sits far below the screen. Most of that gap is already in the fresh mid (−9.8 vs the screen, −5.0 vs fresh, SE 5.0).
- Non-NBA discount cells have fewer than 10 legs each (NHL 5, NCAAB 13 in total). The all-sport discount result is mostly NBA, so it is only weakly new.
- **Tail-total NO boosters** (NCAAB total NO at 90c+) are calibrated to the mid when the screen holds (−1.1 pp, SE 3.9). There are too few discount legs to test G2 on boosters.

### 4.2 Walk-forward: does any haircut beat the fresh mid? — `q2_wf_drift_haircut.json`

Setup: tight at both quotes, fresh mid 85–99c. Expanding window, 15 test dates from Dec 10 to Dec 26, 6,427 test legs (67 of them G2 discount legs). Drift = m1 − m0.

| Arm (fit on strictly earlier dates) | Brier | ΔBrier ×10⁻⁴ vs fresh mid | Date-clustered SE | Dates better / worse |
|---|---:|---:|---:|---|
| fresh mid (baseline) | 0.074258 | 0 | — | — |
| stale screen mid | 0.074522 | +2.64 | — | — |
| `m1 + b·drift` (ridge 0.05) | 0.074293 | +0.35 | 0.26 | 5 / 8 |
| `m1 + b·drift`, against-only (drift ≤ −2c) | 0.074279 | +0.20 | 0.15 | 6 / 7 |
| `m1 + offset` on G2 discount legs (shrink n+50) | 0.074245 | −0.14 | 0.21 | 5 / 7 |

Final-fold coefficients:
- slope 0.027 (the fresh mid already carries about 97% of the drift);
- against-only slope 0.18;
- discount offset −2.9 pp.

**None clears 1 SE, let alone the t ≥ 3.0 promotion bar.** This replicates CLA-645/647 (steam is a level effect) and CLA-657 R4 (lights are null as offsets) for the stale-discount mechanism specifically. **REJECT.**

### 4.3 CLA-657 promotion criteria scored on December — `q5_promotion_criteria.json`

Screened set: tight at the screen, 90–99c.

| Sport | Half | Screened | Drop share (C3 ≤ 10%) | Drop hit | Drop y − m0 (z) (C1) | G2 n | G2 y − m0 (z) | KEEP n | KEEP y − m1 (SE) (C2 ±1.5) | KEEP Brier m1 / m0 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| ALL | all | 4,631 | **7.0%** ✔ | 0.892 | −1.7 (−0.88) ✘ | 86 | −9.8 (−1.97) ≈ | 4,306 | **−0.0 (0.4)** ✔ | 0.0567 / 0.0567 |
| ALL | H1 | 1,654 | 8.9% ✔ | 0.919 | +1.0 (+0.46) ✘ | 50 | −6.6 (−1.25) | 1,506 | −1.1 (0.6) ✔ | 0.0653 / 0.0656 |
| ALL | H2 | 2,977 | 5.9% ✔ | 0.870 | −3.9 (−1.33) ✘ | 36 | −14.3 (−1.56) | 2,800 | +0.5 (0.5) ✔ | 0.0520 / 0.0519 |
| NBA | all | 3,096 | 7.8% | 0.909 | −0.1 (−0.03) | 68 | −8.6 (−1.59) | 2,855 | −0.2 (0.5) ✔ | 0.0621 / 0.0620 |
| NBA | H1 | 1,083 | 10.1% ≈ | 0.927 | +1.8 | 41 | −7.1 | 974 | −1.4 (0.8) ✔ | — |
| NBA | H2 | 2,013 | 6.6% | 0.894 | −1.6 | 27 | −10.9 | 1,881 | +0.5 (0.6) ✔ | — |
| NHL | all | 333 | 10.5% ≈ | 0.943 | +3.5 | 5 | (degenerate) | 298 | −1.2 (1.8) ✔ | 0.0798 / 0.0801 |
| NHL | H1 / H2 | 227 / 106 | 11.9% / 7.5% | — | — | — | — | 200 / 98 | **−3.7 / +3.9** ✘ | — |
| NCAAB | all | 1,202 | 4.1% | 0.776 | **−13.3 (−2.02)** ✔ | 13 | −22.0 (−1.45) | 1,153 | +0.6 (0.8) ✔ | 0.0373 / 0.0375 |

The NHL G2 z (+5.4) is degenerate: all 5 legs hit, so the clustered SE collapses. Ignore it.

Read:
- **G1 as a loser filter fails criterion 1.** NBA legs that slip below the floor hit their screen price. The fresh price (about 88c) is simply below the floor. Dropping them is floor compliance, not loss avoidance.
- NCAAB dropped legs are real losers (77.6%). This is consistent with CLA-645's NCAAB cap result.
- KEEP legs are calibrated to the fresh mid. Criterion 2 holds pooled and by half.

KEEP calibration by 2c bin (`q7_keep_calibration_bins.json`; 90c+ at both quotes):

| Bin | ALL n | ALL p | ALL hit | NBA n / gap | NHL n / gap | NCAAB n / gap |
|---|---:|---:|---:|---|---|---|
| 0.90 | 1,007 | 0.909 | 0.910 | 764 / +0.6 | 110 / −1.0 | 133 / −2.1 |
| 0.92 | 1,190 | 0.928 | 0.924 | 893 / −0.5 | 118 / −2.0 | 179 / +1.6 |
| 0.94 | 924 | 0.947 | 0.938 | 669 / −0.6 | 59 / −1.2 | 196 / −2.0 |
| 0.96 | 951 | 0.967 | 0.977 | 496 / −0.2 | — | 444 / +2.2 |
| 0.98 | 234 | 0.982 | 0.987 | 33 / +1.9 | — | 201 / +0.3 |

Every pooled bin is within ±0.9 pp. NHL runs about 1–2 pp under the mid at 90–95c. That is the "NHL depth" direction seen in CLA-212, but each bin is within 2 SE.

### 4.4 Placed legs and ticket-level dollars — `q3_placed_flags.json`, `q8_placed_flags_by_side.json`, `q4_ticket_policy_pnl.json`

Placed legs with a ticket ask of 85c or more:

| Flag | Sport / side | n | Games | Hit | Ask | y − ask (SE) | H1 / H2 (n) | Screen mid | Ask ÷ hit (EV gain per dropped leg) |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| **LIVE** | ALL | 209 | 32 | 0.866 | 0.919 | **−5.3 (2.6)** | +7.7 (24) / −7.0 (185) | — | 1.061 |
| LIVE | NBA NO | 139 | 12 | 0.849 | 0.919 | −7.0 (3.1) | — | — | 1.083 |
| LIVE | NBA YES | 42 | 13 | 0.833 | 0.918 | −8.5 (5.2) | — | — | 1.101 |
| LIVE | NCAAB NO | 26 | 14 | 1.000 | 0.924 | +7.6 | — | — | 0.924 |
| **G1_FLOOR** | ALL | 220 | 88 | 0.836 | 0.904 | **−6.8 (4.8)** | −10.5 (114) / −2.8 (106) | — | 1.081 |
| G1_FLOOR | NBA NO | 106 | 50 | 0.840 | 0.906 | −6.6 (4.5) | — | 0.889 | 1.079 |
| G1_FLOOR | NBA YES | 24 | 16 | 0.750 | 0.902 | −15.2 (8.0) | — | 0.828 | 1.203 |
| G1_FLOOR | NCAAB NO | 68 | 20 | 0.853 | 0.903 | −5.0 (13.5) | — | 0.845 | 1.059 |
| **STALE_DISCOUNT** | ALL | 180 | 49 | 0.850 | 0.879 | −2.9 (5.4) | −0.7 (143) / −11.3 (37) | — | 1.034 |
| STALE_DISCOUNT | NBA NO | 74 | 28 | 0.797 | 0.876 | −7.8 (9.0) | −4.0 / −11.3 | **0.915** | 1.098 |
| STALE_DISCOUNT | NHL NO | 101 | 19 | 0.901 | 0.880 | +2.1 (6.4) | all H1 | 0.915 | 0.977 |
| NONE | ALL | 2,416 | 241 | 0.902 | 0.900 | +0.2 (1.4) | −0.7 / +1.0 | — | 0.998 |
| NONE | NBA NO | 1,260 | 79 | 0.926 | 0.900 | +2.6 (1.7) | — | — | 0.972 |

Unflagged placed legs hit their ask (+0.2 pp). Each flag class runs 3–7 pp under the ask. Only LIVE reaches |z| ≥ 2. G1_FLOOR has the same sign in both halves, z −1.4. No `*PROT` leg has a tracker quote path, so none appear here.

**Ticket replay (263 tickets, Dec 1–26, $482.61 staked):**

| Policy | Tickets placed | Stake | Tickets won | Return | P&L | Δ vs as-placed |
|---|---:|---:|---:|---:|---:|---:|
| A: as placed | 263 | $482.61 | 5 | $150.90 | −$331.71 | — |
| B-G3: skip tickets whose every leg is in play | 249 | $429.65 | 4 | $144.24 | −$285.41 | **+$46.30** |
| B-all: also drop every flagged leg (payout × Π ask of dropped legs) | 249 | $429.65 | 5 (upper bound) | ≤ $156.24 | ≥ −$273.41 | ≤ +$58.30 |

- The 14 all-in-play tickets were placed on Dec 8, 16, 17 and 23. They staked $52.96 and returned $6.66 (one 9-leg ticket on Dec 16 won). Three of them were roughly $10 tickets on Dec 17.
- 160 tickets had some legs flagged (mean 7.9 of 43.1). **0 of 160 won**, and dropping the flagged legs would have saved exactly one: Dec 17, $1.00 stake, 15 legs, 5 flagged, both misses flagged, post-drop payout at most $46.72 × 0.257 = $12.00, before any RFQ re-pricing.
- 1 winning ticket contained flagged legs: the 9-leg Dec 16 ticket, all in play. Under B-G3 it is skipped, which costs its $6.66.

What this means for combo multiplier efficiency: at 40+ legs, a ticket carries 5–10 expected misses whatever the gates do. Gate value per dropped leg is the ask ÷ hit ratio, about +3% to +10% EV, and it only turns into tickets won on short tickets. This agrees with CLA-305 and CLA-311: ticket size and rung choice dominate ticket outcomes, and leg gates are hygiene.

### 4.5 G2 threshold sweep by half — `q6_g2_threshold_sweep.json`

`k` = screen mid minus placement ask, in cents. Legs tight at both quotes.

| k ≥ | H1 n | H1 y − m0 (z) | H2 n | H2 y − m0 (z) | ALL y − m1 (SE) |
|---:|---:|---:|---:|---:|---:|
| 1 | 305 | −4.7 (−2.92) | 269 | −0.3 (−0.18) | −0.6 (1.2) |
| 2 | 104 | −6.4 (−1.77) | 93 | −2.3 (−0.60) | −1.1 (2.6) |
| **3 (CLA-657 rule)** | 50 | −6.6 (−1.25) | 36 | −14.3 (−1.56) | −5.0 (5.0) |
| 4 | 30 | −2.4 | 16 | −17.4 | −1.6 (6.3) |
| 5 | 18 | −3.3 | 10 | −12.4 | +0.7 (6.8) |
| 8 | 6 | −9.7 | 3 | −26.2 | −4.6 (15.1) |

**Walk-forward threshold choice fails.** Picking `k` on H1 by z selects k = 1, and k = 1 is null on H2 (−0.3 pp). The pre-registered k = 3 is negative in both halves, but it was fixed on NBA data that overlaps H2. **Do not tune `k`.** Keep k = 3 as a label only. Against the fresh mid, no threshold is distinguishable from zero.

### 4.6 Dabble 16 — `q9_dabble16_allsport.json`

Rule: 19 slates (Dec 3–26), tight last quote, fresh mid 0.80–0.97, best leg per game, top 16 by fresh mid. The mean pick is 0.969.

| Variant | Hits | Expected | Slates 16/16 |
|---|---:|---:|---:|
| A: fresh mid | 297 | 294.4 | 13 |
| B: excluding G2 discount legs | 297 | 294.4 | 13 |
| C: excluding drift ≤ −2c | 297 | 294.4 | 13 |

Drifted legs never reach the top 16. Their fresh mids sit around 87c, well below the 0.95–0.97 legs that fill the slip. **G2 is inert for Dabble.** The live-relevant Dabble rule is the fresh-mid rank with exactly 16 legs, re-ranked after the NHL goalie window. Caveat: 214 of the 304 picks are NCAAB (209 hits), 77 NBA (75) and 13 NHL (13). An NBA/NHL-only pool usually cannot fill 16 at 95c+, which CLA-657 R9 also saw.

---

## 5. Impact by leg type

| Leg type | This pass | Action |
|---|---|---|
| **Protected star floors** (`*PROT` YES) | No tracker quote path (0 quoted rows against 1,664 `*PROT` ticket-legs), so G1/G2 are untestable. G3 evidence carries over from CLA-641/657 (in-game `*PROT` −6.3 pp) | Keep the 96c protected floor and the 6c haircut below it on the `*PROT` quote. G3 blocks in-play. **Add a `*PROT` ticker to the tracker poll list** so that G1′/G2 become testable |
| **90%+ legs (standard YES / NO)** | KEEP calibrated within ±0.9 pp per bin. G1_FLOOR −6.8 pp vs ask; LIVE −5.3 pp | G1′: floor on `min(ask, fresh tight mid)`. G3 |
| **NO ceilings** | NBA NO stale discount 79.7% vs 91.5c screen; NHL NO +2.1 vs ask (19 games) | Research rows only. Standing order: no player NO ceiling traps on live tickets |
| **Right-tail breakouts** | Not reachable from these extracts (no 90c+ breakout legs) | No change |
| **Tail-total / spread boosters** | NCAAB total NO screen-pass at the mid (−1.1 pp). Discount n < 10. NCAAB spread NO "within" −8.3 pp (21 legs) | Booster gate remains CLA-640/643 (unabsorbed book steam). NCAAB research only |
| **Dabble 16** | Gates inert; fresh-mid rank 297 / 294.4 | No change |
| **Combo multiplier** | Leg gates give +3% to +10% EV per dropped leg, but 0 of 160 flagged 40-leg tickets won | Gate value is realized only on short tickets. Show the ticket-level `M_min` (CLA-657 §6.4) |
| **Pre-bet / post-mortem audit** | Of the 258 lost tickets, 13 had every miss on in-play legs and 1 had every miss on pregame-flagged legs | Add `TICKET_ALL_LIVE` and `FLOOR_ON_ASK_ONLY` attribution codes (§7) |

---

## 6. Revised gate spec (Devon)

Changes relative to CLA-657 §6.2. Gates not listed (G0, G4, G5, G6, G7, G8) are unchanged.

| Gate | CLA-657 | CLA-685 revision | Evidence |
|---|---|---|---|
| **G1 → G1′** | Fresh `card_p` below floor → drop | Evaluate the floor on `p_floor = min(ask_c/100, mid_fresh)` when the fresh book is tight. If not tight: DROP_BOOK. Report `floor_basis` | Placed G1_FLOOR −6.8 pp (220 legs). The placer floors on the ask (CLA-652) |
| **G2** | Label `STALE_DISCOUNT` at ask ≤ screen − 3c | Unchanged threshold (k = 3, **not tuned**). Label and force a re-quote. **No** probability adjustment | §4.2, §4.5 |
| **G3** | Block in-play legs | Also block at the **ticket** level: if more than half of a ticket's legs are in play at submit, the ticket is `SKIP_TICKET_LIVE`. Tip time from the ESPN scoreboard, never the pool `start_utc` (CLA-303/649) | §4.4: 14 tickets, $52.96 staked → $6.66 |

Exact features added to `cla657.pick_card_live.v1`:

| Feature | Definition |
|---|---|
| `mid_fresh` | `(ask_c + bid_c)/200` from the placement-time orderbook GET, if tight, else null |
| `p_floor` | `min(ask_c/100, mid_fresh)`; null if `mid_fresh` is null |
| `floor_basis` | `"mid"` if `mid_fresh < ask_c/100`, else `"ask"` |
| `ask_vs_mid_c` | `ask_c − round(100·mid_fresh)` (half-spread plus any one-sided skew) |
| `k_stale_c` | `round(100·screen_mid) − ask_c` |
| `ticket_live_share` | share of the ticket's legs with `now ≥ tip_ts − 60` at submit |

---

## 7. Shadow-output schema — `cla685.gate_wf.v1`

One row per leg per placement evaluation. This extends `cla657.pick_card_live.v1`. Every field of that schema is carried over, plus:

```json
{
  "schema": "cla685.gate_wf.v1",
  "shadow_only": true,
  "base_schema": "cla657.pick_card_live.v1",
  "leg": "TICKER:side",
  "ticket_id": "…",
  "sport": "nba|nhl|nfl|ncaaf|mlb|ncaab",
  "cls": "PROT_YES|STD_YES|NO_CEIL|TAIL_TOTAL_NO|SPREAD|ML",
  "screen_mid": 0.0, "screen_ts": 0,
  "ask_c": 0, "bid_c": 0, "mid_fresh": 0.0, "quote_ts": 0,
  "p_floor": 0.0, "floor": 0.90, "floor_basis": "ask|mid",
  "ask_vs_mid_c": 0, "k_stale_c": 0,
  "in_play": false, "ticket_live_share": 0.0,
  "gates": {"G1p": "PASS|DROP_FLOOR_MID|DROP_FLOOR_ASK|DROP_BOOK", "G2": "NONE|STALE_DISCOUNT", "G3": "PASS|BLOCK_LEG|SKIP_TICKET_LIVE"},
  "legacy_placer_decision": "PASS|FAIL",
  "would_differ": false,
  "attribution_if_miss": "TICKET_ALL_LIVE|LIVE|FLOOR_ON_ASK_ONLY|STALE_DISCOUNT|STEAM_UNABSORBED|NEWS_HOLD_OVERRIDDEN|NONE",
  "result": null
}
```

`legacy_placer_decision` records what `fast_parlay_placer.py` would do today: ask ≥ `--min-price` and spread ≤ 0.08. `would_differ` marks legs where G1′ or G3 disagrees with the placer. Those rows are the forward test set.

Ticket companion `cla685.ticket_gate.v1`:

```json
{"schema":"cla685.ticket_gate.v1","shadow_only":true,"ticket_id":"…","k_legs":0,"stake_usd":0.0,
 "payout_usd":0.0,"ticket_live_share":0.0,"n_g1p_drop":0,"n_g2_label":0,"n_g3_block":0,
 "decision":"PLACE|SKIP_TICKET_LIVE|REBUILD","payout_after_drop_usd":0.0,"p_ticket_fresh":0.0,"result":null}
```

---

## 8. Prototype (not executed: `python3` is refused in this runner)

```python
def g1_prime(leg, floor):
    """Floor on min(ask, fresh tight mid). leg: ask_c, bid_c (ints, cents)."""
    tight = (leg["ask_c"] - leg["bid_c"]) <= 5 and leg["bid_c"] >= 30
    if not tight:
        return "DROP_BOOK", None, None
    mid = (leg["ask_c"] + leg["bid_c"]) / 200.0
    p_floor = min(leg["ask_c"] / 100.0, mid)
    basis = "mid" if mid < leg["ask_c"] / 100.0 else "ask"
    if p_floor < floor:
        return ("DROP_FLOOR_MID" if basis == "mid" else "DROP_FLOOR_ASK"), p_floor, basis
    return "PASS", p_floor, basis

def g2_label(leg, screen_mid, k=3):
    return "STALE_DISCOUNT" if leg["ask_c"] <= round(100 * screen_mid) - k else "NONE"

def g3(ticket_legs, now):
    live = [l for l in ticket_legs if now >= l["tip_ts"] - 60]
    share = len(live) / max(1, len(ticket_legs))
    if share > 0.5:
        return "SKIP_TICKET_LIVE", share, live
    return ("BLOCK_LEG" if live else "PASS"), share, live

def evaluate_ticket(ticket_legs, screen, now, floor):
    t_dec, share, live = g3(ticket_legs, now)
    rows = []
    for l in ticket_legs:
        d1, p_floor, basis = g1_prime(l, floor)
        lab = g2_label(l, screen[l["leg"]])
        rows.append({"leg": l["leg"], "G1p": d1, "p_floor": p_floor, "floor_basis": basis,
                     "G2": lab, "G3": "BLOCK_LEG" if l in live else "PASS",
                     "legacy_placer_decision": "PASS" if (l["ask_c"] >= 100 * floor and l["ask_c"] - l["bid_c"] <= 8) else "FAIL"})
    for r in rows:
        r["would_differ"] = (r["legacy_placer_decision"] == "PASS") and (r["G1p"] != "PASS" or r["G3"] != "PASS" or t_dec == "SKIP_TICKET_LIVE")
    return t_dec, share, rows
```

The jq programs in `CLA-685_scripts/README.md` are the executed reference for every rule above.

---

## 9. Multiple testing, promotion criteria and Maya's red-team

### 9.1 Ledger (add to the multiple-testing ledger; 15 new tests)

| ID | Test | Best z | Holm (15) |
|---|---|---:|---|
| H10 | All-sport G2 vs screen | −1.97 | fail |
| H11 | All-sport G2 vs fresh mid | −1.00 | fail |
| H12–H14 | WF haircut arms (linear, against-only, discount offset) | ≤ 1.3 | fail (REJECT) |
| H15 | G1 drop vs screen (criterion 1) | −0.88 | fail |
| H16 | KEEP calibration vs fresh mid (criterion 2) | 0 | pass as calibration; no edge claimed |
| H17 | Placed G1_FLOOR vs ask | −1.42 | fail |
| H18 | Placed LIVE vs ask | −2.04 | fail at Holm (p 0.041 > 0.0033) |
| H19 | Placed STALE_DISCOUNT vs ask | −0.54 | fail |
| H20 | Ticket G3 skip ($ replay) | n/a (14 tickets) | descriptive |
| H21–H22 | Dabble exclusion variants B and C | 0 | fail (inert) |
| H23 | G2 threshold sweep (7 cuts, counted as 1 family) | −2.92 at k = 1 H1, null H2 | fail |
| H24 | NCAAB G1 drop | −2.02 | fail at Holm |

Nothing passes Holm. Nothing approaches forward t ≥ 3.0. G1′ and G3 are hygiene gates that make no edge claim, so their promotion rests on the shadow criteria below, not on t-stats. The Dec 27+ holdout is untouched.

### 9.2 Promotion criteria (revised)

- **G3 (ticket skip and leg block): promote-eligible after a 14-slate forward shadow** of `cla685.gate_wf.v1`, if:
  1. in-play legs on placed tickets hit at least 3 pp below their ask, pooled with game-clustered z ≤ −2 (December: −5.3 pp, z −2.04, which meets it in-sample);
  2. no pregame ticket is skipped by a wrong tip time (audit every `SKIP_TICKET_LIVE` against the ESPN scoreboard).
- **G1′ (floor on `min(ask, fresh mid)`): promote-eligible after a 14-slate forward shadow** if legs with `would_differ = true` hit at least 3 pp below their ask with z ≤ −2, **and** the drop share stays at or below 10% of screened legs. December: −6.8 pp, z −1.42, 220 legs. It is not there yet. At this effect size, roughly 500 differing legs would give z ≈ −2.
- **G2:** stays label and re-quote only. Retire the "discount haircut" idea: rejected walk-forward twice (CLA-657 R5 and this pass).
- **Any probability adjustment on top of the fresh mid:** retired for this topic.

Blaine must approve before any gate enters `fast_parlay_placer.py` or `prewarm_pool.py`. The current hard override is research only.

### 9.3 Maya's red-team

- **Overlap.** The NBA tracker rows are a superset of CLA-657's sample, so the NBA tracker tables are not an independent replication. The placed-leg and ticket results are new data: different rows, real fills.
- **Ask vs mid anchor on placed legs.** `y − ask` includes the half-spread, which is why NONE legs land at +0.2 pp. The flag effects (−3 to −7 pp) are comparisons within the same anchor, so the anchor does not create them.
- **G1_FLOOR is partly a width artefact.** A leg with ask 0.90 and bid 0.87 has a mid of 0.885 and gets flagged. That is the point: the placer treats the ask as the probability, and CLA-090/103 found the ask about 1 pp high. The −6.8 pp is well beyond the half-spread (about 1.5c).
- **Clustering.** LIVE NBA legs come from 12–13 games, and NHL stale-discount legs from 19 games, all in H1. Effective sample sizes are tens of games, not hundreds of legs.
- **Ticket replay assumptions.** `payout × Π ask(dropped)` ignores RFQ re-pricing (CLA-645: in-play legs widen markup by about +0.30 log) and assumes the ticket is not rebuilt with new legs. The +$12.00 rescue is an upper bound. The +$46.30 for G3 is exact, because it is just stake not spent minus return not received.
- **Tip-time error.** LIVE uses the tracker tip. CLA-649 found the Kalshi fallback start runs 3 h late. If some "all-live" tickets were actually pregame, G3's dollar gain is overstated. The forward shadow must audit tips (criterion 2 of G3).
- **Voids.** 64 void legs exist in December. Tickets with voids but no misses count as won. None of the 5 winners depends on that.
- **Coverage gaps.** There is no `*PROT` quote path, and no NFL, NCAAF or MLB tracker quote path, so the conclusions cover NBA, NHL and NCAAB standard tickers only.

---

## 10. Sora — exploration note (proposed for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there, because this brief may write only its report folder)

- **The gate value lives in ticket size, not leg selection.** A gate that removes a 7%-EV-negative leg is worth 7% on a 3-leg ticket and almost nothing for win rate on a 43-leg ticket. Testable: re-run the §4.4 replay restricted to tickets with 12 legs or fewer once enough exist (December has very few).
- **Floor-on-ask is an asymmetric-information leak.** The legs where the ask clears the floor but the mid does not are the ones a maker has just pulled the bid on. Hypothesis for Maya: the bid-side withdrawal rate in the 30 minutes before placement predicts misses beyond the mid. This needs a book-depth tape, which the tracker does not store.
- **Dead end:** tuning the stale-discount threshold. It looks great in-sample at k = 1 (z −2.9) and vanishes the next fortnight.
- **Data gap worth closing:** poll `*PROT` tickers in the forward tracker. Every protected-floor staleness question in CLA-283, 657 and 685 is blocked on that one missing quote path.

---

## 11. Files

All under `research/claude_architect/reports/CLA-685_scripts/`:
- `e685.jsonl`, `pl685.jsonl`, `tickets.jsonl`, `tickets_flags.jsonl`: extracts and joins (§3)
- `q1_g2_buckets_allsport.json`, `q2_wf_drift_haircut.json`, `q3_placed_flags.json`, `q4_ticket_policy_pnl.json`, `q5_promotion_criteria.json`, `q6_g2_threshold_sweep.json`, `q7_keep_calibration_bins.json`, `q8_placed_flags_by_side.json`, `q9_dabble16_allsport.json`: result tables
- `README.md`: every program, verbatim
