# CLA-907 — Walk-Forward Validation: Wide-open 3PA frequency (6+ ft), pass 4

Claude Architect (frontier run) · written 2026-12-30, about 4:30 AM PT · research/spec/prototype only.
Catalog item NBA-04 (`research/discovery/niche_micro_stats_catalog.md:58`). Follows CLA-141 (walk-forward, reject),
CLA-231 (prototype), CLA-326 (leg rules), CLA-420 (post-mortem), CLA-512 (cross-sport), CLA-605 (live/sharp).

## Executive summary

1. **Verdict: REJECT, unchanged, and close the topic for the play-by-play twin.** On two independent price baselines
   the wide-open twin adds nothing to 90%+ legs, protected floors, NO ceilings or tail totals. Nothing here changes
   a pick, a probability or a stake ($0 at risk).
2. **The metric as defined (closest defender 6+ ft) is still not on disk.** `data/raw/nba_tracking/` still holds
   only the archive note. Every number is for the set-jumper twin from ESPN play-by-play.
3. **New in this pass: Python ran**, so I tested what the jq passes could not: all twin features jointly (ridge),
   step and interaction terms, and a within-date permutation null. Against the Kalshi mid (1,961 out-of-sample legs,
   9 dates) every arm made Brier worse: joint +133 ± 81, step/interaction +288 ± 169 (×10⁻⁵).
4. **New baseline: the production forecast itself.** 3,746 out-of-sample rung legs built from the last pre-tip
   production pmf (46 games, Dec 13–25). At 90%+ ceilings the opponent twin contrast is −2.5 points
   (permutation p = 0.29); at 90%+ floors it has the wrong sign (−8.1, p = 0.13, 59 legs).
5. **One real effect, and it is not about openness and not at 90%+.** At production probabilities of 15–65% the
   production ladder under-reacts to plain opponent 3PA allowed: +8.5 points (p = 0.003) and +9.5 points
   (p = 0.029), same sign in both folds. The wide-open version does worse than the plain count. The Kalshi mid
   already holds it. This is a production-model calibration lead (F907-1), not a ticket rule.
6. **The CLA-231 "volume" lead is a placement artefact so far.** High wide-open-volume YES floors beat the mid by
   11.5 points among placed legs (70 flagged of 151) and by 0.7 among passed legs (147 flagged of 264). Plain
   attempts per 36 separates the placed legs about as well. It stays a forward test (F907-2).
7. **The z ≥ 2.5 bar is too loose for opponent-level features.** Shuffling opponents within a date, the 95th
   percentile of the largest |z| across the four 85%+/90%+ cells is 3.3 to 3.9. Promotion tests on such features
   should use the permutation p-value.
8. **Tail totals:** r = +0.01 between the game-level twin and the absolute total miss (83 games, p = 0.93).
   Pass 1's weak −0.11 lean did not reappear.
9. **Not done:** Dabble legs were not re-tested (the graded extract from pass 1 is no longer on disk), and one
   multi-threaded run of mine stalled on a loaded box (§9).

Evidence marks: **[V]** computed in this session by an executed program · **[R]** read from a repo file or an earlier
report · **[U]** not verified here.

---

## 1. What pass 4 adds

| Earlier result | Pass 4 extension |
|---|---|
| CLA-141 tested one twin feature at a time, linear offsets, in jq | Joint ridge arm and a step/interaction arm, refit each fold [V] (§5.1, §5.2) |
| CLA-141 judged cells by date-clustered z | Within-date permutation of the opponent feature across team-games; family-wise null for the largest \|z\| [V] (§5.4) |
| CLA-141 §6.6 checked the production residual on real tracker legs only (mostly tail rungs) | Full rung ladder from the last pre-tip production pmf for every forecast player, all rungs 1+ to 6+ [V] (§5.2) |
| CLA-231 and CLA-326 left the "volume flag" as a forward test | Split into placed and passed legs; plain-volume control [V] (§5.3) |
| CLA-141 §6.5 tail totals against the closing total (extract now gone) | Re-run against the pregame Pinnacle total and spread stored in the forecast files [V] (§5.5) |

Standing rules are unchanged and nothing below relaxes them: Protected Picks on every Kalshi parlay, `*PROT` on every
YES player prop, Dabble slips at exactly 16 legs, and a capped ceiling rung means a different player, never a tighter
rung. No results for games on or after December 27 were opened; the latest outcome used is December 25.

---

## 2. Data

### 2.1 Still missing [V]

- Closest-defender shot data: `data/raw/nba_tracking/` holds one file, `ARCHIVED_TO_DRIVE.md` (242 bytes). A search
  of `research/**/*.py` for `leaguedashplayerptshot`, `CloseDefDist`, `ptshot`, `wide_open` finds only the
  CLA-141 and CLA-231 prototypes. No collector exists.
