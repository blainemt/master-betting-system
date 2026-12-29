# CLA-418 — Failure-mode and post-mortem review: contested vs uncontested rebound share (catalog item NBA-02)

Claude Architect, worker 3. Written December 27, 2026, 9:43–10:05 PM PT. Research, spec and prototype only.

**Hard override in force:** no live bets, no RFQs, no production or live-model code changes. I touched no production file, no SQLite database (`master.db`, `pm.db`, `snapshots.db` or any other), no `-wal`/`-shm` file, no order, daemon or git state. **No result for a game dated December 27, 2026 or later was opened.** A ticket was kept only if every leg's ticker date token (`-26DEC26…`) was December 26 or earlier and no leg was `unfinalized`. I parsed the date from the ticker, not from `slate_date`.

This is the fourth brief on this stat:

- **CLA-139:** the play-by-play twin.
- **CLA-229:** the shadow prototype.
- **CLA-324:** leg-selection rules.
- **CLA-418 (this brief):** the first to start from the **settled tickets we actually placed**. It asks which rebound legs cost us tickets, and whether a contested-share rule would have saved any.

Evidence labels:

- **[M]** measured in this run.
- **[C]** cited from an earlier report.
- **[P]** proposed, not tested.

`python3` was refused in this worker, so every number comes from single-line inline `jq` programs. They are saved verbatim in `CLA-418_scripts/README.md`.

---

## 1. Executive summary

1. **Verdict: no contested-share failure cost us a ticket that a share rule could have saved in expectation. The rebound legs that did cost tickets broke today's structural rules, not a micro-stat rule.**
   - **Data:** 317 settled Kalshi tickets carried NBA rebounds legs (Oct 21 – Dec 26). They held $667.93 of stake and 3,065 rebounds ticket-legs, which reduce to 1,371 unique (market, side) legs with an ask. Only 3 of the 317 tickets won [M].
   - **Rebounds-only kills:** 17 tickets lost *only* to rebound legs, and 9 of them lost to exactly one rebound leg [M].
   - **Contested-share rules:** across all of them, the best rule (`CTW_HI`, the guard version, which flags the same ticket) rescues **1 ticket** if the flagged leg is simply dropped. With a replacement leg at the same ask, it rescues **0.84 tickets in expectation** [M].
2. **Every placed rebound leg that missed would be excluded by today's rules.**
   - Of 1,421 unique placed rebound legs, 1,368 break at least one current rule:
     - a NO ceiling;
     - a YES leg off the `*PROT` series;
     - a `*PROT` floor under 96c.
   - The 53 compliant legs (`*PROT` YES with an ask of 96c or more) went **53 for 53**.
   - All 165 misses were on legs that break a rule [M].
   - Measured by mean ask, placed `*PROT` floors at 96c+ went 45 of 45. At 90–96c they hit 84.9% against a 92.4% ask, **−7.4 ± 2.7 points**, clustered by game, 106 legs [M]. This matches CLA-296 and CLA-324 [C].
