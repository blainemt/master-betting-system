# CLA-509 — Cross-sport transfer: rebound-chance conversion %

**Worker:** Claude Architect, worker 6 · **Written:** 2026-12-28, 00:09–00:45 PT · **Catalog item:** NBA-01 (`research/discovery/niche_micro_stats_catalog.md:55`)
**Status:** research / shadow specification only. Nothing is promoted. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No result for a game on or after Dec 27, 2026 was opened.
**Scripts and extracts:** `research/claude_architect/reports/CLA-509_scripts/` (`README.md` holds every program as run). All computation is inline `jq`; `python3` needs approval in this runner, so the Python in §8 is a prototype that has **not been executed**.

Evidence tags: **[M]** measured in this session from files on disk; **[R]** read from an earlier report; **[U]** not verified.

---

## 0. Verdict

**The idea transfers as a modelling rule, not as an edge.** Rebound-chance conversion says a count is *opportunities × the player's share of them*, and that the opportunities come from the opponent's side. I tested that split in four sports with new data: NCAAB rebounds, NHL goalie saves, NFL tackles and NFL fumble recoveries. I used prior briefs for the NBA (the source sport), NCAAF and MLB. The same three facts recur:

1. **Hot or cold recent conversion never carries forward.** The last-5-game conversion minus the longer level, correlated with the next game's deviation, was −0.016 in the NBA [R: CLA-138], 0.000 in NCAAB, 0.026 for NHL save % and −0.03 for NFL fumble-recovery share (split halves) [M]. Every "hot conversion" model arm lost or tied: NCAAB Brier −0.0003 ± 0.0005, NHL −0.0002 ± 0.0001, NFL **+0.0042 ± 0.0005 (worse)**.
2. **Long-run conversion adds nothing beyond the raw rate where the opportunity is a shared pool (NBA, NCAAB).** It helps only where the "share" is really a role (NFL tackles). NCAAB conversion correlates 0.98 with rebounds per minute (NBA 0.995). On the floor, chances per 40 minutes vary only 6% across players (NBA 5%). Goalie save % adds nothing over the league save % once shot volume is modelled: Brier −0.00009 ± 0.00008. NFL tackle share is a stable role (prior-to-next r = 0.52), and a role × opponent-plays ladder beats the raw tackle average (−0.0013 ± 0.0003, z = −4.3).
3. **What moves leg hit rates is the volume and exit tail, not conversion.** The pre-game NHL shot-volume forecast beats the goalie's raw saves average by Brier −0.0066 ± 0.0011 (z = −6.3, 250 dates). Pulled goalies are 7.5% of starts but 36–39% of the misses on saves floors rated 85%+. In NCAAB and the NFL, every single-distribution ladder (Poisson or normal) was **overconfident at 85%+ by 2.5–9 points**, because minutes and exit risk are missing.

| Sport | Analog | Data on disk | Effect of conversion on leg hit probability | Verdict |
|---|---|---|---|---|
| NBA | the stat itself (rebounds / on-floor chances) | ESPN PBP twin; no tracking [R] | none vs asks (z = 0.23, 835 legs at 0.90+) [R: CLA-138]; 68–80% of placed misses are the in-game conversion draw [R: CLA-417] | **Reject**; keep the post-mortem label |
| NCAAB | identical (pro-rata twin from box) | 2,757 ESPN summaries [M] | decomposed ladder **worse** than raw rate (+0.0025 ± 0.0003); opponent-pool scaling lean −0.0004 ± 0.0002 (z ≈ −2.0) | **Reject**; pool lean → shadow (research only; NCAAB is off live tickets) |
| NHL | saves = shots against × save %; tail totals | 6,448 starter-games 2024–Dec 22 2026 [M] | save % adds 0; shot-volume forecast z = −6.3; pulled-goalie exit is the floor risk; low-save-% goalie pairs lean to Over 7.5 (+4.9 ± 2.3 pp, not monotone, not vs market) | **Reject conversion**; volume and exit flags → shadow |
| NFL | tackles = opponent plays × tackle share; fumble recovery | nflverse weekly 2020–2026 [M] | role share helps (z = −4.3); hot share hurts (z = +7.7); recovery share r = −0.03 (coin flip) | **No Kalshi or Dabble tackle market on our ledgers**; research rule only |
| NCAAF | targets × catch rate; tackles; fumble recovery | 311 ESPN summaries [R: CLA-500] | catch-luck bias +12% / −16% on raw receptions; no placed NCAAF props | **Design only** |
| MLB | K = batters faced × K%; RBI = runners-on PA × conversion | no per-start BF/K table jq-readable; specialist buckets [R] | CSW within a start is nearly all noise [R: CLA-070] | **Design only** (offseason) |

**Decision.** Change no leg probability and add no veto in any sport. Wire two shadow outputs (schema `cla509.oppconv.v1`, §9):

