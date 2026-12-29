# CLA-198 — Walk-forward validation: "Queued for Freebuff Pro"

**Worker:** Claude Architect, Worker 3 · **Written:** 2026-12-27 (session 02:05–02:36 PST) · **Status:** research only, nothing wired, shadow stake $0.00

**Source of the topic:** the last section of `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 64–67). It is a list of three study IDs that the gap audit sent to the Freebuff queue: EXT-001, EXT-002 and EXT-003.

---

## 1. Verdict

**Promote nothing to production. Reject all three queued studies as ways to pick or re-price 90%+ legs. Keep one new shadow check (a side-specific tail table for NFL and MLB game totals) and two log-only tags.**

None of the three Freebuff studies ever produced a result: the daemon closed all three sessions on Dec 23 with no output, and the queue still shows them as `launched` (section 2). I therefore tested the hypotheses themselves, chronologically, on files on disk. Three sibling briefs had already tested most of the underlying ideas (CLA-189, CLA-190, CLA-191), and two more that overlap EXT-003 finished while this one was running (CLA-194, CLA-195). This brief adds the parts they left open (game totals in six sports with a market check, and the goalie prior on real NHL legs), re-runs the EXT-003 band test independently, and gives one verdict per queued study.

| Queued study | Claim | New test in this brief | Result | Verdict |
|---|---|---|---|---|
| **EXT-001** Median-to-mean inversion for alt rungs (Unabated) | The main line is a median; pricing alt rungs from a mean-centred curve misprices the tails | Six sports, 16,734 games: is the closing total a median, and does a side-specific tail table beat a symmetric one on later games? Then: do Kalshi's own NFL ladders already price the gap? | True in MLB and NFL, absent in NBA and NCAAB, unresolved in NCAAF and NHL. NFL: beyond 14 points the over tail is 2.5–2.9 points fatter than the under tail in 10–11 of 12 seasons. Kalshi's NFL ladder prices it almost exactly (10.3% against 7.7% at 17 points; realized 10.4% against 7.5%) | **Reject** for any quoted rung. **Shadow** a side-specific tail table for NFL and MLB totals, as a replacement for the symmetric formula in audits |
| **EXT-002a** Per-stat decay half-lives (DARKO), NBA | Each stat should decay at its own rate | None needed: three independent runs agree, including the partial log of the Freebuff run itself | Minutes want a 2-game half-life and per-minute rates 20–40 games. On 90c+ legs the projection loses to the mid | **Reject** as a leg input. Model-side shadow only (unchanged from CLA-189) |
| **EXT-002b** NHL starting-goalie probability prior | A "who starts" probability should move NHL legs before goalies are confirmed | First test on real legs: 2,082 Kalshi NHL points legs joined to a walk-forward starter probability | No effect. NO legs at 90c+ against a likely backup hit 96.3% against a 91.9c mid, the opposite of the hypothesis. A walk-forward tilt is worse than the plain mid at 90c+ (Brier +0.00028 ± 0.00020). Scored at listing time against the first quote, it is also worse (+0.00018 ± 0.00020) | **Reject.** Log the tag only |
| **EXT-003** Sharp-trader execution: 50–70c entry band, below-30c exclusion, maker-NO tail, probe-then-maker | Entry price band and resting orders carry the edge | 28,537 tight Kalshi legs by price band, a Dec 26 holdout, 4,334 placed legs, and a walk-forward band shift | 50–70c legs return −0.3% ± 1.6% at the ask (the source claims +15% to +31%). A band shift is worse than the plain mid (Brier +0.00005 ± 0.00002). The only stable number is the half-spread: 90c+ legs hit 0.9 points under the ask and 1.2 points over the bid. CLA-194's shadow replay of resting bids found the legs that fill hit 1.8 points less often than those that do not: cheaper per contract, worse legs for a parlay | **Reject** as leg selection, and on the replay evidence as execution too. No real resting fills exist on disk to confirm. Log quote role |

What this means for winning legs:

- **Tail-total boosters.** The one finding with money attached. In NFL, a YES-over floor 17 points under the closing total hit 92.9% on later seasons, and a NO-over ceiling 17 points above it hit 89.4%. The live symmetric formula (`research/live_snipe/prewarm_pool.py:863, 893–897`, NFL SD 13.5) claims 89.9% for both. It is right on ceilings and 2.6 points too low on floors. Kalshi's ladder already charges for the difference, so there is no free edge at a quoted rung. The gain is in grading: an audit that uses the symmetric formula under-rates NFL floors and, past 21 points, over-rates NFL ceilings by 0.9 points. MLB has the same shape and is larger (ceilings 86.3%, floors 92.7% at 5.25 runs).
- **Protected star floors and NO ceilings on player props.** Nothing in the three studies improves them. The standing rules are unchanged: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop.
- **Right-tail breakouts.** Not addressed by any of the three studies. No result.
- **Dabble 16-leg slips.** None of the three applies: Dabble posts one line per prop and has no order book. CLA-189 already scored the nearest idea on 419 Dabble legs.
- **Combo multiplier efficiency.** The cost of taking the ask compounds. At the 90c+ band averages (hit 94.0%, ask 94.9c, mid 93.8c), a $10.00 ticket of sixteen independent legs is worth $8.59 at asks and $10.35 at mids, before any RFQ haircut.
- **Pre-bet and post-mortem audit.** Three fields to log (section 8): the tail side gap for NFL and MLB totals, the opposing-goalie start bucket, and the price band with quote role.

---

## 2. What the topic is

The auto-replenisher turns each heading of a discovery note into a brief. This heading holds three queue IDs and no hypothesis text of its own:

```
## Queued for Freebuff Pro
- EXT-001 — Unabated median-to-mean inversion for alt-rung pricing
- EXT-002 — DARKO per-stat decay half-lives + NHL starting-goalie probability prior
- EXT-003 — Reverse-engineered sharp-trader execution: probe-then-maker accumulation,
            50–70c entry band, <30c exclusion, maker-NO tail vs YES-biased flow