3. **What killed the 17 rebounds-only tickets** [M]:
   - **Dec 26: five rebound NO ceilings at 85–87c** (D. Daniels 12, N. Claxton 10, A. Bailey 8, B. Miller 8, W. Carter Jr. 12).
     - Each sat on 10–11 of that day's 36 rebound tickets.
     - Together they killed 6 tickets outright, holding $29.93 of stake at posted multiples of 15× to 101×.
     - Today's standing order already bans player NO ceiling traps.
   - **Dec 25: Giannis Antetokounmpo 8+ rebounds, `*PROT`, 90c.** It was the *only* miss on 4 tickets (D25_50, D25_100, D25_500, D25_1000; $1.50 each).
     - Its cushion (as-of expected rebounds ÷ rung) was about 1.55. The CLA-323 anchor gate needs 3+.
   - **Dec 26: A. Thompson 4+, standard (non-`*PROT`) YES at 93c.** It was the sole miss on D26W3_90_MAX ($5, 10.2×).
   - **Nov 2 and Nov 29–30 (before today's rules):** B. Miller 2+ at 97c (sole miss on 2 tickets), A. Sengun 4+ at 96c, D. Fox 2+ at 61c, and one ticket killed by four standard YES floors.
4. **The contested / uncontested split carries no failure-mechanism signal.**
   - On 840 box-matched placed legs, misses lost contested-like and uncontested rebounds in the same proportion. YES-floor misses fell to 36% and 32% of the hit rate. NO-ceiling busts rose 81% and 85%.
   - The in-game contested share was unchanged: misses 0.485 vs hits 0.454 against as-of 0.44–0.45, and conversion-only misses gap −0.043 [M].
   - Miss rate by share class is flat: HI 11.0%, LO 10.4%, MID 12.1%, THIN 12.7% [M].
   - The cause of a miss is a rebound-volume or minutes event, not which kind of rebound the player lost:
     - YES misses: 44 conversion at normal minutes, 9 short minutes, 7 early exits, 50 without a box score.
     - NO busts: 25 conversion, 11 minutes surges, 19 without a box score.
5. **Flag contrasts on placed legs: none reaches |z| = 2** [M]:
   - Guard `CTW_HI` on NO ceilings: −5.9 ± 4.6 points vs the rest (60 legs).
   - Guard `CTW_HI` on `*PROT` floors: −12.9 ± 10.4 (13 legs).
   - `OPP_CRASH` on standard YES at 90c+: −9.6 ± 5.4 (36 legs).
   - `CTW_LO` changes sign between `*PROT` floors (+4.1) and standard YES (−3.8). That is noise.
6. **Walk-forward (expanding shift per flag, scored only on later dates; Brier vs the ask)** [M]:

   | Flag | Legs scored | Brier, ask → rule | Summed ΔBrier |
   |---|---:|---|---:|
   | `G_CTW_HI` | 81 | 0.1231 → 0.1230 | −0.01 ± 0.30 |
   | `CTW_HI` | 289 | — | +0.14 ± 0.20 |
   | `CTW_LO` | 315 | — | +0.34 ± 0.37 |
   | `OPP_CRASH` | 119 | — | +0.15 ± 0.40 |

   Only the price-band haircut on 90–96c `*PROT` floors helps: 0.1527 → 0.1443, −0.63 ± 0.44, on 75 legs over 4 dates.
7. **Passed winners (the two-sided view)** [M]:
   - A NO-ceiling ban passes 428 winners to avoid 53 misses: −3.3 ± 6.9 net against equal-ask replacements. The ban is not a per-leg accuracy gain.
   - Its value comes from replacing an 86c leg with a 96c+ `*PROT` anchor: +38.6 net misses against 97% replacements, and 6 tickets rescued with no won ticket touched. The multiplier drops as a result.
   - Contested-share vetoes pass 51–315 winners each, for net equal-ask gains between −1.5 and +3.5 misses, all inside 1.2 SE.
8. **Fixes** (§9; all shadow until Blaine approves):
   - F1: hard-block rebound NO ceilings in the pre-bet lint.
   - F2: admit `*PROT` rebound floors only at 96c+.
   - F3: block standard-series YES rebound legs.
   - F4: one rebound leg on at most 40% of a wave's tickets.
   - F5: a shadow low-minutes caution. As-of mean minutes under 20 on a 90c+ YES floor ran −10.4 ± 4.6 on 63 tracked legs, but only −2.9 ± 4.6 on 39 placed legs.
   - F6: contested share stays a logged field at weight 0.
   - F7: a nightly rebound post-mortem tagger (schemas in §10, already run on real data).
9. **Promotion.** Nothing here clears forward t ≥ 3.0.
   - F1–F3 enforce standing orders that already exist, so they need no t-statistic, only lint enforcement.
   - To confirm the guard-share −5.9 point lead at t = 3 would take about 280 flagged NO-ceiling legs if they were independent, and roughly 500 with game clustering. At the Dec 3–26 rate (60 flagged unique legs in 24 days) 500 legs takes about 29 weeks, which is the rest of the season. F1 removes the population anyway.
   - **Recommendation: close NBA-02 as a selection signal.**

Protected Picks stays on for every ticket, and `*PROT` stays mandatory on every YES player prop. Dabble stays at exactly 16 legs (§8). Every stake here is in dollars.

---

## 2. Data, coverage and timing guards

### 2.1 Sources [M]

| Source | Use |
|---|---|
| `CLA-295_scripts/full_audit_graded.jsonl` | 568 graded tickets with per-leg ticker, side, class (`prot_floor_yes`, `std_prop_yes`, `prop_no_ceiling`), ask, mid and outcome. 566 Kalshi tickets pass the holdout guard; 317 carry rebound legs. |
| `CLA-305_scripts/ticket_legs_rung.jsonl` | Stake per ticket (the audit file's `stake_usd` is 0.00 on every row). |
| `data/real_kalshi_combos.jsonl` (`grep` + `jq`, read-only) | Posted multiple, max payout, tag and the `protected_picks` flag per combo. Multiples were found for 225 of the 317 rebound tickets. |
| `CLA-229_scripts/stage_b_asof.jsonl` | As-of features from strictly earlier games: share `csh`, shrunk deviation `cz`, offensive share z `oz`, mean minutes `pmin`, rebounds per 36 `r36`, opponent offensive-rebound rate `opp_orb`. History rows (`tg == 0`) also carry the game's own box line (`act`); target rows (`tg == 1`) cover Dec 22, 23 and 25 legs. |
| `CLA-324_scripts/fwd_dec26_reb.jsonl` | Dec 26 features from games through Dec 25 (no Dec 26 box score on disk). |
| `CLA-229_scripts/stage_a_pg.jsonl` | In-game rebound context per player-game (rebounds by miss type), for the mechanism test. |
| `CLA-229_scripts/legs229.jsonl` | 3,744 tracked Kalshi rebound legs, Dec 3–25: the tracked universe of passed legs. |
| `CLA-055_scripts/legs_graded.jsonl` | Graded Dabble legs (21 rebound legs). |

### 2.2 Feature definitions (frozen in CLA-139 / CLA-229, not re-tuned) [C]

| Name | Definition |
|---|---|
| `csh` | (all offensive rebounds + defensive rebounds off paint or blocked misses) ÷ all rebounds, over the player's earlier games. These are "contested-like" boards in the play-by-play twin. Position means before Dec 27: C 0.510, F 0.473, G 0.424. |
| `cz` | `((cl + 40·m_csh)/(n + 40) − m_csh) × 10`, the shrunk deviation from the position mean |
| `CTW_HI` / `CTW_LO` | `gms ≥ 8` and `cz ≥ 0.156` / `cz < −0.231` (terciles frozen in CLA-139) |
| `G_CTW_HI` | `CTW_HI` and position G |
| `OPP_CRASH` | `opp_orb ≥ 0.2936` (top tercile, CLA-139) |
| cushion (this brief) | `pmin × r36 / 36 / rung`, a cruder version of CLA-323's minutes × 65/36 × conversion ÷ rung |

True NBA tracking contested rebounds (`leaguedashptstats`, `PtMeasureType=Rebounding`) are still not on disk, and web access is withheld in this runner. So, like CLA-139, this is a null for the **twin**, not for the tracking stat [C].

### 2.3 Coverage [M]

| Item | Count |
|---|---:|
| Tickets with rebound legs / won | 317 / 3 |
| Rebound ticket-legs / misses / voids | 3,065 / 367 / 24 |
| Unique (market, side) with an ask, non-void | 1,371 (481 NO ceilings, 242 `*PROT` floors, 648 standard YES) |
| Ticket-legs with as-of features | 2,670 (box 1,570, target rows 415, Dec 26 forward 685) |
| Ticket-legs without features | 395, mostly Nov 20–30 (no ESPN summaries on disk) and 41 Dec 23 legs |
| Box-matched unique legs (mechanism test) | 840 |

Misses per rebound ticket: 0 → 3, 1 → 25, 2 → 30, 3 → 27, 4 → 39, 5 → 31, 6+ → 162. As in CLA-410's NFL review, most losing tickets had many misses. Only tickets whose misses were *all* rebound legs can be rescued by any rebound rule.

---

## 3. Ticket-level failure attribution

### 3.1 How much of the loss is rebounds? [M]

On these 317 tickets, rebound legs were 3,065 of 18,330 ticket-legs (16.7%) and 367 of 3,094 misses (11.9%). Exposure-weighted (one row per ticket-leg), misses against the ask:

| Class | Ticket-legs | Misses | Ask-implied | Excess |
|---|---:|---:|---:|---:|
| `prop_no_ceiling` | 966 | 142 | 115.4 | **+26.6** |
| `prot_floor_yes` | 833 | 85 | 70.3 | **+14.7** |
| `std_prop_yes` | 1,088 | 121 | 138.2 | −17.2 |

The NO-ceiling excess is mostly one day: five Dec 26 ceilings busted, each copied onto 10–11 tickets. The `*PROT` excess is the 90–96c band (§4.1).

### 3.2 The 17 tickets killed only by rebound legs [M]

| Ticket tag | Leg date | Legs | Misses (all rebounds) | Stake | Posted multiple | Rebound legs that missed |
|---|---|---:|---:|---:|---:|---|
| D25_50 / D25_100 / D25_500 / D25_1000 | Dec 25 | 8 / 10 / 15 / 17 | 1 each | $1.50 each | 2.6× / 3.3× / 6.5× / 8.8× | Giannis 8+ `*PROT` YES, 90c |
| D26W3_90_MAX | Dec 26 | 27 | 1 | $5.00 | 10.2× | A. Thompson 4+, standard YES, 93c |
| D26_COS089_20 | Dec 26 | 20 | 3 | $4.99 | 33.7× | Daniels NO 12, Claxton NO 10, Carter NO 12 |
| D26W2B_F80_17X | Dec 26 | 24 | 4 | $4.99 | 17.2× | Daniels, Claxton, Bailey NO 8, B. Miller NO 8 |
| D26W2B_F85_15X | Dec 26 | 23 | 4 | $4.99 | 14.9× | Daniels, Claxton, Bailey, B. Miller |
| D26W4_100X | Dec 26 | 41 | 4 | $4.98 | 100.6× | Claxton, Bailey, B. Miller, Carter |
| D26W4_MAX99X | Dec 26 | 41 | 4 | $4.98 | 98.4× | Claxton, Bailey, B. Miller, Carter |
| D26W3_80_MAX | Dec 26 | 32 | 5 | $4.99 | 61.9× | all five NO ceilings |
| (untagged) ×2 | Nov 2 | 33 / 38 | 1 each | $1.39 each | 9.9× / 13.6× (max payout ÷ stake) | B. Miller (CHA) 2+, standard YES, 97c |
| (untagged) | Nov 29 | 45 | 1 | $1.08 | ~1,330× | D. Fox 2+, standard YES, 61c |
| (untagged) | Nov 30 | 14 | 1 | $2.50 | 2.8× | A. Sengun 4+, standard YES, 96c |
| (untagged) | Nov 2 | 15 | 2 | $2.79 | ~39× | Adebayo 10+ at 65c, Larsson 4+ at 77c |
| (untagged) | Nov 2 | 41 | 4 | $1.34 | ~1,040× | Edgecombe 4+, Wiggins 2+, Sabonis 10+, F. Wagner 4+ |

Total stake on the 17 tickets: $51.40.

- All seven Dec 26 tickets above were logged with `protected_picks: false` in their `combo_fill` row.
- Over all Dec 26 fills, 21 of 39 rows say `false`; on Dec 25, 6 of 22 do [M].
- Several of these Dec 26 tickets carried `KXNBAREBPROT` legs. A fill row saying `false` while the legs are `*PROT` is a logging or enforcement mismatch worth a lint code (F7).

### 3.3 The share features of the ticket-killing legs [M]

| Leg | Class | Share class | Opponent crash? | Mechanism |
|---|---|---|---|---|
| Daniels NO 12 (G) | NO ceiling | **HI** (cz +1.11) | yes (0.334) | no box (Dec 26) |
| Bailey NO 8 (G) | NO ceiling | **HI** (+0.42) | no | no box |
| Claxton NO 10 (C) | NO ceiling | HI (+0.31) | no | no box |
| B. Miller (LAC) NO 8 (F) | NO ceiling | **LO** (−1.05) | yes | no box |
| Carter NO 12 (C) | NO ceiling | **LO** (−0.30) | yes | no box |
| Giannis 8+ (F) | `*PROT` 90c | MID (−0.02) | no (0.293, just under the cut) | no box |
| A. Thompson 4+ (G) | standard 93c | HI (+0.23) | no | no box |
| B. Miller (CHA) 2+ (F) | standard 97c | THIN (6 games) | no | 31 min, 1 rebound (conversion) |

The five Dec 26 NO busts split three HI and two LO. A share rule in either direction catches at most half of them, and passes the winners in the same cells (§5). The two guards with HI share (Daniels, Bailey) are the only pattern. Bailey's NO 8 also busted on Dec 3 (cz +0.33): two busts by one player. That is an anecdote, not a test.

---

## 4. Leg-level cells

### 4.1 Class × protected or market ask band, unique legs, clustered by game [M]

| Class | Band | n | Hit | Ask | Hit − ask | Brier |
|---|---|---:|---:|---:|---:|---:|
| `*PROT` floor | 96c+ | 45 | **1.000** | 0.974 | +2.6 | 0.0008 |
| `*PROT` floor | 90–96c | 106 | 0.849 | 0.924 | **−7.4 ± 2.7** | 0.1337 |
| `*PROT` floor | 80–90c | 84 | 0.857 | 0.854 | +0.3 ± 4.5 | 0.1212 |
| standard YES | 96c+ | 40 | 0.950 | 0.968 | −1.8 ± 3.4 | 0.0476 |
| standard YES | 90–96c | 292 | 0.945 | 0.925 | +2.1 ± 1.3 | 0.0519 |
| standard YES | 80–90c | 234 | 0.868 | 0.856 | +1.2 ± 2.1 | 0.1135 |
| standard YES | under 80c | 82 | 0.671 | 0.696 | −2.5 ± 5.8 | 0.2187 |
| NO ceiling | 96c+ | 28 | 1.000 | 0.975 | +2.5 | 0.0007 |
| NO ceiling | 90–96c | 203 | 0.951 | 0.921 | +3.0 ± 1.6 | 0.0483 |
| NO ceiling | 80–90c | 213 | 0.854 | 0.861 | −0.7 ± 2.2 | 0.1222 |
| NO ceiling | under 80c | 37 | 0.676 | 0.731 | −5.5 ± 7.3 | 0.2116 |
| All `*PROT` floors | | 242 | 0.880 | 0.904 | −2.4 ± 2.2 | 0.1049 |
| All standard YES | | 648 | 0.883 | 0.873 | +0.9 ± 1.3 | 0.0950 |
| All NO ceilings | | 481 | 0.890 | 0.883 | +0.7 ± 1.4 | 0.0908 |

Read: per leg, standard YES and NO ceilings are calibrated at the ask. The one mispriced placed cell is `*PROT` floors at 90–96c, the known protected-quote gap [C: CLA-296, CLA-324, CLA-394]. The 85–87c NO ceilings that killed the Dec 26 tickets came from a band that hits its ask (85.4% vs 86.1%). They lost tickets because 86c legs were stacked five deep, each copied onto 10+ tickets, not because the price was wrong.

### 4.2 Contested-share and opponent flags, flagged minus unflagged hit-minus-ask, unique legs with 8+ games, clustered by game [M]

| Class (n) | `CTW_HI` | `CTW_LO` | `G_CTW_HI` | big `CTW_HI` | `OPP_CRASH` | 90c+ `G_CTW_HI` | 90c+ `OPP_CRASH` |
|---|---|---|---|---|---|---|---|
| NO ceiling (416) | −1.8 ± 3.2 (146) | +2.6 ± 2.8 (142) | −5.9 ± 4.6 (60) | +2.0 ± 3.4 (86) | −3.2 ± 3.8 (90) | −4.0 ± 4.9 (30) | −3.8 ± 4.9 (42) |
| `*PROT` floor (226) | −2.3 ± 4.7 (66) | +4.1 ± 3.0 (91) | −12.9 ± 10.4 (13) | +1.3 ± 4.2 (53) | −4.3 ± 4.9 (52) | −1.2 ± 11.5 (9) | −3.5 ± 4.8 (33) |
| standard YES (295) | +2.7 ± 4.0 (99) | −3.8 ± 3.8 (117) | +3.7 ± 4.9 (29) | +1.5 ± 4.3 (70) | −6.6 ± 5.6 (65) | +2.4 ± 5.3 (21) | −9.6 ± 5.4 (36) |

That is 21 contrasts and none at |z| ≥ 2. Signs disagree across classes for `CTW_HI`, `CTW_LO` and `G_CTW_HI`. Only `OPP_CRASH` is negative in all three classes (−3.2, −4.3, −6.6), matching CLA-139's 3–4 point box effect. It is still below 1.8 SE everywhere, and it failed the CLA-139 holdout (+4.2 ± 5.2) [C].

---

## 5. Two-sided counterfactuals

For each rule: flagged unique legs, misses avoided, winners passed, and net misses saved against two replacements:

- **Equal ask** (`net_eq` = Σ(ask − hit), positive = the rule beats an equal-ask substitute; SE clustered by game).
- **A 97% replacement** (`net_q97` = Σ(miss − 0.03)). This assumes every flagged leg is replaced by a 96c+ `*PROT` anchor, which went 45/45 and 48/48 [M, C].

At ticket level:

- **Rescuable** = lost tickets whose every miss is flagged.
- **E_rescue** = expected rescues, Π of the replacement probabilities over the flagged legs on that ticket.
- **E_break** = expected wins lost on won tickets that carry flagged legs.
- **Drop payout** = the payout of rescued tickets if flagged legs were dropped without replacement, at stake × posted multiple × Π(ask of dropped legs). It is an upper bound: the ticket would have been rebuilt.

| Rule | Legs | Misses avoided | Winners passed | net_eq | net_q97 | Rescuable (stake) | E_rescue eq / 97 | Won tickets touched (E_break eq) | Drop payout |
|---|---:|---:|---:|---:|---:|---|---|---|---:|
| **SO_ALL** (any current-rule violation) | 1,326 | 158 | 1,168 | −2.4 ± 11.6 | +118.2 | 17 ($51.40) | 3.83 / 10.77 | 3 (0.81) | $420.24 |
| NOCEIL (rebound NO ceilings) | 481 | 53 | 428 | −3.3 ± 6.9 | +38.6 | 6 ($29.93) | 0.88 / 3.76 | 0 | $163.92 |
| PROT_LT96 (`*PROT` floor under 96c) | 197 | 29 | 168 | **+6.9 ± 5.3** | +23.1 | 4 ($5.99) | 2.53 / 3.54 | 0 | $18.88 |
| STD_YES (YES off `*PROT`) | 648 | 76 | 572 | −6.0 ± 8.3 | +56.6 | 7 ($15.48) | 2.12 / 4.52 | 3 (0.81) | $335.10 |
| YES_LT90 | 407 | 71 | 336 | −1.8 ± 8.2 | +58.8 | 3 ($5.21) | 0.48 / 2.09 | 2 (0.49) | $369.97 |
| CUSH_LT3 (YES cushion under 3) | 584 | 68 | 516 | −1.3 ± 8.0 | — | 6 | 2.77 / — | 2 | — |
| CUSH_LT2 | 351 | 52 | 299 | +1.7 ± 6.9 | — | 6 | 3.55 / — | 2 | — |
| CTW_HI | 311 | 36 | 275 | +1.1 ± 5.4 | +26.7 | 1 ($5.00) | 0.59 / 0.83 | 1 (0.18) | $29.81 |
| CTW_HI, NO only | 146 | 18 | 128 | +0.6 ± 3.5 | +13.6 | 0 | 0 | 0 | $0 |
| CTW_LO | 350 | 35 | 315 | −1.5 ± 5.6 | +24.5 | 0 | 0 | 1 (0.17) | $0 |
| G_CTW_HI | 102 | 14 | 88 | **+3.5 ± 2.9** | +10.9 | 1 ($5.00) | 0.84 / 0.94 | 1 (0.18) | $42.56 |
| G_CTW_HI, NO only | 60 | 9 | 51 | +2.6 ± 2.5 | +7.2 | 0 | 0 | 0 | $0 |
| OPP_CRASH, YES only | 146 | 19 | 127 | +3.6 ± 4.4 | +14.6 | 0 | 0 | 0 | $0 |

How to read it:

1. **Against an equal-ask substitute, no rule beats the price by more than 1.3 SE.**
   - The two best are PROT_LT96 (+6.9 ± 5.3) and G_CTW_HI (+3.5 ± 2.9).
   - The PROT_LT96 effect is the known protected-quote gap. The G_CTW_HI effect would rescue one ticket (D26W3_90_MAX, through Thompson) at an expected 0.84.
2. **The q97 column is not evidence for any micro-stat rule.** Any rule that removes ~88c legs looks good against a 97% replacement. It measures the price of the leg, not the flag.
   - It is the right column only for the structural rules (F1–F3), whose purpose is exactly to swap sub-96c legs for 96c+ anchors.
   - The cost is multiplier. Each 86c → 97c swap divides the payout by about 1.13, so a five-leg swap shrinks it by about 1.8×.
3. **Two-sided at ticket level, only structural rules move ticket wins:**
   - SO_ALL turns 17 lost tickets into an expected 10.8 wins under 97% replacement (3.8 at equal ask), and puts 0.23 (0.81) of the 3 real wins at risk.
   - No share rule changes the expected ticket-win count by more than 0.8.
4. **Cushion gates (CLA-323's idea on the crude cushion) are a gate, not an edge.**
   - Net is about zero against the ask (−1.3 ± 8.0 and +1.7 ± 6.9).
   - By cushion class on placed YES legs: 3+ hit 93.5% vs 94.7% ask (31 legs); 2–3 hit 93.1% vs 91.9% (233); 1.5–2 hit 86.2% vs 88.0% (232); under 1.5 hit 83.2% vs 81.0% (119).
   - The ask already knows the cushion. That matches CLA-323's "class is a gate, book the mid" [C].

---

## 6. Miss mechanism: is the contested split where a leg fails? [M]

The 840 unique box-matched placed legs were joined to the game's own rebound-context counts. "Contested-like" means offensive rebounds plus defensive rebounds off paint or blocked misses, the same definition as `csh`. Rates are per 36 minutes played.

| Group | n | As-of `csh` | In-game share | In-game minus as-of (mean) | Contested-like /36 | Uncontested /36 |
|---|---:|---:|---:|---:|---:|---:|
| YES hits | 456 | 0.451 | 0.454 | −0.011 | 3.56 | 4.29 |
| YES misses | 55 | 0.439 | 0.485 | +0.006 | 1.28 (36% of hits) | 1.36 (32% of hits) |
| YES misses at normal minutes | 39 | 0.449 | 0.441 | −0.043 | 1.02 | 1.30 |
| NO held | 269 | 0.446 | 0.448 | −0.016 | 2.68 | 3.30 |
| NO busts | 34 | 0.452 | 0.443 | −0.000 | 4.85 (+81%) | 6.10 (+85%) |

- A YES floor miss is not "lost the contested battles." Both kinds of rebound collapse together, by the same factor.
- A NO-ceiling bust is not "won the contested battles." Both kinds nearly double.
- The game's share stays within about ±0.04 of the player's as-of share in every group.

That is why no share flag can separate misses from hits: the share is the one thing that does not move when a leg fails.

Mechanism tags from the shadow tagger on all 165 unique misses:

| Side | Conversion at normal minutes | Minutes short (6+) | Early exit (under 60% of minutes) | Minutes surge (6+) | No box score |
|---|---:|---:|---:|---:|---:|
| YES floors (110) | 44 | 9 | 7 | — | 50 |
| NO ceilings (55) | 25 | — | — | 11 | 19 |

Protected Picks can cover the 7 early exits at most. That matches CLA-323's 6 of 62 [C].

---

## 7. Walk-forward on placed legs [M]

For each flag and each leg date, a logit shift is fitted only on flagged unique legs from strictly earlier dates (shrunk (hits + 2)/(n + 4), at least 20 legs) and applied to that date's flagged legs. Unflagged legs keep the ask. Scoring covers only flagged legs that received a non-zero shift. The summed ΔBrier is rule minus ask (negative = better), SE clustered by game.

| Rule | Legs scored | Dates | Hit | Mean ask | Mean rule p | Brier ask | Brier rule | ΣΔBrier | Last shift (logit) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G_CTW_HI | 81 | 11 | 0.852 | 0.891 | 0.844 | 0.1231 | 0.1230 | −0.011 ± 0.301 | −0.35 |
| G_CTW_HI, NO only | 34 | 6 | 0.882 | 0.903 | 0.835 | 0.1012 | 0.1042 | +0.104 ± 0.278 | −0.52 |
| CTW_HI | 289 | 15 | 0.879 | 0.885 | 0.877 | 0.1015 | 0.1020 | +0.143 ± 0.200 | −0.05 |
| CTW_LO | 315 | 14 | 0.895 | 0.892 | 0.871 | 0.0900 | 0.0911 | +0.339 ± 0.374 | −0.00 |
| OPP_CRASH, YES | 119 | 14 | 0.849 | 0.897 | 0.880 | 0.1233 | 0.1246 | +0.155 ± 0.403 | −0.33 |
| PROT 90–96c (price band, control) | 75 | 4 | 0.827 | 0.924 | 0.846 | 0.1527 | **0.1443** | **−0.632 ± 0.444** | −0.79 |

Calibration on the flagged cells is visible in the hit / ask / rule-p columns. The guard flag ran 3.9 points under its ask, and the learned shift over-corrected to 0.844, so Brier did not move. The opponent flag ran 4.8 under its ask, but the shift was too small and too late. Only the `*PROT` price band improves on the ask, and that is a pricing fact already in the rulebook.

---

## 8. Passed winners in the tracked universe, and Dabble

### 8.1 Tracked rebound legs we did not necessarily place (`legs229`, Dec 3–25, standard series) [M]

| Cell | n | Hit | Ask | Games |
|---|---:|---:|---:|---:|
| YES 96c+ | 55 | 0.873 | 0.968 | 38 |
| YES 90–96c | 396 | 0.927 | 0.920 | 108 |
| YES 80–90c | 561 | 0.825 | 0.849 | 109 |
| NO 96c+ | 235 | 0.923 | 0.971 | 99 |
| NO 90–96c | 480 | 0.929 | 0.924 | 109 |
| NO 80–90c | 743 | 0.834 | 0.848 | 109 |

- Standard-series 96c+ rebound legs on the tracker under-hit (87.3% YES, 92.3% NO). Placed `*PROT` 96c+ floors went 45/45.
- The difference lies in which legs get placed and in protection, not in share:
  - 96c+ YES with `CTW_LO` went 11/11 and with `CTW_HI` 16/19, but with `OPP_CRASH` only 6/10 (7 games).
  - The seven tracked 96c+ YES misses are mostly low-minute or bench players on rung 2+: J. Alvarado (9.2 as-of minutes, 2+ at 99c, 0 rebounds in 11 minutes), N. Clifford (11.1 minutes, 6+ at 96c), J. Poole (19.7 minutes, 4+ at 98c), and I. Jackson (3 minutes, an early exit that Protection covers).
  - Only P. Siakam (36 minutes, 1 rebound) is a pure conversion miss by a starter.
- **Low-minutes lead (not a share effect):** tracked YES floors at 90c+ for players with as-of mean minutes under 20 hit **−10.4 ± 4.6** against the ask (63 legs, 47 games; 96c+ only: 10 of 14). Players with 20+ minutes are at or above the ask (93.7% vs 92.1%, 347 legs).
  - On placed legs the gap shrinks to −2.9 ± 4.6 (39 legs), and to −7.4 ± 7.4 on 20 placed `*PROT` legs.
  - This is the CLA-324 `C_LOW_MINUTES` caution seen from the failure side. It stays shadow (F5).

### 8.2 Dabble [M]

- The graded Dabble extract holds only **21 rebound legs** (Oct 21 – Dec 11: 17 less, 4 more). Less legs hit 64.7% against a 65.2% estimate.
- Only six had 8+ prior games and a share class (2 HI, 2 LO, 2 MID).
- `research/dabble_tracking/results_ledger.csv` has no rebound rows, and the 16 rebound-family rows in `picks_log.jsonl` are ungraded.

No Dabble inference is possible. The Dabble 16-leg rule (exactly 16 legs) is unaffected, and no share-based Dabble filter is proposed.

---

## 9. Concentration: what turned rebound misses into ticket losses [M]

Share of a day's rebound tickets carrying the single most-copied rebound leg: Dec 3 55%, Dec 17 57%, Dec 25 **64%**, Dec 26 **61%**.

| Missed leg | Date | Class / ask | Tickets carrying it | Sole-miss kills | Stake on those tickets |
|---|---|---|---:|---:|---:|
| B. Ingram 2+ (LAC) | Dec 26 | `*PROT` 95c | 13 | 0 | $63.91 |
| N. Claxton NO 10 | Dec 26 | NO 85c | 11 | 0 | $54.77 |
| Giannis 8+ | Dec 25 | `*PROT` 90c | 10 | **4** | $14.95 |
| A. Thompson 4+ | Dec 26 | `*PROT` 95c / standard 93c | 10 | **1** | $53.01 |
| A. Bailey NO 8 | Dec 26 | NO 85c | 10 | 0 | $49.82 |
| B. Miller NO 8 | Dec 26 | NO 87c | 10 | 0 | $49.88 |
| W. Carter Jr. NO 12 | Dec 26 | NO 86c | 10 | 0 | $49.78 |
| I. Okoro 2+ / P. Williams 2+ | Dec 3 | standard 77c / 75c | 12 each | 0 | $12.55 each |

Every leg in this table is under 96c. A 40% per-wave cap on any single leg (F4, the same cap CLA-410 proposed for NFL) would have limited the Giannis leg to about 9 of Dec 25's 22 rebound tickets, and each Dec 26 ceiling to about 14 of 36. With a cap alone the Dec 26 NO ceilings would still have killed tickets. F1 is what removes them.

---

## 10. Fixes, specification and shadow outputs

### 10.1 Rule set [P]. Shadow only until Blaine approves; nothing below changes live code.

| Id | Rule | Kind | Evidence | Expected effect (this panel) |
|---|---|---|---|---|
| **F1** | Pre-bet lint **hard-blocks rebound NO ceilings** (`KXNBAREB*` with side `no`) | Enforcement of an existing standing order ("no player NO ceiling traps") | Dec 26: 253 rebound NO-ceiling ticket-legs placed, 6 tickets killed by them alone | 6 lost tickets rescuable; E +3.8 wins with 96c+ replacements; 0 wins put at risk |
| **F2** | Admit `*PROT` rebound floors only at **protected ask ≥ 0.96** | Existing rule (CLA-276 / 296 / 324) | 90–96c: −7.4 ± 2.7, walk-forward ΔBrier −0.63 ± 0.44; 96c+: 45/45 | 4 single-miss tickets (Giannis) rescuable, E +3.5 |
| **F3** | Block standard-series YES rebound legs | Existing standing order (`*PROT` mandatory on YES player props) | Not an accuracy gain (+0.9 ± 1.3 vs ask); a protection and compliance rule | 7 rescuable, E +4.5 at 97%; 3 won tickets touched, E −0.23 |
| **F4** | One rebound leg on ≤ 40% of a wave's tickets; when the safer rung is at its cap, **switch player, never tighten the rung** | Exposure arithmetic | Single-leg shares of 61–64% on Dec 25–26 | Caps the damage of any one bust to 40% of a wave |
| **F5** | Shadow caution `C_LOW_MINUTES_ASOF`: YES rebound floor at 90c+ with as-of mean minutes under 20 cannot be an anchor | Shadow lead | Tracked −10.4 ± 4.6 (63); placed −2.9 ± 4.6 (39) | Log only; forward test §11 |
| **F6** | Contested share (`csh`, `cz`, `CTW_*`, `G_CTW_HI`) and `OPP_CRASH` stay **logged at weight 0**. No veto, no haircut, no rank. | Null | 21 contrasts, none at |z| ≥ 2; walk-forward ΔBrier ≥ −0.01; mechanism test flat | None |
| **F7** | Nightly rebound post-mortem tagger (schemas below), plus lint code `PP_FLAG_MISMATCH` when a fill logs `protected_picks: false` while the ticket holds `*PROT` legs | Audit | 21 of 39 Dec 26 fills logged `false` | Visibility |

Unchanged throughout: Protected Picks on every ticket, `*PROT` on every YES prop, Dabble exactly 16 legs, core 6 sports only, stakes in dollars.

### 10.2 Pre-bet lint pseudocode [P]

```python
# Not executed (python3 refused in this worker). Mirrors the executed jq tagger in CLA-418_scripts/README.md section 7.
REB_SERIES = ("KXNBAREB", "KXNBAREBPROT")

def lint_rebound_legs(ticket_legs, wave_tickets, asof):
    codes = []
    for leg in ticket_legs:
        series = leg["ticker"].split("-")[0]
        if not series.startswith("KXNBAREB"):
            continue
        if leg["side"] == "no":
            codes.append(("BLOCK", "NO_CEILING", leg["ticker"]))                 # F1
        elif series != "KXNBAREBPROT":
            codes.append(("BLOCK", "YES_NOT_PROT", leg["ticker"]))               # F3
        elif leg["protected_ask"] is None or leg["protected_ask"] < 0.96:
            codes.append(("BLOCK", "PROT_LT96", leg["ticker"]))                  # F2
        f = asof.get(leg_key(leg))                                               # as-of row, games before tip only
        if f and f["pmin"] is not None and f["pmin"] < 20 and leg["side"] == "yes":
            codes.append(("SHADOW", "C_LOW_MINUTES_ASOF", leg["ticker"]))        # F5, log only
        if f:
            codes.append(("LOG", "CTW_" + ctw_class(f), leg["ticker"]))           # F6, weight 0
        share = sum(leg["ticker"] in t for t in wave_tickets) / max(len(wave_tickets), 1)
        if share > 0.40:
            codes.append(("BLOCK", "WAVE_LEG_CAP_40", leg["ticker"]))            # F4 -> switch player
    return codes

def ctw_class(f):
    if f["cz"] is None or f["gms"] < 8:
        return "THIN"
    return "HI" if f["cz"] >= 0.156 else ("LO" if f["cz"] < -0.231 else "MID")
```

### 10.3 Shadow schema `cla418.nba02.postmortem.v1` (one row per unique placed market × side; executed, 1,421 rows in `shadow_cla418_postmortem_legs.jsonl`)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `inert` | str, bool | always `"cla418.nba02.postmortem.v1"`, `true` |
| `leg_date` | date | from the ticker token |
| `market`, `side` | str | standard-series ticker (`PROT` stripped), `yes` / `no` |
| `cls_set` | [str] | audit classes seen across copies |
| `ask_mean`, `copies` | float, int | mean ask over copies, number of tickets carrying it |
| `outcome` | str | `hit` / `miss` (voids excluded) |
| `player`, `pos`, `feat_src`, `gms` | | matched player; feature source `box` / `tgt` / `fwd26` / `none` |
| `cz`, `ctw` | float, str | shrunk share deviation; `HI` / `LO` / `MID` / `THIN` |
| `opp_orb`, `opp_crash` | float, bool | opponent offensive-rebound rate; ≥ 0.2936 |
| `pmin_asof`, `low_min`, `cushion` | float, bool, float | as-of mean minutes; under 20; expected rebounds ÷ rung |
| `act_min`, `act_reb` | int | box line (null without a box score) |
| `mech` | str | misses only: `EARLY_EXIT` (minutes under 60% of `pmin`), `MIN_SHORT` (6+ under), `CONVERSION`, `MIN_SURGE` (NO, 6+ over), `NO_BOX` |
| `so_violations` | [str] | `NO_CEILING`, `YES_NOT_PROT`, `PROT_LT96` |
| `tickets_sole_kill`, `tickets_rebonly_kill`, `tickets_won` | int | ticket consequences |

Golden counts on the real file:

- outcomes: hit 1,256, miss 165;
- `ctw` (rows / misses): HI 326/36, LO 366/38, MID 289/35, THIN 440/56;
- 53 rows with no violation and 0 misses among them.

### 10.4 Shadow schema `cla418.nba02.ticket_postmortem.v1` (one row per ticket with a rebound leg; executed, 317 rows)

Fields: `ticket, tag, leg_date_max, stake_usd, posted_mult, n_legs, n_miss, won, reb_legs, reb_miss, reb_only_kill, reb_sole_kill, so_noceil, so_yes_not_prot, so_prot_lt96, compliant_reb_legs, ctw_hi_legs`. Golden counts:

- `reb_only_kill` 17;
- `reb_sole_kill` 9;
- tickets with any violation 312;
- tickets whose every rebound leg is compliant: 1 (lost on a non-rebound leg).

---

## 11. Promotion criteria and forward tests

Multiple-testing ledger entries from this brief (all count toward the ledger):

- 21 flag contrasts (§4.2);
- 14 counterfactual rules (§5, including 3 cushion variants);
- 6 walk-forward arms (§7);
- 2 low-minutes cells (§8.1).

None is promoted. The December 27+ results stay sealed as the untouched holdout.

| Item | Status | Promotion test |
|---|---|---|
| F1–F3 | Already standing orders or accepted rules | No t-test needed; Blaine approves lint enforcement. Success metric: 0 rebound NO ceilings, 0 standard YES rebound legs, 0 `*PROT` floors under 96c on live tickets, audited nightly by the §10.4 stage. |
| F4 | Risk control | Blaine's decision. Report the per-wave max single-leg share nightly. |
| F5 `C_LOW_MINUTES_ASOF` | Shadow | Forward on unseen dates from Dec 27 on (opened only after Blaine's go-ahead), placed or tracked YES rebound floors at 90c+. Promote as a demotion (not a probability) only if flagged hit − ask ≤ −5 points with game-clustered **t ≥ 3.0** on ≥ 150 flagged legs, and unflagged legs are not worse. Futility stop: if after 80 flagged legs the gap is above −1 point, retire. |
| F6 guard share (`G_CTW_HI`) | Retire as a selection candidate | It would need about 280 independent flagged legs to reach t = 3 at −5.9 points with SD ≈ 0.33 per leg, or roughly 500 with game clustering (about 29 weeks at the December rate). CLA-229's holdout already reversed it (+8.0 ± 4.2) [C], and F1 removes the NO-ceiling population where it showed. Keep logging. |
| F6 `OPP_CRASH` | Log only | Same as the CLA-139 §8.5 test [C]; nothing new here passes it. |

---

## 12. Limitations

- **Twin, not tracking.** The share is a play-by-play proxy (CLA-139 reliability 0.28 for its contested part) [C]. A real NBA Stats contested-rebound pull could still differ. It cannot be fetched from this runner.
- **Feature gaps.**
  - 395 ticket-legs (mostly Nov 20–30) have no features.
  - Dec 22, 23, 25 and 26 legs have features but no box score, so their mechanism is `NO_BOX` (69 of 165 misses).
  - Dec 26 features rest on windows ending Dec 25, which is valid as-of.
- **Few independent days.** The `*PROT` evidence covers five placed dates (Dec 21–26), and ticket outcomes are dominated by Dec 25–26.
- **Optimistic replacement assumptions.**
  - The 97% replacement is optimistic for days with thin 96c+ inventory. The tracker shows only 1–15 standard 96c+ YES rebound legs per date.
  - Drop-payout dollars ignore that a rebuilt ticket would have a different multiple.
- **Unmatched multiples.** Posted multiples could not be matched for 92 of the 317 tickets (older rows without a `combo_fill` or settlement payout).
- **`real_kalshi_combos.jsonl` reading.** It was read only through `combo_fill`, settlement and legacy rows for stake, multiple, payout, tag and flag. No settlement row for any ticket with a Dec 27+ leg was used: those tickets were excluded before the join.

## 13. Provenance

Every program is in `research/claude_architect/reports/CLA-418_scripts/README.md`, with the outputs beside it: `tickets418*.jsonl`, `tl418*.jsonl`, `mech418.jsonl`, `cf_rules.jsonl`, and the two shadow files. Inputs were read-only. Nothing outside `research/claude_architect/reports/` was written.