- Most pass-1 extracts are gone. `CLA-141_scripts/` now holds only the README, the prototype and two aggregate
  files; `sh.jsonl`, `pgx.jsonl`, `f141.jsonl`, `legs141.jsonl` and the 2025-26 files are no longer there. The same
  is true of `CLA-053_scripts/` (empty), the CLA-085 closing-line extract and the CLA-088 Dabble leg table. I did
  not rebuild the 2025-26 box test; pass 1's result for that season stands as reported [R].

### 2.2 Used [V]

| Source | Content | Size |
|---|---|---|
| `CLA-605_scripts/half.jsonl` | Player-games with CLA-231 as-of features (`mu3`, `t36`, `wo36`, `wosh`, `pm`) and per-half three-point attempts, makes, set jumpers, open-twin attempts, pull-ups | 7,079 rows, 330 games, 47 dates, Oct 22 – Dec 25 |
| `CLA-605_scripts/univ_half.jsonl` | Two-sided Kalshi `KXNBA3PT` universe with last pre-tip bid and ask, result, `placed`, `pprot` | 2,778 legs, 15 dates, Dec 3–25; 2,646 with a quote 4c wide or tighter |
| `data/predictions/nba_2026-*.json` | Production forecasts: `markets.player_threes.pmf`, `forecast_built_at`, `game_tip_utc`, Pinnacle `blowout_total` and `blowout_spread` | 161 files dated before Dec 27; 4,526 player-forecasts built before tip |
| `data/raw/nba_v2/summary/<gid>.json` | Final scores only (header), for totals | 346 files on disk |

Rebuild check against pass 1 [V]: opponent allowance `das` SD 0.081 (pass 1: 0.083), `dat` SD 0.052 (0.050),
r(`wo36`, `t36`) 0.80 (0.79), first stage r(`das`, set 3PA allowed tonight) 0.307 on 506 team-games (0.30 on 448).
The rebuilt features match.

**Coverage limit of the production panel.** Only 2,123 player-games on 16 dates (Dec 2–25, 99 games) have a
forecast that was built before tip and joins to a box row; all are model family `v3_glm`. Median lead before tip is
45 minutes. Earlier slates either lack the timestamps or were built after tip. So this panel is one month, not the
season.

---

## 3. Feature definitions (as-of, unchanged from CLA-141 §3)

All sums use games with date strictly before the game's date. League constants `L_*` are as-of too.

```
set 3PA      = ESPN play type "Jump Shot" / "Jump Shot Bank" (heaves dropped)          # the wide-open twin
open 3PA     = set and (corner or transition or kick-out)                               # strict twin
wo36  = 36 * (S3 + 100 * L_set_per_min) / (MIN + 100)       # player set 3PA per 36      (from CLA-231)
wosh  = (S3 + 10 * L_set_share) / (T3 + 10)                 # player set share of 3PA    (from CLA-231)
t36   = 36 * (T3 + 100 * L_3pa_per_min) / (MIN + 100)       # plain volume: control
das   = ((AS3 + 5 * L_set_allowed_pg) / (n + 5)) / L_set_allowed_pg - 1     # opponent twin allowance
dat   = ((AT3 + 5 * L_3pa_allowed_pg) / (n + 5)) / L_3pa_allowed_pg - 1     # opponent plain allowance: control
dao   = same with strict open 3PA
dash  = (AS3 + 100 * L_set_share) / (AT3 + 100) - L_set_share               # opponent set share allowed
xwo   = wo36 * das
gwo   = (fos_A + das_B + fos_B + das_A) / 2                                 # game level, for totals
```

Eligibility: player has 5+ prior games in the table, opponent has 5+ prior team-games.
Tercile cuts: z above +0.43 or below −0.43 using the training block's mean and SD.
Fixed cuts carried from earlier passes: `wo36 > 4.37`, `das > 0.034`, `das ≤ −0.036` (CLA-141 §8).
New fixed cut, set before any result was seen: `t36 > 6.5`.

Correlation of `das` with `dat` on eligible team-games is 0.90 [V]. The twin and the plain count are nearly the same
variable at team level.

---

## 4. Walk-forward design

Every fit uses only rows dated before the test block. Features are z-scored on the training block.

**Test K (Kalshi mid).** 2,581 legs after keeping quotes ≤ 4c wide, eligible players and opponents, results that
agree with the box, and one row per (game, player, rung). Every leg is turned to the YES event; `x = logit(mid_yes)`.
First 6 dates train only; each of the next 9 dates (Dec 10–25) is tested once: 1,961 test legs, 68 games.

**Test P (production ladder).** For each joined player-game, rungs k = 1..6 with production
`p = P(threes ≥ k)` from the pmf, kept if 0.02 ≤ p ≤ 0.98: 8,060 legs on 16 dates. First 10 dates train only; two
test blocks of 3 dates (Dec 13–17, Dec 18–25): 3,746 test legs, 46 games.

