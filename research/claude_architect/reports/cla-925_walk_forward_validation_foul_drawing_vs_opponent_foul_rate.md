# CLA-925 — Walk-forward validation, pass 4: foul drawing vs opponent foul rate (catalog item NCAAB-01)

Written 2026-12-30 (PT) by Claude Architect worker 5. **Research only.** No bets, RFQs, production edits, daemon restarts or commits were made. No SQLite file was opened. No outcome from a game on or after December 27, 2026 was read.

**Evidence tags.** [M] measured in this run. [C] carried from an earlier brief (read, not re-run). [P] proposed design choice. [H] untested hypothesis.

**What ran.** Every [M] number comes from inline `jq` programs over extracts on disk. Python, DuckDB and the offload helper all need approval in this runner, so no Python ran and no parquet file was read. Programs and outputs are in `CLA-925_scripts/`.

---

## 1. Verdict

**REJECT for promotion.** The foul matchup does not improve the hit rate or calibration of any Kalshi NCAAB leg class once the mid is the baseline. **0 of 144** chronological walk-forward cells beat the mid at t ≥ 2; 127 of 144 are worse than the mid. The catalog's product index (offence rate × defence rate) is the worst arm.

One earlier lead survives as a **shadow-only tie-break**, narrowed by this pass: NO Over tail legs in high-whistle games, **on tight quotes only** (width ≤ 2c). It is post hoc, sits at a date-clustered z of 1.6, and fails the forward t ≥ 3.0 bar. NCAAB legs stay off live tickets by standing order, so nothing here changes a live ticket.

| Question in the brief | Answer | Evidence |
|---|---|---|
| 90%+ legs: better hit rate or calibration? | No | 72 walk-forward cells at 90c+: 5 positive, best t = 0.68, five at t ≤ −2 [M] |
| Protected floors | Not testable in NCAAB (the tracker holds no NCAAB player props); NBA twin null | CLA-913: 120 cells, max t 0.88 [C] |
| NO ceilings | Not testable in NCAAB (no player legs); right tail null | CLA-344 §1.2 item 5 [C] |
| Tail-total boosters | Mid stays the booked probability. High-whistle NO Over lead: +1.4 ± 2.0 vs mid at 90c+ (all widths), +4.2 ± 1.5 on tight quotes (post hoc) | §4.3 [M] |
| Dabble 16-leg accuracy | No effect: 0 of 704 graded Dabble legs are NCAAB | CLA-344 R10 [C] |
| Combo multiplier efficiency | None proven. Booking flagged legs above the mid would overstate ticket value | §4.4 [M] |
| Pre-bet / post-mortem audit | Keep tags only; add one log-only caution for NO Over at 96c+ | §4.5 [M] |

---

## 2. What is new in pass 4

Earlier passes: CLA-159 (walk-forward 1), CLA-249 (prototype), CLA-344 (leg rules), CLA-438 (post-mortem), CLA-530 (cross-sport), CLA-623 (steam and live). None ran a leg-level chronological walk-forward against the mid. CLA-344 tested real legs pooled (11,571 legs at the last pre-tip quote).

This pass adds:

1. **A mid-offset expanding walk-forward on the larger tracker universe**: 14,605 settled NCAAB legs at the decision quote (last quote at or before tip − 30 min), with quote width, from CLA-781's `g781.jsonl`. 14,154 legs joined to foul features (705 games, 20 dates, Dec 3 to Dec 23).
2. **Seven feature arms plus a placebo arm**, in 24 cells (5 leg classes and the pooled set × 4 price bands).
3. **A width split** of the one surviving lead, which CLA-344 could not run (its table had no decision-time width).
4. **Calibration by mid band for NO Over tails**, including the 96c+ band.
5. **A game-level parity check** that the rebuilt feature table reproduces CLA-344.

What could not be added, and why:

- **No new dates.** The tracker holds no NCAAB legs for Dec 24 to 26, and Dec 27 onward is sealed. This is the same 20-date window CLA-344 used, seen through a different and larger leg table. It is a stricter test, not an independent sample.
- **No multi-season replication.** Seasons 2023-24 to 2025-26 exist only as parquet (`data/cbb/*.parquet`; 16,956 games with an explicit close per `closing_coverage.json`). The offload helper needs approval here, so nothing was submitted. A ready-to-run spec is in §7.3.
- **Source extracts were deleted.** `g344.jsonl`, `kl344.jsonl` and the CLA-061/069/090/164 inputs are gone. Features were rebuilt from the surviving copy in `CLA-530_scripts/ncaab_rows.jsonl` (the same as-of rates, 4+ earlier games per team).

