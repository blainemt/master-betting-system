# CLA-281: Implementation Prototype, B. Pricing, Devigging & Execution

Claude Architect, Worker 5 · 2026-12-27 · research and shadow only. No bets, no RFQs, no database opened, no production file edited, nothing committed or pushed.

Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "B. Pricing, Devigging & Execution" (items 5–8), plus item 13 from section D (user-selectable devig mode) and item 10 (fair price and worst acceptable price), which are pricing features too. Walk-forward verdicts on items 5–8 are in CLA-191; this brief turns the parts that survived into a working prototype and adds three tests CLA-191 did not run.

Prototype, tests and programs: `research/claude_architect/reports/CLA-281_scripts/`.

---

## 1. Summary

**What to build.** One shadow pricing layer that every builder reads. It turns a two-sided Kalshi quote or a closing line into a leg probability, a tier, a fair price and a worst acceptable ask, and it audits the whole ticket before the RFQ. It is `cla281_pricing_proto.py`: about 340 lines of standard-library Python, with 19 unit tests.

**What the data says (all chronological, date-clustered SEs):**

| # | Question | Result on legs rated 90%+ | Decision |
|---|---|---|---|
| 1 | Which devig of a two-sided Kalshi quote is the leg probability? | **Tight mid**: NBA+NHL 4,222 legs hit 93.30% against a 93.08% claim (+0.22, SE 0.41); NCAAB 5,590 legs, +0.30 (0.41). Power devig claims too much (−0.27 / −0.52 pp), proportional devig too little (+0.75 / +1.35 pp), the ask much too much (−0.60 / −1.03 pp) | `p_leg` = tight mid. Log power and proportional values but never use them |
| 2 | Does choosing a devig method per cell walk-forward help? (gap audit item 13) | Worse than the plain mid: Brier **+0.64 ×10⁻⁴ (SE 0.27)** NBA+NHL, **+1.09 (0.40)** NCAAB, 11,994 test legs on 17 dates | **Reject** the user-selectable devig mode |
| 3 | Is the production `cal_p` calibrated at 90%+? | NBA+NHL −0.30 (0.41), which is fine. **NCAAB −2.73 (SE 0.38)** on 5,362 legs | Never use NCAAB `cal_p` as a leg probability (relevant to Dabble; NCAAB is already off Kalshi tickets) |
| 4 | Tail totals: line-centred normal (the live sharp-anchor shape) or a line-relative table? | Normal is off at 90%+ in five sports: MLB ceilings **−2.66 (0.30)**, MLB floors **+3.85 (0.16)**, NFL floors +2.26 (0.39), NCAAF floors +3.02 (0.83), NBA floors +2.52 (1.13). The table is within 1.7 SE (0.7 pp) of calibrated everywhere except NHL ceilings and NBA floors | `p_tail` = table when 300+ earlier games; flag normal-above-table ≥ 2 pp |
| 5 | Tail spreads (alt spreads both sides) | Normal overrates NBA spreads by −2.73 (1.30) and −3.49 (1.38) pp and NCAAB by −1.02 / −1.50; the table is calibrated (−0.48 to +0.14 pp in NBA, NFL, NCAAB) | Same table rule for spreads |
| 6 | NHL extreme totals (the NO Over 9.5/10.5 booster) | On 94 games, NO at line + 4 goals hit **89.4%**. The normal claimed 96.4% (10 overs where 3.4 were expected; P = 0.002); the table claimed 92.1% (P = 0.21) | Without the goalie, xG and referee filters, an NHL +4 ceiling is an 89–92% leg, not a 96% leg. Mark NHL tables `THIN_TABLE` and do not count these legs toward a 90% floor |
| 7 | What does the spread cost a ticket? | On 54 placed tickets whose every leg had a tight quote, product of mids ÷ product of asks: median **0.748** (p10 0.645, p90 0.871). Normalised to 16 legs: 0.847 | The ticket audit reports the number and the dollar cost. It never acts on them |

**Effect on the brief's priorities.**

- **Protected star floors.** Price a YES floor from the standard twin's tight mid, buy the `*PROT` twin, and block the ticket if any YES player prop is not `*PROT` (`PLACE_PROT_TWIN` on the leg, `YES_PROP_NOT_PROT` on the ticket). Devig choice changes a 90% YES floor by under 0.4 pp, which is noise.
- **Right-tail breakouts and NO ceilings.** Nothing in pricing improves on the rung's own tight mid. The ceiling-rung rule is in code (`pick_ceiling_rung`): if the safest rung is at its exposure cap, the function returns nothing and the builder must switch players.
- **Independent extreme tail-total and spread boosters.** This is the biggest effect. Replacing a line-centred normal with a line-relative table moves MLB ceiling claims by 2.7 pp and floor claims by 3.9 pp, NFL and NCAAF floors by 2–3 pp, and NBA alt spreads by 3 pp. Treat NHL extreme totals as about 89–92% legs unless the goalie, xG and referee filter has its own graded record.
- **Dabble 16-leg accuracy.** Use the tight Kalshi twin's mid as the leg probability where one exists (`dabble_ref_p`). Never use NCAAB `cal_p`, which runs 2.7 pp high. `dabble_slip()` blocks any slip that is not exactly 16 legs.
- **Combo multiplier efficiency.** The spread alone costs a quarter of the quoted multiple on a median placed ticket. The ticket row reports `spread_retention`, `spread_cost_usd` and, once the RFQ quote is known, `haircut_retention`.
- **Pre-bet and post-mortem audit.** The schemas in section 6 carry every number above per leg and per ticket, with `result` filled at settlement.

