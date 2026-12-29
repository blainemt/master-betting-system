# CLA-012: NFL & NCAAF key-number alt-spread and role-shift prop promotion blueprint

- **Author:** Claude Architect (Worker 4), 2026-12-26 PT. Research and specification only.
- **Scope:** (1) key-number alt-spread pricing at Blaine's hooks; (2) starter-out and backup-QB role-shift pricing; (3) PFF+ coverage and line-play features; (4) promotion gates and a leak-free walk-forward plan.
- **Guardrails kept:** no database opened, no production code edited, no daemon touched, nothing committed or pushed, no secrets read. Writes are confined to this report and `CLA-012_scripts/`.

## Executive summary

1. **A smooth normal misprices NFL alt spreads by 2–6 points of probability at exactly the rungs Blaine asked for, and the current production spread engine has the same bias.** Out of sample on 4,324 games (2011–2026), a normal says the favourite at +7.5 wins 82.5% of the time; it actually won 86.4%. For the underdog at +7.5 the normal says 56.0% against 61.8% realised. The repo's residual engine (`nfl_factors/alt_dist.py`, engine R0) reproduces the normal's error almost exactly (82.6%).
2. **An integer-margin model fixes most of it.** A discretised margin distribution with fitted mass on each final margin (3 gets about 3.0x the smooth weight, 7 about 2.0x, a tie about 0.1x), anchored to the game's spread and moneyline, cuts the +7.5 error from −3.8 pp to −0.6 pp. It beat the normal on log loss in 15 of 16 seasons: −0.0037 per rung on the hook rungs, 95% CI [−0.0047, −0.0027].
3. **At ~80% the model is calibrated; the normal is not.** Legs the key-number model rated 75–85% on the four hooks averaged a claimed 80.4% and hit 81.3% (n = 4,142). Legs the normal rated 75–85% averaged 79.5% and hit 83.9%, so the normal would pass over true 80% legs and pick rungs one notch too conservative.
4. **Where each hook sits near 80% (NFL):** +7.5 for a team favoured by about 1.5–3; +3.5 for a team favoured by about 6.5–8.5; −2.5 for a favourite of about 13; −6.5 only for a favourite of about 17 or more, which is roughly two games a season. In NFL the usable hooks are +7.5 and +3.5. The −6.5 and −2.5 hooks at 80% are mostly a college product, where 20-point spreads are routine.
5. **This is a calibration result, not an edge claim.** Prior repo studies found Kalshi already prices the mass on 3 and 7, and favourite cushions "fairly priced to slightly expensive after fees". What the new engine buys is a real, certifiable `model_prob` for spread legs (today it is NULL on every Kalshi NFL spread row) and the removal of phantom edges that a normal reports on the wrong-side rungs (−3.5, −7.5, +2.5, +6.5).
6. **The Sean Tucker miss is structural.** The prop model prices each player from his own last eight games; the teammate-out adjustment is wired in but has no artifact, so it adds zero. In 157 lead-back-out games since 2020 the next back averaged 13.0 carries and 54 yards and cleared 50 yards 46% of the time, against 15% in his normal role. For the closest analogue to Tucker (second straight absence, backup already carried 12+ times) the over-50 rate was 64% (9 of 14). The model's 85.5% under is outside any defensible range; Kalshi's 26c is inside it.
7. **Backup quarterbacks have a measurable prior.** In 182 first starts after four straight by another QB, passing yards averaged 0.83x the previous starter's trailing mean (184 vs 220) on 2.7 fewer attempts. By the second start the deficit was gone but the error was about 20% wider. The model should price these instead of abstaining.
8. **PFF+ cannot be backtested yet.** The box holds one season-to-date snapshot (2026-12-26), NFL only, with no man/zone split columns. Earlier repo tests of man/zone and pressure mismatch as mean factors all failed. The plan is weekly dated capture now, unit re-rating for injuries, and a variance-channel test in 2027.
9. **Promotion is gated and mostly not reachable this season.** NFL spread hooks can be certified on history now for +3.5 and +7.5 and then need a real-ask shadow of 100 games. NFL props need the leak-free rebuild plus a forward shadow that cannot finish before about October 2027. NCAAF is blocked on data: only the 2026 season from late October is on the box, and Kalshi lists no NCAAF player props.

**Decisions needed from the owner** are in §8. The three that unblock the most: approve the key-number engine as the paper `model_prob` source for `KXNFLSPREAD`; add the `eu` region to football alt-ladder pulls before NFL Phase 3 starts; restore the 2023–25 CFB archive to the box.

---

## 0. Method, evidence labels and limits

**Compute constraint.** This session's permission mode refused `python3`, `awk`, `node`, `perl`, `jq -f` and output redirection, for me and for sub-agents. Read-only `jq`, `cut`, `grep`, `head` and `ls` ran. Every measured number below therefore comes from inline `jq` programs over CSV and JSONL. **No parquet file was read**, so the Odds API historical dataset was inspected only through its manifest, logs and prior reports. The programs are saved under `research/claude_architect/reports/CLA-012_scripts/` with the exact pipelines in its README; Freebuff should re-run them in Python before anything is frozen.

| Label | Meaning |
|---|---|
| **[M]** | Measured in this session by a query I ran |
| **[V]** | Read directly in this session (code, data header, document) |
| **[R]** | Reported by a repo document, relayed through a reader sub-agent; I did not re-open it unless also marked [V] |
| **[C]** | My arithmetic from stated inputs |
| **[H]** | Hypothesis or design proposal |
| **[U]** | Outside knowledge, not verified |

**Data used for [M].**

| File | Use | Rows used |
|---|---|---|
| `data/raw/nfl_games.csv` | Final margin vs closing spread and moneyline | 7,504 games with result and spread, 1999–2026 (2026 through Dec 25: 228); 5,523 with both moneylines, 2006–2026 |
| `data/raw/nfl_week_2020.csv` … `2026.csv` | Player-week usage for role shifts | 10,899 RB rows; QB, WR and TE rows |
| `data/raw/cfb/games.jsonl` | CFB margin check | 309 completed 2026 games with a DraftKings spread |

**Conventions.** `spread_line` > 0 means the home team is favoured [V: `2026_16_HOU_PHI` has away moneyline −287 and `spread_line` −6.5]. I define `s = |spread_line|` and `fm` = favourite's final margin. A bet "fav −2.5" wins when `fm ≥ 3`; "fav +3.5" when `fm ≥ −3`; "dog +7.5" when `fm ≤ 7`. All hook rungs are half-points, so none can push.

**Label sanity (CLA-004 rank 2 checks, applied to my own labels) [M].** Favourites won 66.4% and covered 48.8% of non-push games over 1999–2026, inside the 0.42–0.58 invariant. The fitted normal's mean favourite win probability out of sample is 66.6% against 66.6% realised.

**Limits that matter.**

- The walk-forward uses the **closing** line as the anchor. That is the right input for calibrating a market-anchored pricer, and the wrong input for any claim about betting at T-60 or earlier.
- I revised the key-number model's specification once after seeing out-of-sample mean biases from a first pass (I widened the location grid and added a win-probability anchor). Log-loss comparisons were not used to choose it, but the reported gains should be read as lightly optimistic until a frozen spec is re-run.
- Wilson intervals on leg tables treat legs as independent. Two legs from one game are not; log-loss intervals are clustered by game.
- The 2026 season rows are whatever the repo's files contain; I did not validate them against an outside source.

---

## 1. Where NFL and NCAAF stand

| Area | Current state | Source |
|---|---|---|
| NFL props | Excluded from tickets: `nfl_props.exclude_all = true`, `allow_gated_fixed = false` | [V] `research/leg_provenance/rules.json` |
| Why | Served 80%+ legs hit 56.8% against 86.7% predicted, n = 176; 164 of 176 were unders | [R] `calibration_audit_2026-12-08.md:24-32` |
| Forecast status | `v4_promoted: false`; "NFL market-level weekend gate has not passed" | [V] `nfl_cos028_crack_plan_2026-12-24.md:13` |
| Model vs market, Week 16 | 1,745 of 5,816 priced legs differ from the market by more than 10 pp | [V] `week16_dec27_28_pregame_audit_2026-12-26.md:146` |
| NFL spreads and totals | `model_prob` is NULL on all 9,984 Kalshi SPREAD and 7,438 TOTAL `pick_log` rows | [V] crack plan `:26` |
| Spread engine in the repo | Residual-empirical (R0); its docstring admits "~4% mass on margin == line for 3-point lines vs 11.6% realized" | [V] `nfl_factors/alt_dist.py:18-21` |
| Certified buckets | `research/gamelines_certified_buckets.json` has NBA, NHL and CBB cells only; none is certified | [R] |
| NCAAF game model | Ridge on lagged scoring, margin SD 18.57; correlation with the ESPN spread 0.23; picks the opposite favourite in 14 of 41 bowls; lost to Kalshi mid in every replay cell | [R] `ncaaf_specialist/bowl_shadow_eval.md:11-14`, `college_pregame_2026-11-28/REPORT.md:42-44` |
| NCAAF props | Research only; "No posted CFB prop-line history: market-relative edge is unproven" | [R] `ncaaf_specialist/leg_proposals.md:8` |
| NCAAF data on the box | `data/raw/cfb/games.jsonl` holds only the 2026 season from 2026-10-27; the 2023–25 history used in training is not present | [R], dates confirmed [M] |

Blaine's order, verbatim [V: `BLAINE_STANDING_ORDERS.md:509`]: "When building ~80% alt football spread legs, favor key hook numbers (`-6.5`, `-2.5`, `+3.5`, `+7.5`) while keeping each leg around 80% win probability."

**How the hooks map to Kalshi contracts [R: `cos050_cos051_nfl_inputs_2026-12-22.md:145-147`].** `KXNFLSPREAD` strikes are "Team wins by over X.5" for X.5 from 1.5 to 49.5, with no integer or negative strikes.

| Hook | Kalshi leg |
|---|---|
| Team −6.5 | YES on "Team wins by over 6.5" |
| Team −2.5 | YES on "Team wins by over 2.5" |
| Team +3.5 | NO on "Opponent wins by over 3.5" |
| Team +7.5 | NO on "Opponent wins by over 7.5" |

The NO ask is `1 − yes_bid`. Because every strike is a half-point, pushes arise only on sportsbook and Dabble integer lines.

---

## 2. Key-number alt-spread pricing

### 2.1 The margin distribution is lumpy [M]

Share of games by absolute final margin, percent:

