# CLA-526: Cross-sport transfer of penalty and power-play value (catalog NHL-07)

**Executive summary**

- **The idea.** NHL-07 says free possessions created by the other side's infractions add scoring. In the NHL these are power plays. The analogs elsewhere are NBA and NCAAB free throws and the bonus, NFL and NCAAF penalty yards and automatic first downs, and MLB walks and HBP. The claim is that this added scoring moves leg hit rates beyond what the market prices. I split the claim into three links and tested each in all six core sports:
  - (a) Can tonight's free-possession volume be forecast before the game?
  - (b) Does the realised volume move the leg or total outcome?
  - (c) Is the forecast already in the price?
- **The chain breaks at link (c) everywhere.**
  - In NBA and NCAAB the forecast is real. As-of expected FTA predicts realised FTA at r 0.27 and 0.26: top versus bottom tercile is +6.2 and +7.2 FTA per game. Realised FT makes also move the total residual (r 0.43 and 0.39). Yet the forecast's correlation with the closing-total residual is −0.006 (n 266) and +0.009 (n 1,612).
  - If the forecast were unpriced, links (a) and (b) together imply about 0.10. NCAAB rejects that at z ≈ 3.6, so the closing total already prices the whistle environment.
  - NHL repeats the pattern: expected PP goals versus total r 0.02, with four earlier NHL-07 briefs all null.
  - NFL fails at link (a): penalty first downs move totals (r 0.21) but do not persist (CLA-518, r ≈ −0.04).
  - NCAAF fails at link (b): realised penalty yards versus total residual r 0.003.
  - MLB starter walk rate, the free-pass analog, is null on 1,965 real 2026 Kalshi strikeout floors at 85c+: hit 92.0% against mid 91.4%. Walk-forward Brier 0.07632 against the mid's 0.07596.
- **Walk-forward Brier never improves on the base.** NCAAB ±12 tails: 0.17621 vs 0.17516 for over, 0.18390 vs 0.18337 for under (1,438 games, 35 dates). MLB is above. NHL loses to the ask, 0.13212 vs 0.13170 (CLA-434).
- **Verdict: KILL in all six sports** as a selector, veto, offset or booster filter. Keep two outputs, both log-only:
  1. A cross-sport post-mortem `miss_cause = free_possession_driven` tag (§8.2). Free possessions explain *how* legs lose (NHL: about 30% of NO misses), not *whether* they lose more than priced.
  2. The NHL same-power-play-unit dependence descriptor already built in CLA-340, as an exposure and correlation note for combos.
- **One production observation for Blaine.** No change was made. `research/live_snipe/tail_total_boosters.py:40-42,899-935` vetoes NHL tail-total NO boosters on high-penalty referee crews and fails closed when crew data are missing. That filter follows the standing order "filtered by goalies, xG, and referees". On this family's evidence it costs booster supply without measured accuracy gain. §7 gives a shadow counterfactual to price it; changing it is Blaine's call.
- **Leads.** No new lead reaches t 3. The largest cells are NCAAB favourite FT% edge in spreads over 6 (+2.0 ± 1.0 pts of cover margin, z 1.9, full-sample cuts) and a reversed NCAAF free-yards cell (z 2.2, n 26). Both are within the noise expected from about 22 looks. They are logged for Maya only.

---

## 1. Scope, guardrails and method

- **Sports.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No soccer, tennis or UFC.
- **Read and write limits.**
  - Read-only on the repository, except this report and `research/claude_architect/reports/CLA-526_scripts/`.
  - No database, `-wal`/`-shm` or snapshot was opened. No recursive search over `data/`.
  - No bets, RFQs, daemon restarts or git state changes.
- **Inputs.** Every input is a sibling extract already on disk under `research/claude_architect/reports/` (§11). Those extracts were built from ESPN/NHL/Stats API JSON, not from databases.
- **Holdout.** Every row is dated before 2026-12-27; NFL and NCAAF rows were filtered with `d < "2026-12-27"`. The sealed holdout was not touched.
- **Tools.** All new computation ran inline in `jq`, 2026-12-28 01:03–01:10 PT. Programs are saved verbatim in `CLA-526_scripts/README.md`. No Python was run, because the parallel runner refuses it (see the runner notes in memory).
- **Walk-forward design.**
  - Tercile cut points come from strictly earlier dates only. NCAAB needs at least 150 prior games, NBA 80, MLB 300.
  - Features are as-of, built only from games before the prediction date.
  - Brier compares a cell rate estimated on prior dates against the prior base rate (NCAAB tails), or mid plus the prior same-cell gap against mid (MLB).
- **Standard errors.** These are plain i.i.d. SEs. Date clustering would widen them, which only strengthens the null verdicts. Two cells use full-sample tercile cuts (NCAAB FT gap by spread band; MLB P7 descriptive cells). They are marked as descriptive, and walk-forward versions were run for MLB.