Arms, all refit per fold:

| Arm | Model |
|---|---|
| baseline `p0` | `σ(a + b·x)` |
| single feature | `σ(a + b·x + d·z_f)` for each of `wosh, wo36, t36, das, dat, dao, dash, xwo` |
| `joint` | ridge logistic on `x` and all eight z-scores (C = 0.05) |
| `nl` | logistic on `x`, high/low tercile dummies for `das`, `wo36`, `wosh`, price × dummy, and the four `das` × `wo36` corner cells (C = 0.5) |

Regions are set by the raw price a builder sees: YES ≥ 0.90, YES ≥ 0.85, NO ≥ 0.90 (YES price ≤ 0.10),
NO ≥ 0.85, mid 0.35–0.65. ΔBrier is arm minus baseline; negative is better; "±" is one date-clustered standard error.

**A warning on those standard errors.** Test P has 6 test dates and Test K has 9. With that few clusters a
date-clustered z is unreliable (§5.4 measures by how much). Tercile contrasts below also show a game-clustered SE and,
for opponent features, a permutation p-value. Read the permutation p first.

**Permutation null.** The opponent feature is shuffled across the team-games of the same date (200 draws for the
family test, 2,000 for the mid-rung test), which keeps every player, price and outcome fixed and breaks only the
link to the opponent.

A gradient-boosting arm was planned and dropped (§9).

---

## 5. Results

### 5.1 Test K: Kalshi mid [V]

Price quality on the test dates: YES ≥ 0.90: 67 legs hit 89.6% vs mid 91.3%. YES ≥ 0.85: 190 legs, 92.1% vs 88.8%.
NO ≥ 0.90: 408 legs, 94.6% vs 93.3%. NO ≥ 0.85: 692 legs, 92.1% vs 90.9%. Final-fold mid recalibration (a, b) =
(0.03, 1.06): the mid needs no correction.

ΔBrier × 10⁵ (baseline Brier: all 0.1310, YES ≥ 0.90 0.0954, NO ≥ 0.90 0.0510):

| Arm | All (1,961) | YES ≥ 0.90 (67) | YES ≥ 0.85 (190) | NO ≥ 0.90 (408) | NO ≥ 0.85 (692) |
|---|---|---|---|---|---|
| `wosh` | +49 ± 54 | +14 ± 60 | +26 ± 41 | −18 ± 15 | +19 ± 16 |
| `wo36` | +78 ± 75 | +2 ± 65 | +76 ± 35 | −5 ± 16 | −6 ± 24 |
| `t36` (control) | +26 ± 13 | +1 ± 7 | −3 ± 7 | −5 ± 4 | −6 ± 7 |
| `das` | +36 ± 22 | −73 ± 52 | −55 ± 49 | −3 ± 10 | +17 ± 11 |
| `dat` (control) | +27 ± 15 | −46 ± 32 | −58 ± 39 | −5 ± 9 | +13 ± 8 |
| `dao` | +22 ± 14 | −46 ± 42 | −44 ± 33 | −6 ± 8 | +13 ± 10 |
| `dash` | +31 ± 18 | −74 ± 62 | −19 ± 41 | +4 ± 6 | +17 ± 11 |
| `xwo` | +32 ± 21 | −58 ± 50 | −50 ± 38 | 0 ± 9 | +14 ± 8 |
| **`joint`** | **+133 ± 81** | −153 ± 141 | +60 ± 45 | −9 ± 31 | +43 ± 38 |
| **`nl`** | **+288 ± 169** | +96 ± 273 | +54 ± 58 | +77 ± 54 | +108 ± 59 |

- Over all 60 cells (6 regions × 10 arms, the thin 40-leg mid band included): **0 at z ≤ −2, 2 at z ≥ +2**
  (`wo36` on YES ≥ 0.85 and `joint` on the mid band; a third sits at 1.998). On all legs every arm is worse.
- The joint and step/interaction arms are the worst of all. Adding more twin terms adds noise, not signal.
- Fitted weights shrink toward zero as training grows: `wosh` −0.24 → −0.08, `das` +0.14 → 0.00, `wo36` −0.26 → −0.06.

Tercile contrasts, hit minus mid in the leg's own direction (high minus low tercile):

