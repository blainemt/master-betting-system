# CLA-498 — Cross-sport transfer: QB off-target / inaccurate throw %

**Worker:** Claude Architect, Worker 8 · **Written:** 2026-12-27, 23:44 PT to about 00:20 PT · **Catalog item:** NFL-01 (`research/discovery/niche_micro_stats_catalog.md:39`) · **Status:** research and shadow only. No bets, no RFQs, no production edits, no daemon changes, no commits.

**Scope:** the six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). The standing rules hold throughout: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips of exactly 16 legs, no NCAAB legs on live tickets, and if the safer ceiling rung is capped, switch to another player rather than move to a tighter rung.

Tags: **[M]** measured here by a jq program saved in `CLA-498_scripts/README.md`; **[P]** taken from a prior report; **[J]** my judgement; **[L]** general sports-analytics knowledge, not verified on our data (this runner has no web access).

---

## 1. Bottom line

1. **The idea transfers as a mechanism, but not as an edge [M].** Each core sport has a direct analog of an off-target rate: a delivery act that fails before the opportunity exists. NHL has shots that miss the net, NBA has bad-pass turnovers, NCAAF has incompletions, MLB has balls (command misses), and NCAAB has turnovers. In the four sports I could measure, the error rate is **much less reliable than the volume it modifies**. At a realistic in-season sample of 60–75 events per half, the split-half correlations are:

   | Sport | Error-rate measure | Events per half | Split-half r (error rate) | Split-half r (volume) |
   |---|---|---:|---:|---:|
   | NFL | QB completion % / CPOE (first 4 starts) | 65 att | **0.21 / 0.22** | — |
   | NFL | same, full season | 250 att | 0.30 / 0.34 | — |
   | NHL | missed ÷ unblocked attempts (skaters) | 61 Fenwick | **0.16** | SOG per game **0.71** |
   | NBA | bad passes ÷ (bad passes + assists) | 70 | **0.21** | assists per 36 **0.82** |
   | NBA | team bad passes per game | ~11 games | 0.47 | team assists per game 0.55 |
   | NCAAF | primary-passer completion % (team) | 74 att | **0.43** | attempts 0.48 |

   Most of what an off-target rate shows over a few games is noise. NCAAF is the exception, because the spread of college QB talent is wide (SD 7.4 points of completion %).

2. **Where an accuracy feature looked live, it was standing in for volume or a ratio artifact [M].**
   - *NHL:* skaters in the top third of as-of off-target share beat the production v3 SOG mean by **+0.084 SOG per game** (z 4.8), and their 90%+ NO SOG ceilings hit **1.35 points under the claim** (z −3.5, negative in all four folds). The direction is the reverse of the naive story: inaccurate shooters get *more* SOG than modeled. Inside terciles of attempt ratio (as-of attempts per game ÷ production mean), the off-target increment shrinks to −1.2 ± 0.6 points (z about −2.0), and the attempt ratio alone gives −1.85 points (z −4.5). This is CLA-149's attempt-volume finding again [P]. A walk-forward shift improves Brier by only 0.00007.
   - *NBA:* players with a high bad-pass share out-ran an as-of assist mean by +0.20 assists (z 3.4; z 3.6 out of sample), but their 90% assist floors were not worse (−1.2 points against −0.6 for the low tercile). A high share mostly means recent assists ran low, and the mean then regresses back.
   - *NBA team level:* YES legs on teams in the top third of bad passes per game hit **3.1 points under the ask** (653 legs, game-clustered z −2.2). The gap is negative in all four markets and in every total and spread cell, but it is concentrated before Dec 14 (−4.1 against −1.3 after). **It fails the walk-forward test:** a shift learned before Dec 14 makes Brier worse on Dec 14–25 (0.10766 → 0.10778).

3. **NFL stays the fourth null in a row [P].** CLA-127, CLA-217, CLA-312 and CLA-406 found no pre-game accuracy effect on any NFL leg class after the implied team total. Low passing volume drives the floor misses. The protected-floor failures are the `*PROT` under-96c price band (9 of 16 hit) [P].

4. **MLB and NCAAB are design-only [M/P].** MLB is out of season. There is one day of Statcast on disk, and the command-family brief CLA-444 (CSW %) found every veto removes winners (101 looks, max |z| 2.64) [P]. ESPN NCAAB play-by-play types every turnover as "Lost Ball Turnover" (checked on one game file), so no bad-pass split exists. NCAAB legs are also excluded from live tickets.

5. **Recommendation: promote nothing [J].**
   - Retire the accuracy family as a leg selector in NFL, NHL, NBA and NCAAB.
   - Keep two log-only shadow fields that cost nothing: the NHL attempt-ratio × off-target cell, which serves as a NO-ceiling caution for Dabble SOG legs (no Kalshi NHL SOG market appears in our ledgers [P]), and the NBA team bad-pass flag. Both need a forward t ≥ 3 on untouched data.
   - The only sport where accuracy is reliable enough to justify a real feature build is **NCAAF**. The test plan in §5.4 runs on the 2027 regular season, not on the bowls.

6. **Multiple testing.** About 185 cells were examined here. Record the families in the ledger as `CLA-498/NHL-offtarget` (about 85 looks), `CLA-498/NBA-badpass` (about 95) and `CLA-498/reliability` (6). No accuracy cell survives a Bonferroni |z| of about 3.6 after a volume control.

---

## 2. What "off-target %" is and why it might transfer

The NFL item defines inaccuracy as `100 − PFF accuracy_percent` or PFR `bad_throw_pct`: throws a receiver could not reasonably catch, as a share of aimed passes [P, catalog line 39]. The mechanism has three channels, and each one has an analog in the other sports.

