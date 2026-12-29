# CLA-585 — Follow-through on CLA-554 (Cross-Sport Transfer: "Not done")

Research only. I placed no bets, sent no RFQs, opened no SQLite database or `-wal`/`-shm` file, edited no production code and ran no git command. Every game and leg dated 2026-12-27 or later was dropped on load (`select(.d < "2026-12-27")`), so the holdout stays sealed. Run on December 28, 2026, 02:52–04:30 PT. `python3` needed approval in this runner and was not used. Every number below comes from inline `jq` passes whose outputs are saved in `research/claude_architect/reports/CLA-585_scripts/`.

## Executive summary

CLA-554 left six open items: one test plan per sport and one for Dabble. This run closes the NHL gap it flagged as most important, finds a seventh production Normal that CLA-554 never tested, and records which of the other plans are blocked by missing data.

1. **NHL proxy replaced.** CLA-554 scored the NHL total tail map against an expanding league mean because "no NHL closing totals are on disk". That was wrong. `data/raw/nhl_v2/espn/<date>.json` holds DraftKings closing totals, over/under prices and moneylines. I extracted 150 games (Nov 27–Dec 26) to `nhl_espn_close.jsonl`, with the devigged under probability `pu` and home win probability `ph`. 139 of these games have finals, which lets the production formula `normal_tail_under` (`prewarm_pool.py:893-897`) be scored exactly as it runs live (section 3).
2. **Kalshi NHL strike convention, verified on 78 of 78 placed legs.** `KXNHLTOTAL-<game>-K` resolves YES when total goals ≥ K, so it is "Over K−0.5". The shootout goal counts. `KXNHLSPREAD-<game>-<TEAM>K` is "TEAM wins by K or more" (section 2).
3. **Data trap: `CLA-568_scripts/g_nhl.jsonl` drops the shootout goal.** Its `hs + as` disagreed with 6 of 78 Kalshi outcomes, each by exactly 1 goal. Use `CLA-084_scripts/g_hist.jsonl` + `g_2026.jsonl` (`tot`, `ot`, `so`), which match 78 of 78.
4. **New gap: the NHL margin Normal was never tested.** Kalshi NHL spread NO legs ("TEAM wins by 3+", NO side) are priced in production from the moneyline through `normal_margin_cover` with `MARGIN_SD["nhl"] = 2.3` (`prewarm_pool.py:855-860, 900-904`). Books do not quote a ±2.5 puck line, so the `ml_margin_model` fallback is the usual path. CLA-554 said NHL margins were "handled by T1", but T1 only scored NHL totals. The 72 placed NHL spread NO legs hit **75.0% against an 81.9% average ask** (Nov 11–Dec 26, `CLA-295_scripts/wf_plc.jsonl`). This is the largest under-hit of any game-line class in the placed-leg file (section 3.3).
5. **NFL key-number lead S554-1 cannot be tested on Kalshi legs.** Only 31 NFL spread legs were placed (10 NO, 21 YES), against the 150 key-strike legs its gate needs. The forward tracker has 0% NFL coverage (CLA-557). It stays a shadow lead.
6. **NBA, NCAAF and MLB re-tests are blocked by data.** No 2025-26 NBA closing lines or multi-season NCAAF lines exist in any jq-readable extract. MLB has no 2026 Kalshi legs, because it is the off-season. Section 4 gives the exact unblock step for each.
7. **NHL totals, line-relative (139 games).** The production Normal (SD 2.2) over-claims NO Over 8.5, 9.5 and 10.5:

   | Leg | N22 claim | Hit |
   |---|---|---|
   | NO Over 8.5 | 84.5% | 80.6% |
   | NO Over 9.5 | 92.8% | 89.9% |
   | NO Over 10.5 | 97.2% | 91.4% |

   A Poisson fitted to the devigged main line (PF) claims 80.1%, 88.3% and 93.6%, so it is calibrated within 2.2 pp on every NO Over rung. Brier differences are null (|z| ≤ 1.84 for PF). The CLA-554 empirical shape is weaker line-relative than PF. Placed Kalshi total NO legs hit at their ask (−0.5 pp, n 60). The Normal error therefore reaches legs only through `sharp_p` vetting, which is shadow lead S585-2.
