# CLA-757 — Cross-sport transfer of CLA-716 (Leg-Selection Rules: Findings, pass 2)

**Run:** Worker 6, 2026-12-28, 09:21–09:50 PT. **Type:** research, spec and prototype only.

**What I did not do:** place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, edit production code, touch a daemon, commit or push.

**Holdout:** I read no result for any game on or after Dec 27, 2026. Every graded extract is filtered to `d <= "2026-12-26"`. On the CLA-715 as-of panel, tickers carrying `26DEC27`+ tokens are also dropped (the CLA-748 trap). A check of `CLA-175 tl.jsonl` found 0 such rows.

**Tooling:** this runner refuses `python3`, so every number comes from inline `jq` over earlier briefs' extracts. The programs and outputs are in `CLA-757_scripts/` (see its `README.md`). The Python in §7 is a specification and **was not executed**.

**Evidence tags:** [M] measured here · [R] taken from a named earlier report · [P] proposed, not tested.

**Personas:** Devon builds (§4–§7) and Maya red-teams (§8). Sora's exploration notes are in §9.

---

## 0. Summary

CLA-716 pooled every sport. Its main claims were:
- the tight mid is the leg probability (P1/P4), and no calibrator or re-weighting beats it (N1–N3);
- `*PROT` YES under 96¢ and NCAAB legs explain the excess misses on long tickets (N5, T2);
- reuse concentrates dollars without changing accuracy (N1b, X3);
- the ticket edge budget E = Σ ln(p̂/mid) is the only lever on P(win) at a given rung (N7, T1);
- Dabble `p` should be used raw, with an NHL shots-on-goal flag (N3, D5).

This pass splits each claim by sport, adds two panels CLA-716 did not use (the CLA-688 last-pre-tip tracker panel, and the CLA-715 placed-leg panel joined to the last quote before placement), and asks which claims transfer.

| # | CLA-716 claim | Test here | Result by sport |
|---|---|---|---|
| Y1 | P1: tight mid = p | Hit − last-pre-tip mid by sport × class × width × half. CLA-688 panel: NBA, NCAAB and NHL tracker legs at mid 0.85–0.98 | **Transfers.** All 15 cells within ±2.6 pp of the mid. Largest: NBA YES floors at 3–4¢ wide, +2.53 (z 1.75). On these unprotected tracker legs, **wide quotes also hit at the mid**, and the bid understates by 2–6 pp in every sport. |
| Y4 | P1 at the top of the board | Same panel, tight legs only, mid bands 85–90 / 90–95 / 95–99 | Calibrated in 15 of 16 cells. NBA NO ceilings at 95–99: 0.962 against 0.962 (833 legs). The one outlier is NCAAB YES lines at 95–99, **+1.83 pp, z 3.34** (535 legs, 291 games): the market *under*-prices NCAAB favourites at the top. NCAAB is barred live. |
| Y7 | P1 on placed legs | Placed legs against the as-of mid (CLA-715 panel) | NBA game-line NO −0.39 (155 legs); NBA props +0.31 / +2.58; NHL NO −1.17; NCAAB NO +0.53. No cell reaches \|z\| 2.1. |
| Y2 | T2: long-ticket excess comes from the vetoed classes | Excess misses on tickets of 21+ legs, by sport × leg group | **Transfers, with a different mix by sport.** Of 180 excess misses: **NBA 77** (`*PROT`<96 contributes 69), **NFL 58** (`*PROT`<96 24, <85¢ 21), NCAAB 35, **NHL 9** (its <85¢ legs give 20.5; the rest are +12 better than the ask), NCAAF 2. |
| P | V2: `*PROT`<96 veto | Unique `*PROT` YES legs by sport, clustered by game | NBA: 0.816 against 0.872 ask, 624 legs, 42 games, z −2.59. It holds after dropping the worst game (−4.3 pp, z −2.62). **NFL: 0.671 against 0.851, 76 legs, 7 games, −17.9 pp** (z −1.58; one game, NE–KC, missed 11 of 20). NHL, NCAAB, NCAAF and MLB have no `*PROT` legs on disk. |
| Y8 | N4: class bands stable over time | Placed unique legs at 85¢+, TRAIN before Dec 14 and TEST Dec 14–26, by sport | NO ceilings, tail totals and YES props hold within 2.1 pp of the ask in both halves for NBA, NHL and NFL (\|z\| ≤ 1.07). NFL TEST has 4 games. |
| Y5 | N1b/X3: reuse concentrates dollars, not misses | Hit − ask by reuse bucket, and the dollar share on legs reused in 4+ tickets, by sport | **Transfers.** No reuse bucket reaches \|z\| 1.5 in any sport. Dollar share on 4+ reuse: NBA 41% (27% without `*PROT`), NHL 35%, NFL 34%, NCAAB 27%, NCAAF 0%. |
| Y3 | N2/S1: rank by mid | Top-6 and top-10 per slate, one leg per game, 8 sort keys, by sport | **Cannot be powered per sport**: 4–7 dates for NBA and NHL. No key reaches \|t\| 2 except NBA YES-floor `model_iso`, **−2.83** (it loses). CLA-716's "top-of-slate staleness" lead sits in NBA NO ceilings (0.881 against 0.965 at K 6), but Y4 shows the 95–99 band is calibrated on 833 legs. **Lead closed.** |
| Y6 | N3/D5: Dabble `p` raw, NHL SOG flag | Murphy decomposition by league and era | "`p` worse than a constant" is **NHL period A only** (63 legs: −18.2 pp, Brier 0.297 against 0.247). NBA `p` beats a constant overall (0.2331 against 0.2363). NHL period B beats it too (0.2274 against 0.2309). **The NHL SOG shortfall is period A** (SOG under: p 0.752, hit 0.535, 43 legs). In period B: 0.584 against 0.558 (52 legs). **Retire D5.** |