| \|margin\| | 1999–2014 (n = 4,248) | 2015–2026 (n = 3,256) | 2021–2026 (n = 1,652) |
|---:|---:|---:|---:|
| 0 | 0.1 | 0.4 | 0.4 |
| 1 | 3.9 | 4.5 | 4.7 |
| 2 | 3.7 | 4.6 | 5.1 |
| **3** | **15.3** | **14.9** | **15.4** |
| 4 | 5.1 | 4.7 | 5.1 |
| 5 | 3.0 | 4.4 | 4.1 |
| 6 | 5.3 | 7.0 | 6.8 |
| **7** | **9.3** | **8.6** | **7.8** |
| 8 | 3.3 | 4.4 | 4.4 |
| 9 | 1.6 | 1.6 | 1.6 |
| 10 | 6.0 | 4.8 | 4.6 |
| 14 | 4.7 | 5.1 | 4.2 |
| 17 | 3.6 | 3.7 | 4.2 |
| ≤ 7 combined | 45.7 | 49.1 | 49.4 |

Three facts drive everything that follows:

1. **Atoms.** A normal centred on a typical spread puts about 5.4% of games on a margin of exactly ±3 and 4.9% on ±7 [C: N(5.4, 13.4)]. Reality is 15% and 8–9%.
2. **A hole at zero.** Ties are 0.1–0.4% of games, and margins of 1 and 2 are thin. A normal spends about 9% of its mass on −2…+2 that mostly belongs on ±3.
3. **Compression.** Half of all games finish within 7 points. The fitted normal implies 38.5%; the mirrored residual engine implies 40.5% [M, out of sample]. The clustering is in **margin** space (one-score games), not in residual space, so an engine that shifts a residual histogram by the spread cannot reproduce it.

The 2015 extra-point change shows up as more 5s, 6s and 8s and fewer 10s. Weights should be re-fitted each season on an expanding window; the walk-forward below does that.

### 2.2 What each hook actually hits, by closing spread [M]

Favourite-margin hit rates, percent, 1999–2026 (n = 7,504). "Fav" columns are the favourite taking that handicap; "Dog" columns are the underdog.

| Closing spread | n | Fav −6.5 | Fav −2.5 | Fav +3.5 | Fav +7.5 | Dog +3.5 | Dog +7.5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 546 | 30.4 | 47.8 | 60.6 | 74.4 | 60.3 | 75.1 |
| 1.5–2 | 393 | 30.0 | 48.6 | 68.2 | **78.4** | 60.8 | 75.3 |
| 2.5 | 556 | 32.2 | 47.7 | 65.3 | **78.2** | 59.9 | 72.8 |
| 3 | 1,192 | 35.0 | 52.8 | 71.0 | **82.5** | 56.3 | 69.9 |
| 3.5 | 714 | 39.2 | 59.2 | 76.3 | 85.7 | 50.4 | 65.8 |
| 4–5 | 798 | 44.1 | 63.9 | 77.7 | 87.1 | 46.7 | 61.8 |
| 5.5–6 | 657 | 46.1 | 62.3 | 78.4 | 87.7 | 45.5 | 59.1 |
| 6.5 | 360 | 46.9 | 67.2 | **79.2** | 88.3 | 41.7 | 58.3 |
| 7 | 502 | 53.4 | 70.7 | **85.9** | 91.0 | 38.8 | 53.6 |
| 7.5 | 297 | 54.5 | 71.4 | **83.8** | 92.6 | 34.7 | 52.5 |
| 8–9 | 366 | 55.2 | 70.2 | **82.0** | 89.6 | 37.4 | 52.2 |
| 9.5–10 | 386 | 59.3 | 74.6 | 88.3 | 94.0 | 33.7 | 44.8 |
| 10.5–11.5 | 264 | 62.9 | **78.4** | 87.9 | 93.9 | 29.5 | 44.7 |
| 12–13 | 156 | 66.7 | **81.4** | 91.7 | 92.9 | 25.6 | 38.5 |
| 13.5–14.5 | 184 | 65.8 | **79.9** | 92.9 | 95.1 | 27.2 | 41.8 |
| 15+ | 102 | **83.3** | 97.1 | 99.0 | 99.0 | 8.8 | 19.6 |

Bold marks the cells nearest 80%. The same table for 2015–2026 only is in Appendix A.

**The 80% map for NFL:**

| Hook | Reaches ~80% when the team is… | Share of games | Comment |
|---|---|---:|---|
| +7.5 | favoured by about 1.5–3 | 28.5% | The workhorse. A true underdog never gets there: the best case is 75% at +1 |
| +3.5 | favoured by about 6.5–8.5 | about 14% | A true underdog tops out near 61% |
| −2.5 | favoured by about 11–14.5 | about 6% | |
| −6.5 | favoured by 15 or more | 1.4% | 102 games in 28 seasons; 48 since 2015 |

Shares are [C] from the bucket counts above. For spreads between those bands (3.5–6 and 9–10.5), neither hook is the natural 80% rung: a 5-point favourite is 77% at +3.5 and 87% at +7.5. The ticket builder then has to choose between a hook a little off 80% and a non-key rung at 80% (§2.7).

### 2.3 Three engines compared

| Code | Engine | Parameters, fitted on prior seasons only |
|---|---|---|
| **N** | Smooth normal: `P(fm > x) = 1 − Φ((x − b·s)/σ)` | `b`, `σ` by maximum likelihood (σ ≈ 13.2–13.5) |
| **E** | Residual-empirical, mirrored, in the style of production R0: the empirical distribution of `±(fm − s)` shifted by the game's spread | none beyond the histogram. Mine uses an expanding window from 1999; production uses 8 prior seasons plus season to date |
| **K** | Key-number pmf anchored to the spread only | location `b`, scale `σ`, 26 margin weights, one favourite-side factor `a` |
| **KM** | Key-number pmf anchored to the spread **and** each game's no-vig moneyline | scale `σ`, 26 margin weights; the favourite-side factor is solved per game |

**Model K and KM.** For integer margins m from −70 to 70:

```
u(m | s)  = exp( −½ ((m − b·s)/σ)² ) · w(min(|m|, 25))
P(M = m)  = u(m) · a^[m > 0] / Z
```

- `w(k)` is one weight per absolute margin 0…24 plus one for 25 and above. The weights are fitted by iterative proportional fitting so that the expected number of games at each |margin| equals the observed number. That is the maximum-likelihood solution for this family. Eight iterations converged (log-likelihood identical at 8 and 16) [M].
- **K:** `a` is one constant fitted so the expected number of favourite wins matches the observed number; `b` and `σ` are chosen on a small grid by training likelihood.
- **KM:** `b = 1`; for each game `a` is solved in closed form so that `P(M > 0)` equals the no-vig moneyline probability `p`: `a = p·B / ((1 − p)·A)`, where A and B are the unnormalised masses above zero and at or below zero.
- Every rung probability is an exact sum over the pmf. There is no simulation error, so the blueprint's 100k-simulation rule for tail legs is met trivially.

Full-sample fit for reference [M] (n = 7,504): `b = 1.08`, `σ = 14.0`, `a = 1.10`, and

| \|m\| | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 17 | 21 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| w | 0.09 | 0.82 | 0.81 | **3.05** | 1.00 | 0.74 | 1.28 | **1.96** | 0.85 | 0.36 | 1.32 | 0.58 | 0.44 | 0.75 | 1.41 | 1.29 | 1.28 | 1.34 |

The weights were stable across the 16 training windows: `w(3)` 2.89–3.46, `w(7)` 1.91–2.16, `w(6)` rising from 1.06 to 1.38 as post-2015 seasons entered the window.

### 2.4 Walk-forward result [M]

**Design.** Test seasons 2011 through 2026, one at a time. Every parameter is fitted on strictly earlier seasons (expanding window from 1999; from 2006 for KM, where moneylines begin). Scored events are `fm ≥ t` for every integer t from −20 to 21, which covers every half-point rung from favourite +20.5 to favourite −20.5 for both sides. The "hook set" is the eight thresholds that decide Blaine's four hooks for either team: t = −7, −6, −3, −2, 3, 4, 7, 8.

**Mean prediction against realised rate, 4,324 test games (KM: 4,323):**

| Bet | Realised | N | E | K | KM | N error | KM error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fav +7.5 | 86.4 | 82.5 | 82.6 | 85.8 | 85.8 | −3.8 | −0.6 |
| Fav +6.5 | 83.2 | 80.6 | 80.6 | 82.2 | 82.3 | −2.6 | −1.0 |
| Fav +3.5 | 77.1 | 74.1 | 74.1 | 76.5 | 76.3 | −3.0 | −0.8 |
| Fav +2.5 | 70.7 | 71.7 | 71.6 | 69.7 | 70.0 | +0.9 | −0.8 |
| Fav wins | 66.3 | 63.9 | 63.7 | 66.0 | 66.4 | −2.4 | +0.1 |
| Fav −2.5 | 61.5 | 58.4 | 57.6 | 61.8 | 62.1 | −3.2 | +0.6 |
| Fav −3.5 | 53.4 | 55.5 | 54.3 | 53.2 | 53.6 | +2.1 | +0.2 |
| Fav −6.5 | 43.8 | 46.9 | 45.2 | 45.1 | 44.8 | +3.1 | +1.0 |
| Fav −7.5 | 38.2 | 44.0 | 42.1 | 39.3 | 39.1 | +5.8 | +0.9 |
| Dog +3.5 | 46.6 | 44.5 | 45.7 | 46.8 | 46.4 | −2.1 | −0.2 |
| Dog +7.5 | 61.8 | 56.0 | 57.9 | 60.7 | 60.9 | −5.8 | −0.9 |

Read the N column against Blaine's list. The four hooks he named are the rungs a smooth curve **under-prices** (fav +7.5, fav +3.5, fav −2.5, dog +7.5, dog +3.5). Their wrong-side neighbours are the ones it **over-prices** (fav −3.5, fav −7.5). His preference is the correct response to a real distributional fact; the normal does not know the fact.

**Log loss per rung, game-clustered 95% CI; negative means the first model is better:**

| Comparison | Hook set (8 rungs) | All 42 rungs |
|---|---|---|
| K − N | −0.0020 [−0.0027, −0.0012] | −0.0010 [−0.0015, −0.0005] |
| K − E | −0.0013 [−0.0020, −0.0006] | −0.0008 [−0.0014, −0.0001] |
| E − N | −0.0007 [−0.0011, −0.0002] | not computed |
| **KM − N** | **−0.0037 [−0.0047, −0.0027]** | **−0.0022 [−0.0028, −0.0015]** |

