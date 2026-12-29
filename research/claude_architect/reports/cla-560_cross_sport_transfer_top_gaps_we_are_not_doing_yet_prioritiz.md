# CLA-560 — Cross-Sport Transfer: "Top gaps we are NOT doing yet (prioritized)"

Worker 4, Claude Architect parallel runner, 2026-12-28 02:13–02:50 PT. Research, spec and prototype only. No bets, RFQs or orders. No production edits, no daemon restarts, no commits. No SQLite database or `-wal`/`-shm` file was opened. Every result below comes from inline `jq` over jq-readable extracts in `research/claude_architect/reports/` (Python was refused in this runner). Nothing dated 2026-12-27 or later was read: the latest outcome used is 2026-12-26 (NCAAF), and the NHL extracts end 2026-12-22.

Topic source: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Top gaps we are NOT doing yet (prioritized)". That section lists 13 numbered ideas plus a simulation remainder (C). CLA-189 and CLA-191 already tested most of them, mainly on the NBA, plus MLB and NFL game totals. This brief asks a different question: **which of these ideas carry over to the other core sports, and does any of them raise the true hit probability of a parlay leg?**

---

## 1. Verdict

**0 promotions. 3 new shadow leads. 1 rule to queue for Blaine's review (a booster-qualification change, not a probability offset).**

| # | Gap (audit numbering) | What transfers across sports | Effect on leg hit probability vs the Kalshi mid / production | Status |
|---|---|---|---|---|
| 1 | Per-stat decay half-lives (DARKO) | **Two clocks transfer to all 5 sports tested.** Volume (minutes, TOI, targets, batters faced) wants a **3-game** half-life (NBA, NHL, NCAAB) or a **5-game** one (NFL, MLB). Rates want **10–40+ games**. Giving each stat its own half-life adds ≤0.2% RMSE over one global half-life in every sport. | NHL: production pmfs beat a two-clock Poisson on every rung (z +4.1 to +6.3). MLB: blending a 5-start BF half-life into production `bf_exp` lowers K-rung Brier in **8 of 8** walk-forward cells (z −0.5 to −1.8 each; none reaches 3). NHL TOI-down NO points legs: +4.9 pp vs mid (SE 1.7), but the cut point is non-monotone. | Shadow **S560-3** (MLB BF blend) and **S560-2** (NHL TOI-down NO points) |
| 5 | Median-to-mean inversion (game totals) | Skew decides the sign. MLB (skew 0.69) and NFL (0.31) totals are right-skewed. NBA and NCAAB are near-symmetric. NCAAF is in between. **NHL: the live SD of 2.2 is too narrow** (fitted 2.78). | Pricing off a symmetric normal **over-claims** over-tail NO boosters: **NHL NO Over 9.5 claims 93.1% and hit 87.2% (n 109)**; MLB −1.6 to −2.6 pp; NFL −1.3 to −1.4 at 95%+. It **under-claims** low-rung total floors in all 5 sports (+0.6 to +4.9 pp; all 15 cells positive). An empirical line-relative quantile table is within about 1.5 pp of claim everywhere except NCAAF floors (n 125). | **Rule R560-1** for review: qualify booster legs with `min(empirical table, mid)`. Probability side only; the mid still ranks. |
| 11 | Last-N "traffic light" | **Does not transfer.** NHL points legs at 85c+ go the other way from NBA: red (side failed 2+ of last 10) +3.2 ± 1.9 vs mid, green −1.7 ± 2.1. NBA (CLA-189): green +1.05 ± 0.58, red −2.06 ± 1.39. | Null in both halves. | Closed (no veto, no boost) |
| 2 | Starting-goalie probability prior | Analogs exist in every sport: MLB opener/bulk, NFL QB, NBA star rest, NCAAB/NCAAF availability. CLA-189 measured the NHL prior (Brier 0.195–0.202 vs 0.248). CLA-553 found availability predicts **voids**, not misses. | Indirect: mainly avoids voided multiplier. | Spec only (§6.3). Not executed here. |
| 4 | Team-total anchoring | NBA null (CLA-189). NHL/NCAAB/NFL not executed: no market team totals on disk for NHL, and production NHL has no team-points reconciliation to test against. | Expected ≤0.5 pp (bound in §6.4) | Spec only |
| 6, 8 | Recency-of-move / win-chance moves | Closed by CLA-191 (MLB books, NBA/NHL Kalshi): after a 3+ point move the last mid is calibrated | — | Closed |
| 7 | Maker NO tails vs YES-biased flow | Research workers may not place orders or RFQs (GB-145 control). CLA-191: tight NBA+NHL 90–98c hit − bid +1.12 pp. | Execution, not leg accuracy | Blocked for research. Execution spec only. |
| C | Joint player distributions by game script | CLA-282 rejected the simulator. CLA-549: the dependence unit is the player or a game-line cluster. | — | Closed |
| 9–13 | Picks-site features | Process/UI. Only #10 ("fair + worst-acceptable price") feeds the pre-bet audit. | — | Folded into shadow schema §7 |

Main finding, consistent with the cross-sport sub-index: **what transfers is structure (fast volume vs slow rates, right-skewed count totals), not leg-level skill against the Kalshi mid.** The one place where structure becomes a concrete leg decision is booster qualification (R560-1). There the current live formula, `prewarm_pool.py:893–897` `normal_tail_under` (symmetric normal, one SD per sport; read 02:27 PT 2026-12-28), misstates tail probabilities by 1–5 pp in the skewed sports. In the NHL, the core NO Over 9.5 booster family, it misstates them by about 6 pp, because `TOTAL_SD["nhl"] = 2.2` is narrower than the fitted 2.78.

---

## 2. Scope, data and compliance

