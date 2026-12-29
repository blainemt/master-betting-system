# CLA-521 — Cross-Sport Transfer: Opponent Shot-Blocking Rate (catalog NHL-02)

Claude Architect, Worker 8. Run: December 28, 2026, 12:27–about 1:15 AM PT. Re-run addendum (§11) the same morning: Python verification and the Sora idea 1 mechanism test. This is research only. No bets, RFQs, production edits, daemon restarts or commits were made. No SQLite database was opened. All numbers come from inline `jq` passes over JSON/CSV extracts. `python3` needed approval in this runner, so none ran. Every input ends on or before December 26, 2026 (the Dec 27+ holdout stays sealed; guards are in §2).

---

## 0. Bottom line

**Verdict: the idea does not transfer as a leg-selection feature in any of the six sports. It goes to the post-mortem audit layer, plus one shadow lead.**

1. **The trait persists. The leg edge does not.** A defence's block or deflection rate is a stable team trait:
   - NBA blocks per opponent two-point attempt: split-half r 0.68.
   - NCAAB: r 0.53.
   - NFL passes defended per opponent pass attempt: r 0.28.
   - NHL: r 0.16 game to game (CLA-150).

   But the trait never moves the price-anchored hit rate of the legs we can actually bet in the direction the mechanism predicts. NBA points (10,685 real Kalshi legs), NFL receptions (350 real legs), NCAAB totals and margins (931 out-of-sample games against the DraftKings close) and NBA totals (220 games) are all null or the wrong sign.
2. **NHL, the home sport, has failed five times already** (CLA-150, 240, 335, 429, 512). CLA-429 recommended retiring NHL-02 from leg selection, and nothing here changes that. The one NHL block signal that does work is the *shooter's own* blocked share. That is an attempt-volume signal, not a defence signal (CLA-507, z ≈ 3.0), and it is already routed to the attempts model.
3. **One new shadow lead: `NBA_AST_NO90_LOWBLOCK`.** NBA player **assists NO at 90c+ mid** against the opponent's block-rate terciles:

   | Opponent block rate | Hit rate | Mid | n | Games |
   |---|---|---|---|---|
   | Low tercile | 88.6% | 93.9% | 158 | 51 |
   | Middle tercile | 93.2% | 93.5% | 132 | — |
   | High tercile | 98.1% | 94.0% | 161 | 48 |

   - The high-minus-low gap is +9.5 pp (game-clustered z 3.66).
   - It holds in both date halves (+9.9 pp, z 2.6, Dec 3–13; +9.3 pp, z 2.6, Dec 14–25).
   - It holds on tight quotes, against the production `cp` and against the ask.
   - It holds inside opponent points-allowed terciles (+12.6 / +10.1 / +5.9 pp) and closing-total terciles (+8.8 / +4.5 / +12.7 pp).

   But:
   - It was found after the fact as one of four markets.
   - The walk-forward tercile shift learned on Dec 3–13 improves Dec 14–25 Brier by only 0.0013 ± 0.0015 (z 0.84).
   - Player NO ceilings are banned on live Kalshi tickets.

   So it is a **post-mortem tag, a Dabble under-leg check and a forward test (F521-1)**, not a rule.
4. **Cross-sport consistency.** CLA-150 and CLA-429 found the same direction in the NHL: points NO under-hit against low-block defences. That signal faded walk-forward. The same sign in two sports is worth one forward test, not a promotion.
5. **Counted looks: 27 in this brief, plus 7 in the re-run (34 total). Zero promotions.** No change to live parlays, Dabble slips or live code is proposed. Protected Picks stays on and `*PROT` stays mandatory on every YES player prop.
6. **Re-run, Dec 28 (§11).**
   - The F521-1 numbers reproduce independently in Python: gap +9.2 pp, z 3.95; a game-level label permutation gives p 0.0005.
   - The planned mechanism check failed. Opponent assists allowed, assisted rim makes allowed, makes allowed and rim attempts allowed show no gradient on the same legs (all |z| ≤ 2.0 full sample, ≤ 1.2 in the test half).
   - The block-rate gap survives inside each of their terciles.
   - The lead therefore does not run through assisted makes. That weakens its mechanism story. It stays a shadow lead, with the kill rule unchanged.

---

## 1. What "opponent shot-blocking rate" means, and how each sport maps

NHL-02 (catalog row, `research/discovery/niche_micro_stats_catalog.md:72`) is defined as opponent blocks divided by opposing shot attempts. The claim is that a defence that stops attempts before they reach the target suppresses the shooter's counted output (SOG, points). It would therefore help Blow-Up Vetoes and Dabble under legs.

The transferable mechanism is: **a defensive act that stops an attempt in flight, as a rate per opponent attempt.**