| Cell | High tercile | Low tercile | Contrast (date SE; game SE) | 90% interval |
|---|---|---|---|---|
| NO ≥ 0.90 × `das` | 134: 93.3% vs 93.3 | 195: 94.4% vs 93.4 | −1.0 (2.6; 3.0) | −5.3 to +3.2 |
| NO ≥ 0.90 × `dat` | 111: 94.6% vs 93.3 | 173: 93.6% vs 93.4 | +1.1 (2.2; 3.4) | −2.5 to +4.6 |
| NO ≥ 0.90 × `wo36` | 115: 96.5% vs 93.2 | 150: 94.7% vs 93.5 | +2.2 (2.6; 2.5) | −2.1 to +6.4 |
| NO ≥ 0.85 × `das` | 252: 91.3% vs 90.7 | 315: 91.8% vs 91.2 | 0.0 (2.2; 2.5) | −3.6 to +3.7 |
| YES ≥ 0.90 × `das` | 24: 87.5% vs 91.3 | 19: 84.2% vs 91.2 | +3.2 (12.2; 11.3) | −16.8 to +23.2 |
| YES ≥ 0.85 × `das` | 68: 89.7% vs 89.0 | 71: 91.6% vs 88.4 | −2.4 (6.7; 5.7) | −13.4 to +8.5 |
| YES ≥ 0.85 × `wo36` | 77: 94.8% vs 89.0 | 62: 88.7% vs 88.9 | +6.0 (3.4; 4.5) | +0.4 to +11.6 |
| YES ≥ 0.85 × `wosh` | 26: 92.3% vs 88.7 | 104: 92.3% vs 89.0 | +0.2 (5.1; 5.1) | −8.1 to +8.5 |

Reading:
- **NO ceilings:** a leaky-defence veto would need flagged ceilings to under-hit the mid. They sit on it
  (93.3% vs 93.3). An unpriced effect larger than about 5 points is excluded; 1–2 points is not.
- **YES floors × opponent:** nothing. Pass 1's "stingy defence" cell (81.3% vs 91.5% on 32 legs) is now
  84.2% vs 91.2% on 19 legs, with the leaky tercile also under its mid. The 90c+ floor sample is too thin to say more.
- **YES floors × `wo36`:** +6.0 again, on largely the same legs as pass 1 (+5.0 ± 3.0). §5.3 takes it apart.

### 5.2 Test P: production ladder [V]

Calibration of the raw production ladder on the 3,746 test legs:

| Production probability | n | Rated | YES rate | As a leg |
|---|---|---|---|---|
| 0.02–0.05 | 539 | 3.3% | 2.4% | NO ceiling: rated 96.7%, hit 97.6% |
| 0.05–0.10 | 539 | 7.2% | 6.3% | NO ceiling: rated 92.8%, hit 93.7% |
| 0.10–0.15 | 398 | 12.5% | 9.8% | NO ceiling: rated 87.5%, hit 90.2% |
| 0.85–0.90 | 99 | 87.4% | 85.9% | YES floor |
| 0.90–0.95 | 46 | 92.0% | 95.7% | YES floor |
| 0.95–0.98 | 13 | 96.1% | 100% | YES floor |

All 59 floors at 0.90+ are rung 1 (56) or rung 2 (3). The production tails are close to honest in December; the
ceiling side is slightly conservative.

ΔBrier × 10⁵ (baseline Brier: all 0.1356, YES ≥ 0.90 0.0340, NO ≥ 0.90 0.0411, mid 0.2376):

| Arm | All (3,746) | YES ≥ 0.90 (59) | YES ≥ 0.85 (158) | NO ≥ 0.90 (1,078) | NO ≥ 0.85 (1,476) | Mid (804) |
|---|---|---|---|---|---|---|
| `wosh` | −29 ± 24 | −13 ± 37 | +15 ± 17 | +2 ± 3 | +16 ± 6 | −114 ± 62 |
| `wo36` | −3 ± 24 | −36 ± 53 | −3 ± 35 | −8 ± 6 | −17 ± 7 | +38 ± 55 |
| `t36` (control) | −52 ± 69 | −69 ± 52 | −9 ± 65 | −6 ± 9 | −4 ± 14 | −112 ± 227 |
| `das` | −34 ± 21 | +52 ± 39 | +76 ± 73 | −6 ± 7 | −2 ± 9 | −146 ± 43 |
| `dat` (control) | −33 ± 25 | +58 ± 45 | +51 ± 70 | −2 ± 7 | 0 ± 8 | −136 ± 50 |
| `dao` | −25 ± 8 | +31 ± 21 | +44 ± 39 | −4 ± 4 | −4 ± 5 | −82 ± 14 |
| `dash` | −19 ± 13 | +23 ± 20 | +66 ± 51 | −8 ± 6 | −4 ± 8 | −86 ± 37 |
| `xwo` | −34 ± 20 | +43 ± 30 | +43 ± 58 | −7 ± 6 | −3 ± 9 | −133 ± 40 |
| `joint` | −38 ± 53 | −42 ± 53 | +72 ± 53 | −6 ± 14 | +5 ± 15 | −163 ± 175 |
| `nl` | +32 ± 61 | −132 ± 103 | −124 ± 102 | +10 ± 25 | +40 ± 47 | +30 ± 263 |

