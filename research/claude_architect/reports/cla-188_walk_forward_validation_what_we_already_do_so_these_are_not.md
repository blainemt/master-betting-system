# CLA-188 — Walk-forward validation: "What we ALREADY do (so these are NOT gaps)"

Claude Architect, Worker 2. Written 2026-12-27 (PT). Research and specification only: no bets, no RFQs, no database opened, no production file edited, nothing committed.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "What we ALREADY do (so these are NOT gaps)" (12 rows, 45 study IDs).

---

## 1. Verdict

The section is right that the twelve ideas have been studied. It is wrong, for two of the twelve rows, that the idea is something we *do* when a 90%+ leg is priced. Judged on realized hit rate and calibration of 90%+ legs:

| # | Row of the audit table | What the walk-forward shows | Verdict |
|---|---|---|---|
| 1 | Shin / power / additive devig | Live code uses none of these. It uses the proportional method (`research/live_snipe/prewarm_pool.py:622`), which was the worst of four methods on every 90%+ sample: +1.21 pp under-estimate on 11,428 tight Kalshi legs and +2.86 pp on 646 NCAAB sportsbook favourites. The power method was within 0.6 pp on both. | **PROMOTE TO SHADOW**: power devig for the sportsbook anchor (S1) |
| 4 | NB2 / ZIP tail distributions | Live tail-total probabilities come from a normal curve with a fixed SD per sport (`prewarm_pool.py:863, 893`). On MLB it claims 94.3% on NO-Over ceilings that hit 91.8% (31,359 legs) and under-claims floors by 3.2 pp. A walk-forward NB2 is within 0.3 pp on both tails. NHL totals are under-dispersed, so NB2 does not apply there; a prior-season empirical table is within 0.5 pp. | **PROMOTE TO SHADOW**: count-tail engine for MLB and NHL (S2) |
| 1b | Kalshi two-sided quote | The mid is the additive devig and, for two outcomes, also the Shin devig (identical on all 22,573 rows). It is calibrated (+0.28 pp, SE 0.20). No fitted spread share and no method selector beat it. | **KEEP** the mid as the Kalshi anchor; reject the alternatives |
| 11 | Kalshi favourite-longshot bias / longshot NO | No stable NO-over-YES gap at 90c+. NBA NO +0.42 pp vs YES −0.19 pp against the mid (difference 0.6 pp, SE 0.7); the sign flips between price bands. | **REJECT** as a leg tilt |
| 7 | Kalman / EWMA recalibration | FBQ-305 is still `launched`, with no result. A walk-forward Kalman intercept filter fixes the NCAAB level but recovers 8% of the Brier gap to the mid; it makes NBA and NHL slightly worse. | **REJECT** as a probability source; usable as a drift monitor only |
| 2, 3 | Consensus weighting, steam / stale quotes | Multi-book quotes sit in parquet this runner cannot read. Quote lead time does not change mid calibration (all four lead buckets within 1.5 SE). CLA-113 already showed line moves pass through to tail legs one for one. | No change; not a gap |
| 5, 6, 8, 9, 10, 12 | Copulas, Monte Carlo, matchup/minutes/usage, goalie/xG, maker-taker, risk engine | Not re-run here. Earlier CLA walk-forwards (cited in section 9) found none of them improves 90%+ leg accuracy over the mid. Rows 10 and 12 are about execution and staking, not leg accuracy. | No change; not a gap for leg accuracy |

Coverage audit of the 45 cited IDs: 37 are finished, 7 are `launched` in the queue with no summary in `MASTER_FINDINGS.md` (XRES-001, GH-015, GH-016, FBQ-408, FBQ-421, FBQ-305, ESS-001) and 1 is `held` (FBQ-368). The audit table itself flags four of those eight as queued, launched or held; XRES-001, GH-015, GH-016 and FBQ-421 are cited as coverage with no flag. Of the 37 finished, 33 are NO EDGE. Their verdicts turn on return gates (post-fee ROI and EDGE flags), not on 90%+ hit rate, and the live devig and tail formulas are not any of the methods the row names.

Three limits on these verdicts. The Kalshi panel has no `*PROT` tickers, no NFL, NCAAF or MLB legs and only 22 slate dates. The MLB test ends in 2025 and MLB is out of season until late March 2027. The NHL market-total sample is 139 games.

---

## 2. How the topic was read

The brief's topic is a document heading. I read it as twelve claims of the form "external idea X is already covered", and asked of each: does the covered idea, as it exists on disk or in live code, improve the realized hit rate or calibration of 90%+ legs (protected YES floors, NO ceilings, tail-total and alt-spread boosters)?

Two kinds of evidence:

1. **Coverage audit** (section 3): status and verdict of every cited study, and which method live code runs.
2. **Fresh walk-forward tests** (sections 4 to 8) for the rows that can be scored from readable files: devig method, favourite-longshot side bias, Kalman recalibration, count-distribution tails, and the live normal tail and margin formulas.

Rows that need multi-book parquet or possession simulators are carried by earlier CLA results and marked as not re-run.

### Tools and data

`python3` and DuckDB were refused in this runner, so every number comes from single-line `jq` programs over JSONL and CSV. The programs and extracts are in `research/claude_architect/reports/CLA-188_scripts/` (`README.md`). The Python prototype there was **not executed**.

| Source | Rows | Used for |
|---|---|---|
| `CLA-174_scripts/panel_ft.jsonl` + `panel_dec26.jsonl` | 32,368 graded Kalshi legs, Dec 3–26 2026, own-side bid and ask, production `cal_p` | Sections 4, 5, 6 |
| `CLA-044_scripts/analysis_2027.jsonl` | 2,233 lined NCAAB games 2026-27, DraftKings closing two-way moneyline | Sections 4.3, 8.2 |
| `data/raw/nfl_games.csv` | NFL 1999–2026, closing moneylines and scores | Sections 4.3, 8.2 |
| `CLA-062_scripts/gx.jsonl` | 309 NCAAF games 2026 | Section 4.3 |
| `CLA-113_scripts/games_*.jsonl` | Closing totals and finals: MLB 10,453, NFL 3,256, NCAAB 2,233, NBA 344, NCAAF 309, NHL 139 | Sections 7, 8 |
| `CLA-084_scripts/g_hist.jsonl` + `g_2026.jsonl` | 4,535 NHL finals, 2023-24 to Dec 22 2026 | Section 7.2 |

### Conventions

- **Gap** = realized hit rate minus mean claimed probability, in percentage points. Negative means overconfident.
- **SE** is clustered by slate date (legs on one date share games).
- **Tight** = bid-ask width of 5c or less. Wider quotes are reported apart (the wide-quote trap of CLA-125).
- Every fitted quantity (spread share, selector, Kalman state, NB2 dispersion, mean bias, empirical tables) uses only dates or seasons strictly before the leg it prices. Fixed formulas (the four devig methods, the live normal tail) have no parameters to fit, so scoring them on history is already out of sample.
- Only the six core sports appear anywhere.