- Brier on the hook set: K − N = −0.0007 [−0.0010, −0.0004].
- By season on the hook set: K beat N in 14 of 16 seasons (lost 2014 and 2021); KM beat N in 15 of 16 (lost 2014). K beat E in 11 of 16.
- KM's extra gain over K is not all shape. It also uses a second market input, the moneyline.

**Reliability where it matters: legs a model rates 75–85%.**

| Model doing the rating | Legs | n | Mean claimed | Hit | Wilson 95% |
|---|---|---:|---:|---:|---|
| N | Four hooks | 4,114 | 79.5 | 83.9 | 82.7–85.0 |
| N | Wrong-side rungs (−7.5, −3.5, +2.5, +6.5) | 4,075 | 79.1 | 81.8 | 80.6–83.0 |
| E | Four hooks | 4,294 | 79.8 | 84.0 | 82.8–85.0 |
| K | Four hooks | 4,111 | 80.8 | 81.9 | 80.7–83.1 |
| **KM** | **Four hooks** | **4,142** | **80.4** | **81.3** | **80.1–82.4** |
| KM | Wrong-side rungs | 3,441 | 79.6 | 81.0 | 79.6–82.2 |

KM by hook, legs rated 75–85%:

| Hook | n (16 seasons) | Per season | Mean claimed | Hit | Wilson 95% | Blueprint rule: lower bound ≥ claimed − 2 pp |
|---|---:|---:|---:|---:|---|---|
| +7.5 | 2,129 | 133 | 81.2 | 81.3 | 79.6–82.9 | Pass (79.6 ≥ 79.2) |
| +3.5 | 1,531 | 96 | 79.9 | 81.5 | 79.4–83.3 | Pass (79.4 ≥ 77.9) |
| −2.5 | 453 | 28 | 79.0 | 80.6 | 76.7–84.0 | Marginal fail (76.7 vs 77.0) |
| −6.5 | 29 | 1.8 | 77.5 | 82.8 | 65.5–92.4 | Fail on N |

**Pooled reliability over all 16 bet types (four hooks and four wrong-side rungs, both teams):**

| Claimed band | N: claimed → hit (n) | K: claimed → hit (n) | KM: claimed → hit (n) |
|---|---|---|---|
| 75–80 | 77.5 → 80.8 (5,373) | 77.9 → 78.5 (3,714) | 77.6 → 78.0 (3,687) |
| 80–85 | 82.7 → 86.6 (2,816) | 82.4 → 84.1 (3,872) | 82.4 → 84.1 (3,896) |
| 85–90 | 87.1 → 90.6 (2,070) | 87.3 → 90.3 (2,843) | 87.4 → 89.7 (2,786) |
| 90–95 | 92.0 → 94.6 (1,102) | 92.1 → 93.7 (1,277) | 92.0 → 92.8 (1,648) |
| 95+ | 96.2 → 97.0 (202) | 96.2 → 96.8 (284) | 96.2 → 96.7 (330) |

**What is still wrong with KM.** It stays under-confident by 1.7 pp in the 80–85 band and 2.3 pp in the 85–90 band. By spread, the gap is concentrated in favourites of 6.5–7.5 taking +3.5 (claimed 82.0, hit 85.1, n = 691) and it over-states favourites of 0–1 taking +3.5 (64.6 vs 59.5, n = 333). Under-confidence is the safe direction for certification, but it costs selection efficiency. Two fixes were considered:

- **Two-piece scale** (a different σ below the centre): tested, and the symmetric scale won the training likelihood in all 16 folds, so it changes nothing [M]. Do not pursue.
- **Out-of-time isotonic layer** by claimed band × side, fitted on walk-forward predictions, as blueprint Layer 3 already prescribes [H]. This is the recommended fix; it is task C12-02.

### 2.5 Pricing sheet (spread-only model K, full-sample fit) [M]

Win probability, percent. The production sheet is computed per game from both anchors (KM); this static sheet is for orientation and for games without a clean moneyline. N is the fitted normal.

| Closing spread | Fav −6.5 K / N | Fav −2.5 K / N | Fav +3.5 K / N | Fav +7.5 K / N | Dog +3.5 K / N | Dog +7.5 K / N | P(fav by exactly 3) | P(fav by exactly 7) |
|---:|---|---|---|---|---|---|---:|---:|
| 1.5 | 34.2 / 35.4 | 51.7 / 47.2 | 68.7 / 65.0 | **80.2** / 75.5 | 57.2 / 55.8 | 71.2 / 67.4 | 8.9 | 5.3 |
| 2.5 | 36.8 / 38.4 | 54.5 / 50.3 | 71.2 / 67.9 | **82.2** / 77.9 | 54.5 / 52.7 | 68.7 / 64.5 | 9.0 | 5.5 |
| 3 | 38.1 / 39.9 | 55.9 / 51.9 | 72.4 / 69.3 | **83.1** / 79.0 | 53.1 / 51.1 | 67.4 / 63.0 | 9.0 | 5.5 |
| 3.5 | 39.5 / 41.4 | 57.2 / 53.5 | 73.5 / 70.7 | 84.0 / 80.2 | 51.7 / 49.5 | 66.1 / 61.5 | 8.9 | 5.6 |
| 4.5 | 42.2 / 44.5 | 60.0 / 56.6 | 75.8 / 73.3 | 85.6 / 82.3 | 48.9 / 46.4 | 63.4 / 58.4 | 8.9 | 5.7 |
| 5.5 | 45.0 / 47.7 | 62.7 / 59.7 | 77.9 / 75.9 | 87.2 / 84.3 | 46.1 / 43.2 | 60.7 / 55.3 | 8.8 | 5.7 |
| 6.5 | 47.9 / 50.9 | 65.3 / 62.8 | **79.9** / 78.3 | 88.6 / 86.1 | 43.3 / 40.2 | 57.9 / 52.2 | 8.6 | 5.8 |
| 7 | 49.3 / 52.4 | 66.6 / 64.2 | **80.9** / 79.4 | 89.3 / 87.0 | 41.9 / 38.6 | 56.4 / 50.6 | 8.5 | 5.8 |
| 7.5 | 50.8 / 54.0 | 67.9 / 65.7 | **81.8** / 80.5 | 89.9 / 87.8 | 40.5 / 37.1 | 55.0 / 49.0 | 8.4 | 5.8 |
| 8.5 | 53.6 / 57.1 | 70.4 / 68.6 | **83.6** / 82.6 | 91.1 / 89.3 | 37.8 / 34.2 | 52.1 / 45.9 | 8.2 | 5.7 |
| 10 | 58.0 / 61.8 | 74.0 / 72.7 | 86.1 / 85.5 | 92.7 / 91.4 | 33.8 / 29.9 | 47.6 / 41.2 | 7.8 | 5.6 |
| 11.5 | 62.2 / 66.2 | 77.3 / 76.5 | 88.3 / 88.1 | 94.1 / 93.1 | 29.9 / 25.9 | 43.2 / 36.6 | 7.3 | 5.4 |
| 13 | 66.4 / 70.4 | **80.5** / 80.0 | 90.3 / 90.3 | 95.3 / 94.5 | 26.2 / 22.2 | 38.8 / 32.2 | 6.7 | 5.2 |
| 14.5 | 70.4 / 74.4 | **83.4** / 83.1 | 92.0 / 92.2 | 96.2 / 95.7 | 22.8 / 18.8 | 34.5 / 28.1 | 6.1 | 4.9 |
| 16.5 | 75.4 / 79.2 | 86.8 / 86.8 | 94.0 / 94.2 | 97.3 / 97.0 | 18.5 / 14.9 | 29.1 / 23.0 | 5.3 | 4.4 |

**What one half-point is worth at a key number.** For a 3-point favourite, fav −2.5 is 55.9% and fav −3.5 is 46.9% under K: the half-point is worth 9.0 pp, which is the mass on a 3-point win. The normal values the same half-point at 3.0 pp. For a 7-point favourite, −6.5 against −7.5 is worth 5.8 pp under K and 3.0 pp under the normal. On the cushion side, +3.5 against +2.5 is worth 6–7 pp and +7.5 against +6.5 about 3–4 pp, which matches the CoS-051 measurement ("+6.3 and +3.1 points") [R].

**Push handling for integer lines.** `P(push at line k) = P(M = k)` read straight from the pmf, and the engine returns win, push and loss separately. For a 3-point favourite K gives a 9.0% push at −3; realised is 9.1% (1,192 games) [M]. The residual engine's own docstring puts it at about 4% [V].

**Known gaps in K against the buckets in §2.2:** K under-states favourites of 7 at +3.5 (80.9 vs 85.9 realised) and at −6.5 (49.3 vs 53.4). Those are the same residuals KM shrinks and the isotonic layer is meant to remove. Do not ship this static sheet as the pricer.

### 2.6 What this shows, and what earlier studies already settled

| Prior study | Finding | How it bears on this design |
|---|---|---|
| EXT-006 [R] | Spreads 3–3.5: P(exact 3) 10.84% vs 3.13% under a normal; buying the middle at real prices lost 6.21% | Kalshi already prices the 3. No edge from knowing about it |
| IDEA-101 note [R] | CHI–DET ladder: 2.5→3.5 gap 8–9c, neighbours 2c; 6.5→7.5 gap 5–6c | Same |
| CoS-051 [R] | 110 of 128 Kalshi cushion legs priced above the historical rate; "parlay legs, not an edge source" | Sets the prior for ROI at zero or below |
| NFL-04 [R] | 33 December games; NO fav +3.5 ask 0.804, hit 0.818, ROI −0.26% [−16.6, +13.8]; all spread legs −4.08% | No evidence of edge; far too few games |
| FBQ-490 [R] | Weather/roof-conditioned key-number pmf: 0 of 300 tests pass; frozen evaluator Brier 0.2257 vs market 0.1687 | Do not condition weights on weather regime |
| FBQ-602 [R] | Drive-level compound-Poisson pmf put 6.0% on \|m\| = 3 vs 13.6–15.1% realised | Do not build a drive simulator to price spreads; fit the atoms directly |
| CLA-002 §4.7 [R] | Same model family, as a spec; "The rule buys robustness to a one-point model error, not edge" | This report supplies the measurement that spec lacked |

**Conclusion.** KM is a calibrated price for the rung, derived from the sharp market's spread and moneyline. It carries `p_source = sharp_derived` in the CLA-006 sense. It should be allowed to (a) fill `model_prob` for spread legs, (b) certify hook buckets, and (c) rank rungs. It should not be read as "model beats Kalshi". Two open forward preregs already test the edge question on real asks and should be left to finish: IDEA-101 and Market Scout H12 (45 games and 785 sides at the Dec 23 interim count, scoring on or after 2027-01-05) [R].

