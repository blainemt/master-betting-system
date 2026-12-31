# CLA-917 — Walk-Forward Validation: Arena official-scorer SOG bias (NHL-03), pass 4

Worker 5, 2026-12-30. Research only. Nothing was placed, no production file was edited, no database was opened, no RFQ was created, and no result dated 2026-12-27 or later was read.

This is the seventh brief on catalog row NHL-03 (`research/discovery/niche_micro_stats_catalog.md:73`) and the second walk-forward one. It does not repeat CLA-151, 241, 336, 430, 522 or 615. Those passes asked whether a rink factor **estimated from shot totals** helps a leg. This pass asks a different and stricter question: **is there any rink-level structure left in the production forecast's own errors**, however the factor is estimated?

## 1. Verdict

**Reject. Close the family for leg pricing and leg selection. Keep the existing logged shadow columns and add one cheap monitor.**

| Use | New evidence in this pass | Decision |
|---|---|---|
| Protected YES floors (1+ SOG, production 90%+) | Rink offset learned from prior forecast errors: Brier −0.000038 ± 0.000043 on 188 unseen floors (z −0.9); pooled with November, z −0.25. Between-rink spread of floor errors is no larger than chance (χ² 27.7 on 31 df). | **Reject** |
| Floors at 85–90% | Brier +0.000015 ± 0.000084 (worse) on 311 unseen legs | **Reject** |
| NO ceilings, first rung at 90–95% | Brier −0.000005 ± 0.000021 on 1,508 unseen legs; "high" rinks hit 89.5% vs 91.3% in "low" (z −0.8). November showed −4.6 points; December did not repeat it. | **Reject** (shadow only, as before) |
| NO ceilings at 95%+ | Brier **worse** by 0.000032 ± 0.000013 (z +2.5) on 898 unseen legs | **Reject** |
| Shared-recorder signature | A scorer inflates both benches. Visitors' and home skaters' forecast errors at the same rink correlate −0.26; the two-sided home-minus-road test gives +0.06 ± 0.18. | **No signature** |
| Persistence | October–November rink error → December rink error: r = +0.02 (32 rinks). The reopen gate set by CLA-615 was 0.4. | **Gate not met** |
| Points legs (the only NHL Kalshi market we track) | One cell at z −2.3 (50–60% YES legs, December) that is flat in November; pooled z −1.7. Not a 90%+ class, not a scorer mechanism. | **Shadow lead only** |
| Tail-total boosters, Dabble 16, combo efficiency | No rink term can move them (section 5) | **No change** |

Stake impact: $0. No leg, rung, stake, ticket or slip changes.

Three numbers carry the verdict:

1. **Size.** A 1% rink shift in shots moves a 90%+ floor by 0.19 points and a first-rung NO ceiling by 0.19 points (measured on the December legs). As-of rink offsets never exceeded ±1.5%.
2. **Evidence.** After the production forecast, the between-rink spread of shot errors with both benches pooled is 4.3%, against 4.65% expected from sampling alone. The estimated true spread is zero, with a 95% upper bound of about 2.2%.
3. **Power.** Even if a 1% rink effect were real and known exactly, a forward t-statistic of 3.0 on realized hit rate needs about 51,000 legs per arm. That is at least 7 seasons of ceilings and about 80 seasons of protected floors.

## 2. What is new in this pass

| Earlier passes | This pass |
|---|---|
| Rink factor built from both-team SOG totals, three seasons, shrunk (CLA-151/241) | Rink offset built **directly from the production forecast's errors** on earlier dates. No shot-total model in between. |
| Asked "does our factor help?" | Asks "is there anything a rink term could explain?" — an omnibus variance test with a stated upper bound |
| Host rink vs own rink split (CLA-241) | **Shared-recorder test**: visitors' error at the rink against the home team's home-minus-road error. Only a recorder (or pace) moves both benches the same way. |
| Thirds of the season by rink bucket (CLA-336) | Expanding-window offsets, train window (November) picks the shrinkage, December scored once |
| No team control | **Team offset as a positive control**: the same estimator keyed on team instead of rink |
| Points legs against the SOG factor (CLA-151) | Points legs against a rink offset built from **points** forecast errors |
| "Shadow until forward criteria met" | **Power arithmetic** for those criteria: they cannot be met in any practical time |

The three-season goalie logs that CLA-151 and CLA-241 used are no longer on disk in a readable form (`research/nhl/goalie_features_cache` now holds only `.pkl` files, and the CLA-151/241/336 extracts were removed). Season-to-season persistence could therefore not be recomputed here; CLA-151's values (0.13 and 0.09) stand.

## 3. Data and method