## 2. The idea and how it transfers

The value of a "power play" in any sport is **opportunities × conversion**, and it lands on three kinds of leg:

1. **Player floors and ceilings.** These are star points legs with special-teams usage, FT-dependent scorers, and pitcher strikeout floors when walks run up the pitch count.
2. **Game totals and tails.** These are extreme tail-total NO boosters and alt totals.
3. **Margins.** This covers spreads and the late-game free-throw "closeout".

For the idea to win legs, three links must hold:

| Link | Question | Failure means |
|---|---|---|
| (a) Forecastability | Does an as-of feature predict tonight's free-possession volume or conversion? | The idea is unusable pre-game; at best it is a post-mortem label |
| (b) Mechanism | Does realised free-possession volume move the leg or total outcome? | Nothing to forecast |
| (c) Pricing | Is the forecast part already in the Kalshi mid or the closing line? | No edge, even with (a) and (b) |

If (a) and (b) hold and the forecast is unpriced, a forecast-to-residual correlation of about r(a) × r(b) is expected. That product is an upper bound, because realised free throws are partly endogenous: late intentional fouling inflates both FTs and totals. This product gives each sport a concrete number to reject.

## 3. What NHL-07 already established (base sport, four briefs)

| Finding | Source |
|---|---|
| Expected vs realised game penalties r 0.15–0.16; expected PP goals vs realised 0.05; expected PP goals vs game total 0.02 | CLA-155; CLA-518 |
| Skater PP-points rate persists (r 0.31); P(1+ PP point) = 1 − e^(−rate) is calibrated (9.83% vs 10.21%, 14,215 skater-games); matchup multiplier adds nothing | CLA-155; CLA-245 |
| Realised PP goals vs game total r 0.43; NO Over 9.5 hit 98.0% with no PP goal, 71.1% with 3+ | CLA-340; CLA-155 |
| Eight PP/penalty features as walk-forward vetoes on real NO points legs at 85c+/90c+: 0 of 16 beat the mid; mid calibrated (85c+: hit 89.2, mid 88.9) | CLA-340 |
| Walk-forward PP offset loses to the ask on Brier (0.13212 vs 0.13170; better on 2 of 12 dates) | CLA-434 |
| 29.8% of placed NO ticket-leg misses were PP-driven (76/255), yet `pp1 ≥ 0.20` NO legs hit +3.2 ± 3.1 over the ask; a random same-band veto matches the PP veto 37% of the time | CLA-434 |
| Same-team pairs both PP-exposed: correlation 0.21 on 2+ points vs 0.05 for other teammates (z 5.5) | CLA-340 |
| No NHL `*PROT` series exists, so under the standing order NHL YES player props cannot go on Kalshi tickets | CLA-340; CLA-434 |
| Referee-crew whistle features null across four briefs; 3.6% of misses whistle-caused | CLA-148/156/238/246, CLA-427 (memory index) |

In NHL, link (a) fails for opportunities and link (c) holds for the one persistent part, the skater's own PP rate, which the ask prices.

## 4. Cross-sport result table

| Sport | Analog | (a) forecast → realised volume | (b) realised volume → total residual | (c) forecast → closing residual | Leg-level test | Verdict |
|---|---|---|---|---|---|---|
| NHL | Power play (penalties drawn → PP time → PP goals) | penalties 0.15; PP goals 0.05 | PP goals 0.43 | 0.02 | 0/16 vetoes; Brier loses to ask | KILL (CLA-155/245/340/434) |
| NBA | Fouls → bonus → FTA/FTM | **0.272** (n 266) | FTM **0.431** | **−0.006** | Placed props: FT-dependent × stingy dip is placebo-matched (CLA-518) | KILL |
| NCAAB | Fouls → bonus/double bonus → FTA; FT% conversion | **0.255** (n 1,612) | FTM **0.387** | **+0.009** | Tails: walk-forward Brier worse; floor DiD −0.4 ± 2.9 (CLA-518) | KILL |
| NFL | Defensive penalties → automatic first downs, free yards | ≈ 0 (as-of r −0.04 / −0.15, n 98, CLA-518) | penalty FD **0.212**, penalty yds 0.143 (n 79) | not testable (no persistence) | — | KILL at (a) |
| NCAAF | Penalty yards drawn/committed | **0.268** (n 92); committed persists 0.20 (n 485, CLA-518) | **0.003** | −0.184 (n 92, SE ≈ 0.10) | — | KILL at (b) |
| MLB | Walks/HBP (free baserunners); walk-driven pitch count on K floors | BB% stable (not re-measured) | (not measured) | K-floor mid flat across BB terciles (91.4/91.4/91.4) | 1,965 real K floors: null; walk-forward Brier worse | KILL |