| Channel | NFL form | What a leg feels |
|---|---|---|
| **Own output** | Off-target throws are incompletions, so fewer passing yards | QB passing-yard floors (`*PROT` YES), completions |
| **Receiver** | Fewer catchable targets per route | WR/TE receiving floors, receptions |
| **Game script / tails** | Stalled drives, so fewer points, and turnovers flip possession | Team-total and game-total tails, spreads |

A cross-sport analog has to satisfy three conditions [J]:
- it is an *execution error rate on an attempt the player chose to make* (separate from volume);
- it is observable before the game;
- it is *more stable than noise* at in-season sample sizes.

The third condition is where the idea fails. §4 shows that error rates on attempts carry split-half r of 0.16–0.22 at realistic samples, while the attempt volume carries 0.7–0.8.

---

## 3. Data, leakage controls and holdout

| Sport | Source (all jq-readable; no SQLite, no parquet) | Rows | Window | Baseline for "edge" |
|---|---|---:|---|---|
| NFL | CLA-127 `qb.jsonl` (nflverse weekly passing lines) [P] | 4,392 passer-games | 2020–2026 wk 16 | Prior briefs: CLA-127/217/312/406 |
| NHL | CLA-149 `wf.jsonl` (as-of shot counts from play-by-play), `tb.jsonl` (production v3 SOG pmf) [P] | 11,373 skater-games with production pmf; 21,600 for reliability | Nov 1–Dec 22, 2026 | **Production v3 SOG pmf** (four CLA-149 folds) |
| NBA | `data/raw/nba_v2/summary/*.json` play-by-play (344 games); CLA-067 `pg.jsonl`/`feat.jsonl` [P]; CLA-053 `nba_panel_box.jsonl` Kalshi legs [P]; CLA-078 `nba_2027_ou.jsonl` closing totals [P] | 5,036 player-game turnover rows; 2,927 as-of rows; 8,780 unique Kalshi legs | Oct 20–Dec 25, 2026 | CLA-067 as-of mean (internal); **Kalshi ask** (real legs) |
| NCAAF | `data/raw/cfb/summary/*[0-9].json` (311 ESPN summaries, 628 team-games) | 628 | Oct 27–Dec 26 used | Reliability only |
| MLB | No usable 2026 pitch-level history (one day of Statcast) [P] | — | — | Design only |
| NCAAB | `data/cbb/summaries` play-by-play has no turnover subtype [M] | — | — | Design only |

**Leakage.**
- Every feature uses only games dated before the row's date: CLA-149 `c` arrays and CLA-067 `feat.jsonl` are strictly prior by construction [P], and P5 accumulates bad passes before adding the current game.
- Two mild exceptions are disclosed. The NBA shrinkage prior (league bad-pass share 0.2096) is a season constant, and it moves `bpr` by under 0.01 for any player with 50 or more prior opportunities. The NHL and NBA tercile cuts come from the first fold or the first third of dates only.

**Holdout.**
- Games on 2026-12-27 and later are sealed.
- The NCAAF extract happens to contain Dec 27 rows. My coverage pass counted them in aggregate only (row count, date range, and a pooled completion rate of all rows, 61.9%). Every analysis pass dropped them first. No per-team, per-player or per-game Dec 27 result was viewed, and the pooled rate is not used anywhere.

**Clustering.** Standard errors are date-clustered (NHL, NBA internal) or game-clustered (NBA real legs, which share 17 dates). Both are reported where they differ.

---

## 4. Cross-sport reliability: the transferable lesson [M]

Split-half reliability takes each player's (or team's) games, splits them alternately into two halves, and correlates the rate between halves. It is the ceiling on how much a pre-game rate can predict.

| Sport / measure | Units | Mean events per half | r |
|---|---|---:|---:|
| NFL QB completion %, first 4 starts (1+3 vs 2+4) | 303 QB-seasons | 65 att | 0.213 |
| NFL QB CPOE (attempt-weighted), first 4 starts | 303 | 65 | 0.217 |
| NFL QB completion %, full season (10+ starts) | 191 | 250 | 0.298 |
| NFL QB CPOE, full season | 191 | 250 | 0.340 |
| NHL skater off-target share = missed ÷ (SOG + missed) | 217 skaters | 61 | **0.162** |
| NHL skater SOG per game | 217 | — | 0.705 |
| NHL prior-season vs current-season off-target share | 183 (150+ prior Fenwick) | — | 0.358 |
| NBA bad-pass share = bad passes ÷ (bad passes + assists) | 76 players | 70 | **0.210** |
| NBA bad passes per 36 | 76 | — | 0.487 |
| NBA assists per 36 | 76 | — | 0.823 |
| NBA team bad passes per game | 30 teams | ~11 games | 0.471 |
| NBA team assists per game | 30 | ~11 games | 0.545 |
| NCAAF team primary-passer completion % | 75 teams | 74 att | **0.428** |
| NCAAF team primary-passer attempts | 75 | — | 0.479 |

**Reading [J].**
- **Shares are noisier than per-minute counts.** NBA bad passes per 36 (0.49) are far more stable than bad passes as a share of passing outcomes (0.21), because the share divides two noisy counts.
- **The NFL r of about 0.2 at four starts matches CLA-127's next-game r of 0.15 [P].** Accuracy becomes moderately stable only after a full season, and by then the market has it.
- **Prior-season accuracy is the stable component** (NHL 0.36). A shrinkage prior should rest on the prior season, not on the current-season window. CLA-149's walk-forward already chose the heaviest conversion shrinkage [P].
- **NCAAF is different:** r 0.43 at 74 attempts. FBS QB talent varies far more than NFL talent, so early-season accuracy carries information that NFL accuracy does not. (Completion % includes drops and throwaways, so it is only a proxy for off-target %.)