- (a) an **exit-tail lint**. It flags any 85%+ floor whose ladder has no minutes, exit or pulled component.
- (b) a cross-sport **VOLUME / SHARE / CONVERSION_DRAW / EXIT** miss tag for post-mortems. It is the NBA CLA-417 split, carried over to the other sports.

Protected Picks, *PROT on every YES player prop, 16-leg Dabble slips, the switch-player rule and the NCAAB live exclusion are untouched.

---

## 1. Scope, data and leakage controls

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No other sport was touched.

| Source | Content | Used for | Rows |
|---|---|---|---|
| `data/cbb/summaries/*.json` | ESPN NCAAB summaries 2026-27, player boxes (MIN, REB, OREB, DREB) | NCAAB twin (P1–P4) | 61,123 player-games → 8,774 scored |
| `CLA-110_scripts/tg.jsonl` | NHL team-game goalie table 2024 – Dec 22 2026 (starter SA, GA, TOI, game total) | saves ladder, totals (P5–P9) | 6,448 starter-games |
| `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | nflverse weekly player stats incl. defensive tackles, fumbles | tackles, fumbles (P10–P12) | 72,236 rows → 27,026 scored defender-games |
| `research/loss_autopsy/legs_all.jsonl` | placed ticket-legs Dec 1–25 | market inventory (series counts) | grep only |
| `research/discovery/gb145_rfq_experiments/series_table.json` | Kalshi series list | saves / tackles market check | grep only |
| `CLA-088_scripts/legs_u.jsonl`, `CLA-055_scripts/legs_graded.jsonl` | graded Dabble legs | Dabble market inventory | grep only |
| CLA-138, CLA-228, CLA-323, CLA-417, CLA-500, CLA-070 reports | NBA results, NCAAF/MLB priors | cited [R] | — |

**Leakage.**
- Every feature uses games on strictly earlier dates. All same-date games are featurised before any of them updates the state, so a game cannot see its own twin row or the opponent's row.
- Shrinkage constants were fixed in advance: NCAAB 60 chances (the CLA-138 value), NHL 1,500 shots, NFL 200 plays.
- The NHL distribution constants (league save %, the SD of shots against around the forecast, the SD of saves around the L20 mean) were fitted on the 2024 season only and scored on 2025 and 2026.
- Tercile cuts use feature values only, never outcomes.

**Holdout.** The NCAAB extract filters dates before Dec 27, 2026, and its scored rows end Dec 24. The NHL table ends Dec 22. NFL 2026 regular-season rows come from a Dec 26 backfill, so they contain no week-17 game played on or after Dec 27. The NHL ESPN totals file (`nhl_ou.jsonl`) does contain events stamped up to Dec 29 UTC. I counted its lines and never joined it to outcomes, because it is too thin to use (§3.3).

**Not tested against a market.** None of the new tests (NCAAB, NHL saves, NFL) is scored against a Kalshi or Dabble price: Kalshi lists no saves or tackles series, and NCAAB props are off live tickets. They are tests of *our own ladder structure*. A structural gain is a prerequisite for an edge, not evidence of one: in the NBA, the conversion arm pointed the right way against a box ladder (z = 1.5–2.9) and was null against asks (z = 0.23) [R: CLA-138].

---

## 2. The idea and the three mechanisms that decide whether it transfers

NBA-01 splits rebounds into **chances × conversion**, where a chance is a rebound the player was near. Three properties of the source sport decided that the stat was null there [R: CLA-138, CLA-417]:

- **M1 — Is the opportunity a shared, near-constant pool?** On the floor, every NBA player sees about 65 chances per 36 minutes (5% spread across players; game-to-game persistence r = 0.04). So conversion is the rebound rate under another name (log-log r = 0.995).
- **M2 — Is the game-night conversion draw binomial noise?** Dispersion index 0.94 (1.00 = pure binomial).
- **M3 — Does recent conversion carry over?** r = −0.016 for hot last-5 conversion.

Where M1–M3 all hold, conversion adds nothing to a rate model, and misses are mostly in-game conversion draws. When M1 fails, the opportunity varies and can be predicted, and modelling it can add accuracy. When M2 fails, the share behaves like a role, so the shrunk share is a real input. So for each sport the questions are: what is the opportunity, who supplies it, and is the share a skill, a role or noise?

| Sport | Opportunity (supplied by) | Share | M1 shared/constant? | M2 binomial draw? | M3 no carry-over? |
|---|---|---|---|---|---|
| NBA | missed shots while on floor (both teams) | rebounds / chances | **yes** (5%) | **yes** (0.94) | **yes** (−0.016) |
| NCAAB | same | same | **yes** (6.2%) [M] | ~yes (1.20) [M] | **yes** (0.000) [M] |
| NHL saves | shots against (opponent + own defence) | save % | **no**: SA varies, forecast r = 0.29 [M] | **yes** (0.93) [M] | **yes** (0.026) [M] |
| NFL tackles | opponent offensive plays | tackles / play | partly: plays barely predictable (r = 0.10) [M] | **no** (1.46) [M] | partly (0.105, but hot arm loses) [M] |
| NFL/NCAAF fumbles | own fumbles | share lost | — | coin flip | **yes** (−0.03) [M] |
| NCAAF receptions | targets (own QB) | catch rate | no | ~yes (catch SD barely above binomial) [R] | yes (split-half 0.31) [R] |
| MLB pitcher K | batters faced (own pitch count, opponent OBP) | K% | no | mostly (CSW noise) [R] | — |

---

## 3. Results by sport

### 3.1 NBA (source sport, prior briefs)

All [R]:
- CLA-138: twin conversion adds no out-of-fold accuracy (90%+ floors Brier +0.00015 ± 0.00006). Real-leg slope z = 0.35 on placed *PROT legs; z = 0.23 against asks on 835 legs at 0.90+. NO ceilings: z = 0.80.
- CLA-228 (prototype) and CLA-323 (leg rules): no selector survived.
- CLA-417 (post-mortem, 916 placed legs): conversion draws are 68% of standard YES floor shortfalls, 80% of *PROT YES and 71% of NO-ceiling busts. Chance volume is 3–15% and minutes the rest. Deleting every rebound miss would flip only 11 of 258 lost tickets. The fixes that mattered were the *PROT 90–96c band (−6.5 to −7.1 pp), wave exposure and stale-model NO ceilings; none of them is a conversion feature.

### 3.2 NCAAB — the identical stat, new test

**Twin.** The ESPN NCAAB box has no substitutions I could rely on, so the chance count is pro rata. A player's on-floor chances = (his minutes / game minutes) × all player-credited rebounds in the game. This is the CLA-109 NBA approximation, which correlated 0.94 with the exact NBA on-floor count [R: CLA-138 §2.2]. Conversion = rebounds / chances.

**Panel** [M]: 8,774 player-games (1,995 players, 31 dates, Nov 23–Dec 24). Each row has at least 8 earlier games and at least 20 expected minutes (mean of the last 10 games).

| Mechanism | NCAAB | NBA [R] |
|---|---|---|
| On-floor chances per 40 (mean; SD across players) | 63.3; 3.9 (6.2%) | 65.3 per 36 → ~72 per 40; 5% |
| corr(log rebound rate, log shrunk conversion) | **0.980** | 0.995 |
| corr(prior shrunk conversion, next-game conversion), games with 8+ chances | 0.55 (the position/role level) | — |
| corr(L5 − L20 conversion, next − L20) | **0.0001** | −0.016 |
| Dispersion of rebounds given chances | 1.20 | 0.94 |
| corr(game rebound-pool forecast, actual pool); pool SD per 40 | 0.31; 8.3 | — |

**Walk-forward ladder** (Poisson tails at 4/6/8/10/12 rebounds; 43,870 rung rows; paired Brier differences clustered by date):

| Model | Definition | Brier | Δ vs reference (± SE) |
|---|---|---|---|
| A raw rate | (L20 rebounds / L20 minutes) × expected minutes | **0.10577** | reference |
| B chances × conversion | cs × (mexp/40) × pool_hat, cs = (R20 + 12)/(C20 + 60), pool_hat = team + opp − league | 0.10830 | **+0.00252 ± 0.00032 vs A (worse)** |
| B0 | B with league pool | 0.11003 | B − B0 = −0.00174 ± 0.00036 |
| Bh | B with L5 conversion (k = 30) | 0.10798 | Bh − B = −0.00031 ± 0.00051 |
| A2 | A × pool_hat / team pool | 0.10536 | **−0.00041 ± 0.00021 vs A (z = −1.95)** |
| A3 | A × opponent pool / league pool | 0.10534 | −0.00043 ± 0.00021 (z = −2.04) |

**Calibration at the ends:**

| Cell | n | Hit | Rated | Gap |
|---|---|---|---|---|
| A floors, p ≥ 0.85 | 1,627 | 83.4% | 91.7% | **−8.3 pp** |
| B floors, p ≥ 0.85 | 1,949 | 82.0% | 91.5% | −9.5 pp |
| A2 floors, p ≥ 0.85 | 1,613 | 83.9% | 91.5% | −7.6 pp |
| A ceilings, p ≤ 0.15 | 27,423 | 4.7% | 2.9% | +1.8 pp |
| B ceilings, p ≤ 0.15 | 24,663 | 3.4% | 3.3% | +0.1 pp |

**Reading.**
- The decomposition loses to the raw rate. The player's own 20-game rate already carries his team's rebound environment, and the explicit team pool (last 10 team games) is noisier than that.
- The only piece that helps is the **opponent's** pool (A2/A3, z ≈ 2). That is the "opponent-supplied opportunity" half of the idea. It is below the bar, and NCAAB is off live tickets, so it is a research lean only.
- Every floor ladder is ~8 points overconfident at 85%+. The hole is minutes variance, not conversion: the Poisson around expected minutes ignores foul trouble, blowouts and rotation cuts.
- The decomposed model's ceilings are calibrated where the raw rate's are not (+1.8 pp of busts). That is a distribution effect from the pool term shrinking extreme rates, and it is worth one line in a test plan (§10).

### 3.3 NHL — saves = shots against × save %, and tail totals

**Panel** [M]: starter goalie-games with at least 10 earlier starts and 10 earlier team games on both sides.
- Constants were fitted on 2024 (1,836 starts): league save % 0.9008; SD of shots against around the forecast 6.93; SD of saves around the goalie's L20 mean 7.12.
- Scored on 2025 (12,470 rung rows) and 2026 to Dec 22 (5,615); rungs 20/23/26/29/32 saves.
- Shots forecast `sah` = mean of the team's L20 shots allowed and the opponent's L20 shots for.

| Mechanism (2025–26, unpulled starts with SA ≥ 15, n = 3,126) | Value |
|---|---|
| corr(sah, actual shots against) | **0.287** |
| corr(prior 60-start save %, next-game save %) | 0.086 |
| corr(L5 − L60 save %, next − L60) | **0.026** |
| SD of last-60 save % across goalies vs binomial SD at 1,600 shots | 0.0101 vs 0.0075 → skill SD ≈ 0.0068, reliability ≈ 0.45 |
| Dispersion of goals against given shots | 0.93 |
| Var(saves) vs Var(shots against) | 37.6 vs 38.7 |
| Pulled starters (TOI < 3,400 s), share of starts | 7.5% |

Saves variance is almost entirely shot-volume variance. A single game's save % has a binomial SD of 0.058 at 27 shots, against a skill SD of 0.0068. So even a perfectly known save % moves a saves rung by about 0.2 saves, and the 0.086 correlation is close to the ceiling the arithmetic allows.

**Walk-forward ladder** (normal approximation with continuity correction):

| Model | 2025 Brier | 2026 Brier | Paired Δ (250 dates) |
|---|---|---|---|
| A raw saves (goalie L20 mean) | 0.19802 | 0.19244 | reference |
| V shots forecast × shrunk save % | 0.19147 | 0.18562 | **V − A = −0.00664 ± 0.00105 (z = −6.3)** |
| V0 shots forecast × league save % | 0.19151 | 0.18581 | V − V0 = −0.00009 ± 0.00008 (z = −1.1) |
| Vh shots forecast × L5 save % | 0.19120 | 0.18569 | Vh − V = −0.00017 ± 0.00014 (z = −1.2) |

**Floors and ceilings under V:**

| Cell | Season | n | Hit | Rated | Note |
|---|---|---|---|---|---|
| p ≥ 0.85 (almost all 20+ saves) | 2025 | 537 | 86.4% | 87.9% | 73 misses, **26 pulled (36%)**; unpulled 90.5% vs 87.8% |
| p ≥ 0.85 | 2026 | 143 | **78.3%** | 87.7% | 31 misses, **12 pulled (39%)**; unpulled 84.8% vs 87.8% |
| p ≤ 0.15 (NO ceilings) | 2025 | 1,191 | 9.0% | 11.5% | ceilings safer than rated |
| p ≤ 0.15 | 2026 | 747 | 9.1% | 11.0% | same |

**Tail totals by goalie save % (booster check).** 1,714 games in 2025–26 in which both starters had at least 10 earlier starts. Terciles of the summed shrunk save %:

| Tercile | n | Over 7.5 (8+ goals) | Under 3.5 | Mean goals |
|---|---|---|---|---|
| Low save % pair | 571 | **28.5% ± 1.9** | 11.4% | 6.49 |
| Mid | 571 | 23.3% ± 1.8 | 12.6% | 6.16 |
| High | 572 | 24.0% ± 1.8 | 12.8% | 6.19 |
| *By shot-volume tercile (low / mid / high)* | 570 / 570 / 574 | 25.4 / 25.3 / 25.1% | 13.0 / 13.3 / 10.5% | 6.24 / 6.22 / 6.37 |

- Low versus the rest: +4.9 ± 2.3 pp (z ≈ 2.2). The effect is not monotone: mid and high are equal.
- This test is **not against a market total**. The on-disk DraftKings lines (157 games, only 5.5 and 6.5) are too thin to condition on. The market's 5.5 vs 6.5 choice already reflects goalies in part.
- CLA-110 found the goalie-configuration effect fading [R]. So this stays a shadow lean for the NHL NO Over 9.5 booster filter ("avoid both-goalies-low pairs"), not a rule.

**Market.** The Kalshi series table holds no saves series, and no saves leg appears on placed tickets (Dec 1–25). Graded Dabble files hold only 3 saves legs [M]. So the NHL gain is in our own modelling: the volume-first saves ladder, and the pulled-goalie exit component that any future saves floor needs.

### 3.4 NFL — tackles = opponent plays × tackle share; fumble recovery

**Panel** [M]: regular-season DL/LB/DB defender-games 2022–2026 with at least 6 earlier games and an L8 mean of at least 2.5 tackles (solo + assists). 27,026 player-games; 108,104 rung rows (3/5/7/9 tackles); 88 week clusters.

| Mechanism | Value |
|---|---|
| corr(shrunk prior tackle share, next-game share) | **0.52** (role, unlike rebounds) |
| corr(L3 − L8 share, next − L8) | 0.105 |
| corr(opponent-plays forecast, actual opponent plays); SD of plays | 0.099; 8.4 |
| Dispersion of tackles given plays and share | **1.46** |

| Model | Brier | Paired Δ (week-clustered) |
|---|---|---|
| A raw L8 tackles | 0.14828 | reference |
| B shrunk share × opponent-plays forecast | **0.14697** | B − A = −0.00131 ± 0.00031 (z = −4.3) |
| V shrunk share × own L8 plays faced | 0.14760 | B − V = −0.00062 ± 0.00010 (z = −6.3) |
| B0 raw L8 share × forecast | 0.14773 | — |
| Bh L3 share (k = 60) × forecast | 0.15112 | Bh − B = **+0.00415 ± 0.00054 (worse)** |

| Cell | n | Hit | Rated |
|---|---|---|---|
| B floors, p ≥ 0.85 | 7,664 | 89.1% | 91.6% |
| A floors, p ≥ 0.85 | 11,355 | 85.4% | 92.8% |
| B ceilings, p ≤ 0.15 | 45,431 | 7.6% | 4.7% |

**Fumble recovery (the literal loose-ball analog).** 218 team-seasons, 2020–2026, each with at least 3 fumbles in odd weeks and 3 in even weeks. The offence lost 44.3% of its own fumbles. The odd-week vs even-week correlation of that share is **−0.03**; fumble counts correlate 0.14. Recovery share is a coin flip.

**Reading.**
- Tackles are where the transfer works best. The share is a role (r = 0.52), so shrinking the share and scaling it by opponent volume beats the raw average.
- The hot share hurts badly, exactly as hot conversion does in the NBA and NCAAB.
- A Poisson ladder is the wrong shape (dispersion 1.46): floors are 2.5–7 pp overconfident and ceilings bust 60% more often than rated.
- There is no Kalshi tackles series and no placed or Dabble tackles leg, so the result is a research rule. For spread and total boosters, any "turnover luck" input from fumble recoveries should be treated as zero-information.

### 3.5 NCAAF (design, prior evidence)

- Analogs: receptions = targets × catch rate, tackles = opponent plays × share, and fumble recovery.
- CLA-500 measured catch rate's split-half r at 0.31, against 0.43 for targets [R]. Raw NCAAF receptions per game were biased by catch luck: +12% for cold catchers, −16% for hot ones (z ≈ 6).
- The 311 ESPN summaries carry the defensive box (tackles), so the NFL tackle test can be repeated (§10).
- Placed NCAAF legs are not player props [R: CLA-500], so the expected effect on current tickets is zero.

### 3.6 MLB (design only)

- Analogs: pitcher strikeouts = batters faced × K%; RBI and runs = runners-on plate appearances × conversion (the shared-pool analog: teammates supply the opportunity, as opponent misses do for rebounds); hits = balls in play × BABIP (conversion noise).
- Evidence: CSW within a start is "nearly all sampling noise" [R: CLA-070]. The specialist's K and outs walk-forward buckets exist in `research/mlb_specialist/backtests/`.
- No per-start BF/K table is jq-readable here (`CLA-063_scripts/starts_2024_2025.json` has no stat columns) [M]. It is December, so no MLB leg is live.
- Expected effect: RBI and run legs priced from raw per-game rates overrate hot-RISP hitters, the same bias as hot conversion. Test it when the 2027 season opens (§10).

---

## 4. Effect on each pipeline

| Target | What changes | Evidence |
|---|---|---|
| **Protected star floors (*PROT YES)** | No conversion input. The real risk is the **exit and minutes tail**: NHL pulled goalies are 36–39% of floor misses, and NCAAB/NFL single-distribution floors are 2.5–9 pp overconfident at 85%+. Any new protected floor family needs a ladder with an exit or minutes mixture before an 85%+ rating can be trusted. The *PROT 96c+ rule (CLA-394 G1) still governs. | §3.2–3.4; CLA-417 |
| **Right-tail breakouts** | Hot conversion is never a breakout signal (r ≈ 0 in four sports). Volume shocks are: shot volume for saves, opponent plays for tackles. NBA rebound busts are 71% in-game conversion draws [R]. | §3 |
| **Tail-total / spread boosters** | NHL: goalie save % matters only at the low tercile (+4.9 pp Over 7.5, z ≈ 2.2, not vs market). If anything, use it as a *veto* on NO Over boosters, never as a reason to add one. NFL: fumble-recovery luck carries no information (r = −0.03). | §3.3, 3.4 |
| **Dabble 16-leg accuracy** | Never pick on hot conversion (3P%, save %, catch %, rebound share). For NHL saves legs (rare: 3 graded), price from shots-against volume and add the pulled-goalie exit. Slips stay exactly 16 legs. | §3.3; CLA-500 |
| **Combo multiplier efficiency** | No leg probability moves, so no multiplier changes. The NCAAB ceiling result (decomposed ceilings calibrated, raw-rate ceilings bust +1.8 pp) is a hygiene note for any in-house NO ceiling built from raw per-game rates. | §3.2 |
| **Pre-bet audit** | Shadow `EXIT_TAIL_MISSING` lint plus logged volume/share features (§9). | — |
| **Post-mortem audit** | Cross-sport miss tag VOLUME / SHARE / CONVERSION_DRAW / EXIT, extending the CLA-417 NBA split to NHL saves (SA vs save %), NFL tackles (plays vs share) and NCAAB. | §7 |

---

## 5. Exact feature definitions

All features use only games dated strictly before the leg's game date. `L_n` = the player's last *n* earlier games in the panel.

| Name | Sport | Formula | Constants |
|---|---|---|---|
| `chances` | NBA/NCAAB | (min / game_min) × (all player-credited rebounds in the game); NBA exact on-floor count where PBP lineups exist (CLA-138) | — |
| `conv_shr` | NBA/NCAAB | (Σ_L20 REB + k·c₀)/(Σ_L20 chances + k) | k = 60 chances; c₀ = position (NBA) or 0.20 (NCAAB, = 1/5 by construction) |
| `conv_hot` | all | ln(conv_L5_shr / conv_shr) | logged only; never used |
| `pool_ratio_opp` | NBA/NCAAB | opponent L10 game rebound pool per 40 / league as-of pool | needs ≥ 3 opponent games |
| `sa_hat` | NHL | ½ (team L20 shots allowed + opponent L20 shots for) | ≥ 10 games each |
| `sv_shr` | NHL | (saves_L60 + 1500·LG)/(SA_L60 + 1500) | LG = 0.9008 (2024) |
| `saves_mu`, `saves_sd` | NHL | sa_hat·sv_shr; √(sv_shr²·6.93² + sa_hat·sv_shr·(1 − sv_shr)) | 6.93 from 2024 |
| `pull_risk` | NHL | prior league pulled-start share (0.075), optionally raised by opponent strength | — |
| `tk_share_shr` | NFL/NCAAF | (Σ_L8 tackles + 200·pos_share)/(Σ_L8 opp plays + 200) | pos_share as-of by DL/LB/DB |
| `opp_plays_hat` | NFL/NCAAF | ½ (opponent L8 offensive plays + own defence L8 plays faced) | ≥ 4 each |
| `exit_component` | all | true if the ladder mixes in minutes / TOI / snap-share uncertainty or a pulled/injury exit | — |
| `goalie_pair_low` | NHL booster | both starters' sv_shr summed below the as-of lower tercile cut (1.7975 in the 2025–26 window) | refit cut each season from features only |

---

## 6. Pseudocode — shadow decomposer

```
for leg in pool_legs:                       # GET-only inputs, no orders
    s = sport(leg); m = market(leg)
    hist = earlier_games(player(leg), before=leg.game_date)
    if s in {NBA, NCAAB} and m == REBOUNDS:
        opp_hat = exp_minutes * league_pool_per_min * pool_ratio_opp
        share   = conv_shr
    elif s == NHL and m == SAVES:
        opp_hat = sa_hat; share = sv_shr
    elif s in {NFL, NCAAF} and m == TACKLES:
        opp_hat = opp_plays_hat; share = tk_share_shr
    else: continue
    p_raw    = ladder(raw_rate(hist), rung, dist=current)
    p_dec    = ladder(opp_hat * share, rung, dist=current)
    p_exit   = mixture(p_dec, exit_component(s, m))   # NHL: (1-pull)*p + pull*P(saves>=k | pulled)
    flags = []
    if p_model >= 0.85 and not exit_component_present(leg.model): flags += [EXIT_TAIL_MISSING]
    if abs(conv_hot) > 0.2: flags += [HOT_CONVERSION_IGNORED]       # informational
    if s == NHL and leg.is_total_booster and goalie_pair_low: flags += [GOALIE_PAIR_LOW_SHADOW]
    write_shadow(cla509.oppconv.v1 row)      # never edits p, never blocks