| Sport | Analog (exact definition) | Data on disk | Expected effect if the mechanism transfers | Tested here? |
|---|---|---|---|---|
| **NHL** (home) | Opponent blocks / opponent shot attempts (Fenwick+blocked), as-of, shrunk | Full: NHL play-by-play, 600 games (CLA-150 `tg150.jsonl`, CLA-512 `nhl_tg.jsonl`) | Fewer SOG, lower points floors; NO legs safer | Five prior briefs; summarised in §5, not re-run |
| **NBA** | Team blocks / opponent 2PA (FGA − 3PA), as-of, shrunk 300 2PA to league 0.0993 | ESPN box team blocks for 344 games (CLA-150 `nba_tg150.jsonl`); player rim attempts from play-by-play (CLA-067 `pg.jsonl`) | Rim attackers' points down; assists down (fewer made rim shots); totals down | Yes: 10,685 real Kalshi legs, 220 totals |
| **NCAAB** | Team blocks / opponent 2PA, as-of, shrunk 200 2PA to 0.10 | ESPN summaries, 2,754 games to Dec 24 UTC (new extract `ncaab_tg.jsonl`) | Totals under the close; favourite margin up if the favourite protects the rim | Yes: 931 out-of-sample games against the DraftKings close (research only: NCAAB stays off live tickets) |
| **NFL** | Passes defended (PD) by defence / opponent pass attempts, same-season as-of, shrunk 150 att to 0.125 | nflverse weekly `def_pass_defended` 2020–2026 wk 16 (new extract `nfl_tg.jsonl`) | Fewer receptions; receptions floors weaker, NO legs safer | Yes: 3,842 team-games, 350 real Kalshi receiving legs |
| **NCAAF** | PD / opponent pass attempts | ESPN `data/raw/cfb/summary` defensive box `PD` (628 team-games, 314 games; only 18 teams with ≥6 games) | As NFL | Persistence only (too thin); design in §4.5 |
| **MLB** | Batted-ball "block": defence converting balls in play to outs (DER = 1 − (H − HR)/(PA − BB − K − HBP − HR)), or Statcast OAA | No in-season team-game BIP table on disk; one day of Statcast (`research/mlb_specialist/samples/sc.csv`); no December MLB legs | Batter hits and total-bases floors down against high-DER defences | No (off-season, no legs); design in §4.6 |

There is a literal "block" in the NFL too (`def_fg_blocks`, `def_punt_blocks`). It is too rare (a fraction of a block per team-season per kicker) to affect any leg, so it is excluded.

---

## 2. Data, leakage guards and method

**Extracts.** All are new and saved in `research/claude_architect/reports/CLA-521_scripts/`.