The Spearman-Brown arithmetic sets the bar. At r 0.16–0.21 per half, a full-season NHL or NBA error rate carries reliability of about 0.28–0.35. A feature that is two-thirds noise can still help a model, but only if the model does not already hold the volume it modifies. In the NHL and NBA results below, the market or the production model does hold the volume.

---

## 5. Sport-by-sport transfer

### 5.1 NFL — the source item (four nulls) [P]

| Item | Finding |
|---|---|
| Analog | Itself: PFF `accuracy_percent`, PFR `bad_throw_pct`, CPOE-based twins |
| Data | PFR bad-throw and FTN charting are not readable in this runner; PFF is one Dec 26 snapshot that inflates predictive r about fourfold (leak) [P] |
| Measured | CLA-127: 68 QB-rung and 70 receiver-rung tests null. CLA-312: 24 accuracy cells at 80/85/90% floors, none at \|z\| 1.96; the driver is volume (starter under 150 yards drops 85%+ receiver floors to 77.3%). CLA-406: realised off-target games kill YES legs (QB floors 0 for 7), but a pre-game forecast does not improve placed legs; a veto would drop 158 winning ticket-legs to save 37 misses and flip 0 tickets |
| Expected effect on leg hit probability | ≈ 0 after implied team total [P] |
| Keep | `*PROT` ≥ 96c on QB passing YES floors (9/16 under 96c) [P]; at most two QB-linked YES legs per passer per ticket (exposure lint) [P] |

No new NFL test was needed. The one new NFL number here is the reliability row in §4, which explains the four nulls: four starts of accuracy are about 80% noise.

### 5.2 NHL — off-target shots (missed the net)

**Analog.** A skater's unblocked attempts (Fenwick) split into on-goal and missed. *Off-target share* = missed ÷ (SOG + missed) is the closest analog to the QB measure: the player chose to shoot and missed the frame. Blocked shots are a defensive outcome (the analog of a pass defended), so they are excluded.

**Data.** CLA-149's as-of counts, rebuilt from 600 games of 2026-27 play-by-play, joined to the production v3 SOG pmf for 43 slates [P]. There is no Kalshi NHL SOG market in our ledgers [P], so all NHL SOG results are model-relative or Dabble-relative.

**Feature.**
```
m0  = (M_prev + 100 * pos_prior) / (S_prev + M_prev + 100)       pos_prior = 0.345 F, 0.356 D
ot  = (M_asof + 100 * m0) / (S_asof + M_asof + 100)
ar  = ((S_asof + M_asof + B_asof) / games_asof) / production_mean     (attempt ratio)
```
Tercile cuts from fold 1: `ot` 0.3348 / 0.3602; `ar` 1.913 / 2.273.

**Result 1: tercile calibration against production [M]**

| `ot` tercile | Rows | Realised off-target share | SOG residual (s − production mean) | 90% NO ceilings: hit / gap vs claim | Folds 2–4 gap | 90% YES floors: n / hit / gap |
|---|---:|---:|---:|---:|---:|---:|
| low | 3,828 | 0.322 | −0.016 ± 0.021 | 94.2% / **+0.49 ± 0.35** | +0.64 ± 0.35 | 509 / 94.1% / +0.94 ± 0.82 |
| mid | 3,755 | 0.347 | +0.009 ± 0.021 | 93.9% / −0.00 ± 0.36 | −0.32 ± 0.45 | 217 / 91.2% / −1.16 ± 1.84 |
| high | 3,790 | 0.357 | **+0.084 ± 0.018** | 92.6% / **−1.35 ± 0.39** | −1.45 ± 0.46 | 234 / 92.3% / +0.02 ± 1.65 |

- The as-of share does predict the realised share, but weakly: 32.2% → 35.7% across terciles whose cuts span 33.5% to 36.0%.
- The hi-tercile ceiling gap is negative in all four folds: −1.01, −1.68, −1.39 and −1.17 points.
- The share correlates −0.27 with the production mean, so high off-target players are mostly lower-volume skaters.

**Result 2: the volume control [M]**

| Attempt-ratio tercile | 90% NO ceiling gap (all) | `ot` low | `ot` mid | `ot` high | high − low |
|---|---:|---:|---:|---:|---:|
| low (ar < 1.913) | +1.28 ± 0.37 | +1.56 ± 0.47 | +1.34 ± 0.53 | +0.65 ± 0.78 | −0.91 ± 0.91 |
| mid | −0.38 ± 0.41 | −0.41 ± 0.77 | −0.05 ± 0.73 | −0.68 ± 0.71 | −0.27 ± 1.05 |
| high (ar ≥ 2.273) | **−1.85 ± 0.41** | −0.34 ± 0.79 | −1.52 ± 0.66 | **−2.78 ± 0.69** | −2.44 ± 1.05 |

- The inverse-variance pooled within-cell increment of `ot` is **−1.18 ± 0.58 points (z −2.05)** (my calculation from cell SEs, ignoring covariance).
- The attempt ratio alone moves the ceiling gap by 3.1 points between its terciles.
- By production-mean tercile, the effect is confined to low and mid volume (−2.10 and −1.80 points in the high-`ot` cell), with high-volume shooters at +0.64.
- By position: forwards −1.55 ± 0.52, defence −1.07 ± 0.62.