Bold values are new in this brief; the rest are cited.

The implied unpriced correlations are about 0.27 × 0.43 = 0.12 for NBA and 0.26 × 0.39 = 0.10 for NCAAB:

- **NCAAB** observed +0.009, SE ≈ 1/√1612 = 0.025, so 0.10 is rejected at z ≈ 3.6.
- **NBA** observed −0.006, SE 0.061, so 0.12 is rejected at z ≈ 2.0.
- **Tercile check in NCAAB.** An unpriced r of 0.10 would separate top from bottom tercile by about 0.10 × 16.7 × 2.18 ≈ 3.6 points of total residual. The SD of `tres` is 16.7 points (n 1,612). Observed: −0.51 ± 1.06.

## 5. Sport by sport

### 5.1 NHL: base case (no new computation)

- **Analog.** This is the sport itself: penalties drawn → PP opportunities → PP goals and points.
- **Data.** NHL play-by-play and box scores (600 games through Dec 22; ESPN through Dec 26), from CLA-155 `tg155.jsonl`, CLA-245 `stage_b_asof.jsonl` and CLA-340 `elig340.jsonl`/`legs340.jsonl`. The Evolving-Hockey GAR fields `PPO_GAR`, `Take_GAR` and `Draw_GAR` have as-of twins at r 0.68–0.86 (CLA-155). `SHD_GAR` has no twin without shift charts.
- **Expected effect.** Nil on hit probability beyond the ask. Large on *how* NO points legs and NO Over tails lose.
- **Effect by leg class.**
  - *Protected star floors.* Not placeable on Kalshi (no NHL `*PROT`).
  - *Right tails.* The 2+ point tail is calibrated to a Poisson base in both PP-exposure halves (CLA-518: 23.8 vs 23.2; 16.4 vs 16.3).
  - *Tail boosters.* Expected PP goals carry no total signal (r 0.02).
  - *Combos.* Same-unit dependence is real (0.21) but did not show up as extra co-misses on placed tickets (4 vs 4.9 expected, CLA-434).
- **Test plan.** Nothing new to test. Keep the CLA-245/CLA-434 post-mortem tag and the CLA-340 exposure ledger in shadow (§8). Price the referee-crew booster veto (§7).

### 5.2 NBA: fouls → bonus → free throws

- **Analog.** Team foul rate puts the opponent in the bonus. The "power play" is bonus time, and conversion is FT%.
- **Data.**
  - Box: `CLA-067_scripts/pg.jsonl`, 344 games of 2026-27 with per-player FTA, PF and points.
  - Closing totals: `CLA-073_scripts/nba27.jsonl`, DraftKings via ESPN pickcenter, not audited against a book.
  - Placed-leg panels: CLA-518 and CLA-053.
  - FTM is derived as `pts − 2·fgm − tpm`.
- **New test (P4).** Each team needs at least 5 prior games; 266 lined games from Oct 30 to Dec 25, 184 in walk-forward.

  | Expected game FTA tercile (walk-forward) | n | realised FTA | total residual | Over +15 | Under −15 |
  |---|---|---|---|---|---|
  | low | 80 | 45.3 | +2.21 ± 1.94 | 22.5% | 17.5% |
  | mid | 61 | 49.9 | +2.66 ± 2.16 | 26.2% | 14.8% |
  | high | 43 | 51.5 | −0.62 ± 2.46 | 20.9% | 16.3% |

  The foul-sum feature `xpf` behaves the same way: r 0.224 to realised fouls, −0.006 to residual, with flat tails.
- **Expected effect on legs.**
  - Nil for totals and tails.
  - For player legs, CLA-518 already showed that the FT-dependent × stingy-opponent dip (−7.6 ± 3.1 vs ask) is matched by placebo REB/AST legs (−6.8). The dip is concentrated in DEN, late December and Protected legs, so it is a date/team artefact, not a whistle effect.
- **Test plan.** None for selection. Post-mortem: tag NBA YES points-floor misses where the FT shortfall (as-of FTA × FT% minus realised FTM) is at least the miss margin (§8.2).

### 5.3 NCAAB: bonus, double bonus and FT% conversion