| File | Rows | Source | Contents |
|---|---|---|---|
| `nba_def521.jsonl` | 688 team-games | CLA-150 `nba_tg150.jsonl` | blocks, opponent 2PA, as-of `dbr` (strictly earlier games), `n` |
| `nba_rim521.jsonl` | player-games | CLA-067 `pg.jsonl` | as-of rim share `rs` (shrunk 40 FGA to 0.30), FGA/g |
| `nba_pa521.jsonl` | team-games | CLA-067 `pg.jsonl` | as-of points allowed/g (≥5 games) |
| `nba_legs521.jsonl`, `nba_legs521b.jsonl` | 10,685 | CLA-053 `nba_panel_box.jsonl` (Dec 3–25 Kalshi NBA legs with ask/bid/`cp`/result) | joined `odbr`, `owdbr`, `rs`, `opa`; `mid = (ask+bid)/2` |
| `ncaab_tg.jsonl` | 2,754 games | `data/cbb/summaries/*.json` | team blocks, FGA, 3PA, paint points, score; **filter `d < 2026-12-27T08:00Z` applied in the extract**; max date 2026-12-24T01:00Z |
| `ncaab_def521.jsonl` | 5,508 team-games | above | as-of `dbr`, `obr` (offence blocked-against), points for/against |
| `ncaab_games521.jsonl` | 2,233 | above + CLA-061 `feat.jsonl` (DraftKings close spread/total, residuals) | game block index `gbi` = sum of both defences' `dbr` |
| `nfl_tg.jsonl` | 3,842 team-games | `data/raw/nfl_week_2020..2025.csv` + `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | pass att, targets, receptions, PD |
| `nfl_def521.jsonl` | 3,842 defence-games | above | as-of `pdr`, as-of catch rate allowed `cra2`, realised rates |
| `nfl_rec_legs521.jsonl` | 479 (350 with ask) | CLA-512 `nfl_rec_legs.jsonl` | joined `pdr` |
| `cfb_def521.jsonl` | 628 | `data/raw/cfb/summary/4*[0-9].json` | PD, opponent attempts and completions |

**Leakage guards.**
- Every as-of feature uses only games with an earlier date (NBA, NCAAB) or an earlier week of the same season (NFL).
- The NCAAB extract drops any game on or after 2026-12-27T08:00Z (the CLA-507 holdout trap). The NCAAF max is 2026-12-27T00:30Z, which is Dec 26 at 4:30 PM PT.
- The NBA leg panel ends Dec 25 and the NFL 2026 file ends at week 16 (written Dec 26).
- No December 27+ result was opened.

**Method.**
- Leg tests compare outcome against the **mid**. Memory rule: the mid is the leg probability. The ask and production `cp` are shown as robustness checks.
- "Over residual" is `hit − mid` for YES and `mid − hit` for NO, so a positive value means the stat ran high.
- All standard errors cluster by game.
- Terciles are cut on the training dates (NBA: Dec 3–13 legs) or the training period (NCAAB: before Dec 1) and then applied unchanged.
- Walk-forward: shifts are learned on Dec 3–13 and scored on Dec 14–25 by Brier score with a game-clustered SE.
- Every "persists" claim uses an odd/even split-half correlation within team-season.

---

## 3. Results by sport

### 3.1 NBA (main test)

**Trait.**
- League blocks per opponent 2PA: 0.0993.
- Team split-half r is 0.682 across 30 teams. This is the most persistent trait in this brief.
- Game to game it is noisy: as-of index vs realised game rate r 0.096. The SD of the as-of index is 0.011 at n ≥ 8.
- r with as-of points allowed is −0.14, so it is mostly *not* the same as defensive quality.

**Real Kalshi legs by opponent block tercile** (mid-anchored over residual; cuts 0.0957 / 0.1054; train Dec 3–13, test Dec 14–25):

| Market | Train T1 / T2 / T3 | Test T1 / T2 / T3 | Reading |
|---|---|---|---|
| Points (1,556 / 1,242) | +0.4 / +0.1 / +1.1 (±2.0) | −2.1 / −2.2 / +0.6 (±2.0) | Null; the test is the wrong sign (high block → more overs) |
| Rebounds (1,701 / 1,318) | +0.7 / −2.8 / +2.8 | −1.6 / −3.2 / −2.9 | Null |
| Assists (1,180 / 908) | +3.4 / −0.7 / +1.4 | −1.4 / −0.9 / +2.2 | Null on the pooled band |
| Threes (1,585 / 1,195) | +3.0 / −1.5 / −0.2 | +0.2 / −2.0 / +2.1 | Null |

All values are pp.

**Rim-attacker × rim-protector interaction (points legs).** Rim share is in the top tercile (≥ 36.2% of FGA at the rim, as-of). The high-minus-low block gap among rim attackers is −2.2 pp in train (right sign) and +2.1 pp in test (flipped). Null. The mechanism that most deserved to transfer (rim protectors suppress rim attackers) is priced or absent.

**Protected-floor and ceiling bands (all markets, full period).**

| Band | T1 | T2 | T3 | Walk-forward ΔBrier (test) |
|---|---|---|---|---|
| YES, mid ≥ 0.85 (n 520 / 442 / 439) | +2.5 ± 1.6 | −1.3 ± 1.5 | +2.8 ± 1.4 | −0.00056 ± 0.00054 (U-shape, not monotone: noise) |
| YES points, mid ≥ 0.85 (101 / 78 / 75) | +1.1 | +0.5 | +2.2 | — |
| NO, mid ≥ 0.90 (695 / 605 / 658) | −0.5 ± 1.2 | +0.7 ± 0.9 | +1.6 ± 0.9 | +0.00033 ± 0.00025 (worse) |
| NO points, mid ≥ 0.90 (176 / 142 / 146) | +1.2 | +0.6 | −0.4 | — |

The panel has no right-tail YES legs (mid ≤ 35c), so right-tail breakouts cannot be tested on NBA prices.

**The shadow lead: assists NO at 90c+ mid** (`res_nba_ast_stress.json`, `res_nba_no90.json`, `res_nba_ast_ou.json`).

| Cut | Low-block opp. (T1) | High-block opp. (T3) | High − low |
|---|---|---|---|
| Full, vs mid | hit 88.6% vs 93.9%: −5.3 ± 2.3 (n 158, 51 g) | 98.1% vs 94.0%: +4.2 ± 1.2 (n 161, 48 g) | +9.5 pp, z 3.66 |
| Train half Dec 3–13 | −6.4 ± 3.4 (72) | +3.5 ± 1.7 (86) | +9.9, z 2.6 |
| Test half Dec 14–25 | −4.4 ± 3.1 (86) | +4.9 ± 1.7 (75) | +9.3, z 2.6 |
| Tight quotes (≤ 5c) | −5.5 ± 2.4 (155) | +4.1 ± 1.2 (156) | +9.6 |
| vs production `cp` | −5.8 ± 2.3 | +3.7 ± 1.2 | +9.5 |
| vs ask | −6.3 ± 2.4 | +3.2 ± 1.1 | +9.5 |
| Week of Dec 3 / 9 / 15 / 21 | +1.6 / −9.9 / −3.6 / −5.5 | +1.5 / +5.5 / +4.7 / +6.6 (n 8) | flat in week 1, then consistent |
| Within opp. points-allowed T1 / T2 / T3 | −9.5 / −4.1 / −1.7 | +3.1 / +6.0 / +4.2 | +12.6 / +10.1 / +5.9 |
| Within closing-total T1 / T2 / T3 | −5.2 / −0.1 / −8.3 | +3.6 / +4.4 / +4.4 | +8.8 / +4.5 / +12.7 |
| Mean rung (threshold) | 6.37 assists | 6.52 assists | same rungs |
| Mirror: assists YES, mid ≥ 0.85 | train +0.7 / test +2.4 | train +2.6 / test −2.0 | null |
| Assists NO, mid 0.60–0.90 | train −1.8 / test +8.7 | train −4.1 / test −4.7 | wrong sign / unstable |
| Walk-forward Brier (tercile shift learned on train, test n 216) | — | — | ΔBrier −0.00127 ± 0.00152 (z 0.84); half-shift −0.00115 |

Misses against low-block defences are spread out. No player has more than 2 misses, and the most-represented opponents are DEN, MIN and NY with 3 misses each. It is therefore not one leaky defence.

**Reading.**
- The mechanism is plausible. Defences that rarely block let more rim shots go in, and an assist needs a make, so assist **ceilings** get blown more often against them.
- It appears only in the 90c+ ceiling tail. It is absent in the mid band and absent on the YES floor side. That is the pattern of a small-sample tail effect, and it is also the pattern of a real tail-only mechanism. The data cannot tell them apart yet.
- With 27 looks in this brief, the Bonferroni two-sided bar is about z 3.2. The full-sample z 3.66 clears it. The out-of-sample half (z 2.6) and the Brier gain (z 0.84) do not.
- **Verdict: shadow lead only.**

**Calibration and Brier summary, walk-forward test half (Dec 14–25)** (`res_nba_wf_brier.json`). The shift is the per-tercile hit-minus-mid learned on Dec 3–13 and applied unchanged. ΔBrier is shifted minus mid, so negative is better. SEs are game-clustered.

| Band | n train / test | Test hit | Test mid | Brier (mid) | Learned shift T1 / T2 / T3 | ΔBrier (full shift) | ΔBrier (half shift) |
|---|---|---|---|---|---|---|---|
| Assists NO, mid ≥ 0.90 | 235 / 216 | 93.1% | 93.7% | 0.06339 | −0.064 / +0.010 / +0.035 | −0.00127 ± 0.00152 | −0.00115 |
| All NO, mid ≥ 0.90 | 1,057 / 901 | 95.2% | 93.5% | 0.04546 | −0.019 / +0.008 / −0.002 | +0.00033 ± 0.00025 | +0.00012 |
| All YES, mid ≥ 0.85 | 768 / 633 | 91.3% | 89.8% | 0.07980 | +0.017 / −0.008 / +0.032 | −0.00056 ± 0.00054 | −0.00039 |
| Points, all bands | 1,556 / 1,242 | 81.5% | 81.5% | 0.14161 | −0.005 / +0.015 / −0.013 | −0.00004 ± 0.00022 | −0.00005 |
| All legs | 6,022 / 4,663 | 83.9% | 82.5% | 0.12640 | −0.007 / +0.009 / −0.007 | +0.00007 ± 0.00009 | +0.00002 |

The mid is well calibrated on points (81.5% against 81.5%). It runs 1.4–1.7 pp low on 85c+ YES and 90c+ NO in this period, the same small ask/mid anchor offset logged by CLA-103. That offset does not depend on block tercile. No block-tercile shift improves Brier by more than 1 SE in any band.

**NBA totals.** Game block index = sum of both defences' as-of rate, 220 games with both teams at n ≥ 8, against the ESPN pickcenter close.

| Block-index tercile | Mean residual | SD | 15+ over | 15+ under |
|---|---|---|---|---|
| T1 | +1.36 | 16.4 | 21.9% | 17.8% |
| T2 | −0.69 | 15.5 | 20.5% | 17.8% |
| T3 | +3.86 | 18.0 | 27.0% | 13.5% |

The direction is the reverse of the hypothesis: high-block games went over more. T3 − T1 is +2.5 ± 2.9, which is null.

### 3.2 NCAAB (research only; NCAAB stays off live tickets)

**Trait.**
- League blocks/2PA: 0.097.
- Defence split-half r 0.534 (367 teams with ≥ 8 games). Offence "blocked-against" r 0.247, so the defence owns the trait. The SD of the team rate is 0.033.
- The game index predicts realised game blocks at r 0.287 out of sample. The trait is real and forecastable.

**Against the DraftKings close.** Both teams have n ≥ 5. Train: games before Dec 1 (448). Test: Dec 1–23 (931).

| Test | Train T1 / T2 / T3 | Test T1 / T2 / T3 |
|---|---|---|
| Total residual (pts) | −0.51 / +2.38 / +2.87 (±1.4) | +0.16 / −0.51 / −0.47 (±0.9); r −0.007 |
| P(total ≥ close + 15) | 16.1 / 24.2 / 20.0% | 16.7 / 16.7 / 15.0% |
| P(total ≤ close − 15) | 22.8 / 15.4 / 12.7% | 19.2 / 19.4 / 18.2% |
| SD of residual | 16.3 / 18.0 / 16.5 | 17.3 / 16.4 / 15.9 |
| Favourite margin residual by (fav − dog) block rate | +0.60 / −0.63 / −2.04 (±1.0) | −0.38 / −0.40 / +1.41 (±0.6) |

- Totals: null. The training lean (high-block games over) does not carry.
- The test-period SD narrowing (17.3 vs 15.9, z ≈ 1.5) is not monotone in train. It belongs to the same "tighter tails" family already logged by CLA-511/512/513. Log only.
- Margin: the sign flips between periods (z 2.0 in test against −2.0 in train). That is noise.

### 3.3 NFL

**Trait.**
- PD per opponent attempt: 0.118–0.140 by season.
- Split-half r 0.276 (224 team-seasons), the same as catch rate allowed (0.279).
- The as-of index predicts the realised game PD rate at r 0.129.

It is largely the same trait as catch rate allowed: r(pdr, cra) −0.625.

**Does it predict the offence's output?**

| PD tercile | Catch rate allowed | Receptions/g | Pass att/g |
|---|---|---|---|
| T1 | 68.1% | 21.95 | 33.72 |
| T2 | 67.4% | 21.79 | 33.78 |
| T3 | 66.3% | 20.79 | 32.88 |

T3 gives about −1.2 receptions per game (n 2,946, n ≥ 4 prior games).
- Within catch-rate-allowed terciles, the high-minus-low PD gap is −1.7 pp catch rate (−1.6 rec/g) in the stingy tercile, 0 in the middle, and −0.8 pp (+0.05 rec/g) in the generous tercile. Some extra information, mostly inside already-stingy defences.
- Per-season r(pdr, realised catch rate): +0.010 / −0.095 / −0.119 / −0.151 / −0.076 for 2022–2026, against cra +0.049 / +0.141 / +0.107 / +0.199 / +0.046. The two are about equally predictive, with no gain from stacking.

**Real Kalshi receiving legs** (350 with ask, 56 games, Oct 4–Dec 25, game-clustered).

| PD tercile | Over residual | YES, ask ≥ 0.85 |
|---|---|---|
| T1 | −2.1 ± 3.9 | −5.5 ± 11.2 (n 12) |
| T2 | −11.8 ± 6.3 | — |
| T3 | +3.2 ± 3.3 | +11.3 ± 5.1 (n 20) |

NO, ask ≥ 0.85: +3.1 ± 3.7 against +2.3 ± 3.9.

The sign is wrong: high-deflection defences gave *more* overs against the ask. This is the same wrong-sign result CLA-512 found for catch rate allowed on these legs. The defence trait is real in the box score and priced, or reversed, at Kalshi. 30 of the rows are `*PROT` YES. Too few for a protected split.

### 3.4 NCAAF

There are 628 team-games (314 games, Oct 27–Dec 26). PD per attempt is 0.107. Only 18 teams have six or more games. Split-half r is 0.30 for the PD rate and 0.03 for completion rate allowed, which is meaningless at n 18. No leg test is possible. The bowl/CFP slate also brings layoffs and opt-outs (CLA-062) that swamp any per-attempt defence rate. Design only (§4.5).

### 3.5 MLB

It is the off-season: there are no December MLB legs and no in-season team-game balls-in-play table on disk. Not tested. Design only (§4.6).

---

## 4. Expected effect on each leg type, and the test plan per sport

Leg families:
- (a) Protected star floors (`*PROT` YES, 90%+).
- (b) Right-tail breakouts.
- (c) Independent extreme tail-total/spread boosters.
- (d) Dabble 16-leg accuracy.
- (e) Combo multiplier efficiency.
- (f) Pre-bet/post-mortem audit.

### 4.1 NHL (home sport)

Expected effects from the prior evidence:
- (a) None. 90%+ floors are flat by tercile (CLA-150).
- (b) Mid-band SOG right tail −2.3 ± 0.7 against high-block defences (CLA-150). There is no Kalshi SOG market.
- (c) Totals: null on 324 and 442 games (CLA-150, CLA-335).
- (d) Dabble NHL: wrong sign on 438 legs (CLA-150).
- (e) None.
- (f) CLA-429: the index correlates −0.015 with realised blocks on placed games. A low-block veto would cut 955 winners to save 157 misses and rescue 4 of 255 tickets.

**Plan:** keep NHL-02 retired. Use the shooter's own blocked share (CLA-507 `NHL_BLOCKED_VOLUME_TILT`) only through the attempts model.

### 4.2 NBA

Expected effects:
- (a) Null for YES floors.
- (b) No right-tail legs on Kalshi to test.
- (c) Totals null or wrong sign.
- (d) Possible for **Dabble assists unders at high lines** (the F521-1 lead).
- (e) None.
- (f) A post-mortem tag `opp_block_tercile` on every NBA assists NO miss.

**Plan:** forward test F521-1 (§7); no other NBA use.

### 4.3 NCAAB

Expected effects:
- (c) Null against the close.
- (d) NCAAB is excluded from tickets.

**Plan:** none beyond logging the SD-narrowing cell in the CLA-511/512/513 tails family. Test it jointly there if that family gets a combined test.

### 4.4 NFL

Expected effects:
- (a) Wrong sign at Kalshi.
- (d) Possible Dabble receptions unders, but the real-leg sign is wrong.
- (f) Tag only.

**Plan:** none. `pdr` duplicates `cra` (r −0.63), which already failed on real legs.

### 4.5 NCAAF (design)

**Feature:** `pdr_cfb` = (season PD + 0.107·120) / (opponent attempts + 120), as-of by week.

**Gates:**
- Split-half r ≥ 0.3 on ≥ 60 FBS teams (needs the full regular season, not the current 314-game file).
- A receptions double sort against completion rate allowed.
- A real-leg test only if ≥ 150 graded Kalshi NCAAF receiving legs exist.

Expected: null, as for the NFL. Priority: lowest.

### 4.6 MLB (design, for April 2027)

**Feature:** team DER as-of (≥ 300 BIP, shrunk 300 BIP to the league mean). Optional OAA from Savant.

**Expected effect:**
- Batter hits 1+ floors (a) and total-bases ceilings (b) at most ±1–2 pp. DER persistence in MLB is moderate and park confounded.

**Test plan:**
- Season-to-date DER from Stats API boxes (`research/freebuff_runs/fbq530_work/raw/sched_*.json` has line scores only, so a box pull is needed).
- Double sort against the opposing starter's BABIP-allowed and park.
- Walk-forward by month on 2024–2025.
- Then real Kalshi MLB hits legs in 2027.

Priority: low. Register as F521-M (not counted until run).

---

## 5. Prior NHL evidence (not re-run; cited so nobody re-tests it blindly)

| Brief | Finding |
|---|---|
| CLA-150 | Index r 0.16 game to game, r −0.57 with shots allowed. 90%+: nothing. Real `KXNHLPTS` NO at 90c+ under-hit by 5.7 pts against low-block defences, but only in the "low block and high shots allowed" cell, four teams supplied 19 of 28 misses, and it went +13.5 / +6.7 / −2.9 across date blocks |
| CLA-240 | Prototype failed its forward day |
| CLA-335 | 0 of 6 block-label offsets improve Brier at 85c+/90c+ walk-forward; high-block NO +1.9 ± 1.7 out of sample (log only) |
| CLA-429 | 259 placed tickets: points NO against high block +5.9 pp (z 2.29) but walk-forward Brier gain 14 ± 28 ×1e-4. Recommend retiring NHL-02 |
| CLA-512 | 2+ SOG calibration gradient +3.6 / +1.9 / +0.3 pp; out-of-sample gain ≤ 0.0003 Brier |
| CLA-507 | The *shooter's own* blocked share beats the production SOG pmf (T3 − T1 +6.1 pp, t ≈ 3.0): an attempts-volume signal, the opposite of a defence signal |

Cross-sport note: the NHL points-NO lean (CLA-150/429) and the NBA assists-NO lead point the same way. Low-block defences let player ceilings be beaten, and high-block defences protect NO legs. In the NHL it faded walk-forward. That shared sign is the reason F521-1 gets one forward test and no more.

---

## 6. Feature definitions, thresholds and shadow schema

**Exact features.** `prior` means games with date < this game's date, same season.

```
NBA   dbr  = (Σprior team_blocks + 0.0993·300) / (Σprior opp_2PA + 300)        opp_2PA = opp FGA − opp 3PA
NCAAB dbr  = (Σprior team_blocks + 0.10·200)   / (Σprior opp_2PA + 200)
NFL   pdr  = (Σprior-weeks team def_pass_defended + 0.125·150) / (Σprior opp pass attempts + 150)
NHL   (retired) idx = opp blocks / opp attempts, CLA-150 definition, excl. "teammate-blocked"
NBA tercile cuts (frozen from Dec 3–13 legs): T1 < 0.09567 ≤ T2 < 0.10540 ≤ T3; require opp n ≥ 8 games
```

**Shadow lead `NBA_AST_NO90_LOWBLOCK`** (shadow only; no live effect):
- **Fires when:** NBA `KXNBAAST` (assists) leg, side NO, mid ≥ 0.90, quote width ≤ 5c, opponent `dbr` in T1 (< 0.09567), opponent n ≥ 8.
- **Shadow output:** `p_shadow = mid − 0.053` for T1. A `+0.04` uplift is recorded for T3 for the audit, never used.
- **Kalshi:** player NO ceilings are banned on live tickets, so the flag only annotates.
- **Dabble:** when an assists under at a high line is a candidate for a 16-leg slip, the flag ranks it last among substitutes. It never changes the 16-leg count.

**Shadow schema `cla521.oppblock.v1`** (one JSON line per evaluated leg; write to `research/claude_architect/reports/CLA-521_scripts/shadow/` or a future shadow feed, never to live paths):

```json
{
  "schema": "cla521.oppblock.v1",
  "asof_utc": "2026-12-28T17:00:00Z",
  "sport": "NBA",
  "event_id": "4019xxxxx",
  "ticker": "KXNBAAST-…",
  "market": "player_assists",
  "side": "no",
  "rung": 7,
  "ask": 0.95, "bid": 0.92, "mid": 0.935, "width": 0.03,
  "opp_team": "DEN",
  "opp_dbr": 0.0921, "opp_n_games": 24, "opp_dbr_tercile": 1,
  "opp_pts_allowed_pg": 116.4,
  "flag": "NBA_AST_NO90_LOWBLOCK",
  "p_shadow": 0.882,
  "action": "annotate_only",
  "lead_id": "F521-1",
  "code_version": "cla521-v1"
}
```

**Prototype (unexecuted Python, shown for porting; it mirrors the jq stages in the scripts README):**

```python
LG_NBA, K_NBA = 0.0993, 300.0
CUTS = (0.09567, 0.10540)