A forward test is registered: 787 Dec 27 NBA and NHL legs (170 at 90%+) are in the shadow schema with `result` null. By standing order, results for games from Dec 27 on stay closed for research, so this file is the untouched holdout.

---

## 2. Data, method and constraints

### 2.1 Data

| Source (all under `CLA-281_scripts/out/`) | Rows | Dates | Contents |
|---|---|---|---|
| `stage_a_panel.jsonl` | 32,368 graded legs | Dec 3–26, 2026 (NCAAB to Dec 23) | Tracked Kalshi legs with own-side bid and ask, built from the CLA-174 panel: NBA props 15,313, NHL props 2,429, NCAAB lines 14,626. Includes production `cal_p` |
| `tail_{sport}.jsonl` | 195,714 rung legs | MLB 2021-08 to 2025-08; NFL 2016-09 to 2026-12; NCAAB, NCAAF, NBA, NHL 2026-27 to date | Closing line, rung threshold, outcome, and three walk-forward arms per leg |
| `stage_c_placed_tickets.jsonl` | 224 placed Kalshi combos | Dec 1–25 | Ticket audit rows; 54 tickets have a tight quote on every leg |
| `shadow_price_legs_2026-12-27.jsonl` | 787 legs | Dec 27 | Forward holdout, ungraded |

An earlier attempt of this brief wrote these files at about 10:08 PT and then lost its session before saving its programs or a report. I checked every field I rely on against its definition (README "Field checks"): `p_prop`, `p_power`, `mid`, `model_gap_pp`, `worst_ask` and `ln_ask_over_mid` reproduce exactly. For the tail panels, `pn` (line-centred normal), `pt` (earlier-games line-relative table) and `n` (earlier games) have unambiguous behaviour. `pq`, and `pb`/`pm` on spreads, are second table variants whose exact construction cannot be recovered, so they are reported only as comparison arms. Ticket `stake_usd` (a constant $10) and `won` (filled on 4 of 224 rows) are placeholders and are not used.

### 2.2 Method

- **Leak-free.** Tracked Kalshi quotes are pre-game quotes. Every tail-table probability uses only games settled before the slate date (expanding window; at least 300 earlier games for NFL, MLB and NCAAB, 80 for NBA and NCAAF, 45 for NHL). The walk-forward selector in 3.3 fits on earlier dates only, with a five-date warm-up.
- **Metrics.** Hit rate, mean claimed probability, gap (hit − claim, pp), Brier score, paired Brier difference, sample size and number of dates.
- **Errors.** Date-clustered sandwich SEs (per-date sums of centred residuals, D/(D−1) factor).
- **Tight quote.** Ask − bid ≤ 5c (CLA-125, CLA-174).
- **Scope.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB is reported separately because it is excluded from live Kalshi tickets.

### 2.3 Runner constraints

`python3` is refused in this research runner, so every number comes from inline `jq`; the programs are in the README. The Python prototype and its tests were written against those jq outputs **and have not been executed**. Before anything reads the prototype's output, the first step is `python3 -m unittest …/test_cla281_pricing_proto.py`.

---

## 3. Kalshi leg probability: which devig

### 3.1 By side and price band (tight quotes; gap in pp, SE in parentheses)

For a leg on side S, the two asks are S's ask and 1 − S's bid. Proportional devig divides by their sum; power devig solves askᵏ + (1−bid)ᵏ = 1. On a two-sided book, the mid always lies between the two, with proportional lowest.

**NBA + NHL props**

