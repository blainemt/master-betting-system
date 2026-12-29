# CLA-324 — Leg-selection rules from contested vs uncontested rebound share (catalog item NBA-02)

Written 2026-12-27 (15:34–16:17 PT) by Claude Architect worker 5. **Research only.** Nothing here is live. No bet, RFQ, production edit, daemon restart, commit or push was made, and no SQLite database was opened.

**Evidence tags.** [M] measured in this run. [C] carried from an earlier brief (read, not re-run). [P] proposed design choice, not an empirical optimum. [H] hypothesis, untested.

**What ran and what did not.** Every [M] number comes from inline `jq` programs over files already on disk; programs and outputs are in `CLA-324_scripts/`. Python is refused in this runner, so the Python port in that folder has **not been executed**. The true tracking statistic (NBA Stats contested / uncontested rebounds) is still not on disk; the share used here is the play-by-play twin built in CLA-139 / CLA-229. Results for games on or after 2026-12-27 were not opened; the newest outcome used is from December 26.

---

## 1. What to do

**The rebound-share statistic does not pick legs. The price class of the protected quote does, together with how many rebounds legs ride on one ticket and how many tickets ride on one leg.**

The player share flags and the opponent offensive-rebounding flag were null or unconfirmed in CLA-139 and CLA-229 [C]. This run adds one later slate (December 26) and tests on 90%+ legs only; nothing changed (§3.5, §3.6). What does separate winning rebounds legs from losing ones on real tickets is below.

### 1.1 Rules the data supports

"Protected ask" is the ask of the `KXNBAREBPROT` YES market at build time. "Floor" is a YES leg on a low rung (2+, 4+, 6+ rebounds).

| # | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| R1 | **Anchor class (A):** only these rebounds floors count as 90%+ legs | protected ask 0.96 or more | 48 of 48 placed legs hit, Dec 20–26, clean on each of the four dates that had any (5, 21, 2, 20 legs). True rate is not 100%: standard-market YES legs at 96c+ hit 36 of 39 | [M] shadow |
| R2 | **The 0.90–0.96 band (B) is not a 90% leg** | exclude; if overridden, count it as 0.86 | 97 of 113 hit (85.8%) against a mean ask of 92.4%: −6.5 ± 2.7 points, game-clustered, 35 games; under its ask on 5 of 5 dates | [M] shadow |
| R3 | **The 0.80–0.90 band (C) is priced fairly** | allowed as a priced floor, counted at its ask | 74 of 86 hit (86.0%) against 85.5% | [M] shadow |
| R4 | **No rebounds NO legs (ceilings)** | veto | Standing order. Placed NO rebounds ticket-legs Dec 20–26: 450 of 525 hit (85.7%) against a mean ask of 88.1% | [M] confirms standing order |
| R5 | **Different players' rebounds floors multiply** | no correlation haircut, teammates and opponents included | Both-miss counts at or below independence in six of six pair tables (§3.7); residual correlation between −0.06 and +0.03 | [M] |
| R6 | **One rebounds-bearing leg per player per ticket** (rebounds, points+rebounds, rebounds+assists, PRA, double-double) | hard cap | Stacked same-player legs ran 3.8 points under in CLA-282 [C]; 0 of 110 real tickets broke it | [C] |
| R7 | **Cap rebounds legs per ticket** | A: 6 / 6 / 8 / 8 and C: 2 / 3 / 3 / 4 at 100x / 250x / 500x / 1000x; B and NO: 0 | Real tickets carried 13.5 rebounds legs on average; the rebounds block alone was clean on 20 of 110 tickets | [P] caps, [M] evidence |
| R8 | **Cap tickets per leg per slate** | A: 2 tickets per wave, 30% of slate stake; C: 1 ticket, 15% | Dec 26: one B-band leg sat on 13 tickets holding $63.91 of the $164 staked on rebounds-carrying tickets | [P] caps, [M] evidence |
| R9 | **Switch player, never a tighter rung** | when a leg is capped or fails R1–R3 | On tracked legs the safest listed YES rung hit 84.2% (1,191 legs); the next rung up hit 71.7% (293) | [M] confirms standing order |
| R10 | **Quote gates** | protected: width 6c or less and bid 30c or more; standard market: width under 5c | Standard-market YES legs at 90c+ with a quote 5c or wider hit 26 of 33 (78.8%) against a mean ask of 94.6% | [M] standard; [P] protected width |
| R11 | **Share flags and opponent flag: log only** | never change class, order, price or stake | §3.5, §3.6 | [M] null |

Why R2 and R3 matter for multiplier efficiency: buying 1.5x of ticket multiplier from B-band legs takes about 5 legs and leaves the block a 46% chance of surviving; buying it from C-band legs takes about 2.6 legs and leaves 68%. A fairly priced 1.5x block survives 67%.

### 1.2 Findings that change current practice

1. **109 of 110 real tickets with a rebounds leg (Dec 20–26) break at least one rule above** [M]. 66 hold a B-band floor, 78 hold a NO rebounds leg, 59 hold three or more rebounds legs on one team, 46 hold a YES rebounds leg whose ledger row is not marked protected.
2. **Class A went 162 for 162 at ticket-leg level; class B missed 62 of 443** [M]. Five of the six protected rebounds floors that missed on December 26 were B-band legs priced 0.92–0.95; none was class A.
3. **Keeping only the rule-compliant rebounds legs would have left the block clean on 59 of 72 tickets; the same tickets' actual rebounds blocks were clean on 14** [M]. On December 26 it was 14 of 14 against 3 of 14. This is a replay of the rebounds block only, not of whole tickets, and the class cuts were set on these dates (§8).
4. **The asks overstate block survival.** The product of asks said 35.0 of 110 rebounds blocks would be clean; 20 were. Observed rebounds misses were 174 against 149.4 expected [M]. The gap sits in the B band and the NO legs, not in dependence between legs (§3.7).
5. **Today's pre-tip pool is 51% B band.** Of 106 pre-game protected rebounds floors at 1:52 PM PT, 23 are class A, 54 class B and 29 class C (§5.1) [M].

### 1.3 What the data does not support

- **Contested-like share (`CTW_HI`, `CTW_LO`) as a filter or an order.** On 90%+ YES legs with tight quotes the low-share flag is +1.8 ± 2.5 points against the rest; on December 26 the three groups went 17 of 18, 25 of 27 and 11 of 14 with the middle group worst. No dose-response [M].
- **The opponent offensive-rebounding flag (`OPP_CRASH`) as a veto or switch rule.** December 26 placed protected floors: 18 of 20 flagged, 36 of 40 unflagged, both 90.0% [M].
- **A "rung 3+" preference.** Tracked legs at 90c+ show +6.1 ± 1.8 points for rung 3+ over rung 2, but placed protected legs do not (B band: 39 of 45 against 58 of 68) [M].
- **A minutes gate.** Not monotone (§3.4) [M]. The cushion cells here are too thin (17 legs in the relevant range) to say anything about the cushion gate that CLA-323 proposes; on protected legs that brief found its gate inseparable from the 0.96 price cut [C].
- **Any right-tail (breakout) rebounds bet.** The ladder is calibrated on breakout rungs; the two flags that show +1.4 points each have z near 2 among about 45 contrasts, and no priced breakout leg exists to test (§3.10) [M].
- **A copy cap as an accuracy rule.** Legs on five to eight tickets hit 45 of 47. The cap controls how much one miss costs, nothing more [M].
- **Anything Dabble-specific.** 59 graded single-stat rebounds legs, all main lines near 55–62% (§3.11) [M].