- **Analog.** This is the closest structural twin of a power play. One-and-one at 7 team fouls and double bonus at 10 per half create true "man-advantage" windows. FT% is a stable skill, so conversion is more forecastable than NHL PP%.
- **Data.** `CLA-061_scripts/feat.jsonl`: 2,233 lined D1 games, Nov 1 – Dec 23, with as-of shrunk FTr, opponent FTr allowed, FT%, fouls per possession, DraftKings close and realised box. Each team needs at least 3 prior games: n 1,612, of which 1,438 are in walk-forward over 35 dates from Nov 19.
- **New test (P1, P2).**

  | Feature (walk-forward tercile) | Cell | n | realised FTA | total residual | Over +12 | Under −12 | fav margin resid | fav cover |
  |---|---|---|---|---|---|---|---|---|
  | Bonus value `bv` | low | 569 | 36.9 | +0.78 ± 0.73 | 23.6% | 24.8% | −0.22 | 48.7% |
  | | mid | 430 | 41.0 | −0.16 ± 0.82 | 21.9% | 24.7% | −0.10 | 48.6% |
  | | high | 439 | 44.1 | +0.27 ± 0.77 | 22.1% | 22.8% | −0.15 | 46.2% |
  | Foul pressure `fp` | low | 617 | 38.2 | +0.75 ± 0.69 | 23.8% | 23.5% | +0.12 | 48.1% |
  | | mid | 387 | 40.6 | −0.37 ± 0.80 | 21.7% | 24.3% | −0.47 | 48.3% |
  | | high | 434 | 43.1 | +0.41 ± 0.83 | 21.7% | 24.9% | −0.30 | 47.2% |
  | FT% gap `fg` (fav − dog) | low | 464 | 40.4 | −0.90 ± 0.75 | 18.8% | 25.9% | −0.77 ± 0.55 | 46.6% |
  | | mid | 434 | 40.6 | +1.51 ± 0.82 | 25.1% | 22.6% | +0.03 ± 0.55 | 48.8% |
  | | high | 540 | 40.0 | +0.47 ± 0.74 | 23.9% | 23.9% | +0.21 ± 0.51 | 48.3% |

  - Correlations over all 1,612 games:
    - `bv` → realised FTA 0.255, `fp` → realised FTA 0.179.
    - `bv` → total residual 0.009, `fp` → total residual 0.011.
    - realised FTM → total residual 0.387.
    - `fg` → margin residual 0.037.
    - as-of FT% → realised game FT% 0.134.
  - Walk-forward Brier (P2). Over +12: cell 0.17621 vs base 0.17516. Under −12: 0.18390 vs 0.18337. Both are worse.
  - "NO Over +12" hit 77.4% and "NO Under −12" 75.9% overall. These are offsets from the close, not Kalshi rungs.
  - Mirror test, the closeout: favourite FT% edge within spread bands (P3, full-sample cuts):
    - Spread over 6: top minus bottom tercile +1.97 ± 1.03 points of margin residual (cover 52.8% vs 45.6%).
    - Spread 6 or under: −0.83 ± 1.14.
    - The sign flips between bands. With about 22 looks in this brief, z 1.9 is within noise. Logged for Maya; not a lead.
- **Expected effect on legs.** Nil on tails and spreads. On player floors, CLA-518 found the foul-prone-opponent DiD is −0.4 ± 2.9; the main effect is the implied total.
- **Live relevance.** None: NCAAB is excluded from live tickets by standing order.
- **Test plan.** Closed. If the closeout cell is revisited, it needs walk-forward cuts, date-clustered SEs and the 2027–28 season as the out-of-sample check. Any pre-registration must count it as a new ledger entry.

### 5.4 NFL: defensive penalties → automatic first downs

- **Analog.** A defensive holding, pass-interference or roughing penalty extends a drive for free. That is the closest "power play".
- **Data.**
  - `CLA-518_scripts/nfl_g518.jsonl`: 89 ESPN games, weeks 7–16 of 2026, with team `firstDownsPenalty` and penalty yards.
  - Closing lines: `CLA-073_scripts/nfl.jsonl`, nflverse.
  - Play text with penalties exists in `data/raw/grading/espn_nfl_*.json`, used for the post-mortem design.
  - nflverse player weekly CSVs carry no penalty fields.
- **New test (P6, mechanism only).** 79 joined games:
  - Penalty first downs average 3.43 per game.
  - Realised penalty first downs → total residual 0.212; penalty yards → total residual 0.143.
  - Penalty-FD differential → home margin residual −0.067; penalty-yard differential → −0.08.
- **Link (a).** CLA-518 measured as-of persistence at r −0.04 (conceded) and −0.15 (committed), n 98. There is nothing to forecast.
- **Expected effect on legs.** Nil pre-game. Some yardage-floor misses and NO-ceiling losses are penalty-extended drives, which is a post-mortem label.
- **Test plan.** Do not build a selector. Post-mortem: parse play text for `PENALTY` plays that produce a first down on the drive containing the decisive yards or score. Tag the leg if removing those drives flips it (§8.2).

### 5.5 NCAAF: penalty yards