**Rules this pass proposes (shadow only; nothing goes live without Blaine's yes):**
1. **R757-1 [P].** Keep P1 sport-agnostic for NBA, NHL and NCAAB: no sport offset. NFL, NCAAF and MLB inherit it with an `INHERITED_P1` tag until each has 300 tight graded legs.
2. **R757-2 [P].** Add a per-sport class prior to the T1 edge budget for `*PROT` YES under 96¢: **NBA −0.066 and NFL −0.238 per leg** (−0.137 without the worst game). One such NFL leg removes about 21% of a ticket's win probability; three remove 51%. The V2 veto already blocks these legs. The prior is for linting, post-mortems and ranking the urgency of the veto.
3. **R757-3 [P].** NFL `*PROT` YES 96¢+ rests on **8 legs in 3 games**. Tag them `G1_THIN_NFL` in shadow output and count them toward a 60-leg forward sample. The standing 96¢ rule still lets them anchor.
4. **R757-4 [P].** Retire **D5 `FLAG_NHL_SOG`**: its whole effect is period A. Replace it with **D6**, a Dabble per-league reliability monitor (trailing 60 legs per league; alert when hit − `p` < −8 pp at z ≤ −2.5). D6 is a flag only, with no shift.
5. **R757-5 [P].** Keep X3 (3 tickets per leg per wave) and X4 (one game at most 50% of wave dollars) identical in every sport. They are exposure rules; reuse is accuracy-neutral in all 5 sports with placed legs.
6. **R757-6 [P, parallel column only].** Log a second width-scored edge, `E_mid`, that scores wide unprotected legs at the mid, beside CLA-716's bid-scored `E`. Y1 shows the bid understates wide unprotected legs by 2–6 pp, so bid-scored E overstates the cost of a wide leg. Promotion needs live game-line evidence, which exists only for NBA line NO (16 wide legs). Wide `*PROT` stays vetoed (CLA-701).

**Verdict: 0 promotions.** This pass makes about 220 looks (§8). The Bonferroni bar is |z| ≈ 3.7. The only cell above 3 is NCAAB YES lines at 95–99, +1.83 pp, z 3.34, which is barred live and below the bar. The standing rules for Kalshi 100x–1000x tickets and Dabble 16-leg slips are unchanged.

---

## 1. What this pass adds over CLA-716 and its siblings

| Question | CLA-716 | Siblings (CLA-747/748/749/752) | CLA-757 (here) |
|---|---|---|---|
| P1 by sport | Pooled; tracker legs Dec 8–26 | CLA-748 X1: tracker policy factors by sport for the K-gate | Hit − mid by sport × class × width × half, on CLA-688's 32k last-pre-tip legs (Y1), by mid band (Y4), and on placed legs at the as-of quote (Y7) |
| Long-ticket excess (N5) | Pooled decomposition | — | **By sport** (Y2), with game-clustered `*PROT`<96 by sport and a leave-worst-game-out check |
| Class stability (N4) | Pooled TRAIN/TEST | CLA-748 X2: placed sport × class, unsplit | TRAIN/TEST by sport (Y8) |
| Reuse (N1b) | Pooled | — | By sport (Y5) |
| Sort keys (N2) | NBA and NHL pooled as "PROPS" | — | Split NBA YES / NBA NO / NHL / NCAAB (Y3) |
| Dabble (N3, D5) | Pooled by era | — | **By league × era × stat** (Y6). D5 retired |
| Supply / multiplier (N6/N7) | One Dec 28 snapshot | CLA-749: 92 pool snapshots by sport (median 2.8x; NFL adds 1.24x, NHL 1.09x, NCAAF 1.05x) | Not repeated. Cited in §3 |

---

## 2. Data

| Extract (all earlier briefs' files; read-only) | Rows used | Sports | Dates |
|---|---:|---|---|
| `CLA-688_scripts/p688.jsonl`: last pre-tip quote per tracked leg (`a1`, `b1`, `m1`, `w1`), with outcome | 32k legs, of which about 19k sit at mid 0.85–0.98 with a bid | NBA props, NCAAB lines, NHL props | Dec 3–26 (NCAAB to Dec 23) |
| `CLA-175_scripts/tl.jsonl`: placed ticket-leg rows with stake | 18,202 rows, 561 tickets | NBA, NFL, NHL, NCAAB, NCAAF; 9 MLB rows with no ask; 4 women's-college rows (`cwbb`) **excluded** | Sep 23–Dec 26 |
| `CLA-715_scripts/placed_asof.jsonl`: placed legs × last quote before placement | 7,358 rows; 3,873 with a bid | NBA, NHL, NCAAB | Dec 1–26 |
| `CLA-699_scripts/legs.jsonl`: tracked legs with 10 walk-forward candidate probabilities | 20,042 | NBA, NHL, NCAAB | Dec 8–26 |
| `CLA-055_scripts/legs_graded.jsonl`: Dabble slip legs | 537 unique | NBA 235, NHL 262, NFL 40 | Oct 21–Dec 11 |

**What is not on disk:**
- MLB: no graded Kalshi legs with an ask; the 9 rows from Sep 23 have none.
- NCAAF: no tracked quotes.
- NFL: no tracker quotes with bids, so P1 can be tested on NFL only against the ask.
- NHL: no `*PROT` series appears in any placed or tracked file.

---

## 3. Per-sport transfer table

| Sport | Analog of CLA-716's rules | Data availability | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | All of CLA-716 applies directly. It is the sport the rules were built on | Tracker 15k legs with bids; placed 3,583 unique legs; as-of placed 2,232 with bid; Dabble 235 | P1: tight mid calibrated within ±2 pp in every band (Y1, Y4); placed game-line NO −0.4 pp (Y7). `*PROT`<96: **−5.5 pp per leg** (z −2.6), i.e. −0.066 to E. `*PROT` 96+: 88 of 88 [M], consistent with CLA-276. Reuse neutral | Forward: log `cla757.leg_xsport.v1` per leg (§6). Score E and E_mid against realized misses per ticket. Promotion of E_mid needs 150 wide game-line legs |
| **NFL** | `*PROT` YES floors (receiving yards, receptions, passing yards) as anchors; NO ceilings and tails in research only | Placed: 422 unique legs at 85¢+ in 36 games; `*PROT` 84 legs in 7 games. No tracker bids. Dabble 40 legs (era A) | P1 unknown (no bids). Against the ask: NO ceilings −0.4 pp (291 legs, z −0.26), YES props +1.0 (58), tails −4.1 (22). **`*PROT`<96: −17.9 pp** (76 legs, 7 games; −10.9 without NE–KC). Per-leg E cost −0.24 (−0.14 without the worst game). `*PROT` 96+: 8 of 8, too few | (1) Add the NFL `*PROT` ladders to the tracker with bid and ask, so P1 can be tested: 300 tight legs needs about 6 NFL Sundays at current volume. (2) Forward-count `G1_THIN_NFL` legs to 60 in 15+ games; demote NFL 96¢+ anchors only if the lower bound falls under 0.94. (3) Score NFL long tickets by the Y2 decomposition each week |
| **NHL** | Tail-total NO boosters (goalie, xG and referee filters) and game lines. Player props in research only: no `*PROT` series exists and NO ceilings are banned | Tracker 2.4k NO legs with bids; placed 847 unique; as-of 685 with bids; Dabble 262 | P1: tight NO ceilings within ±1 pp (Y1, Y4). Placed tails: TRAIN +3.9, TEST −0.2 (Y8). Long tickets: **the only sport whose non-<85¢ legs beat the ask** (+12 misses better). <85¢ legs carry its whole excess (20.5) | Booster forward log: tails at mid ≥ 0.85 and ≤ 4¢ wide, scored against the mid after the 2:30 PM PT goalie check. 100 tail legs in 40+ games; check hit − mid within ±3 pp. **Dabble D6 monitor** replaces D5 |
| **NCAAB** | Barred live (standing order). Rules are research only | Tracker 14.6k lines; placed 457 unique; as-of 956 with bid | P1 holds (Y1). Top band: YES lines at 95–99 run **+1.83 pp** (z 3.34). Placed tails −2.7 TRAIN / +1.6 TEST. Long-ticket NCAAB legs −3.6 pp row (−1.6 unique) | Research flag `NCAAB_TOP_FAV_UNDERPRICED`. Forward 300 legs on untouched dates, needs t ≥ 3. Live value is zero unless Blaine lifts the NCAAB exclusion |
| **NCAAF** | Bowl and CFP game lines only (spreads, team totals) | 47 unique placed legs (46 tails), 22 games; no tracker | Tails −3.9 pp (z −0.84). Not distinguishable from 0 | Bowl season only. Log tracker quotes for KXNCAAFSPREAD and KXNCAAFTEAMTOTAL with bid and ask at the pregame refresh. CLA-749 τ supply about 1.05x, so NCAAF never carries a rung |
| **MLB** | Pitcher K and outs floors as `*PROT` anchors; team-total NO boosters. Batter hits and total bases are the NFL receiving analog | No graded Kalshi legs with an ask. Specialist walk-forward K and outs buckets exist [R CLA-031/070] | Unknown. CLA-070's buckets fold onto the favoured side, so they are not a leg-level hit-versus-mid test | Freeze `cla757.leg_xsport.v1` before Opening Day 2027. First 30 slates: tracker quotes with bid and ask for K, outs and team-total ladders; P1 check per class at 300 legs; `*PROT` 96+ forward sample to 60 legs before any anchor use |

---

## 4. Measurements

### 4.1 Y1 — P1 by sport, class and width (last pre-tip quote, CLA-688 panel)

Hit − mid (pp) and z clustered by game. H1 is before Dec 15, H2 is Dec 15–26. Width is rounded to 4 dp (the CLA-699 float fix).

| Sport | Class | Width | Legs | Games | Hit | Mid | Hit − mid (z) | Hit − bid | Hit − ask | H1 / H2 hit − mid |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| NBA | NO ceil | ≤2¢ | 3,790 | 117 | 0.912 | 0.907 | +0.50 (1.18) | +1.20 | −0.19 | −0.50 / +1.30 |
| NBA | NO ceil | 3–4¢ | 824 | 107 | 0.915 | 0.916 | −0.09 (−0.08) | +1.55 | −1.73 | +0.74 / −0.60 |
| NBA | NO ceil | >4¢ | 215 | 60 | 0.912 | 0.909 | +0.23 (0.11) | +3.55 | −3.08 | +7.86 / −1.90 |
| NBA | YES floor | ≤2¢ | 1,662 | 117 | 0.905 | 0.897 | +0.78 (1.04) | +1.47 | +0.10 | +1.62 / +0.14 |
| NBA | YES floor | 3–4¢ | 305 | 95 | 0.921 | 0.896 | +2.53 (1.75) | +4.18 | +0.88 | +3.17 / +2.23 |
| NBA | YES floor | >4¢ | 57 | 30 | 0.877 | 0.891 | −1.39 (−0.38) | +2.12 | −4.91 | — |
| NCAAB | Line NO | ≤2¢ | 2,772 | 629 | 0.918 | 0.918 | −0.02 (−0.03) | +0.79 | −0.83 | −0.36 / +0.36 |
| NCAAB | Line NO | 3–4¢ | 1,840 | 592 | 0.935 | 0.931 | +0.48 (0.61) | +2.14 | −1.19 | +1.21 / −1.92 |
| NCAAB | Line NO | >4¢ | 841 | 346 | 0.923 | 0.921 | +0.14 (0.11) | +3.61 | −3.33 | +0.73 / −0.79 |
| NCAAB | Line YES | ≤2¢ | 1,343 | 514 | 0.906 | 0.914 | −0.75 (−0.69) | +0.05 | −1.55 | −0.50 / −1.00 |
| NCAAB | Line YES | 3–4¢ | 872 | 467 | 0.916 | 0.913 | +0.32 (0.26) | +2.00 | −1.36 | −0.02 / +1.42 |
| NCAAB | Line YES | >4¢ | 472 | 227 | 0.930 | 0.912 | +1.81 (1.01) | +6.35 | −2.73 | +2.05 / +1.48 |
| NHL | NO ceil | ≤2¢ | 898 | 108 | 0.905 | 0.897 | +0.88 (0.71) | +1.59 | +0.16 | −0.41 / +3.77 (z 2.17) |
| NHL | NO ceil | 3–4¢ | 189 | 63 | 0.889 | 0.908 | −1.88 (−0.86) | −0.30 | −3.45 | −1.38 / −3.30 |
| NHL | NO ceil | >4¢ | 15 | 10 | 0.933 | 0.930 | +0.30 | — | — | — |

**Reading (Devon).**
- P1 transfers across the three sports with quotes. No cell is past |z| 1.75 over the whole period. The two half-period cells past 2 (NHL NO ≤2¢ H2 +3.8; NBA NO ≤2¢ H2 +1.3, z 2.42) both say the mid *under*-predicts, and they are 2 of about 45 looks.
- **Wide unprotected quotes are still calibrated at the mid.** The bid misses by +1.6 to +6.4 pp in every sport, and so does the ask in the other direction. On these legs, CLA-716's P2 (score a wide game line at the bid) is conservative by about half the width. That is the basis for R757-6's parallel `E_mid` column.
- Brier agrees: the mid is best or tied in 13 of 15 cells (`y1_mid_by_sport_width.json`).

**Maya's objection.** These are tracker NBA and NHL *props* and NCAAB *lines*. None is a live-eligible NBA, NHL or NFL game line. CLA-701's wide `*PROT` 96¢+ finding (−12 pp) is a different class. So R757-6 stays a parallel column. The only live-class evidence is Y7's NBA line NO (16 wide legs, −1.06 pp against the mid).

### 4.2 Y4 — top-of-board bands, tight quotes only (≤ 4¢)

| Sport | Class | Mid 85–90 | Mid 90–95 | Mid 95–99 |
|---|---|---|---|---|
| NBA | NO ceil | +0.70 (1,933; z 1.04) | +0.28 (1,883) | **0.00** (833; 0.962 vs 0.962) |
| NBA | YES floor | +1.97 (1,077; z 1.95) | +0.09 (793) | −1.09 (101) |
| NCAAB | Line NO | +0.21 (1,321) | −0.43 (1,704) | +0.57 (1,917; z 1.27) |
| NCAAB | Line YES | −1.62 (709) | −0.36 (1,075) | **+1.83 (535; z 3.34)** |
| NHL | NO ceil | −0.06 (549) | +0.84 (505) | +1.33 (33) |

There is no top-of-board shortfall in any sport. The NBA NO K = 6 shortfall in Y3 (5 misses in 42 legs against 1.5 expected) is a property of the one-per-game top pick on 7 dates, not of the 95–99 band. **The CLA-716 "staleness" lead is closed.**

NCAAB YES 95–99 is the only cell near significance, and it points the other way: heavy NCAAB favourites hit *more* than their mid (0.985 against 0.967). It is barred live and logged as a research flag.

### 4.3 Y7 — placed legs against the last quote before placement (CLA-715 panel, unique legs, mid ≥ 0.85, ≥ 15 legs)

| Sport | Class | Width | Legs | Games | Hit | Mid | Hit − mid (z) | Hit − ask |
|---|---|---|---:|---:|---:|---:|---|---:|
| NBA | Line NO | tight | 155 | 15 | 0.890 | 0.894 | −0.39 (−0.13) | −1.19 |
| NBA | Line NO | wide | 16 | 6 | 0.875 | 0.886 | −1.06 | −3.94 |
| NBA | Line YES | tight | 22 | 10 | 0.818 | 0.899 | −8.05 (−0.95) | −8.91 |
| NBA | Prop NO | tight | 662 | 65 | 0.921 | 0.896 | +2.58 (2.08) | +1.84 |
| NBA | Prop YES (unprotected) | tight | 329 | 55 | 0.897 | 0.894 | +0.31 (0.17) | −0.40 |
| NCAAB | NO | tight | 176 | 119 | 0.903 | 0.898 | +0.53 | −0.57 |
| NCAAB | YES | tight | 99 | 70 | 0.828 | 0.896 | −6.76 (−1.26) | −7.95 |
| NHL | Prop NO | tight | 150 | 30 | 0.873 | 0.885 | −1.17 (−0.35) | −2.03 |

None of the `*PROT` placed legs in this panel carries a bid at mid ≥ 0.85, so P3 cannot be re-tested here. Placed-leg calibration to the mid holds in every sport within its SE.

### 4.4 Y2 — where long-ticket excess misses come from, by sport

Tickets with 21+ legs, all legs priced, dated Dec 26 or earlier. Excess misses = rows × (ask − hit).

| Sport | Rows | Excess misses | Per row | Main contributors (excess) |
|---|---:|---:|---:|---|
| NBA | 7,261 | 76.7 | +1.06 pp | `*PROT`<96 **68.6**, <85¢ 24.0, NO ceil 14.8; YES props −17, tails −10.5 |
| NFL | 1,225 | **57.6** | **+4.70 pp** | `*PROT`<96 **24.4**, <85¢ 20.9, NO ceil 6.0, tails 3.8, YES props 2.9 |
| NCAAB | 1,120 | 34.5 | +3.08 pp | tails 26.1, <85¢ 13.8 |
| NHL | 2,561 | 8.7 | +0.34 pp | <85¢ 20.5; NO ceil −7.7, tails −3.7 |
| NCAAF | 56 | 2.4 | — | — |
| **All** | 12,223 | **179.9** | | |

Leg-group cells (row-weighted, date-clustered SE; unique-leg gap in brackets):

| Sport | Group | Rows | Unique | Hit − ask (SE) [unique] |
|---|---|---:|---:|---|
| NBA | `*PROT`<96 | 1,204 | 542 | −5.70 (3.53) [−5.05] |
| NBA | `*PROT`96+ | 114 | 50 | +2.58 (1.94) [+2.72] |
| NBA | NO ceil | 2,695 | 1,675 | −0.55 (0.87) [+0.50] |
| NBA | YES prop | 1,429 | 976 | +1.20 (1.01) [+0.08] |
| NBA | <85¢ | 1,463 | 999 | −1.64 (2.21) [−0.05] |
| NFL | `*PROT`<96 | 107 | 64 | **−22.82 (15.5)** [−19.94] |
| NFL | NO ceil | 416 | 291 | −1.44 (1.85) [−0.40] |
| NFL | <85¢ | 567 | 322 | −3.69 (2.87) [−3.46] |
| NHL | NO ceil | 1,606 | 719 | +0.48 (0.95) [+1.31] |
| NHL | <85¢ | 761 | 419 | −2.69 (2.26) [−1.84] |
| NCAAB | tails | 734 | 397 | −3.56 (3.51) [−1.59] |

**Reading.**
- T2 transfers as written. In every sport the excess lives in classes the standing orders or CLA-716 already veto: `*PROT`<96, NCAAB and under 85¢.
- With those removed, the residual is −15.9 misses for NBA (better than the ask), −11.8 for NHL, and +12.3 for NFL on about 540 rows (+2.3 pp).
- The NFL residual is not significant: its NO ceilings are −0.4 pp on unique legs, and its tails are 29 rows.
- NFL is where a long ticket costs most per leg, almost all through the two vetoed classes.

### 4.5 `*PROT` YES under 96¢ by sport (unique legs, clustered by game)

| Sport | Legs | Games | Ask | Hit | Hit − ask | z (game) | Without worst game | E cost per leg ln(hit/ask) | Share of win probability kept |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| NBA | 624 | 42 | 0.872 | 0.816 | −5.49 | −2.59 | −4.31 (z −2.62; without DEN–LAC Dec 21) | **−0.066** | 0.936 per leg; 0.718 for five |
| NFL | 76 | 7 | 0.851 | 0.671 | −17.93 | −1.58 | −10.88 (z −1.44; without NE–KC Dec 21) | **−0.238** (−0.137 without the worst game) | 0.788 per leg; 0.490 for three |

By NFL series:
- receiving yards: 0.581 against 0.835 (31 legs);
- passing yards: 0.615 against 0.871 (13);
- receptions: 0.773 against 0.870 (22);
- rushing yards: 7 of 7.

By NBA series:
- points: 0.757 against 0.866 (148);
- assists: 0.798 against 0.875 (104);
- rebounds: 0.856 against 0.888 (208);
- threes: 0.861 against 0.872 (122).

At 96¢+: NBA 88 of 88, NFL 8 of 8 [M].

**Reading.** The V2 veto transfers to NFL, and the evidence is stronger per leg but thinner (7 games). NFL yardage floors under 96¢ are the worst class on disk, consistent with CLA-105 ("NFL floors fail late") [R]. The NBA effect is concentrated in points and assists, not rebounds or threes. That is a lead for a series-level split *inside* the already-vetoed class, so it changes no decision.

### 4.6 Y8 — N4 class stability by sport (placed unique legs at 85¢+, `*PROT` excluded; z clustered by game)

| Sport | Class | TRAIN (< Dec 14): n, hit − ask (z) | TEST (Dec 14–26): n, hit − ask (z) |
|---|---|---|---|
| NBA | NO ceil | 748, +0.81 (0.87) | 949, +0.02 (0.02) |
| NBA | tails | 134, +2.90 (0.95) | 133, +1.44 (0.40) |
| NBA | YES prop | 791, +0.97 (1.05) | 284, −1.94 (−0.87) |
| NHL | NO ceil | 526, +0.94 (0.64) | 215, +2.06 (0.98) |
| NHL | tails | 61, +3.92 (1.07) | 38, −0.18 (−0.03) |
| NFL | NO ceil | 200, −0.50 (−0.24) | 91 (4 games), −0.38 (−0.31) |
| NFL | YES prop | 46, −1.74 (−0.38) | — |
| NCAAB | tails | 328, −2.72 (−1.22) | 91, +1.55 (0.57) |
| NCAAF | tails | 45, −4.11 (−0.88) | — |

No class drifts by more than 3 pp between halves in any sport with 100+ legs. The ask is a stable leg probability for the non-`*PROT` classes in NBA, NHL and NFL.

### 4.7 Y5 — reuse by sport (unique legs at 85¢+)

| Sport | Legs | $ | Mean tickets per leg | $ on legs in 4+ tickets | r1 | r2–3 | r4+ |
|---|---:|---:|---:|---:|---|---|---|
| NBA | 3,583 | 14,442 | 1.83 | **41%** (27% without `*PROT`) | −0.01 (z −0.02) | +0.39 (0.71) | −1.62 (−0.99) |
| NHL | 847 | 2,689 | 2.24 | 35% | +2.15 (1.31) | +1.35 (0.99) | −0.57 (−0.42) |
| NFL | 422 | 1,672 | 1.74 | 34% (12% without `*PROT`) | +0.88 (0.51) | −5.72 (−1.14) | −7.42 (−1.42) |
| NCAAB | 457 | 1,089 | 1.87 | 27% | −2.28 (−1.20) | +1.51 (0.99) | −3.52 (−0.69) |
| NCAAF | 47 | 74 | 1.09 | 0% | −4.11 | — | — |

Reuse is accuracy-neutral everywhere, so X3 transfers unchanged. NFL's negative r4+ cell is the `*PROT`<96 legs: its share drops from 34% to 12% without them.

### 4.8 Y3 — sort keys by sport (one leg per game, mid 0.85–0.97)

| Pool, K | Dates | Mid key: hit / mean mid | Notable keys (hit, paired t against mid) |
|---|---:|---|---|
| NBA all, 6 | 7 | 0.881 / 0.965 | model 0.976 (t 1.92); ask 0.929 (1.55) |
| NBA NO ceil, 6 | 7 | 0.881 / 0.965 | mid_iso and model 0.952 (1.44) |
| NBA YES floor, 6 | 7 | 0.952 / 0.955 | **model_iso 0.857 (−2.83)** |
| NBA all, 10 | 4 | 0.900 / 0.964 | bid and model_iso 0.950 (1.73) |
| NHL, 6 | 5 | 0.900 / 0.947 | model 0.967 (1.63); mid_iso 0.867 (−1.0) |
| NHL, 10 | 4 | 0.925 / 0.939 | mid_iso 0.850 (−1.57) |
| NCAAB, 6 | 13 | 0.962 / 0.964 | ask 0.923 (−1.9) |
| NCAAB, 10 | 12 | 0.950 / 0.963 | model_iso 0.908 (−1.24) |

The isotonic model ranking loses again, now in NBA YES floors (t −2.83), repeating CLA-716's NCAAB −3.21. No sport has 10 dates, so no challenger can meet the board rule (t ≥ 3, 10+ dates, 300+ legs). S1 stands in every sport. The raw `model` key's positive t (1.92, 1.63) rests on 7 and 5 dates; it is logged and not acted on.

### 4.9 Y6 — Dabble by league and era

| League | Era | Legs | Base rate | Brier `p` | Brier constant | Reliability / resolution | Hit − `p` | `p` ≥ 0.70: n, hit − `p` |
|---|---|---:|---:|---:|---:|---|---:|---|
| NBA | A (to Nov 14) | 140 | 0.621 | 0.2297 | 0.2353 | 0.0111 / 0.0162 | −0.85 | 11, +8.4 |
| NBA | B (Nov 28–Dec 11) | 95 | 0.611 | 0.2381 | 0.2378 | 0.0036 / 0.0017 | −0.37 | 2 |
| NHL | A | 63 | 0.556 | **0.2970** | 0.2469 | **0.0622** / 0.0142 | **−18.15** | 40, **−28.8** |
| NHL | B | 199 | 0.638 | 0.2274 | 0.2309 | 0.0087 / 0.0116 | −0.83 | 56, −2.7 |
| NFL | A | 40 | 0.675 | 0.2165 | 0.2194 | 0.0494 / 0.0538 | −5.6 | 20, −13.2 |

NHL by stat and side:

| Era | Stat, side | Legs | `p` | Hit |
|---|---|---:|---:|---:|
| A | SOG under | 43 | 0.752 | 0.535 |
| A | points under | 20 | 0.704 | 0.600 |
| B | SOG under | 52 | 0.584 | 0.558 |
| B | SOG over | 16 | 0.595 | 0.563 |
| B | assists under | 51 | 0.764 | 0.745 |
| B | points under | 32 | 0.667 | 0.594 |
| B | points over | 36 | 0.625 | 0.667 |

**Reading.**
- CLA-716's pooled "Dabble `p` worse than a constant" is an NHL period-A artifact: 63 legs, two-thirds of them 0.70+ SOG and points unders.
- In period B, NHL `p` beats a constant and is calibrated within 1 pp.
- D5's SOG shortfall is −2.6 pp in period B (52 legs). **Retire D5.**
- NBA `p` beats a constant over the whole sample.
- NFL has 40 legs, all in period A, and its 0.70+ legs ran −13 pp (20 legs). That is too few for a rule; D6 will watch it.
- A 16-leg slip built in NHL period-A conditions would have kept 0.011 of its fair all-hit probability ((0.556/0.738)^16). That is what an undetected league regime costs, and it is why D6 exists.

---

## 5. Rule set changes (shadow specification)

Everything not listed here stays as written in CLA-716 §4.

| ID | Change | Sports | Basis |
|---|---|---|---|
| P1 (confirmed) | `p̂ = mid` when `w ≤ 0.04`. No sport offset | NBA, NHL, NCAAB measured; NFL, NCAAF and MLB tagged `INHERITED_P1` | Y1, Y4, Y7, Y8 |
| P2 (unchanged) + **R757-6** | Wide game line: `p̂ = bid` for gating. Also log `p_mid_alt = mid`, and log `E_mid` beside `E` | all | Y1: bid off by +1.6 to +6.4 pp on wide unprotected legs |
| **R757-2** T1 class priors | `*PROT` YES <96¢ prior by sport: NBA `hit/ask` 0.936, NFL 0.788; others use NBA's until measured | NBA, NFL (MLB inherits NBA) | §4.5 |
| **R757-3** `G1_THIN_NFL` | Tag NFL `*PROT` 96¢+ anchors. Shadow count to 60 legs in 15+ games; demote if Wilson lower bound < 0.94 | NFL | 8 of 8 in 3 games |
| T2 (confirmed) | Long-ticket gate unchanged; the excess is all in vetoed classes in each sport | all | Y2 |
| X3 / X4 (confirmed) | Unchanged | all | Y5 |
| S1 (confirmed) | Rank by tight mid. Never by isotonic model (now t −2.83 on NBA YES floors as well as t −3.21 on NCAAB) | all | Y3 |
| **D5 retired** | Drop `FLAG_NHL_SOG` | NHL Dabble | Y6 |
| **D6 [new, flag only]** | Per league, trailing 60 graded Dabble legs: `FLAG_DABBLE_LEAGUE_DRIFT` when mean(hit − `p`) < −0.08 and z ≤ −2.5 (z clustered by slate). No shift or cap. Blaine's call whether to trim that league's legs on a flagged night. Slips stay exactly 16 legs, at most 1 per player | NBA, NHL, NFL | Y6 (NHL period A would have fired) |
| Research flag | `NCAAB_TOP_FAV_UNDERPRICED`: NCAAB YES line at mid ≥ 0.95, tight | NCAAB (barred live) | Y4 z 3.34 |

Unchanged standing rules:
- Every Kalshi parlay keeps Protected Picks on, and `*PROT` is mandatory on every YES player prop.
- No player NO ceilings. No NCAAB legs on live tickets.
- When a safer rung is at its exposure cap, switch player; never drop to a tighter rung.
- Stakes in plain dollars; the placer always gets `--stake`. Dabble slips are exactly 16 legs.

---

## 6. Shadow-output schema

`cla757.leg_xsport.v1`, one row per candidate leg per build. It extends `cla716.leg_rule.v1`:

```json
{"schema":"cla757.leg_xsport.v1","built_pt":"2026-12-28T14:45:00-08:00","ticker":"KXNFLRECYDSPROT-...","side":"yes","sport":"nfl","cls":"PROT_YES","protected":true,"ask":0.97,"bid":0.94,"w":0.03,"mid":0.955,"p_hat":0.955,"p_src":"mid","p1_status":"INHERITED_P1","p_mid_alt":0.955,"class_prior_ratio":null,"gate":"G1","tags":["G1_THIN_NFL"],"vetoes":[],"research_flags":[],"pregame":true}
```

`cla757.ticket_xsport.v1` extends `cla716.ticket_rule.v1` with:
- `E_mid` (wide legs at the mid) and `E_prior` (Σ ln of class prior ratios over vetoed legs, lint only);
- `sport_mix`, e.g. `{"nba":12,"nhl":6,"nfl":4}`;
- `n_inherited_p1`, `n_thin_anchor`;
- after settlement: `excess_miss_by_sport` (misses minus expected at `p̂`).

`cla757.dabble_monitor.v1`, one row per league per graded slate:

```json
{"schema":"cla757.dabble_monitor.v1","league":"nhl","asof":"2026-12-11","n_trailing":60,"mean_gap":-0.008,"z":-0.12,"flag":false}
```

---

## 7. Prototype (Python, unexecuted specification)

```python
import math

INHERITED = {"nfl", "ncaaf", "mlb"}
PROT_LT96_RATIO = {"nba": 0.936, "nfl": 0.788}   # hit/ask, Sec 4.5; others default to nba

def leg_xsport(leg):
    ask, bid = leg["ask"], (leg.get("bid") or 0.0)
    w = round(ask - bid, 4) if bid > 0 else None
    mid = (ask + bid) / 2 if bid > 0 else ask
    out = {"w": w, "mid": mid, "tags": [], "vetoes": [], "research_flags": [],
           "p1_status": "INHERITED_P1" if leg["sport"] in INHERITED else "MEASURED"}
    if leg["sport"] == "ncaab":
        out["vetoes"].append("V1_NCAAB")
        if leg["side"] == "yes" and w is not None and w <= 0.04 and mid >= 0.95:
            out["research_flags"].append("NCAAB_TOP_FAV_UNDERPRICED")
    if leg.get("player") and leg["side"] == "no":
        out["vetoes"].append("V3_PLAYER_NO_CEILING")
    if leg.get("player") and leg["side"] == "yes" and not leg.get("protected"):
        out["vetoes"].append("V3_UNPROTECTED_YES_PROP")
    if leg.get("protected") and leg["side"] == "yes":
        if ask < 0.96 or w is None or w > 0.04:
            out["vetoes"].append("V2_PROT_FLOOR_OR_WIDE")
            r = PROT_LT96_RATIO.get(leg["sport"], PROT_LT96_RATIO["nba"])
            out.update(p_hat=min(mid, ask * r), p_src="class_prior",
                       class_prior_ratio=r, p_mid_alt=mid)
            return out
        if leg["sport"] == "nfl":
            out["tags"].append("G1_THIN_NFL")
        out.update(p_hat=mid, p_src="mid", class_prior_ratio=None, p_mid_alt=mid)
        return out
    if w is None or w > 0.04:
        out.update(p_hat=(bid if bid > 0 else ask - 0.03), p_src="bid",
                   p_mid_alt=mid, class_prior_ratio=None)
        out["tags"].append("WARN_WIDE")
    else:
        out.update(p_hat=mid, p_src="mid", p_mid_alt=mid, class_prior_ratio=None)
    if mid < 0.85:
        out["vetoes"].append("V5_LT85")
    return out

def ticket_edges(legs):
    E = sum(math.log(l["p_hat"] / l["mid"]) for l in legs)
    E_mid = sum(math.log(l["p_mid_alt"] / l["mid"]) for l in legs)   # 0 by construction
    E_prior = sum(math.log(l["class_prior_ratio"]) for l in legs if l.get("class_prior_ratio"))
    return {"E": E, "E_mid": E_mid, "E_prior": E_prior}

def dabble_monitor(graded, league, n=60):
    """graded: chronological list of {league, slate, p, hit}; D6 flag only."""
    rows = [r for r in graded if r["league"] == league][-n:]
    if len(rows) < n:
        return {"league": league, "n_trailing": len(rows), "flag": False}
    gaps = {}
    for r in rows:
        gaps.setdefault(r["slate"], []).append(r["hit"] - r["p"])
    s = sum(sum(g) for g in gaps.values())
    v = sum(sum(g) ** 2 for g in gaps.values())
    mean = s / len(rows)
    z = s / math.sqrt(v) if v > 0 else 0.0
    return {"league": league, "n_trailing": len(rows), "mean_gap": mean, "z": z,
            "flag": mean < -0.08 and z <= -2.5}
```

`E_mid` is zero by construction under P1. It differs from `E` only through `WARN_WIDE` legs, which is exactly the R757-6 comparison. The ticket builder itself is CLA-716 §7, unchanged.

---

## 8. Red team (Maya) and multiple-testing ledger

1. **Panel overlap.** The CLA-688 tracker legs and the CLA-699 legs come from the same tracker over overlapping dates, so Y1, Y3 and Y4 are not independent of CLA-716's N2. Y7 (placed legs at the as-of quote) and Y2/Y8 (placed legs at the ask) are separate panels.
2. **Few clusters.** The NFL `*PROT`<96 result rests on 7 games, and one game holds 11 of the 25 misses. That is why R757-2 publishes the without-worst-game ratio beside the headline, and why NFL is a lint prior, not a new veto: the veto already exists.
3. **Ask against mid.** The placed panels (Y2, Y5, Y8, §4.5) score against the placement ask, not the mid, because `tl.jsonl` has no bid. Under P1 the ask sits a half-spread above the mid. These gaps are therefore biased negative by about w/2 (1–2 pp for tight legs), which makes the calibrated-class conclusions conservative.
4. **Row weighting.** Y2's row-weighted cells count copies (CLA-715 copy inflation). The unique-leg column is given beside each. The conclusions (excess sits in vetoed classes) hold on unique legs.
5. **Dabble eras.** Period A and period B differ in slate construction as well as in time. D6 is built to detect a regime, not to explain it.
6. **Ledger.**

| Test | Looks |
|---|---:|
| Y1 (15 cells × all, H1, H2) | 45 |
| Y2 | 36 |
| §4.5 | 6 |
| Y3 (10 pools × 7 keys) | 70 |
| Y4 | 16 |
| Y5 | 14 |
| Y6 | 12 |
| Y7 | 8 |
| Y8 | 17 |
| **Total** | **≈ 224** |

The Bonferroni two-sided 5% bar is |z| ≈ 3.7. The maximum here is 3.34 (NCAAB YES 95–99, barred live). **Nothing is promoted.**

### Promotion criteria (forward, untouched dates only, after Backtest 05; each with a ledger entry, single-contract paper test first, and Blaine's yes)

| Rule | Promote when |
|---|---|
| R757-1 per-sport P1 (NFL, NCAAF, MLB) | 300+ tight graded legs, 10+ dates, hit − mid within ±2 pp, \|z\| < 2 → drop the `INHERITED_P1` tag |
| R757-2 NFL class prior | Already vetoed. Update the prior once there are 150+ unique NFL `*PROT`<96 legs in 20+ games |
| R757-3 `G1_THIN_NFL` | Lift the tag at 60 legs in 15+ games with Wilson lower bound ≥ 0.94; demote NFL 96¢+ anchors if below |
| R757-6 `E_mid` | 150+ wide live-class game-line legs (NBA, NHL, NFL); hit − mid within ±2 pp and hit − bid ≥ +2 pp at t ≥ 3.0 |
| D6 Dabble monitor | Flag-only, so no t-stat is needed. Blaine decides whether a flagged league is trimmed |
| NCAAB research flag | 300 forward legs, t ≥ 3.0. Live value stays zero while NCAAB is excluded |

---

## 9. Sora — exploration notes (logged for `research/alpha_scanner/EXPLORATION_LOG.md`; not appended by this worker)

- The mid's calibration on *wide* tracker legs (Y1) says width is noise around a fair centre on unprotected books. CLA-701's wide `*PROT` failure then suggests the protected book's width carries *direction*: the ask leans toward the fragile side. Hypothesis for Maya: on `*PROT` books, the bid is closer to the truth than the ask by more than w/2.
- NCAAB favourites at 95–99 are under-priced (+1.8 pp). That is the mirror of the favourite–longshot bias, and in the opposite direction to F2's Polymarket result. Check it on NBA game lines once 300 tight placed legs exist.
- NFL `*PROT` yardage floors failing in a single game (NE–KC) is a game-script tail. A cross-domain angle is a survival model on team pass rate given the score at halftime. That is a CLA-282-style simulator, which was rejected for NBA; the NFL version is untested.
- The Dabble NHL period-A collapse lines up with early-season `p` built on last-season rates. An expanding-window "season age" feature is the obvious test, and is cheap to run once 2027-28 data starts.

---

## 10. Files

`CLA-757_scripts/`:

| File | What |
|---|---|
| `y1_mid_by_sport_width.json` | Y1 |
| `y2_long_ticket_by_sport.jsonl` | Y2 |
| `y3_topk_by_sport.jsonl` | Y3 |
| `y4_midband_by_sport.jsonl` | Y4 |
| `y5_reuse_by_sport.json` | Y5 |
| `y6_dabble_by_league.json` | Y6 |
| `y7_placed_mid_by_sport.jsonl` | Y7 |
| `y8_class_split_by_sport.jsonl` | Y8 |
| `README.md` | the programs |