**The practical cost of the normal.** On average a normal over-states fav −7.5 by 5.8 pp and fav −3.5 by 2.1 pp. A pricer built on it will report a 2–6c "edge" on exactly those YES rungs when Kalshi is fair, and will report a deficit on the +3.5 and +7.5 cushions. Against a fee of 1.12c at an 80c ask [C: 0.07 × 0.8 × 0.2], those are the errors that decide which legs get picked.

### 2.7 Production design [H]

**Inputs, per game, each with `available_ts ≤ decision_ts`:**

| Input | Source | Rule |
|---|---|---|
| Main spread, no-vig | Pinnacle, else the median of two-sided books | Age ≤ 300 s pregame, as CLA-006 §5.2 |
| Moneyline, no-vig | Same | Proportional de-vig; power de-vig as a sensitivity |
| Total | Same | Used only for the joint grid below |
| Weights `w`, scale `σ` | Fitted through the previous completed season; refreshed each offseason and at the bye-week midpoint | Stored with a hash and `train_max_date` |

**Solve.** Two anchors need two free parameters, so in production `b` is no longer fixed at 1. Find the centre μ and the favourite-side factor `a` such that (i) `P(M > s_main)` equals the no-vig probability of the favourite covering the main line and (ii) `P(M > 0)` equals the no-vig moneyline. Then read every rung from the same pmf. If the moneyline is missing or one-sided, fall back to model K and mark the leg `anchor = spread_only`. The KM backtest above used the simpler form (μ = s, `a` from the moneyline) because closing spread prices in `nfl_games.csv` are available only from 2006 and I did not use them; task C12-01 tests the full two-anchor solve.

**Output contract per rung:** `p_win`, `p_push`, `p_loss`, `p_source = sharp_derived`, `anchor_book`, `anchor_age_s`, `weights_hash`, `hook_value`, `calibrated_bucket_id`.

- `hook_value` = mass on the first winning integer minus mass on the first losing integer (CLA-002 §4.7). For fav −2.5 that is `P(M = 3) − P(M = 2)`.

**Leg selection rule for "~80% and on a hook":**

1. Candidates are listed Kalshi rungs for either team with calibrated `p` in [0.78, 0.86].
2. Prefer a candidate whose first winning integer is 3 or 7: −2.5, −6.5, +3.5, +7.5. Second tier is 10 and 14: −9.5, −13.5, +10.5, +14.5.
3. If no hook rung is in band, take the hook nearest the band only if `p ≥ 0.76`; otherwise take the in-band non-key rung and flag `hook = false`. Never stretch to a hook above 0.88 simply because it is a hook: at an 88c ask the leg adds almost nothing to the ticket multiplier.
4. Price test: `p − ask − fee ≥ margin`. I recommend a margin of 2 pp, because a half-point of anchor error moves these rungs by about 1 pp (the sheet moves 2.0 pp per point between spreads of 6 and 7) [C]. Legs that fail the price test but are certified may still serve as "calibrated, no-edge" parlay legs if the owner wants them; that is a policy choice (§8).
5. One spread-family leg per game. Do not combine with that game's moneyline or total unless the joint grid below is used.

**Same-game coherence [H].** Spread and total legs from one game need a joint (margin, total) distribution. Build it as a two-dimensional table over final-score pairs: an independent-product base of the margin pmf and a total pmf, multiplied by score-pair weights fitted by the same proportional-fitting step. This is specified, not measured. Until it passes its own walk-forward, the combo auditor in CLA-004 rank 5 should reject same-game spread plus total pairs.

**Parameter uncertainty.** The count at |m| = 3 in a 7,000-game window is about 1,100, so `w(3)` is known to about 3% [C], which moves a hook probability by about 0.15 pp. Anchor staleness is roughly ten times larger. Spend the engineering effort on anchor freshness, not on resampling weights.

### 2.8 NCAAF

**What exists.** The only local multi-game sample is 309 completed 2026 games from 2026-10-27 on, with DraftKings closing spreads [M]:

| Quantity | CFB 2026 (n = 309) | NFL 2015–2026 for contrast |
|---|---:|---:|
| Residual SD (fav margin − spread) | 15.8 | 12.7 |
| Mean \|spread\| | 9.1 | about 5.3 |
| \|margin\| = 3 | 9.1% | 14.9% |
| \|margin\| = 7 | 8.1% | 8.6% |
| \|margin\| = 14 / 21 / 24 / 28 | 5.2 / 6.1 / 4.2 / 3.6% | 5.1 / 2.3 / — / —% |
| \|margin\| ≤ 7 | 36.9% | 49.1% |

Hook hit rates against a normal with the in-sample SD of 15.8, percent:

| Closing spread | n | Fav +3.5: hit / normal | Fav +7.5: hit / normal | Fav −2.5: hit / normal | Fav −6.5: hit / normal |
|---|---:|---|---|---|---|
| 0–3 | 74 | 63.5 / 64.3 | 74.3 / 73.2 | 47.3 / 49.4 | 39.2 / 39.4 |
| 3.5–7 | 94 | 81.9 / 70.8 | 86.2 / 78.9 | 60.6 / 56.7 | 45.7 / 46.7 |
| 7.5–14 | 77 | 84.4 / 81.2 | 89.6 / 87.2 | 74.0 / 69.5 | 68.8 / 60.2 |
| 14.5–21 | 44 | 90.9 / 90.3 | 95.5 / 94.0 | 81.8 / 82.2 | 77.3 / 74.9 |
| 21.5+ | 20 | 100 / 96.9 | 100 / 98.3 | 95.0 / 93.5 | 80.0 / 89.9 |
| All | 309 | 80.6 / 76.3 | 86.4 / 83.0 | 66.0 / 64.2 | 56.6 / 55.1 |

- The direction matches the NFL: cushions hit 3–4 pp more than a normal says. With n = 309 the interval at 80% is about ±4.4 pp, so this is directional only.
- The existing CFB game model uses margin SD 18.57 [R]. Against a measured 15.8 around the market line, that is 18% too wide, which is worth about 4 pp at an 80% rung (CLA-006 §6.1 scale table).
- **In college the −6.5 and −2.5 hooks are available**: favourites of 14.5–21 hit −2.5 at 81.8% and −6.5 at 77.3%. That is where Blaine's two "laying points" hooks should mostly come from.

**Design [H].**

1. **Do not price from the ridge game model.** It correlates 0.23 with the spread and lost to the Kalshi mid in every cell [R]. Use the same market-anchored pmf family as the NFL, labelled `sharp_derived`.
2. **College-specific weights and scale.** Fit weights for 3, 7, 10, 14, 17, 21, 24, 28 and their neighbours. Let σ rise with the spread (`log σ = c0 + c1·s`), because blowout variance grows with talent gaps. There are no ties.
3. **Exclude or separately model** FBS-vs-FCS games, and flag bowls with opt-outs. FBQ-743 found bowl key mass indistinguishable from regular season on 21 games [R], which is no evidence either way.
4. **Kalshi ladder.** `KXNCAAFSPREAD` had 25–31 strikes per event at roughly one-point spacing, but only 6 events were listed on Dec 8 [R]. Candidate legs will be few.
5. **Data needed before any test:** the 2023–25 archive that `models/v2/cfb` was trained on (3,502 games per its `results.json`) restored to the box, and the Odds API Phase 2 NCAAF pull for 2024–2026 (planned, not started) [R]. Three seasons at about 900 FBS games each gives roughly 240 games on |m| = 3, enough to fit the weights [C].

---

## 3. Role-shift pricing

### 3.1 Why the model said 85.5% on Tucker under 49.5

Audit row [V: `week16…audit…md:154`]: Sean Tucker under 49.5 rushing yards, model 85.5%, Kalshi NO ask 0.26, projection 26.7, season average 21.9, last three 39.0, "teammates absent: Bucky Irving".

Tucker's 2026 game log [M, `nfl_week_2026.csv`]: carries of 3, 5, 7, 0, 0, 0, 0, 4, then **21 carries for 93 yards in Week 15 with Irving out**. Irving had averaged about 19 carries.

The chain that produces 85.5% [R from the code trace, with the activation condition [V] at `models/lab/vacated.py:166, 328, 350`]:

| Step | What the code does | Consequence |
|---|---|---|
| Mean | Built from the player's own last 8 same-team games (3- and 8-game means, carries with a half-life of 3) | Seven low-usage games outweigh one lead-back game: 26.7 yards |
| Teammate out | `adjust_daily` runs on every row, but applies a delta only if a `vacated_nfl_*.json` artifact with `status == 'kept'` exists. All six NFL vacated tests were rejected, so none exists | The adjustment is always zero |
| Context flags | `teammates_absent` is computed and written into the forecast | Explanatory only; never touches the mean |
| Distribution | Empirical standardised residuals scaled by `sqrt(mean)` | A narrow distribution around a backup's mean |
| Probability | Read off 99 exported quantiles: `1 − (below + 0.5)/(n + 1)`, clamped to [0.5%, 99.5%] | Values always end in .5. A 99.5% means "beyond every quantile", not a measured tail. Unlike the count path, this path has no 5%/95% serve cap |

So the number answers "how often does a five-carry backup stay under 49.5?" The question on the board was "how often does this week's lead back stay under 49.5?" The pregame checklist caught it and dropped the leg, which is the guard working. The model still cannot price the situation, and the same blind spot produced the Brian Robinson, Raheim Sanders, Dylan Sampson, Josh Williams and Jordan Watkins rows in the same table.

### 3.2 What backs actually do when the lead back is out [M]

**Definitions.** For each team-game from 2020 to 2026 with at least four prior team games that season:
- RB1 is the back with the most carries per team game over the previous four team games, required to be at least 12.
- RB1 is "out" when he has no stat row for the game.
- RB2 is chosen **before the game**: the highest trailing-carries back among the other backs who appear in the game.

That gives 2,007 team-games, 157 of them with RB1 out (116 team-seasons).

| Situation | n | RB2 carries | RB2 yards mean | Yards 25th / 50th / 75th | P(≥ 40) | P(≥ 50) | P(≥ 60) | P(≥ 75) |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| RB1 active (baseline) | 1,850 | 5.6 | 24.1 | 4 / 16 / 36 | 22.4 | 15.2 | 9.9 | 5.6 |
| RB1 out, all | 157 | 13.0 | 54.1 | 28 / 45 / 70 | 59.2 | 45.9 [38.3–53.7] | 38.2 | 21.7 |
| RB1 out, first game missed | 131 | 12.7 | 52.4 | 26 / 45 / 68 | 58.0 | 45.0 | 35.9 | 18.3 |
| RB1 out, second or later straight miss | 26 | 14.7 | 63.0 | 31 / 47 / 88 | 65.4 | 50.0 | 50.0 | 38.5 |
| RB1 out, RB2's own trailing average 10–40 yards (backup profile) | 101 | 13.1 | 53.3 | 30 / 45 / 69 | 60.4 | 44.6 [35.2–54.3] | 36.6 | 20.8 |
| Same profile, RB1 active | 1,068 | 5.4 | 23.3 | 5 / 16 / 35 | 21.3 | 13.4 | 8.2 | 4.0 |