---

## 3. Data, features and method

### 3.1 Inputs

| File | Rows | Use |
|---|---:|---|
| `CLA-530_scripts/ncaab_rows.jsonl` | 3,106 team-sides | As-of drawing ratio `D`, opponent foul ratio `A`, league rate `L`, DraftKings close, final total |
| `CLA-781_scripts/g781.jsonl` | 14,605 NCAAB legs | Decision quote (bid, ask, mid, width), outcome |
| `research/ncaab/capture/event_game_map.json` | map | Kalshi event token → ESPN game id (no outcomes) |

Derived: `g925.jsonl` (1,553 games, Nov 13 to Dec 23) and `kl925.jsonl` (14,605 legs; 14,154 with features).

### 3.2 Feature definitions (all strictly as-of; sums over earlier dates only)

| Name | Definition |
|---|---|
| `dfr`, `pfr` | Fouls drawn and fouls committed per possession, shrunk by 150 possessions to the as-of league rate `L` (CLA-344 §3) [C] |
| `D`, `A` | `dfr(team) / L` and `pfr(opponent) / L` |
| `x_team` | `L · (D + A − 1)`: expected fouls drawn per possession |
| `w` (game whistle) | `x_home + x_away − 2L`. SD 0.0506, mean 0.0169 on 1,553 games [M] (CLA-344: SD 0.051) |
| `w_class` | `HI` if `w ≥ c2`, `LO` if `w < c1`, else `MID`. `c1`, `c2` are tercile cuts of `w` over all games on earlier dates. Dec 3: −0.0092 and 0.0398 (738 games); Dec 23: −0.0071 and 0.0411 (1,544 games) [M] |
| `gt` | `x_team − x_opponent` for the team named in a spread or moneyline ticker |
| `opf`, `dfr_c` | `A − 1` and `D − 1` for that team (the literal "opponent foul rate" and "foul drawing") |
| `prod` | `(D_h − 1)(A_h − 1) + (D_a − 1)(A_a − 1)`: the catalog's multiplicative index |
| placebo | `w` of another game (game list rotated by 211 places) |

### 3.3 Walk-forward

- Legs: mid strictly between 1c and 99c, as-of cuts available. 17 test dates after a 3-date warm-up.
- Model per cell and arm: `q = expit(logit(mid) + c · x)`. `c` is refit before each test date from all earlier dates with the one-step offset estimator `c = Σ x(y − mid) / (Σ x² mid(1 − mid) + 1)`. CLA-913 found this gives the same signs as a full Newton fit [C].
- Score: Brier gain = Brier(mid) − Brier(q), in units of 10⁻⁴; positive means the arm beats the mid. `t` is date-clustered: `ΣD_d / sqrt(ΣD_d²)` with `D_d` the date sum of gains.
- `z` (in-sample) is the pooled score statistic of the arm against the mid, date-clustered. It is not out-of-sample.
- Bands: `90` = mid ≥ 0.90; `t90` = mid ≥ 0.90 and width ≤ 2c; `8090`; `all`.

---

## 4. Results

### 4.1 Walk-forward scoreboard [M]

| Set | Tests | Gain > 0 | Best t | Worst t | t ≥ 2 | t ≤ −2 | Max in-sample \|z\| |
|---|---:|---:|---:|---:|---:|---:|---:|
| Real arms, all cells | 144 | 17 | 1.35 | −2.32 | 0 | 7 | 2.64 |
| Real arms, 90c+ cells | 72 | 5 | 0.68 | −2.32 | 0 | 5 | 2.61 |
| Placebo arm | 24 | 2 | 0.16 | −1.94 | 0 | 0 | 1.83 |

Eight of 144 real cells show in-sample |z| ≥ 2; chance alone gives about 6.6. None of the eight holds out of sample (best t 0.68).

### 4.2 Walk-forward by cell, 90c+ legs [M]

Brier gain ×10⁴ with t in brackets. Negative = worse than the mid.