---

## 2. Scope, data and method

**Scope.** NBA only. The statistic has no counterpart in NFL, NHL, NCAAF or MLB, and NCAAB has no priced rebounds legs on disk and stays off live tickets. No sport outside the core six is involved.

**Terms.**
- *Rung*: one threshold on a player's ladder (2+, 4+, 6+ rebounds). *Tighter* means a higher threshold for a YES leg.
- *Price class*: A, B, C or D from the protected ask (R1–R3; D is under 0.80).
- *Rebounds block*: all rebounds legs on one ticket. *Clean*: every leg in it hit.
- *Contested-like share*: share of a player's rebounds that are offensive, or defensive off a paint miss or a blocked shot, from play-by-play. `CTW_HI` / `CTW_LO` are its position-adjusted top and bottom groups; `OPP_CRASH` marks an opponent whose as-of offensive-rebound rate is 0.2936 or more. All cuts were frozen in CLA-139 on rows dated before December 3 [C].
- *Tracked leg*: a Kalshi quote logged by the forward tracker, graded, whether or not it was bet. *Placed leg*: a leg on a real ticket.

**Panels.**

| Panel | Rows | Source |
|---|---:|---|
| Tracked Kalshi rebounds legs, standard markets, last pre-tip bid and ask | 3,744 legs, 17 dates (Dec 3–25) | `CLA-229_scripts/legs229.jsonl` |
| Box-score rung panel, out-of-fold ladder | 15,552 rung rows, 28 dates | `CLA-229_scripts/wf229.jsonl` + `stage_a_pg.jsonl` |
| Placed ticket-legs | 18,202 rows; rebounds rows Dec 20–26: 110 tickets, 254 unique protected YES legs | `CLA-305_scripts/ticket_legs_rung.jsonl` |
| December 26 placed rebounds legs with as-of flags | 118 unique legs (60 protected YES, 13 standard YES, 45 NO); 115 matched to a player | `CLA-324_scripts/fwd_dec26_reb.jsonl` (built here) |
| Placed protected floors with as-of minutes | 188 legs, Dec 21–25 | `CLA-102_scripts/prot_yes_joined.jsonl` |
| Pre-tip pool, Dec 27 1:52 PM PT | 108 protected rebounds floors, 106 pre-game | `CLA-297_scripts/shadow_pool_legs_latest_1352.jsonl` |
| Share feed for Dec 27 | 424 players, schema `cla229.nba02.v1` | `CLA-229_scripts/shadow_nba02_2026-12-27.jsonl` |
| Graded Dabble legs | 103 rebounds-family legs, 17 dates | `CLA-088_scripts/legs_u.jsonl` |

**Method.**
- Flags use only games on slates strictly before the leg's slate (CLA-229 stage B) [C]. For December 26 the as-of sums were rebuilt here from all 344 games on disk, all dated December 25 or earlier.
- Standard errors: clustered by slate date for tracked legs, by game for placed legs and pair statistics, by player where stated.
- Brier score is the mean squared error of the stated probability; lower is better.
- The 0.96 cut was stated for rebounds floors in CLA-229 on legs through December 25 [C]; December 26 is one later slate for it. Other briefs had already looked at December 26 for protected legs in general, so that slate confirms a subset; it is not an independent discovery. The 0.90 and 0.80 cuts and every cap were chosen in this run after seeing the tables. Walk-forward protects cell rates, not those choices.
- About 45 contrasts (about 130 table cells) were computed with no multiplicity correction. They are listed in `CLA-324_scripts/ledger_entry_cla324.json`.

---

## 3. Evidence

### 3.1 Price class on placed protected rebounds floors [M]

Unique protected YES rebounds legs per slate, December 20–26; the ask is the mean over the tickets that held the leg.

| Class | Protected ask | Legs | Hits | Hit rate | Mean ask | Hit − ask | Brier at ask |
|---|---|---:|---:|---:|---:|---:|---:|
| A | 0.96+ | 48 | 48 | 100.0% | 97.4% | +2.6 | 0.0008 |
| B | 0.90–0.96 | 113 | 97 | 85.8% | 92.4% | **−6.5 ± 2.7** (35 games) | 0.1258 |
| C | 0.80–0.90 | 86 | 74 | 86.0% | 85.5% | +0.5 ± 4.4 (29 games) | 0.1184 |
| D | under 0.80 | 7 | 6 | 85.7% | 74.4% | — | 0.1430 |

By date (hits / legs):

| Date | A | B | C |
|---|---|---|---|
| Dec 21 | 5 / 5 | 30 / 33 | 34 / 41 |
| Dec 22 | — | 2 / 3 | 5 / 5 |
| Dec 23 | 21 / 21 | 35 / 41 | 12 / 16 |
| Dec 25 | 2 / 2 | 9 / 10 | 11 / 11 |
| Dec 26 | 20 / 20 | 21 / 26 | 12 / 13 |

By rung inside each class: A rung 2: 38 of 38, rung 3+: 10 of 10. B rung 2: 58 of 68 (85.3%), rung 3+: 39 of 45 (86.7%). C rung 2: 34 of 41 (82.9%), rung 3+: 40 of 45 (88.9%).

**Reading.**
- B and C hit at the same rate. Below 0.96, a higher protected ask did not buy a higher hit rate on these legs.
- With 48 hits in 48, the one-sided 95% lower bound for class A is 94.0%. Standard-market YES legs at 96c+ with tight quotes hit 36 of 39 (§3.3), so a fair working figure for class A is 96–97%, about one miss in thirty.
- Placed legs are chosen by the builder. Earlier work found that where the model exceeds the ask, the leg hits the ask or worse [C]. Part of the B-band shortfall is that selection, and part is the protected markup (protected ask about 1.8c above the standard mid, CLA-303 [C]). The rule is judged on the builder's output, which is the population that gets bet.
- CLA-323, run in parallel on the rebound-chance twin, reports the same pattern from its own join of this ledger: protected rebounds floors at 96c+ went 46 of 46, and those at 90–95c outside its anchor class went 93 of 109 [C]. Two briefs reading one ledger agree. That checks the arithmetic; it is not a second sample.
- CLA-323 also recommends booking the mid as the leg probability [C]. `p_rule` below is a shadow figure for ticket arithmetic. Until gate P1 passes, the mid stays the probability of record.

### 3.2 Does a flat class probability beat the ask out of sample? [M]

For each date, legs with a protected ask in 0.80–0.96 are scored with one number: the hit rate of all such legs on earlier dates, (hits + 1) / (legs + 2). December 21 has no earlier data and is not scored.

| Scored date | Earlier legs | Flat probability | Legs | Hits | Mean ask |
|---|---:|---:|---:|---:|---:|
| Dec 22 | 74 | 0.855 | 8 | 7 | 0.867 |
| Dec 23 | 82 | 0.857 | 57 | 47 | 0.905 |
| Dec 25 | 139 | 0.844 | 21 | 20 | 0.883 |
| Dec 26 | 160 | 0.858 | 39 | 33 | 0.911 |

| Set | Legs | Hit rate | Mean ask | Flat probability | Brier at ask | Brier flat | Gain (game-clustered) |
|---|---:|---:|---:|---:|---:|---:|---:|
| B and C together | 125 | 85.6% | — | — | 0.1275 | 0.1237 | +0.0037 ± 0.0031 |
| B only | 80 | 83.8% | 92.4% | 85.6% | 0.1436 | 0.1366 | +0.0069 ± 0.0048 |
| C only | 45 | 88.9% | 86.0% | 85.4% | — | — | −0.0019 ± 0.0026 |