after settlement:
    tag = split_miss(actual_opp, actual_share, exited)   # VOLUME / SHARE / CONVERSION_DRAW / EXIT
```

---

## 7. Post-mortem miss split (exact)

For a missed YES floor of rung *k* with pre-game opportunity forecast O, shrunk share c, realised opportunities o and realised count y:
- shortfall = k − y (> 0 on a miss);
- EXIT if the player exited early (NHL TOI < 3,400 s with a starter pulled; NBA/NCAAB minutes < 50% of expected; NFL snap share < 50% of L8);
- otherwise the volume part = c·(O − o) and the conversion part = (c·o − y);
- tag VOLUME if the volume part ≥ 50% of the shortfall, CONVERSION_DRAW if the conversion part ≥ 50%, else MIXED.

NO-ceiling busts mirror this on the excess y − k + 1. NFL uses SHARE in place of CONVERSION_DRAW, because the share is a role there. This matches the CLA-417 NBA decomposition (minutes, chance volume, conversion) and lets the four sports share one ledger column.

---

## 8. Prototype Python (not executed in this runner)

```python
"""cla509 opportunity x share shadow decomposer (prototype; unexecuted: python3 needs approval here)."""
from math import erf, exp, lgamma, log, sqrt

LG_SV, SD_SA, PULL = 0.9008, 6.93, 0.075


