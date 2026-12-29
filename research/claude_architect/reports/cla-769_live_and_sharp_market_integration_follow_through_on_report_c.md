# CLA-769 — Live and sharp-market integration: follow-through on CLA-735 (failure-mode review of CLA-713 gate v2), pass 2

Date: 2026-12-28, 10:06 to about 10:25 AM PT. Author: Claude Architect, Worker 4. Personas: Devon built, Maya red-teamed, Sora wrote the mechanism hypothesis.

Research, spec and shadow prototype only:
- I opened no database (no `*.db`, `-wal`, `-shm` or snapshot file).
- I made no network call and sent no order or RFQ.
- I edited no production file, restarted nothing and ran no git command.

Every graded outcome is from a game dated Dec 3–26, 2026, so the Dec 27+ holdout stays sealed. All numbers come from inline `jq`; the Python prototype beside this report is **not executed**. **0 promotions.**

Scripts, extracts and the multiple-testing ledger are in `reports/CLA-769_scripts/` (see its `README.md`).

## Executive summary

1. **CLA-735's "moved leg" effect is one-sided. It is all steam *against* the leg.**
   - Steam here is the submit mid minus the screen mid 90 minutes earlier, for pregame placed legs, counting each leg once at its first placed copy.
   - Legs whose price fell 2c or more: **113 legs, 73 games, 13 dates. Hit 69.9% vs an 82.6% submit mid (−12.6 pp), game-clustered z −2.52, date t −2.97.** 34 misses vs 19.7 expected.
   - Core sports only (no NCAAB): 83 legs, −14.2 pp, date t −3.52.
   - The sign holds in both halves: h1 −8.8 pp (46 legs), h2 −15.3 pp (67 legs).
   - Legs whose price *rose* 2c or more are null: 202 legs, −1.2 pp, z −0.51. **Steam toward the leg earns no boost.**
2. **In the full tracker universe, the market prices the fall correctly. So the placed-leg loss is a selection effect.**
   - Tracker data: NBA and NHL props at a screen mid of 0.80 or more.
   - Legs that fell 1.5c or more after the screen: 507 legs, 135 games. They ran **−1.1 pp against the later mid (z −0.6)**, against −3.5 pp versus the stale screen mid.
   - So the later mid is a calibrated price. The builder lost only on the falling legs it *chose to keep*.
3. **Mechanism (new, S769-1): the price fell, but the production model did not.**
   - Placed pregame legs were joined to the production `model_p` at entry from `legs_all.jsonl`.
   - **Steam against 2c+ *and* model_p at least 5c above the submit mid: 30 legs, 24 games, 7 dates. Hit 46.7% vs a 78.3% mid (−31.7 pp), z −2.56, date t −2.52.** 16 misses vs 6.5 expected.
   - Steam against with the model near the mid (within ±5c): 61 legs, **+0.3 pp. Calibrated.**
   - Model 5c+ above the mid with no steam against: 295 legs, −0.1 pp. Calibrated to the mid; the model overstates by 8.1 pp.
   - The cell gets stronger as the model gap widens: −9.8 pp at a gap of 0c or more, −19.9 at 3c, −31.7 at 5c.
   - Brier on the cell: mid 0.340, model 0.400. The model is worse than the mid everywhere. This is the CLA-181–212 `min(model, mid)` result, now seen at its sharpest point.
4. **The plausible cause is in the code.**
   - `prewarm_pool.py:1040-1049` ranks pregame legs by `rank_p = 0.5·best_p + 0.5·ask`.
   - `best_p` blends `model_p` with a `sharp_p` taken from prop caches that may be up to 720 minutes old (`load_sharp_payloads(..., prop_max_age_min=720.0)`, lines 576–577 and 615).
   - So when a Kalshi price falls and the model does not, `rank_p` falls by only half the move, and the leg stays near the top of the pool.
   - This is a hypothesis about the Dec 3–26 builders. Not every placed ticket came from today's prewarm code.
5. **Today's rules already remove almost all of these legs.**
   - All 29 strict-legal pregame steam-against legs were `*PROT` YES under 96c, which F2 (the 96c submit-mid floor) already swaps.
   - The 30 S769-1 legs by strict code:

     | Code | Legs | Note |
     |---|---:|---|
     | NCAAB | 14 | including all 4 alt-spread NO, the moneyline YES, the spread YES and the 8 total-floor YES legs |
     | Player NO | 13 | |
     | Unprotected YES | 1 | |
     | Strict-legal | 2 | both `*PROT` YES under 96c, already swapped |

     **No leg in the cell would survive today's rules.**
   - Ticket replay: removing every pregame steam-against copy turns 1 win into 2 (222 tickets). Adding it to the 96c floor gives 23 wins, the same as the floor alone.
   - **S769-1 is therefore a guard and a ranking fix, not a source of new wins on old tickets.** It matters when the pool widens and for team markets, whose steam is not measured today.