**Result 3: walk-forward Brier [M].** I learned the hi-tercile shift on fold 1 (−1.05 points against +0.50 for the rest, a relative −1.55 points) and applied it to folds 2–4: 8,564 ceiling legs, 2,853 of them hi. Brier went from 0.060136 to 0.060066, a gain of 0.00007 or 0.1%. The hi subset went from 0.06872 to 0.06851. The direction is real and consistent, but the size is negligible.

**Result 4: Dabble SOG [M].** Of 106 graded Dabble SOG legs that join (Oct 28–Dec 22), "More" legs on high-`ot` skaters hit 5 of 6 against a model 0.42. Rest: 15/26, Less hi 17/26, Less rest 30/48. The direction matches Result 1, but six legs is no evidence.

**Interpretation [J].** The naive transfer says inaccurate shooters produce fewer SOG, so their floors are worse. The data says the opposite, and on the other side:
- A high miss share flags a high-attempt shooter whose SOG count has under-run their attempts.
- The production model, built on SOG, under-weights attempt volume, so it under-predicts these players and their **NO ceilings** are the exposed legs.
- This is CLA-149's "low-conversion ceilings hit 1.5 points under claim" flag [P], and CLA-239 found that flag faded on the Dec 26 forward day [P].
- The fix belongs in the model (use attempts, as CLA-149 recommended), not in a leg veto.

**Expected effect on leg hit probability:**

| Leg type | Effect |
|---|---|
| NO SOG ceilings, high `ot` + high `ar` | −1 to −3 points against production (shadow) |
| YES SOG floors | Null |
| Goals, assists, points | Not tested here; CLA-149/428 found conversion null on those legs [P] |
| Game totals | Team conversion null on tails [P] |

### 5.3 NBA — bad-pass turnovers (the passer's off-target throw)

**Analog.** A bad-pass turnover is a pass that failed to reach its target, which makes it the closest NBA analog of an uncatchable throw.
- *Own channel:* assists, through the creator's passing outcomes.
- *Receiver channel:* teammates' scoring opportunities.
- *Tail channel:* possessions lost.

**Data.** ESPN play-by-play types turnovers "Bad Pass\nTurnover", with the passer as participant 0 [M]. This gives 5,036 player-game rows over 344 games, joined to CLA-067's strictly prior feature rows and to CLA-053's Kalshi leg panel by game + letters-only name.

**Features.**
```
bpr = (BP_asof + 20 * L) / (BP_asof + AST_asof + 20)       L = league share 0.2096
tbp = team bad passes before the date / team games before the date
```
Cuts come from rows dated before 2026-11-16: `bpr` 0.1876 / 0.2284; `tbp` 6.636 / 7.5 per game.

**Result 1: internal baseline (CLA-067 as-of mean, not production, not price) [M]**

| `bpr` tercile | Rows | Mean as-of assists | Assist residual (all) | From Nov 16 | Poisson 90% assist floor: n / claimed / gap |
|---|---:|---:|---:|---:|---:|
| low | 952 | 3.32 | +0.023 ± 0.062 | −0.052 ± 0.071 | 622 / 94.0% / −0.59 ± 0.79 |
| mid | 992 | 3.17 | −0.028 ± 0.048 | −0.021 ± 0.064 | 597 / 94.1% / −3.61 ± 1.33 |
| high | 983 | 2.74 | **+0.198 ± 0.058** | **+0.242 ± 0.067** | 488 / 94.0% / −1.15 ± 1.02 |

Team `tbp` against teammates' points residual (as-of mean): low +0.54 ± 0.15, mid +0.29 ± 0.17, high −0.18 ± 0.19. From Nov 16: +0.36, +0.38, −0.13.

Reading: a high `bpr` comes with *more* assists than the as-of mean, not fewer. It is a ratio artifact. The share is high when the assist count in its denominator ran low, and assists then regress back up. The floor gaps do not line up with it (the mid tercile is worst). The team channel points the expected way: teams that throw away passes lose teammates' points.

**Result 2: real Kalshi legs (ask 0.80–0.99, Dec 3–25) [M]**

| Side, `tbp` tercile | Legs | hit − ask (game-clustered) | Date-clustered SE | Before Dec 14 | Dec 14–25 |
|---|---:|---:|---:|---:|---:|
| YES, low | 828 | −1.39 ± 1.31 | 1.78 | −3.10 ± 1.84 | +0.73 ± 1.71 |
| YES, mid | 845 | +1.29 ± 1.30 | 1.51 | +3.02 ± 1.41 | −0.32 ± 2.08 |
| YES, high | 653 | **−3.10 ± 1.43** | 1.00 | −4.10 ± 1.84 | −1.25 ± 2.27 |
| NO, low | 1,682 | −0.03 ± 0.78 | 0.87 | −1.04 | +1.25 |
| NO, mid | 1,799 | −2.45 ± 1.13 | 0.94 | −4.12 | −0.91 |
| NO, high | 1,265 | −2.06 ± 1.42 | 1.45 | −2.99 | −0.15 |

YES, high against the rest, by market (game-clustered): assists −6.33 ± 3.16 against −0.92; points −4.39 ± 3.15 against +0.58; rebounds −2.11 ± 2.04 against −0.94; threes −0.72 ± 2.93 against +1.66.

Controls. `tbp` is uncorrelated with the ask (r −0.001) and only weakly with the closing total (r 0.11). The hi-YES gap holds within total terciles (−0.96, −2.84, −4.44) and spread classes (close −3.51, big −1.74).