def phi(x):
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def pois_tail(mu, k):
    if mu <= 0:
        return 0.0 if k > 0 else 1.0
    return 1.0 - sum(exp(-mu + j * log(mu) - lgamma(j + 1)) for j in range(k))


def nhl_saves_floor(sa_hat, saves60, sa60, k, pulled_mu=12.0, pulled_sd=5.0):
    sv = (saves60 + 1500 * LG_SV) / (sa60 + 1500)
    mu = sa_hat * sv
    sd = sqrt(sv * sv * SD_SA ** 2 + sa_hat * sv * (1 - sv))
    p_full = phi((mu - k + 0.5) / sd)
    p_pulled = phi((pulled_mu - k + 0.5) / pulled_sd)    # pulled_mu/sd: fit on a pre-holdout season before use
    return {"sv_shr": sv, "p_dec": p_full, "p_exit": (1 - PULL) * p_full + PULL * p_pulled}


def ncaab_reb_floor(r20, m20, mexp, opp_pool, lg_pool, k):
    rate = r20 / m20
    return {"p_raw": pois_tail(rate * mexp, k),
            "p_opp": pois_tail(rate * mexp * opp_pool / lg_pool, k)}


def nfl_tackle_floor(tk8, pl8, pos_share, opp_off8, own_def8, k):
    share = (tk8 + 200 * pos_share) / (pl8 + 200)
    plays = 0.5 * (opp_off8 + own_def8)
    return {"tk_share_shr": share, "p_dec": pois_tail(share * plays, k)}