The flat number helps in the B band (z 1.4) and does nothing in the C band. That is why the rule counts a B leg as 0.86 and a C leg at its ask. Neither gain is established; four scored dates.

### 3.3 Tracked standard-market YES legs by ask [M]

All 17 dates. "Tight" is a quote narrower than 5c.

| Ask band | Tight: legs | Hit | Mean ask | Hit − ask | Brier at ask | Brier at mid | Wide: legs | Hit | Mean ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| under 0.80 | 473 | 71.7% | 73.5% | −1.8 ± 2.4 | 0.2017 | 0.2014 | 49 | 69.4% | 74.4% |
| 0.80–0.85 | 246 | 78.0% | 82.1% | −4.1 ± 2.4 | 0.1728 | 0.1721 | 13 | 84.6% | 82.3% |
| 0.85–0.90 | 294 | 86.7% | 87.2% | −0.5 ± 1.7 | 0.1138 | 0.1138 | 8 | 62.5% | 87.0% |
| 0.90–0.93 | 231 | 92.2% | 90.8% | +1.4 ± 1.3 | 0.0717 | 0.0720 | 10 | 70.0% | 90.9% |
| 0.93–0.96 | 148 | 94.6% | 93.9% | +0.7 ± 1.4 | 0.0511 | 0.0513 | 7 | 100% | 93.4% |
| 0.96+ | 39 | 92.3% | 96.6% | −4.3 ± 3.4 | 0.0725 | 0.0721 | 16 | 75.0% | 97.4% |