| Sport | Source (all jq-readable, built by earlier briefs) | Rows used | Window |
|---|---|---|---|
| NBA | CLA-189 results (not re-run) | 4,256 player-games; 13,215 Kalshi legs | 2026-27 to Dec 25 |
| NHL | `CLA-060_scripts/sg.jsonl` (skater-games: TOI `m`, SOG `s`, points `p`); `CLA-068_scripts/joined.jsonl` (production v3 SOG/points pmfs); `CLA-060_scripts/ft_legs.jsonl` (Kalshi KXNHLPTS last pre-tip quotes) | 17,316 skater-games → 14,945 with 3+ prior games; 10,846–11,413 joined to production; 2,100 of 2,461 Kalshi legs joined | Oct 16–Dec 22 (legs Dec 3–21) |
| NCAAB | `CLA-509_scripts/ncaab_pg.jsonl` (minutes, rebounds; no points field) | 61,123 player-games → 26,699 test rows | Nov 3–Dec 23 |
| NFL | `CLA-066_scripts/pg.jsonl` (WR/TE targets, receptions, yards) | 14,852 test rows | 2020–2026 regular and post |
| MLB | `CLA-517_scripts/mlb_asof.jsonl` (starter BF `apa`, K `ak`, production `bf_exp`, K rate `k_s`) | 12,015 (selection) / 15,464 (production join) / 8,556 (walk-forward test) | 2023–2026 |
| 6 sports, totals | `CLA-550_scripts/a3_games_unified.jsonl` (closing total `L`, final total `T`) | MLB 6,352; NFL 4,403; NCAAB 2,233; NBA 344; NCAAF 311. **NHL has no lines in this file.** | filtered `d < 2026-12-27` |
| NHL totals | `data/raw/nhl_v2/espn/2026-11-26..2026-12-22.json` (DraftKings close, pre-game snapshots) + `CLA-073_scripts/nhl26_actual.jsonl` | **109** joined games | Nov 27–Dec 21 |

Core-6 only. No soccer, tennis or UFC. NCAAB results here are research only; NCAAB stays excluded from live tickets. Stakes are not touched in this brief. Where a dollar figure appears, it is the existing placer default of $5 per ticket.

Leakage controls: every projection uses only games strictly before the predicted game. Half-life choices are made walk-forward by date: the first quarter of dates is training only, then an expanding window chooses the half-life used on each later date. Error is scored on that date only. The Kalshi quote is the last pre-tip row. Tail tables are fit on the first 60% of each sport's games by date and scored on the last 40%.

---

## 3. Test T1 — the two-clock half-life transfers (gap 1)

### 3.1 Method (identical to CLA-189 P1/P2 so the NBA row is comparable)

For player *i* before game *t*, take up to 60 prior appearances, most recent first (index *k* = 0, 1, …). Use weight `w_k = 0.5^(k/h)` for h ∈ {1, 2, 3, 5, 10, 20, 40, flat}.

- Volume projection: `V̂_h = Σ w_k V_k / Σ w_k`, where V is minutes (NBA/NCAAB), TOI (NHL), targets (NFL WR/TE) or batters faced (MLB SP).
- Rate projection: `R̂_h(stat) = Σ w_k X_k / Σ w_k V_k`.
- Stat projection at a half-life pair (i, j): `X̂ = R̂_{h_i} × V̂_{h_j}`.

Per date, compute the 8×8 squared-error matrix for each stat and the 8-vector for volume. Walk forward: on each test date, sum all earlier dates' matrices. Then choose (a) per stat the best (i, j), (b) one global h on the diagonal, minimising Σ_stat C[h][h]/C[flat][flat], and (c) the best volume h. Score the test date. The z statistic is the summed test-date SE difference divided by its date-clustered SD.

### 3.2 Results

| Sport | Volume | N test rows (folds) | Volume half-life chosen | Volume RMSE flat → chosen (z) | Stat | Rate h × volume h chosen (mode) | Stat RMSE flat / global / per-stat | z per-stat vs flat |
|---|---|---|---|---|---|---|---|---|
| NBA (CLA-189) | minutes | 4,256 (32) | 2–3 g | 6.44 → 6.15 (−5.9) | points | 20 × 3 | 6.034 / 6.020 / 6.007 | — |
| **NHL** | TOI | 10,849 (42) | **3 g** (41/42 folds) | 2.509 → 2.434 (**−6.8**) | SOG | flat × 3 | 1.3266 / 1.3267 / 1.3262 | −0.6 |
| | | | | | points | 40 × flat | 0.7055 / 0.7056 / 0.7057 | +0.5 |
| **NCAAB** | minutes | 26,699 (32) | **3 g** (32/32) | 6.661 → 6.535 (**−4.9**) | rebounds | 10 × 5 | 2.3391 / 2.3355 / 2.3355 | −2.4 |
| **NFL** WR/TE | targets | 14,852 (107) | **5 g** (107/107) | 2.647 → 2.493 (**−14.5**) | receptions | 5 × 5 | 2.0204 / 1.9317 / 1.9288 | −12.6 |
| | | | | | rec. yards | 10 × 5 | 29.39 / 28.62 / 28.56 | −10.8 |
| **MLB** SP | batters faced | 12,015 (523) | **5 starts** (523/523) | 4.306 → 4.209 (**−9.3**) | strikeouts | 20 × 5 | 2.3317 / 2.3109 / 2.3099 | −7.9 |
| NCAAF | — | not run: no multi-season per-player sequence extract on disk; 12-game seasons leave 3–9 prior games | — | — | — | — | — | — |

How to read it:

- **Volume is fast everywhere.** In all five sports the walk-forward chose a 3–5 game volume half-life on essentially every fold. This matches the cross-sport rule already in the sub-index: volume traits persist but move with role.
- **Rates are slow everywhere.** NHL SOG and points rates want flat or 40 games. NBA wants 20–40. NCAAB rebounds 10. NFL 5–10. MLB K rate 20 starts.
- **Per-stat granularity is worth almost nothing.** Per-stat beats one global half-life by 0.0000–0.0010 RMSE on NHL/NCAAB/MLB and by 0.15–0.2% on NFL. DARKO's per-stat half-lives reduce, for our purposes, to two clocks.
- **The NFL and MLB "flat" baseline is a straw man.** It averages up to 60 games across 3+ seasons. Use the global column as the fair comparison. The large NFL/MLB z values against flat do not mean an edge against production.