---

## 3. Coverage audit

### 3.1 Study status (`research/freebuff_runs/queue/queue.json`, verdict lines from `MASTER_FINDINGS.md`)

| Row | Cited IDs | Finished | Not finished | Verdicts of the finished |
|---|---|---|---|---|
| 1 Devig | XRES-001, XRES-006, FBQ-061 | 2 | XRES-001 `launched` | NO EDGE ×2. XRES-006: Shin "about −0.0006" Brier vs the ask, "margin removal, not model skill" |
| 2 Consensus | FBQ-260, FBQ-279 | 2 | — | NO EDGE; FBQ-279's automated DEPLOYABLE FIX tag was downgraded to "NO EDGE (artifact)" |
| 3 Steam / stale | FBQ-155, 234, 306, 344 | 4 | — | NO EDGE ×4 |
| 4 Tail distributions | FBQ-054, 070, 079, GH-015, GH-016, FBQ-408 | 3 | GH-015, GH-016, FBQ-408 `launched` | NO EDGE ×3, all on player props |
| 5 Copulas | FBQ-069, 084, 119, 158, 353 | 5 | — | NO EDGE ×5 |
| 6 Simulators | FBQ-367, FBQ-421 | 1 | FBQ-421 `launched` | NO EDGE |
| 7 Kalman / state space | FBQ-305, FBQ-368 | 0 | FBQ-305 `launched`, FBQ-368 `held` | none |
| 8 Matchup / minutes / usage | FBQ-166, 177, 172, 393 | 4 | — | NO EDGE ×4 |
| 9 NHL goalie / xG | FBQ-178, FBQ-207 | 2 | — | NO EDGE ×2 |
| 10 Maker vs taker | FBQ-034, 186, 217, 252, 253, GH-014, ESS-001, FBQ-400, XRES-029, SLQ-026 | 9 | ESS-001 `launched` | NO EDGE ×8, SLQ-026 CONDITIONAL (taker stays execution of record) |
| 11 Longshot NO | FBQ-354, XRES-026 | 2 | — | XRES-026 NO EDGE; FBQ-354 EDGE carried by its baseline stream, veto variants passing gates = 0 |
| 12 Risk engine | SLQ-022, SLQ-024, FBQ-391 | 3 | — | NO EDGE, EDGE (caveated, staking ledger), DEPLOYABLE FIX (staking hysteresis) |
| | **45** | **37** | **8** | **33 NO EDGE, 4 other** |

Two readings follow.

- **Row 7 is not covered.** Both cited studies are unfinished. Section 6 supplies the missing test for 90%+ legs.
- **Row 4 is covered for player props only.** By title and summary, the three finished studies fit NB2 to player counts and the three unfinished ones are prop ladders. I found no cited study that scores a count distribution on game totals, which is where the booster legs are. Section 7 does.

### 3.2 What live code does (read 01:50 PT, Dec 27; these files are edited by other agents)

| Function | File and line | Method |
|---|---|---|
| Two-way devig for moneyline, spread, total and prop anchors | `research/live_snipe/prewarm_pool.py:622–624` (`_devig_two_way`) | Proportional: `ia / (ia + ib)` |
| One-sided alt ladders | `prewarm_pool.py:750–761` | Implied divided by `1 + hold/2` |
| Pre-bet audit sharp number | `research/preflight/prebet_audit.py:524–534` | Proportional |
| Audit disagreement block | `prebet_audit.py:66, 1142` | Block when `abs(cal_p − sharp)` exceeds 7 pp |
| Alt total from the main total | `prewarm_pool.py:893–897` (`normal_tail_under`) | Normal, SD from `TOTAL_SD` (`:863`): NBA 18, NCAAB 16, NFL 13.5, NCAAF 16, NHL 2.2, MLB 4.3 |
| Alt spread from the moneyline | `prewarm_pool.py:900–904` (`normal_margin_cover`) | Normal, SD from `MARGIN_SD` (`:864`): NBA 12, NCAAB 11, NFL 13.5, NCAAF 15.5, NHL 2.3, MLB 3.0 |
| Blend | `prewarm_pool.py:1026–1046` | `best_p = 0.5·model_p + 0.5·sharp_p`; `rank_p = 0.5·best_p + 0.5·ask` |

So the sharp anchor that feeds ranking and the audit is a proportional devig, and every tail-total or alt-spread anchor is a normal curve with one SD per sport. Neither Shin, power, additive, NB2 nor ZIP is in that path.

---

## 4. Row 1 — devig methods at 90%+

### 4.1 Definitions

For a two-outcome quote with implied prices `q1` (the leg) and `q2` (the other side), booksum `S = q1 + q2`, overround `v = S − 1`:

| Method | Leg probability |
|---|---|
| Raw | `q1` |
| Proportional | `q1 / S` |
| Additive | `q1 − v/2` |
| Power | `q1^k`, with `k` solving `q1^k + q2^k = 1` (bisection) |
| Shin | `(sqrt(z² + 4(1−z)·q1²/S) − z) / (2(1−z))`, `z` from the two-outcome closed form |

On Kalshi, `q1` is the own-side ask and `q2 = 1 − own-side bid`, so the additive method is the mid `(ask + bid)/2`.

**Shin equals additive for two outcomes.** The largest absolute difference between the Shin value and the mid over all 22,573 rows of `dv_rows.jsonl` is at floating-point level (section 11, check C1). The audit table lists Shin, power and additive as three ideas; on any two-sided quote they are two.

### 4.2 Real Kalshi legs, own ask 0.90 or higher, width 5c or less (Dec 3–26, 22 dates)

Gap in pp (date-clustered SE).

| Leg class | n | Hit | Raw ask | Power | Mid = additive = Shin | Proportional |
|---|---|---|---|---|---|---|
| All | 11,428 | 93.39% | −0.83 (0.21) | −0.35 (0.21) | **+0.28 (0.20)** | +1.21 (0.19) |
| NBA props NO (NO ceilings) | 3,264 | 93.23% | −0.53 (0.46) | −0.09 (0.46) | +0.42 (0.45) | +1.22 (0.45) |
| NBA props YES (floor twins, standard series) | 1,201 | 91.42% | −1.06 (0.56) | −0.62 (0.55) | −0.19 (0.54) | +0.51 (0.53) |
| NHL points NO | 699 | 92.42% | −0.15 (1.01) | +0.32 (1.01) | +0.80 (1.02) | +1.56 (1.04) |
| NCAAB total NO | 1,426 | 92.43% | −1.24 (0.99) | −0.58 (0.99) | +0.20 (1.01) | +1.37 (1.04) |
| NCAAB total YES | 1,420 | 92.18% | −1.50 (1.08) | −0.87 (1.08) | −0.12 (1.08) | +1.02 (1.08) |
| NCAAB spread NO | 2,873 | 95.13% | −1.01 (0.43) | −0.58 (0.42) | +0.17 (0.40) | +1.20 (0.39) |
| NCAAB spread YES | 385 | 96.88% | +1.16 (1.55) | +1.55 (1.56) | +2.15 (1.58) | +3.01 (1.61) |
| NCAAB game YES | 160 | 95.63% | −0.52 (1.33) | −0.31 (1.33) | +0.00 (1.33) | +0.47 (1.33) |