Seven cells show z ≤ −2 on these 6-cluster errors. Five of the seven are opponent arms in the **mid** band; none is
in a 90%+ cell. One cell is at z ≥ +2.

**90%+ legs, tercile contrasts (production probability as the baseline):**

| Cell | High tercile | Low tercile | Contrast (date SE; game SE) | Permutation p |
|---|---|---|---|---|
| NO ≥ 0.90 × `das` | 394: 93.9% vs 94.8 | 451: 96.5% vs 94.9 | −2.5 (2.1; 1.7) | 0.29 |
| NO ≥ 0.90 × `dat` | 356: 94.4% vs 94.7 | 402: 96.3% vs 94.9 | −1.7 (1.8; 1.8) | 0.39 |
| NO ≥ 0.85 × `das` | 541: 92.8% vs 92.8 | 619: 95.0% vs 92.9 | −2.1 (2.1; 1.6) | 0.36 |
| NO ≥ 0.90 × `wo36` | 348: 94.5% vs 94.7 | 350: 96.3% vs 94.8 | −1.6 (—; 1.6) | n/a (player feature) |
| YES ≥ 0.90 × `das` | 26: 92.3% vs 93.2 | 23: 100% vs 92.8 | −8.1 (5.2; 5.2) | 0.13 |
| YES ≥ 0.85 × `das` | 63: 82.5% vs 89.9 | 63: 92.1% vs 89.2 | −10.2 (8.9; 6.2) | 0.34 |
| YES ≥ 0.85 × `wo36` | 70: 90.0% vs 90.1 | 44: 86.4% vs 88.4 | +1.9 (—; 7.2) | n/a |

- **Ceilings:** the sign matches the mechanism (ceilings bust more against leaky defences) and the size, about 2
  points, matches the box effect pass 1 measured. It is not significant here, and the twin is no better than the
  plain count.
- **Floors:** floors against leaky defences did *worse* (82.5% vs 92.1% at 0.85+). That is the opposite of the catalog
  claim, the opposite of pass 1's sign, and absent against the Kalshi mid (−2.4 ± 6.7). By half: −0.5 ± 17.8 then
  −17.0 ± 6.2. I read it as noise and take no action.

**The mid band, where the one real effect sits.** Hit minus production probability, high minus low opponent tercile:

| Production probability band | n | `dat` plain allowance | `das` twin | `dao` strict twin |
|---|---|---|---|---|
| 0.15–0.35 | 878 | **+8.5** (null SD 3.1, p = 0.003) | +6.2 (p = 0.049) | +4.2 (p = 0.22) |
| 0.35–0.65 | 804 | **+9.5** (null SD 4.3, p = 0.029) | +6.2 (p = 0.14) | +8.9 (p = 0.051) |
| 0.65–0.85 | 430 | −1.5 (p = 0.73) | −0.9 (p = 0.84) | +3.3 (p = 0.51) |

In the 0.35–0.65 band: 54.4% hit vs 48.8% rated against high-allowance defences (272 legs), 45.6% vs 49.5% against
low (298). Both folds agree: +9.6 (Dec 13–17) and +8.3 (Dec 18–25); in the 0.15–0.35 band +8.9 and +7.9.

What this is and is not:
- It replicates pass 1's box result (+6.9 ± 1.1 at mid rungs in 2025-26 for the opponent set-jumper allowance, with
  the plain count close behind) with the production forecast as the baseline. The production threes ladder under-reacts to opponent three-point volume allowed.
  Whether `v3_glm` has an opponent 3PA term at all was not checked in the model code [U].
- **It is plain volume.** `dat` beats `das` in both bands. The wide-open part adds nothing.
- **It is not a 90%+ result.** Nothing shows in the tails, which is where tickets live.
- **The Kalshi mid already has it:** every opponent arm worsens the mid on all legs (§5.1), and CLA-141 §6.6 found
  no gradient in the mid.
- Sample: 46 games, 6 dates, nine band × feature looks. The p = 0.003 cell survives a nine-way Bonferroni
  correction (0.027); the others do not.

### 5.3 The "volume" lead: placed against passed legs [V]

CLA-231 found protected YES threes floors on high wide-open-volume shooters hitting 43 of 46. All dates Dec 3–25,
quotes ≤ 4c wide, flag `wo36 > 4.37` as fixed in CLA-141:

| YES legs, mid ≥ 0.80 | Flagged (`wo36 > 4.37`) | Not flagged | Gap in (hit − mid) |
|---|---|---|---|
| Placed on a ticket (151 legs, 9 dates) | 70: 98.6% vs mid 87.1% (+11.5 ± 1.7) | 81: 87.7% vs 87.5% (+0.1 ± 3.6) | **+11.4** |
| Passed (264 legs, 15 dates) | 147: 86.4% vs 85.7% (+0.7 ± 2.5) | 117: 88.0% vs 85.1% (+2.9 ± 4.3) | **−2.2** |