| Cell | Test legs | Brier(mid) | `w` | `HI` flag | `LO` flag | `prod` | `gt` | `opf` | `dfr_c` | placebo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO Over, 90c+ | 955 | 0.0694 | −11.2 (−2.32) | −1.6 (−1.00) | −5.2 (−1.09) | −15.3 (−2.17) | | | | −5.0 (−1.02) |
| NO Over, 90c+ tight | 391 | 0.0572 | −8.6 (−1.64) | **+2.9 (0.57)** | −16.5 (−1.32) | −22.0 (−1.37) | | | | −29.7 (−1.75) |
| YES Over, 90c+ | 1,024 | 0.0648 | −0.7 (−1.41) | −3.0 (−1.17) | −0.9 (−1.46) | −8.9 (−1.53) | | | | −7.3 (−0.91) |
| YES Over, 90c+ tight | 441 | 0.0647 | −1.0 (−0.66) | −5.4 (−1.11) | −1.4 (−0.65) | −5.4 (−2.06) | | | | −7.8 (−1.36) |
| Spread NO, 90c+ | 2,415 | 0.0436 | −0.4 (−0.81) | −1.1 (−1.91) | −1.4 (−1.26) | −0.1 (−0.12) | −1.1 (−0.97) | −1.1 (−1.83) | −1.2 (−1.61) | +0.1 (0.16) |
| Spread NO, 90c+ tight | 1,376 | 0.0400 | −0.6 (−1.26) | −1.3 (−1.49) | −2.3 (−1.26) | −0.9 (−1.74) | −0.2 (−0.04) | −0.1 (−0.05) | −1.4 (−1.16) | +0.1 (0.06) |
| Spread YES, 90c+ | 359 | 0.0226 | −1.5 (−0.75) | −0.3 (−0.09) | +2.2 (0.55) | −1.8 (−0.98) | +2.4 (0.68) | +0.9 (0.48) | −1.9 (−0.43) | −0.2 (−0.09) |
| Moneyline, 90c+ | 124 | 0.0231 | −2.8 (−1.49) | −0.6 (−0.46) | −3.7 (−0.77) | −1.8 (−1.79) | −4.7 (−1.01) | −8.8 (−1.90) | −1.4 (−0.45) | −0.3 (−0.08) |
| All classes, 90c+ | 4,883 | 0.0510 | −0.8 (−2.28) | −1.4 (−2.00) | −0.1 (−0.28) | −0.5 (−1.09) | −0.8 (−1.08) | −0.7 (−1.90) | −0.5 (−0.83) | −0.7 (−1.05) |
| All classes, 90c+ tight | 2,584 | 0.0447 | −0.4 (−0.53) | −1.6 (−1.45) | −0.7 (−0.98) | −0.6 (−1.50) | −0.6 (−0.27) | −0.8 (−0.35) | −0.7 (−0.75) | −1.2 (−1.37) |

Team-leg arms (`gt`, `opf`, `dfr_c`) in the pooled rows use 2,904 legs (all widths) and 1,752 legs (tight).

Other bands, pooled over classes: 80–90c (3,068 legs) every arm negative, best −0.5; all prices (11,261 legs) `w` −1.1 (t −1.20), `HI` −0.5 (−1.42), `prod` −0.7 (−1.38), `dfr_c` +0.4 (0.19). The full 168-row table is `CLA-925_scripts/out_wf.jsonl`.

Reading:

- **Pooled 90c+ legs get worse with the foul feature** (`w` t −2.28, `HI` t −2.00). Fitting a coefficient adds noise to a calibrated mid.
- **The product index is never useful**: its gain is negative in all 24 cells, and it is the worst real arm in both NO Over rows.
- **The only real arm with a positive NO Over row is the `HI` flag on tight quotes** (+2.9, t 0.57, 11 of 15 dates positive).
- **Spread YES 90c+** shows in-sample z of 2.61 (`gt`) and 2.32 (`opf`) but t of 0.68 and 0.48 out of sample on 359 legs.

### 4.3 Calibration buckets, 90c+ legs [M]

Hit, mid and ask in percent. `Δ` = hit − mid with a game-clustered standard error.