- **Analog.** Penalty yards drawn minus committed: field position and free first downs.
- **Data.** `CLA-518_scripts/cfb_g518.jsonl` (314 summaries) joined to `CLA-062_scripts/gx.jsonl` closes. Each team needs at least 3 prior games: n 92, Nov 21 – Dec 26.
- **New test (P5).**
  - Expected free yards (sum) → realised penalty yards 0.268.
  - Realised penalty yards → total residual 0.003.
  - Expected sum → total residual −0.184 (SE ≈ 0.10).
  - Expected home-minus-away free yards → home margin residual −0.113.
  - Realised differential → margin residual −0.135.
  - Teams expected to gain at least 10 more free yards covered 42% (n 19, +1.3 ± 2.3); those expected to lose at least 10 covered 62% (n 26, +7.3 ± 3.3).
  - Both point *against* the hypothesis on tiny cells.
- **Link (b) fails.** Penalty yards do not move totals at all. Plausibly they are absorbed within drives, and leading teams commit more penalties.
- **Expected effect on legs.** Nil. Bowl season adds layoffs and opt-outs that dwarf any penalty signal (CLA-062).
- **Test plan.** Closed.

### 5.6 MLB: walks as free baserunners

- **Analog.** Walks and HBP are free baserunners: the "power play" for the offence. For pitcher strikeout floors, the channel is walk-driven pitch counts that shorten the start.
- **Data.**
  - `CLA-255_scripts/pg_2026.jsonl`: per pitcher-appearance BB, PA and pitches for 2026, from Statcast.
  - `CLA-351_scripts/starters351.jsonl`: real 2026 Kalshi strikeout ladders, with the `tight` rung's ask, mid and outcome.
  - No MLB totals table was used. MLB is out of season, so no live MLB legs exist until spring 2027.
- **New test (P7, P8).** Starters with at least 40 prior PA and a tight rung at mid ≥ 0.85: n 1,965. Overall hit 92.0% vs mid 91.4%.

  | As-of BB/PA tercile (cuts 7.39%, 8.78%) | n | hit | mid | ask | hit − mid | 1st half gap | 2nd half gap | P/PA |
  |---|---|---|---|---|---|---|---|---|
  | low (control-heavy) | 655 | 90.5 | 91.4 | 92.5 | −0.9 ± 1.1 | −0.9 | −0.9 | 3.83 |
  | mid | 655 | 93.3 | 91.4 | 92.6 | +1.9 ± 1.0 | +2.4 | +1.4 | 3.85 |
  | high (walk-prone) | 655 | 92.2 | 91.4 | 92.6 | +0.8 ± 1.0 | +1.7 | +0.1 | 3.93 |

  - Walk-forward (P8, 1,662 legs, 128 dates from May 20): Brier mid 0.07596, mid + prior cell gap 0.07632, which is worse.
  - High-BB starters hit 91.5% against mid 91.4%; low-BB starters hit 90.7% against 91.4%.
  - Mids are identical across terciles, and so are outcomes within about 2 SE.
  - The cell pattern runs against the hypothesis (walk-prone is not worse).
  - CLA-517's P/PA shadow note (−2.3 ± 1.7 vs mid) is not reproduced through walks.
- **Expected effect on legs.** Nil on K floors. Untested on hitter legs (runs, RBI, total bases vs walk-prone opponents) and on game totals, because no MLB closing totals extract was used. Both are priced by any total model that uses opponent BB%. Expect null.
- **Test plan (spring 2027).** Log as-of opponent-starter BB% on hitter Runs/RBI YES props and on totals in shadow. Promote only under §8.4.

## 6. Impact by leg class (priority order of the brief)

| Leg class | Effect of this family | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | None measured in any sport. NHL has no `*PROT` series, so NHL YES player props stay off Kalshi tickets; NBA FT-dependence is placebo-matched (CLA-518). The ruling `*PROT` rule stays: YES at 96c+ (memory index) | None |
| Right-tail breakouts | NHL 2+ point tail calibrated to Poisson in both PP-exposure halves; NBA/NCAAB FT volume does not separate player tails (CLA-518) | None |
| Independent extreme tail-total boosters | NBA, NCAAB, NHL, NFL and NCAAF free-possession forecasts carry no total-residual signal; walk-forward Brier worse | Do not add whistle or PP filters; price the existing NHL referee veto (§7) |
| Dabble 16-leg accuracy | No Dabble leg file after mid-December on disk; CLA-155's Dabble Less shadow cell (72.9% vs 54.0%) ran −16.5 ± 3.7 on the Dec 26 Kalshi forward day (CLA-245). Slips stay exactly 16 legs | Descriptor only; no ranking input |
| Combo multiplier efficiency | NHL same-unit correlation 0.21 is the one structural fact. NBA same-game player legs are independent vs mid (CLA-348) | Keep CLA-340's exposure ledger in shadow; no repricing |
| Pre-bet audit | Nothing to veto | None |
| Post-mortem | Free possessions explain a large share of NO misses (NHL 30–36%) and K-floor exits | Wire the log-only `free_possession_driven` tag (§8.2) |