Same split with plain volume (`t36 > 6.5`): placed 116: 95.7% vs 87.9% against 35: 82.9% vs 85.4% (gap +10.3);
passed 190: 88.4% vs 86.3% against 74: 83.8% vs 83.2% (gap +1.5). Rung-1 share is 93% of placed and 92% of passed,
so rung mix does not explain it.

At mid ≥ 0.85: placed flagged 50 of 50, placed unflagged 56 of 63; passed 90.8% (76) and 91.7% (60).
NO ceilings at 0.90+: placed flagged 35 of 35, placed unflagged 51 of 54; passed 95.4% (175) vs 93.4% (286).

Reading:
- Among legs the placer did not pick, the flag does nothing (−2.2 points). So it is not a standalone leg signal, and
  that is why it failed as a walk-forward arm against the mid.
- Among placed legs the gap is large and plain volume reproduces it. The usable statement is narrower: *of the
  threes floors the production gate already selects, the ones on high-volume shooters have been the reliable ones.*
- This is in-sample. The placed legs overlap CLA-231's discovery sample, the cut was examined among a dozen splits
  there, and there are 9 placement dates. The 62 protected legs in this universe fall on 2 dates. It stays a forward
  test (F907-2) and gets no weight today.

### 5.4 How loose is a z ≥ 2.5 bar for opponent features? [V]

Null distribution of the date-clustered z for the `das` tercile contrast, from 200 within-date shuffles:

| Panel, feature | Null SD of z (four cells) | 95th percentile of the largest \|z\| over the four 85%+/90%+ cells | Observed largest \|z\| | Family p |
|---|---|---|---|---|
| Kalshi, `das` | 1.07 – 1.22 | 3.27 | 0.40 | 0.99 |
| Production, `das` | 1.08 – 1.32 | 3.37 | 1.55 | 0.50 |
| Production, `dat` | 1.09 – 1.41 | 3.90 | 1.54 | 0.47 |

A correctly sized z has null SD 1.0 and, for four cells, a 95th percentile of at most about 2.5. Here the errors are understated
by 7–41% and the family threshold is 3.3 to 3.9. Reasons: an opponent feature takes one value per team-game, so the
effective sample is team-games, not legs, and 6 to 9 date clusters are too few for the sandwich estimator.

Consequence for every opponent-level micro-stat brief (zone allowance, foul matchup, pace, block rate): a cell
reported at z 2.5–3.0 on a one-month panel is inside the null. CLA-141's P2 criterion ("z ≥ 2.5") is replaced in §7.

### 5.5 Tail totals and spreads [V]

83 games (Dec 2–25) with both teams eligible, a pregame Pinnacle total and spread from the forecast files, and a
final score. Total miss has mean +1.5 and SD 19.4; margin miss SD 14.6.

| Pair | r | Permutation p |
|---|---|---|
| `gwo` vs total − line | −0.019 | 0.85 |
| `gwo` vs \|total − line\| | +0.009 | 0.93 |
| `g3` (plain volume) vs total − line | −0.008 | 0.94 |
| `g3` vs \|total − line\| | −0.021 | 0.85 |
| `gwo` vs \|margin − spread\| | +0.141 | 0.23 |
| `gwo` vs the line itself | +0.049 | 0.65 |

By half: r(`gwo`, \|miss\|) −0.04 then +0.05. With as-of tercile cuts only 52 games qualify (16 / 19 / 17): NO Over
line + 20 holds in 87.5%, 94.7%, 82.4%; NO Over line + 25 in 93.8%, 100%, 94.1%. Those cells are one or two games
apart and carry no information.

Pass 1 saw r = −0.11 on 266 games and called it unstable. Against a different line source on the December games it is
zero. **No booster rule; reject stands.** The line here is the Pinnacle number at forecast build, about 45 minutes
before tip, not the true close.

### 5.6 Dabble 16-leg slips

Not re-tested. The graded Dabble leg table pass 1 used is no longer on disk and I found no new graded threes legs
dated before December 27 in the time available [U]. Pass 1's result stands: 120 threes "Less" legs, nothing beyond
1.2 standard errors.

What §5.2 changes for Dabble: Dabble threes legs sit at 50–65%, the band where the production ladder under-reacts to
opponent three-point volume. If a Dabble threes leg's probability comes from the production pmf with no market
anchor, the unmodelled term is worth about ±4 points around the rated value. That is a reason to keep threes legs as
the last resort on a 16-leg slip (CLA-326 §4.8: 60.8% hit), and it sets the feature for the forward test: plain
`dat`, with `das` as the control, not the other way round.

---

## 6. Verdict