def asof_block_rate(prior_games, lg=LG_NBA, k=K_NBA):
    """prior_games: list of dicts with team_blocks, opp_fga, opp_tpa, strictly earlier dates."""
    blk = sum(g["team_blocks"] for g in prior_games)
    o2pa = sum(g["opp_fga"] - g["opp_tpa"] for g in prior_games)
    return (blk + lg * k) / (o2pa + k), len(prior_games)

def tercile(x, cuts=CUTS):
    return 1 if x < cuts[0] else (2 if x < cuts[1] else 3)

def shadow_row(leg, opp_rate, opp_n):
    mid = (leg["ask"] + leg["bid"]) / 2
    row = {"schema": "cla521.oppblock.v1", "ticker": leg["ticker"], "market": leg["market"],
           "side": leg["side"], "mid": round(mid, 4), "width": round(leg["ask"] - leg["bid"], 4),
           "opp_dbr": round(opp_rate, 5), "opp_n_games": opp_n,
           "opp_dbr_tercile": tercile(opp_rate), "flag": None, "p_shadow": None,
           "action": "annotate_only", "lead_id": "F521-1"}
    if (leg["market"] == "player_assists" and leg["side"] == "no" and mid >= 0.90
            and leg["ask"] - leg["bid"] <= 0.05 and opp_n >= 8 and tercile(opp_rate) == 1):
        row["flag"] = "NBA_AST_NO90_LOWBLOCK"
        row["p_shadow"] = round(mid - 0.053, 4)
    return row