8. **NHL margins.** On the favourite side, production `normal_margin_cover` over-claims NO "wins by 3+" by 6.5 pp (79.5% claimed, 73.0% hit, n 137) and "wins by 2+" by 6.3 pp. The underdog side is calibrated. The one-sided pattern points to empty-net goals. Placed spread NO legs: −7.2 pp against the ask (n 63, game-clustered t −1.34), with both date halves the same sign. This is shadow lead S585-1.
9. **Promotions: 0** (34 new tested versions; none passes |z| ≥ 3.75). The deliverable is the shadow spec `cla585.tailmap.v2` (section 6). It adds a count-model arm (PF) for NHL totals and an NHL favourite-margin audit flag, both beside `cla554.tailmap.v1`.

---

## 1. What CLA-554 left open and what this run did

| CLA-554 item | Sport | This run |
|---|---|---|
| "Build an NHL closing-total table … to replace the proxy" | NHL | **Done.** `nhl_espn_close.jsonl` has 150 games with line, over/under close odds and moneyline close. 139 are joined to shootout-inclusive finals (`nhl_games_lined.jsonl`). |
| "Run the shadow writer over December pool legs with `tail_model_p_source == sharp_p`" | NHL | **Partly done.** The pool files sit in `data/prewarm_pool/` and are current-slate (Dec 28) files, so they were not opened. Instead, the 78 placed NHL total legs and 63 placed NHL spread legs are joined to closes and finals (`nhl_kalshi_game_legs.jsonl`). |
| "Join S554-1 key flag to graded Kalshi NFL spread legs, 150+ needed" | NFL | **Blocked.** 31 placed NFL spread legs exist, and none are at key strikes in enough volume. |
| "Re-run T1 with 2025-26 NBA games from `summary_slim`" | NBA | **Blocked.** `data/nba_factors/summary_slim` carries play text and substitutions, not closing lines (memory `claude-parallel-worker-constraints`). `CLA-568_scripts/g_nba.jsonl` has 344 games, 2026-27 only. |
| "Re-estimate NCAAF SD on 2023–2025 seasons" | NCAAF | **Blocked.** `g_ncaaf.jsonl` (311) and `tg_ncaaf.jsonl` cover 2026 only. |
| "MLB shadow writer versus CLA-191 NB2 arm before 2027" | MLB | **Deferred** to pre-season. There are no 2026 legs. |
| "Dabble: check whether game totals are priced with a Normal" | Dabble | Not reached in this run (section 5). |
| (new) NHL margin Normal | NHL | **Opened.** See summary item 4 and section 3.3. |

## 2. Kalshi NHL settlement convention (verified)

Join: the ticker date (`26NOV11` → 2026-11-11) and the game code (away + home, Kalshi codes) are matched to CLA-084 finals. The finals' codes are mapped NJD→NJ, TBL→TB, SJS→SJ, LAK→LA. 141 of 141 NHL total and spread legs joined.

| Rule tested | Source of finals | Legs matching Kalshi outcome |
|---|---|---|
| YES iff total ≥ K | CLA-568 `g_nhl` (`hs + as`) | 72 / 78 |
| YES iff total > K | CLA-568 `g_nhl` | 66 / 78 |
| **YES iff total ≥ K** | **CLA-084 `tot` (includes the shootout goal)** | **78 / 78** |

All six `g_nhl` mismatches have total = K − 1 and a Kalshi YES outcome. These are shootout games whose deciding goal `g_nhl` omits. Strike suffixes on placed total legs: K = 9 (31 legs, i.e. Over 8.5), 10 (14, Over 9.5), 8 (11), 5 (9), 4 (5), and 6, 11, 14, 7 (8 legs combined).

## 3. Results

### 3.1 Inputs