Exposure rule unchanged: if a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Nothing here interacts with that.

## 7. Production observation: the NHL referee-crew booster veto (no change made)

**Verified in code** (current working tree, read 2026-12-28 ~01:10 PT):

- `research/live_snipe/tail_total_boosters.py:40-42` sets `NHL_REF_MAX_Z = 1.0`, `NHL_REF_MAX_PP_OPP_IDX = 0.15` and `NHL_REF_MAX_PIM_IDX = 0.75`.
- `check_nhl_referees` (`:899-935`) adds `nhl_high_penalty_ref_crew` when any crew index crosses those values (`:923-934`).
- Under `strict` it adds `nhl_ref_data_missing … fail-closed` when the crew or its index is absent (`:910-921`).
- It is called from the NHL tail-total evaluator at `:977`.
- The crew data come from `research/context/<date>.json` via `load_nhl_referee_crews` (`:629`).

**Evidence against the veto.**

- Expected game penalties predict realised ones at only r 0.15, and expected PP goals predict the total at r 0.02.
- Referee-crew whistle features were null in four briefs.
- So the veto removes NO Over 9.5+ boosters with no measured hit-rate gain, and the fail-closed branch removes more whenever crew data are late.

**Why it stays as is.** The runbook's standing order explicitly says boosters are "filtered by goalies, xG, and referees", and research workers may not change live code. The filter stays unless Blaine says otherwise.

**Shadow counterfactual (proposed, research-only).**

1. For every NHL tail-total NO candidate that passes all other checks, record whether `check_nhl_referees` returned a reason, and which one (`high_penalty` vs `data_missing`).
2. After settlement, compare the hit rate of ref-vetoed against non-vetoed candidates within the same rung and ask band.
3. Report the booster-supply cost: candidates lost per slate, and the expected ticket multiplier forgone at the vetoed legs' asks.
4. Recommend removal to Blaine only if vetoed legs hit at least as well as kept legs over at least 300 candidates with a 95% CI on the difference that excludes −2 pp. Keep it if vetoed legs hit worse at t ≥ 2.

## 8. Implementable outputs

### 8.1 Feature definitions (shadow only, all as-of, strictly prior games)

| Name | Sport | Definition | Shrinkage / minimum |
|---|---|---|---|
| `fpv_xfta` | NBA | `(ownFTA_A + allowedFTA_B)/2 + (ownFTA_B + allowedFTA_A)/2`, team means | ≥ 5 prior games each |
| `fpv_bv` | NCAAB | `((ftr_F+dftr_D)/2)·ftp_F + ((ftr_D+dftr_F)/2)·ftp_D` | priors 10 games (FTr), 12 (FT%) |
| `fpv_fp` | NCAAB | `pfr_F + pfr_D` (fouls per possession) | prior 10 |
| `fpv_xppg` | NHL | CLA-155/245 expected PP goals (PP-creating penalties × league PP%) | as CLA-245 |
| `fpv_pp1` | NHL | `1 − exp(−pp_points_rate)` for the skater | as CLA-245 |
| `fpv_xfd_pen` | NFL | team mean penalty first downs drawn + opponent mean conceded | ≥ 4 prior games |
| `fpv_xpy` | NCAAF | `(drawn_X + committed_Y)/2` penalty yards | ≥ 3 prior games |
| `fpv_bbr` | MLB | `(BB + 8.5)/(PA + 100)` for the starter, current season | ≥ 40 prior PA |

Rank labels are expanding-window terciles of each feature on strictly earlier dates. Fixed cut points drift (CLA-245: 41% of December labelled "low"), so use ranks forward.

### 8.2 Post-mortem tag `free_possession_driven` (the one output worth wiring, log-only)

The rule: a settled leg is tagged when removing the realised free-possession contribution would flip its outcome.