| Side | Mid band | Legs | Hit % | Mid % | Ask % | Hit − mid | Hit − power | Hit − proportional | Hit − ask | Hit − cal_p |
|---|---|---|---|---|---|---|---|---|---|---|
| NO | 85–90 | 2,525 | 88.04 | 87.42 | 88.26 | +0.62 (0.66) | +0.28 (0.66) | +1.23 (0.67) | −0.22 (0.66) | −0.06 (0.67) |
| NO | 90–95 | 2,433 | 92.56 | 92.20 | 93.10 | +0.36 (0.55) | −0.10 (0.56) | +1.10 (0.55) | −0.54 (0.56) | −0.21 (0.56) |
| NO | 95–98 | 856 | 96.03 | 96.05 | 97.10 | −0.02 (0.76) | −0.71 (0.74) | +0.92 (0.79) | −1.08 (0.73) | −0.46 (0.74) |
| YES | 85–90 | 1,097 | 89.15 | 87.45 | 88.32 | +1.71 (1.12) | +1.35 (1.13) | +2.34 (1.11) | +0.83 (1.14) | +1.40 (1.12) |
| YES | 90–95 | 796 | 92.09 | 91.97 | 92.77 | +0.11 (0.62) | −0.28 (0.62) | +0.77 (0.62) | −0.69 (0.62) | −0.23 (0.62) |
| YES | 95–98 | 98 | 94.90 | 96.05 | 97.09 | −1.15 (2.14) | −1.83 (2.16) | −0.22 (2.12) | −2.19 (2.16) | −1.61 (2.17) |

(NO 98c+: 35 legs, all hit; YES 98c+: 4 legs.)

**NCAAB game lines (reported separately)**

| Side | Mid band | Legs | Hit % | Mid % | Hit − mid | Hit − power | Hit − proportional | Hit − ask | Hit − cal_p |
|---|---|---|---|---|---|---|---|---|---|
| NO | 85–90 | 1,425 | 87.30 | 87.40 | −0.10 (1.03) | −0.58 (1.03) | +0.74 (1.03) | −1.25 (1.02) | +3.00 (0.96) |
| NO | 90–95 | 1,813 | 92.11 | 92.29 | −0.18 (0.61) | −0.83 (0.62) | +0.83 (0.61) | −1.41 (0.62) | +3.31 (0.60) |
| NO | 95–98 | 1,708 | 97.31 | 96.47 | +0.84 (0.39) | −0.09 (0.40) | +2.03 (0.39) | −0.48 (0.41) | +3.37 (0.36) |
| NO | 98+ | 330 | 97.58 | 98.13 | −0.56 (0.82) | −1.20 (0.83) | +0.26 (0.80) | −1.42 (0.84) | +1.97 (0.84) |
| YES | 85–90 | 751 | 85.89 | 87.25 | −1.37 (1.59) | −1.87 (1.59) | −0.49 (1.60) | −2.58 (1.59) | −2.34 (1.51) |
| YES | 90–95 | 1,173 | 91.90 | 92.10 | −0.19 (1.17) | −0.86 (1.17) | +0.85 (1.18) | −1.47 (1.17) | −0.37 (1.03) |
| YES | 95–98 | 462 | 98.05 | 96.26 | +1.80 (0.80) | +0.99 (0.81) | +2.86 (0.79) | +0.61 (0.82) | +4.16 (0.93) |

Paired Brier differences between power and mid, and between proportional and mid, are under 0.5 × 10⁻⁴ in every cell. The arms differ in level, not in ranking: the three devigs are monotone in each other, so they sort legs almost identically.

Reading:

- The mid is the only arm with no consistent sign. Power devig claims 0.1–0.8 pp too much in every 90%+ cell. Proportional claims 0.8–2.9 pp too little. The ask claims 0.5–2.2 pp too much.
- Within a band, side does not matter (CLA-191 showed the same).
- In NCAAB, `cal_p` sits 2–3.4 pp *below* the realised hit rate within mid bands, yet the legs `cal_p` itself rates 90%+ hit 2.7 pp under their claim (3.2). Both follow from one fact: `cal_p` is noisy around the mid, so selecting on it picks the legs where its error is positive.

### 3.2 The set of legs each arm rates 90% or more

| Group | Arm | Legs | Dates | Hit % | Claim % | Gap pp (SE) |
|---|---|---|---|---|---|---|
| NBA + NHL | **tight mid** | 4,222 | 19 | 93.30 | 93.08 | **+0.22 (0.41)** |
| | power devig | 4,319 | 19 | 93.24 | 93.51 | −0.27 (0.41) |
| | proportional devig | 3,861 | 19 | 93.34 | 92.60 | +0.75 (0.39) |
| | ask | 5,164 | 19 | 92.70 | 93.30 | −0.60 (0.39) |
| | production `cal_p` | 4,581 | 19 | 93.06 | 93.35 | −0.30 (0.41) |
| | ask, wide quotes included | 5,408 | 19 | 91.73 | 93.40 | **−1.67 (0.59)** |
| NCAAB | **tight mid** | 5,590 | 20 | 94.62 | 94.31 | **+0.30 (0.41)** |
| | power devig | 5,723 | 20 | 94.43 | 94.95 | −0.52 (0.39) |
| | proportional devig | 4,982 | 20 | 95.10 | 93.75 | +1.35 (0.50) |
| | ask | 6,264 | 20 | 93.97 | 94.99 | −1.03 (0.36) |
| | production `cal_p` | 5,362 | 20 | 92.00 | 94.73 | **−2.73 (0.38)** |
| | `cal_p`, wide quotes included | 6,016 | 20 | 91.84 | 94.80 | −2.96 (0.44) |