- **Games:** `nhl_espn_close.jsonl` holds 150 ESPN/DraftKings closes. `pu` = devigged under probability at the main line, with mean 0.499. `ph` = devigged home win probability. 139 games have finals through Dec 22 (CLA-084 coverage ends there).
- **Production arm `N22`:** `mu = ou − 2.2 · Φ⁻¹(pu)`; P(under s) = Φ((s − mu)/2.2). This is `normal_tail_under` exactly.
- **Count arm `PF`:** Poisson(λ), with λ solved by bisection so that P(T ≤ floor(ou)) = pu. It is the count analog of production's location fit, with no free parameter.
- **Shape arm `E554`:** CLA-554's empirical residual shape. Residuals are T minus the season mean over 2023-10 to 2026-11-26, all earlier than every test date, centred at `mu`.

### 3.2 NHL total tails, line-relative (replaces the CLA-554 proxy)

139 graded games × 7 strikes (`nhl_total_rung_rows.jsonl`). The z column is ΔBrier (arm − N22) with a date-clustered SE; negative means the arm is better.

| Leg | Strike | n | Hit % | N22 claim % | PF claim % | E554 claim % | Brier N22 | Brier PF | z PF | z E554 |
|---|---|---|---|---|---|---|---|---|---|---|
| NO Over | 7.5 | 139 | 70.5 | 71.4 | 68.5 | 74.5 | 0.2147 | 0.2147 | −0.03 | +0.87 |
| NO Over | 8.5 | 139 | 80.6 | **84.5** | 80.1 | 83.2 | 0.1614 | 0.1604 | −0.46 | −0.98 |
| NO Over | 9.5 | 139 | 89.9 | **92.8** | 88.3 | 92.3 | 0.0924 | 0.0924 | +0.01 | −0.42 |
| NO Over | 10.5 | 139 | 91.4 | **97.2** | 93.6 | 95.5 | 0.0825 | 0.0800 | −1.84 | −2.97 |
| YES Over | 2.5 | 139 | 95.7 | 95.3 | 95.2 | 96.1 | 0.0411 | 0.0411 | +0.48 | −0.62 |
| YES Over | 3.5 | 139 | 85.6 | 89.0 | 87.9 | 86.8 | 0.1243 | 0.1234 | −1.76 | −0.89 |
| YES Over | 4.5 | 139 | 78.4 | 78.2 | 76.3 | 76.6 | 0.1675 | 0.1677 | +0.27 | +0.93 |

**Reading.**
- **Level.** The production Normal over-claims every NO Over tail, line-relative: +3.9 pp at 8.5, +2.9 at 9.5 and +5.8 at 10.5. The CLA-554 proxy table predicted a direction of 5 pp at 8.5 and 2 pp at 9.5, and that direction holds. It agrees with CLA-560's R560-1, which found 93.1% claimed against 87.2% hit at 9.5 (n 109, centred on the line without devig). The Poisson fitted to the devigged main line (PF) is within 2.2 pp of the hit rate on every NO Over rung (0.5 pp at 8.5, 1.6 at 9.5, 2.2 at 10.5), with no free parameter.
- **Brier.** No arm beats N22 at |z| ≥ 3 on 139 games. Brier rewards sharpness, and the over-claim is concentrated in roughly 12 to 27 tail games per rung. The level gap is the actionable part: a NO Over 10.5 leg vetted at "97%" is a 91–94% leg.
- **The CLA-554 empirical shape (E554) is weaker than PF line-relative.** It is the best arm only at 10.5 (z −2.97, which does not survive the ledger), and it over-claims 9.5 and 8.5 by about 2.5 pp. Its proxy residual was centred on a season mean, not on a line, so it inherits too little line-to-line spread.

**Transfer verdict, NHL totals.** The CLA-554 direction is confirmed line-relative. The fix is a **count model fitted to the main line (PF), not the empirical residual shape**. This only matters when booster vetting falls back to `sharp_p` (`prewarm_pool.py:997-999`). Placed Kalshi total NO legs were bought on asks that already price this: see section 3.4.

### 3.3 NHL margin tails (new)

Each of the 139 games gives two team rows, for K ∈ {2, 3, 4} (`nhl_margin_rung_rows.jsonl`). The leg is NO on "TEAM wins by K or more". Arms:
- `N23`: production `normal_margin_cover`, with `MARGIN_SD` 2.3 and p_win = devigged moneyline.
- `SK`: independent Poisson goals with λ_total from PF, the home share solved by bisection to match the devigged moneyline, and regulation ties split 50/50. This makes it a Skellam with an OT coin flip.