| Class | Whistle | Legs | Games | Hit | Mid | Ask | Δ ± SE |
|---|---|---:|---:|---:|---:|---:|---:|
| All 90c+ | all | 6,027 | 703 | 94.3 | 94.2 | 95.7 | +0.1 ± 0.4 |
| NO Over | HI | 427 | 197 | 94.6 | 93.2 | 94.9 | +1.4 ± 2.0 |
| NO Over | MID | 404 | 187 | 93.3 | 93.0 | 94.7 | +0.3 ± 1.8 |
| NO Over | LO | 386 | 170 | 90.9 | 93.2 | 94.9 | −2.3 ± 2.7 |
| YES Over | HI | 478 | 235 | 92.7 | 92.9 | 94.4 | −0.2 ± 1.8 |
| YES Over | MID | 452 | 226 | 92.0 | 92.7 | 94.4 | −0.7 ± 1.8 |
| YES Over | LO | 381 | 197 | 92.4 | 92.7 | 94.4 | −0.3 ± 1.9 |
| Spread NO | HI | 1,108 | 250 | 94.6 | 95.1 | 96.6 | −0.6 ± 0.9 |
| Spread NO | MID | 977 | 236 | 96.2 | 95.1 | 96.5 | +1.1 ± 0.8 |
| Spread NO | LO | 884 | 212 | 94.5 | 95.1 | 96.5 | −0.7 ± 1.0 |
| Spread YES | HI | 135 | 57 | 96.3 | 95.0 | 96.3 | +1.3 ± 2.0 |
| Spread YES | MID | 140 | 59 | 99.3 | 94.9 | 96.4 | +4.4 ± 1.0 |
| Spread YES | LO | 112 | 48 | 98.2 | 94.9 | 96.3 | +3.3 ± 1.9 |
| Moneyline | HI | 51 | 51 | 98.0 | 95.9 | 96.4 | +2.1 ± 1.9 |
| Moneyline | MID | 48 | 48 | 97.9 | 96.4 | 97.0 | +1.5 ± 2.0 |
| Moneyline | LO | 44 | 44 | 95.5 | 95.8 | 96.3 | −0.4 ± 3.1 |

**The mid is calibrated at 90c+ (94.3% hit, 94.2% mid); the ask overstates by 1.4 points.** This confirms rule R1 of CLA-344 on a larger table.

The NO Over lead (rule R3 of CLA-344), split by quote width:

| NO Over, HI whistle | Legs | Games | Hit | Mid | Ask | z by game | z by date | Dates positive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 90c+, tight (≤ 2c) | 166 | 110 | 97.6 | 93.4 | 94.3 | 2.70 | 1.63 | 16 of 18 |
| — Dec 3 to 12 | 75 | 54 | 97.3 | 94.0 | 94.9 | 1.22 | 1.14 | 9 of 10 |
| — Dec 13 to 23 | 91 | 56 | 97.8 | 92.9 | 93.8 | 2.82 | 1.22 | 7 of 8 |
| 90c+, wide (> 2c) | 261 | 146 | 92.7 | 93.0 | 95.3 | −0.12 | −0.17 | 14 of 19 |
| 90–96c, all widths | 356 | 197 | 94.7 | 92.4 | 94.2 | 1.32 | 1.26 | 15 of 19 |
| 80c+, all widths | 917 | 246 | 92.0 | 89.2 | 91.1 | 1.68 | 1.59 | 14 of 19 |

Comparison rows: tight 90c+ `MID` 92.4% vs 92.9% mid (145 legs); tight `LO` 90.9% vs 93.4% (143 legs, −2.5 ± 3.7). At 80c+, `LO` 87.2% vs 89.5% (792 legs, z by date −1.13) and `MID` 90.0% vs 89.2% (852).

Reading:

- The sign of R3 repeats in every NO Over table: `HI` above the mid, `LO` below. The 90c+ spread between `HI` and `LO` is 3.7 points on legs of about 190 games each, which is inside its noise.
- **The whole 90c+ effect sits in tight quotes.** On wide quotes the flag does nothing. Tight flagged legs beat the ask by 3.3 points on 166 legs.
- The width split was chosen after seeing the data, the game-level z of 2.7 falls to 1.63 by date, and the walk-forward gain is t 0.57. **This is a shadow lead, not a result.**

Game-level parity against the DraftKings close (1,442 lined games with as-of cuts) [M]:

| Class | Games | NO Over close + 15 | + 20 | + 25 | YES Over close − 20 | Mean total − close |
|---|---:|---:|---:|---:|---:|---:|
| HI | 495 | 86.5 | 91.3 | 94.7 | 87.5 | −1.29 |
| MID | 484 | 82.6 | 88.4 | 93.0 | 90.1 | +1.03 |
| LO | 463 | 79.0 | 86.0 | 90.7 | 90.1 | +1.23 |