Two practical points:

1. **A 90% floor on the ask lets in 22% more legs than a 90% floor on the mid (5,164 against 4,222), and the extra legs are worse.** Including wide quotes takes the ask-rated set down to 91.73%. The builder's price filter is on the ask (`--min-price`), so Blaine's probability floor has to be checked against the tight mid separately. The prototype's `tier` does exactly that.
2. Proportional devig hits a little more often (93.34%) because its threshold is stricter, not because it is a better probability. Its claim is 0.75 pp too low.

### 3.3 Walk-forward devig-mode selection (gap audit item 13)

For each cell (group × side × 85/90/95 band) and each test date after a five-date warm-up, pick whichever of mid, power or proportional had the lowest summed Brier on all earlier dates, then score it on the test date against the mid.

| Group | Test legs | Dates | Brier, mid (×10⁻⁴) | Selector − mid (×10⁻⁴) | Power − mid (×10⁻⁴) |
|---|---|---|---|---|---|
| NBA + NHL | 6,385 | 14 | 797.28 | **+0.64 (0.27)** | −0.16 (0.49) |
| NCAAB | 5,609 | 15 | 655.62 | **+1.09 (0.40)** | +0.14 (0.55) |

The selector picked the mid for 5,742 legs, power for 4,664 and proportional for 1,588. It loses at 2.4 and 2.7 SE because it chases noise in earlier dates. Among legs it rated 90%+, it hit 94.21% against a 93.97% claim; the mid's own 90%+ set hit 94.24% against 93.83%. **Rejected.** One fixed rule (tight mid) is better than a selectable one.

### 3.4 Fair price and worst acceptable ask (gap audit item 10)

- `fair_price` = tight mid.
- `worst_ask` = mid + 2c, rounded up to the cent. On tight quotes the half-spread is 0.5–2.5c, and 2c covers the typical 90%+ leg (mean half-spread on Dec 27: 0.92c on NBA NO ceilings, 0.80c on NBA YES floors, 1.82c on NHL NO ceilings).
- It is a display and audit field. An ask above `worst_ask` means the leg is being bought more than 2 pp over its probability, which on a 16-leg ticket compounds to about 30% of the multiple.

---

## 4. Tail totals and tail spreads: line-relative table versus line-centred normal

Arms:

- `pn`: normal centred on the closing line with a fixed per-sport SD. This is the shape of the live sharp anchor (`normal_tail_under` in `prewarm_pool.py`, read by CLA-191; not re-read this run).
- `pt`: earlier-games table of (outcome − line), with ties counted half.
- `pq` (totals) and `pb`/`pm` (spreads): second table variants, comparison only.
- `min(pn, pt)`.

Rung families: `T_CEIL` is NO Over line + o, `T_FLOOR` is YES Over line − o, `S_FAVCAP` is the favourite failing to cover spread + o, `S_DOGCAP` is the underdog plus spread + o.

### 4.1 Totals, legs each arm rates 90%+

| Sport | Family | Games | Normal: legs, hit, claim, gap (SE) | Table: legs, hit, claim, gap (SE) | Brier table − normal ×10⁻⁴ (SE) |
|---|---|---|---|---|---|
| MLB | ceiling | 8,753 | 17,495 · 90.75 · 93.41 · **−2.66 (0.30)** | 10,739 · 92.06 · 91.79 · +0.26 (0.29) | −4 (1) |
| MLB | floor | 8,753 | 17,499 · 97.22 · 93.37 · **+3.85 (0.16)** | 24,470 · 95.82 · 95.73 · +0.08 (0.18) | −11 (1) |
| NFL | ceiling | 2,956 | 4,244 · 92.55 · 93.00 · −0.45 (0.42) | 4,197 · 92.35 · 92.63 · −0.28 (0.43) | 0 (1) |
| NFL | floor | 2,956 | 4,244 · 95.26 · 93.00 · **+2.26 (0.39)** | 5,912 · 94.33 · 93.67 · +0.66 (0.38) | −3 (1) |
| NCAAB | ceiling | 1,933 | 3,866 · 94.70 · 95.53 · −0.83 (0.50) | 4,064 · 94.34 · 94.68 · −0.33 (0.53) | +1 (1) |
| NCAAB | floor | 1,933 | 3,866 · 95.37 · 95.53 · −0.16 (0.39) | 3,866 · 95.37 · 95.20 · +0.17 (0.40) | +2 (2) |
| NCAAF | ceiling | 229 | 458 · 94.98 · 93.26 · +1.71 (1.40) | 304 · 94.74 · 94.32 · +0.42 (1.67) | +45 (32) |
| NCAAF | floor | 229 | 458 · 96.29 · 93.26 · **+3.02 (0.83)** | 458 · 96.29 · 95.95 · +0.34 (0.92) | +8 (6) |
| NBA | ceiling | 263 | 526 · 94.87 · 93.49 · +1.38 (1.20) | 605 · 93.88 · 93.62 · +0.27 (1.23) | +4 (4) |
| NBA | floor | 263 | 526 · 96.01 · 93.49 · +2.52 (1.13) | 437 · 96.34 · 93.82 · +2.52 (1.21) | +12 (11) |
| NHL | ceiling | 94 | 159 · 87.42 · 94.65 · **−7.23 (2.14)** | 109 · 88.07 · 92.09 · −4.01 (2.29) | −13 (17) |
| NHL | floor | 94 | 165 · 95.15 · 94.60 · +0.55 (2.23) | 121 · 96.69 · 95.35 · +1.34 (2.37) | +13 (16) |