```

The hypotheses are in the body of the same audit (lines 24–25, 30, 32, 48–50).

### 2.1 State of the three queued studies

| ID | Queue status (`research/freebuff_runs/queue/queue.json`) | Session log (`research/freebuff_runs/logs/EXT-00x_*.status.json`) | Output on disk |
|---|---|---|---|
| EXT-001 | `launched` | Closed by the daemon, Dec 23 23:30 PST, after 4,396 s: "stuck … no child work; last study write never" | None |
| EXT-002 | `launched` | Closed by the daemon, Dec 23 23:03 PST, after 2,248 s | A 111 KB script and a run log. The script finished its NBA stage and crashed in the NHL stage (`ext002_darko_per_stat_halflife_and_nhl_starting_goalie_prior.py:1303`, `round()` on a missing log-loss). No report, no JSON, empty work folder |
| EXT-003 | `launched` | Closed by the daemon, Dec 23 23:50 PST, after 1,921 s: "last study write never" | None |

Two consequences:

1. There is no Freebuff result to validate. This brief validates the hypotheses directly.
2. The queue is stale. All three items read `launched`, none has a live session, and their prompt files are deleted from the working tree of `research/freebuff_runs/queue/`. The prompts are still in git (`git show HEAD:research/freebuff_runs/queue/EXT-001_unabated_median_to_mean_inversion_alt_rungs.txt`, and likewise for the other two). Section 9 recommends a disposition for each so that Freebuff Pro time is not spent re-running questions that are now answered.

### 2.2 What the queued prompts asked for, and what is now covered

I read the three prompts from git after my first tests had run, and added two tests they name (the goalie prior at listing time, and NHL points rungs). Each prompt also set a rule this desk cannot meet from readable files: full-season folds (train 2023-24, test 2024-25; train through 2024-25, test 2025-26), with December 2026 as a check only. Priced Kalshi legs exist on disk for December 2026 alone, and the multi-season prop panels are in parquet files this runner cannot open. So every leg-level result below, here and in the sibling briefs, comes from the window the prompts call secondary. The game-total tests in section 4 do span full seasons.

| Prompt item | Covered by | Not covered |
|---|---|---|
| EXT-001: invert the main line as a median, as a mean and as a fitted blend; re-price every alt rung; compare with market alt prices (NBA threes, assists, rebounds; NHL shots and points; NFL receiving yards) | NBA ladders, Dec 2026: CLA-189, CLA-191. NHL points rungs: section 4.6. Game totals, six sports, multi-season: sections 4.1–4.5 | NHL shots and NFL receiving-yard ladders (no graded rungs on disk). Season folds for props. Post-fee return |
| EXT-002 A: half-life per stat from the grid 2, 5, 10, 20, 40, 80 games; minutes error; prop calibration on lowered YES rungs and tail NO rungs | Half-life choice and minutes error on the prompt's own grid and folds: the Freebuff partial log (5.1). Leg calibration, Dec 2026: CLA-189, CLA-190 | Season-fold prop calibration. The Freebuff script computed it and lost it in the crash |
| EXT-002 B: goalie-start probability; test NHL shots, points and saves props **at listing time** | Start model: CLA-189, CLA-190. Points legs at the last quote and at the first quote: section 5.2 | Shots and saves props (none in the tracker) |
| EXT-003, 1: taker probe, then resting bids 1–2c better | Shadow replay of resting bids: CLA-194 | The probe step. Real fills. Fees |
| EXT-003, 2: 50–70c and 45–80c bands, exclude under 30c | Section 6.1–6.4; CLA-194; CLA-195 | Season folds |
| EXT-003, 3: resting NO at 80c+ against YES-biased flow | Side calibration: CLA-189, CLA-191, CLA-195. Fill selection: CLA-194 | Real fills by side |
| EXT-003, 4: sportsbook fair minus Kalshi price of 3c or more | NCAAB game lines: CLA-195 (legs with a 3+ point gap hit 2.8–4.2 points under the ask), CLA-194 (learned weight on the book 0.05) | Player props (no readable book prop prices) |

### 2.3 Standing rules, as applied here

- **Six core sports only.** The trader behind EXT-003 is a tennis and soccer account on another venue. I used none of that data. I tested its rules only on our own NBA, NHL, NCAAB and NFL legs.
- Nothing here changes ticket construction. Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop.
- A Dabble slip is always exactly 16 legs. No Dabble change is proposed.
- If a shadow flag ever removes a ceiling leg, the replacement is a different player or game, never a tighter rung on the same one. The same holds when a safer rung is at its exposure cap.
- Hit probability and calibration come before quoted value. Every test below is scored on realized hit rate and Brier score.
- Stakes are in dollars. Every shadow row carries `shadow_stake_usd: 0.0`.
- I opened no database, edited no production file, placed nothing, sent no RFQ, and committed nothing.

---

## 3. Data and method

Python and DuckDB are refused in this runner, so every number comes from single-line `jq` programs over JSON extracts saved by earlier briefs. The programs and check values are in `research/claude_architect/reports/CLA-198_scripts/README.md`. The Python prototype beside it was written by hand and never executed.

| Dataset | Rows | Dates | Used for |
|---|---:|---|---|
| Graded Kalshi tracker legs with last pre-game bid and ask (`CLA-182_scripts/panel.jsonl`) | 31,103 (NBA 14,341; NCAAB 14,626; NHL 2,136); 28,537 with a tight quote | Dec 3–25, 2026 (21 slate dates) | EXT-003 bands, EXT-002b |
| Dec 26 legs (`CLA-174_scripts/panel_dec26.jsonl`) | 1,229 tight (NBA 942, NHL 287) | Dec 26 | holdout date for the band table |
| Unique placed legs (`CLA-182_scripts/placed_status.jsonl`) | 4,334 (NBA 2,820; NHL 764; NCAAB 634; NFL 116) | Dec 1–23 | EXT-003 on real fills |
| Walk-forward NHL starter probability (`CLA-190_scripts/nhl_goalie_start_wf.jsonl`) | 3,184 team-games | Oct 27, 2025 – Dec 22, 2026 | EXT-002b |
| Closing total and final total by game (`CLA-113_scripts/games_*.jsonl`) | 16,734 (MLB 10,453; NFL 3,256; NCAAB 2,233; NBA 344; NCAAF 309; NHL 139) | MLB 2021–2025, NFL 2015–2026, others 2026-27 | EXT-001 |
| Kalshi NFL and NCAAF total ladders, bid and ask per rung (`data/raw/weekend_football/20261226T1820/`) | 247 NFL rungs and 400 NCAAF rungs; 13 NFL and 19 NCAAF games have tight quotes on both sides of a 50% rung | one pre-game snapshot | EXT-001, market check |

Terms:

- **YES floor**: a YES leg on "k or more", priced 90c or higher. **NO ceiling**: a NO leg on "k or more", priced 90c or higher.
- **Mid**: average of the last pre-game bid and ask on the leg's own side. **Tight**: bid–ask width of 5c or less.
- **Brier score**: mean squared gap between a probability and the 0/1 result. Lower is better. A difference is "new rule minus benchmark", so a negative number favours the new rule.
- **± and bracketed figures** are standard errors clustered by slate date, except in section 4, where games are the unit and errors are per game or across seasons, as stated.

**Walk-forward rule.** Every fitted quantity (tail frequency, band shift, tilt coefficient, starter probability) uses only games or slate dates strictly before the one it is scored on, with an expanding window. Prices are the last pre-game quote.

**Benchmark.** For Kalshi legs the benchmark is the tight mid. It is calibrated on this panel: 9,312 tight legs at 90c+ hit 94.0% against a 93.8c mid (+0.16 ± 0.21) and a 94.9c ask (−0.92 ± 0.24).

---

## 4. EXT-001 — is the main line a median, and does it matter?

The claim has two parts. First, a book's main line sits at the median of the outcome, not the mean. Second, a tail rung priced from a curve centred on the line is therefore wrong. For player-prop rungs both sibling briefs already answered the second part: re-deriving an outer rung from the near-50% rung is worse than reading the outer rung's own mid (CLA-191: Brier +0.00092 ± 0.00034 on 3,116 NBA legs; CLA-189: the median and mean readings tie on floors and neither beats the mid). CLA-191 also found the effect in MLB totals and not in NFL totals, using a count model.

What was left open is a model-free answer for game totals in all six sports, and whether the market already prices it. Game totals matter because tail-total boosters are drawn from them.

### 4.1 Final total minus closing total, six sports

Residual = final total (overtime included) minus closing total.

| Sport | Games | Span | Mean residual (SE) | Median | SD | Skew | Over % | Under % |
|---|---:|---|---|---|---|---|---|---|
| MLB | 10,453 | Apr 2021 – Aug 2025 | **+0.42 (0.04)** | −0.11 | 4.39 | 0.75 | 48.6 | 50.9 |
| NFL | 3,256 | 2015 – Dec 25, 2026 | **+0.45 (0.23)** | −0.5 | 13.21 | 0.32 | 48.7 | 50.4 |
| NCAAF | 309 | Oct 27 – Dec 26, 2026 | +0.83 (0.83) | +0.5 | 14.59 | 0.18 | 51.1 | 48.9 |
| NHL | 139 | Nov 27 – Dec 21, 2026 | +0.10 (0.22) | +0.5 | 2.55 | 0.35 | 51.8 | 48.2 |
| NBA | 344 | Oct 20 – Dec 25, 2026 | −0.19 (0.94) | −0.5 | 17.41 | 0.07 | 49.1 | 50.9 |
| NCAAB | 2,233 | Nov 1 – Dec 23, 2026 | +0.03 (0.35) | −0.5 | 16.75 | 0.32 | 49.6 | 50.4 |

The closing total is a median in every sport (over and under each land within two points of 50%). The mean sits above it by 0.42 runs in MLB (ten standard errors) and by 0.45 points in NFL (two standard errors). In NBA and NCAAB the mean and the median coincide.

### 4.2 Walk-forward: side-specific tail frequency against a symmetric one

For each sport the games were sorted by date and cut into five equal blocks. Blocks 2 to 5 were scored with frequencies from all earlier blocks. The tail distance `d0` was fixed from the earlier blocks at 1.3 standard deviations, which puts a symmetric tail leg near 90%.

- **Ceiling leg**: NO on "over closing total + d0".
- **Floor leg**: YES on "over closing total − d0".
- **Symmetric claim**: one probability for both legs, from the average of the two earlier tail shares. This is what any curve centred on the line produces.
- **Side-specific claim**: each leg gets its own earlier tail share.

| Sport | d0 | Test games | Ceiling hit % | Floor hit % | Symmetric claim % | Side-specific claim % (ceiling / floor) | Brier change, ceilings (SE) | Brier change, floors (SE) |
|---|---|---:|---|---|---|---|---|---|
| MLB | 5.25 runs | 8,363 | **86.3** | **92.7** | 89.4 | 86.3 / 92.6 | **−0.00094 (0.00024)** | **−0.00101 (0.00018)** |
| NFL | 17.25 pts | 2,605 | **89.4** | **92.9** | 91.0 | 90.2 / 91.8 | −0.00019 (0.00011) | **−0.00027 (0.00009)** |
| NCAAF | 19.25–20.25 | 248 | 89.1 | 92.3 | 88.9 | 85.3 / 92.6 | +0.00192 (0.00159) | −0.00016 (0.00152) |
| NHL | 3.25 goals | 112 | 86.6 | 90.2 | 87.5 | 89.7 / 85.2 | +0.00129 (0.00195) | +0.00184 (0.00189) |
| NBA | 23.25 pts | 276 | 91.3 | 92.4 | 89.7 | 90.7 / 88.7 | +0.00017 (0.00054) | +0.00106 (0.00048) |
| NCAAB | 21.25 pts | 1,787 | 90.2 | 90.8 | 90.1 | 90.1 / 90.1 | +0.00007 (0.00006) | +0.00011 (0.00006) |

Standard errors here are per game. Reading:

- **MLB.** The side gap is 6.3 points and the side-specific table is calibrated on both sides. This reproduces CLA-191 (line-as-mean ceilings 2.3 points too high) and CLA-188 (live formula −2.55 on ceilings, +3.16 on floors) with a method that uses no distribution at all.
- **NFL.** The side gap is 3.5 points. The side-specific table closes about half of it and improves the Brier score on both sides (z −1.8 and −3.0). Section 4.3 examines it.
- **NBA and NCAAB.** No gap. A side-specific table fits noise and is slightly worse. EXT-001 is a no-op here.
- **NCAAF and NHL.** One season of 309 and 139 lined games. The point estimates lean the same way as NFL, and the errors are several times the effect. Not established.

### 4.3 NFL in detail

Upper tail = share of games finishing more than `d` above the closing total. Lower tail = share finishing more than `d` below it.

| Distance d | Upper tail % | Lower tail % | 2015–2020 (1,604 games) | 2021–2026 (1,652 games) | Mean season gap (SE over 12 seasons) | Seasons with upper > lower |
|---|---|---|---|---|---|---|
| 7.25 | 28.4 | 29.1 | 28.3 / 29.4 | 28.5 / 28.8 | −0.7 (1.5) | 6 of 12 |
| 10.25 | 22.1 | 20.9 | 22.1 / 21.7 | 22.1 / 20.0 | +1.3 (0.9) | 7 of 12 |
| 14.25 | 14.6 | 12.1 | 14.2 / 13.2 | 15.0 / 11.1 | **+2.5 (0.9)** | 10 of 12 |
| 17.25 | 10.4 | 7.5 | 10.2 / 8.1 | 10.5 / 6.8 | **+2.9 (0.6)** | 11 of 12 |
| 21.25 | 6.6 | 4.0 | 6.2 / 4.6 | 7.0 / 3.4 | **+2.7 (0.6)** | 11 of 12 |

Near the line the two sides are equal. From 14 points out, the over tail is fatter by 2.5 to 2.9 points, in both halves of the sample and in 10 or 11 of 12 seasons. The gap has widened since 2021.

Season walk-forward (test seasons 2018–2026, 2,455 games; frequencies from all earlier seasons):

| Distance | Ceiling hit % | Floor hit % | Symmetric claim % | Side-specific claim % (ceiling / floor) | Brier, ceilings (symmetric → side-specific) | Brier, floors |
|---|---|---|---|---|---|---|
| 14.25 | 85.0 | 88.5 | 86.5 | 86.1 / 86.9 | 0.1277 → 0.1275 | 0.1021 → 0.1019 |
| 17.25 | 89.4 | 92.9 | 90.9 | 90.0 / 91.9 | 0.0949 → 0.0947 | 0.0666 → 0.0663 |
| 21.25 | 93.4 | 96.4 | 94.5 | 93.6 / 95.4 | 0.0614 → 0.0613 | 0.0353 → 0.0350 |

Two points follow.

1. **The inversion EXT-001 proposes is the wrong tool for NFL.** Moving the centre of a normal curve from the line to the mean (+0.45 points, SD 13.2) gives tails of 10.2% and 9.0% at 17.25 points. The realized tails are 10.4% and 7.5%. A shift of the centre explains about 40% of the gap. The rest is skew, which a re-centred symmetric curve cannot produce. This is also why CLA-191's count-model test found "no difference" for NFL between the median and mean readings while the tails still differ by side. A side-specific empirical table captures both parts.
2. **Earlier seasons understate the current gap.** The side-specific claims (90.0 / 91.9 at 17.25) sit inside the realized values (89.4 / 92.9) because the gap grew. A table weighted toward recent seasons would do better. I did not tune that weight, to avoid fitting it in sample.

### 4.4 Does Kalshi already price it?

If the market's own ladder carried a symmetric curve, a tail-total booster on the floor side would be underpriced. It does not. From the Dec 26 pre-game snapshot I took each game's ladder, found the total where the YES mid crosses 50% (the market's median), and read the mids at equal distances on each side by linear interpolation between rungs.

| League | Distance | Games with rungs on both sides | Ladder-implied upper tail % | Ladder-implied lower tail % | Games with upper > lower | Realized, 2015–2026 (upper / lower) |
|---|---|---:|---|---|---|---|
| NFL | 14.25 | 12 | 14.9 | 12.4 | 12 of 12 | 14.6 / 12.1 |
| NFL | 17.25 | 12 | 10.3 | 7.7 | 12 of 12 | 10.4 / 7.5 |
| NCAAF | 14.25 | 5 | 16.8 | 12.7 | 5 of 5 | no multi-season table on disk |
| NCAAF | 17.25 | 3 | 13.3 | 10.4 | 3 of 3 | — |

The NFL ladder matches twelve seasons of results to within 0.3 points on both sides. The market has the asymmetry. **There is no edge in applying EXT-001 to a quoted NFL total rung**, for the same reason there is none on a quoted player-prop rung: the rung's own mid already contains it.

Limits of this check: one snapshot, one week of games, no results. It is a price comparison, not a backtest.

### 4.5 What the live symmetric formula gets wrong

`research/live_snipe/prewarm_pool.py:893–897` (`normal_tail_under`) prices an alternate total from the main-line price with a normal curve and one SD per sport (`TOTAL_SD`, line 863: NFL 13.5, MLB 4.3). The file was unmodified in git at 02:17 PST and had 1,290 lines. With the main line at 50%, the formula gives the same probability to a ceiling and a floor at equal distance.

| NFL distance | Formula claim % (both legs) | Ceiling hit % (3,256 games) | Formula error, ceilings | Floor hit % | Formula error, floors |
|---|---|---|---|---|---|
| 14.25 | 85.4 | 85.4 | 0.0 | 87.9 | **−2.4** (formula too low) |
| 17.25 | 89.9 | 89.6 | +0.3 | 92.5 | **−2.6** |
| 21.25 | 94.2 | 93.4 | +0.9 | 96.0 | **−1.8** |

This agrees with CLA-188's finding for the same formula (NFL floors +1.8 points, far NFL ceilings −0.9) and gives the cause. In plain terms:

- Any audit or gate that grades an NFL **floor** booster with this formula rates it about 2.5 points below its true hit rate. A floor the formula calls 89.9% is a 92.5% leg, and the market quotes it near 92.3c.
- An NFL **ceiling** booster beyond 21 points is rated about 0.9 points too high.
- For MLB the errors are larger and in the same directions (section 4.2). MLB is out of season; the check should be ready for 2027.
- For NBA and NCAAB the formula is fine.

### 4.6 Quoted prop rungs: NHL points (new) and NBA (prior)

The prompt names NHL points among the right-skewed stats where the inversion should matter. The tracker panel has 214 skater-games (14 slate dates) with a tight NO quote on both "2 or more points" and "3 or more points". I solved a Poisson mean from the 2+ rung's mid and priced the 3+ rung from it, which is the inversion in its simplest form, and compared that with the 3+ rung's own mid.

| NO on 3+ points, 214 legs | Mean probability % | Hit % | Hit − probability (SE) | Brier |
|---|---|---|---|---|
| Rung's own mid | 90.4 | 88.3 | −2.1 (1.6) | 0.10492 |
| Poisson curve fitted to the 2+ rung | 90.4 | 88.3 | −2.1 (1.6) | 0.10523 |

Brier change, re-derived minus own mid: +0.00032 ± 0.00036. The two are the same number to a tenth of a point on average: Kalshi's NHL points ladder is already consistent with a count curve through its main rung, and a re-derived rung adds nothing. For NBA rungs CLA-191 found the re-derived outer rung worse than its own mid (+0.00092 ± 0.00034, 3,116 legs) and CLA-189 found the median and mean readings tied. On Kalshi every rung carries its own quote, so the inversion can only matter for a rung with no tight quote.

**EXT-001 verdict.** Reject the median-to-mean inversion as a pricer for any quoted rung, props or totals. Keep one shadow check: a side-specific, line-relative tail table for NFL and MLB totals, logged beside the symmetric formula and the mid (section 8.1). It beats the symmetric table out of sample in both sports and costs nothing to compute.

---

## 5. EXT-002 — per-stat half-lives and the NHL starter prior

### 5.1 Half-lives (NBA): three independent runs agree

No new test was needed. The question has now been answered three times by different code on different samples.

| Run | Sample | Half-lives chosen | Effect on projections | Effect on 90c+ legs |
|---|---|---|---|---|
| Freebuff EXT-002, partial log (`research/freebuff_runs/ext002_run.log`, Dec 23) | 84,800 NBA player-games, four seasons; two season folds | Minutes 2 games in both folds. Points 20, assists 20, rebounds 40 then 20, threes 40 then 20, steals 40, blocks 40. Best single half-life 10 | Minutes error 4.96 against 5.24 with one half-life (−5.4%); 4.93 against 5.23 (−5.7%) | Computed (48,540 out-of-sample rows, 624,109 alt rungs, 7,222 forward legs on 13 dates) and lost: the script crashed before writing any output |
| CLA-189 (`jq`) | 6,123 player-games, 2026-27 | Minutes 2–3 games; per-minute rates 40 games or flat | Minutes error 6.15 against 6.44 flat (z −5.9); stat error −0.1% to −0.7% | Per-stat beats a global half-life on YES floors (Brier −0.0013, z −3.2) and still loses to the mid (+0.0052 YES, +0.0015 NO) |
| CLA-190 (Python) | 344 games, 13,215 real legs | Separate per-stat half-lives add nothing over one "two-speed" rule (slow rate, fast minutes) | Two-speed beats one half-life by 1–2% of deviance | 3,175 legs at 90c+: Brier +0.00003 ± 0.00004 against the mid |

The DARKO observation is correct as a statement about projections: role (minutes) changes fast and skill (per-minute rate) changes slowly. It does not carry to legs, because a tight 90c+ quote already reflects the player's current role. CLA-190 also recorded that every count model tested is over-confident on floors whichever half-life feeds it (rungs rated 95% hit 90.5%).

**Verdict: reject as a leg input.** The two-speed rule stays a candidate for the projection model, in shadow, as CLA-189 and CLA-190 left it.

### 5.2 NHL starter probability on real legs (new)

The two sibling briefs showed that the starter is predictable (Brier 0.195–0.202 against 0.248 for a base rate) and that it does not move game-total tails. Neither scored it on real legs. I joined CLA-190's walk-forward probability that the **opposing** team starts its No.1 goalie to every NHL leg in the tracker panel.

- Legs: 2,136 Kalshi skater points legs, Dec 3–21 (14 slate dates). All 2,136 joined; 2,082 have a tight quote. Of these, 2,041 are NO legs and 41 are YES legs. No tight NHL YES leg in the panel is priced 90c or higher.
- Starter probability on these legs: quartiles 0.42, 0.58, 0.71; range 0.03 to 0.95.
- Hypothesis: a likely backup concedes more, so NO legs on opposing skaters should hit less often than their price, and a likely No.1 should make them hit more often.

| NO legs | Opposing starter | Legs | Hit % | Mid % | Hit − mid (SE) |
|---|---|---:|---|---|---|
| Mid 90c+ (NO ceilings) | Backup likely (P < 0.35) | 80 | 96.3 | 91.9 | **+4.3 (2.9)** |
| | Uncertain (0.35–0.70) | 250 | 91.6 | 92.2 | −0.6 (2.0) |
| | No.1 likely (P ≥ 0.70) | 139 | 90.6 | 92.2 | −1.6 (3.2) |
| Mid below 90c | Backup likely | 276 | 76.8 | 78.6 | −1.8 (4.4) |
| | Uncertain | 885 | 80.0 | 79.4 | +0.6 (1.9) |
| | No.1 likely | 411 | 82.5 | 79.2 | +3.3 (2.6) |

Below 90c the signs match the hypothesis and the contrast is one standard error (5.1 ± 5.1 points). At 90c+, where our legs are, the sign is reversed: ceilings against a likely backup hit 77 of 80. Neither contrast is distinguishable from zero.

Walk-forward tilt: `logit(p) = logit(mid) + β × s`, where `s` = (0.55 − P(opposing No.1 starts)) signed for the leg's side, and β is refitted on all earlier dates before each of the last nine test dates.

| Test set | Legs | Brier change against the mid (SE) |
|---|---:|---|
| All tight NHL legs | 1,280 | +0.000001 (0.000258) |
| Mid 90c+ | 279 | **+0.000283 (0.000203)** (worse) |

β drifted from 0.10 to 0.57 over the folds, fitted mostly on sub-90c legs, and hurt the 90c+ legs.

**At listing time.** The hypothesis is about the hours before goalies are confirmed, so the fairer benchmark is the first quote. I repeated the test on the 1,485 NO legs whose first quote came six hours or more before the game (median ten hours), scoring against the first-quote mid.

| NO legs, first quote 6+ hours out | Opposing starter | Legs | Hit % | First mid % | Hit − first mid (SE) |
|---|---|---:|---|---|---|
| First mid 90c+ | Backup likely | 52 | 88.5 | 92.9 | −4.4 (4.6) |
| | Uncertain | 243 | 91.8 | 92.9 | −1.1 (2.7) |
| | No.1 likely | 133 | 88.0 | 93.0 | −5.0 (4.3) |
| First mid below 90c | Backup likely | 170 | 78.2 | 79.3 | −1.0 (4.9) |
| | Uncertain | 589 | 80.0 | 79.3 | +0.7 (1.8) |
| | No.1 likely | 298 | 83.2 | 79.9 | +3.3 (3.9) |

At 90c+ the "backup likely" and "No.1 likely" cells miss by the same amount (−4.4 and −5.0), so the starter probability separates nothing. The walk-forward tilt against the first mid is worse on all legs (+0.000133 ± 0.000330, 891 test legs) and at 90c+ (+0.000175 ± 0.000198, 225 legs), and its coefficient changed sign across folds (−0.47 to +0.37). One thing does show: early NO quotes at 90c+ on NHL points ran 2.7 points above their hit rate pooled over the three buckets, and the last mids on the same legs were 1.4 to 2.4c lower. That is a statement about early NHL quotes, not about goalies, and it rests on 428 legs.

**Verdict: reject.** The starter probability does not improve NHL leg calibration against the mid, at the last quote or at listing time. Log the bucket as an audit tag (section 8.2) so the question can be re-asked on NHL goals-against legs if the desk ever trades them; CLA-189 found the only place the prior moved anything was 5+ goals against (17.6% against 12.2%).

---

## 6. EXT-003 — entry band, below-30c exclusion, maker-NO tail

The audit's summary of the source account: buying between 50c and 70c was profitable (+15.2% return at 50–60c, +31.1% at 60–70c), buying below 30c lost consistently, and entries were a small taker "probe" followed by resting maker orders. The Kalshi-wide studies it cites add that makers earn about what takers lose and that resting NO in the tails does best.

Our tickets are built from legs at 90c and above, so the 50–70c band is outside what we buy. The test still matters for two reasons: it shows whether any price band on Kalshi is miscalibrated in our sports, and it measures what crossing the spread costs.

**Overlap with sibling briefs.** CLA-195 ("Reverse-engineered top traders") and CLA-194 ("Niche Models & Reverse-Engineered Sharp Accounts") tested the same rules on other extracts and finished at about 02:18 and 02:23 PST, after my tests had run. I kept my tables because they are an independent replication on a different panel (`CLA-182_scripts/panel.jsonl`, banded by mid), and I cite their numbers where they go further than mine. All three briefs reach the same verdict.

### 6.1 Hit rate by price band, tight quotes, Dec 3–25

Taker return = profit per $1.00 staked when buying at the ask and holding to settlement. Maker bound = the same at the bid, assuming every resting bid fills, which overstates what a real maker earns.

| Mid band | Legs | Hit % | Ask % | Mid % | Bid % | Hit − ask (SE) | Hit − mid (SE) | Hit − bid (SE) | Taker return per $1 (SE) | Maker bound per $1 (SE) |
|---|---:|---|---|---|---|---|---|---|---|---|
| Below 30c | 12 | 8.3 | 26.2 | 25.3 | 24.3 | −17.8 (9.2) | −16.9 (9.2) | −16.0 (9.2) | −$0.64 (0.38) | −$0.62 (0.40) |
| 30–50c | 312 | 48.4 | 44.5 | 43.9 | 43.2 | +3.9 (2.9) | +4.5 (2.9) | +5.2 (2.9) | +$0.09 (0.07) | +$0.12 (0.07) |
| **50–70c** | 2,835 | 63.9 | 64.0 | 63.3 | 62.5 | **−0.1 (1.0)** | +0.7 (1.0) | +1.4 (1.0) | **−$0.003 (0.016)** | +$0.021 (0.016) |
| 70–90c | 16,066 | 81.5 | 81.9 | 81.1 | 80.2 | −0.4 (0.3) | +0.5 (0.3) | +1.4 (0.3) | −$0.004 (0.003) | +$0.017 (0.003) |
| **90c+** | 9,312 | 94.0 | 94.9 | 93.8 | 92.7 | **−0.9 (0.2)** | **+0.2 (0.2)** | +1.2 (0.2) | −$0.010 (0.003) | +$0.013 (0.002) |

Finer cuts of the 50–70c band, by sport and side:

| Cell | Legs | Hit % | Ask % | Hit − ask (SE) |
|---|---:|---|---|---|
| NBA, 50–70c | 991 | 65.5 | 65.6 | −0.1 (1.7) |
| NCAAB, 50–70c | 1,605 | 63.1 | 62.7 | +0.4 (1.6) |
| NHL, 50–70c | 239 | 62.8 | 65.9 | −3.1 (3.0) |
| NBA + NHL, NO, 50–60c | 155 | 60.0 | 57.3 | +2.7 (2.6) |
| NBA + NHL, NO, 60–70c | 805 | 64.8 | 66.9 | −2.1 (2.0) |
| NBA + NHL, YES, 60–70c | 247 | 69.2 | 67.6 | +1.6 (3.2) |
| NCAAB, YES, 50–60c | 349 | 55.6 | 56.2 | −0.7 (3.0) |
| NCAAB, YES, 60–70c | 619 | 67.2 | 66.0 | +1.2 (1.6) |
| NCAAB, NO, 60–70c | 445 | 66.1 | 66.2 | −0.2 (2.9) |

Reading:

- **50–70c band.** A taker earns −0.3% ± 1.6%. The source's +15% to +31% is ruled out at any reasonable confidence. Weighted across cells, the 50–60c sub-band returned +0.4% on 719 legs and the 60–70c sub-band −0.5% on 2,116 legs. No sport and no side stands out. The siblings agree on their own panels: CLA-195 has −0.3 points against the ask on 2,513 legs, and CLA-194 has −1.1 points at 50–60c (636 legs) and −0.2 at 60–70c (1,897 legs).
- **Below 30c.** Twelve legs, one hit. The direction agrees with the source and the sample is useless. The tracker rarely records a side priced that low. CLA-195 got at the cell another way, by mirroring our 90c+ legs into the longshot on the other side (29,441 rows): a taker loses in every band under 30c, and at the mid there is no bias (longshots at 3–7c won 4.69% against a 4.72c mid). So "below 30c loses" is the spread on a cheap contract, not a calibration fault. Our tickets never contain such a leg, so the exclusion is already in force by construction.
- **90c+.** The mid is calibrated. The ask is 0.9 points too high and the bid 1.2 points too low. This is the same "the tax is the half-spread" result as CLA-191 on a slightly different sample.

### 6.2 Stability

| Band | Dec 3–14: legs, hit − ask (SE) | Dec 15–25: legs, hit − ask (SE) | Dec 26 holdout (NBA + NHL): legs, hit %, ask %, mid % |
|---|---|---|---|
| 30–50c | 164, +3.1 (4.2) | 148, +4.7 (4.1) | 1 leg |
| 50–70c | 1,621, −0.8 (1.2) | 1,214, +0.8 (1.7) | 92, 68.5, 65.4, 64.6 |
| 70–90c | 8,912, −0.5 (0.3) | 7,154, −0.2 (0.4) | 806, 81.9, 81.5, 80.7 |
| 90c+ | 5,162, −1.2 (0.3) | 4,150, −0.6 (0.3) | 330, 94.5, 94.0, 93.1 |

The 50–70c sign flips between halves. Dec 26 ran above price in every band (92 legs from 18 games in the 50–70c cell), which is one date and matches what CLA-183 saw for that slate.

### 6.3 Walk-forward band shift

If a price band were miscalibrated, adding the band's earlier average of (hit − mid) to the mid would improve the forecast. For each of the last 16 test dates, the shift for a cell (sport group × band) is the sum of (hit − mid) on strictly earlier dates divided by (n + 200), and the forecast is the mid plus that shift.

| Band | Test legs | Brier change against the mid (SE) |
|---|---:|---|
| All | 21,803 | **+0.000046 (0.000019)** (worse) |
| Below 50c | 265 | +0.000537 (0.000719) |
| 50–70c | 2,173 | +0.000238 (0.000151) |
| 70–90c | 12,249 | +0.000011 (0.000026) |
| 90c+ | 7,116 | +0.000030 (0.000022) |

The band shift is worse than the plain mid in every band. There is no band effect to exploit.

### 6.4 Our own placed legs

4,334 unique placed legs, Dec 1–23, scored against the ask recorded in the ledger.

| Ask band | Leg type | Legs | Dates | Hit % | Ask % | Hit − ask |
|---|---|---:|---:|---|---|---|
| 50–70c | NO | 73 | 7 | 64.4 | 64.4 | 0.0 (2.1) |
| 50–70c | YES | 126 | 5 | 64.3 | 60.9 | +3.4 (2.5) |
| 70–90c | NO | 1,385 | 14 | 84.1 | 84.2 | −0.1 (0.7) |
| 70–90c | YES, standard | 590 | 14 | 82.2 | 83.3 | −1.1 (1.4) |
| 70–90c | YES, protected | 237 | 4 | 78.1 | 83.7 | −5.7 (binomial SE 2.7) |
| 90–95c | NO | 1,085 | 14 | 92.4 | 92.1 | +0.2 (0.9) |
| 90–95c | YES, standard | 384 | 13 | 88.3 | 91.8 | −3.6 (2.2) |
| 90–95c | YES, protected | 166 | 4 | 83.7 | 92.0 | −8.3 (binomial SE 2.9) |
| 95c+ | NO | 207 | 8 | 96.1 | 96.7 | −0.6 (0.9) |
| 95c+ | YES, standard | 33 | 7 | 100.0 | 95.3 | 33 of 33 |
| 95c+ | YES, protected | 48 | 3 | 100.0 | 97.0 | 48 of 48 |

The 199 placed legs in the 50–70c band hit 64.3% against a 62.2c average ask. That is +2.1 points on a handful of dates: no sign of the claimed band edge. The protected rows are not an EXT-003 result; they repeat what CLA-171 and CLA-178 found on the same ledger (protected floors below 95c ran well under their price on four dates, and 48 of 48 hit at 95c and above) and are shown because they sit in the same table.

### 6.5 Maker-NO tail and probe-then-maker

- **NO against YES in the tail.** CLA-191 scored this on 9,339 tight legs at 90–98c: NO +0.36 points against the mid, YES +0.11, no side effect, and a side shift lost to the plain mid in all four cells. CLA-189 found the same (+0.5 ± 0.8, sign flipping between halves). On Dec 26, NO legs at 90c+ hit 95.1% against a 93.3c mid (263 legs) and YES legs 92.5% against 92.4c (67 legs): one date, same picture.
- **Maker edge.** The bound in 6.1 is +1.2 points per leg at 90c+ if every resting bid fills. Real fills are selected against the maker. The repo holds no resting single-leg fills and no trade tape; the only real fills are RFQ combo fills (CLA-080), which are quotes we accepted, not orders we rested. The best available estimate is CLA-194's shadow replay from quote paths (rest one tick above the first bid, count a fill when a later ask reaches it): on 5,623 legs first asked at 90c+, 29% filled and saved 1.7c, and the filled legs hit 91.4% against 93.2% for the unfilled (−1.8 points, SE 0.8). Measured against the last mid the two groups were equal, so the legs that fill are the ones the market went on to mark down. In CLA-194's accounting a filled resting order still loses less per contract than a taker order ($0.60 against $1.79 per 100 contracts), but for a parlay the hit rate is what compounds: sixteen independent legs at 91.4% all hit 23.7% of the time, against 32.6% at 93.2%. A replay is not a fill, so this is strong evidence against the maker idea for parlay legs and not a final measurement.
- **Probe then maker cascade.** An execution pattern with no data behind it here. CLA-195 checked the RFQ observation file and found no combo quoted twice at different times, so even a probe-then-requote version cannot be tested from disk.

**EXT-003 verdict: reject as leg selection, and reject the resting-order idea for parlay legs on the replay evidence.** No price band and no side is miscalibrated against the mid in our sports, and the spread a maker would save comes with a lower hit rate on the legs that fill. Confirming that with real fills would require a decision by the owner of the placer; a research worker may not rest orders or send RFQs.

---

## 7. Impact by priority area

| Priority | Does any of the three studies improve it? | Evidence |
|---|---|---|
| Protected star floors | No | Half-lives lose to the mid on YES floors (5.1). The tracker panels hold no `*PROT` tickers, so protected floors are represented by standard YES legs at 90c+. On placed legs the existing 95c rule for protected floors continues to hold (6.4) |
| Right-tail breakouts | Not addressed | None of the three studies concerns right-tail breakout legs |
| Independent tail-total and spread boosters | **Yes, as a grading fix** | NFL floors are 2.6 points better than the symmetric formula says and NFL ceilings past 21 points 0.9 worse; MLB ceilings 3 points worse and floors 3 points better (4.2–4.5). The market already prices this. NBA and NCAAB unaffected. Spreads were not tested |
| Dabble 16-leg accuracy | No | No ladder and no order book on Dabble. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Measures the cost, offers no cure | See below |
| Pre-bet and post-mortem audit | Yes, three log fields | Section 8 |

**The spread in dollars.** At the 90c+ band averages (hit 94.0%, ask 94.9c, mid 93.8c) and treating legs as independent:

- Sixteen legs at the ask pay $23.11 on a $10.00 ticket and win 37.2% of the time: expected value $8.59, a loss of $1.41 per ticket.
- The same legs at the mid pay $27.85: expected value $10.35.
- The difference, $1.76 per $10.00 ticket, is the spread compounded sixteen times, before any RFQ haircut.

This is an illustration from band averages, not a ticket replay; CLA-191 reports the same ratio (0.84–0.87) from actual quotes. It is the practical content of EXT-003's "makers earn what takers lose": the only gain on offer is the spread. Resting orders are the one way to collect it, and CLA-194's replay says the legs that fill are a worse set (6.5).

---

## 8. Implementable output

All three items are log-only. None changes a probability used for selection, a stake, or a ticket.

### 8.1 `tail_side_gap` (EXT-001) — NFL and MLB game totals

**Feature definitions**

- `main_line_l50`: the total at which the ladder's YES mid crosses 0.50, by linear interpolation between the two bracketing rungs. If no ladder is available, the sportsbook closing total.
- `dist`: |rung total − `main_line_l50`|.
- `leg_class`: `ceiling` (NO on over, rung above the line) or `floor` (YES on over, rung below the line).
- `formula_p`: `Φ(dist / TOTAL_SD[sport])`, the current symmetric claim.
- `side_freq_p`: share of earlier games, same sport, in which the leg would have hit: `residual < dist` for a ceiling, `residual > −dist` for a floor, where residual = final total − closing total. Use all completed seasons before the current one plus current-season games finished before today. Require 1,000 games; otherwise null.
- `gap_formula_minus_freq` = `formula_p − side_freq_p`.

**Thresholds**

- Sports: `nfl`, `mlb` only. For `nba` and `ncaab` the field stays null (no gap exists). `ncaaf` and `nhl` are logged with a null frequency until 1,000 lined games are on disk.
- Distance range: `dist` at least 1.0 × `TOTAL_SD` (13.5 points NFL, 4.3 runs MLB). Inside that range the two sides are equal.
- `flag_tail_side_gap` = |gap| ≥ 0.015.

**Pseudocode**

```
for each tail-total booster candidate (sport in {nfl, mlb}):
    L    = ladder_l50(event) or closing_total(event)
    dist = abs(rung_total - L)
    if dist < TOTAL_SD[sport]: skip
    formula_p   = Phi(dist / TOTAL_SD[sport])
    residuals   = [final - close for games in sport with game_date < today]
    side_freq_p = share(residuals < dist) if leg is ceiling else share(residuals > -dist)
    log(formula_p, side_freq_p, len(residuals), market_mid, formula_p - side_freq_p)
    # no veto, no re-price, no stake change
