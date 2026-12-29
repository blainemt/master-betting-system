# CLA-794 — Walk-forward validation of the Dec 28 9:00 AM "Top bets prep" shortlist gates (pass 3)

**Research only. Nothing placed, no RFQ, no message sent, no SQLite database opened, no production file edited, no daemon touched, no git command.** The CLAUDE.md hard override (Dec 27, 12:36 PM PT) is in force.

Claude Architect worker 2, Dec 28 2026, 11:18 AM PT onward. `python3` needed approval in this runner and was not used. Every number below comes from single-line inline `jq` over earlier extracts and on-disk JSON. The outputs are in `research/claude_architect/reports/CLA-794_scripts/`.

**Holdout:** no result for a game dated Dec 27 or later was opened. Every graded row is filtered to a game-date token of `26DEC01`–`26DEC26`, *before* any outcome is joined. I did not grade the Dec 28 shortlist or the D28 tickets.

**Earlier passes:** I found no pass-1 or pass-2 report for this topic on disk. The only one is the source report, `llmr-top_bets_prep-20261228-0900.md`, and the queue holds no earlier CLA item with this title. So this pass treats the source report's **Stage-1 gate set** as the object under test. It extends the source with four tests the source did not run (sections 3–6) and one new base-rate panel (section 7).

---

## 0. Verdict (read this first)

| # | Shortlist rule (source §1.1 / §1.2 / §3) | Test here | Result | Verdict |
|---|---|---|---|---|
| R1 | `PROT_LT96`: `*PROT` YES with ask < 96c → avoid | 639 placed legs, Dec 18–26 | hit 0.818 vs ask 0.876, **−5.78 pp, game-z −2.47**; the Dec 26 replay with true mids: 90–95c −3.9 pp vs mid, 96c+ **40/40** | **Keep (re-confirmed).** Already live research doctrine; no change |
| R2 | `MODEL_BELOW_MID` (model > 3 pp below the mid; NBA `*PROT` 6 pp) → avoid | tracker legs at 85–99c, width ≤ 4c, 9 sport×class cells | no cell shows blocked legs under the mid at \|z\| ≥ 2. NBA YES floors with the model > 6 pp below the mid hit **0.937 vs mid 0.922** (n 142) | **Reject as a block on props.** Demote to an info flag. Untested on team lines with a sharp-book p, so keep it there |
| R3 | §1.2: NBA `*PROT` uses `est = mid`, not `min(model, mid)` | walk-forward Brier by date, NBA YES floors 90–99c | min(model, mid) **worse** than the mid by 0.28 pp per date, **t 2.66** (17 dates, 904 legs); the model alone is worse by the same amount (t 2.56) | **Supported. Extend to every prop class** (`est = mid`) |
| R4 | Prefer team-total NO tails over spread NO | 183 placed non-NCAAB line legs at 85–99c | total NO (team + game) **92/95, +7.22 pp vs ask, z 2.77**, positive in all 3 date folds; spread NO −1.64 pp; difference +8.86 pp, z 2.03 | **Shadow lead, stronger than CLA-403** (t < 3, placed-leg selection, overlaps CLA-298/403 data). Not promoted |
| R5 | NHL "underdog over 5.5 goals — NO" at 92–96c is grade A | leak-free NHL team-game panel, 2023-24 to Dec 22 2026 | form-based underdogs score 6+ in **6.78% (SE 0.47)** of 2,832 team-games. Even the weakest-offence bucket is 7.0%. A mid of 0.96 implies 4.0% | **New cap: NHL dog TT-over-5.5 NO `est ≤ 0.945`.** It changes 2 of the 7 Dec 28 legs (VAN 0.960 → 0.945, TB 0.950 → 0.945). Shadow only |
| R6 | `98C_WASTE` → filler, no tier credit | placed 98c+ legs | 41/41 hit (ask 0.984); 13/13 on Dec 26 | **Keep as filler.** Safe, but ln(1/0.984) = 0.016 per leg buys almost no multiplier |
| R7 | Width gates (`WIDE_PROT` > 4c, `WIDE` > 5c) | Dec 26 placed `*PROT` with true widths | wide legs 0.931 vs mid 0.885 (n 58, **8 games**) | **Keep.** One slate cannot overturn CLA-701/781 (−28 pp vs ask on 90–99c wide props) |
| R8 | Whole gate as a selection rule | per-date paired PASS (A/B/F) vs BLOCK, placed non-NCAAB legs | PASS − BLOCK **+6.94 pp vs ask, t 3.35**, 6 of 7 dates positive | **Promising, but not promotable.** Only 7 dates; PASS is dominated by the R4 total-NO legs; this is a period replication, not a forward test |

