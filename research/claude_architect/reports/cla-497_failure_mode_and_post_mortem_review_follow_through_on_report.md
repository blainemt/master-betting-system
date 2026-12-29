# CLA-497: Follow-through on CLA-446, the failure-mode and post-mortem review of barrel % and pull-air-ball % against park and wind (catalog row MLB-03)

Claude Architect, Worker 6. Written 2026-12-27, 11:43 PM to about midnight PT. Research only: no bets, no RFQs, no production edits, no SQLite database opened, no commit, no push. Every program body as run is in `research/claude_architect/reports/CLA-497_scripts/README.md`. The one new extract is `CLA-497_scripts/g497_rescued_ath.jsonl`. `python3` needed approval in this runner, so all analysis ran as inline `jq`. The Python in §8 is a specification and was not executed.

CLA-446 is the fourth MLB-03 brief, after CLA-167, CLA-257 and CLA-352. It ended with three open items:
1. fix the `g352.jsonl` join, which lacks Sutter Health Park and stops at 2025-08-16;
2. check whether its Panel K park cells are more than multiplicity;
3. add MLB context to the post-mortem tagger.

This brief closes the first two with data and gives a tested spec for the third.

---

## 0. Verdict

1. **The placed record has not changed.** It is still one MLB ticket: 2026-09-23, 9 YES moneyline legs, $0.9945 stake, 6 of 9 hit, lost as priced. No MLB leg appears in any December ledger. The MLB season is over, so no new MLB evidence can arrive before 2027 spring training. Barrel %, pull-air %, park and wind still explain none of our realised losses. The fix that would have raised that ticket's hit rate is the existing construction rule set (85%+ legs, Protected, 2–4 legs; 77.9% for a 3-leg ticket of 92% legs, against 0.94%).
2. **The root cause of CLA-446's "missing Sutter Health Park" defect is wider than CLA-446 thought.** SBR labels every 2025 Athletics game, home *and* away, with game type `"Unknown"`, and the CLA-046 clean step keeps only `gt == "R"`. So **every 2025 Athletics game is missing**, not just the Sacramento home games: 124 regular-season games through Aug 16, or 7.0% of the 2025 panel. The same mechanism removed **154 games in 2021, nearly all of them Cleveland's** (the rename year). The rule: SBR marks a team "Unknown" in any season when its identity changes. Every MLB total study built on `sbr_clean.jsonl` inherits the gap: CLA-086, 121, 166 (totals), 167, 257, 352, 446 and Freebuff FBQ-801.
3. **I rebuilt the missing games** by joining the Stats API schedule (which has the true game type, weather and score) to the raw SBR closes. 124 of 125 joined (99.2%), and the wind parse reproduces `g352.jsonl` on all 6,352 existing games. **Nothing flips.**
   - The CLA-352 distance thresholds move by at most 0.07 points (NO Over close + 8 in 2025: 94.48% → 94.53%).
   - The CLA-446 walk-forward of the six rules that 2024 switched on goes from **+5.3 hits on 857 flagged legs to +4.8 on 934**.
   - The wind-out ceiling shortfall shrinks (C8 out10 in 2025: −2.6 → −1.7 points against M0). Promotion would now take about **19 seasons** of flagged games, up from 12.
4. **Sutter Health Park, measured for the first time, is the reverse of the worry.** Its 62 home games had a 9.78 mean close and a 10.13 mean final, and NO Over close + 8 went **61 for 62 (98.4% against 94.4% M0; independent-null z 1.37)**. Twenty of those 62 games carried the wind-out ≥ 10 mph label, and all 20 ceilings hit. A Sutter veto would have cost 2.3 hits. A Sutter booster preference is one post-hoc park on 62 games. Neither is proposed.
5. **CLA-446's 2026 park cells for strikeout ladders do not survive a select-then-test split.**
   - Some cells do repeat across halves: Coors YES K floors at 90c+ went 15 of 15 and then 32 of 32; Coors NO K ceilings ran −5.7 then −4.9 points; the Sacramento right tail was 2 of 19 in each half.
   - Across all 144 park × class cells with enough legs, though, the 21 cells picked on the first half (|z| ≥ 1.5) kept their sign in only **8 of 21** in the second half. Their signed second-half excess was **−2.2 points**, and the H1/H2 z correlation is **−0.06**. Only 65 of 144 cells (45%) kept their sign at all.
   - Park cells mean-revert, so the Coors and Sacramento repeats are what 144 coin flips produce. **No park rule.**
6. **One class-wide result keeps holding:** NO strikeout ceilings at 90c+ fall short of the mid in both halves (−1.0 and −1.1 points; independent-null z −2.2 and −2.1) and in 6 of 7 months. This is not a park effect. It is more support for the existing ban on player NO ceilings.
7. **Deliverable:** a closing-line **coverage lint**, run here, with a rescue rule. It would have caught the Athletics gap before seven studies used the panel. It also flags four more 2025 team-seasons under 90% coverage. One of them is Coors, where the run-line filter removes the 16 most extreme Coors games of 2023–2025 (mean close 11.7, against 10.85 for the Coors games kept). There is also a v1.1 update to the CLA-446 post-mortem tag schema. Both are research-side and LOG_ONLY. **Nothing is proposed for live use.**