def miss_tag(k, y, opp_hat, share, opp_real, exited):
    if exited:
        return "EXIT"
    short = k - y
    if short <= 0:
        return None
    vol = share * (opp_hat - opp_real)
    conv = share * opp_real - y
    if vol >= 0.5 * short:
        return "VOLUME"
    if conv >= 0.5 * short:
        return "CONVERSION_DRAW"
    return "MIXED"


def shadow_row(leg, p_model, feats, has_exit_component):
    flags = []
    if p_model >= 0.85 and not has_exit_component:
        flags.append("EXIT_TAIL_MISSING")
    if abs(feats.get("conv_hot", 0.0)) > 0.2:
        flags.append("HOT_CONVERSION_IGNORED")
    if feats.get("goalie_pair_low") and leg.get("is_total_booster"):
        flags.append("GOALIE_PAIR_LOW_SHADOW")
    return {"schema": "cla509.oppconv.v1", "ticker": leg["ticker"], "side": leg.get("side", "yes"),
            "p_model": p_model, **feats, "flags": flags, "acts": False}
```

Unit checks to run once Python is available: `pois_tail(5, 0) == 1`; `nhl_saves_floor` at sa_hat = 30, saves60/sa60 = 0.9008 gives sv_shr = 0.9008; `miss_tag(8, 5, 40, 0.2, 30, False) == "VOLUME"` (vol = 2.0 ≥ 1.5); `miss_tag(8, 3, 30, 0.2, 30, False) == "CONVERSION_DRAW"` (conv = 3.0 ≥ 2.5); `miss_tag(8, 5, 30, 0.2, 30, False) == "MIXED"` (conv = 1.0 < 1.5).

---

## 9. Shadow-output schema `cla509.oppconv.v1`

One JSON line per candidate leg, written beside the pool and never read by the placer:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla509.oppconv.v1` |
| `as_of_utc` | str | feature timestamp; must be before the game start |
| `sport`, `market`, `ticker`, `side`, `rung` | str/int | leg identity |
| `ask`, `mid`, `p_model` | float | prices and the current model probability (unchanged) |
| `opp_hat`, `opp_sd` | float | forecast opportunities (chances, shots against, opponent plays) |
| `share_shr`, `share_raw_L5` | float | shrunk share; L5 raw share (logged, never used) |
| `conv_hot` | float | ln(L5 shrunk / long shrunk) |
| `pool_ratio_opp` | float/null | NBA/NCAAB opponent pool ratio |
| `p_raw`, `p_dec`, `p_exit` | float | raw-rate ladder, decomposed ladder, decomposed ladder with exit mixture |
| `exit_component` | bool | whether the production ladder already models exit/minutes |
| `flags` | list | `EXIT_TAIL_MISSING`, `HOT_CONVERSION_IGNORED`, `GOALIE_PAIR_LOW_SHADOW`, `OPP_POOL_LEAN` |
| `acts` | bool | always false |
| post-settlement: `y`, `opp_real`, `exited`, `miss_tag` | — | filled by the post-mortem job |