**Bottom line for winning each leg:** the gate set is right on its two strongest rules, sub-96c `*PROT` (R1) and the mid as the leg probability (R3). One rule only throws away good legs (R2 on props). The data now supports a cap on NHL underdog team-total NO legs (R5): it corrects a ~1.5–2.5 pp over-confidence on the 95–96c rungs, the very rungs the shortlist ranked first. Nothing here clears the promotion bar (forward t ≥ 3.0 on untouched data), so **no live change is proposed**. Section 9 gives a shadow spec, `cla794.shortlist_gate_shadow.v1`, to run forward from Dec 29.

---

## 1. Data and universes

| Universe | Source (read-only) | Rows | Has | Lacks |
|---|---|---:|---|---|
| **U1 placed legs** | `CLA-758_scripts/legs758.jsonl` → `CLA-794_scripts/u794.jsonl` (unique by `leg`) | 5,029 unique legs, Dec 1–26 | ask at placement, model/cal p, `*PROT` flag, outcome | bid (so no true mid or width); `*PROT` legs only from Dec 18 |
| **U2 tracker** | `CLA-781_scripts/g781.jsonl` | 32,100 legs, Dec 3–26 | decision-time ask/bid/mid/width, model p, outcome | no `*PROT`, no team totals or spreads outside NCAAB |
| **U3 Dec 26 placed with quotes** | `data/real_kalshi_combos.jsonl` legs (`kc_rows.jsonl`) + `data/real_bets/2026-12-*.json` legs (`rb_rows.jsonl`), joined to U1 outcomes → `d26_classified.jsonl` | 295 legs, 22 games | true side mid, side ask, width at placement, model p | earlier dates (ledger rows before Dec 26 carry no `yes_bid`) |
| **N1 NHL team-games** | `CLA-084_scripts/feat.jsonl` → `nhl_tt6.jsonl` | 7,728 team-games (both teams ≥ 10 prior games), 2023-24 to Dec 22 2026 | final goals (shootout goal included), strictly prior season-to-date goals for/against | moneyline (only 163 games of ESPN odds exist; not used) |

I checked the prewarm pool archive as a possible universe. Before the holdout it holds only Dec 26 evening snapshots (19:19–23:53 PT), about 69 legs on Dec 26 games, almost all late or already live. It is too thin to grade, so it is not used.

**Class map** (applied to every universe, from the series string): `TEAMTOTAL` → TT_side; `SPREAD` → SPR_side; `…TOTAL` → GT_side; `GAME` → ML; otherwise a prop: YES with `PROT` in the series → PROT_YES, YES without → PROP_YES (unprotected), NO → PROP_NO_CEIL. NCAAB is reported but kept out of every live-eligible tier (standing order).

