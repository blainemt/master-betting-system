# CLA-888 — Live and sharp-market integration of the Dec 28 9:00 AM "Top bets prep" shortlist gates (follow-through on CLA-794, pass 3)

**Research only. Nothing placed, no RFQ, no message sent, no SQLite database opened, no production file edited, no daemon touched, no git command.** The CLAUDE.md hard override (Dec 27, 12:36 PM PT) is in force.

Claude Architect worker 5, Dec 30 2026, 2:48–3:35 AM PT. `python3` needed approval in this runner and was not used. Every number below comes from single-line inline `jq` over on-disk JSON and earlier extracts. Outputs are in `research/claude_architect/reports/CLA-888_scripts/`.

**Holdout:** no result for a game dated Dec 27 or later was opened. Outcome tests use games through Dec 26 only. Pool files from Dec 26–29 were read for **quotes only**.

**Earlier work on this topic:** CLA-794 (Dec 28) walk-forward tested the shortlist's Stage-1 gates and left a shadow spec, `cla794.shortlist_gate_shadow.v1`. This pass does not repeat its tables. It takes the three items CLA-794 left open and tests each against sharp-book lines and in-game state:

1. R5, the NHL underdog team-total cap, was built on a *form* proxy. CLA-794 flagged that a true moneyline underdog might be weaker. Tested here with DraftKings moneylines (§2) and in-game state (§3).
2. R2, the sharp-below-mid block, was "untested on team lines with a sharp-book p". Tested here on placed NBA line legs (§4).
3. R4, total NO ahead of spread NO, had no steam or game-phase split. Tested here (§5, §6).

---

## 0. Verdict (read this first)

| # | Question | Test | Result | Verdict |
|---|---|---|---|---|
| L1 | Does the CLA-794 flat cap (NHL dog team-total over 5.5 NO, `est ≤ 0.945`) hold once the dog is defined by the sharp moneyline? | 139 NHL games with DraftKings lines, Nov 27–Dec 21 (278 team-games, 29 scored 6+) | Moneyline dogs scored 6+ in **5 of 137 (3.6%**, exact 95% interval 1.2–8.3%). Favourites: **24 of 141 (17.0%)**. Same split in both date halves. **No losing team scored 6+ (0 of 139).** | **Flat cap not supported for true dogs.** Replace it in shadow with a moneyline-conditioned ceiling (S888-2). Not promotable: walk-forward Brier gain has per-date t −0.37 |
| L2 | Can in-game state gate or boost the same leg? | 1,200 team-games of 2026-27 play-by-play; Poisson remaining-goals model, train before Nov 12, test after | Team with ≤ 2 goals at the second intermission: **8 of 813 (1.0%)** score 6+. With 0 after one period: 9 of 459 (2.0%). Test-half Brier 0.0885 (pregame) → 0.0723 (after P1) → **0.0502 (after P2)**; calibrated in every bucket | **Calibrated live table and model delivered (S888-3).** Shadow only: no live Kalshi quote is joined, so no price test |
| L3 | How do Kalshi mids on this leg compare with the production sharp probability? | 1,614 tight pregame pool rows, Dec 26–29, quotes only | Production `sharp_p` sits **2.4 pp above** the mid. A Poisson price from the same team mean sits on the mid (−0.1 pp). The flat cap would bind on 27.6% of rows; the moneyline prior is at or above the mid on 83–100% of dog rows | Use the mid, not `sharp_p`, for this leg. The cap removed credit from legs the sharp data rates safest |
| L4 | R2 on team lines: is "sharp p more than 3–4 pp below the price" a block? | 163 placed pregame NBA line legs, Dec 8–26, DraftKings open and latest lines | NO lines flagged on the opening line: **28 of 29 hit** (ask 0.870). Unflagged: 0.916 vs 0.872. YES lines flagged on the latest line: 9 of 11 vs 27 of 28 unflagged | **Demote to an info flag on NO lines.** Keep as a HOLD (re-quote) on YES lines; the sample is too thin to drop it |
| L5 | R4 under sharp steam: does the opening-to-current line move sort the NO line legs? | same 124 NO legs | Line moved ≥ 1 pt **toward** the leg: **31 of 31** (ask 0.865, game-z 3.15). Against: 45 of 50 (0.900 vs 0.874). Spread NO with the line against: 12 of 15 | **Shadow lead S888-1 (rank-only).** By-date paired t is 1.37 on 4 dates, so not promotable. Spread NO against the move → HOLD and re-quote |
| L6 | Does a DraftKings-line translator beat the Kalshi ask on line legs? | same legs, Brier | Total NO 0.054 (ask) vs 0.054 (close) vs 0.059 (open). Spread NO 0.081 vs 0.086 vs 0.090 | **No.** `est = mid` (CLA-794 R3) extends to line legs |
| L7 | In-play placements of the same classes | 54 NBA line legs placed after the start, 8 games | Total NO 21 of 21. Spread NO 7 of 10. YES lines 18 of 23. First 30 minutes of play: 13 of 17 (−8.9 pp vs ask) | Keeps the in-play block for the opening phase (agrees with CLA-745 and CLA-868). Too few games to carve out totals |
| L8 | Implementable gate | `stage_g888.jq`, executed on the two latest Dec 29 builds and on 19 constructed fixtures | 19 of 19 fixtures behave as specified. On the 11:53 PM build, 3 of 242 legs are eligible; every `*PROT` row has an injury stamp over 60 minutes old | Shadow schema `cla888.shortlist_live_gate.v1` (§8) |