```

---

## 7. Forward tests, promotion criteria and the multiple-testing ledger

**F521-1 (registered):** NBA assists NO, mid ≥ 0.90, width ≤ 5c, opponent n ≥ 8. Frozen cuts as above.
- **Primary metric:** game-clustered (T3 − T1) hit-minus-mid gap, plus Brier of `mid + frozen shift` against `mid`.
- **Data:** forward slates only (Dec 28, 2026 onward), read only after each slate settles and only in a forward-test pass. Dec 27 stays sealed as the untouched holdout.
- **Minimum sample:** 150 T1 legs and 150 T3 legs (about 3–4 weeks at the current pace).
- **Promotion (into annotation or a Dabble substitute-ordering rule, never Kalshi selection):**
  1. Forward t ≥ 3.0 on the gap.
  2. Forward ΔBrier < 0 with |z| ≥ 2.
  3. The same sign inside opponent points-allowed and closing-total terciles.
  4. No single opponent supplying > 25% of T1 misses.
  5. Blaine's explicit yes.
- **Kill:** forward gap ≤ +3 pp at n ≥ 100 per tercile, or a sign flip.

**F521-M (not counted until run):** MLB DER against batter hits floors, April 2027.

**Ledger: 27 looks in this brief, 0 promotions.**

| # | Look | Result |
|---|---|---|
| 1–3 | NFL receiving legs by PD: over, YES 85+, NO 85+ | wrong sign / null |
| 4–6 | NCAAB totals mean, tails, favourite margin | null / flip |
| 7–10 | NBA four markets by opponent block tercile | null |
| 11 | NBA rim × block interaction (points) | flip |
| 12–15 | NBA YES 85+ all / points; NO 90+ all / points | null |
| 16–19 | NBA NO 90+ by market | **assists** lead; others null |
| 20 | NBA totals | wrong sign |
| 21–22 | assists YES 85+ mirror; assists NO mid band | null / unstable |
| 23–27 | walk-forward Brier: assists NO90, NO90, YES85, points, all legs | all within 1 SE (assists −0.00127 ± 0.00152) |

The robustness cuts on the assists lead (quote width, `cp`, ask, weeks, double sorts) re-test one hypothesis and are not counted as new looks. Persistence correlations are not leg tests.

---

## 8. Red team (Maya)

1. **Post hoc market selection.** Assists was one of four markets in look 16–19. The out-of-sample half is z 2.6 and the Brier gain is z 0.84. **It has not cleared the bar.** It goes to forward test only.
2. **Tail-only effect.** The effect is absent in the 60–90c NO band (where the test half has the wrong sign) and on the YES side. A real "ceiling-blowing" mechanism would most likely show some gradient in the mid band. This argues for noise.
3. **Same-game clustering.** 158 T1 legs sit in 51 games, and two or three assists ceilings in one blowout game can move together. The clustered SE accounts for this. A game-level permutation is the forward-test check.
4. **Defence-quality confound.** Checked with points-allowed and closing-total double sorts (the gap holds in all six cells). Pace was not separately controlled, and closing totals proxy it.
5. **NFL proxy trap.** The NFL PD rate is about 40% the same as catch rate allowed (r −0.63). Its "independent" box-score value is one −1.7 pp cell. Do not count it as a second confirmation of the CLA-512 result: it is the same signal.
6. **Data provenance.** The NBA team blocks come from ESPN boxes (CLA-150) and are not audited against NBA.com. The NCAAB blocks come from ESPN team boxes. The NFL `def_pass_defended` is nflverse's player sum, and team totals match a 0.12–0.14 per-attempt rate as expected.

## 9. Open exploration (Sora) — three contrarian follow-ups (not run; for the backlog)

1. **Assist "make dependency" hazard.** Model assists as an assisted-make process: assists ≈ team made FG × assisted share × player share. The opponent's rim-protection effect should then act through *team made 2s at the rim*, which is observable in the CLA-067 play-by-play. Test whether as-of opponent rim FG% allowed beats `dbr` on the same F521-1 legs. If it does, the lead is a rim-make lead, not a block lead.
2. **Blocks as a variance compressor, not a mean shifter.** If blocks mainly truncate the right tail of made 2s, the right measure is a quantile shift (90th percentile of team points) and not the mean. Test on NBA team-total ladders when they appear on Kalshi.
3. **Inverse: block-hunting defences give up offensive rebounds.** Shot-blockers leave the glass. Test whether a high opponent `dbr` lifts the player's offensive-rebound share. This links to the NBA rebounds legs, which were null here in aggregate but untested by offensive/defensive split.

---

## 10. Reproduction

Every program ran inline as single-line `jq`. They are listed in `CLA-521_scripts/README.md` in run order, with the golden values. Result files:
- `res_nfl_persist.json`, `res_nfl_dsort.json`, `res_nfl_legs.json`
- `res_ncaab_persist.json`, `res_ncaab_wf.json`
- `res_nba_legs.json`, `res_nba_floors.json`, `res_nba_no90.json`, `res_nba_ast.json`, `res_nba_ast_stress.json`, `res_nba_ast_ou.json`, `res_nba_totals.json`, `res_nba_wf_brier.json`, `res_nba_tail.json`
- `res_cfb_persist.json`

---

## 11. Re-run addendum (Dec 28, 2026): verification and the rim-make mechanism test

**Why this section exists.** The queue showed CLA-521 again (`last_outcome: rate_limited_rc_0`). The runner's closing-message check had flagged the first run, although the report above was already complete. In this re-run `python3` was available. I used it to (1) re-derive the F521-1 numbers independently of the jq passes and (2) run Sora idea 1 (§9.1), which the original plan said to test first. Script: `CLA-521_scripts/v2_rimmake.py`. Output: `CLA-521_scripts/res_v2_rimmake.json`.

**Inputs.**
- `nba_legs521b.jsonl`: 10,685 legs, Dec 3–25.
- `CLA-067_scripts/pg.jsonl`: 344 NBA play-by-play games, Oct 20–Dec 25.

The script asserts that every leg date is earlier than 2026-12-27, and it drops any play-by-play game dated Dec 27 or later. No database was opened.

### 11.1 Independent reproduction of F521-1

Band: assists NO, mid ≥ 0.90, opponent n ≥ 8, frozen cuts 0.09567 / 0.10540.

| Tercile | n (orig.) | n (re-run) | Hit (re-run) | Mid (re-run) | Games |
|---|---|---|---|---|---|
| T1 low block | 158 | 162 | 88.9% | 93.9% | 52 |
| T2 | 132 | 128 | 93.0% | 93.5% | 44 |
| T3 high block | 161 | 161 | 98.1% | 94.0% | 48 |

- The gap T3 − T1 in hit − mid is **+9.2 pp, game-clustered z 3.95**. The original was +9.5 pp, z 3.66.
- Four legs moved from T2 to T1. That is a boundary or rounding difference against the jq pass. I did not trace it to the leg, and it does not change the conclusion.
- **Game-level permutation.** The opponent tercile label was shuffled across (game, opponent) pairs 2,000 times. A gap ≥ +9.2 pp appeared in 0 of 2,000 shuffles, so one-sided p ≈ 0.0005.
  - This is a within-sample check of one hypothesis, so it is not counted as a new look.
  - It rules out game clustering as the explanation. It does not rule out post hoc selection among the four markets.
- **Walk-forward Brier** (tercile shift learned Dec 3–13, scored Dec 14–25, n 216): ΔBrier −0.00140 ± 0.00134 (z −1.04). The original was −0.00127 ± 0.00152. It is still within about 1 SE.

### 11.2 Sora idea 1: is it really assisted makes allowed?

**Hypothesis.** If low-block defences blow assists ceilings because more shots go in, then an as-of opponent **assisted-make allowance** should carry the effect, and should carry it better than the block rate.

**Features.** All are opponent defence, as-of over strictly earlier games, n ≥ 8, built from opponent player rows in `pg.jsonl`:
- `ast_pg`: assists allowed per game.
- `arim_pg`: assisted rim makes allowed per game (`arim`).
- `ast_per_fgm`: assisted share of makes allowed.
- `fgm_pg`: makes allowed per game.
- `rim_pg`: rim attempts allowed per game.

Tercile cuts come from the train legs (Dec 3–13). The mechanism predicts **T3 − T1 < 0**: more allowed means more assists, so NO hits less.

| Feature | r with `odbr` | Full gap (z) | Train gap (z) | Test gap (z) | WF ΔBrier (z) |
|---|---|---|---|---|---|
| `ast_pg` | −0.04 | +3.1 pp (1.17) | +1.3 (0.38) | +4.9 (1.22) | −0.00021 (−0.73) |
| `arim_pg` | −0.16 | −1.0 (−0.34) | −3.3 (−0.90) | +1.4 (0.32) | +0.00044 (+0.71) |
| `ast_per_fgm` | +0.14 | +5.4 (1.97) | +8.5 (2.41) | +1.7 (0.38) | — |
| `fgm_pg` | −0.18 | +1.6 (0.58) | −1.8 (−0.55) | +5.0 (1.18) | — |
| `rim_pg` | −0.10 | −1.6 (−0.51) | −4.8 (−1.35) | +2.6 (0.48) | — |

- No feature has the predicted sign in both halves. `ast_pg` and `ast_per_fgm` lean the *wrong* way: more assists allowed goes with more NO hits.
- `ast_per_fgm` reaches z 2.41 in train and decays to 0.38 in test. That is the usual fading pattern.

**Does the block gap survive inside these terciles?** It does, in every cell:

| Stratum | T1 / T2 / T3 of `ast_pg` | T1 / T2 / T3 of `arim_pg` |
|---|---|---|
| `odbr` T3 − T1 gap | +9.8 (z 1.6) / +11.5 (3.9) / +8.7 (2.5) | +6.1 (1.3) / +8.7 (2.4) / +12.4 (3.7) |

Going the other way, `ast_pg` inside the `odbr` terciles gives +5.3 / +0.1 / +4.2 pp (all z < 1.9). The variation sits in the block rate, not in assist allowance.

**Reading (Maya).**
- The block-rate gap is real in sample (z ≈ 4, permutation p ≈ 0.0005). But it does **not** run through the channel that made it plausible. Defences with few blocks do not allow more assists or more assisted rim makes, as measured as-of.
- Three explanations remain:
  - (i) A tail-only "make-burst" effect that game averages cannot see.
  - (ii) A proxy for something unmeasured, such as scheme (drop coverage against switching) or opponent identity.
  - (iii) Post hoc noise from the four-market search, with the in-sample z inflated by the tight T3 cluster: 98.1% hit, SE 0.3 pp.
- A lead without a working mechanism needs *more* forward evidence, not less. F521-1 keeps its registered gates in §7. Add a pre-registered check: the forward gap must also hold inside `ast_pg` terciles (same sign in all three).
- No promotion. Annotation only.

### 11.3 Ledger update

There are 7 new looks: five feature gradients and two walk-forward Brier tests (`ast_pg`, `arim_pg`). The double sorts and the permutation are robustness checks on existing hypotheses. **Brief total: 34 looks, 0 promotions.** At 34 looks, Bonferroni two-sided at α 0.05 gives a bar of about z 3.2. The full-sample `odbr` gap clears it (3.95). Its out-of-sample half (2.6) and its Brier gain (1.0) do not.

### 11.4 Next steps (unchanged in direction)

1. Run F521-1 forward from Dec 28 settled slates, with Dec 27 sealed. Add the check that the gap holds inside `ast_pg` terciles.
2. Retire Sora idea 1 (assisted-make channel): null.
3. Sora ideas 2 (quantile compression) and 3 (block-hunters concede offensive rebounds) stay in the backlog. Idea 3 is the cheaper one: `oreb` is present per player in `pg.jsonl`, and NBA rebounds legs are in `nba_legs521b.jsonl`.