`min(pn, pt)` at 90%+: MLB ceilings +0.26 (same set as the table), MLB floors +3.85 (same set as the normal; the normal is the lower arm there and is underconfident), NCAAB ceilings −0.16 (0.51), NHL ceilings −4.10 (2.38). The minimum helps only where the normal is overconfident, so it is not a general rule. The `pq` variant is within about 0.9 pp of `pt` everywhere and does not beat it.

Reading:

- **MLB.** Confirms CLA-188 (−2.55 / +3.16 pp on its own leg set) and CLA-191 (the line is a median and the mean sits 0.42 runs above it). The table fixes both tails: gaps of +0.26 and +0.08 pp, and the best Brier at 4 and 11 SE. MLB is out of season, so this is ready for 2027.
- **NFL and NCAAF floors.** The normal is underconfident by 2–3 pp because real totals have fatter left shoulders than its SD implies. Leg selection on the normal leaves good YES-over floors unused, but nothing breaks.
- **NBA floors.** Every arm is 2.5 pp underconfident on 263 games. That is too few games to resolve (SE 1.2).
- **NCAAB.** All arms are close to calibrated.

### 4.2 Spreads, legs each arm rates 90%+

| Sport | Family | Normal gap (SE), legs | Table gap (SE), legs | Bucketed table `pb` gap (SE) |
|---|---|---|---|---|
| NBA | dog + spread + o | **−2.73 (1.30)**, 789 | +0.11 (1.35), 593 | +0.07 (1.40) |
| NBA | favourite fails to cover + o | **−3.49 (1.38)**, 789 | +0.14 (1.31), 526 | −0.75 (1.37) |
| NCAAB | dog | −1.02 (0.52), 5,799 | −0.26 (0.55), 5,799 | −0.35 (0.57) |
| NCAAB | favourite | **−1.50 (0.43)**, 5,799 | −0.34 (0.43), 5,799 | −0.86 (0.39) |
| NFL | dog | +0.85 (0.45), 4,340 | −0.48 (0.43), 6,008 | −0.48 (0.45) |
| NFL | favourite | +0.67 (0.45), 4,340 | +0.08 (0.43), 5,851 | −0.04 (0.43) |
| NCAAF | dog | −1.36 (2.23), 458 | −1.73 (3.33), 310 | −1.40 (3.31) |
| NCAAF | favourite | +0.17 (1.13), 458 | +1.21 (1.45), 400 | +0.65 (1.88) |

The NCAAB `pm` arm overrates favourite caps by −2.70 (0.42). Splitting the table by spread size (`pb`) never beats the plain table. **Use the plain line-relative table for spreads too.**

### 4.3 NHL extreme totals, by offset (94 games, 14 dates, Dec 2–21)

| Rung | Thresholds | Hit % | Normal % | Table % | Table `pq` % |
|---|---|---|---|---|---|
| NO Over line + 2 | 7.5–8.5 | 77.7 | 81.6 | 76.9 | 76.5 |
| NO Over line + 3 | 8.5–9.5 | 85.1 | 91.2 | 88.1 | 88.1 |
| **NO Over line + 4** | **9.5–10.5** | **89.4** | **96.4** | **92.1** | 92.6 |
| YES Over line − 3 | 2.5–3.5 | 90.4 | 91.3 | 87.4 | 87.0 |
| YES Over line − 4 | 1.5–2.5 | 96.8 | 96.5 | 96.5 | 96.1 |

Ten of 94 games went over line + 4. Under the normal's 96.4% that has probability 0.002; under the table's 92.1%, 0.21; under 89.4%, 0.54. The booster Blaine named (NHL NO Over 9.5, filtered by goalies, xG and referees) is a filtered subset of this rung. The filter's own graded record is not in this panel, so this result does not grade it. It does say the **unfiltered base rate is 89–92%, not 96%**, so a 9.5 booster needs the filter's graded record before it counts as a 90%+ leg. The prototype marks every NHL table `THIN_TABLE` (fewer than 300 earlier games), takes the lower of table and normal, and sets `eligible_90` false. The table SE at this sample is about 3 pp, so this is a caution, not a promotion candidate.