Brier on all 11,428 legs: ask 0.06104, power 0.06097, mid 0.06097, proportional 0.06115. Paired against the mid: ask +0.00007 (SE 0.00005), power 0.00000 (0.00003), proportional +0.00018 (0.00004).

- The mid and the power method are tied and both inside 2 SE of zero. The truth sits between them.
- The proportional method under-states 90%+ legs by 1.2 pp and is the only method significantly worse than the mid (z = 4.5).
- The raw ask over-states by 0.83 pp, matching CLA-103.

By width (all widths, 12,579 legs):

| Width | n | Hit | Ask | Power | Mid | Proportional |
|---|---|---|---|---|---|---|
| 1c | 3,602 | 92.89% | −0.56 (0.33) | −0.32 | −0.06 (0.33) | +0.36 |
| 2c | 3,927 | 93.86% | −0.42 (0.35) | +0.04 | +0.58 (0.35) | +1.43 |
| 3–5c | 3,899 | 93.38% | −1.51 (0.35) | −0.78 | +0.28 (0.35) | +1.76 |
| 6–7c | 510 | 91.76% | −3.92 (0.96) | −2.80 | −0.74 (0.96) | +1.81 |
| 8c+ | 641 | 83.93% | −12.81 (3.40) | −8.46 (2.61) | +2.69 (1.70) | +6.91 (1.84) |

The methods only separate when the quote is wide, and at 8c+ none of them is usable (the mid is closest). No devig method rescues a wide quote. The 5c width cap stays the control.

### 4.3 Sportsbook closing moneylines, favourite side

Gap in pp (date-clustered SE).

| Sample | Band (raw implied) | n | Hit | Raw | Power | Additive = Shin | Proportional |
|---|---|---|---|---|---|---|---|
| NCAAB 2026-27, DraftKings | 0.85–0.90 | 145 | 86.21% | −1.29 (3.40) | −0.07 | +0.75 | +2.14 (3.39) |
| | 0.90–0.95 | 199 | 90.95% | −1.64 (1.76) | −0.69 | +0.27 | +1.77 (1.77) |
| | 0.95+ | 447 | 98.88% | +0.67 (0.44) | +1.07 (0.44) | +2.08 (0.44) | **+3.35 (0.43)** |
| | **0.90+** | **646** | **96.44%** | −0.04 (0.56) | **+0.53 (0.56)** | +1.52 (0.56) | **+2.86 (0.56)** |
| NFL 2006–2026 | 0.85–0.90 | 246 | 87.80% | +0.43 (2.08) | +1.28 | +1.84 | +2.82 (2.08) |
| | 0.90+ | 156 | 92.31% | +0.18 (2.10) | +0.99 | +1.75 | +2.97 (2.10) |
| NCAAF 2026 | 0.90+ | 37 | 83.78% | −9.88 (5.23) | −8.95 | −7.90 | −6.32 (5.22) |

NCAAB 0.90+ Brier: raw 0.03299, power 0.03298, additive 0.03320, proportional 0.03380. Paired against additive: power −0.00021 (SE 0.00011), proportional +0.00060 (SE 0.00017).

- On sportsbook favourites the overround sits almost entirely on the underdog. The raw favourite price is close to unbiased at 90%+, the power method takes a little off, the additive method takes half, and the proportional method takes nearly all of it from the favourite.
- The proportional method under-states NCAAB favourites at 95%+ by 3.35 pp (z = 7.8). NFL shows the same ordering on 156 games, not significant alone.
- NCAAF has 37 games over 11 dates in which favourites ran 10 pp under every method. That is too small to rank methods.

### 4.4 Walk-forward: can a fitted method beat the fixed ones?

Two chronological challengers, each using earlier dates only:

- **Fitted share** `p = q1 − λ·v`, with `λ = Σ v(q1 − y) / Σ v²` over earlier dates (`λ = 0` is raw, `0.5` is additive).
- **Selector**: each date, use whichever of raw / power / additive / proportional has the lowest cumulative Brier so far.

Kalshi (tight, ask 0.90+; first 5 dates train only):

| Group | Test n | Dates | Brier mid | Brier fitted | Brier selector | Fitted − mid (SE) | Selector − mid (SE) | Final λ (range) |
|---|---|---|---|---|---|---|---|---|
| NBA NO | 2,748 | 13 | 0.06265 | 0.06271 | 0.06274 | +0.00006 (0.00005) | +0.00009 (0.00006) | 0.39 (0.01–0.58) |
| NBA YES | 1,037 | 13 | 0.07962 | 0.07978 | 0.07968 | +0.00016 (0.00009) | +0.00006 (0.00008) | 0.46 (0.22–1.24) |
| NCAAB NO | 3,110 | 14 | 0.05201 | 0.05207 | 0.05209 | +0.00006 (0.00008) | +0.00008 (0.00010) | 0.43 (0.07–0.48) |
| NCAAB YES | 1,454 | 15 | 0.05746 | 0.05752 | 0.05741 | +0.00006 (0.00012) | −0.00004 (0.00009) | 0.30 (0.14–0.67) |
| NHL NO | 457 | 10 | 0.05968 | 0.06010 | 0.05982 | +0.00042 (0.00045) | +0.00013 (0.00015) | 0.50 (0.41–1.63) |

Neither challenger beats the mid in any group; the fitted share loses in all five. Final λ values of 0.30 to 0.50 say the fixed mid (0.5) is already about right for Kalshi.

Sportsbook (favourites 0.90+; first quarter of dates train only):

| Sample | Test n | Dates | Power | Additive | Proportional | Fitted | Selector | Final λ | Selector's choice |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB (from Nov 15) | 391 | 39 | +0.47 (0.82) | +1.42 (0.82) | +2.74 (0.81) | +0.70 (0.82) | +0.48 (0.82) | 0.15 | power on 38 of 39 dates |
| NFL (from Dec 2010) | 122 | 99 | +0.60 (2.48) | +1.42 (2.48) | +2.73 (2.48) | −1.31 (2.50) | −0.27 (2.48) | −0.20 | raw on 99 of 99 dates |