Player-level `bpr` on assist legs shows no gradient: YES high +0.77 ± 3.46 (111 legs); NO high −3.86 against NO low −3.82.

**Result 3: walk-forward Brier [M].** I learned the YES shift on Dec 3–13 (hi −4.10 against rest −0.22, a relative −3.87 points) and applied it to Dec 14–25: 1,036 YES legs, 228 of them hi, which hit 86.4% against an ask of 87.7%. Brier went from 0.10766 (ask) to 0.10778 (adjusted), which is **worse**. The hi subset went from 0.11743 to 0.11796. **The lead fails walk-forward.** The real late-period gap (−1.3 points) is a third of the early estimate, so a learned correction overshoots.

**Expected effect on leg hit probability:**

| Leg type | Effect |
|---|---|
| YES player props on high-`tbp` teams | 0 to −3 points against ask; unproven, shadow log only |
| Player-level `bpr` | Null against ask |
| NO ceilings | No usable gradient |

### 5.4 NCAAF — the sport where accuracy is most reliable

**Analog.** The same act: a college QB's off-target throws. On disk the only proxy is completion % from ESPN box scores. There is no charting, no CPOE and no depth.

**Data.** 311 ESPN summaries (628 team-games before Dec 27), with four or five games per team. Bowl season adds opt-outs and long layoffs (CLA-029/062 [P]). No graded Kalshi or Dabble NCAAF QB legs were found in the prior briefs' ledgers [P].

**Measured [M].** Team primary-passer completion % split-half r is **0.43** at 74 attempts per half (75 teams), twice the NFL value at a similar sample. The SD across teams is 7.4 points.

**Expected effect [J].** Positive but unmeasured:
- Early-season completion % should sharpen QB passing-yard floors and receiver floors where books shade them toward team-level priors.
- The tail channel is plausible: a low-accuracy QB against a strong pass defence suppresses totals, which is the NO-Over booster side.

**Test plan (2027 regular season, weeks 3–14).**
1. Build an as-of `cfb_comp_shrunk` per expected starter, with a 100-attempt prior at the league rate computed on prior dates only.
2. Join it to closing team totals (`data/raw/cfb/games.jsonl`; note its two odds layouts [P]).
3. Walk forward by week.
4. Test QB passing-yard floors at 85% and 90% rungs, built from the residual distribution of a yards-to-implied-total ratio, the same way as CLA-312 for the NFL.
5. Test NO-Over tails at close + 14.
6. Gate: Brier against the Kalshi mid on placed-type legs, with the forward rule below.
7. Never run it on bowls: opt-outs break the starter identity.

### 5.5 MLB — command (the pitcher's off-target pitch)

**Analog.** A pitch that misses its location. Public proxies are ball %, zone %, BB% and wild pitches.
- *Own channel:* walks raise pitch counts, which shortens outings and lowers outs and K floors.
- *Receiver channel:* a wild pitcher gives hitters more hitter's counts, which raises the right tail of hits and total bases.
- *Tail channel:* the over side of game totals.

**Data.** One day of pitch-level Statcast on disk (`research/mlb_specialist/samples/sc.csv`) [P]. Full-season files would need the zstd parquet decoder or a fresh pull, and this runner has no web access. MLB is out of season until late March 2027.

**Prior evidence [P].** CLA-350/444 (CSW %, the command-and-whiff family): every CSW veto removes legs at or above their mid. The safer rung on the same pitcher is the real fix (92.7% against 84.8%). The one lead is low CSW plus a short leash (+3.4 points, z 2.41). BB% for a pitcher is known to take a few hundred batters faced to stabilise [L], which is the same reliability lesson as §4.

**Expected effect [J].**

| Leg type | Expected effect |
|---|---|
| Outs floors on high-ball-% starters | Small negative, only through pitch count; a leash or pitch-count model captures it better |
| K floors | Ambiguous (more deep counts, but shorter outings) |
| Tail totals | The over side; small |

**Test plan.** In spring 2027, after the decoder runs on the 2024–2026 Statcast parquet:
1. Compute as-of `ball_pct_l5` (non-intentional balls ÷ pitches over the last five starts, shrunk 300 pitches toward the prior-season rate) and `zone_pct_l5`.
2. Add each as a feature to the K/outs walk-forward in `research/mlb_specialist/backtests/` [P].
3. Report the calibration change on 85%+ floors against the Kalshi mid.
4. Count the looks inside the CSW family (101 already logged [P]).

### 5.6 NCAAB — turnovers only; excluded from live tickets

**Analog.** A bad-pass turnover, but ESPN NCAAB play-by-play types every turnover as "Lost Ball Turnover" (one-file check [M]), so passer error is not separable from ball-handling error. Team TO% is already one of the four factors in the as-of NCAAB tables (CLA-061/069 extracts [P]). Opponent steal pressure was tested as a shadow flag in CLA-162 and rejected [P].

**Expected effect.** Not measurable as an accuracy signal; any TO% effect is already priced through team efficiency [J].

**Test plan.** None for live use: NCAAB legs are excluded from live tickets and from both placers by default. If Blaine re-admits NCAAB, use NBA's `tbp` design on team TO% per possession, with the same walk-forward Brier gate.

---

## 6. Impact on the leg classes that matter