- Standard-market asks in 0.90–0.96 are calibrated when the quote is tight. The B-band shortfall in §3.1 is a property of placed protected legs, not of rebounds floors in general.
- Wide quotes at 90c+ hit 26 of 33. For the 16 wide legs at 96c+ the mid (73.5%) matched the outcome (75.0%); the ask did not.
- Protected books are natively 3–6c wide (mean 3.2–4.1c by class on today's pool), so the 5c standard-market gate cannot be copied to them. The protected gate in R10 (6c, bid 30c or more) is a proposal [P].

### 3.4 Rung, position, minutes, cushion [M]

Tracked YES legs, ask 0.90+, tight quotes.

| Cut | Legs | Hit | Mean ask | Hit − ask |
|---|---:|---:|---:|---:|
| Rung 2 | 293 | 91.5% | 92.7% | −1.2 ± 1.2 |
| Rung 3–4 | 104 | 98.1% | 91.9% | +6.2 ± 1.2 |
| Rung 5–6 | 15 | 86.7% | 92.5% | −5.9 ± 9.1 |
| Rung 7+ | 6 | 100% | 91.0% | — |
| Centre | 64 | 95.3% | 92.3% | +3.0 ± 2.1 |
| Forward | 180 | 93.9% | 92.7% | +1.2 ± 1.9 |
| Guard | 174 | 91.4% | 92.3% | −0.9 ± 1.9 |
| Mean minutes under 24 | 92 | 91.3% | 92.1% | −0.8 ± 3.0 |
| 24–30 | 108 | 96.3% | 92.6% | +3.7 ± 1.4 |
| 30+ | 209 | 91.9% | 92.6% | −0.7 ± 1.8 |
| Rung ÷ expected rebounds 0.35–0.50 | 232 | 92.2% | 92.7% | −0.5 ± 1.5 |
| 0.50–0.65 | 135 | 94.8% | 91.8% | +3.0 ± 1.5 |
| 0.65+ | 25 | 88.0% | 91.4% | −3.4 ± 7.5 |

Rung 3+ against rung 2: +6.1 ± 1.8 points clustered by date, ± 2.2 by player. Same sign before and after December 12 (+3.9 and +5.4 for rung 3+; −2.1 and −0.8 for rung 2) and on the 26 legs CLA-139 never analysed (26 of 26).

It does not carry to placed protected legs: inside the B band rung 3+ hit 86.7% and rung 2 hit 85.3% (§3.1). Minutes on placed protected legs are not monotone either: Dec 21–25, under 24 minutes 102 of 116, 24–30 minutes 32 of 35, 30+ minutes 33 of 37; December 26, 18 of 19, 16 of 21, 19 of 19.

**Reading.** The rung contrast is the largest effect in the tracked panel and it was found after looking. It is registered as a forward test (§7, P5), not a rule. Minutes give no gate; projected minutes under 20 stays a caution only [P]. The cushion table has 17 legs below a ratio of 0.35, which is where CLA-323 places its anchor gate (expected rebounds at least three times the rung), so it neither supports nor contradicts that brief.

Safest rung against the next rung up for the same player-game (all asks): 1,191 safest-rung legs hit 84.2% against an ask of 85.4%; 293 second-rung legs hit 71.7% against 75.0% (−3.4 ± 3.2).

### 3.5 Player share flags [M], with earlier results [C]

| Panel | `CTW_HI` | Middle | `CTW_LO` |
|---|---|---|---|
| Tracked YES, ask 0.90+, all widths, 17 dates: hit / ask (legs) | 91.2% / 92.7% (147) | 89.4% / 92.9% (123) | 94.2% / 92.4% (172) |
| … hit − ask | −1.6 ± 1.6 | −3.5 ± 2.7 | +1.8 ± 1.7 |
| … legs CLA-139 never analysed (3 dates) | 29 of 31 | 28 of 30 | 35 of 36 |
| Placed protected floors, Dec 21–25 [C, CLA-229] | 43 of 50 | 50 of 55 | 56 of 60 |
| Placed protected floors, Dec 26: hits (ask) | 17 of 18 (95.0%) | 11 of 14 (91.6%) | 25 of 27 (92.1%) |
| Dec 26 inside class A / B / C | 8 of 8 / 8 of 9 / 1 of 1 | 3 of 3 / 4 of 6 / 4 of 5 | 9 of 9 / 8 of 10 / 7 of 7 |

`CTW_LO` against everything else, tight quotes only, 162 against 247 legs: +1.8 ± 2.2 points clustered by date, ± 2.5 by player.

Split further, the low-share contrast is +6.0 ± 2.5 at rung 3+, −0.4 ± 3.3 at rung 2, +6.2 ± 3.0 for players averaging 28+ minutes and −5.8 ± 5.5 below that. The sign changes with the split.

**Reading.** The low-share group is on top in four tables and the middle group, not the high-share group, is at the bottom in three. A mechanism that ran from contested rebounding to missed floors would order the groups high, middle, low. It does not. The flag stays in the log and out of the order key. An earlier draft of this run showed a +7 point low-share gap on December 26; it came from averaging asks over ticket rows with a null ask and disappeared when fixed (§8).

### 3.6 Opponent flag: one later slate [M]

Earlier result [C, CLA-229]: YES rebounds legs against a flagged opponent ran 6.8 ± 3.0 points under ask over 17 dates, +4.2 ± 5.2 on a holdout, and a rule refit on earlier dates did not beat the ask.

On 90%+ legs in this run [M]: asks 0.90–0.96, flagged 85 legs hit 85.9% against 91.8% (−5.9 ± 3.0); unflagged 302 legs hit 94.4% against 92.1% (+2.3 ± 0.9).

December 26 placed legs, flags from games through December 25:

| Set | Flagged: hits / legs | Mean ask | Unflagged: hits / legs | Mean ask | Gap in hit − ask |
|---|---|---:|---|---:|---:|
| Protected YES | 18 / 20 (90.0%) | 93.2% | 36 / 40 (90.0%) | 92.7% | −0.5 |
| Protected YES, ask 0.90+ | 14 / 16 (87.5%) | 94.5% | 27 / 30 (90.0%) | 94.7% | −2.3 |
| All YES | 21 / 23 (91.3%) | 92.3% | 45 / 50 (90.0%) | 91.5% | +0.5 |

Flagged opponents that day: Charlotte 2 of 2, Dallas 6 of 7, Memphis 8 of 9, Toronto 5 of 5.

**Reading.** No support and no refutation: four games' worth of legs. The pre-registered test in CLA-229 (300 flagged tight-quote legs on 15 new slates) still stands at zero by its own definition, because the tracker has no graded rebounds row for December 26 on disk. These 20–23 placed legs are a side look.

### 3.7 Independence [M]

One leg per player-game (the tightest rung still at 90%+), all pairs on the same slate. "Expected" is the number of both-miss pairs if legs were independent.

| Panel | Pair type | Pairs | Clusters | Both missed | Expected from each leg's probability | Expected from the pooled miss rate | Residual correlation |
|---|---|---:|---:|---:|---:|---:|---:|
| Tracked legs (ask) | Teammates | 329 | 95 games | 1 | 1.8 | 1.3 | −0.011 |
| | Opponents, same game | 398 | 84 games | 1 | 2.2 | 2.4 | −0.058 |
| | Different games | 6,658 | 16 dates | 29 | 38.2 | 34.0 | −0.013 |
| Box panel (ladder) | Teammates | 1,044 | 183 games | 2 | 4.0 | 2.8 | −0.013 |
| | Opponents, same game | 1,365 | 183 games | 6 | 5.3 | 4.0 | +0.033 |
| | Different games | 21,297 | 27 dates | 71 | 81.4 | 64.3 | +0.007 |

Residual covariances with cluster errors: teammates −0.0007 ± 0.0034 and −0.0006 ± 0.0014; opponents −0.0040 ± 0.0029 and +0.0016 ± 0.0014; different games −0.0008 ± 0.0003 and +0.0004 ± 0.0005.

**Reading.** No pair type shows positive dependence. Teammates, who compete for the same rebounds, lean slightly negative, as CLA-109 found for ceilings and CLA-323 found on its own panel (r = −0.004 ± 0.022) [C]. Rebounds floors on different players can be multiplied. The per-team and per-game caps in §4.2 are therefore exposure limits [P], not correlation haircuts.

### 3.8 Exposure on real tickets, December 20–26 [M]

140 tickets, 43.8 legs each on average (5 to 150). 110 hold at least one priced, graded rebounds leg; those hold 13.5 on average.

| Rebounds legs on the ticket | Tickets | Mean count | Blocks clean: expected from asks | Observed | Mean misses per block: expected | Observed |
|---|---:|---:|---:|---:|---:|---:|
| 1–4 | 16 | 3.3 | 10.7 | 7 | 0.40 | 0.56 |
| 5–8 | 28 | 6.4 | 12.2 | 7 | 0.83 | 1.07 |
| 9–12 | 21 | 10.6 | 5.8 | 2 | 1.27 | 1.33 |
| 13+ | 45 | 22.9 | 6.4 | 4 | 2.07 | 2.38 |
| All | 110 | 13.5 | 35.0 | 20 | 1.36 | 1.58 |

Ticket-legs and misses by class: A 162 / 0; B 443 / 62 (14.0%); C 217 / 21 (9.7%); NO 525 / 75 (14.3%); unprotected YES and class D 136 / 16.

Copies of one YES rebounds leg across a slate's tickets:

| Tickets holding the leg | Legs | Hits | Mean ask | Stake riding |
|---|---:|---:|---:|---:|
| 1 | 104 | 84 (80.8%) | 88.1% | $177 |
| 2 | 51 | 45 (88.2%) | 88.3% | $157 |
| 3–4 | 86 | 76 (88.4%) | 91.8% | $650 |
| 5–8 | 47 | 45 (95.7%) | 92.1% | $1,108 |
| 9+ | 15 | 13 (86.7%) | 90.4% | $645 |

"Stake riding" adds the stake of every ticket that holds the leg, so a ticket is counted once per rebounds leg on it.

December 26: 73 YES rebounds legs, 7 misses. Those 7 sat on 33 ticket-slots with $161.28 riding. The largest: Brandon Ingram 2+ rebounds, protected ask 0.95, on 13 tickets holding $63.91 of the $164 staked on rebounds-carrying tickets that day.

**Reading.** Copied legs are not worse legs. The cost of copying is that one miss removes many tickets at once; the caps in R8 bound that.

### 3.9 Ticket-lint replay [M]

Each real ticket's rebounds legs are checked against the rules with the loosest (1000x) caps.

| Check | Tickets failing (of 110) |
|---|---:|
| Holds a B-band protected floor | 66 |
| Holds a NO rebounds leg | 78 |
| Holds a YES rebounds leg not marked protected in the ledger | 46 |
| Holds a floor priced under 0.80 | 5 |
| More than 4 class-C floors | 16 |
| More than 8 class-A floors | 11 |
| More than 2 rebounds legs on one team | 59 |
| More than 3 rebounds legs in one game | 65 |
| Two rebounds legs on one player | 0 |
| Passes every check | 1 |

I did not check whether Protected Picks was enabled at ticket level for the 46; the ledger rows only say the leg's market was not a protected one. CLA-229 read the placement gate as confining rebounds NO legs to rung 16+ [C]; 44 of the 45 NO rebounds legs placed on December 26 were below rung 16, so they reached tickets by a path that gate did not cover. That needs an owner's look.

Compliant subset (the ticket's class-A legs, up to 8, plus its class-C legs, up to 4, highest ask first):

| | Tickets | Mean legs kept | Blocks clean | Expected from rule probabilities | Expected from asks | Same tickets, full rebounds block clean |
|---|---:|---:|---:|---:|---:|---:|
| Dec 20–26 | 72 | 4.0 (1.8 A + 2.2 C) | 59 (81.9%) | 50.5 | 51.5 | 14 |
| Dec 26 only | 14 | 7.3 | 14 | 9.1 | — | 3 |

By date the kept block was clean on 16 of 23, 4 of 4, 11 of 17, 14 of 14 and 14 of 14 tickets. The kept block buys 1.46x of multiplier on average. The other 38 tickets had no class-A or class-C rebounds leg at all.

Block survival predicted by the rule probabilities over all legs on all 110 tickets: 29.6 against 20 observed and 35.0 from asks. The rule probabilities still overstate, because NO legs and unprotected legs are left at their ask.

### 3.10 Right tail and ceilings [M]

Box panel, ladder rungs the model rates between 3% and 30% (breakout rungs), players with 8+ earlier games, 28 dates.

| Set | Rung rows | Reached | Ladder said | Reached − ladder | Brier |
|---|---:|---:|---:|---:|---:|
| All | 6,460 | 10.9% | 10.4% | +0.4 ± 0.5 | 0.0930 |
| `CTW_HI` | 2,437 | 11.9% | 10.5% | +1.4 ± 0.7 | 0.0997 |
| Middle | 1,975 | 9.6% | 10.5% | −0.9 ± 0.8 | 0.0852 |
| `CTW_LO` | 2,048 | 10.8% | 10.3% | +0.5 ± 1.0 | 0.0925 |
| Opponent rate under 0.256 | 2,007 | 11.8% | 10.4% | +1.5 ± 0.7 | 0.1001 |
| Opponent rate 0.2936+ | 1,564 | 10.4% | 10.4% | 0.0 ± 1.3 | 0.0896 |

The ladder is calibrated in every probability band (3–7%: 5.4% against 4.7%; 7–15%: 10.7% against 10.6%; 15–30%: 20.0% against 19.5%). High-share players and soft-rebounding opponents each show about +1.4 points with z near 2. With about 45 contrasts that is not evidence, and the tracker holds no breakout-priced YES rebounds leg to test against a price. If anything it points the same way as the standing order: no NO ceilings.

Real NO rebounds legs on December 26: 37 of 45 hit. The 42 with a recorded ask hit 34 times (81.0%) against a mean ask of 84.8%; at rungs 12 and 14 it was 10 of 14 against asks near 87%.

### 3.11 Dabble [M]

Graded NBA rebounds-family legs on Dabble slips, October 21 – December 25.

| Market and side | Legs | Hits | Hit rate | Mean stated probability | Mean line |
|---|---:|---:|---:|---:|---:|
| Rebounds Less | 44 | 27 | 61.4% | 61.5% | 5.3 |
| Rebounds More | 15 | 11 | 73.3% | 55.0% | 4.7 |
| Points+rebounds+assists Less | 25 | 14 | 56.0% | 59.5% | 22.4 |
| Points+rebounds+assists More | 8 | 5 | 62.5% | 49.3% | 21.0 |
| Rebounds+assists More | 7 | 3 | 42.9% | 54.7% | 6.5 |
| Other combinations | 4 | 4 | — | — | — |

These are main-line legs near a coin flip, not floors. The sample cannot support a share-based rule, and I did not join the flags to it. The Dabble rules in §4.3 are structural.

---

## 4. The rules

Everything in this section is a shadow specification. While `promoted` is false it changes no leg, rung, price or stake.

### 4.1 Feature definitions

| Field | Definition |
|---|---|
| `price_class` | From the protected ask `a` at build time: A if `a ≥ 0.96`; B if `0.90 ≤ a < 0.96`; C if `0.80 ≤ a < 0.90`; D if `a < 0.80`; X if there is no ask |
| `p_rule` | Probability used in ticket arithmetic: A `min(a, 0.97)`; B `0.86`; C `a`; D and X none |
| `width` | `ask − bid` |
| Vetoes | `V_NO_CEILING` side is not YES · `V_NOT_PROTECTED` YES leg on a non-protected market · `V_IN_PLAY` not flagged pre-game or minutes to start at or below zero · `V_LISTED_OUT` injury status Out · `V_NO_QUOTE` bid or ask missing · `V_EMPTY_BOOK` bid under 0.30 · `V_WIDE_QUOTE` width over 0.06 · `V_BELOW_FLOOR_PRICE` class D |
| Cautions (demote to a "check" role) | `C_INJURY_TAG` any listed status other than Out · `C_LOW_MINUTES` projected minutes under 20 · `C_TEAM_CHANGED` |
| Other notes | `C_B_BAND` class B · `N_NO_FEED` ticker did not join the share feed · `N_THIN_FEED` fewer than 8 games or 20 rebounds of history |
| Log-only flags | `L_CTW_HI`, `L_CTW_LO`, `L_OPP_CRASH`, copied from `cla229.nba02.v1`; they affect nothing |
| `role` | `EXCLUDE` any veto · `ANCHOR` class A, no caution · `ANCHOR_CHECK` class A with a caution · `PRICED_FLOOR` class C, no caution · `PRICED_FLOOR_CHECK` class C with a caution · `LAST_RESORT` class B |
| `order_key` | role, then higher ask, then narrower quote, then ticker |

### 4.2 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Per leg.**

1. Protected Picks on; every YES rebounds leg is a `KXNBAREBPROT` market. No rebounds NO legs.
2. Only `ANCHOR` legs count toward a 90% probability floor. A B-band leg does not meet a 90% floor and, at 0.86, does not clear an 85% floor with any margin. A class-C leg counts toward an 85% floor only if its ask is 0.87 or more [P].
3. `ANCHOR_CHECK` and `PRICED_FLOOR_CHECK` legs wait for the injury report and a minutes check; they are not used on early tickets.
4. `LAST_RESORT` legs are used only if Blaine's requested ticket count cannot be met otherwise, at most one per ticket, counted at 0.86.
5. One rung per player: the safest listed rung. If that leg is capped or fails a gate, take the next `ANCHOR` by order, a different player. Never the same player's tighter rung, and never a B-band leg in its place. If no anchor is left, the ticket carries fewer rebounds legs.

**Per ticket** [P].

| Ladder | Class-A anchors, max | Class-C priced floors, max | B-band and NO legs | Sum of `1 − p_rule` over the rebounds block, max |
|---|---:|---:|---:|---:|
| 100x | 6 | 2 | 0 | 0.45 |
| 250x | 6 | 3 | 0 | 0.55 |
| 500x | 8 | 3 | 0 | 0.60 |
| 1000x | 8 | 4 | 0 | 0.70 |

With these caps the rebounds block supplies roughly 1.5x to 2.0x of the ticket's multiplier and survives 50–65% of the time by the rule probabilities. The rest of the multiplier has to come from other anchors and from the vetted independent tail-total boosters, which is the standing construction order.

**Independence requirements.**

1. Rebounds floors on different players, including teammates and opponents in one game, are multiplied with no haircut (§3.7).
2. One rebounds-bearing leg per player per ticket: rebounds, points+rebounds, rebounds+assists, points+rebounds+assists and double-double all count [C].
3. At most 2 rebounds legs per team and 3 per game per ticket [P]. These are exposure limits.
4. A rebounds floor and a tail-total booster on the same game are treated as independent. CLA-109 found that the expected rebound pool and the closing total carry no weight for rebound tails [C]; the pair itself was not tested here [H].

**Per slate** [P].

| Class | Tickets per wave holding one leg | Share of the slate's rebounds-carrying stake on one leg |
|---|---:|---:|
| A | 2 | 30% |
| C | 1 | 15% |
| B (override only) | 1 | 10% |

At $5.00 a ticket and ten tickets in a wave, that is at most $10.00 on one class-A leg and $5.00 on one class-C leg.

### 4.3 Dabble 16-leg slips

1. Exactly 16 legs. If a cap removes a rebounds leg, replace it with the next-best leg on a different player so the slip stays at 16.
2. A rebounds-family leg enters only through the builder's own probability ranking. No share flag changes its probability or its order.
3. At most 4 rebounds-family legs per slip, 1 per player, 2 per team [P]. The builder's existing limits (4 legs per game, 2 NBA Less legs per game) are untouched.
4. Where the same player has a Kalshi rung matching the Dabble line (More X.5 ↔ YES on rung X+1; Less X.5 ↔ NO on rung X+1) and the standard-market quote is narrower than 5c, use `min(builder probability, Kalshi mid)` [C, CLA-184 / CLA-265]. A wider quote gives no cap.
5. The Kalshi NO-ceiling veto is a Kalshi rule. Dabble rebounds Less legs stay under the builder's caps; the 44 graded ones were calibrated (61.4% against 61.5%).
6. Log the feed flags and, when a Kalshi match exists, the price class beside each rebounds leg.

### 4.4 Pre-bet audit and post-mortem

**Pre-bet (warnings only while not promoted).** For each ticket print: count of rebounds legs by class; block `p_rule` product against the product of asks; any of `REB_B_BAND`, `REB_NO_CEILING`, `REB_UNPROTECTED_YES`, `REB_SAME_PLAYER`, `REB_TEAM_OVER_2`, `REB_GAME_OVER_3`, `REB_COUNT_OVER_CAP`, `REB_IN_PLAY`, `REB_WIDE_QUOTE`. For the wave print copies and stake per leg against the R8 caps. A missing or stale share feed is not a reason to mark a leg unverified.

**Post-mortem.** Store beside every settled rebounds leg: `price_class`, `p_rule`, `role`, notes, copies, stake riding. Weekly: the §3.1 table with new legs only, the §3.9 violation counts, and block clean rate against `p_rule`. These logs are the samples for §7.

---

## 5. Worked examples

### 5.1 Today's pool before tip (no results opened)

Pool snapshot 1:52 PM PT, December 27: 108 protected rebounds floors in 12 games. Two are in play (Oklahoma City–Houston had tipped) and are excluded; their quotes were not used. No ticket was built or placed; live placement is on hold under the research-only override.

| Role | Legs | | Note | Legs |
|---|---:|---|---|---:|
| `ANCHOR` | 21 | | `C_B_BAND` | 55 |
| `ANCHOR_CHECK` | 2 | | `C_LOW_MINUTES` | 7 |
| `PRICED_FLOOR` | 28 | | `C_INJURY_TAG` | 4 |
| `PRICED_FLOOR_CHECK` | 1 | | `N_NO_FEED` / `N_THIN_FEED` | 4 / 1 |
| `LAST_RESORT` | 54 | | `L_CTW_LO` / `L_CTW_HI` / `L_OPP_CRASH` | 42 / 29 / 16 |
| `EXCLUDE` (in play) | 2 | | | |

The 21 anchors, in order (bid / ask): Edgecombe 2+ 0.94/0.99; Champagnie 2+ 0.95/0.98; McDaniels 2+ 0.95/0.98; Harper 2+, Boozer 2+, A. Gordon 2+, J. Hayes 2+ 0.94/0.98; Castle 2+ 0.93/0.98; B. Miller (CHA) 2+, J. Brown (PHI) 2+, Clingan 6+, Mobley 4+ 0.93/0.97; Suggs 2+ 0.92/0.97; Jokić 6+ 0.93/0.96; Podziemski 2+, A. Bailey 2+ 0.93/0.96; T. Harris 2+, Anunoby 2+, J. Allen 4+ 0.92/0.96; D. Wolf 2+, Burries 2+ 0.91/0.96.

The two `ANCHOR_CHECK` legs are B. Miller (LAC) 2+ and A. Bona 2+, both at 0.98 with 16 and 15 projected minutes. Four tickers with a position suffix instead of a jersey number (for example `DETKHUERTERSF`) did not join the feed; they keep their price class and carry `N_NO_FEED`.

Flags among the anchors: 9 `L_CTW_LO`, 5 `L_CTW_HI`, 1 `L_OPP_CRASH` (Podziemski, against Minnesota). They change nothing.

Dealing anchors and priced floors across the four ladders, one ticket per leg, 2 per team and 3 per game at most:

| Ladder | Anchors | Priced floors | Block survival by rule | Product of asks | Multiplier from the block | Expected misses |
|---|---|---|---:|---:|---:|---:|
| 100x | Edgecombe, Boozer, B. Miller (CHA), Suggs, T. Harris, Burries | Dybantsa 4+ 0.89, C. Johnson (DEN) 2+ 0.89 | 0.646 | 0.666 | 1.50x | 0.42 |
| 250x | Champagnie, A. Gordon, J. Brown (PHI), Jokić 6+, Anunoby | C. Bryant 0.89, P. Watson 0.88, K. George 0.88 | 0.580 | 0.592 | 1.69x | 0.52 |
| 500x | McDaniels, J. Hayes, Clingan 6+, Podziemski, J. Allen 4+ | Markkanen 4+ 0.89, Herro 0.88, Alexander-Walker 0.87 | 0.573 | 0.585 | 1.71x | 0.53 |
| 1000x | Harper, Castle, Mobley 4+, A. Bailey, D. Wolf | Randle 4+ 0.89, Grimes 0.88, W. Carter 6+ 0.87, Morant 0.87 | 0.499 | 0.509 | 1.96x | 0.66 |

Every block is inside its §4.2 cap. With 21 anchors and a one-ticket copy cap the two larger ladders get 5 anchors, not 8; they go short and do not reuse a leg.

**Sealed forecast for these 106 pre-game legs** (ungraded; to be scored only by whoever opens the forward holdout):

| Class | Legs | Expected hits from asks | Expected hits from `p_rule` |
|---|---:|---:|---:|
| A | 23 | 22.34 | 22.23 |
| B | 54 | 49.89 | 46.44 |
| C | 29 | 24.88 | 24.88 |

### 5.2 Post-mortem: December 26

Six protected rebounds floors missed. Five were class B: Ingram 2+ (0.95, 13 tickets), A. Thompson 4+ (0.95, 9), D. Murray 2+ (0.92, 6), Nesmith 2+ (0.93, 3), Sensabaugh 2+ (0.92, 3). One was class C: J. Green 2+ (0.88, 1 ticket). Class A went 20 for 20.

Under the rules the five B legs are not on any ticket, and the class-C leg sits on one ticket. The 14 tickets that held any class-A or class-C rebounds leg would have kept a clean rebounds block on all 14; three had one. Their flags would not have helped: Ingram was `CTW_LO` against a flagged opponent, Thompson `CTW_HI` against an unflagged one.

### 5.3 Rung switch

Jokić 6+ rebounds is an anchor today at 0.93/0.96. Suppose it is already on two tickets of the wave. The next ticket does not take Jokić 8+ (a tighter rung, which is a lower-priced, lower-class leg by construction) and does not take a B-band leg. It takes the next anchor in order, Podziemski 2+ at 0.93/0.96, a different player. If every anchor is at its cap, the ticket carries one fewer rebounds leg.

### 5.4 Same-player stack

Mobley 4+ rebounds (anchor) and Mobley points+rebounds+assists on one ticket: rejected by R6, whatever the second leg's price. A minutes shock or early exit breaks both at once. Mobley 4+ and Jarrett Allen 4+ on one ticket: allowed. Teammate pairs missed together once in 329 tracked pairs against 1.8 expected.

### 5.5 Dollars

A $5.00 ticket whose rebounds block is ten B-band legs at a mean ask of 0.924: the asks price the block to survive 45.4% of the time; at the observed 85.8% per leg it survives 21.6%. If the rest of the ticket is fairly priced and the ticket pays the product of asks, expected return is $5.00 × 0.216 / 0.454 = **$2.38**.

The same $5.00 with the 100x block from §5.1 (six anchors and two priced floors): priced 66.6%, rule estimate 64.6%, expected return **$4.85**.

The difference is $2.47 per $5.00 ticket. This is an illustration, not a forecast: it rests on five dates of B-band results, and large tickets fill below the product of asks [C].

### 5.6 Dabble slip

Constructed for illustration; these are not lines from a real board. A 16-leg draft holds five rebounds-family legs: Towns rebounds More 9.5, Towns points+rebounds+assists More, Sabonis rebounds Less 12.5, Gobert rebounds More 9.5, Markkanen rebounds More 5.5. Rule 3 removes the Towns combination leg (second leg on one player) and leaves four, the cap. The builder fills the sixteenth place with its next-best leg on a different player. If Kalshi lists Gobert 10+ at a tight standard-market mid of 0.60 and the builder says 0.66, the leg is scored at 0.60.

---

## 6. Prototype

### 6.1 Stages

All in `research/claude_architect/reports/CLA-324_scripts/`.

| Stage | Input | Output | Ran here? |
|---|---|---|---|
| R1 join | pool legs + `cla229.nba02.v1` feed | `pool_1352_reb_joined.json` (108) | Yes, inline jq |
| R2 leg rules | R1 output | `shadow_cla324_legrules_2026-12-27.jsonl` (108) | Yes |
| P ladder deal | R2 output | `shadow_cla324_picks_2026-12-27.jsonl` (4) | Yes |
| T ticket lint | real ticket-legs | tables in §3.9 | Yes |
| Forward table | ticket-legs + stage-A rows | `fwd_dec26_reb.jsonl` (118) | Yes |
| Python port and tests | fixtures and jq goldens | — | **No** |

### 6.2 Pseudocode

```
def price_class(ask):
    if ask is None: return "X"
    return "A" if ask >= 0.96 else "B" if ask >= 0.90 else "C" if ask >= 0.80 else "D"

def p_rule(cls, ask):
    return {"A": min(ask, 0.97), "B": 0.86, "C": ask}.get(cls)       # D, X -> None

def classify(leg, feed_row):
    vetoes, notes = [], []
    if leg.side != "yes":                         vetoes.append("V_NO_CEILING")
    elif not leg.protected:                       vetoes.append("V_NOT_PROTECTED")
    if not leg.pregame or (leg.minutes_to_start is not None and leg.minutes_to_start <= 0):
                                                  vetoes.append("V_IN_PLAY")
    if feed_row and (feed_row.injury == "Out" or "LISTED_OUT" in feed_row.flags):
                                                  vetoes.append("V_LISTED_OUT")
    if leg.bid is None or leg.ask is None:        vetoes.append("V_NO_QUOTE")
    elif leg.bid < 0.30:                          vetoes.append("V_EMPTY_BOOK")
    elif leg.ask - leg.bid > 0.06 + 1e-4:         vetoes.append("V_WIDE_QUOTE")
    cls = price_class(leg.ask)
    if cls == "D":                                vetoes.append("V_BELOW_FLOOR_PRICE")
    if cls == "B":                                notes.append("C_B_BAND")
    cautions = injury tag other than Out or "Not listed"; projected minutes < 20; team changed
    notes += cautions + feed-status notes + log-only flags
    role = ("EXCLUDE" if vetoes else
            "ANCHOR" if cls == "A" and not cautions else "ANCHOR_CHECK" if cls == "A" else
            "PRICED_FLOOR" if cls == "C" and not cautions else "PRICED_FLOOR_CHECK" if cls == "C" else
            "LAST_RESORT")
    return row(cls, p_rule(cls, leg.ask), vetoes, notes, role,
               order_key=(ROLE_RANK[role], -leg.ask, leg.ask - leg.bid, leg.ticker),
               promoted=False, action="NONE", leg_adjust_pp=0.0, max_stake_change_usd=0.0)

def deal(sorted_legs, caps, per_team=2, per_game=3):      # four ladders, one ticket per leg
    tickets, start = [[], [], [], []], 0
    for leg in sorted_legs:
        for j in [(start + i) % 4 for i in range(4)]:
            if len(tickets[j]) < caps[j] and count(tickets[j], team=leg.team) < per_team \
               and count(tickets[j], game=leg.game) < per_game:
                tickets[j].append(leg); start = (j + 1) % 4; break
    return tickets       # anchors: caps (6, 6, 8, 8); priced floors: caps (2, 3, 3, 4)

def lint_ticket(rebounds_legs, ladder):
    counts by class; flags for B, NO, unprotected YES, class D, over-cap counts,
    more than 1 per player, more than 2 per team, more than 3 per game;
    block_p_rule = product(p_rule or ask); block_ask = product(ask)
```

### 6.3 Shadow-output schema `cla324.nba02.legrules.v1`

One JSON object per line, one row per pool leg, 28 keys.

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla324.nba02.legrules.v1` |
| `sport`, `slate_date`, `pool_snapshot` | string | always `NBA`; slate; pool file tag |
| `ticker`, `game`, `team`, `player_seg` | string | Kalshi ticker with side, game segment, Kalshi team code, player segment |
| `side`, `protected`, `threshold` | string, bool, number | leg identity |
| `bid`, `ask`, `mid`, `width`, `minutes_to_start` | number | quote at the snapshot |
| `price_class`, `p_rule` | string, number or null | §4.1 |
| `vetoes`, `notes` | list of strings | §4.1 |
| `role`, `order_key`, `rank` | string, list, int | §4.1; `rank` is the position after sorting |
| `feed` | object | `status`, `position`, `ctw_z10`, `opp_orb_asof`, `projected_minutes`, `injury_status` from `cla229.nba02.v1` |
| `promoted` | bool | always `false` |
| `action` | string | always `NONE` |
| `leg_adjust_pp` | number | always `0.0` |
| `max_stake_change_usd` | number | always `0.0` (dollars) |

Sample row from today's file:

```json
{"schema_version": "cla324.nba02.legrules.v1", "sport": "NBA", "slate_date": "2026-12-27",
 "pool_snapshot": "latest_1352", "ticker": "KXNBAREBPROT-26DEC27INDDEN-DENNJOKIC15-6:yes",
 "game": "INDDEN", "team": "DEN", "player_seg": "DENNJOKIC15", "side": "yes", "protected": true,
 "threshold": 6.0, "bid": 0.93, "ask": 0.96, "mid": 0.945, "width": 0.03, "minutes_to_start": 197.9,
 "price_class": "A", "p_rule": 0.96, "vetoes": [], "notes": [], "role": "ANCHOR", "rank": 14,
 "feed": {"status": "OK_STALE", "position": "C", "ctw_z10": -0.08, "opp_orb_asof": 0.229,
          "projected_minutes": 35, "injury_status": "Not listed"},
 "promoted": false, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0}
```

(Feed values are rounded and `order_key` is left out of this sample; the row in the file has all 28 keys.) The pick-list file uses `cla324.nba02.picks.v1`: `ladder`, `anchors`, `priced_floors`, `tickers`, counts, `block_p_rule`, `block_ask_product`, `block_multiple`, `exp_miss_rule`, `max_per_team`, `max_per_game`, `promoted=false`, `action=NONE`.

### 6.4 Review of the stage programs

The stages were read against their outputs and re-run on synthetic fixtures (`tests/`). Behaviours a reader might not expect:

- A leg with no `pregame` flag is treated as in play and excluded. A leg with no `protected` field is treated as not protected. Both are the cautious reading.
- Any injury status other than `Not listed` or `Out` raises `C_INJURY_TAG`, including mild ones such as "Probable".
- Class B has no "check" role. A B-band leg with a caution is still `LAST_RESORT` and carries the caution in `notes`.
- `rank` runs over every row, excluded rows included. Filter by `role` before using it.
- Stage P drops a leg without a message when no ladder can take it (count, team or game limit). It does not list undealt legs.
- Stage R1 joins a ticker to the first feed row whose prefix matches and is followed by digits. Two teammates with the same initial and surname would both take that row. The feed supplies projected minutes and injury status, so a wrong match could raise or miss a caution; it cannot change a price class. None of today's 108 legs matched more than one feed row; 4 matched none.
- The width gate compares against 0.0601, so that 0.99 − 0.93 (0.06000000000000005 in floating point) passes.
- Stage T drops ticket-legs with a null ask or no grade before counting. Its counts are of priced, graded legs.

Defects the packaging review found by probing the stages (programs left unchanged; fix before any consumer reads them):

- **Stage P applies the team and game caps to anchors and to priced floors separately**, so a ladder could end up with more than 2 legs on one team once both deals are merged. Today's four blocks are inside the caps (at most 2 per team and 2 per game), but the program does not guarantee it.
- **Stage P has no per-player cap.** It relies on the pool listing one rung per player, which was true today.
- **Stage P stops with an error on an empty ladder**, and the stage T summary stops when a date has no kept leg or the input has no NO leg. Both need guards.
- A leg with no feed row can still be a full `ANCHOR`. That follows the rule that the feed is optional, but such a leg has had no minutes or injury check.
- `C_LOW_MINUTES` also fires on players listed Out, and `price_class` and `p_rule` are filled on excluded rows (a vetoed NO leg can show class B and 0.86). Read `role` first.
- `slate_date` and `pool_snapshot` are hard-coded in stage R2.

Fixture check: 49 of 49 hand-derived assertions pass on the synthetic legs and tickets (`tests/assertions_result.json`). The Python port was written from the stage programs and has not been run. `README.md` (run order, golden values) and `passes.md` (the analysis programs behind §3) were written by a packaging step at 4:13–4:14 PM PT; I did not re-read them in full before this report closed.

---

## 7. Promotion criteria

Written before any forward data. Standing rules apply to every gate: paper-test first, count every tested version in the multiple-testing ledger, keep the untouched holdout, forward t-statistic of 3.0 or more, and nothing goes live until Blaine has seen it and said yes. Legs dated on or before December 26, 2026 do not count toward any gate.

**P0 — engineering.** The Python self-test and unit tests pass where Python runs; Python output equals the jq goldens on the fixtures and on today's 108 rows; the share feed is written 60 minutes before first tip on ten consecutive slates.

**P1 — price classes (R1–R3).** Paper sample: every protected rebounds floor in the last pre-tip pool snapshot of each slate, graded, bet or not.
- Size: 400 or more new class-B legs and 150 or more new class-A legs, on 15 or more slates and 60 or more games.
- Pass, all of: class B hit − ask is −3.0 points or lower with a game-clustered t of −3.0 or lower; class A hit rate is 95.0% or more and no more than 1.5 points under its ask; the §3.2 flat probability beats the ask on class-B Brier with t of 3.0 or more.
- Stop for futility: class-B gap above −2.0 points after 300 legs.
- If it passes: propose to Blaine that B-band rebounds floors leave live tickets and that only class A counts toward a 90% floor.

**P2 — caps (R7, R8).** These are exposure controls, not edges; their promotion is Blaine's decision on the replay in §3.9. Supporting forward check: 60 or more paper blocks dealt by stage P, with clean count inside two standard errors of the `p_rule` prediction, and compared with the rebounds blocks of the live tickets on the same slates.

**P3 — `OPP_CRASH`.** CLA-229 gate G1 unchanged (300 flagged tight-quote YES legs, 15 slates, 8 opponents). Added here: stop for futility if the gap is above −2.0 points after 150 new flagged legs. Strict count today: 0.

**P4 — player share flags.** Closed as a probability input (CLA-229 G4) and, from this run, as an ordering rule. Reopen only if true tracking counts arrive and pass the reliability check in CLA-229 §8.

**P5 — rung 3+ lead.** 250 or more new tracked YES legs at rung 3+, ask 0.90+, tight quotes, with their rung-2 peers. Pass only if the contrast is +4.0 points or more with a player-clustered t of 3.0 or more **and** the sign holds on 100 or more new placed protected legs. Otherwise close.

Sunset: gates not met by the end of the 2026-27 regular season close with whatever sample exists.

---

## 8. Limits and what was not verified

- **Five placed dates.** The class table rests on December 21, 22, 23, 25 and 26. The B-band gap has a game-clustered z of −2.4; that is a lead consistent with earlier protected-leg work [C], not a proven effect.
- **Cuts chosen here.** 0.90, 0.80, the B probability of 0.86, the 0.97 ceiling for class A and every cap were set after seeing these tables. The replay in §3.9 is therefore in-sample except for the 0.96 cut on December 26.
- **Placed legs are selected legs.** Results describe what the builder chose, not every quote.
- **Asks are averaged over tickets.** Ten legs had asks more than 3c apart across tickets; class is assigned on the mean.
- **A bug caught in this run.** The first December 26 table averaged asks over ticket rows that had a null ask, which lowered some asks by up to 15c and produced a false +7 point `CTW_LO` gap. The table in §3.5 and §3.6 is the corrected one. Three NO legs have no ask at all and are excluded from price tables.
- **The share is a twin.** NBA tracking contested rebounds are still not on disk. Web access is withheld, so the endpoint and its headers remain unverified [C].
- **Stale feed.** ESPN summaries are missing for the December 22, 23, 24 and 26 slates, so most feed rows today are `OK_STALE` [C]. The price-class rules do not depend on the feed.
- **Protected quote width.** The 6c gate is untested; only 26 graded protected rebounds legs on disk carry both bid and ask.
- **Not checked.** Whether Protected Picks was on at ticket level for the 46 tickets with a non-protected YES rebounds leg; how NO rebounds legs under rung 16 reached December 26 tickets; the builders' own leg loaders.
- **Python.** The port and its tests were written and never run.
- **Sealed data.** No result for a game dated December 27 or later was opened. Two in-play quotes in the pool snapshot were excluded and not used.

---

## 9. Files

All under `research/claude_architect/reports/CLA-324_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `pool_1352_reb_joined.json` | 108 | Stage R1: pre-tip protected rebounds legs joined to the share feed |
| `shadow_cla324_legrules_2026-12-27.jsonl` | 108 | Stage R2: schema `cla324.nba02.legrules.v1`, all rows inert |
| `shadow_cla324_picks_2026-12-27.jsonl` | 4 | Stage P: one rebounds block per ladder |
| `fwd_dec26_reb.jsonl` | 118 | December 26 placed rebounds legs with as-of opponent rate and share score |
| `ledger_entry_cla324.json` | — | Tests run, variants counted, sealed forward registration |
| `stage_r1_join.jq`, `stage_r2_legrules.jq`, `stage_p_picks.jq`, `stage_t_ticket_rows.jq`, `stage_t_ticket_lint.jq`, `fwd_dec26_build.jq` | — | The stage programs as executed (run by pasting the body inline; `jq -f` is refused here) |
| `tests/fixture_pool_joined.json`, `tests/fixture_ticket_legs.jsonl` | — | Synthetic legs and tickets covering each veto, note, role and class boundary |
| `tests/expected_legrules.jsonl`, `expected_picks.jsonl`, `expected_ticket_rows.jsonl`, `expected_ticket_lint.json`, `assertions_result.json` | — | jq outputs on the fixtures; 49 of 49 hand-derived assertions pass |
| `cla324_reb_leg_rules.py`, `test_cla324_reb_leg_rules.py` | — | Python port and unit tests, **not executed** |
| `README.md`, `passes.md` | — | Run order with golden values, and the analysis programs behind §3 |

Inputs reused from earlier briefs: `CLA-229_scripts/` (legs, rung panel, stage-A rows, share feed), `CLA-305_scripts/ticket_legs_rung.jsonl`, `CLA-297_scripts/` (pool and graded bid/ask extracts), `CLA-102_scripts/prot_yes_joined.jsonl`, `CLA-088_scripts/legs_u.jsonl`.