All numbers were computed with inline `jq`. `python3` needs approval in this runner, so the prototype in section 6.3 was written but **not executed**.

| Source | Content | Rows used |
|---|---|---|
| `data/predictions/nhl_2026-*.json` | Production SOG and points distributions per skater (`nhl-p0-cv-selected`), 50 slates, Oct 21–Dec 26 | 18,871 forecast rows |
| `data/raw/nhl_box/*.json` | League box scores, games dated before 2026-12-27 only | 492 games, 17,712 skater rows |
| Joined panel (`sk917.jsonl`) | Forecast + outcome, keyed on league game id and player id | 13,220 skater-games in 371 games |
| Strictly pre-game rows | Forecast generation stamp earlier than puck drop | 8,868 (8,832 after neutral sites) |

Rules applied:

- **Holdout.** Box files are filtered with `gameDate < "2026-12-27"` before anything else. `data/raw/nhl_box` holds files past that date; none was read into a statistic.
- **Leak guard.** A leg is scored only when its forecast was generated before puck drop (`pre`). When a slate has a re-run, the latest pre-game version is used.
- **Neutral sites.** Five 2026-27 games (ids 2026020182, 2026020309, 2026020321, 2026020560, 2026020577) are excluded from estimation and scoring.
- **As-of offsets.** Everything attached to a game on date *d* uses only games dated before *d*. Same-date games never inform each other.
- **Windows.** Burn-in Oct 21–31. Train Nov 1–30 (133 games). Test Dec 1–26 (75 games). The shrinkage constant is chosen on train and December is scored once.
- **Errors.** Standard errors on Brier differences are clustered by game.

### 3.1 Definitions

For skater-game *i* with production mean `m_i` and realized shots `y_i`:

```
rho(d)      = sum(y) / sum(m) over all skater-games before d          league level, as-of
S_r(d)      = (sum y, sum m) over skater-games at rink r before d     r = home team code
phi_r(d;K)  = (Sy - rho*Sm) / (rho*Sm + K)                            shrunk rink offset
lambda_i    = rho * (1 + phi_r)                                       mean multiplier
pmf'_i(k)  ∝ pmf_i(k) * lambda_i^k                                    exponential tilt, renormalized
```

The tilt is exact for a Poisson and close for the production shape: a 1% tilt moves the mean by 0.92%. `K` is in expected shots; under an empirical-Bayes reading `K = 1/τ²`, so K = 2,500 corresponds to a true rink SD of 2% and K = 10,000 to 1%.

Variants scored:

| Code | Offset | Purpose |
|---|---|---|
| B0 | none (`lambda = 1`) | Production as shipped |
| B1 | league level only (`lambda = rho`) | Reference for every rink variant, so the rink term gets no credit for fixing the overall level |
| RA-K | rink, both benches | The arena idea |
| RV-K | rink, estimated from visitors only | Free of the home team's own forecast error |
| TA-K | skater's team, all venues | Positive control: can the estimator find any group effect? |
| TV-K | TA × RV | Rink beyond team |

K ∈ {1,000, 2,500, 5,000, 10,000}. Leg classes are fixed by the production distribution, so every variant is scored on the same legs:

| Class | Definition | Standing-rule twin |
|---|---|---|
| F90 | YES 1+ SOG with production P ≥ 0.90 | Protected star floor |
| F85 | YES 1+ SOG with 0.85 ≤ P < 0.90 | Near-floor |
| C90 | NO on the first rung k ∈ 2..5 whose NO probability is ≥ 0.90, when that value is below 0.95 | First-rung NO ceiling |
| C95 | Same rung, NO probability ≥ 0.95 | Deep NO ceiling |
| ALL | YES on k = 1, 2, 3, 4 for every skater-game | Whole distribution |

## 4. Results

### 4.1 Is there rink-level structure in the forecast's errors?

Shot-count errors, all 13,112 non-neutral skater-games. For each rink, `excess = sum(y)/sum(m) − league ratio`. The sampling variance of each rink's excess is estimated from its game-to-game scatter.

| Group at the rink | Rinks | SD of excess | Sampling SD | χ² (31 df) | approx. p | True SD estimate |
|---|---|---|---|---|---|---|
| Visiting skaters | 32 | 7.4% | 6.5% | 46.5 | 0.04 | 3.5% |
| Home skaters | 32 | 6.6% | 6.9% | 34.5 | 0.30 | 0 |
| The home team's skaters on the road | 32 | 6.9% | 7.0% | 35.1 | 0.28 | 0 |
| **Both benches at the rink** | 32 | **4.3%** | **4.65%** | **29.0** | 0.57 | **0** (95% upper bound ≈ 2.2%) |