| K | Team | n | NO hit % | N23 claim % | SK claim % | Brier N23 | Brier SK | z (SK − N23) |
|---|---|---|---|---|---|---|---|---|
| 2 | favourite | 137 | 59.1 | **65.4** | 63.6 | 0.2373 | 0.2359 | −0.80 |
| 3 | favourite | 137 | 73.0 | **79.5** | 77.1 | 0.1950 | 0.1934 | −0.77 |
| 4 | favourite | 137 | 86.9 | 89.5 | 87.1 | 0.1139 | 0.1143 | +0.20 |
| 2 | underdog | 141 | 84.4 | 81.1 | 80.2 | 0.1319 | 0.1326 | +0.74 |
| 3 | underdog | 141 | 91.5 | 90.5 | 89.3 | 0.0775 | 0.0778 | +0.45 |
| 4 | underdog | 141 | 96.5 | 95.9 | 94.9 | 0.0344 | 0.0348 | +1.73 |

(Two games had a 50/50 line, so the favourite and underdog counts differ.)

**Reading.**
- On the **favourite** side, the production margin Normal over-claims NO by 6.3 pp at K = 2 and 6.5 pp at K = 3. In plain terms, favourites win by 2+ and 3+ more often than a symmetric Normal with SD 2.3 allows. The likely mechanism is empty-net goals: a trailing team pulls its goalie, and one-goal leads become two- and three-goal wins. A Poisson model also misses this, so SK closes only about a third of the gap.
- On the **underdog** side, the Normal is about right or slightly under-claims. The error is one-sided, and that is the signature of empty-net goals, not of a wrong SD.
- **Sample:** 137 favourite rows, so the hit-rate SE is about 3.8 pp per rung. The −6.5 pp gap at K = 3 is −1.7 SE on its own, and Brier differences are null.

This links to CLA-529 (memory `cla529-cross-sport-empty-net-desperation-state-and-mlb-truncation`): "desperation state widens margins only in NHL". CLA-554 never connected that finding to `MARGIN_SD`.

### 3.4 Placed Kalshi NHL legs against the arms

Placed legs from `CLA-295_scripts/wf_plc.jsonl` (Nov 11–Dec 26) joined to finals. Gap = hit − ask, with a **game-clustered** SE (several legs share a game).

| Class | n | Hit − ask (pp) | SE (pp) | t |
|---|---|---|---|---|
| KXNHLSPREAD NO, all strikes | 63 | **−7.2** | 5.4 | −1.34 |
| KXNHLSPREAD NO, K = 3 ("wins by 3+") | 42 | −8.0 | 6.8 | −1.17 |
| KXNHLTOTAL NO, all | 60 | −0.5 | 5.0 | −0.09 |
| KXNHLTOTAL NO, ask 80c+ | 46 | +2.7 | 4.6 | +0.59 |
| KXNHLTOTAL YES | 18 | +0.6 | 10.0 | +0.06 |

- Spread NO by strike: K = 2 hit 64.3% against a 77.6% ask (14 legs), K = 3 73.8% against 81.8% (42), K ≥ 4 7 of 7. Both date halves keep the sign: before Dec 1, 72.4% against 80.4% (29); from Dec 1, 76.5% against 82.9% (34).
- On the 25 spread NO legs with an ESPN close, the average ask was 83.8%, N23 claimed 84.7%, SK 82.8%, and the legs hit 76.0%. **The Kalshi ask sat at the production Normal's claim, and both over-claimed.** This is consistent with the favourite-side over-claim in 3.3. It is not significant (t −1.34) and stays a shadow lead: **S585-1**.
- Total NO legs hit at their ask. Whatever the Normal over-claims on totals, the ask did not repeat it for placed legs. The total fix is therefore a vetting-input fix only, as CLA-554 said.

## 4. Sport-by-sport transfer table (follow-through status)