---

## 1. What changed since CLA-446

| Check | Result |
|---|---|
| `data/real_kalshi_combos.jsonl` (modified 2026-12-27 21:19) | Still one row containing `KXMLB`: the 2026-09-23 ticket `KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46`, 9 legs |
| `research/loss_autopsy/counterfactuals_all.jsonl` | Unchanged since 2026-12-26 17:53. The three MLB misses still carry only `unmodeled` |
| 2026 MLB weather, 2026 Kalshi MLB total ladders | Not on disk. A search of `research/` for total, home-run and total-base series files and for a 2026 schedule found only design notes (FBQ-801, FBQ-833) |
| Pitch-level Statcast | Still one day (2025-07-04). The batter-side barrel × pull × wind test stays blocked |
| Freebuff FBQ-801 (MLB extreme total and run-line vetoes) | `INCONCLUSIVE`, no price gate. It uses the same 6,352-game `sbr_clean` join (2025 = 1,649), so it carries the same Athletics gap |

So the only new evidence available is a repair of the existing panels plus a stronger test of CLA-446's own cells. That is what this brief does.

---

## 2. Root cause of the coverage defect

### 2.1 The mechanism

`CLA-046_scripts/sbr_games.jsonl` is the unfiltered per-game SBR extract. By season:

| Season | `gt = "R"` | `gt = "Unknown"` | Unknown involving one team | Unknown date range |
|---|---:|---:|---|---|
| 2021 | 2,196 | 154 | Cleveland: 75 home, 79 away | 04-01 to 10-03 |
| 2022 | 2,361 | 0 | — | — |
| 2023 | 2,389 | 0 | — | — |
| 2024 | 2,397 | 1 | (one 03-26 exhibition) | — |
| 2025 | 1,697 | 157 | Athletics: 76 home, 79 away (155) | 02-22 to 08-16 |

2021 is Cleveland's last season as the Indians before the rename. 2025 is the Athletics' first season as "Athletics" in Sacramento. SBR's game-type field fails in exactly the seasons when a team's identity changes. The CLA-046 clean step (`select(.gt=="R" and (.st|startswith("Final")))`) then drops every game that team played. Of the 155 Athletics rows in 2025, 30 are spring training (before 03-27) and 9 have a null total, so the "Unknown" label cannot just be trusted either: the game type has to come from the schedule.