```

Reference values for a unit test (NFL, 3,256 games through Dec 25, 2026): at 17.25 points `formula_p` 0.899, ceiling frequency 0.896, floor frequency 0.925; at 21.25 points 0.942, 0.934, 0.960.

### 8.2 `goalie_start_tag` (EXT-002) — NHL skater legs

- `opp_no1_start_p`: walk-forward probability that the opposing team starts its No.1 goalie, from the CLA-190 monthly-refit model (inputs known before the game: No.1's share of starts, back-to-back position, home, rest).
- `goalie_bucket`: `backup_likely` (< 0.35), `uncertain` (0.35–0.70), `no1_likely` (≥ 0.70), `unknown`.
- No probability change. The tag exists so a post-mortem can count misses by bucket.

### 8.3 `price_band_tag` and quote role (EXT-003) — every Kalshi leg

- `price_band`: `lt30`, `30_50`, `50_70`, `70_90`, `90_plus`, from the mid.
- `quote_role`: `taker` (crossed the spread or accepted an RFQ quote) or `maker` (a resting order filled).
- `fill_price`, `mid_at_fill`, `minutes_resting`, `probe` (true when a small taker fill preceded resting orders on the same market).
- These fields make the maker question answerable later. They do not authorize resting orders.

### 8.4 Shadow-output schema

One JSON object per leg per evaluation, appended to a new file such as `research/claude_architect/shadow/cla198_ext_shadow.jsonl` (the file is not created by this brief).

| Field | Type | Notes |
|---|---|---|
| `ts_utc` | string | evaluation time, ISO 8601 |
| `slate_date` | string | Pacific date of the game |
| `sport` | string | one of `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb` |
| `ticker`, `side` | string | Kalshi ticker; `yes` or `no` |
| `ask`, `bid`, `mid`, `width` | number | dollars per contract, last quote before evaluation |
| `price_band` | string | 8.3 |
| `quote_role` | string | `taker` or `maker` |
| `fill_price`, `mid_at_fill`, `minutes_resting`, `probe` | number, number, number, bool | null until a fill exists |
| `leg_class` | string | `floor`, `ceiling`, `total_floor`, `total_ceiling`, `other` |
| `main_line_l50`, `dist` | number | totals only |
| `formula_p`, `side_freq_p`, `side_freq_n` | number, number, integer | 8.1; null outside NFL and MLB |
| `gap_formula_minus_freq`, `flag_tail_side_gap` | number, bool | 8.1 |
| `opp_no1_start_p`, `goalie_bucket` | number, string | NHL skater legs only |
| `result` | integer or null | 1 hit, 0 miss, null until settled |
| `shadow_stake_usd` | number | always 0.0 |

A prototype is in `research/claude_architect/reports/CLA-198_scripts/cla198_ext_shadow_proto.py`. It was **not executed** (Python is refused in this runner). It has a `--selftest` whose expected values are the reference values in 8.1; run that before anything else.

### 8.5 Promotion criteria

| Item | From shadow to use | Kill |
|---|---|---|
| `tail_side_gap` (NFL, MLB) | Replace the symmetric formula with `side_freq_p` **in the audit's grading of tail-total boosters only** when, on at least 300 graded shadow legs per side across at least 8 slate dates, (a) the Brier score of `side_freq_p` is lower than that of `formula_p` with a date-clustered z of −2 or beyond, (b) hit rate minus `side_freq_p` is within ±1.5 points on each side, and (c) `side_freq_p` is not worse than the tight mid by more than 0.0005 Brier. Where a tight mid exists the mid stays the selection probability; `side_freq_p` is for unquoted rungs and for grading | Brier worse than `formula_p` on 300 legs, or the sign of the side gap reverses for a full season |
| `goalie_start_tag` | No path to a probability input from this evidence. Re-open only if a tilt beats the mid by 0.0005 Brier with z of −2 or beyond on at least 1,000 NHL legs at 90c+ over at least 20 dates, negative in both halves | Stays a tag |
| `price_band_tag` / maker fills | Decided by the placer's owner. Evidence required first: at least 200 resting fills at 90c+ with hit rate minus fill price of +0.5 points or more (z of 2 or more), and filled legs hitting no less often than comparable unfilled legs (the adverse-selection check) | Filled legs hit 1 point or more below their mid |

These criteria were written after the tables in sections 4–6 were seen. They are not pre-registered, and neither were the tests: the cut points (1.3 SD for the tail distance, 0.35 and 0.70 for the goalie buckets, the five price bands) were fixed before the results were read but are recorded nowhere outside this session.

No stake change follows from any of these. If one is ever promoted, the first live size is for the owner to set in dollars.

---

## 9. Recommended disposition of the three queue items

These are recommendations. I did not edit `queue.json`.

| ID | Recommendation | Reason |
|---|---|---|
| EXT-001 | Close as answered. Point to CLA-189 (NBA ladders), CLA-191 section 4 (MLB and NFL count models) and section 4 of this report | Quoted rungs: the mid wins in every test. Totals: answered model-free here. The only open cells are NCAAF and NHL, which need more seasons of closing totals than the readable files hold |
| EXT-002 | Do not spend a Freebuff Pro session on it. One cheap step is worth taking first: guard the `round()` on a missing log-loss at line 1303 and re-run the existing script locally. Its NBA stage took two minutes on Dec 23 and is the only code on disk that scores half-lives on full-season folds (48,540 out-of-sample rows, 624,109 alt rungs). Then close | Three runs agree on the half-lives themselves (5.1) and two December leg tests are null, but the season-fold leg result the prompt asked for was computed and never saved. The NHL stage would rebuild the starter model CLA-190 already has; the leg-level test is in 5.2 |
| EXT-003 | Close as answered. Point to CLA-194, CLA-195 and section 6 of this report. Keep only the logging fields in 8.3 | Bands and sides are null in three independent briefs. The shadow maker replay in CLA-194 is negative. Nothing further can be learned without real fills |

Separately, the queue shows these three as `launched` four days after the daemon closed their sessions with no output. CLA-188 counted seven other items in the same state. A queue item whose session is closed and whose output file is missing should not read `launched`.

---

## 10. Limits

1. **One month of priced legs, against prompts that asked for season folds.** The Kalshi panel covers 21 slate dates (Dec 3–25) plus one holdout date. The queued prompts required full-season train and test folds and treated December as a check (section 2.2). No leg-level result here or in the sibling briefs meets that standard. Date-clustered errors are wide, and a real effect under about one point at 90c+ would not be seen.
2. **No `*PROT` tickers in the tracker panel.** Protected floors are represented by standard YES legs at 90c+ in sections 5 and 6.1–6.3. Section 6.4 has real protected legs, on four dates.
3. **NFL, NCAAF and MLB legs.** No graded Kalshi tail-total legs exist on disk for these sports, so section 4 is scored on game results and one price snapshot, not on Kalshi legs. The NFL market check (4.4) is one week of ladders.
4. **NHL and NCAAF totals.** 139 and 309 lined games. Their rows in 4.2 are not evidence either way.
5. **Section 4 standard errors are per game.** Games on one date share little for totals, so this is a mild understatement at most. The season-level check in 4.3 (12 seasons) does not rely on it.
6. **The live formula comparison (4.5) assumes the main line is priced at 50%.** The formula anchors on the devigged main-line price, so individual games differ slightly from the table.
7. **Maker execution has no real fills behind it.** The maker bound in 6.1 assumes every resting bid fills and ignores adverse selection and fees. The adverse-selection figure quoted in 6.5 is CLA-194's replay from quote paths, which I cite and did not re-run.
8. **The below-30c cell holds 12 legs.** The tracker rarely records a side priced that low.
9. **Spreads.** Alternate-spread boosters were not tested for side asymmetry.
10. **Tooling.** All arithmetic is inline `jq`. The Python prototype was not run. Line references to `prewarm_pool.py` are to the file as it stood at 02:17 PST on Dec 27 (1,290 lines, unmodified in git); other agents edit that file.

---

## Appendix — reproduction

Programs P1–P9, inputs and check values: `research/claude_architect/reports/CLA-198_scripts/README.md`.

| Report section | Program | Input |
|---|---|---|
| 4.1, 4.2 | P6 | `CLA-113_scripts/games_*.jsonl` |
| 4.3 | P7 | `CLA-113_scripts/games_nfl.jsonl` |
| 4.4 | P8 | `data/raw/weekend_football/20261226T1820/*.json` |
| 4.6 | P11 | `CLA-182_scripts/panel.jsonl` |
| 5.2 | P5, P10 | `CLA-190_scripts/nhl_goalie_start_wf.jsonl` + `CLA-182_scripts/panel.jsonl` |
| 2.2 | P12 | git history of `research/freebuff_runs/queue/` |
| 6.1, 6.2 | P1, P2, P9 | `CLA-182_scripts/panel.jsonl`, `CLA-174_scripts/panel_dec26.jsonl` |
| 6.3 | P3 | `CLA-182_scripts/panel.jsonl` |
| 6.4 | P4 | `CLA-182_scripts/placed_status.jsonl` |