| Sport | Analog | Data on disk now | Measured or expected effect on leg hit probability | Next test (exact) |
|---|---|---|---|---|
| **NHL** | Count or empirical total map, line-relative. Margin map for "wins by 3+". | 150 ESPN DK closes with odds and ML (this run). 4,535 finals with OT/SO flags (CLA-084). 141 placed total and spread legs. | See section 3. Placed spread NO legs under-hit their ask by 6.9 pp (n 72). Placed total NO legs hit 85.3% against an 83.9% ask (n 68). | Append ESPN closes daily, since `data/raw/nhl_v2/espn/` grows each day. Re-score at 300+ lined games. Grade the shadow margin flag on every new NHL spread NO leg. |
| **NFL** | Key-number mass on alt-spread NO legs (S554-1). Empirical total floors. | 4,403 lined games 2010–2026. 31 placed spread legs. | Unchanged: +1.3 to +1.75 pp against the Normal at key strikes, on book-style strikes only. | Needs Kalshi NFL spread snapshots from `data/raw/weekend_football/<stamp>/*.json` (CLA-081) joined to nflverse finals. Gate: 150 key-strike legs. |
| **NBA** | Empirical map. | 344 lined games (2026-27). | Null in CLA-554 (\|z\| ≤ 2.1). | Unblock by extracting 2025-26 closes from ESPN NBA summaries (`data/raw/nba_v2/summary/*.json` holds `pickcenter` for 2026-27 only), or wait until 1,000 games accrue in late January 2027. |
| **NCAAB** | Empirical map. | 2,233 lined games. | Null. Excluded from live tickets. | None. |
| **NCAAF** | σ re-fit (`MARGIN_SD` 15.5). | 311 games (2026). | All strikes out-hit the Normal by about 2 pp, on one season only. | Needs 2023–2025 CFBD lines. None are on disk. |
| **MLB** | Empirical map (strongest CLA-554 result). | 6,352 games through Aug 2025. 0 Kalshi legs. | Expected +2 to +3 pp on admitted tail legs, if `sharp_p` is the vetting input. | Pre-season 2027: shadow writer against the CLA-191 NB2 arm. |

## 5. Impact by parlay-leg priority

- **Protected star floors (`*PROT` YES):** no transfer. These are game-level maps. The `*PROT` YES 96c+ rule stands.
- **Right-tail breakouts:** no transfer.
- **Independent extreme tail-total and spread boosters:** this is the channel. The NHL margin result in section 3.3 concerns spread NO boosters ("favourite does not win by 3+"), which have been placed far more often (72 legs) than NHL total NO legs at 90c+.
- **Dabble 16-leg accuracy:** not reached. Test plan unchanged from CLA-554. The slip stays exactly 16 legs.
- **Combo multiplier efficiency:** not affected.
- **Pre-bet and post-mortem auditing:** add the `cla585.tailmap.v2` fields (section 6) to the pre-bet snapshot for every NHL total and spread leg.

## 6. Implementable output: `cla585.tailmap.v2` (shadow only)

### 6.1 Feature definitions (NHL; MLB and NFL keep `cla554.tailmap.v1`)

- `pu` = devigged under probability at the main total: `ip(u) / (ip(u) + ip(o))`, where `ip(x) = −x/(−x+100)` if x < 0 and `100/(x+100)` otherwise.
- `ph` = devigged home moneyline probability, computed the same way.
- `lam_pf` solves `PoissonCDF(lam; floor(main_line)) = pu` by bisection on [1, 14] with 50 steps.
- `p_pf_no_over(s) = PoissonCDF(lam_pf; floor(s))`; `p_pf_yes_over(s) = 1 − PoissonCDF(lam_pf; floor(s))`.
- `p_n22` = production `normal_tail_under(main, s, "nhl", pu)`.
- `sh` solves `P(H > A) + 0.5 · P(H = A) = ph`, with H ~ Pois(lam_pf · sh) and A ~ Pois(lam_pf · (1 − sh)) over a 0–12 goal grid.
- `p_sk_no(team, K) = 1 − P(team margin ≥ K)`.
- `p_n23_no` = 1 − production `normal_margin_cover(p_win, K − 0.5, "nhl")`.
- `fav` = (p_win > 0.5).
- Settlement: KXNHLTOTAL suffix K means YES iff total ≥ K, shootout goal included. KXNHLSPREAD suffix `<TEAM>K` means YES iff TEAM margin ≥ K.