| Leg class | Transfer verdict | Evidence |
|---|---|---|
| **Protected star floors** (`*PROT` YES) | No accuracy-based selector in any sport. The real protected-floor rule stays the price band: `*PROT` YES needs 96c+ | NFL 9/16 under 96c [P]; NHL floors flat across `ot` terciles (+0.9, −1.2, +0.0 points) [M]; NBA assist floors no gradient [M] |
| **Right-tail breakouts** (YES on high rungs) | The mirror result is the only live one: in NHL, *inaccurate high-attempt* shooters are the ones who out-run their SOG model, so the right-tail signal is attempts, not accuracy | NHL high `ar` residual +0.148 SOG; high `ot` within high `ar` +0.18 [M] |
| **Independent extreme tail-total boosters** (for example NHL NO Over 9.5) | No accuracy input. Team conversion null on NHL tails [P]; NFL two-accurate-QB tail pattern came from 2022–2023 only [P] | — |
| **Dabble 16-leg accuracy** | NHL SOG "More" on high `ot` × high `ar` is a log-only caution against "Less" picks on those skaters; six legs so far | §5.2 Result 4 [M] |
| **Combo multiplier efficiency** | A leg whose true p is 3 points under its ask wastes about 3.5% of a ticket's expected value per such leg (0.846 ÷ 0.877). On a $5 ticket that is about $0.18 of expected value per affected leg. The NBA hi-`tbp` gap did not hold walk-forward, so no leg should be dropped for it today | §5.3 [M] |
| **Pre-bet audit** | Add the shadow fields as `FLAG` only, never `BLOCK` | §8 |
| **Post-mortem audit** | Tag realised off-target games (NFL CPOE ≤ −6.46 [P]; NHL game miss share ≥ 0.45 and NBA team bad passes ≥ 10 are my untested cut-offs [J]), always with the hit-side base rate beside the miss-side share (CLA-444 lesson [P]) | — |

---

## 7. Exact feature definitions (for the shadow writer)

All counts are strictly before the slate date (local game date). Shrinkage priors use the prior season or prior dates only.