Further measurements:

- **The work does not disappear.** Team running-back carries average 22.3 with RB1 active and 21.0 with him out.
- **Capture rate.** RB2 gains 0.55 of RB1's trailing carries on average.
- **Ratio to the player's own history**, which is what the current model projects from: median 1.87x, mean 2.62x. He exceeds 1.85x his own trailing average 52.5% of the time [44.3–60.5], against 18.7% in baseline games. Tucker's line of 49.5 was 1.85x his projection.
- **Identification risk.** The pregame RB2 leads the backfield in carries 75.8% of the time [68.5–81.8]. The split is stark:

| RB1 out and… | n | Carries | Yards mean | 25th / 50th / 75th | P(≥ 50) |
|---|---:|---:|---:|---|---:|
| Pregame RB2 did lead | 119 | 15.3 | 64.0 | 38 / 57 / 78 | 58.0 [49.0–66.5] |
| Pregame RB2 did not lead | 38 | 5.8 | 23.3 | 10 / 18 / 33 | 7.9 [2.7–20.8] |
| Whoever led (known only afterwards) | 157 | 15.0 | 62.9 | 38 / 56 / 77 | 59.2 [51.4–66.6] |

- **Second straight absence.** The back who led the previous game leads again 73.1% of the time (19 of 26). When he had carried at least 12 times in that previous game (the Tucker profile, n = 14): 17.1 carries, 73 yards mean, median 65, **P(≥ 50) = 64.3% [38.8–83.7]**.
- **By season,** P(≥ 50) for RB2 with RB1 out ranged from 27.8% (2026, n = 18) to 68.6% (2021, n = 35). Season samples are 17–35 games; treat a single season as noise.

**Applied to Tucker.** The mixture in §3.4 with a lead-role probability of 0.9 gives P(over 49.5) ≈ 0.9 × 0.64 + 0.1 × 0.08 ≈ 0.59, so P(under) ≈ 0.41, with an interval of roughly 0.2 to 0.6 from the n = 14 analogue [C]. The model's 0.855 is outside it. Kalshi's 0.26 is inside it. The right action was never "take the under at 26c"; it was "this is a role-shift leg, the model has no standing to disagree with the market by 60 points".

### 3.3 Quarterback changes [M]

**Definitions.** A team-game's QB is the passer with the most attempts (at least 10). Team-games are classified by the previous four team games:

- A: the same QB led all four and leads again.
- B1: one QB led all four and a different QB leads this game.
- B2, B3: the replacement's second and third straight games.

Yards are compared with the displaced starter's mean over his games in the window. 2,393 team-games classified, 2020–2026.

| Class | n | Prior starter trailing yards | Attempts (prior) | Yards mean | 10th / 25th / 50th / 75th / 90th | Mean diff | SD of diff | P(< 0.75x prior) |
|---|---:|---:|---|---:|---|---:|---:|---:|
| A: same starter | 1,979 | 245.1 | 33.3 (33.5) | 241.3 | 147 / 189 / 240 / 290 / 338 | −3.8 | 77.4 | 23.0 |
| B1: replacement's first game | 182 | 220.2 | 29.0 (31.7) | 183.6 | 86 / 133 / 187 / 229 / 276 | −36.6 | 84.3 | 41.2 [34.3–48.5] |
| B2: second straight | 122 | 215.3 | 31.5 (32.3) | 215.7 | 107 / 166 / 210 / 269 / 297 | +0.5 | 94.8 | 27.9 |
| B3: third straight | 110 | 204.8 | 30.7 (30.5) | 208.8 | 124 / 162 / 212 / 247 / 298 | +4.0 | 87.6 | 23.6 |

The team's lead pass-catcher (WR or TE with at least 6 trailing targets per game), receiving yards against his own trailing mean:

| Class | n | Own trailing yards | Yards mean | Mean diff | Median | P(< 0.6x own trailing) |
|---|---:|---:|---:|---:|---:|---:|
| A: same starter | 1,732 | 73.5 | 66.4 | −7.1 | 59 | 32.0 |
| B1: replacement's first game | 141 | 67.5 | 53.2 | −14.4 | 47 | 42.6 [34.7–50.8] |
| B2: second straight | 99 | 65.8 | 64.5 | −1.3 | 57 | 23.2 |

Readings and caveats:

- **First game: about 0.83x the incumbent's yards, 2.7 fewer attempts, and a doubled chance of a collapse** (41% under 0.75x against 23%).
- **From the second game the mean recovers to the incumbent's level, but the spread is about 20% wider** (95 against 77). Replacements who get a second start are a selected group, so do not read this as "backups are as good as starters".
- The lead receiver loses about 7 yards beyond normal regression in the replacement's first game and nothing measurable after that. The −7.1 in class A is regression to the mean from selecting the trailing target leader, not a QB effect.
- B1 includes games where the starter left early and the backup threw the most passes, and late-season rest games. Those are not all known before kickoff. A pregame-only version needs timestamped starter announcements (leak LF8, §6.4).

This week's audit lists five teams with a new or backup QB (ARI Beck, ATL Jones, PIT Howard, NE DeVito, MIA Willis) and the model abstained on or had no forecast for at least three of them [V]. The checklist drops all legs for those teams, which removes most of five games from the board.

### 3.4 The role-state model [H]

Replace "project from own history" with a mixture over the role the player will hold in this game.

```
P(X ≤ x) = Σ_r  π_r · F_r(x)        r ∈ {lead, committee, depth}   (RB)
                                     r ∈ {primary, secondary, rotational}  (WR/TE)
                                     r ∈ {incumbent, first_start, settled_replacement}  (QB)
```

**Role probabilities π.** A multinomial model on inputs that are all dated before the decision:

| Input | Source | Stamp |
|---|---|---|
| Who is Out or Doubtful | Official report; ESPN feed | Report time. Doubtful is treated as Out (1.5% play rate [R: `CHECKLIST.md:18-21`]) |
| Questionable, by last practice | Same | FP 77.2%, LP 64.1%, DNP 46.7% play rates [R] feed a two-branch mixture over "plays" and "sits" |
| Inactives | Team announcement at T-90 | Collapses the availability branch |
| Depth-chart order | nflverse depth chart snapshot | Snapshot time |
| Usage in the starter's previous absence | Weekly stats, prior games only | Strongest single signal: led again 73% of the time [M] |
| Trailing carries or routes rank | Weekly stats, snap counts, PFF route rate when captured | Prior games only |
| Returning starter this week | Report and depth chart | Triggers the reverse shift for the fill-in players (CLE Judkins, ARI Love cases in the audit) |

Starting values from §3.2, before any learned model: P(lead) = 0.76 for the top trailing back when RB1 is out; raise to 0.85–0.90 when he already led the previous starter-out game with 12 or more carries [C: 73% base rate plus the stronger subgroup, to be fitted].

**Conditional distributions F_r.**

- *Opportunity first.* Team RB carries are close to unchanged when RB1 is out (21.0 vs 22.3). Model the team total from spread, total and pace, then give the lead role a share. Measured lead-role mean is 15.0 of 21.0, or 71%.
- *Then efficiency.* Yards per carry is the player's own rate, shrunk hard toward position average. Yardage given carries is a compound distribution (carries count × per-carry yardage), which gives the right skew and the right mass near zero for the depth role.
- *Empirical check targets* for the RB lead role: 64 yards mean, quartiles 38 / 57 / 78. For the non-lead role: 23 yards mean, quartiles 10 / 18 / 33.
- *WR/TE.* When the top target is out, targets spread: the second receiver's share goes from 0.18 to 0.23 [R: CoS-058 `:96`], and realised receiving yards for the remaining starters rise 8.0 [4.4, 11.7] against a line move of 4.5 [R: FBQ-014]. Reallocate the vacated target share across the remaining route-runners in proportion to their trailing targets per route, with a Dirichlet concentration fitted on prior seasons.
- *QB.* First-start replacement: mean 0.83x the incumbent's trailing yards, attempts −8.5%, error SD +9% over baseline. Settled replacement: incumbent-level mean, error SD +20%. Pass-catchers on a first-start team take a 10% haircut to the mean and the same SD inflation. All four numbers are from §3.3 and are starting values.

**Two runtime bugs to fix alongside** [R, formula at `models/v2/runtime.py:92-95` [V]]:

1. Export at least 999 quantiles and apply the same 5%/95% serve cap the count path has. A 99-point grid cannot express a 97–99% claim.
2. Missing snap values are filled with zero (`models/v2/nfl/core.py:31`, `v4_data.py:36`), which pulled projections to 0.55x season average in the CoS-028 failure. Missing must be missing.

### 3.5 Serving rules for role-shift legs [H]

| Condition | Rule |
|---|---|
| A starter at the player's position group is Out or Doubtful, or the team's QB differs from last game's, or a starter returns | Set `role_shift = true` |
| `role_shift` and no mixture price available | Abstain. Never serve the own-history price |
| `role_shift` and mixture price available | Serve as `p_source = blend`, with the market weight disclosed. Cap at 0.80 until the cell is certified |
| `role_shift` and \|model − market\| > 10 pp | Abstain. A disagreement here is evidence about the model, not about the market |
| Unders on any player whose role is expanding | Blocked outright until a role-shift under bucket is certified |
| Player Questionable | Price both branches; serve only if the leg clears the bar in both |

**Why not treat role shifts as an edge.** Three prior results agree that the market moves first:

- FBQ-014: the line already absorbs most of the usage shift (rushing +11.7 realised against +9.8 in the line; edge test q = 0.835) [R].
- CoS-058: Kalshi reprices starter-out rungs from the 0.60s to 0.91–0.98 within about 20–60 minutes [R].
- Market Scout H10: buying stale props after "Out" news lost 7.8% [R].

The value of this module is removing false locks. The 80%+ legs that hit 56.8% were overwhelmingly unders priced from stale roles.

---

## 4. PFF+ coverage and line-play features

### 4.1 What is on the box [V]

`data/_guardian_paid_feeds/pff/2026-12-26/`, one snapshot, captured 2026-12-26 17:25Z, append-only:

| File | Rows [R] | Useful columns [V, headers] |
|---|---:|---|
| `defense_coverage_summary.csv` | 809 | `grades_coverage_defense`, `yards_per_coverage_snap`, `coverage_snaps_per_target`, `forced_incompletion_rate`, `qb_rating_against`, `snap_counts_coverage`, `grades_run_defense` |
| `pass_rush_summary.csv` | 835 | `pass_rush_win_rate`, `prp`, `total_pressures`, `snap_counts_pass_rush`, and `true_pass_set_*` versions of each |
| `offense_blocking.csv` | 988 | `grades_pass_block`, `grades_run_block`, `pbe`, `pressures_allowed`, `snap_counts_pass_block`, `snap_counts_run_block`, snaps by line position |
| `receiving_summary.csv` | 496 | `routes`, `route_rate`, `yprr`, `slot_rate`, `wide_rate`, `inline_rate`, `avg_depth_of_target`, `targets` |
| `passing_summary.csv` | 96 | `avg_time_to_throw`, `pressure_to_sack_rate`, `btt_rate`, `twp_rate`, `dropbacks`, `sack_percent` |

Three constraints:

1. **No man/zone columns.** None of the five headers has a man or zone split. The brief's coverage-scheme feature cannot be built from this export.
2. **Season-to-date totals, one date.** `player_game_count` is the only time information. These numbers are valid for games after the capture time and for nothing earlier.
3. **NFL only.** There is no college PFF data on the box [R].

### 4.2 What earlier tests found [R]

| Test | Data | Result |
|---|---|---|
| FBQ-698 scheme matchups | nflverse participation 2023–25 (man/zone labels), 30,264 rows | Best arm worse than market (dBrier +0.00100); NO EDGE |
| nfl_factors P-MANZONE | Opponent prior-season man rate × player split | ROI −15.6% [−32.8, +1.6]; underpowered |
| nfl_factors P-OLOUT | OL starter out | −14.5% [−26.6, −2.8] |
| nfl_factors S-PRESS / T-PRESS | Pressure mismatch on spread / total | −3.4% / +1.2%; null |
| Family total | 207 tests | 0 survivors |
| CoS-050 physicality | 1,216 team-games | Correlations between −0.14 and 0.12, sign flips by season; "Do not promote" |

These all tested scheme and trench data as **mean** shifters against a market that already sees them. That use is closed. Two uses remain open: the variance channel (CLA-006 §6.5) and role inputs for §3.

### 4.3 Feature specification [H]

All features are unit-level, built from player rows weighted by expected snaps for **this week's available players**. That is the one thing a team-level public stat cannot do, and it ties the PFF work to the role-shift layer.

| Feature | Formula | Enters |
|---|---|---|
| `pr_unit` (defence pass rush) | Σ over projected rushers of `true_pass_set_pass_rush_win_rate` × share of `snap_counts_pass_rush`, each shrunk toward position mean with weight `n/(n + 150)` pass-rush snaps | Dispersion of QB passing yards; sack-adjusted dropbacks |
| `pb_unit` (offence pass block) | Σ over the five projected linemen of `pressures_allowed / snap_counts_pass_block`, same shrinkage; a replacement with under 100 snaps takes the position-replacement prior | Same |
| `pressure_mismatch` | z(`pr_unit`) + z(`pb_unit`), then × QB `pressure_to_sack_rate` for the sack term | QB pass yards SD and left tail; pass-catcher yards SD |
| `run_mismatch` | z(snap-weighted `grades_run_block`) − z(snap-weighted `grades_run_defense`) | RB rushing yards per carry, dispersion first, mean only if it passes |
| `cov_unit` | Snap-weighted `yards_per_coverage_snap` for the projected secondary | Receiving-yards dispersion |
| `route_rate`, weekly | Difference between consecutive weekly snapshots of `routes` and of team pass plays | Role probabilities in §3.4 (the checklist currently uses snap share as a proxy and marks route participation UNVERIFIED) |
| `ttt` | QB `avg_time_to_throw` | Interaction with `pr_unit` |
| Man/zone rate and split | **Not available from PFF as exported.** Source: nflverse participation where it exists. The 2026 file returned 404 per the crack plan `:23` [V], so 2026 has no labels | Hold; see below |

**Man/zone, specifically.** Ask Data Guardian whether the PFF+ subscription exposes the scheme-split reports for receivers and coverage defenders, and whether automated export is within terms [U]. If yes, add them to the weekly capture. If no, the feature has no 2026 source and stays on hold. I do not recommend proxying coverage scheme from box-score data.

**Weekly differencing.** With a snapshot after each week, every cumulative count yields a per-week value by subtraction, dated by capture. That turns a season-to-date vendor page into a point-in-time weekly series from the first capture forward, and it exposes vendor revisions (a negative difference).

### 4.4 Leak rules and what can be tested when

| Rule | Detail |
|---|---|
| PF1 | A snapshot may feed only games kicking off after its `captured_at`. The Dec 26 file cannot be used for any Week 1–16 game |
| PF2 | First-seen value governs. Keep the `content_sha256`; never overwrite |
| PF3 | Grades are revised after review [U]. Capture twice a week (Tuesday and Saturday) and log differences |
| PF4 | Historical backtests may use only prior-season final tables, if the vendor allows exporting them, and must be labelled "prior-season-final" |
| PF5 | Unit ratings use the projected active players as known at decision time, not who actually played |

**Power [C].** There are about 570 QB starts a season. Comparing the top quartile of `pressure_mismatch` with the rest:

- On hit rates at an 85% rung: about 142 legs a season in the top quartile, standard error 3.0 pp, minimum detectable shift about 8 pp per season. A realistic effect is 2–3 pp. This test is inconclusive by design.
- On dispersion directly (log absolute residual): the standard error of a log-SD ratio between the groups is about 0.068 per season, so the minimum detectable SD shift is about 19% in one season and about 11% over three.

So PFF features cannot earn promotion on 2027 alone unless the effect is large. Capture now, test the variance channel when two seasons exist, and use `route_rate` in the role model immediately, where it is an input, not a hypothesis.

---

## 5. Promotion gates

### 5.1 Common rules

Taken from `research/MODEL_BLUEPRINT.md` Layers 3 and 7, CLA-004 protocol P, and CLA-006 §8, and applied to every track:

- Walk-forward only. Features satisfy `available_ts ≤ decision_ts`.
- Game-clustered and date-clustered intervals, both must agree. Benjamini–Hochberg q ≤ 0.05 across every cell tried.
- Label-sanity gate before any score: an independent second derivation of the outcome with 100% agreement; favourites cover between 0.42 and 0.58; a sign-flip canary that must fail.
- A spec hash and a preregistration entry precede any forward scoring.
- A certified cell follows the blueprint rule: out-of-sample Wilson 95% lower bound ≥ claimed probability − 2 pp.
- Exact centicent fee (CLA-006 §7).

### 5.2 Track A: NFL spread hooks (`KXNFLSPREAD`)

| Gate | Requirement | Status |
|---|---|---|
| A0 Data | Label sanity passes; anchors carry a timestamp; rung-to-contract mapping tested on both YES and NO sides | Label checks pass on my run [M]. Mapping test not built |
| A1 History, calibration | Frozen KM spec re-run in Python on 2011–2026: hook-set log loss vs N and vs R0 with CI upper bound < 0; per-hook 75–85% cell meets the Wilson rule | **Screen passed here**: KM − N = −0.0037 [−0.0047, −0.0027]. Cells: +7.5 pass, +3.5 pass, −2.5 short by 0.3 pp, −6.5 no N |
| A2 History, decision-time anchor | Same test with T-60 anchors from Odds API game lines for 2024, 2025 and 2026 | Blocked: NFL Phase 2 not yet harvested [R] |
| A3 Book parity | On Odds API closing alt ladders 2024–2026: mean \|p_KM − book no-vig\| ≤ 1.0 pp at each hook rung, and log loss vs the book's no-vig price non-inferior (CI upper bound ≤ +0.001) | Blocked on the same pull |
| A4 Real-ask shadow | Zero-refit on real Kalshi asks: ≥ 100 games and ≥ 15 ET dates. Reliability inside the Wilson rule; closing-line value reported; ask + fee ROI reported, not required positive | 11 game dates of asks exist for Dec 3–25 [V: crack plan `:27`]; the model side was missing until now |
| A5 Certification | Write cells to `research/gamelines_certified_buckets.json` (sport `nfl`, market `SPREAD`, hook, band) with n, hit rate, Wilson bounds, weights hash | After A1–A4 |
| A6 Wiring | Owner approval; `model_prob` populated for spread rows with `p_source = sharp_derived`; combo auditor rejects same-game spread + total | Owner decision |

**Kill switch after wiring:** stop serving a hook cell if, with at least 150 forward legs, the hit rate is below the claimed rate at one-sided p < 0.05, or if the cell's Brier against the Kalshi ask is worse with a CI excluding zero.

**Edge claims are a separate gate.** A hook leg may be labelled "edge" only if ask + fee ROI has a CI lower bound above zero. Detecting a 2 pp edge at an 80c ask takes about 3,100 legs [C: (2.8 × 0.4 / 0.02)²], roughly twelve seasons of in-band hook legs. So edge on these legs is inconclusive by design. They are promoted as certified legs, and that is all.

### 5.3 Track B: NFL props, including role shifts

| Gate | Requirement | Status |
|---|---|---|
| B0 Data and leaks | `01_NFL-01` clean feature build passes its unit tests (`feature_max_week < target_week`, exact-match check, shuffle test). Snap zero-fill and quantile saturation fixed. Role-state table populated with stamps. `INPUTS_CHECK.json` fresh | Queued [V: crack plan §3] |
| B1 Role-shift history | Walk-forward by season on 2020–2026 outcomes: mixture model's log score on starter-out legs beats the own-history model with a game-clustered CI upper bound < 0. Reliability of P(over L) within 5 pp for L ∈ {19.5, 29.5, 39.5, 49.5, 59.5} with n ≥ 100 each. Among claims of 75–90%, hit − claimed ≥ −3 pp with n ≥ 150 | Base rates measured here; model not built |
| B2 Market parity | On Odds API prop closes for 2025 and 2026 (Phase 3): Brier vs book no-vig non-inferior (CI upper bound ≤ +0.002) on F1 and F2; ECE ≤ 0.03; share of legs disagreeing with the market by more than 10 pp below 10% (currently 30%: 1,745 of 5,816 [V]) | Blocked: Phase 3 not started |
| B3 Real-ask shadow | Kalshi prop ladders (captured since Dec 23 [V]): ≥ 100 games and ≥ 15 ET dates, zero refit. Encompassing regression of outcome on logit(ask) and logit(model): model coefficient CI above zero | Cannot complete this season |
| B4 Certification | Per market × side × band cells under the Wilson rule. Role-shift legs certified as their own cells | After B1–B3 |
| B5 Wiring | Owner clears CoS-028; `nfl_props.exclude_all` lifted for certified cells only. Dabble ≥ 80% NO stays KILL until its own cell certifies | Owner decision |