NCAAB Brier: power 0.03723, selector 0.03725, fitted 0.03736, additive 0.03742, proportional 0.03795. On sportsbook prices the selector never chose the proportional method, and the fitted share of the overround removed from the favourite is 15% (NCAAB) or below zero (NFL), against roughly 94% for the proportional method at these prices.

### 4.5 Reading for row 1

- **Kalshi quote:** keep the mid. It is the additive and Shin devig, and nothing tested beats it. This part of the row is correctly "not a gap".
- **Sportsbook anchor:** the live method is the one the evidence ranks last. Replace it, in shadow first, with the power method for any side priced 0.85 or higher (S1, section 10). This is a calibration fix for the anchor and the audit, not a claim of edge over the Kalshi mid.
- Section 8.2 shows the same devig error flowing into an alt-spread booster probability: switching proportional to power halves the NCAAB favourite-ceiling miss.

---

## 5. Row 11 — favourite-longshot bias and longshot NO

The external claim (Becker; CEPR): Kalshi YES longshots are overpriced, so NO at the tail beats YES. A NO leg asked at 90c+ is the other side of a YES longshot at 10c or less. Test: hit rate minus mid for NO and YES legs in the same own-price band (tight quotes).

| Sport | Band | NO n | NO gap vs mid | YES n | YES gap vs mid |
|---|---|---|---|---|---|
| NBA props | 90–94c | 2,008 | +1.16 (0.50) | 982 | −0.31 (0.67) |
| | 95–98c | 1,158 | −0.95 (0.71) | 208 | +0.72 (1.34) |
| | 99c | 98 | +1.49 (0.92) | 11 | −6.68 (7.92) |
| NCAAB lines | 90–94c | 1,713 | +0.36 (0.69) | 1,127 | −0.09 (1.28) |
| | 95–98c | 1,787 | +0.06 (0.55) | 665 | +0.58 (0.86) |
| | 99c | 799 | +0.05 (0.78) | 173 | +2.17 (0.12) |
| NHL points | 90–94c | 576 | +0.84 (1.07) | — | — |
| | 95–98c | 120 | +0.54 (2.15) | — | — |

- NBA pooled: NO +0.42 (0.45), YES −0.19 (0.54). Difference +0.61 pp, SE about 0.71.
- NBA NO at 90–94c (+1.16, z = 2.3) reverses at 95–98c (−0.95). One real cell of 14 beyond 2 SE is what chance gives.
- NCAAB YES at 99c hit 173 of 173, so its clustered SE (0.12) is degenerate; the binomial SE at a 97.8% mid is about 1.1 pp, which puts the cell at z = 1.9. It is the YES side, not the NO side.
- The walk-forward fitted share of section 4.4, which is a per-side offset from the ask, lost to the mid for both sides in every sport.

**Verdict: reject** a NO-side tilt at 90c+. The mid already prices both sides. This agrees with XRES-026 (NO EDGE, effect opposite to the hypothesis on proxies) and with CLA-174 (per-series, per-side offsets lose to the mid in 7 of 8 series). The row is correctly "not a gap".

The bias is real on **sportsbook** prices (section 4.3: the overround sits on the underdog). That is the reason the proportional method fails there. It is not a Kalshi leg-selection signal.

---

## 6. Row 7 — Kalman / EWMA recalibration

FBQ-305 (online Kalman and EWMA intercept drift recalibration) is `launched` with no result, and FBQ-368 is `held`. The test below is what the row would deliver for 90%+ legs.

**Filter.** State `x_t` is a logit offset per sport, random walk with daily variance `Q`. Each slate date, legs are priced as `sigmoid(logit(cal_p) + x)` with the state from earlier dates. After grading, the day's score `g = Σ(y − p)` and information `h = Σ p(1 − p)` give an observation `g/h` with variance `3/h` (3 is an over-dispersion allowance for same-game legs), and a standard Kalman update follows. `Q = 0` is an expanding fit; larger `Q` is a faster EWMA. Start `x = 0`, `P = 1`; first three dates train only. Legs: production `cal_p` 0.90+, width 5c or less.