**Independent replication (sibling brief CLA-561, which finished 02:31 PT while this one ran):** it reports the same half-lives: NCAAB minutes 3 / points 10–20, NFL targets 5 / yards per target 10, MLB BF 5 / K per BF 20. Its "NHL wants flat" refers to per-game SOG/points projections. That agrees with the per-stat choice here (rate flat; the 3-game TOI clock moves SOG RMSE by only 0.0004). CLA-561 also found production NHL SOG beats every exponentially weighted blend, and that the Kalshi mid beats four tilts on 2,126 NHL points legs. Both agree with §3.3–3.4. CLA-561 adds an NCAAB team-total anchor (−0.82% RMSE at stat level, research only, NCAAB excluded live). That is the one gap-4 transfer result to cite instead of §6.4's bound.

### 3.3 T1b — NHL: does the two-clock projection beat the production pmf on real rungs?

Test: Poisson(two-clock mean: rate flat × TOI h = 3) against the production v3 pmf, on player-games Oct 21–Dec 21. A positive z means the two-clock version is worse.

| Rung | n | Hit % | Production mean p | Brier prod | Brier Poisson(prod mean) | Brier two-clock | Brier flat | z two-clock vs prod | z two-clock vs flat | 85%+/15%− region: n, Brier prod / two-clock, z |
|---|---|---|---|---|---|---|---|---|---|---|
| SOG 2+ | 11,413 | 43.4 | 41.7 | 0.21451 | 0.21439 | 0.22162 | 0.22187 | +6.2 | −1.6 | 457: 0.1238 / 0.1274, +1.7 |
| SOG 3+ | 11,413 | 22.1 | 20.7 | 0.15179 | 0.15200 | 0.15603 | 0.15619 | +5.0 | −1.3 | 5,286: 0.0881 / 0.0899, +4.0 |
| SOG 4+ | 11,413 | 9.8 | 9.4 | 0.07997 | 0.08013 | 0.08167 | 0.08175 | +4.1 | −1.0 | 8,929: 0.0528 / 0.0537, +3.1 |
| Points 1+ | 10,846 | 37.5 | 35.1 | 0.21177 | 0.21177 | 0.21982 | 0.21986 | +5.4 | −0.3 | 403: 0.1375 / 0.1411, +1.0 |
| Points 2+ | 10,846 | 10.2 | 8.7 | 0.08387 | 0.08387 | 0.08715 | 0.08715 | +5.2 | 0.0 | 8,803: 0.0610 / 0.0631, +4.6 |

Production dominates. The fast TOI clock helps a naive model a little (z −1.0 to −1.6 on SOG), but it does not close the gap to production. Side observation for the audit desk: production under-forecast YES frequency over this window by +1.5 pp (points 2+) to +2.4 pp (points 1+), and SOG by +0.05 per game. This agrees with CLA-545 ("NHL points NO mid about 1.8 low") and means NO points legs rated by production run slightly optimistic. It is not a new lead.

### 3.4 T1c — does production under-react to TOI trends? (residual by trend bucket)

Trend ratio `tr = V̂_{h=3} / V̂_flat` (TOI).

| Bucket | n | SOG residual (actual − prod mean) ± SE | Points residual | SOG 2+ residual, pp | Points 1+ residual, pp |
|---|---|---|---|---|---|
| tr < 0.90 (falling ≥10%) | 168 | −0.129 ± 0.083 | +0.026 | −6.5 | +0.4 |
| 0.90–0.97 | 1,881 | +0.003 ± 0.028 | +0.019 | +0.6 | +1.7 |
| 0.97–1.03 | 6,959 | +0.058 ± 0.016 | +0.052 | +2.2 | +2.7 |
| 1.03–1.10 | 2,177 | +0.031 ± 0.028 | +0.037 | +1.7 | +1.6 |
| ≥ 1.10 (rising ≥10%) | 235 | +0.090 ± 0.084 | +0.106 | +3.5 | +6.6 |

Production absorbs the trend through the middle 96% of rows. The flat bucket even sits above both neighbours. A gradient shows only in the ±10% tails (z about 1.9 for SOG from the bottom to the top bucket).

**On real Kalshi NHL points legs** (last pre-tip mid ≥ 0.85, width ≤ 5c, full last-10 window; 924 legs, 14 dates, 2,046 of 2,100 joined legs are NO):

| Cell | n | Hit − mid, pp ± date-clustered SE |
|---|---|---|
| All | 924 | −0.3 ± 1.1 (hit 89.5 vs mid 89.8; Brier at mid 0.0936) |
| NO, TOI down (tr ≤ 0.97) | 151 | **+4.9 ± 1.7** |
| NO, rest | 790 | −1.3 ± 1.2 |
| cut 0.99 / 0.97 / 0.95 / 0.93 | 305 / 151 / 64 / 23 | +1.3 / +4.9 / +2.9 / −2.8 (SE 1.6 / 1.7 / 3.5 / 7.0) |
| Dec 3–12 / Dec 13–21 (cut 0.97) | 118 / 33 | +5.2 ± 1.6 / +3.9 ± 5.3 |
| by threshold: 2+ / 3+ | 123 / 28 | +3.7 ± 2.1 / +10.4 (12 dates) |

**S560-2 (shadow only):** "NHL points NO at 85c+ when the 3-game TOI is at least 3% below the player's flat TOI." The sign holds in both halves. But the effect is not monotone in the cut, and the cut was chosen after looking at buckets. That is exactly the pattern of a fished cell. Pre-register cut 0.97 only, and require the forward criteria in §8.

### 3.5 T1d — MLB: production `bf_exp` under-weights recent batters faced

On 15,464 starts, regressing (BF − `bf_exp`) on (BF̂_{h=5} − `bf_exp`) gives slope **0.485** (iid SE 0.032). The 5-start projection alone ties production on RMSE (4.228 vs 4.221). So a blend helps. Walk-forward: fit β on earlier seasons, score the next season. The K pmf is Poisson(`k_s` × BF). Note this is **a reconstruction of production's mean, not the production K pmf.**

| Test season | n | β (train) | BF RMSE prod → blend | K 4+ Brier prod / blend (z) | K 5+ | K 6+ | K 7+ |
|---|---|---|---|---|---|---|---|
| 2025 | 4,269 | 0.424 | 4.085 → 4.054 | 0.20088 / 0.20058 (−1.33) | 0.22730 / 0.22708 (−0.83) | 0.20924 / 0.20886 (−1.69) | 0.16448 / 0.16417 (−1.83) |
| 2026 | 4,287 | 0.457 | 4.417 → 4.379 | 0.20220 / 0.20179 (−1.59) | 0.22552 / 0.22506 (−1.52) | 0.20652 / 0.20636 (−0.69) | 0.16245 / 0.16238 (−0.45) |