6. **Injury news does not mispredict once the price has moved.**
   - Placed legs whose injury label changed between screen and submit: 344 legs, +1.1 pp (z 0.51).
   - Tracker legs whose label changed: 89 legs, between +0.9 and +3.7 pp against the later mid.
   - Keep the news REQUOTE as a safety step. It is not a veto.
   - One thin warning: Day-To-Day players at a 0.95+ mid hit 8 of 9 against a 96.5% mid.
7. **H735-A (tail NO below the BP-88 floor) gets a distance certificate, not a rule.**
   - I joined 53 placed NBA game-total legs to the ESPN closing total (σ = 17.4 points over 344 games).
   - Below-floor NO legs sat **1.13 SD above the close on average**. They hit 90.6% against an 85.1% mid and an 86.4% Normal-model price (32 legs, 19 games).
   - **The mid already prices the distance.** The excess hit is not a distance mispricing.
   - The absolute 255.5 floor passes 4 of the 36 NO legs. A relative certificate, line ≥ close + 1.0 σ, passes 26, and 25 of them hit.
   - This goes to Maya as an extra certificate field. It does not lower the floor.
8. **S735-3 (Dabble tie-break against NHL points NO) is retired.**
   - On the tracker universe, NHL points NO at 90–95c ran **+0.7 pp (450 legs, 96 games)**. NBA NO at 96.5c+ ran −0.6 to −2.4 pp.
   - The CLA-713 replay misses were NHL legs only because they had the lowest mids. Sorting by mid already handles it.
   - New watch item: NBA rebounds NO at 95–96.5c ran −5.1 pp (94 legs, z −1.71).
9. **Multiplier efficiency.** S769-1 legs have kappa about 3.1 (ln 0.467 / ln 0.783), the worst family measured in this lineage (`*PROT` under 96c: 1.44; NHL puck-line NO: 1.57). Each such leg multiplies the ticket's win probability by 0.60 and adds only 1.28x to the payout.
10. **Ledger:** 174 cells in 9 families, Bonferroni |z| 3.63. The largest non-degenerate |z| is 2.83, and the S769-1 cell's is 2.56. **0 survivors, 0 promotions.** S769-1 is post hoc (a direction split of CLA-735's pre-registered "moved" cell, then a model-gap split) and stays shadow-only.

## 1. Scope, lineage, what is new

- **Lineage:** CLA-667 → CLA-713 (gate v2) → CLA-735 (failure-mode review: strict G7 mirror, unique-leg dedupe, re-quote counterfactual, prior copies, kappa) → this pass.
- **Not repeated from CLA-735:**
  - the strict G7 table (§4.1);
  - the `*PROT` bands (§4.2);
  - prior copies (§4.5);
  - kappa by family (§4.6);
  - per-slate supply (§4.7);
  - the blind-spot table (§4.9).
- **Not repeated from CLA-667/713:** the honest-steam class table on the tracker universe. It is quoted once in §4.2 for contrast only.
- **New in this pass:**

| # | Test | Why it matters for winning legs |
|---|---|---|
| A | Steam direction split of CLA-735's moved cell, pregame, first copy, with date t | Gate: which moves predict misses at submit |
| B | Universe vs placed contrast (post-screen steam judged against the later mid) | Market information or builder selection? |
| C | Steam × production model gap (`legs_all.jsonl` join) | Mechanism, and an honest pre-bet feature |
| D | Injury label transitions on placed and tracker legs | News timing gate |
| E | Ticket counterfactual with steam-against removal | Combo hit rate and money |
| F | NBA total legs joined to the ESPN close (σ units) | H735-A certificate for extreme tail-total boosters |
| G | Dabble 16 band calibration on 4,000+ tracker legs | S735-3 retest, Dabble accuracy |

Sports: NBA, NHL, NFL and NCAAF appear among the placed legs. NCAAB appears only as a banned family (shown where it changes a count). MLB is out of season. There are no soccer, tennis or UFC rows.

## 2. Data and method

**Placed legs:** `CLA-735_scripts/pl735b.jsonl`.
- 10,772 ticket-legs on 273 tickets, Dec 3–26, with the strict mirror code `g7` and reason `r2`.
- Valid book means bid ≥ 0.30 and width ≤ 8c. `p` is the submit (fill-book) mid.
- `sc` = round(100 × (submit mid − screen mid)). The screen mid is the tracker quote 90 minutes before placement, CLA-713's "honest" steam: both quotes are known at submit.
- `sc` exists for 2,361 of the 4,413 pregame unique legs.

**Unique leg:** the earliest placed copy of each ticker:side (`group_by(.leg) | map(min_by(.ts))`). So the steam tests are measured on *first* placements, not re-copies.

**Pregame:** `r2 != "IN_PLAY"`. In-play steam-against legs are reported separately: 18 legs, 18 hits.

**Statistics:**
- Game-clustered z = Σ(y − p) / sqrt(Σ_game (Σ(y − p))²).
- Date t = one-sample t over per-date Σ(y − p).
- h1 is Dec 3–14 and h2 is Dec 15–26.