| Sport | n | Dates | Hit | Raw `cal_p` gap | Kalman (Q=0) gap | Mid gap | Brier raw | Brier Kalman | Brier mid | Kalman − raw (SE) | Kalman − mid (SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 3,612 | 15 | 93.24% | −0.23 (0.45) | +0.09 (0.49) | +0.26 (0.44) | 0.06276 | 0.06281 | 0.06280 | +0.00005 (0.00004) | +0.00002 (0.00008) |
| NCAAB | 4,327 | 17 | 92.00% | −2.86 (0.37) | −0.09 (0.39) | −0.14 (0.34) | 0.07362 | 0.07312 | 0.06767 | −0.00050 (0.00022) | **+0.00545 (0.00103)** |
| NHL | 535 | 12 | 92.71% | +0.06 (1.36) | +2.33 (1.24) | +1.25 (1.31) | 0.06753 | 0.06803 | 0.06754 | +0.00050 (0.00045) | +0.00049 (0.00021) |

NCAAB Brier by `Q`: 0 → 0.07312, 0.002 → 0.07314, 0.01 → 0.07321, 0.05 → 0.07337, 0.25 → 0.07392. Faster adaptation is worse at every step. The NCAAB state stays between −0.42 and −0.51 logit for the whole test: a constant offset, not a drift.

- For NCAAB the filter removes the level error (−2.86 to −0.09 pp) and recovers 0.00050 of the 0.00595 Brier gap to the mid: **8%**. The model's error is in which legs it ranks high, which an intercept cannot fix. CLA-103 and CLA-181 found the same with Platt, isotonic and logit shifts (11–15%).
- For NBA and NHL there is no level error to fix, and the filter adds noise.

**Verdict: reject** as a probability source for 90%+ legs. Keep `min(cal_p, mid)` (CLA-181) as the working rule. A Kalman state is a reasonable drift alarm (`abs(x) > 0.3` logit for five dates), nothing more. The row should not be listed as "already done" while its studies are unfinished, but finishing them will not move leg accuracy.

---

## 7. Row 4 — count distributions for tail-total boosters

### 7.1 MLB totals, walk-forward by season (2022–2025)

Data: 10,453 games with a six-book effective closing total `tc` and final total (`CLA-113_scripts/games_mlb.jsonl`, 2021–2025). For each test season, parameters come from all earlier seasons:

- mean bias `b = mean(final − tc)`: +0.44, +0.40, +0.43, +0.44 runs;
- NB2 dispersion by moments, `α = Σ((final − μ)² − μ) / Σ μ²` with `μ = tc + b`: 0.130, 0.131, 0.129, 0.127;
- pooled empirical residuals `final − tc`.

Legs per game: NO Over `floor(tc) + j + 0.5` for `j = 2…7` (ceilings) and YES Over `floor(tc) − j − 0.5` for `j = 2…5` (floors). 86,649 legs in all. Each model is scored on the legs it rates 0.90 or higher.

| Tail | Model | Legs at 0.90+ | Dates | Hit | Claimed | Gap (SE) |
|---|---|---|---|---|---|---|
| NO ceilings | Poisson, mean `tc + b` | 27,960 | 685 | 88.65% | 95.43% | **−6.79 (0.32)** |
| | **NB2, walk-forward** | 11,294 | 685 | 92.01% | 92.07% | **−0.06 (0.31)** |
| | Pooled empirical residual | 6,607 | 683 | 92.51% | 91.19% | +1.32 (0.33) |
| | Live normal, SD 4.3 (section 8.1) | 31,359 | 834 | 91.75% | 94.31% | **−2.55 (0.24)** |
| YES floors | Poisson, mean `tc + b` | 27,652 | 685 | 90.08% | 96.67% | **−6.59 (0.28)** |
| | **NB2, walk-forward** | 15,575 | 685 | 94.28% | 94.57% | **−0.29 (0.24)** |
| | Pooled empirical residual | 19,013 | 685 | 92.85% | 95.07% | −2.21 (0.26) |
| | Live normal, SD 4.3 (section 8.1) | 31,359 | 834 | 97.48% | 94.32% | **+3.16 (0.11)** |

On a common leg set (empirical probability 0.85+), paired Brier:

| Tail | n | Poisson | NB2 | Empirical | Poisson − empirical (SE) | NB2 − empirical (SE) |
|---|---|---|---|---|---|---|
| NO ceilings | 18,325 | 0.08877 | **0.08471** | 0.08512 | +0.00366 (0.00049) | −0.00041 (0.00014) |
| YES floors | 25,778 | 0.08656 | **0.08177** | 0.08294 | +0.00361 (0.00024) | −0.00118 (0.00021) |

NB2 by test season and by probability band:

| Slice | Ceilings n | Ceilings gap | Floors n | Floors gap |
|---|---|---|---|---|
| 2022 | 3,226 | +0.45 (0.59) | 4,353 | +0.36 (0.41) |
| 2023 | 2,733 | −0.35 (0.62) | 3,890 | −1.17 (0.48) |
| 2024 | 3,156 | −0.34 (0.62) | 4,318 | +0.73 (0.42) |
| 2025 | 2,179 | −0.05 (0.63) | 3,014 | −1.55 (0.60) |
| 0.90–0.95 | 11,183 | −0.03 (0.31) | 8,195 | −0.37 (0.30) |
| 0.95–0.98 | 111 | −3.38 (2.54) | 6,043 | −0.07 (0.24) |
| 0.98+ | 0 | — | 1,337 | −0.78 (0.42) |

- A Poisson curve is 6.6 to 6.8 pp overconfident on both tails. MLB totals have variance well above the mean.
- The live normal curve is symmetric and run totals are right-skewed, so it is 2.5 pp overconfident on NO-Over ceilings and 3.2 pp under-confident on floors. The first error costs hit rate: a ceiling leg claimed at 94.3% hits 91.8%.
- NB2 with a walk-forward mean bias and dispersion is inside 0.3 pp on both tails and beats the pooled empirical curve on Brier (z = 2.9 and 5.6).
- NB2 floors swing by season between +0.7 and −1.6 pp. Treat a 0.95 NB2 floor as 0.935 to 0.957 until 2027 data are in.
- NB2 almost never rates a ceiling above 0.95 within seven runs of the line (111 legs). An MLB NO-Over ceiling at 95%+ needs a rung eight or more runs above the total.

### 7.2 NHL totals, league level, three forward seasons

No per-game market total is readable for the historical seasons, so this is a league-level test: each season is priced from all earlier seasons (2023-24 onward).

| Rung | 2024-25 (1,312 games) | 2025-26 (1,311) | 2026-27 to Dec 22 (600) | Poisson at prior mean | Prior-season empirical | Normal (6.19, SD 2.2) |
|---|---|---|---|---|---|---|
| NO Over 7.5 | 75.46% | 74.90% | 73.33% | 71.2–72.3% | 75.1–75.3% | 72.42% |
| NO Over 8.5 | 83.31% | 82.07% | 81.67% | 82.3–83.1% | 82.0–82.7% | 85.31% |
| NO Over 9.5 | 92.61% | 92.91% | 92.33% | 90.0–90.5% | 92.4–92.6% | 93.38% |
| NO Over 10.5 | 96.04% | 95.04% | 94.17% | 94.7–95.1% | 94.9–95.5% | 97.49% |
| YES Over 2.5 | 97.26% | 96.95% | 97.00% | 94.5–94.7% | 97.0–97.1% | 95.33% |
| YES Over 3.5 | 85.67% | 87.26% | 88.67% | 86.2–86.8% | 86.4–87.1% | 88.93% |

- NHL totals are **under-dispersed**: variance 5.34 to 5.37 against a mean of 6.15 to 6.23. NB2 needs variance above the mean, so the moment estimate of `α` is negative and the family does not apply. "NB2 / ZIP" is the wrong tool for this sport.
- A Poisson curve under-states NO Over 9.5 by 2.1 to 2.6 pp in all three seasons and YES Over 2.5 by 2.4 to 2.5 pp.
- The prior-season empirical rate is within 0.5 pp at Over 9.5 and within 0.3 pp at Over 2.5 in all three seasons. It carries the parity effect a smooth curve misses: a game tied after regulation gains exactly one goal, so odd totals are over-represented (a total of 9 is more common than 8 in 2024-25: 9.3% against 7.9%).
- The NO Over 9.5 rates reproduce CLA-174's (92.6, 92.9, 92.3).

With a market total (139 games of 2026-27, section 8.1) the live normal curve is 4.3 pp overconfident on NO-Over ceilings (SE 1.5).

### 7.3 Reading for row 4

The row is "covered" by player-prop studies that found no edge. For game-total boosters the count shape matters and live code does not use it:

- **MLB:** NB2, market-anchored, parameters from earlier seasons. Promote to shadow (S2a). No MLB legs exist until late March 2027, which is the time to wire and self-test it.
- **NHL:** empirical ladder by rung, conditioned on the market total once enough games with a market total are stored; until then the league table with the market total as a shift. Promote to shadow (S2b). NHL is in season now.

---

## 8. The live tail formulas, scored as written

Both formulas have fixed constants, so every game below is out of sample for them.

### 8.1 `normal_tail_under` with `TOTAL_SD`

Legs per game at `z` = 1.2816, 1.6449, 2.0537 (nominal 0.90, 0.95, 0.98): NO Over `floor(tc + z·SD) + 0.5` and YES Over `ceil(tc − z·SD) − 0.5`, probability from the live formula with the mean at the closing total. Three rungs pooled:

| Sport | SD | Games | Dates | Ceilings hit | Claimed | Gap (SE) | Floors hit | Claimed | Gap (SE) |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 18 | 344 | 49 | 95.16% | 94.39% | +0.77 (0.87) | 95.35% | 94.39% | +0.96 (0.98) |
| NCAAB | 16 | 2,233 | 53 | 93.83% | 94.46% | −0.62 (0.41) | 94.46% | 94.46% | +0.01 (0.40) |
| NCAAF | 16 | 309 | 36 | 95.04% | 94.46% | +0.58 (1.20) | 96.98% | 94.46% | +2.52 (0.67) |
| NFL | 13.5 | 3,256 | 705 | 93.65% | 94.31% | −0.65 (0.31) | 96.08% | 94.31% | +1.77 (0.26) |
| NHL | 2.2 | 139 | 19 | 90.17% | 94.49% | **−4.32 (1.51)** | 93.29% | 94.54% | −1.25 (1.61) |
| MLB | 4.3 | 10,453 | 834 | 91.75% | 94.31% | **−2.55 (0.24)** | 97.48% | 94.32% | **+3.16 (0.11)** |

By rung where it matters:

| Sport | Tail | Nominal 0.90 | Nominal 0.95 | Nominal 0.98 |
|---|---|---|---|---|
| MLB | Ceilings | −2.61 (0.32) | −2.71 (0.27) | −2.33 (0.21) |
| MLB | Floors | +3.82 (0.24) | +3.73 (0.11) | +1.93 (0.03) |
| NHL | Ceilings | −3.36 (2.23) | −4.52 (1.70) | −5.08 (1.22) |
| NFL | Ceilings | −0.25 (0.48) | −0.82 (0.36) | −0.90 (0.27) |
| NFL | Floors | +2.64 (0.44) | +1.76 (0.30) | +0.91 (0.18) |
| NCAAB | Ceilings | −0.34 (0.65) | −0.75 (0.50) | −0.77 (0.29) |

- **NBA and NCAAB:** the normal curve is adequate (all pooled gaps inside 1.5 SE; the NCAAB far ceiling is −0.8 pp).
- **NFL and NCAAF:** right skew again. Floors are safer than claimed by 1.8 to 2.5 pp; far NFL ceilings are 0.9 pp overconfident (z = 3.3).
- **MLB and NHL:** the normal curve is the wrong shape. This is the booster class where a "94%" leg is a 90 to 92% leg.

The MLB mean here is CLA-113's effective closing total (line plus a linear price adjustment at 0.095 per run). The live formula takes a main line and a devigged under probability; the two agree up to that conversion.

### 8.2 `normal_margin_cover` with `MARGIN_SD`, and the devig that feeds it

Legs per game on the favourite's margin, same three `z` values: NO on "favourite wins by more than `L_hi`" (a ceiling on the favourite's margin) and YES on "favourite wins by more than `L_lo`" (an alt-plus floor). `p_win` is the proportional devig of the closing moneyline, as live code computes it.