**S560-3 (shadow):** `bf_blend = bf_exp + 0.44 × (BF̂_{h=5 starts} − bf_exp)`. The gain is consistent (8 of 8 cells, β stable at 0.42–0.46) and small: about 0.8% of BF RMSE and 0.0002–0.0004 Brier. It is not yet tested against Kalshi K-ladder mids, and the MLB season is over, so forward evidence starts in 2027. CLA-534's lineup P/PA ratio (t −4.05 against `bf_exp`) points the same way: production BF is too sticky. Both should be tested together in one model, so the multiple-testing ledger counts them once.

---

## 4. Test T2 — traffic light does not transfer (gap 11)

NHL points legs, same filter as §3.4. The light is the share of the last 10 games in which the leg's side would have won (10/10 green, 9/10 yellow, 8 or fewer red).

| Light | n | Hit − mid, pp ± SE | Dec 3–12 | Dec 13–21 |
|---|---|---|---|---|
| Green | 346 | −1.7 ± 2.1 | −2.4 ± 2.4 (272) | +0.9 ± 3.5 (74) |
| Yellow | 344 | −1.2 ± 1.8 | −1.7 ± 1.9 (271) | +1.0 ± 3.9 (73) |
| Red | 234 | +3.2 ± 1.9 | +3.1 ± 2.0 (193) | +3.6 ± 4.9 (41) |

The sign is opposite to the NBA, and no cell reaches 2 SE. Red NO legs are players who recently hit 2+ points at least twice in 10. These lean toward mean reversion that the market slightly over-prices, which is the same story as "hot conversion never carries" (CLA-509/511). **Closed for both NHL and NBA as a leg rule.** It stays a display-only column next to the mid, as the audit itself warned. Dabble NHL (238 graded legs in `CLA-068_scripts/dabble_legs_joined.jsonl`) is too small to test the light at the Dabble line without SOG last-10 counts. It is not run here.

---

## 5. Test T3 — median vs mean on game-total tails, five sports (gap 5)

Residual `r = final total − closing total`. Test = the last 40% of games by date. SD and shift are fit on the first 60%. Rung at `line ± z·SD` with z = 1.2816 / 1.6449 / 1.96 (claimed 90 / 95 / 97.5%).

- Arms: **A** symmetric normal at the line (what `normal_tail_under` does); **B** normal shifted by the training mean residual; **C** empirical training quantile of r (line-relative table).
- "Over-tail NO" = total stays at or below the high rung (the NHL "NO Over 9.5" family). "Low-rung floor" = total reaches at least the low rung (YES Over a low line, the mirror under EE² axis 3).

| Sport | n / test | mean r | median r | SD | skew | (mean − median)/SD | Over-tail NO, A (90/95/97.5) | B | C | Low-rung floor, A | B | C | SE at 90/95/97.5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MLB | 6,352 / 2,541 | +0.42 | 0.0 | 4.41 | 0.69 | 0.10 | **−1.6 / −2.6 / −1.9** | −0.4 / −1.7 / −1.2 | +1.5 / +0.6 / +0.4 | **+4.9 / +3.7 / +2.5** | +2.4 / +3.1 / +2.4 | +2.4 / +1.7 / +0.6 | 0.6 / 0.4 / 0.3 |
| NFL | 4,403 / 1,762 | +0.54 | 0.0 | 13.19 | 0.31 | 0.04 | −0.3 / **−1.4 / −1.3** | +0.5 / −1.0 / −1.0 | +0.9 / −0.6 / −0.4 | **+3.1 / +2.2 / +1.3** | +1.7 / +1.7 / +1.1 | +1.7 / +0.7 / +0.5 | 0.7 / 0.5 / 0.4 |
| NCAAF | 311 / 125 | +0.84 | +0.5 | 14.65 | 0.18 | 0.02 | −2.8 / +0.2 / +0.9 | −0.4 / +0.2 / +0.9 | +2.0 / −0.6 / +0.9 | +4.4 / +4.2 / +2.5 | +4.4 / +4.2 / +2.5 | +4.4 / +4.2 / +1.7 | 2.7 / 1.9 / 1.4 |
| NBA | 344 / 138 | −0.19 | −0.5 | 17.44 | 0.07 | 0.02 | +3.5 / +2.8 / +0.3 | +3.5 / +2.1 / +0.3 | +3.5 / +2.1 / +0.3 | +2.0 / +1.4 / +1.1 | +3.5 / +1.4 / +1.8 | +2.0 / −0.1 / +1.1 | 2.6 / 1.9 / 1.3 |
| NCAAB | 2,233 / 894 | +0.03 | −0.5 | 16.75 | 0.32 | 0.03 | +1.8 / +0.4 / −0.3 | +1.8 / +0.4 / −0.3 | +1.8 / +0.4 / +0.3 | +1.3 / +0.7 / +0.6 | +0.2 / +0.7 / +0.6 | +0.2 / −0.7 / −0.3 | 1.0 / 0.7 / 0.5 |
| NHL | 109 (no split; see §5.1) | +0.25 | +0.5 | 2.78 | — | — | see §5.1 | | | | | | |

Values are hit − claim in pp. Arm C uses the floor-index quantile, so it leans 0–0.5 pp conservative.

What transfers:

1. **Right-skewed totals make symmetric-normal over-tail NO boosters over-claimed.** This shows in MLB at all three rungs (z ≈ −2.7 to −6.5) and in NFL at 95%+ (z ≈ −2.8 to −3.3). It replicates CLA-191's MLB −2.31 pp on a different split and extends it to NFL. NBA and NCAAB do not show it. NCAAF is too small.
2. **Mirror:** symmetric-normal low-rung floors are under-claimed in all five sports (15 of 15 cells positive). In MLB and NFL this is significant. The left tail is thinner than a normal with the full SD. The empirical arm C removes most of it, except NCAAF (n 125).
3. **NHL:** see §5.1. The live normal is too narrow, not just mis-centred.
4. **This changes which legs we believe are 90%+, not whether a leg beats its mid.** Under the standing `min(model, mid)` rule (CLA-184), an over-claimed model value is harmless when the mid is lower. It does harm when an over-claimed booster is admitted because the model probability passed the floor while the mid was not checked, or when it is used to rank. An under-claimed floor can be wrongly excluded. Hence rule R560-1 (§7.4).