The row that matters for an arena scorer is the last one. A scorer counts for both teams, so pooling the benches doubles the sample and keeps the signal. The pooled spread is **smaller** than sampling noise. The upper bound of 2.2% agrees with CLA-615's bound of 2.3%, reached there by a different route (raw totals against team means).

Visitors alone show a little more spread than chance (p ≈ 0.04, one of four looks). Section 4.2 shows it is not a recorder.

### 4.2 Shared-recorder signature

If the rink's scorer is generous, visitors and home skaters both beat their forecasts there. Across the 32 rinks:

| Correlation | Value | Reading |
|---|---|---|
| Visitors' excess at rink *r* vs home skaters' excess at rink *r* | **−0.26** | Opposite benches move opposite ways |
| Visitors' excess at *r* vs (home team's excess at home − on the road) | −0.25 | Same |
| Two-sided test: (opponents' excess vs team *r* at *r* − elsewhere) vs (team *r* at home − on road) | **+0.06** | No shared component (SE 0.18) |
| Visitors' excess at *r* vs hosts' excess when *r* visits | +0.13 | Weak "defence travels with the team" |

The honest limit of this test: with a true recorder SD of 2% the expected correlation is only about +0.08, so −0.26 ± 0.18 is evidence against, not proof. What it does settle is the reading of single-season "low rinks". CLA-151 listed Winnipeg (−13.8%) and Seattle (−10.8%) as the lowest-count rinks of 2026-27. Against the production forecast they split like this:

| Rink | Home skaters | Visitors | 
|---|---|---|
| Winnipeg | −16.1% | +5.4% |
| Seattle | −7.4% | +7.7% |
| Ottawa | −1.8% | −11.1% |
| St. Louis | −8.8% | +14.2% |
| Detroit | +3.1% | −13.4% |

Each visitor figure has a standard error of 5–10 points. A single recorder cannot push the two benches in opposite directions. These are team shot-share effects at home, and the next section shows they do not last.

### 4.3 Persistence, early to late

Rink estimates from Oct 21–Nov 30 (243 games) against Dec 1–26 (125 games), 32 rinks, SE of each correlation ≈ 0.18:

| Estimator | Early → late r |
|---|---|
| Shared rink estimate (mean of the two home-minus-road differences) | **+0.02** |
| Visitors' excess at the rink | +0.18 |
| Opponents' home-minus-road difference | −0.01 |
| Home team's home-minus-road difference | −0.01 |
| Team defence (opponents' excess, all venues) | +0.06 |
| Team offence (own excess, all venues) | −0.33 |

Nothing persists. The team-offence figure is negative: a team that beat its forecasts early fell short later, which is what a forecast that updates on recent games should do. The reopen gate CLA-615 set (persistence ≥ 0.4) is not approached by any estimator.

### 4.4 Walk-forward leg scoring

**Train window (Nov 1–30), choice of shrinkage.** Brier difference against B1 on all rungs (18,944 legs), in units of 0.00001:

| K | RA (rink) | RV (visitors) | TA (team) |
|---|---|---|---|
| 1,000 | +10.0 ± 4.3 | +3.6 ± 3.6 | +5.7 ± 4.2 |
| 2,500 | +3.9 ± 1.9 | +1.2 ± 1.5 | +2.0 ± 1.9 |
| 5,000 | +1.9 ± 1.0 | +0.5 ± 0.8 | +0.9 ± 1.0 |
| 10,000 | +0.9 ± 0.5 | +0.3 ± 0.4 | +0.4 ± 0.5 |

Every rink variant is worse than no rink term, and the damage shrinks toward zero as K grows. **The pre-set rule (lowest train Brier on all rungs) selects B1: no rink term.** By the walk-forward protocol the December result is therefore "no change". The December figures for every K are shown below for information and are counted in the ledger.

**Test window (Dec 1–26, 75 games, strictly pre-game legs).** Brier difference against B1, units of 0.00001; negative is better.

| Class | Legs | Hit rate | Mean P (B0 / B1) | Brier B1 | RA-1000 | RA-2500 | RV-2500 | TA-2500 |
|---|---|---|---|---|---|---|---|---|
| F90 protected floors | 188 | 93.09% | 92.57 / 93.12 | 0.06360 | −7.5 ± 8.7 | −3.8 ± 4.3 | −1.3 ± 3.1 | 0.0 ± 11.7 |
| F85 | 311 | 88.42% | 87.44 / 88.18 | 0.10245 | +3.6 ± 16.7 | +1.5 ± 8.4 | +2.7 ± 7.5 | −3.6 ± 7.7 |
| C90 NO ceilings | 1,508 | 91.18% | 92.65 / 92.06 | 0.08046 | −0.3 ± 4.1 | −0.5 ± 2.1 | −1.9 ± 2.0 | +4.8 ± 2.9 |
| C95 NO ceilings | 898 | 95.88% | 96.11 / 95.76 | 0.03948 | **+6.5 ± 2.6** | **+3.2 ± 1.3** | +1.6 ± 1.4 | +2.1 ± 1.3 |
| ALL rungs | 10,712 | 37.03% | 35.29 / 36.26 | 0.15596 | −1.3 ± 7.7 | −1.6 ± 3.9 | +1.0 ± 3.3 | +1.2 ± 4.8 |

Same classes on the train window, for comparison:

| Class | Legs | Hit rate | Mean P (B0 / B1) | RA-1000 | RA-2500 | RV-2500 | TA-2500 |
|---|---|---|---|---|---|---|---|
| F90 | 448 | 93.53% | 92.91 / 94.15 | +2.4 ± 4.8 | +0.9 ± 2.1 | −1.0 ± 1.4 | +2.7 ± 1.5 |
| F85 | 564 | 86.88% | 87.36 / 89.10 | +10.8 ± 9.0 | +4.5 ± 4.0 | +1.4 ± 3.1 | +5.1 ± 3.5 |
| C90 | 2,678 | 92.35% | 92.59 / 91.05 | −3.0 ± 2.7 | −1.6 ± 1.2 | −0.5 ± 1.0 | +0.8 ± 1.3 |
| C95 | 1,467 | 95.84% | 96.10 / 95.20 | −2.0 ± 1.7 | −0.9 ± 0.8 | −1.3 ± 0.7 | +2.0 ± 0.8 |

Reading:

- **No class improves at |z| ≥ 2 in December.** The one cell beyond 2 is C95 under the rink tilt, and it is in the wrong direction (z +2.5).
- **Class-specific selection does not rescue it.** Had ceilings been used to pick the variant, November favours RV-1000 on C95 (−2.9 ± 1.6); in December that variant is +3.7 ± 2.9, worse.
- **Pooled November + December** (approximate, windows treated as independent): F90 under RA-2500 −0.5 ± 2.0 (z −0.25); C90 −1.2 ± 1.1 (z −1.1); C95 +0.7 ± 0.7 (z +0.9); all ceilings −0.5 ± 0.7.
- The C90 figure, −0.000012 ± 0.000011, is the same size and sign as CLA-151's NO-ceiling shadow lead (−0.000011). It is consistent across two estimators and worth 0.015% of the Brier score. It is a real candidate for "true but useless".
- **The team control fails too.** A team-level offset built the same way does not help any class and hurts ceilings. The production forecast leaves no persistent group-level error at team or rink level for an offset to find.

### 4.5 Rink buckets: realized hit rate

Buckets use the as-of rink offset at K = 2,500: `hi` ≥ +0.5%, `lo` ≤ −0.5%. The hypothesis says floors hit more and NO ceilings hit less in `hi` rinks.

| Window | Class | hi: n, hit | mid: n, hit | lo: n, hit | hi − lo | Direction |
|---|---|---|---|---|---|---|
| Nov | F90 | 89, 91.0% | 287, 94.8% | 72, 91.7% | −0.7 | wrong |
| Dec | F90 | 41, 100% | 98, 90.8% | 49, 91.8% | +8.2 | right (exact one-sided p 0.08) |
| Nov | F85 | 104, 84.6% | 349, 87.7% | 111, 86.5% | −1.9 | wrong |
| Dec | F85 | 73, 89.0% | 148, 87.2% | 90, 90.0% | −1.0 | wrong |
| Nov | C90 | 444, 90.1% | 1,768, 92.3% | 466, 94.6% | −4.6 | right (z ≈ −2.4 after clustering) |
| Dec | C90 | 304, 89.5% | 769, 91.8% | 435, 91.3% | −1.8 | right (z −0.8) |
| Nov | C95 | 299, 95.0% | 917, 95.7% | 251, 97.2% | −2.2 | right |
| Dec | C95 | 208, 97.1% | 416, 96.2% | 274, 94.5% | +2.6 | wrong |
| Nov | all ceilings | 743, 92.1% | | 717, 95.5% | −3.5 | right |
| **Dec** | **all ceilings** | 512, 92.6% | | 709, 92.5% | **+0.1** | none |

November looked like a ceiling effect. December, scored after the buckets were fixed, shows none. Of eight class-window cells, four go the hypothesised way and four go against it.

### 4.6 Membership of the 90% set

How many 1+ SOG legs cross the 0.90 line because of the rink term (reference set under B1):

| Window | Variant | 90%+ set | Added by rink (hit) | Removed by rink (hit) |
|---|---|---|---|---|
| Dec | RA-2500 | 228 legs, 91.7% | 1 (1/1) | 8 (7/8) |
| Dec | RA-1000 | 228 | 5 (5/5) | 14 (13/14) |
| Dec | RV-2500 | 228 | 2 (2/2) | 8 (7/8) |
| Nov | RA-2500 | 633 legs, 92.3% | 1 (1/1) | 6 (6/6) |
| Nov | RA-1000 | 633 | 8 (5/8) | 14 (12/14) |

The rink term changes 1–4% of the set, and the legs it removes hit at 86–100%. It is not a selector.

### 4.7 Calibration of the 90%+ classes

Not a rink result, but the brief asks for it and it frames the size of everything above. Production probability (B0) bands:

| Window | Kind | Band | Legs | Hit | Mean P | Gap |
|---|---|---|---|---|---|---|
| Dec | Floor | 85–90 | 311 | 88.4% | 87.4% | +1.0 |
| Dec | Floor | 90–92.5 | 99 | 89.9% | 91.2% | −1.3 |
| Dec | Floor | 92.5–95 | 65 | 95.4% | 93.6% | +1.8 |
| Dec | Floor | 95–97.5 | 24 | 100% | 95.5% | +4.5 |
| Dec | Ceiling | 90–92.5 | 686 | 90.4% | 91.3% | −0.9 |
| Dec | Ceiling | 92.5–95 | 822 | 91.8% | 93.8% | −1.9 |
| Dec | Ceiling | 95–97.5 | 874 | 95.9% | 96.1% | −0.2 |
| Dec | Ceiling | 97.5+ | 24 | 95.8% | 97.9% | −2.0 |
| Nov | Floor | 85–90 | 564 | 86.9% | 87.4% | −0.5 |
| Nov | Floor | 90–92.5 | 223 | 91.5% | 91.2% | +0.3 |
| Nov | Floor | 92.5–95 | 130 | 94.6% | 93.7% | +0.9 |
| Nov | Floor | 95–97.5 | 95 | 96.8% | 95.9% | +0.9 |
| Nov | Ceiling | 90–92.5 | 1,259 | 90.2% | 91.3% | −1.0 |
| Nov | Ceiling | 92.5–95 | 1,419 | 94.2% | 93.8% | +0.4 |
| Nov | Ceiling | 95–97.5 | 1,438 | 95.8% | 96.1% | −0.3 |
| Nov | Ceiling | 97.5+ | 29 | 100% | 97.8% | +2.2 |

Whole panel, Oct 21–Dec 26, strictly pre-game: floors at 90%+ hit **93.8%** against a mean forecast of 92.8% (710 legs); floors at 85%+ hit 90.4% against 89.7% (1,695); first-rung NO ceilings hit **92.9%** against 93.9% (7,862). Floors are slightly conservative. NO ceilings are about one point over-confident, which matches CLA-615 (5.8% Over against 4.2% rated on live ceilings) and is a dispersion issue, not a rink issue. The standing rule against player NO ceiling traps already covers it.

### 4.8 Between-rink spread of leg errors

Binomial variance, with a game design effect. χ² on (rinks − 1) degrees of freedom; 5% critical value 45.0 at 31 df.

| Class | Group | Legs | χ² | Design effect | χ² adjusted | True SD estimate |
|---|---|---|---|---|---|---|
| F90 | Both benches | 710 | 27.7 | 0.83 | 33.4 | 1.0 pt |
| F90 | Visitors | 317 | 34.5 | 0.83 | 41.5 | 3.5 pt |
| F90 | Home | 393 | 20.8 (29 df) | 0.99 | 21.1 | 0 |
| F85+ | Both benches | 1,695 | 48.7 | 0.99 | 49.5 | 3.2 pt |
| F85+ | Visitors | 799 | 48.0 | 0.92 | 52.4 | 4.1 pt |
| F85+ | Home | 896 | 42.9 | 1.11 | 38.7 | 3.1 pt |
| Ceilings | Both benches | 7,862 | 45.9 | 1.11 | 41.4 | 0.7 pt |
| Ceilings | Visitors | 3,974 | 39.0 | 1.15 | 33.8 | 0.2 pt |
| Ceilings | Home | 3,888 | 42.5 | 1.24 | 34.2 | 0 |

Protected floors and ceilings show no between-rink spread beyond chance. The 85%+ floor set shows some (p ≈ 0.02 uncorrected, about 0.18 after correcting for nine looks). It cannot be a shot-volume shift: a 3.2-point SD would need a rink shot effect of about 12%, five times the 2.2% bound in section 4.1. Floors come from a few high-volume skaters per team, so a rink bucket is close to a player bucket. And the walk-forward offset did not help that class in either window. I read it as player clustering.

### 4.9 Points legs

Official scorers also award assists, and `KXNHLPTS` is the only NHL series in `research/forward_tracker/log.jsonl`. The same machinery was run on the production **points** distribution (8,832 pre-game skater-games). The offset is built from points errors at the rink and applied as `P0' = P0^lambda`.

| Window | Class (production P) | Legs | Hit | Mean P (B0) | RA-1000 vs B1 (×0.00001) |
|---|---|---|---|---|---|
| Dec | YES 1+ pt, 50–60% | 279 | 59.5% | 54.5% | **−81.5 ± 34.8** (z −2.3) |
| Nov | YES 1+ pt, 50–60% | 556 | 51.3% | 54.7% | −0.6 ± 16.5 |
| Dec | YES 1+ pt, 60–70% | 95 | 78.9% | 64.0% | +1.6 ± 53.6 |
| Nov | YES 1+ pt, 60–70% | 303 | 70.0% | 63.8% | +15.2 ± 18.6 |
| Dec | YES 1+ pt, 70%+ | 9 | 88.9% | 72.5% | +67.6 ± 55.4 |
| Nov | YES 1+ pt, 70%+ | 49 | 91.8% | 73.1% | −27.7 ± 44.3 |
| Dec | NO point, 80–90% | 432 | 81.9% | 83.6% | +2.1 ± 11.1 |
| Nov | NO point, 80–90% | 873 | 82.6% | 84.1% | +1.4 ± 5.0 |

- One cell reaches z −2.3 (December, 50–60% YES legs: `hi` rinks 73.1% on 104 legs, `lo` rinks 55.3% on 123). The same class in November is flat. Pooled z ≈ −1.7; Bonferroni over five December classes p ≈ 0.10.
- The mechanism is not assist generosity. CLA-151 already measured assists per goal by rink: SD 0.059 against 0.079 expected from sampling. A rink where both teams out-score the points forecast is a high-event home team, which the market total already carries.
- The class is a 50–60% leg. No ticket rule uses it.

**Logged as shadow lead L-917-P; not promoted.** It needs two further unseen months at z ≤ −2 each before anyone spends time on it.

Side observation for the model owner (not a rink finding, no action taken): the production points distribution under-rates top scorers. Legs it rates 60–70% hit 72.1% (287 of 398, about 3.7 SE above); legs it rates 70%+ hit 91.4% (53 of 58). Overall points are under-predicted by 11.1% and shots by 4.4% on pre-game rows. The level drifts (the league-level fix helps December by 0.00031 ± 0.00014 and hurts November by 0.00077 ± 0.00026), so it is not a constant to patch. This is consistent with the standing finding that the market mid, not the box model, is the leg probability.

### 4.10 Sensitivity, ceiling on the gain, and power

Measured on the December legs by tilting each production distribution by 1%:

| Class | Shift in leg probability per 1% rink effect |
|---|---|
| F90 | 0.19 pt |
| F85 | 0.27 pt |
| First-rung NO ceiling | 0.19 pt |

As-of rink offsets at K = 2,500: 5th to 95th percentile −1.1% to +1.0%; extremes −1.5% and +1.5%. So the largest probability move the term ever proposes is about 0.3 points on a protected floor.

**Best possible Brier gain.** If the true rink SD is τ and it were known exactly, the gain is about `(sensitivity × τ)²`:

| True rink SD | Gain on F90 or ceilings | Compare: December SE of the test |
|---|---|---|
| 1.0% (central estimate, from CLA-151 persistence) | 0.0000036 | 0.000043 (F90), 0.000021 (C90) |
| 2.2% (upper bound, section 4.1) | 0.000017 | same |

The whole prize is smaller than one standard error of a month of legs.

**Forward test.** Standing orders require forward t ≥ 3.0. Compare top-quartile and bottom-quartile rinks (2.54 SD apart). With τ = 1% and perfect knowledge, the hit-rate gap is 0.48 points. At p = 0.93 that needs `2 × 0.0651 × 9 / 0.0048² ≈ 51,000` legs per arm.

| Class | Pre-game legs per season (from 50 slates) | Per quartile arm | Seasons to t = 3 |
|---|---|---|---|
| F90 protected floors | about 2,500 | about 640 | about 80 |
| First-rung NO ceilings | about 28,000 | about 7,000 | at least 7 |

With an estimated factor (reliability near 0.3 after three seasons) the gap halves and both figures quadruple. The promotion rule cannot be satisfied.

**The persistence gate.** A full-season rink estimate has sampling SD near 2.5% (CLA-151: 2.6%; this pass, scaled to 41 home games: 2.5%). Season-to-season persistence of 0.4 needs a true SD of about 2.1%. The measured persistence of 0.09–0.13 implies about 1.0%.

## 5. Impact by leg class

| Priority in the brief | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | No Kalshi SOG market exists in the tracker. On the model twin, rink offsets change the hit rate and Brier by nothing measurable; the largest proposed move is 0.3 points. | None. `*PROT` stays mandatory on every YES player prop; the 96c+ rule from earlier briefs is untouched. |
| Right-tail breakouts | A rink effect is a location shift of 1% at most. It adds 0.01–0.02 points to a 4+ SOG tail. | None |
| Independent tail-total and spread boosters | Not re-tested: no new games since CLA-615. A scorer cannot create goals; CLA-151/430/615 found no gradient (rink vs goals r −0.007; boosters 37 of 38). | Keep goalie, xG and referee filters. No rink filter. |
| Dabble 16-leg accuracy | With four SOG legs at 90% on a slip, a 1% rink effect moves the all-16 probability by about 1% of itself (for example 18.5% to 18.7%). No new graded Dabble slips are on disk. | None. Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | The rink never changes a leg's mid or ask; it only reorders candidates by 0.3 points at most. | None |
| Capped ceiling rung | Unchanged: switch to a different player, never to a tighter rung on the same player. The rink term gives no reason to prefer one player's ceiling over another's. | None |
| Pre-bet audit | Do not add a rink gate. | Section 6 monitor only |
| Post-mortem audit | A miss at a "low" or "high" rink is not a cause code. CLA-430: 1 of 118 lost tickets rescued. | Keep the CLA-241 columns as descriptive fields |

## 6. Implementable output

### 6.1 Feature definitions (shadow only)

```
inputs per finished skater-game: game_id, date, home, away, is_home, player_id, sog, forecast_mean, forecast_pmf, pre_game
neutral-site games removed (schedule neutralSite flag, plus the id list in CLA-241_scripts/neutral_sites.json)

league_ratio(d)     = sum(sog) / sum(forecast_mean), games before d
rink_resid_all(d)   = (sum sog, sum mean) at rink r, both benches, games before d
rink_resid_vis(d)   = same, visitors only
phi_all(d)          = (Sy - league_ratio*Sm) / (league_ratio*Sm + 10000)       K fixed at 10,000 (true SD 1%)
phi_vis(d)          = same on visitors
bucket              = "hi" if phi_all >= +0.005, "lo" if <= -0.005, else "mid"
```

K = 10,000 is the only setting whose train-window cost was inside one standard error. No value is applied to a price.

### 6.2 Shadow-output schema `cla917.nhl03.resid.v1`

One row per NHL slate game, written with the pre-game feed; one league row per run.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla917.nhl03.resid.v1` |
| `slate_date`, `game_id`, `home`, `away` | string | Keys |
| `neutral_site` | bool | If true, all rink fields are null |
| `asof_cutoff` | date | Last game date used; must be earlier than `slate_date` |
| `league_ratio` | number | Realized over forecast shots, as-of |
| `n_games_rink` | int | Prior home games at the rink this season |
| `phi_all_k10000`, `phi_vis_k10000` | number | Shrunk rink offsets |
| `bucket` | string | `hi` / `mid` / `lo` |
| `applied` | bool | Always `false` |
| League row: `tau_all`, `chi2_all`, `df`, `corr_bench`, `corr_dd`, `persist_split`, `gate_status` | number / string | The monitor of section 6.4 |

It sits beside CLA-241's `cla241.nhl03.v1` feed and replaces nothing.

### 6.3 Prototype

`CLA-917_scripts/cla917_rink_residual_shadow.py` implements the definitions above, the monitor statistics and the gate. It uses the standard library only, reads JSONL, and writes JSONL. **It has not been run** (`python3` is refused in this runner); the jq passes in `CLA-917_scripts/README.md` are the reference results. Run its `--selftest` in a normal shell before relying on it.

```
for each date d in order:
    for each game on d: emit shadow row from sums held so far      # strictly prior
    then add the day's finished skater-games to the rink and league sums
monthly: recompute tau_all, chi2_all, corr_bench, corr_dd, persist_split; set gate_status
```

### 6.4 Monitor and promotion criteria

The family stays closed. It reopens for a new walk-forward brief only if **all** of these hold on data not used here:

| # | Criterion | Value in this pass |
|---|---|---|
| G1 | Both-bench rink spread: χ² p < 0.01 on a full season and true SD ≥ 2.0% | p 0.57, SD 0 |
| G2 | Shared-recorder correlation (two-sided home-minus-road test) ≥ +0.35 | +0.06 |
| G3 | Persistence, split-season or season-to-season, ≥ 0.4 across 32 rinks | +0.02 (0.09–0.13 across seasons, CLA-151) |
| G4 | A venue we use lists a skater SOG or goalie saves market | None (`KXNHLPTS` only) |

Promotion to any live use would then still need: one pre-registered leg class and one variant; forward t ≥ 3.0 on realized hit rate on single paper contracts; an untouched holdout; the count added to the multiple-testing ledger; and Blaine's sign-off. Section 4.10 shows the forward t cannot be reached for a 1% effect, so G1 (a true SD of 2% or more) is the binding gate.

Recommendation for whoever maintains `hypothesis_families.jsonl`: mark NHL-03 (arena scorer SOG) dead for leg pricing and selection, with G1–G4 as the reopen condition, so replenishment stops queueing it. This brief did not edit that file.

## 7. Multiple-testing ledger (CLA-917)

| Block | Looks |
|---|---|
| SOG walk-forward: 16 offset variants × 5 classes × 2 windows | 160 |
| League-level variant (B0 vs B1) × 5 classes × 2 windows | 10 |
| Count-level omnibus (4 groups) and correlations (4 + 4 + 9) | 21 |
| Leg-level omnibus (3 classes × 3 groups) | 9 |
| Rink-bucket contrasts (4 classes × 2 windows × 2 estimators) | 16 |
| 90% set swaps (4 variants × 2 windows) | 8 |
| Points walk-forward (4 variants × 5 classes × 2 windows) and bucket contrasts (10) | 50 |
| **Total** | **274** |

Promotions: 0. Shadow leads: 1 (L-917-P, points, 50–60% YES legs). On unseen December data, one class reaches |z| ≥ 2 in the helpful direction (the points class, at all three shrinkage settings, which are one test seen three times) and one class reaches |z| ≥ 2 in the harmful direction (C95 SOG ceilings, under every rink setting). One each way is what noise looks like. Running family total across the seven NHL-03 briefs: 0 promotions.

## 8. Limits

- **One partial season.** 371 games with forecasts, 208 in the scored windows, 75 in the unseen window. Three-season shot logs are no longer readable on disk.
- **Rink equals home team.** With 9–15 home games per rink, a rink offset cannot be separated from the home team's form except through the visitor-only and home-minus-road designs, which are noisy (SE 0.18 on every correlation).
- **Model twin, not a market.** There is no SOG price on disk. Every SOG leg here is scored against the production distribution, not against an ask. CLA-336 and CLA-430 cover real Dabble and Kalshi legs.
- **Tilt approximation.** The exponential tilt moves the mean by 0.92% per 1%; the production distribution is slightly over-dispersed (variance about 8% above the mean).
- **Feed mismatch.** Outcomes are league box SOG. CLA-615 found ESPN and the league box differ in 12.7% of games; a venue that settles on another feed would add noise larger than any rink term.
- **Pooled z-values** in section 4.4 treat the two windows and the classes as independent; they are approximate.
- **Strict pre-game filter** drops 4,352 skater-games whose forecast was stamped after puck drop. They are used for estimating offsets (their outcomes are known by the next date) but never scored.
- **Tail totals and Dabble** were not re-tested because no new graded games or slips exist before the sealed date.

## 9. Files

`research/claude_architect/reports/CLA-917_scripts/`:

| File | Rows | Content |
|---|---|---|
| `box917.jsonl`, `boxp917.jsonl` | 17,712 each | Skater box rows (SOG, ice time; points, goals, assists), games before Dec 27 |
| `pred917.jsonl`, `predp917.jsonl` | 18,871 | Production SOG and points forecasts, 50 slates |
| `sk917.jsonl`, `skp917.jsonl` | 13,220 | Joined forecast + outcome with the `pre` flag |
| `wf917.jsonl` | 13,112 | Non-neutral rows with strictly prior rink, visitor, home, team and league sums |
| `legs917.jsonl` | 37,718 | Scored legs, Nov 1–Dec 26 (24,101 train, 13,617 test), with every variant's probability |
| `t1_omnibus_count.json` | | Section 4.1 and 4.2 |
| `t2_shared_recorder.json` | | Sections 4.2 and 4.3 |
| `t3_walkforward.json` | | Section 4.4 |
| `t4_buckets.json` | | Sections 4.5–4.7 |
| `t1b_omnibus_legs.jsonl` | | Section 4.8 |
| `t6_points_walkforward.json` | | Section 4.9 |
| `t5_sensitivity.json` | | Section 4.10 |
| `cla917_rink_residual_shadow.py` | | Prototype, **not executed** |
| `README.md` | | Definitions and the jq programs as run |