**Bottom line for winning each leg.** The sharp moneyline is the missing input on the NHL team-total leg: it separates a 3.6% tail from a 17% tail, where season form separated 6.8% from 12%. The CLA-794 cap pointed the right way on over-confidence in general but landed on the wrong legs; the shortlist's underdog legs are the safe side and should be scored at the mid. On NBA line legs, a sharp line that disagrees with the price is not a reason to drop a NO leg, and a line that has moved toward the leg is the best marker found in this pass. Nothing here clears forward t ≥ 3.0, so **no live change is proposed**.

---

## 1. Data and universes

| Universe | Source (read-only) | Rows | Notes |
|---|---|---:|---|
| **N-pbp** NHL team-games with goals by period | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` → `nhl_pg888.jsonl` → `nhl_tg888.jsonl` | 600 games, 1,200 team-games, Sep 29–Dec 22 2026 | Goals through each period, final score, strictly prior season-to-date form means (both teams ≥ 10 games: 862 rows). 9.8% of team-games reach 6+; 9.4% without the shootout goal (5 team-games reach 6 only through it) |
| **N-odds** NHL games with DraftKings lines | `CLA-878_scripts/nhl_g878.jsonl` | 139 games, Nov 27–Dec 21 2026 | Moneyline both sides, total (5.5 or 6.5 only), final score. Win probability = de-vigged moneyline |
| **P-pool** Kalshi pool quotes | `CLA-878_scripts/pool_sharp878.jsonl` (215 builds, Dec 26 7:22 PM–Dec 29 11:53 PM PT) | 2,312 pregame NHL team-total over 5.5 NO rows, 45 tickers, 32 games | **Quotes only.** Mid, production `sharp_p`, recovered team mean, and the win z-score on same-build spread rows |
| **B-legs** placed NBA line legs | `CLA-794_scripts/u794.jsonl` (unique placed legs) joined to DraftKings lines and to placement lead from `research/loss_autopsy/legs_all.jsonl` → `nbl888.jsonl` | 221 legs; **217 joined**; 163 pregame or unknown lead, 54 in-play | Lines: 138 legs from `CLA-869_scripts/g869.jsonl` (ESPN summary open and close), 79 from `data/raw/nba_v2/scoreboard/2026-12-2[2-6].json` (open and the last pre-game line in the snapshot). 33 legs have no lead and are counted as pregame |

Full-game series only (`KXNBATOTAL`, `KXNBASPREAD`, `KXNBATEAMTOTAL`). First-half and first-quarter spreads are left out.

**Sharp probability for an NBA line leg.** Strike L = ticker number − 0.5. Cushion in points = L − mean for a NO leg, mean − L for a YES leg. Mean = the DraftKings total (game total), the team's expected margin (spread), or (total ± spread)/2 (team total). Probability = Φ(cushion / SD) with SD 17.4, 14.15 and 11.2. Those SDs are the season residuals against the DraftKings close (344 games), so the scale has a small look-ahead; the cushion and the move in points do not.

**Line move ("steam").** Move = cushion at the latest line − cushion at the opening line. Toward ≥ +1 point, against ≤ −1 point, otherwise flat. 65% of NO legs had a move of a point or more.

---

## 2. L1 and L3 — the NHL team-total over 5.5 NO leg, conditioned on the sharp moneyline

### 2.1 Outcome by DraftKings win probability (`n3_sharp_dog.json`, `n3b_sharp_dog_halves.json`)

| De-vigged win probability | Team-games | Scored 6+ | Rate | Poisson rate from the production-style team mean |
|---|---:|---:|---:|---:|
| < 0.38 | 47 | 1 | 2.1% | |
| 0.38–0.44 | 46 | 3 | 6.5% | |
| 0.44–0.50 | 44 | 1 | 2.3% | |
| 0.50–0.56 | 48 | 5 | 10.4% | |
| 0.56–0.62 | 46 | 8 | 17.4% | |
| ≥ 0.62 | 47 | 11 | 23.4% | |
| **Dogs (< 0.50)** | **137** | **5** | **3.6%** | 7.9% |
| **Favourites (≥ 0.50)** | **141** | **24** | **17.0%** | 11.8% |

- Date halves (split at Dec 5): dogs 2 of 63 and 3 of 74; favourites 12 of 65 and 12 of 76. The split is the same size in both.
- By result: dogs that lost 0 of 90, dogs that won 5 of 47; favourites that lost 0 of 49, favourites that won 24 of 92. Scoring 6+ needs a win, and favourites win more often *and* win bigger.
- By total line: 5.5 → 10 of 76 (13.2%); 6.5 → 19 of 202 (9.4%). **The game total does not sort this tail; the moneyline does.** The cell the production-style Poisson rates safest (P(6+) ≤ 5.5%, driven by a 5.5 total) went 3 of 31 (9.7%).
- Favourite-minus-dog difference: +13.4 pp, two-proportion z 3.6 in sample (unclustered; the two teams of a game are not independent).
- Exact binomial checks. Dogs: P(≤ 5 of 137) is 0.09 at CLA-794's 6.78% form-dog rate and 0.23 at the 5.5% the cap implies. Favourites at ≥ 0.56: 19 of 93 (20.4%); P(≥ 19) is 0.006 at an 11% rate and 0.029 at 13%.

**Reading.** CLA-794's form panel (7,728 team-games) is right that no *form* bucket falls below about 6%. But form is a weak stand-in for the price. Sorting by the moneyline, the dog tail is 3.6% with an upper bound of 8.3%, and a 0.95–0.96 mid (4–5% implied) sits inside that interval. The flat 0.945 cap is therefore not supported on true dogs. The sample is one 25-day window, so it does not support a boost either.

### 2.2 A moneyline-conditioned prior, walk-forward (`n4_ml_logit_wf.json`)

Model: P(6+) = 1 / (1 + exp(−(a + b·(pw − 0.5)))), where pw is the de-vigged win probability. Full-sample fit a = −2.368, b = 6.553. Fit on the 128 team-games before Dec 5: a = −2.294, b = 6.421.

| pw | 0.30 | 0.35 | 0.40 | 0.45 | 0.50 | 0.55 | 0.60 | 0.65 | 0.70 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P(6+) | 2.5% | 3.4% | 4.6% | 6.3% | 8.6% | 11.5% | 15.3% | 20.0% | 25.8% |
| NO prior | 0.975 | 0.966 | 0.954 | 0.937 | 0.914 | 0.885 | 0.847 | 0.800 | 0.742 |

Test on the 150 team-games from Dec 5 (15 events), using the early-half fit:

| Model | Brier | Log loss |
|---|---:|---:|
| Train base rate (10.9%) | 0.0901 | 0.3255 |
| Poisson on the production-style team mean | 0.0894 | 0.3231 |
| **Moneyline prior** | **0.0859** | **0.3010** |

Calibration on the test half: prior below 6% → 51 team-games, predicted 4.3%, realized 3.9% (Poisson said 7.4%); prior 6% or more → 99, predicted 14.6%, realized 13.1% (Poisson 11.2%).

**Maya check.** Per-date paired Brier difference, moneyline prior minus Poisson: mean −0.0022, **t −0.37** over 11 dates, better on 4 of 11. Against the base rate: t −0.45. The direction is right and the calibration is clean, but 15 test events cannot carry a promotion. S888-2 is a shadow lead.

### 2.3 What the pool quotes say (quotes only; `p1_pool_nhl_tt55.json`, `p2_pool_nhl_tt55_ml_prior.json`)

1,614 pregame rows with width ≤ 5c:

| Recovered team mean | Rows (tickers) | Kalshi mid | Production `sharp_p` | Poisson NO price |
|---|---:|---:|---:|---:|
| < 2.6 | 160 (7) | 0.954 | 0.974 | 0.960 |
| 2.6–2.9 | 832 (18) | 0.939 | 0.961 | 0.939 |
| 2.9–3.2 | 495 (12) | 0.920 | 0.945 | 0.914 |
| ≥ 3.2 | 127 (9) | 0.893 | 0.924 | 0.887 |
| **All** | 1,614 | **0.931** | **0.955** | **0.929** |

Production `sharp_p` runs 2.4 pp above the mid on this leg; the Poisson price from the same mean is on the mid. That agrees with CLA-878 (the normal is over-confident on NHL, Poisson is level). `sharp_p` is ≥ 0.945 on 76% of rows; the mid on 27.6%.

By win probability (1,592 rows where a same-build spread row gives the win z-score):

| pw band | Rows (tickers) | Mean pw | Kalshi mid | Moneyline NO prior | Prior ≥ mid | Prior < mid − 3 pp |
|---|---:|---:|---:|---:|---:|---:|
| < 0.38 | 407 (9) | 0.353 | 0.945 | 0.965 | 100% | 0% |
| 0.38–0.44 | 665 (17) | 0.412 | 0.935 | 0.950 | 91% | 0% |
| 0.44–0.50 | 435 (15) | 0.467 | 0.916 | 0.930 | 83% | 0% |
| 0.50–0.56 | 85 (6) | 0.512 | 0.909 | 0.908 | 67% | 26% |
| ≥ 0.56 | 0 | | | | | |

- The pool holds **no favourite rows**: a favourite's over 5.5 NO is priced below the pool's 0.85 floor. The 17–23% favourite tail is a hazard only if the floor is lowered or a ticket is built by hand.
- On dog rows the moneyline prior is 1.4–2.0 pp *above* the mid. That is inside the sampling error of §2.1 and is logged, not credited.
- The CLA-794 flat cap would bind on 445 rows (15 tickers, mean team mean 2.62). Those are the strongest dogs, the rows the sharp data rates safest.

### 2.4 Revised treatment of R5 (shadow only)

```
NHL team-total over 5.5 NO:
    pw = team win probability from the sharp moneyline (de-vigged), or from a same-build spread row
    if pw is known:
        est = min(mid, 1 − P6(pw))            # P6 = moneyline prior, §2.2
        pw ≥ 0.56  → block NHL_FAV_TT_NO       # 19 of 93 scored 6+
    else:
        est = min(mid, 0.945)                  # CLA-794 flat cap as the fallback
    never use production sharp_p as est on this leg