### 5.1 NHL tail rungs: the live SD is too small (core booster family)

The first join (`nhl_ou` × finals) matched only 29 games. The cause: ESPN's `date` is UTC, so evening games fall on the next calendar day. Re-keying the ESPN DraftKings closing totals (`data/raw/nhl_v2/espn/2026-11-26..2026-12-22.json`, pre-game snapshots, Eastern date = UTC − 5 h) against `CLA-073_scripts/nhl26_actual.jsonl` finals gives **109 games, Nov 27–Dec 21** (25 dates; lines 5.5 ×37, 6.5 ×72). Total = home + away final goals, including OT and the shootout goal. **Check Kalshi's settlement rule for OT/SO before reusing this.**

The live formula is `normal_tail_under` with `TOTAL_SD["nhl"] = 2.2` (`prewarm_pool.py:863`). Below it is approximated with μ = line, i.e. a devigged main-line under price of 0.5. On 5.5 lines with a juiced over, the live μ sits a little higher and its claim a little lower, so the normal column is an upper bound on the live claim.

| Rung | n | Hit % | Normal, SD 2.2 (live) | Normal, SD 2.78 (fitted) | Poisson(line + 0.25) | Brier normal-2.2 / Poisson |
|---|---|---|---|---|---|---|
| NO Over 9.5 (total ≤ 9) | 109 | **87.2** | **93.1** | 88.2 | 88.1 | 0.1163 / 0.1137 |
| NO Over 8.5 | 109 | 77.1 | 85.1 | 79.7 | 79.9 | 0.1861 / 0.1813 |
| YES Over 2.5 (floor) | 109 | 94.5 | 94.8 | 90.3 | 95.1 | 0.0517 / 0.0517 |
| YES Over 3.5 (floor) | 109 | 83.5 | 88.1 | 82.7 | 87.7 | 0.1423 / 0.1412 |

- **NO Over 9.5 is over-claimed by about 5.9 pp** under the live SD (binomial SE about 2.4 at the claim, z ≈ −2.4; 14 of 109 games reached 10+). A count model (Poisson at line + 0.25, the mean residual) is calibrated within 1 pp on both over-tail rungs.
- The fitted residual SD is 2.78. A Poisson at λ ≈ 6.4 implies about 2.55. The live 2.2 is narrower than either. This agrees with CLA-550's σ-rung table (NHL 2σ hit 0.952 vs NBA 0.981): NHL has a fat right tail.
- Floors are the mirror case: a wider normal under-claims YES Over 2.5, while the Poisson stays calibrated. **Use a count pmf for NHL, not a wider normal.**
- What this means for legs: a NO Over 9.5 booster that the formula rates 93% is really about 88%, below a 90% floor. Under `min(model, mid)` it still enters at the mid if the mid is above 90c. CLA-544/550 found tail-total NO 85c+ legs hit at or above the mid in late December (F550-1, shadow), so the mid, not the formula, is the safer probability. The formula should never be the binding input for NHL.
- 109 games over one month is thin, so this is a pre-registered forward check for R560-1, not a promotion.

---

## 6. Cross-sport transfer matrix: analog, data, expected effect, test plan

Priority score = expected Δ leg hit probability × share of our tickets touched × evidence quality. The ordering is by impact on winning each leg.

### 6.1 Priority 1 — Tail-total booster qualification by empirical line-relative quantiles (gap 5 → R560-1)

| Sport | Analog | Data on disk | Expected effect on leg hit | Test plan |
|---|---|---|---|---|
| MLB | NO Over high run rung; YES Over low rung | a3 6,352 games; CLA-191 `mlb_nb_wf2` 77,976 rung legs | Over-tail NO: −1.6 to −2.6 pp over-claim removed. Floors: +2.5 to +4.9 pp under-claim removed. | Forward 2027 on Kalshi MLB totals, mid-anchored |
| NFL | NO Over 14+ above line (CLA-533 F533-1 pace tail) | a3 4,403 games; CLA-191 `nfl_nb_wf` | −1.3 to −1.4 pp at 95%+ | Wildcard and divisional games are already sealed (Dec 27+). Use 2026 regular season up to Dec 25 only as in-sample. Forward from 2027 week 1. |
| NCAAF | Bowl totals | 311 games | Unknown (n 125); floors +4.4 | Too small. Pool 2024–2026 ESPN summaries if an extract is built. |
| **NHL** | NO Over 9.5 (core booster family) | 109 games (§5.1, `CLA-560_scripts/nhl_espn_lines.jsonl`); CLA-550 σ table | **−5.9 pp over-claim** at the live SD 2.2. Poisson(line + 0.25) is calibrated. | Highest priority for review. Forward: score every NHL booster in the shadow file with both formulas and the mid. Add pre-Nov-27 NHL lines if any source exists. |
| NBA / NCAAB | Tail-total NO 85c+ | a3 344 / 2,233 | ≈0; normal adequate | No action. Keep CLA-550 F550-1 shadow. NCAAB stays off live tickets. |

### 6.2 Priority 2 — Two-clock volume projection for floors (gap 1)

| Sport | Analog | Data | Expected effect | Test plan |
|---|---|---|---|---|
| NBA | `*PROT` points/rebounds floors depend on minutes | CLA-189 `ew_rows`, legs_feat (no `*PROT` tickers in that panel) | CLA-189: per-stat beats global on 90c+ YES floors (Brier −0.0013, z −3.2) but loses to the mid. Expect 0 vs mid. | Score the minutes-trend ratio on graded `*PROT` legs in `data/real_kalshi_combos.jsonl` `leg_grades` (Dec 1–26) |
| NFL | `*PROT` receiving/rushing floors; targets 5-game clock | CLA-066 pg, CLA-081 preds (walk-forward rung probs) | Production already uses usage; CLA-524: snap jump carries 64%. Expect ≤1 pp. | Join the targets trend ratio to CLA-081 `preds.jsonl`; residual by trend bucket as in §3.4 |
| NHL | SOG/points; TOI 3-game clock | done (§3.3–3.4) | Production absorbs it. Only S560-2 remains. | Forward S560-2 |
| MLB | K floors/ceilings; BF 5-start clock | done (§3.5) | +0.0003 Brier; S560-3 | Forward 2027 against Kalshi K ladders. Combine with CLA-534 `lppr`. |
| NCAAB | minutes 3-game clock | done (§3.2) | Research only (NCAAB excluded live) | None for live. Keep as a Dabble-only input if Blaine re-allows NCAAB. |
| NCAAF | snap share in bowls | none | Opt-outs dominate (CLA-531: priced) | Not worth building |