| Sport | SD | Games | Dates | NO ceiling gap (SE) | YES alt-plus gap (SE) |
|---|---|---|---|---|---|
| NCAAB | 11 | 2,024 | 53 | **−3.14 (0.53)** | +0.46 (0.53) |
| NFL | 13.5 | 5,525 | 1,139 | +0.46 (0.24) | −0.02 (0.26) |
| NCAAF | 15.5 | 305 | 36 | −0.58 (0.97) | −0.69 (1.42) |

NCAAB NO ceilings, by devig feeding the same formula (6,072 legs):

| Devig for `p_win` | All games | Favourite 80%+ | Favourite under 80% |
|---|---|---|---|
| Proportional (live) | −3.14 (0.53) | **−6.46 (1.02)** | −1.06 (0.46) |
| Additive = Shin | −2.36 (0.47) | −4.49 (0.94) | −0.92 (0.46) |
| Power | **−1.50 (0.44)** | **−2.56 (0.79)** | −0.73 (0.47) |

- NFL is calibrated on both tails across 5,525 games.
- NCAAB favourites win by more than the formula allows: a NO leg on "favourite by more than `L`" claimed at 94.3% hits 91.2%, and for favourites of 80%+ it hits 87.9% against 94.4%.
- Half of that error is the devig. The proportional method under-states the favourite's win probability, so the implied mean margin is too low. Feeding the power devig into the unchanged formula cuts the miss from −3.14 to −1.50 pp, and from −6.46 to −2.56 pp for heavy favourites. The rest is the single SD of 11.
- The Kalshi mid on real NCAAB spread NO legs is calibrated (+0.17 pp, section 4.2). The error is in our anchor, not in the market. The audit currently bans NCAAB on Kalshi tickets, so the exposed path is any Dabble or future leg ranked on this anchor.

---

## 9. Rows not re-run here

| Row | Why not re-run | Earlier CLA walk-forward evidence | Status for leg accuracy |
|---|---|---|---|
| 2 Consensus / freshness weighting | Multi-book quote history is in zstd parquet; unreadable here | Lead-time check below; CLA-182: source and status flags null against the mid | No lever found |
| 3 Steam / stale quotes | Covered in depth yesterday | CLA-113: a 2 pp+ move against a tail leg lowers its hit rate by about the move, and re-pricing at the close restores calibration | Already handled by re-pricing at the last quote |
| 5 Copulas / game script | Covered | CLA-104: a same-game overlay does not beat the product of asks (102,784 pairs); CLA-087: cross-game dependence zero; CLA-178: one-leg-per-game replay calibrated at asks (159 wins against 158.6 expected) | No lever beyond one leg per game |
| 6 Possession / Monte Carlo simulators | Simulator outputs are not on disk in readable form | FBQ-367 NO EDGE; FBQ-421 unfinished | Untested for 90%+ legs |
| 8 Matchup, minutes, usage | Covered | CLA-058 (minutes shocks predicted, legs still out-hit asks), CLA-125, CLA-139 to CLA-147 nulls | No lever |
| 9 NHL goalie, xG | Covered | CLA-110 (backup effect fading), CLA-120 (xG twins fail on tail totals) | No lever |
| 10 Maker vs taker, fees | Execution, not leg accuracy | CLA-176, CLA-181 for combo pricing | Outside this brief's metric |
| 12 Risk engine | Staking, not leg accuracy | CLA-173 and CLA-179 gate emulations | Outside this brief's metric |

Quote lead time (tight legs asked 0.90+, Dec 3–25, last pregame quote):

| Minutes before start | n | Hit | Mid gap (SE) | Ask gap (SE) |
|---|---|---|---|---|
| 30 or less | 1,786 | 92.33% | −0.53 (0.57) | −1.69 (0.58) |
| 30–120 | 6,694 | 93.16% | +0.21 (0.27) | −0.93 (0.28) |
| 120–360 | 1,845 | 94.31% | +0.70 (0.47) | −0.31 (0.47) |
| Over 360 | 696 | 95.40% | +0.85 (0.82) | −0.20 (0.84) |