**Timing [C].** Two regular-season weeks and 13 playoff games remain: at most 45 games. B3 needs 100. The 2027 season reaches 100 games in Week 7, so the earliest props promotion is about mid-October 2027. Role-shift cells are slower still: about 22 lead-back-out games a season means a role-shift bucket can never be certified on forward data alone. It has to rest on B1 history and stay capped at 0.80.

### 5.4 Track C: NCAAF game lines

| Gate | Requirement | Status |
|---|---|---|
| C0 Data | 2023–25 finals and closing lines restored; Odds API Phase 2 NCAAF harvested; FCS and bowl flags | Blocked |
| C1 History | College pmf, walk-forward 2023 → 2024, 2023–24 → 2025, 2023–25 → 2026. Same tests as A1 | Not started |
| C2 Real-ask shadow | Two independent looks, as `bowl_shadow_eval.md:53` requires: this bowl season (about 40 games) and 2027 weeks 1–6. Brier no worse than the Kalshi mid in both; no worse in the large-gap slice | Ladder log exists Dec 8–24; **no files for Dec 25–26**, so the logger may have stopped [R] |
| C3 Certification and wiring | As A5–A6 | — |

### 5.5 Track D: NCAAF props, and Track E: PFF features

- **D:** Kalshi lists no NCAAF player-prop series, only team-stat series [R]. The Odds API plan has no NCAAF prop pulls in Phase 3 [R]. With no posted-line history there is nothing to gate against. Status: capture-only for Dabble lines; no promotion path this season or next without a price history.
- **E:** forward capture from now. First test is the dispersion screen after two seasons (§4.4). `route_rate` enters Track B as an input and is judged there.

### 5.6 Sample sizes behind the gates [C]

| Question | Arithmetic | Answer |
|---|---|---|
| Legs to certify an 80% cell when the true rate equals the claim | 1.96 × sqrt(0.16/n) ≤ 0.02 | 1,537 |
| Same, true rate 1 pp above the claim | 1.96 × sqrt(0.81 × 0.19/n) ≤ 0.03 | 657 |
| Same, true rate 2 pp above | ≤ 0.04 | 354 |
| In-band hook legs per NFL season (KM, 75–85%) | 4,142 / 16 | 259: +7.5 133, +3.5 96, −2.5 28, −6.5 2 |
| Forward season as a check on a +7.5 / +3.5 cell | 229 legs, SE 2.6 pp | Detects only a shortfall of about 7 pp or more |

The table explains the structure of Track A: certification comes from the 16-season history, and the forward season is a guardrail against something having broken.

---

## 6. Leak-free walk-forward plan, 2024–2026

### 6.1 Data status

| Dataset | State | Gap |
|---|---|---|
| `data/raw/nfl_games.csv` | 1999–2026, closing spread, total, moneylines from 2006 [V] | Closing only; observed weather, not forecast |
| nflverse weekly stats and snaps | 2020–2026 on the box [V] | Stat-row presence is my proxy for "active" |
| nflverse injuries, depth charts | Downloaded per audit run [V: audit `:35`] | Not archived with capture stamps for past seasons |
| nflverse participation | 2023–2025 used by FBQ-698; the 2026 file returned 404; the play-level cache was deleted [V: crack plan `:23`] | Re-download into a research folder |
| Odds API, NFL | Phase 1 only: 20 events, Dec 15–26 [R: CLA-008 §2.1] | Phase 2 (2024-25, 2025-26, 2026 game lines at open T-96h, T-60, close) and Phase 3 (props and alt ladders, 2025-26 and 2026) planned, not started. Run order is NBA, NFL, NHL, NCAAB, NCAAF, MLB |
| Odds API, NCAAF | Phase 1: 22 events with closes | Phase 2 planned for three seasons with alt spreads and totals at close only; no props planned |
| Odds API alt ladders and props | Pulled with `regions=us` | **No Pinnacle on any ladder or prop.** CLA-008 §6.2 flagged this; one parameter before Phase 3 starts fixes it |
| Kalshi NFL asks | `quote_time_log`: `KXNFLSPREAD` 62,564 rows over 11 game dates, Dec 3–25; prop ladders from Dec 23 [V: crack plan] | Monday props were missing from both stores on Dec 26 [V: audit `:139`] |
| PFF | One snapshot | §4 |

### 6.2 Folds

| Fold | Train through | Test | Purpose |
|---|---|---|---|
| H (history) | Season T−1, expanding from 1999 | Each season 2011…2026 | Margin pmf and certification N. Closing anchors |
| F1 | 2023 season | 2024 season | Decision-time anchors from Odds API; props when available |
| F2 | 2024 season | 2025 season | Same |
| F3a | 2025 season | 2026 through Dec 14 | Same, book prices only |
| F3b | Frozen at F3a | Dec 2026 onward, real Kalshi asks | Zero refit. Confirmatory |

Dec 3–25 Kalshi outcomes have been examined by several studies already. Treat any result on them as screening; the confirmatory window opens at the prereg commit.

### 6.3 Arms and endpoints

| Arm | Game lines | Props |
|---|---|---|
| B0 | Book no-vig price at the rung (where a ladder exists) | Book no-vig price |
| B1 | Smooth normal (N) | Own-history model as served today |
| B2 | Residual engine (R0) | Market-shrunk model, `p = m + 0.23 (p_raw − m)` [R: `calibration_audit_2026-12-08.md`] |
| M1 | K (spread anchor) | Role-state mixture |
| M2 | KM (spread + moneyline) | Mixture + PFF route and unit inputs |
| M3 | KM + isotonic layer | — |

Endpoints, in order: (1) reliability by band, side and hook; (2) log loss and Brier against B0, B1, B2; (3) closing-line value of paper legs; (4) ask + fee ROI. One confirmatory look per prereg.

### 6.4 Football leak catalogue