### 6.3 Priority 3 — Availability / starter prior at listing time (gap 2, analogs)

| Sport | Analog | Data | Expected effect | Test plan |
|---|---|---|---|---|
| NHL | P(No.1 goalie starts) | CLA-110 tg, CLA-189 goalie_wf | Brier 0.20 vs 0.25. Low P(No.1) goes with 5+ GA (17.6 vs 12.2%), not with total 10+. BP-85 already requires both goalies CONFIRMED. | No change: the BP-85 confirmation gate dominates any prior |
| MLB | P(listed SP is a true starter, not an opener) | CLA-063 starts, CLA-539 hook tags | Opener → K floors bust. Effect concentrated in a few % of starts. | Flag starts with as-of BF mean < 15 or `prev` < 3 innings. Measure K-floor miss rate vs mid in 2027. |
| NBA | P(star rests / is limited) before the injury report | CLA-058 schedule absences, CLA-553 | CLA-553: availability → voids. CLA-114: Kalshi lags ESPN by 10–20 min. | Already handled by early placement plus the ESPN tier. Not a gap. |
| NFL | QB/RB1 status | CLA-066 legs_qbchg | Priced (CLA-540) | Closed |
| NCAAB / NCAAF | starter availability | sparse | — | Closed |

### 6.4 Priority 4 — Team-total reconciliation (gap 4)

NBA was null (CLA-189: production sums 276 projected minutes per team; anchoring changed nothing on legs). Bound for other sports: the anchor moves a player's mean by (market team total ÷ summed projections − 1). CLA-189's NBA slope was 0.81 ± 0.14 with RMSE 10.8 vs 11.7. A 2% mean shift on a 90% floor rung with a 20% CV moves the rung probability by about φ(1.28) × 0.02/0.2 ≈ 1.8 pp × the share of the shift not already in the mid. Since mids track team totals, that share is near zero. **Test only if a production NHL/NFL team-points sum is found to drift from the market by more than 5%.** Check with `CLA-068_scripts/joined.jsonl` `pm` summed by team-game against an NHL team-total extract once §6.1's NHL lines exist.

### 6.5 Priority 5 and below

| Gap | Transfer note | Status |
|---|---|---|
| 11 traffic light | Inverts NHL vs NBA (§4) | Closed |
| 7 maker NO tails | Execution only; research may not quote | Spec for Blaine (§7.5) |
| 6, 8 move weighting | CLA-191 closed in MLB/NBA/NHL | Closed |
| 3 talent-adjusted xG | CLA-120: xG twin fails on tail totals | Closed |
| C joint sims | CLA-282 / CLA-549 | Closed |
| 9–13 UI | #10 fair + worst-acceptable price goes in the shadow row | Process |

---

## 7. Implementable output

### 7.1 Feature definitions (exact)

| Feature | Definition | Sports | Threshold / use |
|---|---|---|---|
| `vol_fast` | `Σ_k 0.5^(k/h_v) V_k / Σ_k 0.5^(k/h_v)` over up to 60 prior appearances with V > 0, k = 0 most recent; h_v = 3 (NBA, NHL, NCAAB) or 5 (NFL games, MLB starts) | all | input |
| `vol_flat` | same with all weights 1 | all | input |
| `trend_ratio` | `vol_fast / vol_flat` | all | S560-2: NHL points NO, `trend_ratio ≤ 0.97` |
| `rate_slow(stat)` | `Σ w_k X_k / Σ w_k V_k` with h_r = flat (NHL), 20 (NBA, MLB K), 10 (NCAAB reb, NFL yards), 5 (NFL rec) | all | input |
| `bf_blend` | `bf_exp + β (vol_fast_BF − bf_exp)`, β = 0.44 (fit 2023–2025) | MLB | S560-3: K pmf = Poisson(`k_s × bf_blend`) or the production pmf rescaled by `bf_blend / bf_exp` |
| `tail_emp(sport, side, rung_offset)` | empirical share of training residuals r = T − L with r ≤ offset (over-tail NO) or r ≥ offset (floor); training = all games before the slate in that sport (≥ 300 games), refit weekly | MLB, NFL, NCAAF, NHL once lines exist | R560-1 |
| `tail_normal` | live `normal_tail_under` value | all | comparison only |
| `tail_gap_pp` | `100 × (tail_emp − tail_normal)` | all | audit flag if \|gap\| ≥ 1.5 pp |
| `fair_px`, `worst_px` | `fair_px = min(tail_emp or model, mid)`; `worst_px = fair_px − 0.02` (the worst acceptable ask for a single contract) | all | display and audit only |

### 7.2 Shadow output schema (`cla560.shadow.v1`, one JSON line per candidate leg, written beside a pool, never read by the placer)

```json
{
  "schema": "cla560.shadow.v1",
  "ts_utc": "2027-01-03T18:05:00Z",
  "slate_date": "2027-01-03",
  "sport": "nhl",
  "ticker": "KXNHLPTS-...",
  "side": "no",
  "leg_class": "player_points_no | total_over_no | total_floor_yes | k_floor_yes | ...",
  "quote": {"bid": 0.88, "ask": 0.90, "mid": 0.89, "width": 0.02, "quote_ts_utc": "..."},
  "p_prod": 0.905,
  "feat": {"vol_fast": 16.2, "vol_flat": 17.1, "trend_ratio": 0.947, "rate_slow": 0.031,
           "bf_exp": null, "bf_blend": null,
           "tail_normal": null, "tail_emp": null, "tail_gap_pp": null},
  "leads": ["S560-2"],
  "fair_px": 0.89, "worst_px": 0.87,
  "as_of_max_input_ts_utc": "2027-01-03T17:58:00Z",
  "sealed_holdout": false,
  "grade": {"settled": null, "y": null}
}
```