The mid is inside 1.5 SE in every bucket. There is a mild monotone pattern (older last quotes run slightly better than the mid) that would need many more dates to confirm; no freshness weighting is supported.

---

## 10. What changes for each leg type

| Leg type | Effect of this brief |
|---|---|
| Protected YES star floors (`*PROT` mandatory, Protected Picks on) | Probability anchor stays the mid of a quote 5c wide or tighter. No devig method improves on it. Standard-series YES twins at 90c+ ran −0.19 pp against the mid (1,201 legs). `*PROT` quotes are not in the panel, so this is a twin result, not a Protected one. |
| NO ceilings (player props) | Same: mid, width cap. No NO-side bonus (section 5). If a safer ceiling rung is at its exposure cap, switch to a different player; nothing here supports dropping to a tighter rung. |
| Right-tail breakouts | Nothing in the twelve rows adds to them. The count-shape work applies to game totals, and the cited player-prop NB2 studies were NO EDGE. |
| Tail-total boosters | MLB and NHL anchors are mis-shaped (sections 7, 8.1). Shadow S2. NBA and NCAAB anchors are fine. NFL and NCAAF floors are safer than claimed; far NFL ceilings are 0.9 pp overconfident. |
| Alt-spread boosters | NFL fine. NCAAB favourite ceilings overconfident by 3.1 pp, half of it from the devig. Shadow S1. |
| Dabble 16-leg slips (always exactly 16) | Per-leg bias compounds 16 times. Sixteen legs truly at 95% win 44.0% of slips. Sixteen MLB ceilings claimed at 94.3% look like 39.2% and realise 25.2% at the measured 91.75%. Per 100 slips at $10 each ($1,000 staked) that is 39 expected winners against 25. With NB2 the claim (92.07%, 26.7%) matches the result (92.01%, 26.4%), so the slip builder would know to pick further rungs or other games. |
| Combo multiplier efficiency | Unchanged. A better anchor does not change the RFQ price; it changes which legs are admitted. |
| Pre-bet audit | The 7 pp disagreement block compares `cal_p` with a proportional sharp number that is 1.5 to 3.4 pp low on 95%+ favourites. The block is therefore tighter than 7 pp on the side where the model is above the sharp number and looser on the other side. S1 logs both versions so the shift in block counts can be measured before anything changes. |
| Post-mortem | Add the anchor method and tail model to each leg's provenance so a missed booster can be attributed to shape error or to variance. |

---

## 11. Specification

### 11.1 Feature definitions

All probabilities are for the leg as bet (side-adjusted), using only quotes stamped before the leg's selection time.

| Feature | Definition |
|---|---|
| `width_c` | `round(100·(ask − bid))`, own side |
| `p_mid` | `(ask + bid)/2`; valid only when `bid > 0` and `width_c <= 5` |
| `q_leg`, `q_opp` | `1/decimal` for the leg side and the other side at one book |
| `sharp_p_prop` | `q_leg/(q_leg + q_opp)` (what live code computes today) |
| `sharp_p_power` | `q_leg^k`, `k` from bisection on `q_leg^k + q_opp^k = 1`, 40 steps on `[1, 6]`; equals `q_leg` when `q_leg + q_opp <= 1` |
| `sharp_p_add` | `q_leg − (q_leg + q_opp − 1)/2` (also the Shin value) |
| `fav_side` | `q_leg >= 0.85` |
| `mu_mlb` | `main_total_effective + b`, `b` = mean of `final − effective total` over all earlier seasons (+0.44 on 2021–2024) |
| `alpha_mlb` | `Σ((final − mu)² − mu) / Σ mu²` over all earlier seasons (0.127 on 2021–2024) |
| `p_tail_nb2` | NB2 CDF with `r = 1/alpha`, `P(X <= K) = Σ_{x<=K} exp(lgamma(x+r) − lgamma(r) − lgamma(x+1) + r·ln(r/(r+mu)) + x·ln(mu/(r+mu)))`; NO Over `K + 0.5` uses `P(X <= K)`, YES Over `K − 0.5` uses `1 − P(X <= K − 1)` |
| `p_tail_nhl_emp` | Share of earlier games (all prior seasons plus the current season to date) with total at or below `K`, taken from games whose market total is within 0.5 of this game's; fall back to the league table when fewer than 300 such games |
| `p_tail_live` | Value from `normal_tail_under` / `normal_margin_cover` as live code returns it |

League fallback table for NHL (3,935 games, 2023-24 to 2025-26): NO Over 7.5 75.15%, 8.5 82.47%, 9.5 92.63%, 10.5 95.32%; YES Over 2.5 97.08%, 3.5 86.68%.

### 11.2 Thresholds

| Rule | Value | Source |
|---|---|---|
| Quote usable as a probability | `bid > 0` and `width_c <= 5` | Section 4.2 width table; CLA-125 |
| Use power devig | Any two-way sportsbook price; mandatory when `q_leg >= 0.85` | Section 4.3 |
| Never rank a 90%+ leg on a proportional devig | — | Sections 4.2, 4.3, 8.2 |
| MLB tail leg admitted as 90%+ | `p_tail_nb2 >= 0.90`; for a 95% floor require `p_tail_nb2 >= 0.965` | Season swing of −1.6 pp, section 7.1 |
| NHL NO-Over ceiling admitted as 90%+ | `p_tail_nhl_emp >= 0.92` and rung at 9.5 or higher unless the market total is 5.5 or lower | Section 7.2 |
| Kalman drift alarm (monitor only) | `abs(x) > 0.3` logit on five consecutive slate dates | Section 6 |
| Exposure cap reached on a ceiling rung | Switch to a different player or game; do not step to a tighter rung | Standing rule |

### 11.3 Pseudocode

```
for each candidate leg L at selection time t:
    require sport(L) in {NBA, NFL, NHL, NCAAB, NCAAF, MLB}
    if L is a YES player prop: require the *PROT series
    quote = last Kalshi quote for L stamped before t
    p_mid = (ask + bid) / 2 if bid > 0 and 100 * (ask - bid) <= 5 else None

    for each sharp book with both sides stamped before t:
        prop[b]  = q_leg / (q_leg + q_opp)        # live today
        power[b] = power_devig(q_leg, q_opp)      # candidate S1
    sharp_p_prop, sharp_p_power = consensus(prop), consensus(power)

    if L is a game total and sport in {MLB, NHL}:
        p_tail_live = normal_tail_under(...)      # live today
        p_tail_cand = nb2_tail(...) if MLB else nhl_empirical_tail(...)   # candidate S2
    elif L is an alt spread:
        p_tail_live = normal_margin_cover(sharp_p_prop, line, sport)
        p_tail_cand = normal_margin_cover(sharp_p_power, line, sport)

    write shadow row (section 11.4)           # nothing downstream reads it
    # live selection, gate and audit continue to use today's values
```