```

On the Dec 29 11:53 PM build the five NHL rows show the difference (quotes only, nothing graded): the moneyline ceiling binds on none of them, and the flat cap binds on one.

| Leg | Mid | pw | Moneyline NO prior | est (this pass) | est (CLA-794 flat cap) |
|---|---:|---:|---:|---:|---:|
| Toronto over 5.5 NO | 0.955 | 0.392 | 0.956 | 0.955 | 0.945 |
| Buffalo over 5.5 NO | 0.935 | 0.397 | 0.954 | 0.935 | 0.935 |
| Islanders over 5.5 NO | 0.930 | 0.439 | 0.941 | 0.930 | 0.930 |
| Boston over 5.5 NO | 0.920 | 0.458 | 0.934 | 0.920 | 0.920 |
| Seattle over 5.5 NO | 0.895 | 0.500 | 0.914 | 0.895 | 0.895 |

---

## 3. L2 — in-game state for the same leg

### 3.1 State table (`n1_state_table.json`; all 1,200 team-games)

| Goals after period 1 | Team-games | P(final 6+) | | Goals after period 2 | Team-games | P(final 6+) |
|---|---:|---:|---|---|---:|---:|
| 0 | 459 | **2.0%** | | 0 | 165 | **0.0%** |
| 1 | 448 | 8.0% | | 1 | 324 | **0.6%** |
| 2 | 220 | 17.3% | | 2 | 324 | **1.9%** |
| 3 | 60 | 38.3% | | 3 | 221 | 11.8% |
| 4 | 12 | 91.7% | | 4 | 101 | 29.7% |
| | | | | 5 | 48 | 77.1% |

- **Two goals or fewer at the second intermission: 8 of 813 = 1.0%** (exact upper 95% bound 1.9%). Two of the 8 needed the shootout goal.
- **No goals at the first intermission: 9 of 459 = 2.0%** (upper bound 3.6%).
- Form dogs only (342 team-games): after P1 with 0 goals 3.2% (n 158); after P2 with ≤ 2 goals 2 of 251 (0.8%); with 3 goals 9.6% (n 52); with 4 or more 51.3% (n 39).
- Score state adds little. With 3 goals after two periods the rate is 12.5% leading by 2+, 12.7% leading by 1, 7.9% tied, 11.1% trailing by 1. Third-period scoring is 1.19 goals when leading by 2+ (empty-net goals) against 0.94 when trailing by 1.

### 3.2 Walk-forward live model (`n2_live_poisson_wf.json`)

Model: remaining goals ~ Poisson(λ · ρ_k), where λ is the strictly prior form mean and ρ_k is the share of scoring still to come after period k. P(6+) = P(remaining ≥ 6 − goals so far). ρ is fitted on the 596 team-games before Nov 12 (ρ₁ = 0.713, ρ₂ = 0.372) and tested on the 604 after.

| Model, test half | Brier | Mean prediction (realized 9.8%) |
|---|---:|---:|
| Train base rate | 0.0881 | 9.9% |
| Pregame Poisson on form λ | 0.0885 | 10.6% |
| After period 1 | 0.0723 | 11.0% |
| **After period 2** | **0.0502** | 10.1% |
| After period 2 with a score-state multiplier | 0.0502 | 10.2% |

Calibration after period 2: predicted below 2% → 255 team-games, 0.6% predicted, 0.8% realized; 2–10% → 179, 4.3% vs 1.7%; 10–30% → 100, 14.0% vs 14.0%; above 30% → 70, 53.8% vs 57.1%. After period 1: below 3% → 141, 2.1% vs 2.1%; 3–8% → 195, 5.2% vs 4.1%; 8–20% → 180, 12.7% vs 11.7%; above 20% → 88, 34.7% vs 30.7%.

Reading:
- **Pregame form has no resolution on this event** (0.0885 against a base rate of 0.0881). That is the same message as §2: form does not sort the tail.
- The live model is calibrated, and where it errs (the 2–10% bucket) it is on the safe side for a NO leg.
- The score-state multiplier adds nothing and is dropped.

### 3.3 How state gates or boosts the leg (S888-3, shadow)

| State at the check | P(6+) | Action on a team-total over 5.5 NO leg |
|---|---:|---|
| Second intermission, team has ≤ 2 goals | 1.0% | Live-eligible in shadow; leg probability 0.99 |
| First intermission, team has 0 goals | 2.0% | Live-eligible in shadow; leg probability 0.98 |
| First intermission, team has 1 goal | 8.0% | No better than pregame; do not add |
| Team has 3 goals at any intermission | 12–38% | Block. If the leg is already on a ticket, raise a post-mortem flag only (live auto-cash-out stays locked OFF) |
| Any time inside a period | n/a | Block: the table is defined at intermissions |

No live Kalshi quote for this market is on disk before the holdout, so whether the live ask leaves any value is unknown. The standing preference for pregame tickets is unchanged; this table is for late-slate waves when a game is already under way.

---

## 4. L4 and L6 — sharp-below-price on NBA line legs, and the translator against the ask (`b1_nba_line_sharp_cells.json`)

163 placed pregame legs, 8 dates, 31 games. Gap = hit − ask, z game-clustered.

| Group | Legs | Games | Hit | Ask | Gap (pp) | z | Brier ask | Brier DK latest | Brier DK open |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| TOTAL_NO (game + team) | 57 | 25 | 0.947 | 0.875 | +7.3 | 1.81 | 0.054 | 0.054 | 0.059 |
| SPREAD_NO | 67 | 25 | 0.910 | 0.868 | +4.2 | 1.01 | 0.081 | 0.086 | 0.090 |
| LINE_YES | 39 | 23 | 0.923 | 0.848 | +7.5 | 1.76 | 0.074 | 0.080 | 0.082 |

The DraftKings-line translator never beats the Kalshi ask on Brier. This extends CLA-794 R3 (`est = mid` on props) to line legs, and agrees with CLA-878's finding that a refit translator lands on the mid.

**The sharp-below flag** (translator p more than 4 pp below the ask; with a 2c quote this is CLA-794's `SHARP_BELOW_MID_LINE` at 3 pp below the mid):

| Flag basis | Side | Flagged: legs, hit, ask, gap | Unflagged: legs, hit, ask, gap |
|---|---|---|---|
| Opening line (known before any placement) | NO | **29, 0.966, 0.870, +9.6** (z 1.81) | 95, 0.916, 0.872, +4.4 |
| Latest line | NO | 13, 0.923, 0.868, +5.5 | 111, 0.928, 0.872, +5.6 |
| Opening line | YES | 12, 0.917, 0.815, +10.2 | 27, 0.926, 0.862, +6.4 |
| Latest line | YES | 11, 0.818, 0.805, +1.3 | 28, 0.964, 0.864, +10.0 |

- On NO lines the flag is null or wrong-signed: flagged spread NO legs went 17 of 17 and flagged total NO legs 11 of 12 on the opening line. **Demote it to an info flag on NO lines.**
- On YES lines the latest-line version takes the surplus away (9 of 11 against 27 of 28). With 11 legs this is weak, but it is the only cell that leans the gate's way, so the YES-line flag stays as a HOLD that forces a re-quote. CLA-794 kept three such legs blocked on Dec 28; that stays.

Maya checks: these are legs a placer chose, so every group sits above its ask; the test is the *difference* between flagged and unflagged legs, which shares that selection. The scoreboard "latest" line is the last pre-game line in a snapshot, not a verified close.

---

## 5. L5 — R4 under sharp steam (`b1_nba_line_sharp_cells.json`, `b2_nba_steam_by_lead.json`)

NO line legs, pregame, by the opening-to-latest DraftKings move:

| Move | Legs | Games | Hit | Ask | Gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| Against (≤ −1 pt) | 50 | 19 | 0.900 | 0.874 | +2.6 | 0.51 |
| Flat | 43 | 16 | 0.907 | 0.873 | +3.4 | 0.65 |
| **Toward (≥ +1 pt)** | **31** | **13** | **1.000** | 0.865 | **+13.5** | **3.15** |
| Toward ≥ 2 pt | 24 | 10 | 1.000 | 0.863 | +13.7 | 2.71 |
| Against ≥ 2 pt | 32 | 15 | 0.906 | 0.872 | +3.5 | 0.51 |

By class:

| Class | Against | Flat | Toward |
|---|---|---|---|
| TOTAL_NO | 33 of 35 (0.943 vs 0.880) | 7 of 8 (0.875 vs 0.875) | 14 of 14 (ask 0.862) |
| SPREAD_NO | **12 of 15 (0.800 vs 0.859)** | 32 of 35 (0.914 vs 0.872) | 17 of 17 (ask 0.868) |

By placement lead: placed within 2 hours of the start, against 15 of 18 (−2.5 pp), flat 17 of 20 (−0.7), toward 9 of 9; placed earlier, against 22 of 24, flat 17 of 18, toward 14 of 14.

Reading:
- **The R4 surplus is not spread evenly.** The toward-move legs carry it: 31 legs, 4.2 expected misses at their asks, none observed. Under independence at 0.865 a clean sweep has probability 1.1%.
- **Total NO does not need a steam veto**: 33 of 35 with the line against. That fits CLA-794's ranking of totals ahead of spreads.
- **Spread NO with the line against is the weak cell** (12 of 15). It matches CLA-876 (stale NBA spread NO rungs 73% against 87%) and CLA-869's S869-1, now on real placed legs at real asks.

Maya checks on S888-1:
1. **By-date paired test** (dates with ≥ 3 legs on each side): differences +49.5, +15.9, −1.3, +0.4 pp → mean +16.1, **t 1.37 on 4 dates**. Two dates carry it.
2. **Timing.** The ask is the placement ask. For a leg placed before the move, "toward" is closing-line value earned after placement, which a gate cannot see. Only 9 toward legs were placed inside 2 hours, when most of the move was known. A forward test must use the move known at placement.
3. **Clustering.** 31 legs on 13 games and 5 dates; 17 are spreads and 13 game totals.
4. **Shrinkage.** With 200 pseudo-legs at zero gap, +13.5 pp becomes +1.8 pp. That is the most this lead could carry into ticket arithmetic, and only after promotion.

---

## 6. L7 — in-play placements of the same classes (`b1_nba_line_sharp_cells.json`)

54 line legs were placed after the start (8 games, mostly the Dec 23 late waves).

| Group | Legs | Games | Hit | Ask | Gap (pp) |
|---|---:|---:|---:|---:|---:|
| TOTAL_NO | 21 | 7 | 1.000 | 0.862 | +13.8 |
| SPREAD_NO | 10 | 5 | 0.700 | 0.851 | −15.1 |
| LINE_YES | 23 | 6 | 0.783 | 0.872 | −8.9 |
| First 30 minutes of play, all groups | 17 | 3 | 0.765 | 0.854 | −8.9 |
| Later in the game | 37 | 6 | 0.892 | 0.869 | +2.3 |

The loss sits in the opening phase and on spread and YES legs, as CLA-745 and CLA-868 found on larger panels. Within NBA, in-play placements are what held CLA-794's spread NO figure down: placed pregame, NBA spread NO ran +4.2 pp here, against 7 of 10 in play. The NHL and NFL spread NO shortfalls in CLA-794 are not examined in this pass. Eight games cannot justify an exception for in-play totals. **The in-play block stays for every class** unless a state table like §3 exists for the market.

---

## 7. Integration spec — timing, staleness, and how each input gates or boosts a leg

### 7.1 Order of checks (each leg, at screen time and again at submit)

| Step | Check | Threshold | Action | Evidence |
|---|---|---|---|---|
| 1 | Standing orders | NCAAB; player NO ceiling; unprotected YES prop | Block | Standing orders; CLA-794 §2 |
| 2 | Quote shape | Bid missing or < 0.30; width > 5c (> 4c on `*PROT`); half-cent grid arithmetic | Block | CLA-637, CLA-692, CLA-781 |
| 3 | `*PROT` floor | YES ask < 0.96 | Block | CLA-794 R1 (−5.8 pp, 639 legs) |
| 4 | Trusted clock | start = min(Odds API commence, model tip); none → fail closed; now ≥ start → in-play | Block `START_UNVERIFIED` / `IN_PLAY_NO_STATE` | CLA-700, CLA-804, CLA-881; §6 here |
| 5 | Screen age | Start more than 12 h away | Hold `EARLY_BUILD_DEFER` | CLA-673, CLA-679 |
| 6 | Pool churn | Leg absent from the previous build | Hold: one bounded re-read | CLA-880 (11.7% hourly churn), CLA-881 |
| 7 | Kalshi steam | Mid down ≥ 2c since the previous build (×200 rounding, threshold −4) | Hold: re-quote | CLA-680, CLA-718, CLA-877 |
| 8 | Sharp freshness | Line leg with no sharp fetch inside one 5-minute feed cycle | Hold: re-fetch | CLA-651; see the note below |
| 9 | Injury freshness | `*PROT` leg with the injury stamp over 60 minutes old or missing | Hold: fetch at submit | CLA-881 (stamp > 6 h: −4.4 pp, shadow) |
| 10 | Sharp line against a spread NO | Sharp p down ≥ 1 pp since the previous build, or the line ≥ 1 pt against since the open | Hold: re-quote | §5; CLA-869, CLA-876 |
| 11 | Sharp below the mid | YES line: sharp p < mid − 3 pp → hold. NO line: info only | Hold / info | §4 |
| 12 | NHL team-total over 5.5 NO | §2.4 rule: moneyline ceiling, favourite block, flat-cap fallback | est / block | §2 |
| 13 | Leg probability | `est = mid` for every class; model gap is info only | — | CLA-794 R3; §4 |
| 14 | Rank within the passing set | Tie-break toward line NO legs whose line has moved ≥ 1 pt toward them (S888-1) | Shadow rank only | §5 |

Tier: any block → X; ask ≥ 0.98 → F (filler, zero tier credit); any hold → H; est ≥ 0.90 → A; otherwise B. A leg is `eligible_now` only with no block **and** no hold, whatever its tier.

**Note on step 8.** The pool's `sharp_age_min` is the cache file's age (CLA-635, CLA-801). It was 0.0 on every line row of the build tested, so the pool field cannot fire this check. The production shadow needs the Odds API fetch time per event from the 5-minute feed.

**Note on injury news.** The Odds API carries prices, not injury text. In this spec a sharp line move is the news proxy (steps 7 and 10), and status comes from the injury fetch (step 9). ESPN injury snapshots stopped on Dec 27 at 4:45 PM (CLA-808), so step 9 must fetch rather than read the archive.

### 7.2 Timeline for one slate (all times relative to the first start, T)

| Window | What runs | Why |
|---|---|---|
| First 5-minute feed snapshot of the event | Store the opening spread, total and moneyline per event | S888-1 and step 10 need the open; the pool does not carry it |
| Earlier than T − 12 h | Shortlist may be drafted; every leg is on hold | Overnight builds flip anchors and miss rungs |
| T − 8 h to T − 2 h | Build the shortlist; run steps 1–13; log shadow rows | Mids are calibrated at every horizon in this range (CLA-648, CLA-868) |
| T − 120 to T − 30 min | Injury fetch at T − 60; NHL goalie and injury reports (about 2:30 PM PT) before any NHL leg or Dabble slip is final | News hazard window (CLA-767) |
| T − 30 to T − 10 min | Final re-screen on a fresh build; one bounded re-read for new or flickering legs | Width flicker 5–14% per step in the last hour (CLA-881) |
| Submit | Recompute steps 2, 4, 7, 8, 9 on the quotes about to be used; any hold → drop or switch player, never a tighter rung | Submit quote binds (CLA-778) |
| After any start | Block every leg of that game; NHL team-total legs may be re-rated at intermissions in shadow (§3.3) | §6; CLA-868 (first 25% of a game −8.4 pp) |

---

## 8. Prototype — `stage_g888.jq` and shadow schema `cla888.shortlist_live_gate.v1`

**Executed.** The stage ran inline (the runner refuses `jq -f`), as `cat previous_pool.json current_pool.json | jq -c -s '<body of stage_g888.jq>'`. It reads two pool files and writes rows plus a summary. It places nothing, sends no RFQ, fetches nothing and opens no database. No Python port was written in this pass.

### 8.1 Feature definitions (as coded)

- `mid` = (side_ask + side_bid)/2. `width_c` = round(200·(ask − bid))/2. `dm_c` = change in the mid since the previous build, on the half-cent grid.
- `cls` from the series string, with `protected == true` (not a "PROT" substring) deciding `PROT_YES`. `grp` ∈ TOTAL_NO, SPREAD_NO, LINE_YES, PROT_YES, OTHER.
- `lead_min` and `phase_now` from start = min(`sharp_commence_utc`, `game_tip_utc`), against the build time. The pool's own `phase` and `occurrence_utc` are ignored.
- `d_sharp` = change in `sharp_p` since the previous build. `inj_age_min` from `injury_fetched_at`.
- `pw` (NHL team-total over 5.5 NO only) = mean over same-build, same-team spread NO rows of Φ(line/2.30 − Φ⁻¹(sharp_p)). `prior_no_ml` = 1 − P6(pw). `est_flatcap794` = min(mid, 0.945), kept beside `est` so the forward grader can score both.

### 8.2 Row schema

```json
{"schema":"cla888.shortlist_live_gate.v1","gen":"2026-12-29T23:53:32-08:00",
 "ticker":"KXNHLTEAMTOTAL-26DEC30TORLA-TOR6","side":"no","sport":"NHL","game_key":"26DEC30TORLA",
 "cls":"TT_no","grp":"TOTAL_NO","ask":0.97,"bid":0.94,"mid":0.955,"width_c":3,
 "est":0.955,"est_flatcap794":0.945,"pw":0.392,"prior_no_ml":0.956,
 "tier":"H","eligible_now":false,"blocks":[],"holds":["EARLY_BUILD_DEFER"],"info":["NHL_TT_DOG"],
 "lead_min":1156,"phase_now":"pregame","dm_c":0,"d_sharp":0,"sharp_p":0.9616,"sharp_age_min":0.0,
 "inj_age_min":null,"log_mult":0.03,"outcome":null}