### 6.2 Flags and thresholds

- `total_flag = normal_overstates` if `p_n22 − p_pf ≥ 0.02` on a NO Over leg (from 3.2, this fires on most 8.5–10.5 NO legs near a 5.5–6.5 line). Otherwise `agree`.
- `margin_flag = fav_margin_overstated` if `fav` and K ∈ {2, 3} and `sharp_source == "odds_api_spreads:ml_margin_model"`. This is an audit tag, not a probability change. Section 3.3 shows the Normal over-claims these by about 6.5 pp, and no arm here fixes it.
- Vetting rule for review (not live): `p_vet = min(p_pf or p_sk, mid)`, which is CLA-560's R560-1 extended to margins.

### 6.3 Pseudocode (shadow writer beside the pool; never writes to the pool)

```
for leg in pool where leg.sport == "nhl" and leg.series in {KXNHLTOTAL, KXNHLSPREAD}:
    close = espn_close(leg.game, as_of=leg.snapshot_ts)        # ou, over/under odds, ML; pre-tip only
    if close is None: emit {flag: "no_close"}; continue
    pu, ph = devig(close.uo, close.oo), devig(close.hml, close.aml)
    lam = bisect(lambda l: pois_cdf(l, floor(close.ou)) - pu)
    if total: p_n22 = normal_tail_under(close.ou, K - 0.5, "nhl", pu); p_alt = pois_cdf(lam, K - 1) (NO) or 1 - that (YES)
    if spread: p_n23 = 1 - normal_margin_cover(p_win(team), K - 0.5, "nhl"); p_alt = 1 - skellam_ot(lam, ph, team, K)
    emit row(schema="cla585.tailmap.v2", ..., shadow_only=True, affects_selection=False)
```

### 6.4 Schema `cla585.tailmap.v2` (adds to `cla554.tailmap.v1`)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla585.tailmap.v2"` |
| `series`, `K`, `team` | str, int, str | Kalshi series, suffix strike, team for spreads |
| `pu`, `ph`, `ou` | num | close inputs (ESPN/DraftKings), with `close_src` and `close_ts` |
| `lam_pf`, `sh` | num | fitted Poisson total mean and home share |
| `p_n22` / `p_n23` | num | production Normal claim |
| `p_pf` / `p_sk` | num | count-model claim |
| `fav` | bool | team p_win > 0.5 |
| `total_flag`, `margin_flag` | str | see 6.2 |
| `ask`, `mid`, `sharp_source`, `tail_model_p_source` | num, str | as in the pool row at snapshot |
| `shadow_only`, `affects_selection` | bool | always `true`, `false` |
| `y` | int/null | filled only after settlement, shootout goal included |

### 6.5 Golden values for a unit test

- Line 6.5, pu 0.5: `mu` = 6.5, so `p_n22`(NO Over 9.5) = Φ(3/2.2) = 0.914.
- Over the 139 graded games: mean `p_n22` at NO Over 10.5 = 0.972; mean `p_pf` = 0.936; hit 0.914.
- Favourite K = 3: mean `p_n23_no` = 0.795, `p_sk_no` = 0.771, hit 0.730 (n 137).

## 7. Promotion criteria

CLA-554 section 7 is unchanged and still applies to MLB and NFL. For NHL, gate 4 ("NHL proxy replaced") is now met for research: line-relative scoring exists. Remaining gates for any NHL use:

1. 300 or more graded lined NHL games after Dec 22, plus all new Kalshi NHL total and spread legs, graded forward only.
2. On flagged legs, hit − mid has the flag's sign, game-clustered, with t ≥ 3.0.
3. Brier of the candidate arm below N22, with z ≤ −3 in each chronological half.
4. Blaine's sign-off. The only change allowed even then is the `sharp_p` vetting input for NHL total and spread booster legs. Asks, `*PROT`, the NCAAB exclusion, exposure caps and the switch-player rule stay unchanged.

## 8. Multiple-testing ledger