| Pipeline in the brief | Pass 4 evidence | Verdict |
|---|---|---|
| 90%+ legs, any side | 0 of 60 Kalshi cells improve; joint and step arms are the worst | **Reject** |
| Protected star floors (`*PROT` YES) | Opponent twin: −2.4 ± 6.7 vs mid, wrong-signed vs production; player twin null among passed legs | **Reject.** Volume among placed floors → forward test F907-2 |
| NO ceilings / blow-up veto | Flagged ceilings sit on the mid (93.3% vs 93.3%); −2.5 vs production, p = 0.29 | **Reject** as veto or tilt. The standing "no player NO ceiling traps" order and the gate's threes NO veto (`preplacement_gate.py:170`, `NBA3PT_NO_VETO_PRICE = 0.80`, line as of this session) already cover it |
| Right-tail breakouts | Same ceilings read from the other side | **Reject** |
| Tail-total / alt-spread boosters | r ≈ 0, p 0.85–0.93 | **Reject** |
| Dabble 16-leg accuracy | Not re-tested | **Shadow only**; primary feature switches to plain `dat` |
| Combo multiplier efficiency | No leg probability changes, so no multiplier changes | No action |
| Pre-bet / post-mortem audit | Production under-reacts to opponent 3PA allowed at 15–65% | Add one shadow audit field (§8); do not tag 90%+ misses with it |
| Production threes model, 15–65% rungs | +8.5 (p = 0.003), +9.5 (p = 0.029), plain volume | **Lead F907-1**, shadow, needs Blaine's sign-off before any model change |
| True tracking field (6+ ft) | Not on disk | **Untested** |

Multiple-testing count for this pass: 120 Brier cells, about 90 tercile contrasts, 9 mid-band permutation cells,
24 placed/passed cells and 6 total correlations: roughly 250 looks, 0 promotions. Add them to the ledger under NBA-04.

Measured progress toward the targets: this topic contributes nothing to main-line or alt-line accuracy. The useful
outputs are a sharper promotion test for opponent features and one production-calibration lead outside the 90%+ band.

---

## 7. Promotion criteria (pre-registered)

Applies to forward data only, once Blaine opens a block dated December 27 or later. One primary cell each.

**F907-1 — opponent 3PA allowed in the production threes ladder (model calibration, not a ticket rule).**
- Feature: `dat`, as-of, tercile by training z (±0.43). Legs: production rung probabilities in 0.15–0.65.
- Statistic: (hit − production p), high minus low tercile; p-value from the within-date team-game shuffle
  (2,000 draws).
- Pass: contrast ≥ +5 points with permutation p ≤ 0.01 on ≥ 150 new games over ≥ 25 new dates, same sign in both
  halves; and a logit shift fitted on earlier dates only lowers Brier against the raw production ladder on those
  legs (paired, permutation p ≤ 0.01); and it does not worsen Brier against the Kalshi mid on overlapping legs.
- Fail and close: contrast under +3 points at 150 games.
- If passed: propose the term to Blaine as a model change. It still needs the standing forward t ≥ 3.0 and his yes.
  A full refit belongs off the box (Runpod first, per the routing note); nothing was submitted in this session.

**F907-2 — volume ranking among placed protected threes floors.**
- Flag: `t36 > 6.5` (primary). Control: `wo36 > 4.37`; the twin must beat plain volume in a paired comparison to be
  credited at all.
- Legs: placed `KXNBA3PTPROT` YES legs, quote ≤ 4c wide at placement.
- Pass: flagged minus unflagged (hit − mid) ≥ +6 points, t ≥ 3.0 clustered by date, on ≥ 250 placed legs over ≥ 20
  new dates.
- Fail and close: gap under +3 points at 250 legs.
- If passed: a ranking preference between players when choosing protected floors. It never removes `*PROT`, never
  moves to a tighter rung, and a capped rung still means a different player.

**Replaces CLA-141 P2** (stingy-defence floor veto): the z ≥ 2.5 clause becomes "within-date permutation p ≤ 0.01".
On current evidence I would close P2: the cell did not hold (§5.1).

**CLA-141 P1 (Dabble):** primary feature becomes `dat`; `das` is the control; z clause replaced the same way.

**The twin itself:** no further walk-forward passes. Reopen only if dated NBA Stats closest-defender snapshots are
collected under the rules in CLA-141 §11, and then with the permutation test above.

---

## 8. Shadow output schema