| Field | Sport | Definition | Default when missing |
|---|---|---|---|
| `nhl_ot_share` | NHL | `(M + 100*m0) / (S + M + 100)`; `m0 = (M_prev + 100*p_pos) / (S_prev + M_prev + 100)`; `p_pos` = 0.345 F, 0.356 D. S = shots on goal (goals included), M = missed shots, from season play-by-play | `m0` |
| `nhl_attempt_ratio` | NHL | `((S + M + B) / GP) / production_sog_mean`; B = own shots blocked | null if GP < 3 |
| `nhl_ot_cell` | NHL | `HH` if `nhl_ot_share >= 0.3602` and `nhl_attempt_ratio >= 2.273`; `H*` if only the share is high; else `--` | `--` |
| `nba_bp_share` | NBA | `(BP + 20*L) / (BP + AST + 20)`; BP = plays typed "Bad Pass Turnover" with the player as participant 0; L = league share on prior dates (0.2096 this season) | L |
| `nba_team_bp_pg` | NBA | team BP ÷ team games before the date | null if under 5 games |
| `nba_team_bp_hi` | NBA | `nba_team_bp_pg >= 7.5` (top third of the first-third dates) | false |
| `nfl_qb_inacc_l8` | NFL | CLA-217 last-8 CPOE-based inaccuracy of the *expected* starter (previous game's primary passer) [P] | null + `no_history` flag |
| `cfb_comp_shrunk` | NCAAF | `(C + 100*Lc) / (A + 100)` for the expected starter; Lc = FBS completion rate on prior dates | Lc |
| `mlb_ball_pct_l5` | MLB | non-intentional balls ÷ pitches over the last 5 starts, shrunk 300 pitches toward the prior-season rate | prior season |
| `ncaab_to_pct` | NCAAB | team turnovers ÷ possessions, as-of (CLA-061 formula [P]) | league |

Thresholds are fixed as stated. Do not re-tune them on forward data without logging a new version in the multiple-testing ledger.

---

## 8. Shadow-output schema

One JSON object per candidate leg, appended to `research/claude_architect/reports/CLA-498_scripts/shadow_offtarget.jsonl` by a future research job (not created here). It is log-only and never read by a placer.

```json
{
  "schema": "cla498_offtarget_shadow_v1",
  "written_at": "2026-12-28T15:00:00-08:00",
  "slate_date": "2026-12-28",
  "sport": "NHL",
  "event_id": "string",
  "ticker": "string | null",
  "venue": "kalshi | dabble",
  "market": "sog | player_points | player_assists | player_rebounds | player_threes | pass_yds | rec_yds | ...",
  "side": "yes | no | more | less",
  "rung": 3,
  "player_id": "string",
  "team": "string",
  "ask": 0.91,
  "mid": 0.905,
  "model_p": 0.93,
  "features": {
    "nhl_ot_share": 0.371, "nhl_attempt_ratio": 2.41, "nhl_ot_cell": "HH",
    "nba_bp_share": null, "nba_team_bp_pg": null, "nba_team_bp_hi": null,
    "nfl_qb_inacc_l8": null, "cfb_comp_shrunk": null, "mlb_ball_pct_l5": null
  },
  "flags": ["NHL_OT_HH_NO_CEILING_CAUTION"],
  "flag_status": "FLAG",
  "shadow_p": 0.905,
  "shadow_p_rule": "mid unchanged; flag is log-only",
  "feature_asof": "2026-12-27T23:59:59-08:00",
  "sources": {"pbp_games_through": "2026-12-27", "production_pmf_fetch": "..."},
  "result": null,
  "graded_at": null
}
```

Rules:
- `flag_status` is only `FLAG` or `PASS`. It is never `BLOCK`.
- `shadow_p` equals the mid until a version passes promotion. The mid is the leg probability [P].
- `feature_asof` must be earlier than the leg's start time. The writer drops the row otherwise.

Flag set (v1):

| Flag | Condition | Leg it applies to |
|---|---|---|
| `NHL_OT_HH_NO_CEILING_CAUTION` | `nhl_ot_cell == "HH"` | NO / Less SOG ceilings |
| `NHL_OT_HH_MORE_LEAD` | `nhl_ot_cell == "HH"` | Dabble SOG More |
| `NBA_TEAM_BP_HI_YES` | `nba_team_bp_hi` | YES player props |
| `NFL_QB_NO_HISTORY` | expected starter has no last-8 window | receiver YES floors (CLA-127 post-hoc lead [P]) |

---

## 9. Prototype (Python, **not executed**: `python3` was refused in this runner)

The jq programs in the README are the executed reference. This port mirrors P1, P5 and the flag table. Run its self-test before trusting it.

```python
"""cla498_offtarget_shadow.py - research-only shadow writer (unexecuted prototype).

Never imported by placers. Reads research extracts only; never opens SQLite.
"""
from __future__ import annotations
import json, math, sys
from dataclasses import dataclass

NHL_POS_PRIOR = {"F": 0.345, "D": 0.356}
NHL_OT_HI, NHL_AR_HI = 0.3602, 2.273
NBA_TBP_HI = 7.5
NBA_PRIOR_K, NHL_PRIOR_K = 20, 100


def nhl_ot_share(s, m, s_prev, m_prev, pos):
    p = NHL_POS_PRIOR.get(pos, NHL_POS_PRIOR["F"])
    m0 = (m_prev + NHL_PRIOR_K * p) / (s_prev + m_prev + NHL_PRIOR_K)
    return (m + NHL_PRIOR_K * m0) / (s + m + NHL_PRIOR_K), m0


def nhl_attempt_ratio(s, m, b, gp, prod_mean):
    if gp < 3 or not prod_mean or prod_mean <= 0:
        return None
    return ((s + m + b) / gp) / prod_mean


def nhl_cell(ot, ar):
    if ot is None:
        return "--"
    if ot >= NHL_OT_HI and ar is not None and ar >= NHL_AR_HI:
        return "HH"
    return "H*" if ot >= NHL_OT_HI else "--"


def nba_bp_share(bp, ast, league):
    return (bp + NBA_PRIOR_K * league) / (bp + ast + NBA_PRIOR_K)


def tightest_rungs(pmf, level=0.90):
    """Return (floor_k, p_floor, ceil_k, p_ceil) exactly as P1: floor = highest k with
    P(S >= k) >= level; ceiling = lowest k with P(S < k) >= level."""
    cdf, acc = [], 0.0
    for x in pmf:
        acc += x
        cdf.append(acc)
    floors = [k for k in range(1, len(cdf)) if 1 - cdf[k - 1] >= level]
    ceils = [k for k in range(1, len(cdf)) if cdf[k - 1] >= level]
    fk = max(floors) if floors else None
    ck = min(ceils) if ceils else None
    return (fk, None if fk is None else 1 - cdf[fk - 1],
            ck, None if ck is None else cdf[ck - 1])


def flags_for(leg: dict, feats: dict) -> list[str]:
    out = []
    sport, side, mkt = leg["sport"], leg["side"], leg.get("market", "")
    if sport == "NHL" and mkt == "sog" and feats.get("nhl_ot_cell") == "HH":
        out.append("NHL_OT_HH_NO_CEILING_CAUTION" if side in ("no", "less") else "NHL_OT_HH_MORE_LEAD")
    if sport == "NBA" and side == "yes" and feats.get("nba_team_bp_hi"):
        out.append("NBA_TEAM_BP_HI_YES")
    if sport == "NFL" and side == "yes" and feats.get("nfl_qb_no_history"):
        out.append("NFL_QB_NO_HISTORY")
    return out


def shadow_row(leg: dict, feats: dict, written_at: str) -> dict | None:
    if feats.get("feature_asof", "") >= leg["start_utc"]:
        return None                      # leakage guard: features must predate the start
    fl = flags_for(leg, feats)
    return {"schema": "cla498_offtarget_shadow_v1", "written_at": written_at,
            **{k: leg.get(k) for k in ("slate_date", "sport", "event_id", "ticker", "venue",
                                        "market", "side", "rung", "player_id", "team",
                                        "ask", "mid", "model_p")},
            "features": {k: v for k, v in feats.items() if k != "feature_asof"},
            "flags": fl, "flag_status": "FLAG" if fl else "PASS",
            "shadow_p": leg.get("mid"), "shadow_p_rule": "mid unchanged; flag is log-only",
            "feature_asof": feats.get("feature_asof"), "result": None, "graded_at": None}


def _selftest():
    ot, m0 = nhl_ot_share(0, 0, 0, 0, "F")
    assert abs(ot - 0.345) < 1e-12 and abs(m0 - 0.345) < 1e-12
    # nhl_rows.jsonl line 1 (Morgan Barron, 2026-11-01): cs 14, cm 11, prior-season m0 0.34232
    ot2 = (11 + 100 * 0.34232365145228216) / (14 + 11 + 100)
    assert abs(ot2 - 0.3618589211618257) < 1e-9
    assert nhl_cell(0.37, 2.4) == "HH" and nhl_cell(0.37, 1.0) == "H*" and nhl_cell(0.30, 3.0) == "--"
    assert abs(nba_bp_share(10, 42, 0.20960622350421748) - 0.19711283986228265) < 1e-9
    fk, fp, ck, cp = tightest_rungs([0.4038892596851935, 0.3558722190639882, 0.16669708844395734,
                                     0.055152296819468434, 0.014453811783112818])
    assert fk is None and ck == 3 and abs(cp - 0.9264585671931391) < 1e-9
    leg = {"sport": "NHL", "side": "less", "market": "sog", "start_utc": "2026-12-28T00:00:00Z", "mid": 0.6}
    row = shadow_row(leg, {"nhl_ot_cell": "HH", "feature_asof": "2026-12-27T23:00:00Z"}, "x")
    assert row["flags"] == ["NHL_OT_HH_NO_CEILING_CAUTION"] and row["flag_status"] == "FLAG"
    assert shadow_row(leg, {"feature_asof": "2026-12-28T01:00:00Z"}, "x") is None
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
```

The self-test constants are copied from real rows of `nhl_rows.jsonl` (Morgan Barron, Nov 1) and `nba_rows.jsonl` (Tyrese Maxey, Nov 4), so the port is checked against the jq outputs. The tail of the Barron pmf is truncated in the test; that changes only rungs above 5.

---

## 10. Promotion criteria

A flag or feature from this family may move from log-only to a probability adjustment only if **all** of the following hold. Even then it goes first to single-contract paper tests, then to Blaine for a yes. Nothing goes live on this report.

1. **Forward data only:** legs from 2026-12-28 onward that were not used to set thresholds. Keep one untouched holdout block (for example the first two weeks of February) that is not opened until the decision.
2. **Size:** at least 1,800 flagged legs. That is the power bar for a 3-point gap at t 3 on 90% legs: per-leg SD 0.3, design effect about 2 for same-game clustering. At the current rates, NBA hi-`tbp` YES legs accrue about 650 per three weeks, so about 8 weeks. NHL SOG has no Kalshi market, so its Dabble path will not reach the bar this season.
3. **Effect:** forward `hit − mid` with game-clustered **t ≥ 3.0**, same sign in both halves of the forward window. The Brier improvement over the mid must be positive when the shift is learned on the first half and applied to the second, which is the walk-forward test the NBA lead failed here.
4. **Volume control:** the effect survives within terciles of the volume control (NHL attempt ratio, NBA team pace or total, NFL implied team total). An effect that vanishes inside volume cells is the volume signal and belongs in the model, not in a leg rule.
5. **Ticket test:** a replay on placed tickets shows that the rule flips more losing tickets to winners than it drops winners, net of reduced multipliers (CLA-406 method [P]).
6. **Ledger:** every version tested is logged; the bar rises with the family's look count (about 185 here, plus prior NFL-01 and CSW looks).

---

## 11. Red-team notes (Maya) and contrarian notes (Sora)

**Maya: traps found or guarded against.**
- **Ratio artifact.** Error *shares* (bad passes ÷ (bad passes + assists), missed ÷ unblocked) rise mechanically when the volume in the denominator under-runs, and the volume then regresses. This explains the "inaccurate players beat the baseline" results in both NHL and NBA. Always test the share inside volume cells.
- **Baseline choice.** The NBA internal result uses CLA-067's as-of mean, not production and not price. Only the Kalshi-ask table is price-relative, and there the player-level share is null.
- **Early-period concentration.** The NBA team lead is −4.1 before Dec 14 and −1.3 after. A significant full-period pooled number hid a decaying effect, and the walk-forward Brier exposed it.
- **Clusters.** NBA real legs come from 17 dates and 43–60 games per tercile. Date-clustered SEs (14 clusters) understate uncertainty relative to game clusters for YES-high (1.00 against 1.43).
- **Snapshot leak.** Never use a season-end PFF accuracy snapshot as a pre-game feature: CLA-127 showed a fourfold inflation [P].
- **Proxy definition.** NCAAF completion % includes drops and throwaways. It is a proxy, not off-target %. The catalog already warns that providers define accuracy differently (PFF 31.4% against PFR 20.7% for the same QB [P]).
- **Holdout disclosure** (§3): an aggregate NCAAF coverage count touched Dec 27 rows; nothing from it is used.

**Sora: the mirror (inverse) hypotheses worth one future slot each.**
1. *Error rate as a variance signal, not a mean signal.* High-miss, high-attempt NHL shooters may have wider SOG distributions, not just higher means. Test negative-binomial dispersion by `nhl_ot_cell` (CLA-149 has a dispersion grid by conversion [P]).
2. *Opponent-forced error.* The receiver-channel effect may belong to the *defence* that forces bad passes (steals per game), not the passer. Test opponent steals per game against YES legs with the §5.3 design.
3. *NCAAF early-season accuracy against book priors.* Books price college QB props off team-level priors in weeks 1–4, so accuracy reliability (0.43) could be unpriced early. This is the one place the original idea might pay, and it is testable in September 2027.

---

## 12. Reproducibility

- Programs, file table and look counts: `research/claude_architect/reports/CLA-498_scripts/README.md`.
- Extracts written by this brief: `nhl_rows.jsonl`, `nba_to.jsonl`, `nba_rows.jsonl`, `nba_legs.jsonl`, `cfb_pass.jsonl` (all in `CLA-498_scripts/`).
- Upstream extracts reused unchanged: CLA-149 `wf.jsonl`, `tb.jsonl`, `dab_sog.jsonl`; CLA-067 `pg.jsonl`, `feat.jsonl`; CLA-053 `nba_panel_box.jsonl`; CLA-078 `nba_2027_ou.jsonl`; CLA-127 `qb.jsonl`.
- No production file, database, daemon, RFQ, order or git state was touched.