**Tier rules (the source's Stage 1+2, replayed):**
- **Block flags** (any one sends the leg to tier X): NCAAB; PROP_NO_CEIL; PROP_YES (unprotected); WIDE_PROT (> 4c; U3 only); WIDE (> 5c; U3 only); PROT_LT96 (ask < 0.96); NO_MODEL_P; MODEL_BELOW_MID.
- **Tiers:** 98C → F; est ≥ 0.90 → A; est 0.85–0.90 → B; otherwise X_LT85.
- **Estimate:** est = mid for NBA `*PROT` YES, otherwise min(mid, model).
- **U1 proxies:** U1 has no bid, so the mid is proxied by ask − 0.01, and the MODEL_BELOW_MID cut is model < ask − 0.04 (NBA `*PROT`: ask − 0.07). This assumes a typical 2c quote.

---

## 2. Calibration and hit rate by tier — placed legs Dec 1–26 (U1)

Game-clustered z of mean(y − ask). Brier is against the ask. Folds: F1 ≤ Dec 10, F2 Dec 11–17, F3 Dec 18–26. (`t1_tiers.json`)

| Tier | n | games | hit | mean ask | hit − ask (pp) | z | Brier | F1 gap (n) | F2 gap (n) | F3 gap (n) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| A (est ≥ 0.90, passes all) | 84 | 42 | 0.952 | 0.941 | +1.18 | 0.52 | 0.0445 | — | +7.80 (15) | −0.26 (69) |
| B (0.85–0.90) | 114 | 28 | 0.904 | 0.877 | +2.61 | 0.80 | 0.0871 | — | +11.86 (7) | +2.01 (107) |
| F (98c+) | 41 | 19 | **1.000** | 0.984 | +1.56 | 3.89 | 0.0003 | — | — | +1.56 (41) |
| X_PROT96 | 639 | 39 | **0.818** | 0.876 | **−5.78** | **−2.47** | 0.1487 | — | — | −5.78 (639) |
| X_MBM | 4 | 4 | 1.000 | 0.982 | +1.75 | 1.81 | 0.0004 | — | — | +1.75 (4) |
| X_NOMODEL | 133 | 39 | 0.850 | 0.835 | +1.42 | 0.44 | 0.1150 | +5.19 (26) | +1.67 (46) | −0.38 (61) |
| X_LT85 | 106 | 42 | 0.830 | 0.816 | +1.42 | 0.30 | 0.1427 | — | — | +1.30 (105) |
| X_UNPROT (standing order) | 822 | 109 | 0.841 | 0.844 | −0.31 | −0.23 | 0.1266 | +0.88 | −1.72 | −1.03 |
| X_CEIL (standing order) | 2,452 | 161 | 0.885 | 0.879 | +0.56 | 0.72 | 0.0974 | +0.57 | +0.29 | +0.74 |
| NCAAB (excluded live) | 634 | 184 | 0.823 | 0.853 | −2.96 | −1.50 | 0.1379 | −2.58 | −7.36 | +0.20 |

**A and B by class** (`t1_tiers.json → A_by_cls`):

| Tier \| class | n | games | hit | ask | gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| A \| PROT_YES (≥ 96c) | 33 | 22 | **1.000** | 0.965 | +3.55 | 4.16 |
| A \| GT_no | 15 | 14 | 1.000 | 0.924 | +7.60 | 3.63 |
| A \| TT_no | 8 | 5 | 1.000 | 0.918 | +8.25 | 2.04 |
| A \| SPR_no | 18 | 15 | 0.889 | 0.927 | −3.78 | −0.49 |
| A \| GT_yes | 8 | 7 | 0.750 | 0.930 | −18.0 | −1.10 |
| A \| TT_yes | 2 | 2 | 1.000 | 0.930 | +7.0 | 1.36 |
| B \| TT_no | 10 | 6 | 1.000 | 0.875 | +12.5 | 2.33 |
| B \| GT_no | 21 | 17 | 0.952 | 0.875 | +7.71 | 1.47 |
| B \| GT_yes | 23 | 18 | 0.957 | 0.877 | +7.96 | 1.62 |
| B \| SPR_no | 49 | 25 | 0.837 | 0.878 | −4.12 | −0.85 |
| B \| TT_yes | 10 | 7 | 0.900 | 0.884 | +1.6 | 0.16 |

Reading:
- **The A tier is calibrated, not an edge.** It runs +1.2 pp vs ask (z 0.5). In the Dec 18–26 fold, where most A legs sit, it is −0.3 pp. The gate's value is avoiding losers (X_PROT96), not finding winners.
- **Inside A, the spread NO legs are the weak part** (16/18). Total-NO and `*PROT` 96c+ legs did not miss.
- **Maya flag:** the F3 fold holds all 639 `*PROT` <96c legs and every `*PROT` A leg. That fold is Dec 18–26 only (the `*PROT` series started being placed then), so R1's evidence is one 9-day window. It agrees with the earlier CLA-296/359/724/736 estimates (−5 to −6 pp), which were built on overlapping data. Independent confirmation has to come from the forward shadow.

---

## 3. R2/R3 — is the model informative below the mid? (U2 tracker, true mids)

### 3.1 NBA YES floors, mid 0.90–0.99, width ≤ 4c, model present (`t2_nba_mid_vs_min.json`)

| model − mid | n | hit | mid | model | hit − mid (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| < −6 pp (the NBA `*PROT` block) | 142 | **0.937** | 0.922 | 0.827 | **+1.51** | 0.66 |
| −6 to −3 pp (the general block) | 215 | 0.935 | 0.927 | 0.884 | +0.81 | 0.38 |
| −3 to 0 | 365 | 0.915 | 0.928 | 0.913 | −1.34 | −0.86 |
| 0 to +3 | 174 | 0.914 | 0.918 | 0.928 | −0.44 | −0.20 |
| ≥ +3 | 17 | 0.882 | 0.908 | 0.944 | −2.56 | −0.36 |

By stat, hit − mid: assists −0.69 (n 274), points −2.79 (135), rebounds +1.28 (362), threes −0.81 (142). None of these has \|z\| > 1.1.

**Walk-forward Brier, per date (17 dates with ≥ 10 legs, 904 legs):**
- min(model, mid) minus mid: **+0.28 pp per date, t 2.66.**
- model minus mid: +0.28 pp, t 2.56.

Positive means worse than the mid. On out-of-sample dates, adding the model to the mid makes the probability worse. So the source's §1.2 choice of the mid for NBA is right. The data also says the 6 pp block is the wrong way round: those legs hit *above* the mid.

### 3.2 Every tracked class, mid 0.85–0.99, width ≤ 4c (`t3_mbm_by_class.json`)

| sport \| class | model < mid − 3pp: n, hit − mid (z) | model < mid − 6pp: n, hit − mid (z) | rest: n, hit − mid (z) |
|---|---|---|---|
| NBA YES floor | 883, +1.25 (1.10) | 417, +1.83 (1.17) | 1,117, +0.72 (0.74) |
| NBA NO ceiling | 1,807, +0.10 (0.15) | 670, −0.49 (−0.42) | 2,808, +0.64 (1.17) |
| NHL NO ceiling | 28, −7.29 (−1.08) | 4, −14.75 | 1,050, +0.66 (0.58) |
| NCAAB spread NO | 873, +0.38 | 527, −0.78 | 2,339, −0.34 |
| NCAAB spread YES | 186, **+3.49 (2.24)** | 140, +2.89 (1.54) | 254, +1.56 |
| NCAAB total NO | 864, −0.63 | 550, −0.81 | 778, +1.63 |
| NCAAB total YES | 226, −1.59 | 75, −3.19 (−0.69) | 1,409, −1.29 |
| NCAAB moneyline | 70, +1.81 | 41, −1.24 | 118, +0.46 |

No cell has blocked legs below the mid at \|z\| ≥ 2. The only significant cell (NCAAB spread YES) goes *against* the gate. The NHL ceiling cell is the one hint in the gate's favour (−7.3 pp, n 28), but NO ceilings are already barred by standing order.

**Cost of R2 on the Dec 28 9 AM pool.** Five legs were blocked by the model gap alone (`legs_classified_v2.jsonl`):

| Leg | Mid | p | Class | v2 treatment |
|---|---:|---:|---|---|
| Charles Bassey 4+ reb `*PROT` | 0.955 | 0.877 | PROT_YES | admit (info flag). Still recheck the GSW injury refresh |
| Immanuel Quickley 10+ pts `*PROT` | 0.940 | 0.862 | PROT_YES | admit (info flag) |
| New Orleans over 91.5 YES | 0.955 | 0.925 (sharp) | TT_yes | keep blocked: sharp gap on a team line is untested here |
| Boston over 98.5 YES | 0.945 | 0.912 (sharp) | TT_yes | keep blocked |
| Army over 9.5 YES | 0.945 | 0.912 (sharp) | TT_yes | keep blocked |

---

## 4. R4 — total NO vs spread NO (U1, non-NCAAB lines, ask 0.85–0.99) (`t5_total_vs_spread_no.json`)

| Group | n | games | hit | ask | gap (pp) | z | Brier | F1 / F2 / F3 gap (n) | By sport (hit vs ask) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| **TOTAL_NO** (TT_no + GT_no) | 95 | 52 | **0.968** | 0.896 | **+7.22** | **2.77** | 0.0361 | +2.87 (15) / +9.89 (18) / +7.50 (62) | NBA 0.967 vs 0.889 (60); NHL 0.962 vs 0.913 (26); NFL 8/8 |
| SPREAD_NO | 88 | 45 | 0.875 | 0.891 | −1.64 | −0.42 | 0.1085 | +8.71 (7) / +10.0 (10) / **−4.30 (71)** | NBA 0.900 vs 0.888; NHL 0.857 vs 0.903; NFL 0.714 vs 0.890 |
| Other lines (YES totals, spread YES, ML) | 65 | 36 | 0.892 | 0.892 | +0.02 | 0.00 | 0.0950 | — | — |

**Difference, TOTAL_NO − SPREAD_NO: +8.86 pp, z 2.03** (game-clustered, independent-groups SE).

Maya checks:
1. **Selection.** These are legs placers *chose*, often after injury checks. That can lift hit rates above the ask for reasons a mechanical gate won't copy.
2. **Overlap.** CLA-298 (tail-total NO lead z 1.9) and CLA-403 (+6.7 pp at 85–96c) used much of the same Dec 1–25 placed data. This is not an independent replication. It is the same signal with Dec 26 added and both team and game totals pooled.
3. **Shrinkage.** With a prior of 200 pseudo-legs at zero gap, the TOTAL_NO gap shrinks to 7.22 × 95/295 ≈ **+2.3 pp**. That is what I would carry into ticket arithmetic, not +7.2.
4. **Count.** 3 misses in 95 legs. One extra miss would move z by about 0.6.

**Verdict:** keep the shortlist's preference. Keep TOTAL_NO as a **shadow class offset of +2.3 pp (shrunk)**, not live.

---

## 5. R6/R7 — exact classifier replay with true mids and widths, Dec 26 placed (U3) (`t4_d26_replay.json`)

| Tier | n | games | hit | ask | mid | hit − mid (pp) | z | Brier (mid) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 9 | 5 | 1.000 | 0.966 | 0.947 | +5.28 | 1.88 | 0.0028 |
| F (98c+) | 13 | 7 | 1.000 | 0.984 | 0.968 | +3.19 | 2.49 | 0.0010 |
| X_PROT96 | 84 | 8 | 0.845 | 0.893 | 0.877 | −3.20 | −1.28 | 0.1361 |
| X_WIDE | 62 | 10 | 0.919 | 0.911 | 0.875 | +4.42 | 1.20 | 0.0705 |
| X_CEIL | 81 | 15 | 0.889 | 0.881 | 0.873 | +1.63 | 0.63 | 0.0960 |
| X_UNPROT | 19 | 7 | 0.842 | 0.864 | 0.856 | −1.37 | −0.16 | 0.1329 |
| X_NOMODEL | 21 | 5 | 0.810 | 0.822 | 0.813 | −0.33 | −0.06 | 0.1254 |
| X_LT85 / X_MBM | 5 / 1 | | 0.80 / 1.00 | | | | | |
| **All** | 295 | 22 | 0.881 | 0.892 | 0.875 | +0.66 | 0.59 | 0.1002 |

**`*PROT` YES on Dec 26, by side ask:**

| Ask band | n | games | hit | ask | mid | hit − mid (pp) | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| **96c+** | 40 | 8 | **1.000** | 0.976 | 0.953 | +4.71 | 2.77 |
| 90–95c | 73 | 9 | 0.863 | 0.924 | 0.902 | −3.92 | −1.39 |
| < 90c | 55 | 7 | 0.873 | 0.856 | 0.836 | +3.68 | 0.69 |

Width split (`*PROT`): ≤ 4c n 110, 0.882 vs mid 0.897 (−1.5 pp); > 4c n 58, 0.931 vs mid 0.885 (+4.6 pp, 8 games).

Reading:
- The 96c `*PROT` rule held on the last pre-holdout slate. The damage sits in the 90–95c band. Below 90c the legs ran near or above their (lower) price, so the problem is not "low price". It is **90–95c `*PROT` priced as if near-certain**, consistent with CLA-739 (the `*PROT` ask runs above the twin's mid).
- The Brier score of `est` equals the Brier of the mid to 4 decimals (0.1003 vs 0.1002). On real placed legs, the min(model, mid) step changed almost nothing, so dropping it (R2/R3) costs nothing in calibration.
- The wide-quote result is one slate with 8 games. It conflicts with the much larger CLA-701/781 evidence, so the width block stays.

---

## 6. R8 — the gate as a selection rule, paired by date (U1, non-NCAAB, ask 0.85–0.995) (`t6_paired_eff.json`)

PASS = tiers A, B, F. BLOCK = every X tier. Dates with ≥ 5 legs in both groups.

| Date | PASS n | BLOCK n | PASS hit − ask (pp) | BLOCK hit − ask (pp) |
|---|---:|---:|---:|---:|
| Dec 11 | 22 | 114 | +9.09 | −3.09 |
| Dec 18 | 5 | 210 | +12.00 | −2.26 |
| Dec 21 | 68 | 477 | −1.97 | −2.29 |
| Dec 22 | 7 | 59 | +5.43 | −2.85 |
| Dec 23 | 72 | 514 | −1.69 | −1.55 |
| Dec 25 | 32 | 189 | +10.75 | +2.61 |
| Dec 26 | 33 | 247 | +2.27 | −3.30 |
| **Mean of differences** | 239 | 1,810 | | **+6.94 pp, t 3.35, 6 of 7 positive** |

On the two largest PASS dates (Dec 21, Dec 23) the two groups were within 0.4 pp. Most of the spread comes from small PASS samples on lighter dates, so the t is fragile.

### 6.1 Multiplier efficiency per leg class (what each class does to a 50x ticket)

`R = hit / ask` is the per-leg realized-to-priced ratio. A k-leg ticket at mean ask a has P(win) ≈ R^k / M (CLA-356), with k = ln 50 / ln(1/a) legs for a 50x ticket. The Dabble line is hit^16, assuming independent legs.

| Group | n | hit | ask | R | legs for 50x | P(win 50x) ÷ fair (R^k) | P(16 of 16) |
|---|---:|---:|---:|---:|---:|---:|---:|
| TOTAL_NO | 95 | 0.968 | 0.896 | 1.081 | 36 | 15.9 (raw) → **≈ 2.3 with the shrunk +2.3 pp** | 0.598 |
| B (non-line) | 34 | 0.941 | 0.879 | 1.071 | 30 | 8.0 (raw; n 34, do not use) | 0.379 |
| A (non-line, mostly `*PROT` 96c+) | 43 | 0.953 | 0.957 | 0.997 | 88 | 0.76 | 0.467 |
| X_CEIL | 1,934 | 0.913 | 0.907 | 1.007 | 40 | 1.31 | 0.234 |
| X_UNPROT | 556 | 0.890 | 0.900 | 0.990 | 37 | 0.68 | 0.156 |
| SPREAD_NO | 88 | 0.875 | 0.891 | 0.982 | 34 | 0.53 | 0.118 |
| **X_PROT96** | 478 | 0.845 | 0.901 | **0.938** | 38 | **0.089** | **0.068** |
| F (98c+) | 41 | 1.000 | 0.984 | 1.016 | 249 | not meaningful (0 misses; needs 249 legs) | 1.000 |

The decisive row is X_PROT96. A 50x ticket built from sub-96c `*PROT` legs at their realized rate wins about **0.09 × 1/50 ≈ 0.18%** of the time, against a fair 2%. For a $5 ticket that is an expected return of about $0.45. This sharpens the source's §4.2 point that 50x+ tiers can't be built from clean legs. Filling a tier with the vetoed band costs about 90% of the stake in expectation. The cost is not 5–6 pp in a vacuum.

---

## 7. R5 — NHL underdog team-total over 5.5 NO: a base-rate cap (N1, new) (`nhl_tt6.jsonl`)

**Construction (leak-free):**
- Games are sorted by date and game id.
- For each team-game where both teams have ≥ 10 prior games that season, λ = (team season-to-date GF/GP + opponent GA/GP)/2, and opp = the same for the opponent. Both use only games before this one.
- `y6` = the team scored ≥ 6 (the shootout goal is included in the file; see the caveat).
- "Dog" = λ − opp ≤ −0.15.
- The panel covers 2023-24, 2024-25, 2025-26 and 2026-27 to Dec 22; the last date in the extract is Dec 22.

| Bucket | n | P(6+) | SE |
|---|---:|---:|---:|
| λ < 2.7 | 527 | 7.02% | 1.11 |
| λ 2.7–2.9 | 1,276 | 6.03% | 0.67 |
| λ 2.9–3.1 | 2,057 | 8.26% | 0.61 |
| λ 3.1–3.3 | 2,077 | 10.35% | 0.67 |
| λ ≥ 3.3 | 1,791 | 11.95% | 0.77 |
| **Dog, any venue** | 2,832 | **6.78%** | 0.47 |
| Dog by season 2023 / 2024 / 2025 / 2026 | 858 / 867 / 765 / 342 | 6.41 / 6.46 / 7.06 / 7.89% | 0.84 / 0.83 / 0.93 / 1.46 |
| Dog, Dec 2026 only | 132 | 5.30% | 1.95 |
| Away dog λ 2.7–2.9 / 2.9–3.1 | 525 / 454 | 5.71 / 5.51% | 1.01 / 1.07 |
| Unconditional team (season range) | 2,622–2,624 per season | 9.2–9.8% | — |

Walk-forward reading: the dog rate predicted from the three prior seasons (6.6%) was close to the 2026-27 realization (7.9 ± 1.5%). **The tail has a floor.** Even the weakest-offence bucket scores 6+ about 6–7% of the time, because of empty-net goals and blowout variance. No form bucket comes close to the 4% that a 0.96 mid implies.

**Implication for the Dec 28 shortlist** (prices only; no Dec 28 result opened):

| Leg | Mid | Implied P(6+) | Panel floor for a dog (mean − 2.5 SE ≈ 5.6%) | Capped est |
|---|---:|---:|---|---:|
| Vancouver over 5.5 NO | 0.960 | 4.0% | below the floor | **0.945** |
| Tampa Bay over 5.5 NO | 0.950 | 5.0% | below the floor | **0.945** |
| Edmonton / Nashville over 5.5 NO | 0.935 | 6.5% | consistent | 0.935 |
| Vegas over 5.5 NO | 0.930 | 7.0% | consistent | 0.930 |
| Detroit over 5.5 NO | 0.920 | 8.0% | consistent | 0.920 |
| San Jose over 5.5 NO | 0.915 | 8.5% | consistent | 0.915 |

Caveats (Maya):
- **The form proxy is weaker than the market's moneyline.** A true 2.95 moneyline dog (VAN) may be weaker than the average form-dog. That argues for a *cap*, not a point estimate. The panel can't prove VAN's true rate is 6.8%; it can say that 4% sits below every bucket observed in 7,728 team-games.
- **Shootout goal.** `hg/ag` include the shootout winner's goal. If Kalshi team totals exclude it, P(6+) falls very slightly; 6+ games in a shootout are rare. Check the contract rules before any promotion.
- **No placed or tracked NHL team-total leg exists before Dec 27**, so the cap is untested against Kalshi prices. It is a prior, not a price test.

---

## 8. Scope items the brief lists, and where they stand

| Brief priority | Status in this pass |
|---|---|
| Protected star floors | R1 + Dec 26 replay: 96c+ `*PROT` YES 33/33 (U1) and 40/40 (U3); 90–95c is the leak |
| Right-tail breakouts | Not in the shortlist (no NO-ceiling or breakout legs proposed). Standing order bars player NO ceilings; X_CEIL is calibrated (+0.56 pp, n 2,452), so nothing is lost by the bar |
| Independent extreme tail-total/spread boosters | R4 (total NO lead, spread NO weak) and R5 (NHL dog cap) |
| Dabble 16-leg accuracy | Projection only (§6.1): 16 of 16 at A-tier rates 0.47, at total-NO rates 0.60 (raw), at sub-96c `*PROT` rates 0.07. No graded Dabble slip was rebuilt in this pass; CLA-784 W5 covers the D6 replay |
| Combo multiplier efficiency | §6.1 R table; 98c+ filler buys 0.016 log-multiplier per leg |
| Pre-bet / post-mortem audit | Shadow schema (§9) adds `class_group`, `NHL_DOG6_CAP`, `MODEL_BELOW_MID_INFO` and `SHARP_BELOW_MID_LINE` so a post-mortem can attribute misses by class |
| Stakes | No stake is proposed. Illustration only: a $5 50x ticket of sub-96c `*PROT` legs has an expected value of about $0.45 |

---

## 9. Implementable output — shadow spec `cla794.shortlist_gate_shadow.v1`

Prototype: `CLA-794_scripts/cla794_shortlist_gate_shadow.py`. It is **unexecuted** (`python3` needed approval in this runner), and its 4 inline unit tests (`--test`) have not been run. It reads a prewarm pool and writes JSONL. It places nothing, sends no RFQ and opens no database.

### 9.1 Feature definitions
- `mid` = (yes_ask + yes_bid)/2 for YES, 1 − that for NO. `ask` = yes_ask for YES, 1 − yes_bid for NO. `width_c` = round(100·(yes_ask − yes_bid)). These are on the side quoted at pool time, which must be before tip.
- `cls` from the series string (§1). `class_group` ∈ {TOTAL_NO (TT_no, GT_no), SPREAD_NO, others}.
- **Blocks:** NCAAB_LIVE_EXCLUDED, NO_CEILING_STANDING_ORDER, UNPROT_YES_STANDING_ORDER, WIDE_PROT (> 4c), WIDE (> 5c), PROT_LT96 (ask < 0.96), SHARP_BELOW_MID_LINE (team/game line with p < mid − 0.03), LT85.
- **Changes from v1 (the 9 AM source):**
  1. `est = mid` for every class.
  2. MODEL_BELOW_MID on props → info only.
  3. NHL TT_no at 5.5: `est = min(mid, 0.945)` with info `NHL_DOG6_CAP`.
- **Tiers:** ask ≥ 0.98 → F; any block → X; est ≥ 0.90 → A; 0.85–0.90 → B.

### 9.2 Shadow row schema
```json
{"schema":"cla794.shortlist_gate_shadow.v1","ticker":"…","side":"no","game_key":"26DEC29…","sport":"NHL",
 "cls":"TT_no","class_group":"TOTAL_NO","mid":0.96,"ask":0.97,"width_c":2,"est":0.945,"tier":"A",
 "flags":[],"info":["NHL_DOG6_CAP","SHARP_ABOVE_MID_INFO"],"log_mult":0.03046,
 "v1_tier":"A","v1_est":0.96,"pool_generated_pt":"…","outcome":null}
```
`v1_tier`/`v1_est` come from re-running the 9 AM Stage 1+2 programs (source Appendix B), so every forward leg carries both verdicts. `outcome` is filled after settlement by a separate grader. The shadow writer itself never reads results.

### 9.3 Pseudocode (forward evaluation, run nightly from Dec 29)
```
for each pool snapshot P taken ≥ 30 min before the earliest tip of its games:
    rows = classify(P.legs)            # v1 and v2 side by side
    append rows to shadow_v1.jsonl     # immutable, timestamped
after settlement (grader, separate process):
    join outcome on ticker|side, keep first pre-tip snapshot per leg
    report per class_group and tier: n, games, hit, mean mid, hit − mid, game-clustered z, Brier(mid), Brier(est)
    report cells: (a) PROT_YES 90–95c vs 96c+; (b) MODEL_BELOW_MID_INFO props vs rest;
                  (c) TOTAL_NO vs SPREAD_NO; (d) NHL_DOG6_CAP legs: Brier(est) − Brier(mid)
```

### 9.4 Promotion criteria (all required; Blaine signs off)
1. Forward data only: game dates on or after Dec 29, scored from shadow rows written before tip. The Dec 27–28 holdout stays untouched for a final one-shot check.
2. **R2/R3 change:** on ≥ 300 forward prop legs at mid ≥ 0.90, MODEL_BELOW_MID_INFO legs hit − mid ≥ −1.0 pp, *and* the per-date Brier of `est = mid` is ≤ min(model, mid) with t ≥ 3.0.
3. **R4 offset:** TOTAL_NO hit − mid > 0 with game-clustered z ≥ 3.0 on ≥ 150 forward legs in ≥ 60 games. Only then may a shrunk offset (≤ +2.3 pp) enter ticket arithmetic.
4. **R5 cap:** ≥ 80 forward NHL TT_no 5.5 legs at mid ≥ 0.945, with realized P(6+) above the mid-implied rate at z ≥ 2 (or a Brier gain for the capped `est`, per-date t ≥ 3.0). Confirm the Kalshi shootout rule first.
5. Every variant tested is counted in the multiple-testing ledger (this brief: 8 families, 136 cells; `multiple_testing_ledger.jsonl`).

---

## 10. What this changes for the next shortlist (research advice only)

1. Keep `PROT_LT96`. It is the rule with the most money behind it (§6.1).
2. Score props at the mid. Stop blocking `*PROT` legs because the model is lower (Bassey/Quickley-type legs). Keep the injury and stale-forecast holds: those are information the mid may not have, which is a different thing from a model gap.
3. Within boosters, rank NHL/NBA total NO ahead of spread NO. Cap NHL dog team-total over 5.5 NO at 0.945 when counting expected misses: on Dec 28 this adds about 0.025 expected misses (VAN + TB) to any ticket holding both.
4. Count 98c+ legs as zero tier credit (unchanged).

---

## Appendix A. Programs (inline jq, absolute paths; `S` = `research/claude_architect/reports/CLA-794_scripts`)

All programs were single-line `jq`. They are shortened here; the full text is in this session's log.

- **E1 `rb_rows.jsonl`:** `cat data/real_bets/2026-12-*.json | jq -c` → per leg {tk, s, ya, yb, sa, mp, mpb, pp, lab, ts, gd, g, ser}, keeping game-date tokens 26DEC01–26 (only Dec 26 present: 1,605 rows, 407 unique).
- **E2 `kc_rows.jsonl`:** `grep '"legs"' data/real_kalshi_combos.jsonl | grep '"yes_bid"' | jq -c` → legs with yes_ask/yes_bid, same date filter (1,218 rows, 314 unique; 299 Dec 26).
- **E3 `u794.jsonl`:** `legs758.jsonl` filtered to d ≤ Dec 26 and no 26DEC27+ token, grouped by `leg` (first row plus copy count r), class map §1, flags PROT_LT96 / C98 / NOMODEL / MBM (proxy mid = ask − 0.01; cut 0.04, NBA `*PROT` 0.07), NCAAB / CEIL / UNPROT, est, tier, fold.
- **E4 `d26_classified.jsonl`:** `cat kc_rows rb_rows u794 | jq -n reduce` → first quote with bid per `tk:s`, joined to U1 outcome; side mid/ask/width; the v1 classifier with true width rules.
- **E5 `nhl_tt6.jsonl`:** `CLA-084 feat.jsonl`, d ≤ 2026-12-26, sorted by (d, gid), with a `reduce` that keeps season-to-date GF/GA per team and emits both team-games when both teams have ≥ 10 prior games.
- **T1–T6:** cell statistic `st` = n, games, hit, mean ask (or mid), 100·Σ(y − p)/n, z = Σ(y − p)/√Σ_games(Σ(y − p))², Brier. T2's walk-forward uses per-date mean Brier differences with t = mean/(sd/√k). T5's difference uses independent group SEs, each game-clustered around its own mean. T6 pairs PASS and BLOCK by date.

## Appendix B. Files

`rb_rows.jsonl`, `kc_rows.jsonl`, `u794.jsonl`, `d26_classified.jsonl`, `nhl_tt6.jsonl`, `t1_tiers.json`, `t2_nba_mid_vs_min.json`, `t3_mbm_by_class.json`, `t4_d26_replay.json`, `t5_total_vs_spread_no.json`, `t6_paired_eff.json`, `multiple_testing_ledger.jsonl`, `cla794_shortlist_gate_shadow.py` (unexecuted).