**The 2025-08-16 end is a separate issue.** It is the last date in the SBR scrape for every team, and nothing on disk extends it (`data/odds_hist.db` holds no MLB rows according to FBQ-801's audit, and this brief opens no SQLite file).

### 2.2 Downstream reach

| Study | Uses | 2025 games | Effect |
|---|---|---:|---|
| CLA-086 `mlb_feat.jsonl`, CLA-121 `feat.jsonl` | `sbr_clean` | 1,649 | No Athletics; no Sutter Health Park |
| CLA-166 `results_totals.json` | same | 1,636 | same |
| CLA-167, CLA-257 (wind) | wind files have all 81 Sutter games, but their total legs come from the CLA-121 join | 1,649 | same |
| CLA-352 `g352.jsonl`, CLA-446 Panel T | CLA-121 | 1,649 | same |
| FBQ-801 | `sbr_clean` | 1,649 | same |
| CLA-046 itself (2021 season) | `sbr_clean` | — | No 2021 Cleveland games |

### 2.3 The rescue

The 2025 Stats API schedule (`fbq530_work/raw/sched_2025.json`, via the CLA-063 extract `games_pp.jsonl`) is joined to the raw SBR rows on date | home code | home runs | away runs, with SBR codes mapped CHW → CWS and WAS → WSH. Then:
- the CLA-046 `bad` filter is applied unchanged: run line ±1.5, moneyline move ≤ 12 points, total move < 2, close between 5 and 14.5;
- M0 is computed from the **CLA-121 fold-2025 coefficients** (fit on 2023–2024 only), as `g352.jsonl` does.

Checks:
- **Parse parity:** the same weather parse run on all 6,352 existing `g352` games differs on 15 games, and all 15 are roofed games where `g352` sets signed wind to 0. The rescue copies that rule.
- **Join rate:** 124 of 125 Athletics schedule games from 03-27 to 08-16 joined (99.2%). That is 62 at Sutter Health Park and 62 away at 19 parks.
- **2024 rows reproduce CLA-446 §3.1 exactly**, for example C7 out10 at 271 / 90.04 / 92.71 / z −1.35.

| Rescued games | n |
|---|---:|
| Total | 124 |
| At Sutter Health Park | 62 (wind out ≥ 10: 20, out < 10: 20, calm/cross: 21, in ≥ 10: 1; mean 78.9 °F) |
| Away | 62 (23 under a roof) |

---

## 3. Panel T re-run on the fixed panel (MLB tail totals, 2024–2025)

Leg definitions are those of CLA-352 and CLA-446:
- **Ck** = NO Over floor(close + k) + 0.5, the ceiling leg;
- **Fk** = YES Over floor(close − k) + 0.5, the floor leg.

The leg probability is M0 (market-only and walk-forward). z is date-clustered. These are model-priced proxy legs, not Kalshi quotes.

### 3.1 2025 flag cells before and after the fix (2024 is unchanged)

| Rule | 2025 `g352` only: n / hit / M0 / z | 2025 fixed: n / hit / M0 / z |
|---|---|---|
| C7 out10 | 188 / 90.96 / 92.40 / −0.75 | 212 / 91.04 / 92.35 / −0.73 |
| C8 out10 | 188 / 92.02 / 94.66 / −1.42 | 212 / 92.92 / 94.63 / −1.03 |
| C9 out10 | 188 / 95.21 / 96.28 / −0.71 | 212 / 95.75 / 96.26 / −0.38 |
| C8 any wind out | 530 / 93.77 / 94.66 / −0.91 | 582 / 93.99 / 94.64 / −0.71 |
| C8 out10 outside Bay parks | 156 / 91.03 / 94.52 / −1.64 | 180 / 92.22 / 94.50 / −1.22 |
| C8 Oracle + Coliseum | 57 / 94.74 / 95.21 / −0.16 | 60 / 95.00 / 95.22 / −0.08 |
| C8 roof | 262 / 96.18 / 94.84 / +1.05 | 285 / 95.79 / 94.85 / +0.76 |
| C8 hot (≥ 85 °F, open air) | 245 / 92.65 / 94.32 / −1.02 | 269 / 93.31 / 94.30 / −0.67 |
| C8 Coors | 47 / 89.36 / 93.45 / −0.92 | 50 / 90.00 / 93.49 / −0.83 |
| F6 in10 | 82 / 89.02 / 95.66 / −1.94 | 87 / 89.66 / 95.59 / −1.83 |
| F5 in10 | 82 / 84.15 / 91.50 / −1.89 | 87 / 85.06 / 91.37 / −1.71 |
| F6 hot | 245 / 93.06 / 93.90 / — | 269 / 93.31 / 93.68 / −0.24 |
| F6 Coors | 47 / 87.23 / 88.50 / −0.26 | 50 / 88.00 / 88.78 / −0.17 |

Every wind-out, heat and Coors shortfall shrinks once the Athletics' games are back. The largest single cause is Sutter Health Park: 20 wind-out-10 games, all ceilings hit. The wind-in floor cell (F6 in10) is the only one near |z| = 2. It flipped sign from 2024 (+0.82), as CLA-446 found.

### 3.2 CLA-352 distance thresholds (2025, all games)

| Leg | `g352` hit / M0 (n 1,649) | Fixed hit / M0 (n 1,773) | Rescued only: hit (misses of 124) |
|---|---|---|---|
| C7 | 92.60 / 92.58 | 92.55 / 92.55 | 91.94 (10) |
| C8 | 94.48 / 94.79 | 94.53 / 94.77 | 95.16 (6) |
| C9 | 95.94 / 96.37 | 96.00 / 96.36 | 96.77 (4) |
| F5 | 88.96 / 90.34 | 88.89 / 90.15 | 87.90 (15) |
| F6 | 94.24 / 95.02 | 94.25 / 94.91 | 94.35 (7) |

The CLA-352 starting configuration (NO Over at close + 9 for 96%, close + 8 for 94.5%, YES Over needs k ≥ 6) stands unchanged.

### 3.3 Two-sided counterfactuals, pooled 2024–2025, fixed panel

"Net" is the flagged count × (unflagged hit − flagged hit): the hits gained by swapping each flagged leg for an unflagged one of the same class, which is the switch-game analogue of the switch-player rule.

| Rule (veto) | Flagged legs | Misses avoided | Winners passed | Net hits | Per 1,000 pool legs | z (date) | z (independent) |
|---|---:|---:|---:|---:|---:|---:|---:|
| C7 out10 | 483 | 46 | 437 | +10.8 | +2.62 | −1.52 | −1.74 |
| C8 out10 | 483 | 32 | 451 | +7.3 | +1.77 | −1.21 | −1.26 |
| C9 out10 | 483 | 20 | 463 | +2.6 | +0.63 | −0.37 | −0.38 |
| C8 out10, not Bay, not Sutter | 345 | 25 | 320 | +7.4 | +1.78 | −1.29 | −1.40 |
| C8 hot | 550 | 37 | 513 | +9.1 | +2.21 | −0.98 | −1.06 |
| C8 Sutter | 62 | 1 | 61 | **−2.3** | −0.56 | +2.39* | +1.37 |
| C9 Sutter | 62 | 1 | 61 | −1.3 | −0.31 | +1.42 | +0.93 |

\* The date-clustered z overstates a cell where nearly every leg hit (CLA-446 trap). Quote the independent-null figure.

**Walk-forward (rules picked on 2024, applied to 2025).**

| Rule switched on by 2024 | `g352` only: 2025 legs / net | Fixed: 2025 legs / net |
|---|---|---|
| C7 out10 | 188 / +3.49 | 212 / +3.65 |
| C8 Bay parks | 57 / −0.15 | 60 / −0.29 |
| C8 roof | 262 / −5.30 | 285 / −4.28 |
| C8 hot | 245 / +5.26 | 269 / +3.87 |
| F6 Coors | 47 / +3.39 | 50 / +3.21 |
| F6 Wrigley | 58 / −1.39 | 58 / −1.38 |
| **Total** | **857 / +5.30** | **934 / +4.78** |

That is about 0.5 hits per 100 flagged legs, and two of the six rules still lose.

**Ticket impact if the best ceiling veto were on (C8 out10, in-sample).** It touches 11.7% of C8 legs and lifts each replaced leg by 1.5 points, so the average leg gains 0.18 points. A 3-leg ticket of 94.9% legs (85.5%) gains about 0.5 points. The walk-forward did not switch this rule on.

**Sample size for promotion.** The fixed C8 out10 gap against M0 is −1.29 points at p ≈ 0.93 (per-leg SD 0.255). A forward t of 3 needs (3 × 0.255 / 0.0129)² ≈ 3,500 legs, or about 4,600 with a game design effect of 1.3. At about 240 wind-out-10 games a season, that is **about 19 seasons**, against CLA-446's 12 on the incomplete panel.

### 3.4 Sutter Health Park, first measurement (2025, 62 home games)

| Leg | Sutter hit / M0 | Misses | z (independent) | Close-band-matched control, non-Sutter: hit / M0 (1,305 legs) | Sutter wind-out-10 (20 games): hit / M0 |
|---|---|---:|---:|---|---|
| C7 | 95.16 / 92.03 | 3 | +0.91 | 90.47 / 91.83 | 95.0 / 92.0 |
| C8 | 98.39 / 94.40 | 1 | +1.37 | 91.40 / 94.25 | 100 / 94.4 |
| C9 | 98.39 / 96.10 | 1 | +0.93 | 93.91 / 95.99 | 100 / 96.1 |
| F5 | 91.94 / 85.07 | 5 | +1.53 | 84.38 / 83.95 | 95.0 / 84.2 |
| F6 | 95.16 / 92.08 | 3 | +0.90 | 90.96 / 91.41 | 100 / 91.6 |

Sutter's closes are high (35 of 62 at 10 or more; 21 at 9 to 9.5), so the control re-weights non-Sutter legs to that band mix. Three readings:
- **Both tails went Sutter's way.** Ceilings and floors hit more than M0 there: the scoring was higher on average (10.13 against a 9.78 close) but less dispersed than M0 expected at those closes.
- **The non-Sutter high-close control fell short of M0 in 2025** (C8 91.4% against 94.25%). §3.5 shows that this does not persist, so the Sutter-minus-control gap of about 7 points is mostly noise in the control.
- **The wind label at Sutter means nothing for carry so far.** All 20 wind-out-10 ceilings hit. The park's orientation is not on disk, so the "Out To" labels cannot be checked against field geometry.

**Bearing on the 2026-09-23 ticket.** The LAA leg lost 3–7 at Sutter. For a moneyline leg, a high-scoring, low-dispersion park says nothing about which side wins, and the ticket has no leg prices, so this cannot be scored. The classification stays **construction failure**.

### 3.5 Close band check (is M0 mis-centred at high closes?)

| Leg, band | 2024 n / hit / M0 / z | 2025 n / hit / M0 / z |
|---|---|---|
| C8, close 9–9.5 | 475 / 96.42 / 95.04 / +1.63 | 457 / 93.65 / 95.02 / −1.28 |
| C8, close ≥ 10 | 118 / 90.68 / 93.29 / −0.90 | 132 / 92.42 / 93.87 / −0.62 |
| C7, close ≥ 10 | 118 / 88.14 / 90.84 / −0.85 | 132 / 91.67 / 91.31 / +0.15 |
| C9, close ≥ 10 | 118 / 94.92 / 95.09 / −0.09 | 132 / 94.70 / 95.72 / −0.49 |
| F6, close ≤ 7.5 | 645 / 97.98 / 95.99 / **+3.69** | 406 / 96.55 / 96.98 / −0.47 |
| F6, close 8–8.5 | 1,106 / 96.56 / 94.53 / **+3.43** | 778 / 94.86 / 95.62 / −0.91 |

- High-close ceilings run slightly short in both seasons at close + 8 (about −2 points on 250 legs, combined z about −1.1), but not at + 7 or + 9. There is no stable band effect, so there is no close-band rung rule.
- The 2024 floor surplus at low closes (z about +3.5) disappears in 2025. That is the M0 season-centring trap CLA-167 documented, not a feature effect.

---

## 4. Panel K: are CLA-446's 2026 park cells real?

Data: `CLA-446_scripts/k_park_2026.jsonl`, 28,034 Kalshi strikeout rungs from 2026 with pre-game bid, ask and mid, outcome and home park. H1 = before 2026-07-01, H2 = after. Classes:
- **F90 / F85:** YES at ask ≥ 0.90 / 0.85–0.90;
- **C90 / C85:** NO at NO ask ≥ 0.90 / 0.85–0.90;
- **RT:** YES at rung ≥ 8 that is in neither band.

The leg probability is the mid.

### 4.1 The named cells, split by half

| Cell | H1: n (games) / hit / mid / z_ind | H2: n (games) / hit / mid / z_ind |
|---|---|---|
| Coors F90 | 15 (14) / **100** / 90.73 / +1.24 | 32 (23) / **100** / 91.13 / +1.77 |
| Coors C90 | 99 (39) / 87.88 / 93.55 / −2.31 | 85 (37) / 88.24 / 93.16 / −1.80 |
| Sacramento RT | 19 (13) / 10.53 / 24.55 / −1.45 | 19 (14) / 10.53 / 23.58 / −1.36 |
| Sacramento F85 | 20 (16) / 90.0 / 85.75 / +0.54 | 25 (23) / 76.0 / 86.42 / −1.52 |
| Sacramento C90 | 102 (40) / 96.08 / 93.30 / +1.13 | 91 (37) / 85.71 / 93.11 / −2.80 |
| All parks F90 | 946 / 92.71 / 91.43 / +1.40 | 1,126 / 91.65 / 91.46 / +0.23 |
| All parks RT | 920 / 27.28 / 26.91 / +0.26 | 1,053 / 28.68 / 27.52 / +0.87 |
| **All parks C90** | 2,962 / 92.37 / 93.36 / **−2.17** | 2,590 / 91.89 / 92.95 / **−2.10** |

Read alone, the Coors cells look persistent and directional: K floors under-priced and K ceilings over-priced at Coors, so the market over-shaded Coors strikeouts in both halves. The Sacramento right tail looks persistent the other way. The Sacramento ceilings flip.

### 4.2 The test that matters: select on H1, score on H2

| Statistic (144 park × class cells with ≥ 10 legs in each half) | Value |
|---|---:|
| Cells with H1 \|z_ind\| ≥ 1.5 | 21 |
| …of those, same sign in H2 | **8 of 21** |
| Mean H2 excess, signed by the H1 direction | **−2.19 points** (reversal) |
| Mean H2 z, signed by the H1 direction | −0.39 |
| All 144 cells: same sign in both halves | 65 (45%) |
| Correlation of H1 z with H2 z | **−0.06** |
| …by class: C85, C90, F85, F90, RT | −0.16, −0.15, −0.09, +0.01, +0.02 |

If park × class cells carried a stable mispricing, the H1-selected cells would keep their sign more than half the time and the correlation would be positive. Neither holds; strong H1 cells reverse on average. The Coors and Sacramento cells sit among the 65 cells that kept their sign by chance. (They were not in the selected 21: Coors F90 H1 z = +1.24, Sacramento RT H1 z = −1.45.) A park rule built from CLA-446's full-season table would have been chosen and validated on the same data. **Verdict: no park rule on strikeout ladders.** This matches CLA-446's wrong-signed as-of park factor (β < 0 in all five test months).

### 4.3 The class-wide NO-ceiling shortfall holds by month

C90 excess against the mid, by month (points): March −11.9 (76 legs), April −0.2, May −1.9, June +0.1, July −1.1, August −0.6, September −1.6. It is negative in 6 of 7 months and about −1.0 in each half. Player NO ceilings are already banned and the placer drops them, so nothing changes. Record this as the third independent 2026 confirmation (CLA-446, CLA-449 and this brief).

---

## 5. Data-integrity findings beyond the Athletics gap

The coverage lint (§7, run as README pass 10) counts closes in `sbr_clean` against schedule games through each season's last SBR date, team by team.

| Season | SBR end | Median team coverage | Team-seasons under 90% |
|---|---|---:|---|
| 2023 | 10-02 | 97.5% | none (lowest ATL 91.4%) |
| 2024 | 09-30 | 96.3% | none (lowest CWS 91.4%) |
| 2025 | 08-16 | 92.7% | **ATH 0% (0 of 125)**, COL 84.6%, CLE 87.0%, LAA 88.6%, TOR 89.5% |

**Coors is under-covered for a reason that matters to tail boosters.** Of the 2025 Colorado games dropped, 12 fail the CLA-046 run-line filter (consensus run line not ±1.5). From 2023 to 2025, that filter removed 48 regular-season games:
- the run lines were +2.5 (30 games), −2.5 (13), 3.5 (3), 5.5 (1) and 7.5 (1);
- **16 of the 48 were Coors home games, with a mean close of 11.72 and a mean final of 11.63.** The Coors games that `g352` keeps (2024–2025) average a 10.85 close and an 11.05 final.

The filter was meant to remove in-game contamination, but it also removes the most extreme Coors run environments. Whether a ±2.5 consensus line is an in-game price or a real pregame alternate line cannot be told from the extract. Every Coors tail-total cell so far (CLA-121, 167, 352, 446) is conditioned on the less extreme Coors games. With 16 games the direction of any bias is unknown, but it is a known hole at exactly the tail where boosters live.

**Lint false positive caught.** The first run of the lint left ARI → AZ and OAK → ATH out of the code map and flagged 2023 Arizona and Oakland at 0%. A coverage lint needs its own code-map unit test (§8).

---

## 6. Impact by priority lane

| Lane | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | No MLB `*PROT` leg ever placed. On 2026 strikeout floors, park cells do not survive select-then-test (§4.2). The all-park F90 surplus fades from +1.3 to +0.2 points between halves. | None. If MLB props return in 2027, rank by mid, keep `*PROT` mandatory, no park haircut or boost. |
| Right-tail breakouts | All-park K right tail sits at the mid in both halves. Sacramento 4 of 38 is one of 65 persisting cells. | Keep `MLB_PARK_ATH` as a log-only tag. Do not use it to drop legs. |
| Independent extreme tail-total boosters | Fixed panel: thresholds unchanged, wind/heat vetoes shrink, walk-forward +4.8 hits on 934 legs, promotion about 19 seasons away. Sutter ceilings 61 of 62. Coors extremes partly filtered out (§5). | Keep the CLA-352 wind-blind distances (close + 9 for 96%). No wind, heat, park or close-band rule. Any 2027 MLB booster study must pass the coverage lint first. |
| Dabble 16-leg accuracy | No MLB Dabble legs on disk. | If MLB is offered in 2027, slips stay at exactly 16 legs and rank by mid. No MLB-03 term. |
| Combo multiplier efficiency | The one MLB ticket was fair (0.94% fair against a 0.93c fill) and lost as priced. | Existing construction rules are enough. |
| Pre-bet and post-mortem auditing | The tagger still emits only `unmodeled` for MLB. The data layer under every MLB-03 study had a 7% team-shaped hole for a season. | Add the coverage lint (§7–§8) ahead of any MLB study, and the v1.1 tag fields (§9). Both are research-side and LOG_ONLY. |

---

## 7. Feature and check definitions

### 7.1 Closing-line coverage lint (research data gate)

For season `s`, team `t` and close source `C`:

- `end_s` = max date of `C` in season `s`
- `sched(s, t)` = Stats API regular-season games (`gameType == "R"`, final) involving `t`, with official date ≤ `end_s`
- `close(s, t)` = rows of `C` involving `t` in season `s`, after team-code mapping
- `cov(s, t) = close(s, t) / sched(s, t)`

| Flag | Rule |
|---|---|
| `COV_LOW` | cov < 0.90 |
| `COV_ZERO` | cov = 0 (identity or rename failure) |
| `GT_UNKNOWN` | the source game-type field is not `"R"` on ≥ 10 of `t`'s rows in season `s` while the schedule says `"R"` |
| `RL_FILTER_EXTREME` | the run-line filter drops ≥ 5 of `t`'s home games, with mean close ≥ 1 run above `t`'s kept home games |
| `SCRAPE_END` | `end_s` is more than 7 days before the schedule's last regular-season date |

Gate: a study may use `C` for season `s` only if no team-season has `COV_ZERO`, or the study states the exclusion in its first table. 2025 today: `COV_ZERO` (ATH), `COV_LOW` for 4 teams, `RL_FILTER_EXTREME` (COL), `SCRAPE_END` (Aug 16 against Sep 28).

### 7.2 Rescue rule

Never filter MLB games on the SBR game-type field. Take the game type from the schedule and join on (official date, home code, home runs, away runs). Map SBR codes before joining: CHW → CWS, WAS → WSH, ARI → AZ, OAK → ATH. Keep every other CLA-046 filter. Report the join rate per team-season (2025 Athletics: 124 of 125).

### 7.3 Park-cell persistence check (required before any park rule)

For any park × class rule, split the season chronologically into H1 and H2, select cells on H1 (|z_ind| ≥ 1.5, n ≥ 10 in each half) and report:
- the same-sign rate in H2;
- the signed H2 excess;
- the H1/H2 z correlation over all cells.

A park rule may proceed to paper testing only if the same-sign rate is ≥ 70% *and* the signed H2 excess points the same way as H1 with z ≥ 2. 2026 strikeout cells: 38%, −2.2 points. Fail.

---

## 8. Prototype Python (specification; not executed in this runner)

```python
"""cla497_close_coverage.py: research-side MLB closing-line coverage lint and rescue join.
LOG_ONLY. Reads JSON/JSONL extracts only; never opens a database."""
import json
from collections import Counter, defaultdict

SBR_TO_STATS = {"CHW": "CWS", "WAS": "WSH", "ARI": "AZ", "OAK": "ATH"}

def sbr_code(c):
    return SBR_TO_STATS.get(c, c)

def cla046_bad(r):
    return ((r.get("rl") is not None and abs(r["rl"]) != 1.5)
            or (r.get("mlc") is not None and r.get("mlo") is not None and abs(r["mlc"] - r["mlo"]) > 0.12)
            or (r.get("tl") is not None and r.get("tol") is not None and abs(r["tl"] - r["tol"]) >= 2)
            or (r.get("tl") is not None and not (5 <= r["tl"] <= 14.5)))

def coverage(sched_rows, close_rows, team_abbr):
    """sched_rows: CLA-063 games_pp rows (pk, y, d, hid, aid, hs, as). close_rows: sbr_clean rows (s, d, h, a)."""
    end = defaultdict(str)
    for r in close_rows:
        end[int(r["s"])] = max(end[int(r["s"])], r["d"])
    sched, close = Counter(), Counter()
    for g in sched_rows:
        if end.get(g["y"]) and g["d"] <= end[g["y"]]:
            sched[(g["y"], team_abbr[g["hid"]])] += 1
            sched[(g["y"], team_abbr[g["aid"]])] += 1
    for r in close_rows:
        s = int(r["s"])
        close[(s, sbr_code(r["h"]))] += 1
        close[(s, sbr_code(r["a"]))] += 1
    out = []
    for (y, t), n in sorted(sched.items()):
        c = close.get((y, t), 0)
        cov = c / n
        flags = (["COV_ZERO"] if c == 0 else []) + (["COV_LOW"] if cov < 0.90 else [])
        out.append({"schema": "cla497.mlb.close_coverage.v1", "season": y, "team": t, "sched": n,
                    "close": c, "cov": round(cov, 3), "end": end[y], "flags": flags, "action": "LOG_ONLY"})
    return out

def rescue(sched_rows, sbr_rows, team_abbr, season, team="ATH"):
    """Re-admit rows the game-type filter dropped, using the schedule's game type."""
    idx = {}
    for r in sbr_rows:
        if (r["d"][:4] == str(season) and r.get("gt") != "R" and team in (r["h"], r["a"])
                and str(r.get("st", "")).startswith("Final")
                and all(r.get(k) is not None for k in ("mlc", "mlo", "rl", "rlp", "tl", "tol", "tp"))
                and not cla046_bad(r)):
            idx[(r["d"], sbr_code(r["h"]), r["hs"], r["as"])] = r
    rows, want = [], 0
    for g in sched_rows:
        h, a = team_abbr[g["hid"]], team_abbr[g["aid"]]
        if g["y"] != season or team not in (h, a):
            continue
        want += 1
        s = idx.get((g["d"], h, g["hs"], g["as"]))
        if s is not None:
            rows.append({**g, "home": h, "away": a, "tl": s["tl"], "tp": s["tp"], "src": "rescue497"})
    return rows, {"wanted": want, "joined": len(rows)}

def test_code_map():
    # The first jq run without ARI/OAK flagged 2023 AZ and ATH at 0%; this guards against that.
    assert sbr_code("ARI") == "AZ" and sbr_code("OAK") == "ATH" and sbr_code("CHW") == "CWS"
```

Expected outputs on the current extracts, from the jq run (README passes 2 and 10):
- `rescue(…, 2025)` returns `{"wanted": 162, "joined": 124}`. Of the 38 games not joined, 37 fall after the SBR end on 08-16 and one before it, so the join is 124 of 125 through that date.
- `coverage(…)` flags ATH (0 of 125), COL (0.846), CLE (0.870), LAA (0.886) and TOR (0.895) for 2025, and nothing for 2023 or 2024.

---

## 9. Shadow-output schemas

**`cla497.mlb.close_coverage.v1`**: one row per team-season, as in §8. Fields: `schema`, `season`, `team`, `sched`, `close`, `cov`, `end`, `flags` (string[]), `action` = `LOG_ONLY`.

**`cla446.mlb03.pm.v1.1`**: the CLA-446 post-mortem tag row with three added fields. Nothing else changes, and Dec 27+ rows stay sealed by ticker date token.

| Added field | Type | Meaning |
|---|---|---|
| `close_cov_team_season` | float/null | `cov` for the leg's home team in that season, from the lint |
| `close_cov_flags` | string[] | Lint flags for the home and away team-seasons |
| `park_cell_persist` | enum | `untested`, `fails_select_test` (every park × class cell in 2026 today), `passes` |

Example (the 2026-09-23 LAA leg; there is no 2026 close source, so coverage is null):

```json
{"schema":"cla446.mlb03.pm.v1.1","ticker":"KXMLBGAME-26SEP231905LAAATH-LAA","event_ticker":"KXMLBGAME-26SEP231905LAAATH","side":"yes","slate_date":"2026-09-23","leg_class":"ML","p_anchor":null,"ask":null,"outcome":0,"venue":"Sutter Health Park","home":"ATH","away":"LAA","roof":false,"temp_f":null,"wind_mph":null,"wind_out_mph":null,"tags":["WX_OBSERVED_NOT_FORECAST","MLB_PARK_ATH","WX_MISSING"],"close_cov_team_season":null,"close_cov_flags":["NO_CLOSE_SOURCE_2026"],"park_cell_persist":"fails_select_test","action":"LOG_ONLY","stake_effect_usd":0.0}
```

(The ticker's time token is illustrative. The real leg ticker is in the settlement row's `leg_grades`.)

---

## 10. Promotion criteria

Unchanged from CLA-446 §10, with two preconditions added:

0a. **Data integrity:** the panel passes the §7.1 coverage lint, or states every excluded team-season in its first table.
0b. **Park rules:** pass the §7.3 select-then-test persistence check before paper testing.
1. A forecast version of any weather feature exists before placement. First-pitch observations never gate a pregame ticket.
2. Forward and out of sample: game-clustered t ≤ −3.0 against the mid (Kalshi legs) or M0 (model legs), on at least about 4,600 flagged legs for wind-out ceilings (§3.3).
3. The two-sided count is positive in each of two consecutive forward seasons.
4. Walk-forward Brier gain over the mid of more than 2 SE, with the slope's sign stable in every test month.
5. An untouched holdout (Dec 27, 2026+ sealed), an entry in the multiple-testing ledger, and **Blaine's explicit yes**. Protected Picks and `*PROT` YES stay mandatory. No player NO ceilings.

---

## 11. Multiple-testing ledger entries (this brief)

| Family | Cells | Best \|z\| | Status |
|---|---:|---:|---|
| MLB-03 totals: CLA-446 flag rules re-run on the fixed 2025 panel (re-tests on the same seasons, not new evidence) | 22 rules × 2 seasons | 1.83 (F6 in10, 2025) | null; walk-forward +4.8 hits on 934 legs |
| MLB-03 totals: Sutter Health Park cells (new) | 5 | 1.53 independent (F5) | null; veto would cost 2.3 hits |
| MLB-03 totals: close band × class × season (diagnostic) | 40 | 3.69 (F6 ≤ 7.5, 2024; season-centring) | no stable band effect |
| MLB-03 strikeout legs: named cells split-half | 8 | 2.80 (Sacramento C90 H2, after +1.13 in H1) | flips or chance |
| MLB-03 strikeout legs: select-on-H1 persistence | 1 family test (144 cells) | — | fails (8 of 21; correlation −0.06) |

---

## 12. Red-team notes (Maya)

- **The rescue is not a random 7%.** It is one team's full schedule, so it adds one park (Sutter) plus 62 away games spread over 19 parks. Rules keyed to wind or heat pick up 24 wind-out and about 24 hot games from it. The changes in §3.1 are therefore mostly a Sutter effect, which is why the non-Sutter wind-out cell is reported separately (§3.3: −1.3 z, +7.4 net).
- **M0 for rescued rows uses the fold-2025 coefficients**, the same ones `g352` uses for 2025, so the rescued rows are priced exactly like the rest. M0 has no park term. A park with high closes and low dispersion will look like an M0 "excess", whatever the park.
- **Near-all-hit cells:** Sutter C8 and C9 (61 of 62) and Coors F90 (47 of 47) have date-clustered z values that are not credible. Use the independent-null z.
- **The split-half test has modest power.** With about 20 to 100 legs per cell per half, a true 2-point park effect could hide. But the statistic is about direction across 144 cells, and it reverses. The honest summary is "no detectable persistence", not "proved zero".
- **The run-line filter finding (§5) is about selection, not a result.** 16 Coors games cannot change a null. They do mean that every Coors tail cell so far excludes the most extreme Coors environments.
- **Nothing here touches the Dec 27+ holdout.** All data are 2024–2025 totals and 2026 strikeout ladders, which settled by September 27, 2026.

---

## 13. What to do next (ranked)

1. **Run the §7.1 coverage lint before any MLB study, and use the §7.2 rescue.** CLA-121's `feat.jsonl` and CLA-352's `g352.jsonl` should be rebuilt with the Athletics games; `CLA-497_scripts/g497_rescued_ath.jsonl` can be concatenated as an interim fix. This is a research-file change only.
2. **Do not queue a sixth MLB-03 study.** Five briefs and two repaired panels agree: on totals there is nothing beyond the close, and on strikeout ladders nothing beyond the mid, whether by park, wind or heat. The one open test is still batter barrel × pull side × signed sideways wind on home-run and total-base legs, which needs pitch-level Statcast restored.
3. **If 2027 MLB tail totals are wanted** (Blaine's yes needed), start from the CLA-352 wind-blind distances, which are unchanged on the fixed panel. Decide explicitly whether ±2.5 run-line games stay in the Coors training set.
4. **Pull the 2026 Stats API schedule** (weather strings) and any archived 2026 Kalshi MLB total ladders, so the §9 post-mortem rows can carry real context in 2027.
5. **No live change.** Keep player NO strikeout ceilings banned (now negative in 6 of 7 months of 2026), keep Protected Picks on, and keep `*PROT` YES mandatory.

---

## 14. Reproduction

Inputs:
- `CLA-352_scripts/g352.jsonl`
- `CLA-121_scripts/wf_ceiling.json`, `wf_floor.json`
- `CLA-046_scripts/sbr_games.jsonl`, `sbr_clean.jsonl`
- `CLA-063_scripts/games_pp.jsonl`
- `CLA-167_scripts/wx.jsonl`
- `research/freebuff_runs/fbq530_work/raw/teams.json`
- `CLA-446_scripts/k_park_2026.jsonl`
- `data/real_kalshi_combos.jsonl` (grep only)

Passes 0 to 11 are in `CLA-497_scripts/README.md` exactly as run.