---

## 5. Execution: what the spread costs a ticket

Ticket-level numbers come from `stage_c_placed_tickets.jsonl`, restricted to the 54 placed tickets (9 dates) whose every leg had a tight tracked quote. The median ticket had 31 tracked legs.

| Measure | Median | p10 | p90 |
|---|---|---|---|
| Product of mids ÷ product of asks | 0.748 | 0.645 | 0.871 |
| Same, normalised to 16 legs | 0.847 | — | — |
| Ask multiple | 178.1x | — | — |
| Expected misses (Σ 1 − mid) | 4.7 | — | — |
| Ticket probability at mids (independence) | 0.49% | — | — |

The 54 tickets sum to 1.72 expected wins at mids. Outcome columns in this file are placeholders, so no hit rate is claimed.

**Golden example** (unit test): three NO legs at 93/92, 95/93 and 92/90c (ask/bid). The product of asks is 0.81282 (1.230x) and the product of mids is 0.791245 (1.264x), so retention is 0.9735. On a $10 stake the spread costs $0.34 of payout. At the same per-leg spread over 16 legs, retention is 0.866. The RFQ haircut is separate (CLA-311: under 25x the RFQ fills at the product of asks; CLA-175/265). `haircut_retention` = posted multiple ÷ ask multiple fills in once the quote is known.

Rejected execution ideas, from CLA-191 and not re-tested here: maker-side NO resting at the tails (no fills on disk; the measured "tax" on our legs equals the half-spread), recency-weighted books, and win-chance-point move buckets.

---

## 6. Prototype specification

### 6.1 Feature definitions

| Field | Definition | Applies to |
|---|---|---|
| `mid` | (ask + bid)/2 when 0 ≤ ask − bid ≤ 0.05, else null | Every Kalshi leg, own side |
| `p_leg` | `mid` (tight only); null on wide or one-sided quotes | Leg probability for all builders |
| `p_prop`, `p_power` | Proportional and power devig of (ask, 1 − bid) | Logged only |
| `tier` | `T96` (p ≥ 0.96), `T90` (0.90–0.96), `T85` (0.85–0.90), `BELOW85`, `WIDE`, `UNPRICED` | Probability floor check |
| `fair_price`, `worst_ask` | `mid`; ceil-to-cent(`mid` + 0.02) | Pre-bet display |
| `half_spread_c`, `ln_ask_over_mid` | 50 × (ask − bid); ln(ask/mid) | Spread cost |
| `model_gap_pp` | 100 × (`cal_p` − `p_leg`) | Audit |
| `prot_required` | Player prop and side YES | `*PROT` rule |
| `kalshi_ok` | Core sport and not NCAAB | Kalshi ticket eligibility |
| `dabble_ref_p` | `p_leg` if tight, else null (the Dabble builder falls back to its engine probability, never NCAAB `cal_p`) | Dabble |
| `p_table` | Earlier-games share of (outcome − line) on the leg's side of (threshold − line), ties counted half | Tail totals and spreads |
| `p_normal` | Φ((threshold − line)/SD) on the leg's side, the live formula's shape | Cross-check |
| `p_tail` | `p_table` if `table_n` ≥ 300, else min(`p_table`, `p_normal`) | Booster probability |
| `eligible_90` | `p_tail` ≥ 0.90 and `table_n` ≥ 300 | Booster 90% floor |

### 6.2 Flags and thresholds

| Flag | Level | Condition | Action in shadow |
|---|---|---|---|
| `WIDE_QUOTE`, `NO_BID` | leg | width > 5c, or no bid | `p_leg` null; leg cannot meet a probability floor |
| `EMPTY_BOOK_BID_LT_30` | leg | own-side bid < 30c | Log (CLA-213) |
| `PLACE_PROT_TWIN` | leg | YES player prop priced from a non-`*PROT` ticker | Price from the twin's mid; buy the `*PROT` ticker |
| `MODEL_ABOVE_MID_3PP` | leg | `model_gap_pp` ≥ 3.0 | Log; `p_leg` stays the mid |
| `SPORT_NOT_CORE` | leg, ticket | sport outside the six | BLOCK |
| `THIN_TABLE` | tail leg | `table_n` < 300 | `p_tail` = lower arm; not 90%-eligible |
| `NORMAL_ABOVE_TABLE_2PP` | tail leg | `p_normal` − `p_table` ≥ 2 pp | Log; shows where the live sharp anchor overstates |
| `PROTECTED_PICKS_OFF` / `_UNKNOWN` | ticket | Protected Picks false or not recorded | BLOCK |
| `YES_PROP_NOT_PROT` | ticket | any `prot_required` leg without `*PROT` | BLOCK |
| `NCAAB_ON_KALSHI_TICKET` | ticket | NCAAB leg on a Kalshi ticket | BLOCK |
| `LEG_NOT_TIGHT` | ticket | any leg without a tight quote | WARN |
| `NOT_16_LEGS`, `UNPRICED_LEG` | Dabble slip | leg count ≠ 16, or a leg without probability | BLOCK |