Rules: `as_of_max_input_ts_utc < quote_ts_utc < tip`. One row per leg per pool build, so graders deduplicate on the last pre-tip row. `sealed_holdout` is true for any slate in Blaine's untouched holdout, and those rows are never graded by research.

### 7.3 Prototype Python (unexecuted: Python was refused in this runner; port of the jq programs in `CLA-560_scripts/README.md`)

```python
"""cla560_shadow_proto.py — research shadow features for CLA-560. Never imported by live code."""
from __future__ import annotations
import bisect, math
from dataclasses import dataclass

VOL_HL = {"nba": 3, "nhl": 3, "ncaab": 3, "nfl": 5, "mlb": 5}
RATE_HL = {"nba": 20, "nhl": None, "ncaab": 10, "nfl": 10, "mlb": 20}   # None = flat
BF_BETA = 0.44
S560_2_CUT = 0.97

def ew_mean(vals: list[float], hl: float | None, weights_of: list[float] | None = None) -> float | None:
    """vals[0] = most recent. hl None = flat. weights_of: optional volume denominators (rate mode)."""
    if not vals:
        return None
    w = [1.0 if hl is None else 0.5 ** (k / hl) for k in range(len(vals))]
    if weights_of is None:
        return sum(wi * v for wi, v in zip(w, vals)) / sum(w)
    den = sum(wi * v for wi, v in zip(w, weights_of))
    return None if den <= 0 else sum(wi * x for wi, x in zip(w, vals)) / den

def two_clock(sport: str, vol_hist: list[float], stat_hist: list[float]) -> dict:
    """Histories most-recent-first, prior appearances with volume > 0 only, at most 60."""
    vh, sh = vol_hist[:60], stat_hist[:60]
    if len(vh) < 3:
        return {}
    v_fast = ew_mean(vh, VOL_HL[sport]); v_flat = ew_mean(vh, None)
    rate = ew_mean(sh, RATE_HL[sport], weights_of=vh)
    return {"vol_fast": v_fast, "vol_flat": v_flat,
            "trend_ratio": v_fast / v_flat if v_flat else None,
            "rate_slow": rate, "mean": None if rate is None else rate * v_fast}

def bf_blend(bf_exp: float, bf_hist: list[float], beta: float = BF_BETA) -> float:
    v = ew_mean(bf_hist[:60], 5)
    return bf_exp if v is None or len(bf_hist) < 5 else bf_exp + beta * (v - bf_exp)

def pois_tail(mean: float, k: int) -> float:
    """P(X >= k), X ~ Poisson(mean)."""
    return 1.0 - sum(math.exp(x * math.log(mean) - mean - math.lgamma(x + 1)) for x in range(k))

@dataclass
class TailTable:
    resid_sorted: list[float]           # training r = final - closing total, sorted, games before slate only
    def p_le(self, off: float) -> float:   # over-tail NO: total <= line + off
        return bisect.bisect_right(self.resid_sorted, off) / len(self.resid_sorted)
    def p_ge(self, off: float) -> float:   # low-rung floor: total >= line + off (off < 0)
        return 1.0 - bisect.bisect_left(self.resid_sorted, off) / len(self.resid_sorted)

def tail_emp(tbl: TailTable, line: float, rung: float, side: str) -> float:
    """Kalshi totals rungs are half-integers ('Over 9.5'): NO wins if total <= 9, i.e. r <= rung - 0.5 - line."""
    if side == "over_no":
        return tbl.p_le(math.floor(rung) - line)
    if side == "floor_yes":
        return tbl.p_ge(math.ceil(rung) - line)
    raise ValueError(side)

def r560_1_qualifies(tail_p: float, mid: float, floor_p: float) -> bool:
    """R560-1 (for review): a booster qualifies only if min(empirical tail, mid) >= the floor. The mid ranks."""
    return min(tail_p, mid) >= floor_p

def shadow_row(base: dict, feats: dict, leads: list[str], mid: float, p_model: float | None) -> dict:
    fair = mid if p_model is None else min(p_model, mid)
    return {**base, "schema": "cla560.shadow.v1", "feat": feats, "leads": leads,
            "fair_px": round(fair, 4), "worst_px": round(fair - 0.02, 4)}

def leads_for(sport: str, leg_class: str, side: str, feats: dict) -> list[str]:
    out = []
    if sport == "nhl" and leg_class == "player_points" and side == "no" \
            and feats.get("trend_ratio") is not None and feats["trend_ratio"] <= S560_2_CUT:
        out.append("S560-2")
    if sport == "mlb" and leg_class.startswith("k_") and feats.get("bf_blend") is not None:
        out.append("S560-3")
    if feats.get("tail_gap_pp") is not None and abs(feats["tail_gap_pp"]) >= 1.5:
        out.append("R560-1-gap")
    return out
```

Unit checks to write when Python is available (golden values from the jq runs):
- `two_clock("nhl", …)` on `CLA-560_scripts/hl_nhl2.jsonl` rows must reproduce `E[0].m`, `E[1].s`, `E[1].p` to 1e-9.
- A TailTable fit on MLB a3 rows before 2024-07-23 must reproduce the arm-C cells in `out_median_mean_tails.jsonl` (+1.5 / +0.6 / +0.4).
- `pois_tail(m, k)` must match the jq `pois` used in `nhl_rung_rows.jsonl` (`ph`).

### 7.4 Rule R560-1 (for Blaine's review; research does not change live code)

> When a tail-total booster (any core sport, NCAAB still excluded live) is evaluated for qualification at a floor F (85%/90%), use `p = min(tail_emp, mid)` instead of `normal_tail_under`. For the NHL, use a count pmf (Poisson at line + mean residual, refit weekly) until ≥ 300 lined games exist for the empirical table. Keep ranking by the mid (CLA-184/204). Flag any leg whose `tail_normal − tail_emp ≥ 1.5 pp` as "normal over-claims" in the pre-bet audit snapshot.