| Sport | Leg type | Free-possession contribution removed |
|---|---|---|
| NHL | points legs | PP points (`actpp`, as in CLA-434's `v0`) |
| NHL | team totals | PP goals |
| NBA/NCAAB | points legs | FT points (FTM) |
| NBA/NCAAB | totals | FTM in the final 2:00 when the margin was ≤ 8 (intentional-foul window; needs play-by-play) |
| NFL/NCAAF | yardage legs and totals | yards and points on drives extended by a penalty first down |
| MLB | K floors | tagged when the start ended at or below the floor and BB ≥ 3 or pitches/PA ≥ 4.2 (a walk-driven exit) |

Prototype (Python, **not executed**: the runner refuses Python; the logic mirrors CLA-434's jq tagger):

```python
# cla526_fpv_postmortem.py -- research/shadow only; reads settled legs + box extracts; writes JSONL.
SCHEMA = "cla526.fpv.pm.v1"

def flips(side, threshold, actual, removed):
    """True if removing `removed` units from `actual` changes the leg outcome.
    YES leg wins when actual >= threshold; NO leg wins when actual < threshold."""
    won = (actual >= threshold) if side == "yes" else (actual < threshold)
    won_wo = ((actual - removed) >= threshold) if side == "yes" else ((actual - removed) < threshold)
    return won != won_wo, won, won_wo

def contribution(leg, box):
    s, kind = leg["sport"], leg["kind"]
    if s == "nhl" and kind == "player_points": return box["pp_points"]
    if s == "nhl" and kind == "game_total":    return box["pp_goals_total"]
    if s in ("nba", "ncaab") and kind == "player_points": return box["ftm"]
    if s in ("nba", "ncaab") and kind == "game_total":    return box.get("ftm_late_close", 0)
    if s in ("nfl", "ncaaf") and kind in ("player_yards", "game_total"):
        return box.get("penalty_extended_drive_units", 0)
    if s == "mlb" and kind == "pitcher_k":
        return None  # exit-type tag, handled below
    return 0

def tag(leg, box):
    out = {"schema": SCHEMA, "ticker": leg["ticker"], "sport": leg["sport"], "side": leg["side"],
           "threshold": leg["threshold"], "actual": leg["actual"], "ask": leg.get("ask"),
           "mid": leg.get("mid"), "fpv_rank": leg.get("fpv_rank")}
    if leg["sport"] == "mlb" and leg["kind"] == "pitcher_k":
        exit_walk = box["bb"] >= 3 or (box["pitches"] / max(box["pa"], 1)) >= 4.2
        missed = leg["actual"] < leg["threshold"]
        out.update(removed=None, flips=bool(missed and exit_walk), won=not missed,
                   miss_cause=("free_possession_driven" if missed and exit_walk else None))
        return out
    rem = contribution(leg, box) or 0
    f, won, won_wo = flips(leg["side"], leg["threshold"], leg["actual"], rem)
    out.update(removed=rem, flips=f, won=won, won_without=won_wo,
               miss_cause=("free_possession_driven" if (not won and f) else None))
    return out
```

Tests to write with it:

- A NO 2+ points leg with 2 points, 1 of them on the PP, is tagged.
- The same leg with 3 points, 1 on the PP, is not tagged: removing the PP point still leaves the leg lost.
- A YES 20+ points leg with 22 points and 4 FTM is not tagged: it was won.
- An MLB 6+ K floor with 5 K, 4 BB and 95 pitches over 22 PA is tagged.
- A missing `box` field yields `removed = 0`, not a crash.

### 8.3 Shadow-output schema `cla526.fpv.shadow.v1` (one row per candidate leg, written pre-game)

```json
{"schema":"cla526.fpv.shadow.v1","asof_utc":"…","slate_date":"YYYY-MM-DD","sport":"nba|nfl|nhl|ncaab|ncaaf|mlb",
 "event_id":"…","ticker":"…","side":"yes|no","kind":"player_points|game_total|pitcher_k|player_yards|spread",
 "features":{"fpv_xfta":null,"fpv_bv":null,"fpv_fp":null,"fpv_xppg":null,"fpv_pp1":null,"fpv_xfd_pen":null,"fpv_xpy":null,"fpv_bbr":null},
 "rank":{"name":"fpv_bv","tercile":0,"cuts":[0.0,0.0],"n_prior":0},
 "quote":{"ask":0.0,"bid":0.0,"mid":0.0,"width":0.0},
 "ref_veto":{"applies":false,"reason":null},
 "live_use":false}
```

`live_use` is always false. The post-mortem row (`cla526.fpv.pm.v1`) joins on `ticker` after settlement.

### 8.4 Promotion criteria (unchanged house rules, with the sizes this family would need)

1. **Pre-registration.** One feature, one direction, one leg class, frozen thresholds. Every variant counts in the multiple-testing ledger.
2. **Forward test** on legs after the registration date, excluding the sealed holdout. All three are required:
   - t ≥ 3.0 on (hit − mid), with SEs clustered by date.
   - Walk-forward ΔBrier < 0 versus the mid, with a date-clustered 95% CI excluding 0.
   - Better on at least 60% of dates.
3. **Controls.**
   - A band-matched random veto (CLA-434's hash placebo) must fail to replicate.
   - Placebo stat legs of the same players must not show the same shift (CLA-518's lesson).
   - The NCAAB-excluded and Protected-under-96c-excluded re-runs must keep the sign.
4. **Sample size.** On a 90% leg the per-leg SD of (y − mid) is about 0.30, so t 3 needs about (0.9/δ)² legs:

   | Effect size δ | Legs needed |
   |---|---|
   | 2 pp | ≈ 2,000 |
   | 1 pp | ≈ 8,100 |
   | 0.5 pp | ≈ 32,000 |

   The measured upper bounds for this family are about 0–1 pp, so no candidate is reachable in one season.
5. **Sign-off.** Blaine sees it and says yes before anything touches live parlays, Dabble slips or model code.

## 9. Multiple-testing ledger entries (this brief)

| ID | Sport | Hypothesis | Looks | Best |z| | Result |
|---|---|---|---|---|---|
| CLA-526-H1 | NCAAB | bonus value `bv` → total residual / ±12 tails / margin | 4 | 0.5 | null; WF Brier worse |
| CLA-526-H2 | NCAAB | foul pressure `fp` → same | 4 | 0.3 | null |
| CLA-526-H3 | NCAAB | FT% gap `fg` → margin / cover (all, two spread bands) | 3 | 1.9 (spread > 6, full-sample cuts) | noise; Maya only |
| CLA-526-H4 | NBA | expected FTA / fouls → total residual and ±15 tails | 4 | 0.9 | null |
| CLA-526-H5 | NCAAF | expected free penalty yards → total / margin | 3 | 2.2 (reversed sign, n 26) | null |
| CLA-526-H6 | NFL | realised penalty FD / yards → total, margin (mechanism) | 4 | descriptive | (a) fails per CLA-518 |
| CLA-526-H7 | MLB | starter BB% → K floor vs mid (full-sample and WF) | 2 | 1.9 (mid tercile, wrong shape) | null; WF Brier worse |

About 22 looks in all. Under the null the expected maximum |z| is about 2.0–2.3, which matches the largest cells seen. Nothing goes to Devon.

## 10. Limitations and what I could not verify

- **NBA sample.** Only 266 lined 2026-27 games are on disk in the CLA-067 extract, so the NBA rejection is at z ≈ 2.0, not 3.6. The closing totals come from ESPN pickcenter and are not audited.
- **NCAAF.** The penalty test has n 92 and is underpowered. Its value is the mechanism null (r 0.003), not the forecast cells.
- **NFL.** Only mechanism sizes are new here. Persistence is taken from CLA-518 (n 98).
- **MLB.** The test covers strikeout floors only, on the `tight` rung as defined in CLA-351. Hitter-leg and totals analogs are untested here.
- **Standard errors.** All new SEs are i.i.d. Date clustering would widen them, which does not change any null verdict.
- **Endogeneity.** The realised free-possession correlations in link (b) include late intentional fouling and overtime. They overstate the causal size, which makes the link (c) rejection conservative.
- **Line numbers.** The `tail_total_boosters.py` line numbers are from the working tree at about 01:10 PT on Dec 28. Other agents edit production files mid-session; re-check before acting. I could not run `git log` on that file in this session because the command was refused.
- **Dabble.** No Dabble leg file after mid-December was read, so Dabble effects are inferred from Kalshi and box data.

## 11. Files

- Report: `research/claude_architect/reports/cla-526_cross_sport_transfer_penalty_and_power_play_value.md`.
- Scripts and outputs in `research/claude_architect/reports/CLA-526_scripts/`:
  - `README.md` holds the programs verbatim, definitions and run notes.
  - Outputs: `res_ncaab_bonus.json`, `res_ncaab_bonus_wf_brier.json`, `res_ncaab_ftgap_spread.json`, `res_nba_ft_env.json`, `res_ncaaf_pen.json`, `res_mlb_bb_floor.json`, `res_mlb_bb_wf_brier.json`.
- Inputs reused: `CLA-061_scripts/feat.jsonl`, `CLA-067_scripts/pg.jsonl`, `CLA-073_scripts/nba27.jsonl` and `nfl.jsonl`, `CLA-062_scripts/gx.jsonl`, `CLA-518_scripts/cfb_g518.jsonl` and `nfl_g518.jsonl`, `CLA-255_scripts/pg_2026.jsonl`, `CLA-351_scripts/starters351.jsonl`.
- Prior NHL-07 reports: `cla-155_walk_forward_validation_penalty_and_power_play_value.md`, `cla-245_implementation_prototype_penalty_and_power_play_value.md`, `cla-340_leg_selection_rules_penalty_and_power_play_value.md`, `cla-434_failure_mode_and_post_mortem_review_penalty_and_power_play_v.md`.
- Cross-sport siblings: `cla-517_cross_sport_transfer_foul_trouble_rate.md` and `cla-518_cross_sport_transfer_opponent_free_throw_drawing_and_ctg_usa.md`.