In shadow, "BLOCK" is a verdict label only. Nothing in the prototype alters or stops a ticket.

### 6.3 Pseudocode (as implemented)

```
for leg in candidates:                                  # after the existing gate, before any RFQ
    row = price_leg(leg)                                # 6.1 leg fields + flags
    if leg is tail total/spread:
        table = LineTable(residuals of same sport, settled before slate date)
        row |= tail_leg(sport, fam, line, thr, table, sd_live)
    emit row -> research/shadow/cla281_pricing/<slate>_legs.jsonl

builder:  leg qualifies for floor F only if (row.p_leg or row.p_tail) >= F and tier != WIDE
          ceiling rung = pick_ceiling_rung(player_rungs, exposure, cap)
          if None -> next player (never a tighter rung on the same player)

ticket:   t = ticket_audit(rows, stake_usd, protected_picks, posted_multiple)
          emit t -> research/shadow/cla281_pricing/<slate>_tickets.jsonl
dabble:   s = dabble_slip(16 legs with p = dabble_ref_p or engine p)
post-mortem: join result on leg and ticket ids after settlement
```

### 6.4 Shadow output schemas

**Leg, `cla281.price_leg.v1`** (one JSON line per candidate leg): `schema`, `shadow_only` (true), `action` ("shadow_only"), `leg` (ticker:side), `ticker`, `sport`, `side`, `leg_class` (`floor_yes`, `ceiling_no`, `tail_total_no`, `tail_total_yes`, `tail_spread_no`, `tail_spread_yes`, `moneyline_yes`), `is_prot`, `prot_required`, `slate`, `ask`, `bid`, `width_c`, `tight`, `mid`, `p_prop`, `p_power`, `p_leg`, `p_src` (`kalshi_mid_tight`, `kalshi_mid_wide`, `none`), `tier`, `fair_price`, `worst_ask`, `half_spread_c`, `ln_ask_over_mid`, `cal_p`, `model_p`, `model_gap_pp`, `flags[]`, `kalshi_ok`, `dabble_ref_p`, `result` (0/1/null).

**Tail leg, `cla281.tail_leg.v1`**: `schema`, `shadow_only`, `action`, `sport`, `slate`, `game`, `fam` (`T_CEIL`, `T_FLOOR`, `S_FAVCAP`, `S_DOGCAP`), `line`, `thr`, `p_normal`, `p_table`, `table_n`, `p_tail`, `eligible_90`, `flags[]`, `kalshi_ok`, `result`.

**Ticket, `cla281.price_ticket.v1`**: `schema`, `shadow_only`, `action`, `ticket_id`, `venue`, `slate`, `stake_usd` (dollars), `n_legs`, `n_priced`, `n_tight`, `all_tight`, `prod_ask`, `prod_mid`, `p_ticket` (independence; same-game legs need the copula overlay), `exp_miss`, `ask_multiple`, `mid_multiple`, `spread_retention`, `ln_spread_tight`, `spread_retention_16`, `spread_cost_usd`, `posted_multiple`, `haircut_retention`, `return_per_usd_at_mid`, `weakest[]` (three lowest `p_leg`), `flags[]`, `verdict` (`PASS`/`WARN`/`BLOCK`), `won`.

**Dabble slip, `cla281.dabble_slip.v1`**: `schema`, `shadow_only`, `action`, `slip_id`, `slate`, `n_legs`, `p_all_hit_indep`, `exp_miss`, `min_p`, `flags[]`, `verdict`.

Readers: the parlay builder reads `p_leg`, `tier`, `p_tail`, `eligible_90`, `kalshi_ok` and `prot_required`. The Dabble builder reads `dabble_ref_p`. The pre-bet audit reads the ticket row. The post-mortem joins `result` and `won`.

### 6.5 Unit tests (19, in `test_cla281_pricing_proto.py`; not executed)

- **Devig**: three panel rows reproduce `p_prop` and `p_power` to 4 dp; the mid lies between the two; the 5c tight rule.
- **Leg pricing**: a YES floor carries `PLACE_PROT_TWIN`, tier T90, worst ask 93c and model gap 0.52; a `*PROT` ticker clears the flag; a Dec 27 NO ceiling matches its shadow row; a wide quote gives no probability; the 3 pp model flag; NCAAB is not Kalshi-eligible; a non-core sport is flagged.
- **Tail**: table tie handling; a thin table takes the lower arm and is not 90%-eligible; the normal-above-table flag fires on a fat right tail.
- **Ticket**: retention, 16-leg retention, $ spread cost and expected misses against jq golden values; Protected Picks off or unknown blocks; a non-`*PROT` YES prop blocks; NCAAB blocks on Kalshi.
- **Rules**: a capped safer rung returns nothing (switch player); Dabble needs exactly 16 legs.