---

## 10. Test plans by sport (forward, shadow only)

All forward tests use slates opened only after Blaine approves the shadow writer. Dec 27+ stays sealed as the untouched holdout.

| Sport | Hypothesis (falsifiable) | Data | Pass bar |
|---|---|---|---|
| NBA | H-NBA1: `EXIT_TAIL_MISSING` floors at ask 0.85+ hit below their ask | tracker + placed legs; minutes from box | hit − ask ≤ −3 pp, game-clustered t ≤ −3.0 over ≥ 300 legs |
| NBA | H-NBA2: `pool_ratio_opp` (the NCAAB lean) moves rebound legs vs the **mid** | `nba_panel_box` successor | slope t ≥ 3.0 vs mid |
| NCAAB | H-CB1: A2/A3 opponent-pool scaling beats raw rate out of fold | a fresh month of summaries | Brier Δ t ≤ −3.0 (now −2.0); research only while NCAAB stays off live tickets |
| NHL | H-NHL1: the saves ladder with the pulled mixture (`p_exit`) is calibrated at 85%+ | Dabble saves boards when present; box TOI | \|hit − p\| ≤ 2 pp on ≥ 300 rung rows |
| NHL | H-NHL2: low-save-% goalie pairs go Over 7.5 more often **than the closing total implies** | closing totals (Odds API history, `data/odds_hist.db` read-only) + results | +3 pp vs devigged close, t ≥ 3.0; only then a NO-Over booster veto |
| NFL | H-NFL1: share × opponent-plays tackle ladder with negative-binomial dispersion is calibrated | weekly stats; Dabble tackles legs if any appear | floors \|gap\| ≤ 2 pp |
| NCAAF | H-CF1: repeat P11 on the defensive box of the 311 summaries; expect share r ≈ 0.5 | `data/raw/cfb/summary` | descriptive; no market |
| MLB | H-MLB1: hitters with hot RISP conversion are overrated on RBI/run legs relative to PA × shrunk conversion | 2027 Statcast/boxes | gap t ≥ 3.0 vs mid, spring 2027 |