```

Fields the production shadow must add, which no pool file carries today: `line_open`, `line_now`, `move_pts_toward` (from the 5-minute feed, for S888-1 and step 10), `sharp_fetch_age_min` (true fetch age, for step 8), and for live NHL rows `period_done`, `team_goals`, `p6_live`. `outcome` is filled after settlement by a separate grader; the stage never reads results.

### 8.3 Results of the two runs

**Fixtures** (`fix_prev888.json`, `fix_cur888.json` → `fix_out888.json`): 19 constructed legs, **19 of 19 as specified**. They cover a favourite team total (blocked), a dog team total where the moneyline ceiling binds (A at 0.946), an in-play `*PROT` leg, a leg with only an occurrence start, a one-sided book, a clean 96c `*PROT` leg (A), the same leg with a 3-hour-old injury stamp (H), a spread NO with the sharp line against (H), an exact −2c mid move (H) beside a −1.5c move (A, so no half-cent false alarm), an unprotected YES prop on a player named Protas (blocked as unprotected), a new leg (H), an NCAAB leg, a 99c filler (F), a YES team total with sharp below the mid (H), and a total NO with sharp below the mid and the line moving toward (A, two info flags).

**Real builds** (Dec 29 11:39 PM → 11:53 PM PT, 242 legs, quotes only; `shadow_g888_pool2353.json`):

| Group | X | H | F | A |
|---|---:|---:|---:|---:|
| PROT_YES | 54 | 3 | 0 | 0 |
| SPREAD_NO | 88 | 8 | 11 | 0 |
| TOTAL_NO | 41 | 10 | 1 | 1 |
| LINE_YES | 3 | 8 | 3 | 0 |
| OTHER | 11 | 0 | 0 | 0 |

- Blocks (a leg can carry several): NCAAB 135, `*PROT` under 96c 54, est under 0.85 38, wide 25, wide `*PROT` 18.
- Holds: start more than 12 h away 217; injury stamp over 60 minutes on **57 of 57** `*PROT` rows; new since the previous build 16 (6.6% in 14 minutes); sharp below the mid on a YES line 3; mid down ≥ 2c 1.
- Info: model more than 3 pp below the mid on 28 `*PROT` rows; 31 line rows with no sharp price; NHL role 3 dogs and 2 pick'em games.
- **3 of 242 legs are eligible at that hour.** An 11:53 PM build is a draft, as CLA-673 found.

---

## 9. What this means for each priority in the brief

| Priority | Finding in this pass |
|---|---|
| Protected star floors | No new outcome test. The live layer adds two holds that bind today: every `*PROT` row in the latest build carried a stale injury stamp, and 6.6% of legs were new in 14 minutes. The 96c floor and `est = mid` are unchanged |
| Right-tail breakouts | Not in the shortlist; player NO ceilings stay barred. The NHL team-level right tail is the one studied: it belongs to winning favourites (24 of 92 winners scored 6+) |
| Independent tail-total and spread boosters | NHL dog team-total over 5.5 NO: score at the mid, drop the flat cap where the moneyline is known, never take the favourite side. NBA total NO: no steam veto needed. NBA spread NO: re-quote when the line is against. Toward-move line NO legs are the shadow rank-first class |
| Dabble 16-leg accuracy | No Dabble leg was graded here. Two rules carry over: finalise at least 15 minutes before the first start with an injury fetch at that moment (CLA-778), and wait for NHL goalie reports. If Dabble lists an NHL team total, take "less" only on the moneyline dog |
| Combo multiplier efficiency | Log-multiplier per leg: a line NO at 0.865 buys 0.145; a 96c `*PROT` anchor 0.036; a 98c filler 0.016. If S888-1 survives at its shrunk +1.8 pp, six such legs post 2.39x and win 47.4% against a priced 41.9%, a ratio of 1.13 before RFQ markup. Illustration for a $5 ticket only; no stake is proposed |
| Pre-bet and post-mortem audit | Every row carries `blocks`, `holds`, `info`, both NHL estimates and the clock fields, so a miss can be attributed to a class, a stale input or a state. Post-mortem flag for NHL team-total NO legs: team has 3+ goals at an intermission |

---

## 10. Promotion criteria (all required; Blaine signs off)

1. Forward data only: games on or after Dec 30, scored from shadow rows written before the start. The Dec 27–28 holdout stays sealed for one final check.
2. **S888-1 (toward-move line NO).** The move must be the one known at placement. At least 120 forward toward legs on 40+ games and 12+ dates; hit − mid above the flat and against legs with a by-date paired t ≥ 3.0. Only then may an offset of at most +1.8 pp enter ticket arithmetic.
3. **S888-2 (NHL moneyline prior).** At least 600 forward team-games with a sharp moneyline; per-date paired Brier better than both the Poisson price and the mid at t ≥ 3.0. On Kalshi legs: 150+ team-total over 5.5 NO legs at mid ≥ 0.90, with `est` beating `est_flatcap794` on Brier. Confirm first whether the Kalshi market counts the shootout goal.
4. **S888-3 (NHL live state).** At least 100 live quotes captured at an intermission in the two eligible states, realized hit above the ask at game-clustered z ≥ 3.0.
5. **R2 demotion on NO lines.** At least 150 forward flagged NO line legs with hit − mid ≥ −1.0 pp.
6. Every variant is counted in the multiple-testing ledger: this pass made **231 outcome looks in 6 families** (`multiple_testing_ledger.jsonl`). At that count a single in-sample z of 3.15 is not evidence of an edge.

---

## 11. Limits (Maya)

- **NHL sharp sample.** 139 games in one 25-day window; 5 dog events. The interval on the dog rate (1.2–8.3%) contains both the mid-implied rate and the flat cap. The finding is that the cap is not supported, not that the mid is too low.
- **No Kalshi price history for the NHL leg.** No team-total quote exists before Dec 26, so §2.3 compares pool prices from Dec 26–29 with outcomes from Nov 27–Dec 21.
- **Shootout goal.** Final scores include it; 5 of 118 6+ team-games in the season table need it. If Kalshi excludes it, every rate above falls slightly.
- **Placed-leg selection** in §4–§6, and the placement ask can predate the line move (§5).
- **Scoreboard lines.** For 79 legs the "latest" line is the last pre-game line in a snapshot, not a verified close. 33 legs have no placement lead and are treated as pregame.
- **Stage.** The 2.30 margin SD used to recover pw reproduces the sibling extract's win z-score on all 2,756 pregame NHL spread rows (largest error 4e-7), so the recovery is exact for today's production formula and breaks if that formula changes. `d_sharp` between builds is not the open-to-current move that §5 tested. `SHARP_STALE`, `IN_PLAY_NO_STATE` and `START_UNVERIFIED` fired on fixtures only; none occurred in the real build.
- **No Python.** The jq stage is the only executed implementation.

---

## Appendix A. Files (`research/claude_architect/reports/CLA-888_scripts/`)

| File | Content |
|---|---|
| `nhl_pg888.jsonl` | 600 games: teams, final score, every goal with period, type and scoring team |
| `nhl_tg888.jsonl` | 1,200 team-games: goals through periods 1–3, regulation + overtime goals, final, opponent goals, strictly prior form means |
| `n1_state_table.json`, `n2_live_poisson_wf.json` | §3 |
| `n3_sharp_dog.json`, `n3b_sharp_dog_halves.json`, `n4_ml_logit_wf.json` | §2.1, §2.2 |
| `p1_pool_nhl_tt55.json`, `p2_pool_nhl_tt55_ml_prior.json` | §2.3 (quotes only) |
| `sb888.jsonl`, `lead888.jsonl`, `nbl888.jsonl` | Scoreboard lines, placement leads, and the placed NBA line-leg join |
| `b1_nba_line_sharp_cells.json`, `b2_nba_steam_by_lead.json` | §4–§6 |
| `stage_g888.jq`, `shadow_g888_pool2353.json`, `fix_prev888.json`, `fix_cur888.json`, `fix_out888.json` | §8 |
| `multiple_testing_ledger.jsonl`, `README.md` | Look counts; program notes |

## Appendix B. Method notes

- **Cell statistic:** n, games, hit, mean ask, 100·Σ(y − ask)/n, z = Σ(y − ask)/√Σ_games(Σ(y − ask))², Brier.
- **Poisson tail:** P(X ≥ k) = 1 − Σ_{i<k} exp(i·ln λ − λ − ln i!).
- **Logistic fit:** 25 Newton steps on two parameters, inline.
- **Normal CDF:** Abramowitz–Stegun 26.2.17; inverse by 40 bisection steps.
- **Team codes:** ESPN GS, NO, NY, SA, UTAH, WSH map to Kalshi GSW, NOP, NYK, SAS, UTA, WAS. Line-table dates are UTC, so a Kalshi date token is matched to the same day or the next.