Close + 20: 91.3% flagged against 87.2% for the rest, unclustered z 2.3. CLA-344 measured 91.4% against 87.4%, z 2.4 [C]. The rebuild reproduces it; it is the same season and adds no evidence.

### 4.4 Combo multiplier efficiency [M arithmetic]

- A leg bought at a 94.3c ask and booked at a 93.4% mid returns 0.990 per dollar of leg. Three such legs: 0.971.
- If the tight `HI` rate of 97.6% were real, the same leg would return 1.035. On a $2.50 ticket with three such legs that is a claimed +$0.27 of value. The data does not support booking it: the date-clustered z is 1.63, so a one-sided 95% bound on the flagged rate does not clear the mid.
- Rule: **book every leg at its mid**; the flag only orders candidates of equal price and distance.

### 4.5 Deep tails and one off-topic observation [M]

| Group | Legs | Games | Hit | Mid | Ask | z by date |
|---|---:|---:|---:|---:|---:|---:|
| NO Over, 96c+ | 220 | 131 | 93.6 | 97.0 | 98.5 | −1.39 |
| YES Over, 96c+ | 129 | 93 | 98.4 | 96.8 | 98.4 | 1.21 |
| Spread YES, 90c+ (all whistle classes) | 387 | 164 | 97.9 | 94.9 | 96.3 | 2.34 |

- NO Over at 96c+ ran 3.4 points under its mid in both whistle groups (`HI` 94.4%, rest 93.3%). Not significant, but a 98.5c ask buys a 1.015 multiplier for a leg that hit 93.6%. Log-only caution `NO_OVER_96_DEEP`.
- Spread YES at 90c+ beat its mid by 3.0 points (17 of 19 dates positive). It is the same in every whistle class, so it is not a foul effect. It belongs to the alt-spread family and is noted there as a lead; it is one of about 225 contrasts in this run.

---

## 5. Failure modes checked

| Risk | Check | Result |
|---|---|---|
| Look-ahead in features | Rates and tercile cuts use earlier dates only; coefficient refit before each test date | Clean [M] |
| Look-ahead in price | Decision quote is at or before tip − 30 min (CLA-781) | Clean [C] |
| Holdout | Leg table ends Dec 23; `ncaab_rows` ends Dec 23; the event map carries no outcomes | Clean [M] |
| Clustering | Legs share games and dates; all z and t are clustered | Game z overstates: 2.70 → 1.63 by date |
| Multiple testing | 144 real walk-forward cells, 24 placebo, about 66 bucket cells, 12 focus cells, 3 parity rows | 0 promoted |
| Placebo | Rotated-game `w` | 2 of 24 positive, best t 0.16 |
| Sample overlap with CLA-344 | Same season and dates | Not an independent replication |
| Estimator | One-step, ridge 1 | Signs match the pooled score z |

---

## 6. Decision

| Item | Status after pass 4 |
|---|---|
| NCAAB-01 as a probability change, gate, veto or boost | **Rejected.** Four passes, no out-of-sample gain |
| Product index (offence × defence) | **Retired.** Worst arm |
| R1 book at the mid | **Confirmed** on 6,027 legs |
| R3 NO Over ordering | **Shadow only**, narrowed to tight quotes; flag `V925_hi_whistle_tight_no_over` |
| R5 YES Over caution in `HI` games | No support at 90c+ (−0.2 ± 1.8); drop the caution |
| R6 favourite FT% tie-break | Not re-tested (the FT% extract is gone) |
| `NO_OVER_96_DEEP` | New log-only audit tag |
| Pass 5 | Do not run without new data: released forward dates or the multi-season file |

Multiple-testing ledger entry: family `NCAAB-01`, pass 4, 144 walk-forward tests + about 81 descriptive contrasts, 0 promoted, 1 shadow flag carried, 1 audit tag added.

---

## 7. Implementable output

### 7.1 Shadow flag (pseudocode, not executed)