**Tracker universe:** `CLA-667_scripts/legs667.jsonl`, NBA and NHL props only (NCAAB excluded), graded Dec 3–26.
- `mD` is the screen mid at T−3 h and `mP` is the last pre-tip mid.
- `s_L = mP − mD` is post-screen steam. `injD`/`injP` are the injury labels at the screen and at the last quote.

**Model join:** `research/loss_autopsy/legs_all.jsonl` (12,418 ticket-legs, Dec 1–25).
- The first non-null `model_p` per ticker:side is the production model probability recorded at entry, so it is known pre-bet.
- It joins 2,661 of the 4,413 pregame unique legs; 2,094 have both `model_p` and `sc`.

**NBA close:** 344 ESPN summaries (`data/raw/nba_v2/summary/4019*.json`).
- `pickcenter[0].overUnder` is joined by local date and team codes. 53 of 95 unique placed NBA total legs join; Dec 23–25 are mostly missing from the summaries.
- All 53 joined legs reproduce their recorded outcome from the rung and the final score.
- The ESPN close is *after* most placements. Here it stands in for the live Odds API total at submit, so §4.6 carries a small look-ahead.

**Walk-forward:** every rule is a fixed threshold. h1 → h2 replication is the walk-forward split.
- One fitted quantity, the shrunk steam-against offset in §4.1, is fit on strictly earlier dates only.

## 3. Failure modes found (Maya)