A Python version with a self-test is in `CLA-188_scripts/cla188_devig_tail_shadow.py`. It has not been run. Its first test must reproduce the golden values in that folder's `README.md`.

### 11.4 Shadow-output schema

One JSON object per candidate leg per build, appended to `research/claude_architect/shadow/cla188_anchor_shadow_<YYYY-MM-DD>.jsonl` (path is a proposal; nothing reads it).

| Field | Type | Meaning |
|---|---|---|
| `ts_utc` | string | Build time |
| `slate_date` | string | PT slate date |
| `sport` | string | One of the six core sports |
| `ticker`, `side` | string | Kalshi leg, or Dabble leg key |
| `venue` | string | `kalshi` or `dabble` |
| `leg_class` | string | `PROT_YES_FLOOR`, `NO_CEILING`, `TAIL_TOTAL`, `ALT_SPREAD`, `OTHER` |
| `is_prot` | bool | `*PROT` series |
| `ask`, `bid`, `width_c`, `p_mid` | number or null | Own-side quote |
| `cal_p` | number or null | Production calibrated probability |
| `n_sharp_books` | int | Books with both sides |
| `sharp_p_prop`, `sharp_p_power`, `sharp_p_add` | number or null | Consensus under each devig |
| `fav_side` | bool | `q_leg >= 0.85` at the median book |
| `tail_model_live`, `tail_model_cand` | string | `normal`, `nb2`, `nhl_emp`, `normal_power` |
| `p_tail_live`, `p_tail_cand` | number or null | Tail or margin probability |
| `main_line`, `alt_line`, `mu`, `alpha` | number or null | Inputs to the tail model |
| `audit_diff_live`, `audit_diff_cand` | number or null | `cal_p − sharp` under each devig |
| `audit_block_live`, `audit_block_cand` | bool | Either difference beyond 7 pp |
| `selected_live` | bool | Leg went onto a ticket or slip |
| `result` | 0, 1 or null | Filled by the grader |
| `graded_at_utc` | string or null | |

### 11.5 Promotion criteria (fixed before any shadow data)

**S1 — power devig for the sportsbook anchor.** Promote to live when all hold:

1. At least 400 graded shadow legs with `fav_side` true, over at least 15 slate dates and at least two sports.
2. Date-clustered paired Brier, power minus proportional, below zero with the upper 95% bound below zero.
3. Power gap within ±1.0 pp; proportional gap at +1.0 pp or more.
4. No sport with 100+ legs where power is worse than proportional by more than one SE.
5. The change in audit blocks is reported: number of legs where `audit_block_live` and `audit_block_cand` differ, with their hit rate.

Reject if after 800 legs criterion 2 fails, or if power is overconfident by more than 1.0 pp at 2 SE.

**S2a — NB2 for MLB tail totals.** Promote when, on the 2027 season:

1. At least 1,500 graded legs with `p_tail_cand >= 0.90` over at least 30 dates.
2. NB2 gap within ±1.0 pp on ceilings and on floors separately.
3. Paired Brier, NB2 minus live normal, below zero at z of −2 or beyond on the legs either model rates 0.90+.

Reject if the NB2 gap on either tail is beyond ±2.0 pp at 2 SE after 1,500 legs.

**S2b — empirical NHL tail.** Promote when:

1. At least 300 graded games with a stored market total (about 900 rung legs).
2. Empirical gap within ±1.5 pp at each of NO Over 8.5, 9.5 and 10.5.
3. Live normal gap on ceilings still at −2.0 pp or worse (confirming the 139-game result).

Reject if the live normal curve comes inside ±1.0 pp on 300 games; the 139-game result was then noise.

**No promotion path** for the Kalman recalibrator, the fitted spread share, the method selector or a NO-side tilt. They were tested and lost.

### 11.6 What must not change while the shadow runs

- Protected Picks stay enabled on every Kalshi parlay; `*PROT` stays mandatory on every YES player prop.
- Dabble slips stay at exactly 16 legs.
- The 5c width cap and one leg per game stay.
- No stake changes. Shadow rows carry no stake; any later live change would be reported in dollars per ticket.

---

## 12. Limits

- **Panel span.** 22 slate dates in December 2026. Date-clustered SEs are honest about that, but December is one regime (CLA-126 documented a weak late-December stretch).
- **No `*PROT`, NFL, NCAAF or MLB Kalshi legs** with a bid on disk. Section 4.2's YES floor row is the standard-series twin.
- **Sportsbook samples.** NCAAB is one season of DraftKings closes; NFL has 156 favourites at 90%+ in 20 seasons; NCAAF has 37. The devig ordering is identical in NCAAB and NFL, significant in NCAAB only.
- **MLB effective total.** Built in CLA-113 from the closing line and over price with a linear slope; about 3% of the SBR cache closes are in-game prices (CLA-046). A handful of in-game rows would bias all models alike, not their ranking.
- **NHL.** League-level test has no market total; the market-total test has 139 games.
- **The live formulas were scored at nominal rungs** I constructed, not on legs the booster builder chose. The builder's own legs are a subset and may be better or worse.
- **Multi-book consensus, steam and simulators** were not re-run (unreadable inputs).
- **Prototype not executed.** `cla188_devig_tail_shadow.py` was written but Python is refused in this runner.
- Line numbers refer to the files as read at 01:50 PT on Dec 27 and re-checked at 02:00 PT (`prewarm_pool.py` 1,290 lines, `prebet_audit.py` 1,567 lines, cited lines unchanged).
- "No summary in `MASTER_FINDINGS.md`" for the eight unfinished studies rests on a search for their IDs that returned no heading; I did not open their individual run folders.

---

## 13. Reproduction

Everything is in `research/claude_architect/reports/CLA-188_scripts/`:

| File | Content |
|---|---|
| `README.md` | Programs P1–P13 as single-line `jq`, column guides, golden values, checks C1–C3 |
| `dv_rows.jsonl` | 22,573 Kalshi legs asked 0.80+ with bid, mid, proportional, power and Shin values |
| `ml_ncaab.jsonl`, `ml_ncaaf.jsonl`, `ml_nfl.jsonl` | Favourite-side closing moneyline rows (raw implied both sides, result) |
| `nfl_pm.jsonl` | NFL proportional home win probability and home margin |
| `mlb_tail.jsonl` | 86,649 MLB walk-forward tail legs with Poisson, NB2 and empirical probabilities |
| `cla188_devig_tail_shadow.py` | Unexecuted prototype of section 11 with a self-test |