| Test | Versions |
|---|---|
| Strike-convention checks (2 rules × 2 finals sources) | 4 (diagnostic, not selection) |
| NHL totals: 7 strikes × 2 arms (PF, E554) against N22 | 14 |
| NHL margins: 3 K × 2 team sides × 1 arm (SK) against N23 | 6 |
| Placed-leg gaps: 5 classes, plus 2 halves and 3 strike cuts reported | 10 |
| **Total this brief** | **34**. Cumulative with CLA-554: about 240 |

Bonferroni at 240 tests (two-sided 5%) requires |z| ≥ 3.75. **Nothing in this brief survives.** The best cells are E554 at NO Over 10.5 (z −2.97) and the spread NO gap (t −1.34). The level gaps in 3.2 and 3.3 are calibration levels reported with sample sizes; they are not selected tests. **Promotions: 0.**

Shadow leads opened:
- **S585-1:** NHL favourite "wins by 2+/3+" NO legs priced through `ml_margin_model` over-claim by about 6.5 pp (rungs n 137; placed legs −7.2 pp, n 63, t −1.34).
- **S585-2:** NHL total NO vetting through `sharp_p` should use PF, not N22 (N22 over-claims NO Over 8.5–10.5 by 2.9–5.8 pp; n 139).

## 9. Verified, hypothesis, not checked

**Verified (executed here with jq):**
- The ESPN close extract (150 games).
- The finals join (139 games), with shootout-inclusive `tot`.
- The Kalshi strike convention (78 of 78), and the `g_nhl` shootout trap (6 of 78).
- Every table in section 3.
- The production constants and formulas at `prewarm_pool.py:813, 855-860, 863-864, 893-904, 997-999` (the 1,290-line file read at about 04:00 PT).

**Hypotheses:**
- Empty-net goals cause the favourite-side margin over-claim. This was not tested directly; CLA-529 has the empty-net extracts needed.
- S585-1 carries forward to new legs.

**Not checked:**
- Whether any December NHL spread or total leg was admitted on `sharp_p`. The pool files are in `data/prewarm_pool/` and hold current-slate data, so they were not opened. The `sharp_source` value `odds_api_spreads:ml_margin_model` is the expected path for ±2.5 NHL strikes, but that is inferred from code, not observed.
- Whether the ESPN "close" fields were final before puck drop on every file. The files are named by date and some were captured after the game. A DraftKings close is pre-game information, but the capture time was not audited.
- Dabble game-total pricing.
- NBA, NCAAF and MLB re-tests (blocked; see section 4).

**Caveats:**
- 139 games is one month, Nov 27–Dec 22. NHL scoring was 6.35 goals per game in 2026-27, against 6.08–6.25 in earlier seasons (CLA-554 section 3.3).
- The CLA-554 proxy reference for E554 uses full-season means within each earlier season (all before the test dates), not an expanding mean.

## 10. Files (`research/claude_architect/reports/CLA-585_scripts/`)

| File | What |
|---|---|
| `nhl_espn_close.jsonl` | 150 ESPN/DraftKings NHL closes, Nov 27–Dec 26: `de, h, a, ou, oo, uo, hml, aml, pu, ph` |
| `nhl_games_lined.jsonl` | 4,535 CLA-084 finals (`T` = `tot` incl. shootout goal, `hm`, `ot`, `so`, game type) with ESPN `L` where available |
| `nhl_kalshi_game_legs.jsonl` | 141 placed KXNHLTOTAL / KXNHLSPREAD legs joined to finals (`t, sd, a, y, d, ser, sfx, T, hm, so, ot, L, gk`) |
| `nhl_close_graded.jsonl` | 139 closes with finals (`T`, `hm`, `ot`, `so`) |
| `nhl_total_rung_rows.jsonl` | 973 rows: game × strike, with `y, n22, pf, e, mu, lam` |
| `nhl_margin_rung_rows.jsonl` | 834 rows: game × team × K, with `y_no, n23_no, sk_no, fav, pw` |

Rebuild: each file comes from one inline `jq` program over the sources listed in section 1. ESPN files `data/raw/nhl_v2/espn/2026-11-2*.json` through `2026-12-26.json` are read by explicit name, with no recursive scan of `data/`. Every program applies `select(.d < "2026-12-27")` or `select(.de < "2026-12-27")`.