| # | Defect | Effect | Fix |
|---|---|---|---|
| D1 | CLA-735 tested `|steam| ≥ 2c` and proposed a moved-leg veto in both directions | Steam *with* the leg is null (−1.2 pp, 202 legs). A symmetric veto would pass winners at no gain | Make the veto one-sided (steam against only) |
| D2 | The gate takes a falling leg at the submit mid. CLA-645 found the current mid calibrated in the universe | True in the universe (−1.1 pp, §4.2) but false on placed legs (−12.6 pp). The selection step breaks the calibration | Condition the veto on the model gap (S769-1), not on steam alone |
| D3 | The builder's `rank_p = 0.5·best_p + 0.5·ask` (`prewarm_pool.py:1040-1049`) keeps half of a stale model's opinion. Prop sharp caches are accepted up to 720 min old (line 577) | A leg whose Kalshi price falls loses only half its rank (mechanism hypothesis, §4.3) | Rank on `min(model_p, mid)` when steam ≤ −2c (spec S769-R; needs Blaine's sign-off) |
| D4 | Steam is unmeasured for team markets (no tracker screen quote). 47% of pregame unique placed legs have no `sc` | S769-1 is blind exactly where today's legal multiplier comes from: tail NO, team totals, alt spreads | Use the pool-build quote as the screen mid when the tracker has none. Snapshot and hash the pool at build time (CLA-725: `latest_pool.json` is rewritten mid-run) |
| D5 | Game-odds freshness in `load_sharp_payloads` is file mtime (poll time), not the book's `last_update` | A cached payload can be fresh by mtime while the book quote inside it is old | Record per-book `last_update` in the pool row. Flag `SHARP_GAME_STALE` when it is over 20 min (warn only) |
| D6 | S735-3 was built from 15 slips that share legs | The universe test reverses it (§4.5) | Retire S735-3 |

## 4. Results

### 4.1 Steam direction on placed pregame legs (unique first copies, valid books)

| Steam since screen | Legs | Games | Dates | Hit | Mid | Gap (pp) | z | Date t | Misses vs expected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **AGAINST (≤ −2c)** | **113** | **73** | **13** | **69.9%** | **82.6** | **−12.6** | **−2.52** | **−2.97** | **34 vs 19.7** |
| AGAINST, core (no NCAAB) | 83 | 47 | 12 | 68.7% | 82.9 | −14.2 | −2.44 | −3.52 | 26 vs 14.2 |
| FLAT (−1 to +1c) | 2,046 | 272 | 13 | 86.8% | 86.1 | +0.7 | 0.79 | 1.04 | 270 vs 283.9 |
| WITH (≥ +2c) | 202 | 85 | 12 | 85.6% | 86.9 | −1.2 | −0.51 | −0.41 | 29 vs 26.5 |

**By half (AGAINST):**

| Half | Legs | Games | Gap (pp) | z | Date t |
|---|---:|---:|---:|---:|---:|
| h1 | 46 | 37 | −8.8 | −1.23 | −1.11 |
| h2 | 67 | 36 | −15.3 | −2.21 | −3.30 |

**By submit mid (AGAINST):**

| Submit mid | Legs | Gap (pp) | z |
|---|---:|---:|---:|
| < 0.90 | 100 | −14.4 | −2.62 |
| ≥ 0.90 | 13 | +0.7 | null |

**Magnitude buckets** (all phases, unique first copies). There is no dose-response beyond −2c: the effect is a step at −2c.

| Steam (c) | ≤ −4 | −3 to −2 | −1 | 0 | +1 | +2 to +3 | ≥ +4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Legs | 26 | 105 | 500 | 1,041 | 528 | 133 | 82 |
| Gap (pp) | −5.6 | −9.5 | −0.3 | +0.6 | +1.6 | −3.0 | +1.8 |

**Other cuts:**
- **Lead:** steam-against legs placed 120+ minutes before tip ran −14.6 pp (47 legs); those placed inside 120 minutes ran −5.5 pp (84 legs).
- **In play:** the 18 in-play steam-against legs all hit. In-play price moves follow game state, not information, so they are excluded from S769.
- **Re-copies** (each later copy of a leg on the slate): steam-against −7.3 pp (140 copies), steam-with **−7.6 pp (212 copies)**. The second number repeats CLA-765's "re-buy after a rise" result and is not counted as new.
- **Walk-forward shrunk offset** (prior n0 = 20, strictly earlier dates, scored Dec 9–26):
  - Sample: 100 steam-against legs in 44 games.
  - Brier 0.1792 at the mid and 0.1738 with the offset (Δ −0.0054, SE 0.0087).
  - The fitted offset moved from −6.8 to −8.9 pp.
  - The adjustment is right in sign but not significant. A veto or SWAP is the simpler action.

### 4.2 Universe contrast: is the fall information or selection?

Tracker legs: NBA and NHL props, screen mid ≥ 0.80.

| Post-screen steam (`s_L`) | Legs | Games | Hit | Screen mid | Last mid | Gap vs screen | z | Gap vs last | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **AGAINST (≤ −1.5c)** | 507 | 135 | 83.4% | 87.0 | 84.5 | −3.5 | −2.03 | **−1.1** | **−0.60** |
| FLAT | 7,116 | 191 | 88.8% | 88.4 | 88.4 | +0.4 | 1.05 | +0.4 | 0.95 |
| WITH (≥ +1.5c) | 673 | 114 | 89.6% | 86.4 | 88.6 | +3.2 | 2.83 | +1.0 | 0.93 |

- **By half, AGAINST vs the last mid:** h1 −2.4 pp (299 legs), h2 +0.9 pp (208 legs).
- **Reading:** in the universe, a falling leg ends up correctly priced at its new mid. On placed legs, a falling leg misses its new mid by 12.6 pp. The difference, about 11 pp, is the builder's selection.
- **For reference only** (CLA-667 territory; honest T−6h → T−3h steam judged at the T−3h mid): DN2 +3.3 pp (328 legs, z 1.99), UP2 −2.5 pp (298 legs, z −1.38). That is mild mean reversion and is not used here.

### 4.3 Mechanism: steam × production model gap (S769-1)

Placed pregame unique legs with both `model_p` and `sc` (2,094 legs):

| Steam | Model − mid | Legs | Games | Hit | Mid | Model | Gap vs mid | z | Brier mid / model |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **AGAINST** | **≥ +5c** | **30** | **24** | **46.7%** | **78.3** | **86.8** | **−31.7** | **−2.56** | 0.340 / 0.400 |
| AGAINST | within ±5c | 61 | 43 | 86.9% | 86.5 | 88.1 | +0.3 | 0.07 | 0.115 / 0.112 |
| FLAT | ≥ +5c | 270 | 118 | 79.3% | 79.1 | 87.4 | +0.1 | 0.05 | 0.160 / 0.166 |
| FLAT | within ±5c | 1,530 | 190 | 88.6% | 87.7 | 88.4 | +0.8 | 0.95 | 0.099 / 0.099 |
| FLAT | ≤ −5c | 42 | 26 | 90.5% | 90.0 | 82.9 | +0.5 | 0.13 | 0.085 / 0.091 |
| WITH | ≥ +5c | 25 | 20 | 76.0% | 78.6 | 86.9 | −2.6 | −0.28 | 0.193 / 0.193 |
| WITH | within ±5c | 126 | 59 | 89.7% | 88.5 | 89.1 | +1.2 | 0.40 | 0.094 / 0.095 |

**Robustness of the S769-1 cell:**

| Cut | Legs | Games | Dates | Gap (pp) | z | Date t |
|---|---:|---:|---:|---:|---:|---:|
| All | 30 | 24 | 7 | −31.7 | −2.56 | −2.52 |
| h1 | 20 | 17 | 3 | −27.8 | −1.83 | −1.55 |
| h2 | 10 | 7 | 4 | −39.4 | −1.84 | −2.25 |
| NBA | 10 | 7 | 4 | −39.4 | −1.84 | −2.25 |
| NHL | 6 | 6 | 3 | −38.6 | −1.63 | −3.36 |
| NCAAB (banned) | 14 | 11 | 3 | −23.2 | −1.21 | −1.08 |
| Core, no NCAAB | 16 | 13 | 7 | −39.1 | −2.44 | −3.53 |
| Player NO (banned) | 13 | 11 | 6 | −39.0 | −2.39 | −2.87 |
| NCAAB total-floor YES (inside the NCAAB row) | 8 | 5 | 3 | −40.1 | −1.28 | — |
| NCAAB alt-spread NO (inside the NCAAB row) | 4 | 4 | 1 | −10.4 | — | — |
| Strict-legal (`*PROT` YES under 96c) | 2 | 2 | 1 | 1 of 2 hit | — | — |

**Threshold grid** (steam ≤ −c, model − mid ≥ m):

| Steam c | Model gap m | Legs | Gap (pp) | z |
|---:|---:|---:|---:|---:|
| 1 | 0.05 | 103 | −8.3 | −1.50 |
| 2 | 0.00 | 79 | −9.8 | −1.86 |
| 2 | 0.03 | 47 | −19.9 | −2.44 |
| **2** | **0.05** | **30** | **−31.7** | **−2.56** |
| 2 | 0.08 | 14 | −27.0 | −1.67 |
| 3 | 0.05 | 11 | −20.9 | −1.44 |
| 4 | 0.05 | 6 | −27.7 | −1.39 |

**Reading:**
- The effect needs both conditions.
  - A falling price with an agreeing model is calibrated (+0.3).
  - A disagreeing model with a flat price is calibrated to the mid (+0.1).
  - Together they give −31.7 pp.
- The model gap shows a dose response from 0 to 5c. The grid was explored after seeing the data, so 2c/5c is a chosen point, not a pre-registered one.
- **Sora's mechanism:**
  - A falling price usually means news the model has not absorbed: a minutes cut, a role change, a late scratch or a goalie swap.
  - A builder that keeps half of the model's view ranks the leg as an "edge" exactly when the market knows more.
  - This is the textbook stale-quote adverse-selection pattern. Here our own model plays the stale quote.
- **Supply under today's rules:**
  - All 29 strict-legal pregame steam-against legs (first steam-against copy) were `*PROT` YES under 96c, which the 96c floor already swaps.
  - Inside the S769-1 cell, only 2 legs pass the strict mirror. Both are `*PROT` YES under 96c (Dec 25), which the 96c floor already swaps. The cell's core-sport evidence is NBA and NHL player NO (13 legs) plus 1 unprotected YES.
  - So the evidence comes from families that are banned today. Transferring it to legal families is an assumption the forward test must check (§8).

### 4.4 Injury news timing

**Placed legs, news label changed between screen and submit:**

| Cut | Legs | Games | Gap (pp) | z |
|---|---:|---:|---:|---:|
| News changed, all | 344 | 44 | +1.1 | 0.51 |
| News changed, legal | 18 | 12 | +6.3 | 1.17 |
| No change | 4,125 | 331 | 0.0 | −0.03 |
| By family: player NO | 172 | 39 | −0.7 | |
| By family: `*PROT` YES | 18 | 12 | +6.3 | |
| By family: standard YES | 154 | 16 | +2.6 | |

**Tracker universe, label at screen → label at last quote, judged against the last mid:**

| Transition | Legs | Games | Gap (pp) |
|---|---:|---:|---:|
| Same | 6,864 | 92 | −0.1 |
| Cleared to "Not listed" | 64 | 14 | +0.9 |
| Added (DTD or Q) | 25 | 4 | +3.7 |
| No label (mostly NHL) | 1,343 | 100 | +2.4 (z 2.31) |

**Dabble band, screen mid ≥ 0.95:**

| Label | Legs | Hit | Mid |
|---|---:|---:|---:|
| Not listed | 636 | 95.0% | 96.1 (−1.1 pp) |
| Day-To-Day | 9 | 88.9% | 96.5 |

**Reading:**
- Once the Kalshi price has had time to absorb a status change, the leg is calibrated.
- The REQUOTE on news stays as a safety step. It exists because Kalshi lags ESPN by 10–20 minutes (CLA-114), so a re-read 20 minutes after the news stamp is the timing rule.
- Out players are already dropped by the pool's injury gate.
- Day-To-Day at 95c+ is a watch item (n = 9), not a rule.

### 4.5 Dabble 16: band calibration (tracker universe, screen mid ≥ 0.90)

**Calibration by series, side and band:**

| Series:side | 90–95c legs | gap | 95–96.5c legs | gap | 96.5c+ legs | gap |
|---|---:|---:|---:|---:|---:|---:|
| NHL points NO | 450 | **+0.7** | 26 | +0.7 | 7 | (7/7) |
| NBA threes NO | 452 | +1.2 | 90 | +1.2 | 54 | −2.4 |
| NBA assists NO | 283 | +0.6 | 76 | −0.8 | 77 | +0.4 |
| NBA points NO | 370 | −0.3 | 69 | −2.8 | 39 | +0.4 |
| **NBA rebounds NO** | 348 | +1.8 | **94** | **−5.1 (z −1.71)** | 59 | −2.0 |
| NBA rebounds YES | 248 | +1.5 | 23 | −4.1 | — | — |
| NBA assists YES | 154 | −2.8 | 36 | (36/36) | 28 | −0.5 |

**NHL points NO, 90–95c, by half:**

| Half | Legs | Gap (pp) |
|---|---:|---:|
| h1 | 328 | −1.6 |
| h2 | 122 | +7.1 (1 miss) |

**All NBA NO by band and half:**

| Band | h1 | h2 |
|---|---|---|
| 96.5c+ | −1.2 pp (119 legs) | −0.6 pp (110 legs) |
| 95–96.5c | −2.0 pp (169 legs) | −1.8 pp (160 legs) |

**Reading:**
- S735-3's premise (NHL points NO under 95c is the weak Dabble class) fails on 450 legs. The six NHL misses in CLA-713's 15 replay slips came from the lowest mids, not from a class defect. **Sort by mid; no sport tie-break.**
- The consistent soft spot is NBA NO at 95–96.5c, −1.9 pp across both halves (329 legs), led by rebounds. For a 16-leg slip, about 0.3 extra expected misses would come from filling with 95–96.5c NBA rebounds NO.
- Watch item S769-D1, shadow: when a 96.5c+ leg or a 90–95c leg with a cushion is available for the same slot, do not pick a 95–96.5c NBA rebounds NO.
- Every slip stays exactly 16 legs. NHL slates still wait for the ~2:30 PM PT goalie and injury report.

### 4.6 H735-A: below-floor tail NO and distance from the close (NBA)

The residual SD of (final total − ESPN close) over 344 NBA games is 17.41 points (mean −0.19). For a NO leg on "total ≥ k", the distance is zc = (k − 0.5 − close)/17.41, and the Normal price is Φ(zc).

**By floor status:**

| Leg set | Legs | Games | Mean zc | Hit | Mid | Normal | Brier mid / Normal |
|---|---:|---:|---:|---:|---:|---:|---|
| Tail NO at or above the 255.5 floor | 4 | 4 | 1.41 | 4/4 | 90.1 | 91.5 | 0.010 / 0.008 |
| **Tail NO below the floor** | **32** | **19** | **1.13** | **90.6%** | **85.1** | **86.4** | 0.089 / 0.084 |
| Game-total YES (banned booster) | 17 | 13 | 0.98 | 94.1% | 84.0 | 82.9 | 0.076 / 0.080 |

**NO legs by zc:**

| zc | Legs | Hit | Mid | Normal |
|---|---:|---:|---:|---:|
| < 1.0 | 10 | 80.0% | 81.8 | 81.4 |
| 1.0–1.5 | 23 | 95.7% | 86.8 | 88.3 |
| ≥ 1.5 | 3 | 3/3 | 89.7 | 95.2 |

**Reading:**
- The Kalshi mid and a plain Normal around the DraftKings/ESPN close agree within about 1.3 pp. The mid is not ignoring the distance, so H735-A's +7.8 pp is not a "line far from the close" mispricing that a certificate could harvest.
- The absolute floor is a poor certificate. A 255.5 line is 2.4 σ above a 213.5 close but only 0.9 σ above a 240 close.
- **Proposed certificate field for Maya (H735-A v2):** `zc_close = (line − total_now)/17.4 ≥ 1.0`, computed from the Odds API consensus total at submit. It would be *added to* the BP-88 floor, not replace it.
- On these 36 legs, zc ≥ 1.0 passes 26 legs (25 hit, about 3.4 misses expected). With 19 games this is not significant.
- NHL has no close total on disk, so NHL tail NO (16 below-floor legs in CLA-735) stays untested here.

### 4.7 Ticket counterfactual (222 tickets with mid and ask on every leg)

| Remove | Tickets | Median legs | Median posted | Wins | Expected | Date t | Posted $ real | Posted $ expected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nothing (as placed) | 222 | 36 | 228x | 1 | 3.95 | −2.27 | $7.33 | $243.89 |
| pregame steam-against copies | 222 | 35 | 177x | 2 | 4.30 | −2.60 | $98.93 | $248.91 |
| `*PROT` YES under 96c | 219 | 31 | 100x | 23 | 13.71 | 1.05 | $250.66 | $292.78 |
| both | 219 | 29 | 85x | 23 | 14.08 | 1.01 | $250.66 | $295.72 |

- The "nothing" and `*PROT` rows reproduce CLA-735 §4.3 exactly, which checks the extract.
- The 220 pregame steam-against copies sat on 119 tickets.
- Old tickets carried 6+ misses each, so removing a 2–5% slice of legs rarely changes a ticket's outcome.
- The posted-dollar columns are posted products of asks, not RFQ fills (CLA-290: about $0.40 per $1 on big tickets), and exclude fees.

## 5. Live and sharp-market integration spec (timing, staleness, gate and boost)

### 5.1 Timeline per leg

| Time | Input | Source | Staleness check |
|---|---|---|---|
| Pool build (T_b) | Kalshi bid/ask/mid (screen quote), `model_p` and its file stamp, `sharp_p` and cache ages, injury labels | `prewarm_pool.py`, `data/predictions/*.json`, Odds API cache | Snapshot and hash the pool file at build (CLA-725 rewrite trap); store `book_last_update` per sharp row (D5) |
| T_s − 90 min, or T_b if later | Screen mid for steam | tracker, else pool snapshot | Screen quote must have bid ≥ 0.30 and width ≤ 8c, else steam is NOT_EVALUATED |
| Within 20 min of submit | Odds API game odds (h2h, spreads, totals) | `load_sharp_payloads` (20 min max, by mtime) | `SHARP_GAME_STALE` if the book `last_update` is over 20 min old. On the 5M plan, poll candidate games every 5 min inside T−90 |
| Within 60 min of submit | Odds API props | prop caches | **Flag over 60 min** (today 720 min is accepted). A stale `sharp_p` must not enter `best_p` |
| Submit (T_s) | Fresh Kalshi book GET within 60 s of the order | placer | Valid book or REQUOTE |
| Submit | Injury status | ESPN / NBA PDF | If changed within 20 min before submit, REQUOTE after the 20 min Kalshi lag (CLA-114) |
| Submit | Phase | Odds API `commence_time` (never the Kalshi fallback, 3 h late; CLA-649) | Live → LTT block (CLA-763); unknown → block |
| NHL slates | Goalie confirmation | ~2:30 PM PT report | For NHL tail NO boosters and NHL props, take the screen quote after confirmation, or treat any steam since as NOT_EVALUATED |

### 5.2 Decision order (pre-bet, dry-run shadow)

1. Strict standing mirror `g735_strict_g7` → **BLOCK**. This mirrors the placer: NCAAB, unprotected YES props, player NO, period NO, tail NO under the BP-88 floor.
2. Phase live or unknown → **BLOCK**.
3. Invalid book → **REQUOTE**.
4. `*PROT` YES with submit mid < 0.955 → **SWAP** (in force).
5. **S769-1 (shadow):** pregame, `steam_c ≤ −2` and `model_p − mid_submit ≥ 0.05` → would-be **SWAP**.
6. S735-1 (shadow): prior copies on the slate ≥ 5 → would-be **SWAP**.
7. News changed → **REQUOTE** (safety step only).
8. Staleness flags → **WARN**.

Every SWAP switches to a *different player* at the same or a safer rung, never to a tighter rung on the same player. That applies especially when a safer rung is at its exposure cap.

- **Boosts: none.**
  - Steam toward the leg is null (−1.2 pp).
  - Steam-with re-copies run −7.6 pp (CLA-765).
  - The book move passes through to the Kalshi mid one for one (CLA-113, CLA-643).
  - So no live, sharp or news signal earns a probability boost above the current mid. **The current mid is the leg probability.** The model can only lower it: `p_use = min(model_p, mid)`.
- **Ranking spec S769-R:** for pregame legs, rank on `min(model_p, mid)` rather than `0.5·best_p + 0.5·ask`. Evidence:
  - FLAT legs with the model 5c+ above the mid were calibrated to the mid (+0.1); the model overstated by 8.1 pp.
  - The S769-1 cell shows the cost of the blend.
  - This changes production ranking code, so it needs Blaine's explicit sign-off. It is written here as a spec only.

### 5.3 Pseudocode

```text
for leg in pool_snapshot(hash=H):
    screen = tracker_mid(leg, ts_submit - 90min) or leg.build_mid      # NOT_EVALUATED if book invalid
    book   = kalshi_book(leg, fresh_within=60s)
    mid    = (book.bid + book.ask)/2
    steam  = round(100*(mid - screen))
    gap    = leg.model_p - mid                    # model file stamp recorded; WARN if > 360 min old
    row    = s769_leg_gate(leg, g7_code=strict_g7(leg), phase=phase_from_odds_api(leg),
                           prior_copies=count_prior(leg, slate), sharp ages...)
    write immutable pre-bet snapshot row (schema cla769.steam_model_gate.v1)   # never --skip-audit
ticket: Protected Picks on; every YES prop is *PROT; stake in dollars as Blaine requested
post-mortem (daily): join y; report S769-1 / S769-2 cells on unique first copies, game z and date t
```

The prototype is `CLA-769_scripts/cla769_steam_model_gate.py` (`s769_leg_gate`, NOT EXECUTED).

## 6. Impact by priority

| Priority | What this pass changes |
|---|---|
| Protected star floors (`*PROT` YES) | None. All legal steam-against legs were under 96c and are already swapped. Keep the 96c submit-mid floor |
| Right-tail breakouts | None tested. Player NO ceilings stay banned. S769-1's worst family was banned player NO (−39 pp), consistent with the ban |
| Independent extreme tail-total boosters | H735-A v2 certificate field `zc_close ≥ 1.0` for Maya. The mid already prices distance, so no edge claim. Steam on team markets must be measured (D4) before S769-1 can guard them |
| Dabble 16 accuracy | Retire S735-3. Watch NBA NO at 95–96.5c (−1.9 pp, both halves) and Day-To-Day at 95c+. Always 16 legs |
| Combo multiplier efficiency | S769-1 legs have kappa about 3.1, the worst measured; each one costs 40% of the ticket's win probability for 1.28x |
| Pre-bet audit | Add `steam_c`, `model_minus_mid`, `sharp_*_age_min`, `model_age_min` and `rank_p_spec` to the immutable snapshot |
| Post-mortem audit | Report S769-1/S769-2 on unique first copies. Separate in-play steam, where all 18 legs hit |

## 7. Shadow-output schema (`cla769.steam_model_gate.v1`)

```json
{"schema":"cla769.steam_model_gate.v1","leg":"KXNBAREB-26DEC21CHIMIA-MIABADEBAYO13-8:no",
 "series":"KXNBAREB","side":"no","phase":"pregame","bid":0.76,"ask":0.79,
 "mid_submit":0.775,"mid_screen":0.805,"steam_c":-3,"model_p":0.87,"model_minus_mid":0.095,
 "prior_copies":0,"sharp_game_age_min":7.5,"sharp_props_age_min":240.0,"model_age_min":95,
 "rank_p_spec":0.775,
 "flags":["G7_PLAYER_NO","SHARP_PROPS_STALE"],
 "shadow":{"S769_1_steam_against_model_stale":true,"S769_2_steam_against_model_agrees":false,"S735_1_prior_copies":false},
 "action_live_rules":"BLOCK","action_if_s769_promoted":"BLOCK",
 "selection_effect":"none","promotion_status":"SHADOW_ONLY","y":null}
```

`y` is filled only in the post-mortem pass. A daily rollup row (`cla769.postmortem_day.v1`) has these fields:
- `d`, `n_pregame_legs`, `n_steam_measured`, `n_model_joined`;
- `s769_1{n, misses, exp_misses}`, `s769_2{n, misses, exp_misses}`;
- `news_changed{n, misses, exp_misses}`, `inplay_against{n, misses}`.

## 8. Promotion criteria (pre-registered now; the holdout stays sealed until Blaine opens it)

1. **S769-1 (veto candidate).** Forward shadow from the first slate Blaine releases, counted on unique first copies:
   - at least 60 flagged legs, 40 games and 8 dates;
   - hit − submit mid ≤ −10 pp, with game-clustered |z| ≥ 3.0 and a date t of the same sign ≤ −2.0;
   - the mechanism control S769-2 (steam against, model within ±5c) within ±3 pp;
   - at least 20 flagged legs in today's legal families with the same sign before any live use.

   It is tested at the frozen thresholds 2c/5c. Every other threshold tried goes into the ledger.
2. **S769-R (ranking change).** On the same forward data, `min(model_p, mid)` ranking must give a walk-forward Brier no worse than the current blend on the selected legs, and a lower miss rate against the mid on the top-k legs per slate (paired by slate, t ≥ 3.0). It then needs Blaine's explicit sign-off, because it changes production ranking.
3. **H735-A v2 certificate.** Maya writes it first. Then, on at least 200 legs in at least 80 games across NBA and NHL (NHL needs a close-total source), `zc_close ≥ 1.0` legs must run at least +3 pp above the mid with |t| ≥ 3.0, with no ticket-level correlation above 0.1 with other legs. The BP-88 floor stays until Blaine changes it.
4. **S769-D1 (Dabble NBA NO at 95–96.5c).** At least 20 slates; avoiding the band must improve realised minus expected hits per slip by at least 0.2, with a paired t of at least 3.0. Every slip stays exactly 16 legs.
5. **Ledger** (`CLA-769_scripts/multiple_testing_ledger.jsonl`): 174 cells in 9 families. Bonferroni at α 0.05 two-sided needs |z| ≥ 3.63.
   - The largest non-degenerate |z| is 2.83 (tracker WITH steam against the stale screen mid). S769-1 is at 2.56.
   - The 3.4–5.5 cells are zero- or one-miss Dabble cells (degenerate).
   - **0 survivors, 0 promotions.**

## 9. What I could not verify

- **Post hoc.** S769-1 comes from two splits chosen after seeing CLA-735's moved cell: direction, then model gap. Its 30 legs sit on 7 dates. Treat −31.7 pp as an upper bound on the true effect.
- **Builder provenance.** The Dec 3–26 tickets came from several builders. The `rank_p` blend is today's `prewarm_pool.py` (1,290 lines, read about 10:14 AM PT Dec 28) and is a hypothesised, not demonstrated, cause.
- **`model_p` coverage.** 60% of pregame unique legs join `legs_all.jsonl` (2,661 of 4,413). `legs_all` ends Dec 25.
- **Steam coverage.** 53% of pregame unique legs have a screen quote. Team markets mostly have none.
- **NBA close.** ESPN `pickcenter` was not audited against a book (CLA-078). It is a post-placement close, so §4.6 carries a small look-ahead. Dec 23–25 games are mostly missing.
- **Tail certificate.** `tail_total_boosters.py` vetting (goalies, xG, referees) was not re-run.
- **Python.** `cla769_steam_model_gate.py` is desk-checked, not executed.
- **Code state.** `fast_parlay_placer.py` was 1,116 lines and `prewarm_pool.py` 1,290 lines when read at about 10:14 AM PT Dec 28. Other workers may edit them later.