Expected effect on placed tickets: NHL NO Over 9.5 boosters rated about 93% by the normal are really about 88% (§5.1). MLB and NFL over-tail NO boosters admitted by the normal at 90–95% claimed are really about 1–2.6 pp lower. If the mid sits above the empirical value, the leg still enters at the mid. The rule matters only when the model is the binding input. This must be paper-tested on single contracts first (§8).

### 7.5 Execution note for gap 7 (no research action)

Maker NO resting at the tail is an execution design: post at `bid + 1c` on NO legs at 90–98c, cancel at T-30 min. It needs a live order-book replay that research may not create. CLA-191's +1.12 pp hit − bid on tight NBA+NHL quotes bounds the value at about 1 pp per leg in fill price, not hit probability. It is listed for Blaine only.

---

## 8. Promotion criteria (all must hold; none are met today)

1. Pre-registered in this report: S560-2 at cut 0.97 only; S560-3 at β = 0.44 and h = 5 starts; R560-1 arm C with ≥300 training games per sport.
2. Forward window starts after this report (no Dec 27+ slates for research until Blaine unseals them). The untouched holdout stays untouched.
3. Leg level, against the last pre-tip mid with width ≤ 5c, date-clustered: **forward t ≥ 3.0** on hit − mid (S560-2), or on Brier against the mid (S560-3, R560-1). The sign must hold in each forward half.
4. Minimum sample: S560-2 ≥ 300 legs over ≥ 20 dates (at the current rate of about 11 legs per date, roughly 4 weeks). S560-3 ≥ 1,500 starts with Kalshi K-ladder quotes (MLB 2027, about 3 weeks). R560-1 ≥ 400 booster legs per sport.
5. Paper-trade on single contracts at $5 notional per leg before any parlay use. Report $ P&L at the ask with fees.
6. Counted in the multiple-testing ledger (§9). Bonferroni over the ~150 cells here sets |z| ≥ 3.4 for any claim from this brief's own data.
7. Blaine has seen the result and said yes. Until then, nothing touches live parlays, Dabble slips, or live model code.

Demotion: a shadow lead is closed if its forward half reverses sign at |z| ≥ 1, or if after 2× the minimum sample it is still below t = 2.

---

## 9. Multiple-testing ledger (this brief)

| Family | Cells | Best \|z\| | Notes |
|---|---|---|---|
| T1 half-life selection (4 sports × volume + 6 stats) | 10 | 14.5 (vs flat straw baseline) | Structure, not leg edge |
| T1b NHL rungs × 3 arms + extreme region | 15 | 6.3 (production better) | |
| T1c NHL trend buckets (production residual) | 5 | ≈1.9 | |
| T1c Kalshi TOI cells (3 buckets, 5 cuts, 2 halves, 2 thresholds, 2 mid bands) | 14 | 2.9 | S560-2: fished cut |
| T1d MLB blend (2 seasons × 4 rungs) | 8 | 1.8 | S560-3 |
| T2 traffic light (3 lights × 2 halves) | 9 | 1.7 | Closed |
| T3 tails (5 sports × 3 rungs × 2 sides × 3 arms) | 90 | ≈8.2 (MLB low-rung floor at 90%, arm A: +4.9 / 0.6) | Calibration of a formula, not leg vs mid |
| T3b NHL tails (4 rungs × 3 formulas) | 12 | ≈2.4 (NO Over 9.5 vs live SD) | R560-1 NHL row |
| **Total** | **≈163** | | 0 promotions |

---

## 10. Limitations and traps

- **The NFL/MLB flat baseline spans seasons.** Quote the global-half-life column instead, as §3.2 does.
- **The MLB K "production" pmf here is a reconstruction** (Poisson of `k_s × bf_exp`). The real production K pmf may already include recency. S560-3 must be retested on the production pmf when a per-start production K file is found.
- **NHL Kalshi legs are 97% NO points.** S560-2 says nothing about YES or SOG legs. Only 2,100 of 2,461 legs joined (85%, name + team + Pacific tip date). Misses are mostly name-format mismatches and a few team-code mismatches, which is unlikely to bias by TOI trend.
- **NHL totals:** 109 games over one month, using ESPN DraftKings lines (not Kalshi mids). The live-formula claim is approximated with μ = line. **Trap:** `CLA-509_scripts/nhl_ou.jsonl` `d` is a UTC date, so joining it to NHL finals on `d` drops most evening games (29 of about 110 matched). Key on Eastern date = UTC − 5 h.
- **NBA and NCAAF tail tests have n 125–138:** their cells are within 2 SE of zero.
- **The ESPN close may be contaminated in two bowls** (CLA-062). It was not corrected here. That is immaterial at n 311.
- **The `a3_games_unified` NHL rows carry `L: null`** for all 4,535 games. A one-sport filter returns NHL silently empty, so check per-sport counts.
- **jq traps hit this session:** `sqrt` takes no argument (pipe into it); `X/2 as $m | …` binds as `X/(2 as $m | …)`, so wrap the division in parentheses; one stray `]` produced an `INVALID_CHARACTER` error. Production pmf rows with a null `pp` (1,169 of 57,100 rung rows) are dropped before scoring.

---

## 11. Reproduction

All programs are single-line `jq`, saved with their outputs in `research/claude_architect/reports/CLA-560_scripts/` (see `README.md` there). Outputs: `hl_{nhl,ncaab,nfl,mlb}.jsonl`, `out_hl_{nhl,ncaab,nfl,mlb}.json`, `hl_nhl2.jsonl`, `nhl_rung_rows.jsonl`, `out_nhl_rung_brier.jsonl`, `nhl_trend_rows.jsonl`, `nhl_tl_legs.jsonl`, `out_nhl_traffic_light.json`, `out_median_mean_tails.jsonl`, `out_mlb_bf_blend_wf.json`, `nhl_espn_lines.jsonl`, `out_nhl_tail_rungs.jsonl`.

Related briefs: CLA-189 (NBA half-lives, goalie prior, traffic light), CLA-191 (median/mean, move weighting, maker tails), CLA-184 (`min(model, mid)`), CLA-550 (σ-rung table, F550-1), CLA-534 (MLB lineup P/PA), CLA-545 (NHL points NO mid low), CLA-553 (availability = voids).