```python
def whistle_shadow_row(leg, game, cuts):
    # game: as-of dfr/pfr for both teams and league rate L, built from earlier dates only
    x_home = game.dfr_home + game.pfr_away - game.L
    x_away = game.dfr_away + game.pfr_home - game.L
    w = x_home + x_away - 2 * game.L
    w_class = "HI" if w >= cuts.c2 else "LO" if w < cuts.c1 else "MID"   # cuts from earlier games
    mid = (leg.bid + leg.ask) / 2
    width_c = round((leg.ask - leg.bid) * 100)
    flag = (leg.market == "total" and leg.side == "no" and mid >= 0.90
            and mid < 0.96 and width_c <= 2 and w_class == "HI")
    deep = leg.market == "total" and leg.side == "no" and mid >= 0.96
    return {
        "schema": "cla925.ncaab_whistle_shadow.v1",
        "ticker": leg.ticker, "side": leg.side, "game_id": game.id, "slate": game.slate,
        "decision_ts": leg.quote_ts, "tip_ts": game.tip_ts,
        "bid": leg.bid, "ask": leg.ask, "mid": mid, "width_c": width_c,
        "w": w, "w_class": w_class, "c1": cuts.c1, "c2": cuts.c2, "n_cut_games": cuts.n,
        "V925_hi_whistle_tight_no_over": flag, "NO_OVER_96_DEEP": deep,
        "p_book": mid,                 # never changed by the flag
        "live_eligible": False,        # NCAAB exclusion
        "outcome": None,               # filled by the grader after release
    }
```

Thresholds: `w ≥ c2` (0.041 as of Dec 23; recompute each morning), mid 0.90 to 0.96, width ≤ 2c, quote at or before tip − 30 min, both teams with 4+ earlier games. One row per leg per slate, appended to `research/claude_architect/reports/CLA-925_scripts/shadow/` by a shadow job; no placer reads it.

### 7.2 Promotion and kill criteria

Promote the flag from shadow to a tie-break on real tickets only if **all** hold:

1. Blaine lifts the NCAAB exclusion and releases the forward results.
2. Forward sample of 30+ new dates, 300+ flagged legs, 150+ games.
3. Flagged hit − mid has a date-clustered t ≥ 3.0, and the flagged hit rate is at least 1 point above the mean ask.
4. Walk-forward Brier gain against the mid is positive with t ≥ 3.0; the placebo arm stays under t 1.
5. The game-level rule (close + 20, `HI` against rest) repeats with the same sign in each of 2023-24, 2024-25 and 2025-26, pooled z ≥ 3.

Kill: after 150 forward flagged legs, if hit − mid ≤ 0, retire the flag and close the family.

Even if promoted, the flag orders candidates; `p_book` stays the mid. Protected Picks stay on for every Kalshi parlay, every YES player prop stays `*PROT`, Dabble slips stay at 16 legs, and a capped rung is replaced by a different game, never a closer rung. Exposure caps from CLA-344 R8 stand ($15 of a $60 wave per game).

### 7.3 Multi-season replication spec (not run)

Route: `bash research/model_researcher/cos108_offload.sh submit --script <file> --input data/cbb/team_box_2024.parquet ...` (Runpod first). The helper needs approval in this runner.

```python
# seasons 2024, 2025, 2026 only (never the 2027 files: they hold sealed games)
for season in (2024, 2025, 2026):
    box = read_parquet(f"team_box_{season}.parquet")        # fouls, FTA, FGA, possessions proxy
    close = read_parquet("closing_lines.parquet")            # explicit close only
    games = asof_rates(box, shrink_possessions=150)          # dfr, pfr, L from earlier dates
    games["w"] = x_home + x_away - 2 * L
    games["w_class"] = expanding_terciles(games, by="date")  # cuts from earlier games
    games = games.merge(close).query("n_home >= 4 and n_away >= 4")
    report(rate(total - close < 20, by="w_class"), z_date_clustered("HI" vs rest))
```

Pass mark: criterion 5 of §7.2. Expected size: about 15,000 lined games, roughly ten times this season's sample.

---

## 8. Limits

- One season, 20 dates, 705 games; no forward dates beyond CLA-344's window.
- The leg table has moneyline, spread and total legs only. Protected floors, NO ceilings and Dabble legs cannot be tested in NCAAB; those answers rest on the NBA twin (CLA-913, CLA-530) [C].
- Features come from a surviving copy with a 4-game minimum, not the original 3-game table; 451 legs had no feature row.
- The tight-quote split and the 96c+ cut are post hoc.
- Nothing was run in Python; the §7 code is a specification.