**Kill criteria.** If a hypothesis stays below |t| = 2 after its sample is complete, log it as dead in `hypothesis_families.jsonl` under the family "conversion-share transfer" and stop spending compute on it.

---

## 11. Promotion criteria and multiple-testing ledger

**Promotion** (all required):
- forward real-fee t ≥ 3.0 on slates after shadow start;
- Dec 27+ holdout untouched until the final check;
- every version counted below;
- a Brier gain against the **mid**, not only against our own ladder;
- Blaine's explicit yes before anything touches live parlays, Dabble slips or model code.

The exit-tail lint can be promoted as a *reporting* change (no leg probability moves) on Blaine's yes alone.

**Tests run in this brief (count all 21):**

| # | Family | Result |
|---|---|---|
| 1–3 | NCAAB B vs A, B vs B0, B0 vs A | structural, B loses |
| 4 | NCAAB hot conversion | null |
| 5–6 | NCAAB A2, A3 opponent pool | z −1.95, −2.04 (lean) |
| 7–8 | NCAAB floors, ceilings calibration | descriptive |
| 9 | NHL V vs A | z −6.3 (volume) |
| 10 | NHL V vs V0 (goalie save %) | null |
| 11 | NHL hot save % | null |
| 12–13 | NHL floors (pulled split), ceilings | descriptive |
| 14–15 | NHL totals by save-% tercile, by shot-volume tercile | lean z ≈ 2.2 (not monotone), null |
| 16–18 | NFL B vs A, B vs V, Bh vs B | role share helps; hot hurts |
| 19–20 | NFL floors, ceilings | descriptive (overdispersion) |
| 21 | NFL fumble-recovery persistence | null |

At 21 tests, a single |z| ≈ 2 is about what chance alone produces (expected about 1 false hit at 5%). The two leads (NCAAB opponent pool, NHL low-goalie pair) are therefore *not* findings until the forward tests clear t = 3.0.

---

## 12. Limits and what was not verified

- No new test is scored against Kalshi or Dabble prices; the markets for saves and tackles are absent or thin on our ledgers [M].
- The NCAAB twin is pro rata: no NCAAB lineup reconstruction was attempted. True tracking rebound chances are not on disk in either basketball league [R].
- NHL "pulled" is approximated by starter TOI < 3,400 s. That also catches injuries and late-game swaps, and it is the right event for a saves leg either way.
- The NHL ladder is a normal approximation; ceilings came out safer than rated in both seasons, so a skewed distribution would fit better [M].
- NFL plays = pass attempts + carries + sacks. Kneels and spikes are included and penalties are excluded; no snap counts were joined.
- `tg.jsonl` ("tot") is taken as the final game total including overtime and shootout as recorded by CLA-110 [U: the shootout convention was not re-checked].
- Python was not run; the §8 code is unexecuted.