| # | Leak | Control | Test |
|---|---|---|---|
| LF1 | Closing line used for a T-60 or T-24h decision | Anchor must be the snapshot at or before `decision_ts` | Perturb later snapshots; forecast unchanged |
| LF2 | Inactives used before T-90 | Role inputs carry report stamps; Friday report for Friday decisions | Replay at Friday 4 PM ET must not see Sunday inactives |
| LF3 | Depth chart from after the game week | Latest snapshot ≤ decision | Assert snapshot date |
| LF4 | Same-game usage in features (the `fs_nfl_contracts_features.parquet` bug: unshifted `snap_pct`, `target_share`, `wopr`; `route_proxy_prior` built from same-game snaps) [V: crack plan §2] | Allow-list of lagged columns only | `feature_max_week < target_week`; exact-match check against same-game stats; shuffle test |
| LF5 | "Who led the backfield" used to pick the beneficiary | Beneficiary chosen from trailing data among actives, as in §3.2 | The post-hoc rows in §3.2 are labelled and never used as features |
| LF6 | PFF season-to-date used for earlier games | PF1–PF5 | Assert `captured_at < kickoff` |
| LF7 | Spread sign. Three conventions are live: nflverse (positive = home favoured), ESPN home handicap (negative = favoured), and the checklist's team handicap. FBQ-702 was mislabelled this way [R: CLA-004 §2.1] | One typed `Spread(home_fav_positive)` object; label-sanity gate | Canary with flipped sign must fail |
| LF8 | Starter QB taken from `nfl_games.csv`, which records who actually started; the Week 16 file still listed MIA McCord while the coach had named Willis [V: audit `:75`] | Timestamped starter announcements; `unknown` when absent | Rows without a stamp are rejected |
| LF9 | Only games Kalshi listed are scored | Report coverage; analyse all games on book prices in parallel | Coverage table per fold |
| LF10 | Stale weekly inputs silently zero-filled | Freshness gate; missing stays missing | Fixture with a missing week must abstain |
| LF11 | Observed weather used as a forecast | Forecast vintage with issue time | Reject rows without issue time |
| LF12 | Thresholds or model form chosen after seeing test results (this report's own K revision is an example) | Spec hash before scoring; look ledger | Scoring refuses without both |
| LF13 | Partial-game props stored as full-game (the DraftKings 48.5-yard "passing" lines priced near even) [V: audit `:177`] | Market-key allow-list; reject a player-market with three lines all near 50% | Fixture from the Dec 26 capture |

### 6.5 Point-in-time tables to add [H]

```
role_state      player_id, team, game_id, decision_ts, status, practice, depth_rank, trailing_usage,
                led_in_last_absence, role_probs{...}, inputs_sha, available_ts
starter_events  team, game_id, position_group, player_out_id, kind{out|doubtful|ir|return|qb_change},
                source, source_ts, received_ts
margin_pmf      game_id, decision_ts, anchor_book, spread, p_ml, total, weights_hash, mu, a, pmf_sha
rung_price      game_id, decision_ts, team, handicap, p_win, p_push, p_source, hook_value, bucket_id
pff_snapshot    dataset, player_id, metric, value, player_game_count, captured_at, content_sha256
```

All are append-only parquet in a research folder, queried with in-memory DuckDB, following CLA-006 §3. No new database files.

---

## 7. Task cards

IDs are provisional (`C12-`). Every item is additive, read-only on live stores, seeded, and unit-tested.

| Pri | ID | Tier | Size | Deliverable | Acceptance |
|---|---|---|---|---|---|
| P0 | C12-01 | Freebuff | M | Re-run §2.4 in Python from a frozen spec: N, R0 (production window), K, KM, and the full two-anchor solve using spread prices | Reproduces this report's N and KM rung means within 0.3 pp; prereg hash precedes scoring; label-sanity gate output attached |
| P0 | C12-02 | Freebuff | S | Out-of-time isotonic layer by band × side on walk-forward KM predictions | 80–85 and 85–90 bands within 1 pp out of sample; log loss not worse |
| P0 | C12-03 | OpenCode | M | `margin_pmf` library: fit, solve, win/push/loss per rung, `hook_value`; YES/NO contract mapper | Fixtures: s = 3 push ≈ 9%; both-side probabilities sum to 1; sign canary fails |
| P0 | C12-04 | Owner | S | Decisions in §8, items 1–4 | Written answers |
| P1 | C12-05 | Freebuff | M | Paper `model_prob` for `KXNFLSPREAD` on the Dec 3–25 quote log and forward; reliability, CLV, ask + fee ROI | Gate A4 report; no claim of edge without the ROI interval |
| P1 | C12-06 | OpenCode | M | `starter_events` and `role_state` builders from nflverse injuries, depth charts, weekly stats | Leak tests LF2, LF3, LF5; Week 15–16 2026 replay flags Tucker, B. Robinson, Sanders, Sampson, Watkins as `role_shift` |
| P1 | C12-07 | Freebuff | L | Role-state mixture for RB rushing yards, then WR/TE, then QB; walk-forward 2020–2026 | Gate B1; reproduces §3.2 and §3.3 base rates within sampling error first |
| P1 | C12-08 | OpenCode | S | Runtime fixes as a patch for review, not applied: 999 quantiles, serve cap on the quantile path, no zero-fill for missing snaps | Fixtures: saturated yardage probability is refused; missing snap week abstains |
| P1 | C12-09 | Data Guardian | S | Weekly PFF capture (Tuesday and Saturday); request scheme-split and prior-season exports; confirm terms | Two consecutive snapshots difference cleanly; negative differences logged |
| P2 | C12-10 | Freebuff | M | After Odds API NFL Phase 2/3: gates A2, A3, B2 | Per-rung parity table; disagreement share |
| P2 | C12-11 | Freebuff | M | College pmf after the archive restore: gate C1 | Weights for 3, 7, 10, 14, 17, 21, 24, 28; spread-dependent σ |
| P2 | C12-12 | Freebuff | M | Joint (margin, total) score-pair grid | Marginals reproduce KM and the total pmf; same-game pair log loss beats independence |
| P3 | C12-13 | Freebuff | L | PFF dispersion screen (2027–28) | §4.4 power statement in the prereg |

**Do not duplicate:** `01_NFL-01` through `01_NFL-05` (queued; NFL-04 already returned NO EDGE on 33 games), IDEA-101, Market Scout H12, IDEA-106 (CFB team-total key numbers).

---

## 8. Decisions needed

| # | Decision | Why now |
|---|---|---|
| 1 | Approve KM as the **paper** `model_prob` source for `KXNFLSPREAD`, labelled `sharp_derived` | Spread rows currently have no model probability at all; nothing can be certified without one |
| 2 | Add `eu` to the region list for football alt-ladder and prop pulls before NFL Phase 3 begins | Without it there is no Pinnacle anchor on any ladder. CLA-008 estimated the retrofit at up to about 0.6M credits if done afterwards |
| 3 | Restore the 2023–25 CFB archive to `data/raw/cfb` | Every NCAAF gate is blocked on it |
| 4 | PFF: confirm automated export is within terms; ask whether scheme (man/zone) and prior-season tables are exportable; approve twice-weekly capture | Each uncaptured week is unrecoverable; man/zone has no other 2026 source |
| 5 | Policy: may a certified hook leg with no price edge go on a ticket? | CoS-051 and §5.2 both say these are calibrated legs, not edge legs. The blueprint's Layer 4 requires edge; Blaine's rule 8 asks for 80% calibrated legs. The two need reconciling for this leg type |
| 6 | Policy: confirm that role-shift legs are abstain-or-market-anchored, never model-edge | §3.5 |

**Items to pass to other bots.** The bowl ladder logger wrote nothing after Dec 24 14:33 PT and may have stopped [R]. Monday NFL props were absent from both stores on Dec 26 [V]. DraftKings partial-game props appear to be stored as full-game lines [V]. These are Data Guardian's.

---

## 9. What I did not verify

- **No Python or DuckDB ran.** All [M] numbers are from `jq`. The erf used in the normal is a five-term approximation (error below 1.5e-7). Game-clustered intervals are analytic (mean ± 1.96 SE over per-game sums), not bootstrapped.
- **No parquet was read.** Everything about the Odds API dataset is from its manifest, logs and CLA-008.
- **Repo studies marked [R] were read by sub-agents**, which reported file and line; I re-opened only the items marked [V]. The digest of prior findings said of itself that its numbers were quoted from reading notes without a second pass. Check a cited line before relying on it.
- **The K specification was revised once after a first out-of-sample look** (§0). KM was specified after seeing K's residuals. Neither has a preregistered forward test yet.
- **KM in the backtest is the simplified form** (centre fixed at the spread, favourite-side factor from the moneyline). The full two-anchor solve in §2.7 is untested.
- **Engine E is R0-style, not R0.** It uses an expanding window from 1999; production uses eight prior seasons plus the season to date.
- **Role-shift samples are small where it matters most:** 26 second-straight absences, 14 Tucker-profile cases. "Out" is inferred from a missing stat row. The beneficiary is chosen among backs who recorded a stat that game, which is slightly more than is known at T-90.
- **QB class B1 mixes pregame-known changes with in-game replacements and rest games.**
- **The CFB table is one partial season, in sample for σ.**
- **No Kalshi price entered any measurement here.** Every statement about Kalshi pricing is [R].
- **PFF row counts and the NFL-only statement are [R]; the column lists are [V].** Vendor terms and available exports are [U].
- I did not read `CLA-002` or `CLA-003` in full, the `idea_invention` log, or `MASTER_FINDINGS.md` beyond the cited sections.

---

## Appendix A. Hook hit rates by closing spread, 2015–2026 only [M]

Percent; n = 3,256.

| Closing spread | n | Fav −6.5 | Fav −2.5 | Fav +3.5 | Fav +7.5 | Dog +3.5 | Dog +7.5 | P(fav by 3) | P(fav by 7) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 206 | 31.6 | 46.1 | 61.7 | 74.3 | 61.2 | 74.8 | 7.3 | 6.3 |
| 1.5–2 | 202 | 26.2 | 49.0 | 68.3 | 78.7 | 62.9 | 78.7 | 11.9 | 5.0 |
| 2.5 | 336 | 31.0 | 47.3 | 64.9 | 78.3 | 59.8 | 74.1 | 7.1 | 5.1 |
| 3 | 472 | 35.0 | 54.7 | 72.0 | 83.9 | 55.5 | 70.3 | 10.2 | 5.3 |
| 3.5 | 340 | 36.8 | 59.4 | 78.2 | 86.8 | 50.3 | 67.9 | 9.7 | 4.7 |
| 4–5 | 324 | 40.4 | 59.6 | 75.6 | 88.0 | 51.2 | 64.5 | 10.8 | 4.9 |
| 5.5–6 | 299 | 44.1 | 62.2 | 79.6 | 88.3 | 45.5 | 61.5 | 7.7 | 5.7 |
| 6.5 | 156 | 51.9 | 72.4 | 86.5 | 92.3 | 34.0 | 53.8 | 6.4 | 5.8 |
| 7 | 183 | 53.0 | 69.4 | 85.2 | 91.3 | 37.7 | 54.6 | 7.1 | 7.7 |
| 7.5 | 172 | 52.9 | 69.2 | 84.3 | 93.0 | 35.5 | 55.2 | 4.7 | 8.1 |
| 8–9 | 117 | 57.3 | 69.2 | 82.9 | 91.5 | 34.2 | 50.4 | 3.4 | 7.7 |
| 9.5–10 | 139 | 59.0 | 77.0 | 90.6 | 95.0 | 34.5 | 46.8 | 11.5 | 5.8 |
| 10.5–11.5 | 111 | 59.5 | 76.6 | 86.5 | 92.8 | 31.5 | 45.0 | 8.1 | 4.5 |
| 12–13 | 60 | 78.3 | 86.7 | 95.0 | 96.7 | 15.0 | 23.3 | 1.7 | 1.7 |
| 13.5–14.5 | 87 | 67.8 | 85.1 | 93.1 | 94.3 | 26.4 | 39.1 | 11.5 | 6.9 |
| 15+ | 48 | 79.2 | 93.8 | 97.9 | 97.9 | 8.3 | 20.8 | 2.1 | 0.0 |

## Appendix B. KM out-of-sample hook map by closing spread [M]

Mean claimed against realised, 2011–2026. Favourite side only; N is the fitted normal.

| Hook | Closing spread | n | N | KM | Hit |
|---|---|---:|---:|---:|---:|
| +7.5 | 0–1 | 333 | 73.4 | 77.3 | 75.1 |
| +7.5 | 1.5–2.5 | 643 | 76.6 | 79.8 | 79.0 |
| +7.5 | 3–3.5 | 1,074 | 78.8 | 82.9 | 84.0 |
| +7.5 | 4–6 | 810 | 82.6 | 86.6 | 88.4 |
| +7.5 | 6.5–7.5 | 691 | 86.2 | 89.8 | 91.3 |
| +3.5 | 3–3.5 | 1,074 | 69.3 | 72.1 | 73.8 |
| +3.5 | 4–6 | 810 | 74.0 | 77.3 | 78.1 |
| +3.5 | 6.5–7.5 | 691 | 78.7 | 82.0 | 85.1 |
| +3.5 | 8–10 | 367 | 83.2 | 85.8 | 85.8 |
| +3.5 | 10.5–13.5 | 274 | 87.5 | 89.2 | 90.5 |
| −2.5 | 6.5–7.5 | 691 | 63.8 | 69.2 | 70.8 |
| −2.5 | 8–10 | 367 | 69.9 | 74.4 | 72.8 |
| −2.5 | 10.5–13.5 | 274 | 76.1 | 79.5 | 82.1 |
| −2.5 | 14+ | 131 | 83.9 | 85.7 | 91.6 |
| −6.5 | 8–10 | 367 | 58.9 | 57.1 | 57.8 |
| −6.5 | 10.5–13.5 | 274 | 66.2 | 63.6 | 66.1 |
| −6.5 | 14+ | 131 | 75.7 | 72.4 | 75.6 |

## Appendix C. Reproduction

Programs and exact shell pipelines: `research/claude_architect/reports/CLA-012_scripts/README.md`.

| Script | Produces |
|---|---|
| `k01_margin_pmf.jq` | §2.1, §2.2, Appendix A |
| `k03_walkforward.jq` | §2.4 for N, E and K |
| `k04_walkforward_twopiece.jq` | The two-piece scale null result |
| `k05_walkforward_ml_anchor.jq` | §2.4 for KM, Appendix B |
| `k06_pricing_sheet.jq` | §2.3 weights, §2.5 |
| `r01_rb1_out.jq`, `r02_rb1_out_lead.jq` | §3.2 |
| `r03_qb_change.jq` | §3.3 |
| `c01_cfb_margin.jq` | §2.8 |