File: `research/claude_architect/reports/CLA-907_scripts/shadow/nba04_wf_<slate_date>.jsonl`, one row per
(slate date, player, rung). Never read by a gate, builder or placer.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla907.nba04_wf.v1` |
| `slate_date`, `generated_at_utc` | date, timestamp | `generated_at_utc` must precede the game's tip |
| `gid`, `athlete_id`, `player`, `team`, `opp` | string | ESPN ids and abbreviations |
| `rung` | int | made-threes threshold k |
| `p_prod` | number | production `P(threes ≥ k)` from the last pre-tip pmf |
| `forecast_built_at`, `lead_min` | timestamp, number | provenance of `p_prod` |
| `mid_yes`, `width` | number | Kalshi YES mid and quote width when a market exists, else null |
| `wo36`, `wosh`, `t36` | number | §3 player features |
| `opp_3pa_allowed` (`dat`), `opp_wo_allowed` (`das`), `opp_prior_games` | number | §3 opponent features |
| `z_dat`, `z_das` | number | z-scores on rows before `slate_date` |
| `band` | string | `floor90`, `floor85`, `ceil90`, `ceil85`, `mid_15_65`, `other` (by `p_prod`) |
| `flag_f907_1` | string | `high`, `low` or `none`: `dat` tercile, only when `band = mid_15_65` |
| `flag_f907_2` | bool | `t36 > 6.5`, only for placed protected YES rows |
| `audit_note` | string | `PROD_UNDERREACTS_OPP_3PA` when `flag_f907_1` is set and `mid_yes` is null; else empty |
| `prot_required` | bool | true on every YES row |
| `p_shift` | number | always 0 |
| `stake_delta_usd` | number | always 0 |
| `action` | string | always `SHADOW_ONLY` |

Grading join after settlement: `result`, `box_3pm`, `placed`, `ticket_id`. Rows with `width > 0.04` are stored and
excluded from scoring.

Pre-bet audit use: when a threes leg is priced from the production pmf alone in the 15–65% band, show the note. For
any leg with a tight Kalshi quote, the mid stays the leg probability and the note is suppressed.

---

## 9. Prototype and how it ran

All under `research/claude_architect/reports/CLA-907_scripts/`.

| File | State |
|---|---|
| `cla907_wf_lite.py` | **Executed.** Builds the as-of features, both panels, all arms, permutation nulls, totals. Single thread; runs in under a minute |
| `cla907_results_lite.json` | Its output; every table in §5.1, §5.2, §5.4, §5.5 comes from here |
| `cla907_followups.py`, `cla907_followups.json` | **Executed.** Mid-band permutation p-values (§5.2) and the placed/passed split (§5.3) |
| `wf_kalshi_mid.jsonl` (1,961 rows), `wf_prod_ladder.jsonl` (3,746 rows) | Out-of-sample rows with baseline, every arm and z-scores |
| `cla907_wf.py` | **Did not finish.** First version with a gradient-boosting arm |
| `run_lite.log` | Stage markers of the executed run |

Plain account of the stalled run: the first version fitted a multi-threaded gradient-boosting arm. The box was at a
load average near 80 and the run had not finished after seven minutes. A stop command was refused in this session, so
I could not stop it myself; the harness stopped it at its ten-minute background cap, before it wrote any output.
`cla907_results.json` and `cla907_results_lite.json` are therefore the same single-thread results. The boosting arm
is **not tested**; the step/interaction arm stands in for a non-linear model. No heavy compute was sent to Runpod or
Agent37.

Core of the walk-forward and the permutation test:

```python
for each test block (dates after the burn-in):
    tr = rows dated before the block; te = rows in the block
    z  = (feature - tr.mean) / tr.sd
    p0 = sigmoid(a + b * logit(price))                      # a, b from tr only
    q  = sigmoid(a' + b' * logit(price) + d * z)             # per feature; joint = ridge on all eight
score: Brier(q) - Brier(p0), clustered by date; tercile contrast of (hit - price) at z > 0.43 vs z < -0.43

permutation (opponent features): within each date, shuffle the feature across team-games, map back to legs,
    recompute the contrast; p = share of shuffles at least as extreme as observed
```

---

## 10. Limits and unverified items

- **The defined metric was not tested.** Closest-defender data is not on disk; the twin's fidelity is unknown.
- **One month of real prices.** Kalshi panel: 15 dates, 9 tested. Production panel: 16 dates, 6 tested, two folds.
  At 90%+ ceilings an unpriced effect of 1–2 points cannot be excluded; above 5 points it can.
- **Date-clustered errors are understated** on both panels (§5.4). Tables print them for continuity with pass 1.
- **The two panels overlap** in games (December), so they are not independent confirmations of each other.
- **The Kalshi panel is the plain series.** Protected legs enter only through the `pprot` flag (63 rows, 2 dates).
- **Summary coverage** is 330 of the season's games in the feature table, so as-of sums skip games, as in pass 1.
- **The production forecast lead is 45 minutes at the median**; some forecasts were built hours earlier.
- Not checked in code: whether `v3_glm` carries an opponent three-point term [U]. Not rebuilt: the 2025-26 test.
  Not re-tested: Dabble legs. Not tested: gradient boosting.
- The `t36 > 6.5` cut was fixed before results but is new; it has had one look.