---

## 7. Promotion criteria

No research change goes live until Blaine has seen it and said yes. The ladder is shadow → audit WARN → builder input. Promotion requires a forward t-stat ≥ 3.0 on data after Dec 26, with every version counted in the multiple-testing ledger.

| Component | Shadow → WARN | WARN → builder input | Retire |
|---|---|---|---|
| `p_leg` = tight mid as the leg probability and floor check | Already the evidence-backed rule (CLA-103/184/191/265/273 and here). WARN when a builder's claimed probability exceeds `p_leg` by 1 pp or more on a 90%+ leg | 30 forward dates in which legs the mid rates 90%+ stay within ±1.0 pp, and legs the builder admits on the ask but not the mid hit at least 1.5 pp under 90% (t ≥ 3 on the difference) | Mid gap outside ±1.5 pp at 3 SE over 30 dates |
| Tail table (`p_tail`) for boosters | Already in shadow. WARN on `NORMAL_ABOVE_TABLE_2PP` legs | Per sport: 300+ flagged forward legs on 30+ dates, flagged legs hit at least 2.0 pp under `p_normal` with t ≥ 3, and the table within ±1.0 pp. MLB is first, from April 2027. Nothing else in season is ready (NFL ceilings show no gap; NBA and NCAAF are too small) | Flag fires on under 2% of legs for 30 dates |
| NHL extreme totals caution | WARN now on any NHL total leg claimed ≥ 0.93 without a graded filter record | 150+ forward NHL line + 4 legs; hit ≤ 92% with t ≥ 3 against the claimed probability | 150 legs hitting within 1 pp of claim |
| Ticket spread audit | Report-only now | Not proposed as a gate | — |
| NCAAB `cal_p` exclusion as a leg probability | WARN now | 20 forward NCAAB dates with `cal_p`-rated 90%+ legs ≥ 2 pp under claim at t ≥ 3 | Gap within ±1 pp over 20 dates |
| Devig-mode selector; power or proportional as `p_leg` | Rejected | — | — |

Holdout: the 787-leg Dec 27 file is the untouched holdout for the leg components. It should be graded once, as the first forward date, when the standing order allows Dec 27 results to be opened.

### 7.1 Multiple-testing ledger entries for this brief

Twelve versions were scored:

- Leg-probability arms: tight mid, power devig, proportional devig, ask, production `cal_p`, walk-forward devig selector (6).
- Tail arms: line-centred normal, table `pt`, table `pq`, `min(pn, pt)`, bucketed spread table `pb`, `pm` (6).

The headline results that clear 3 SE after counting twelve are: MLB normal ceilings and floors, NFL floors, NCAAF floors, NCAAB `cal_p`, and NCAAB favourite-cap normal. The selector loss (2.4 and 2.7 SE) supports rejection only, which needs no correction. The NBA spread and NHL results are below 3 SE and are cautions.

---

## 8. Limitations

1. **The prototype has not been run.** Its arithmetic matches the jq programs line for line, and the tests assert jq-derived values. Run the tests before anything reads its output.
2. **The panels were built by an earlier session of this brief, and its programs were lost.** Fields were re-verified (section 2.1). The exact construction of the `pq`, `pm` and `pb` arms is unknown, so they are comparison arms only. The prototype's `LineTable` is the specification; it must be checked against `tail_*.jsonl` `pt` values before use.
3. **Kalshi panels cover NBA and NHL props and NCAAB game lines on 17–20 December dates.** NFL, NCAAF and MLB have almost no tight 90%+ Kalshi legs on disk. `*PROT` series have no bid history, so protected floors are priced only through the standard twin (CLA-205/210/276 found `*PROT` YES under 96c weaker than its twin; that haircut is outside this brief).
4. **MLB tail data ends Aug 2025**, from a consensus cache with a few percent in-game prices (CLA-046). NHL has 94 lined games.
5. **Ticket outcome and stake columns in stage C are placeholders.** Only price-product measures are reported.
6. **Independence is assumed in `p_ticket`.** Same-game correlation is handled elsewhere (CLA-104/087).
7. **Production code was not re-read this run.** The live sharp-anchor shape is taken from CLA-191's reading of `prewarm_pool.py` at about 02:07 PT on Dec 27.

---

## 9. Files

- Report: `research/claude_architect/reports/cla-281_implementation_prototype_b_pricing_devigging_execution.md`
- `research/claude_architect/reports/CLA-281_scripts/`
  - `cla281_pricing_proto.py`: the prototype (not executed)
  - `test_cla281_pricing_proto.py`: 19 unit tests (not executed)
  - `README.md`: jq programs, field checks, traps
  - `out/`: the panels and the Dec 27 shadow file described in 2.1
