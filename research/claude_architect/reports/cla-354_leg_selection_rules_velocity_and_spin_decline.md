# CLA-354 — Leg-Selection Rules: Velocity and spin decline (MLB-05)

Claude Architect, Worker 5. Written December 27, 2026 (Pacific). Research and specification only: no bet, RFQ, production edit, daemon restart, commit or push was made. No SQLite database was opened. No result for a game on or after December 27, 2026 was read (MLB is out of season; the untouched holdout is the 2027 season).

Evidence labels used throughout: **[V]** computed in this session from files on disk; **[I]** inherited from an earlier brief and not re-run here; **[P]** a policy proposal of mine, not a measured result.

## 1. Summary

**Nothing here is ready to promote.** The best forward number for a velocity rule on real Kalshi quotes is z 1.8 to 1.9 against a bar of 3.0. The rule set below (`cla354.v1`) is a shadow veto and tie-break for the 2027 season, plus three construction rules that the data do support as descriptions of how these legs behave.

What the data say, in order of how much weight they can carry:

1. **Strikeout floors from different pitchers are independent, including the two starters of one game.** Both-hit rate 75.6% against a 75.4% product on 8,718 same-game pairs (correlation 0.020); on real 2026 quotes 78.8% against 78.7% on 1,101 pairs (0.018). [V]
2. **A strikeout floor is not independent of its own game's other legs.** When a starter's floor misses, his team wins 38.2% of the time against 52.2% when it hits, and the same game's NO Over tail (close + 4 runs) holds 72.5% against 82.6%. A tail-total booster only counts as independent if it comes from a different game than every pitcher floor on the ticket. [V]
3. **Starter velocity change does not move game-level legs.** Moneyline against the close: slope −1.4 points per mph of home-minus-away change, z −1.5, wrong sign. NO Over tails: 80.7% with one decliner against 81.6% with none. Blow-up starts (4+ runs) differ by under 2 points. The catalog's "Blow-Up Veto" use is not supported. [V]
4. **Floors on decliners run short, but unevenly.** Starters down 0.5 mph or more over three starts: outcome floors 2.7 points under their baseline in 2023–2025 and 4.1 under in 2026, against 0.7 and 0.6 under for everyone else with a reading. On real 2026 quotes at 85c+ they hit 86.6% against a 90.4c ask (531 legs) while eligible legs hit 89.8% against 90.3c (2,679). The gap is not monotone in the size of the decline, is absent in the 90–95c band, and reversed in two of six months; the split by high-strikeout starters points one way on outcomes and the other way on real quotes. [V]
5. **Dropping to the safer rung does not repair a decliner.** On 77 decliner starts with two floor rungs quoted at 85c+, the safer rung hit 85.7% at a 94.8c ask. Steady starters hit 93.0% at 94.4c on the same step. This supports the standing rule: switch players. Small sample (z about −2.6, unadjusted). [V]
6. **No velocity reading is the largest model-side hazard.** Model-rated floors on starters with no usable reading hit 8 to 11 points under the model baseline. The market already prices most of it (88.2% against a 90.1c ask, 356 legs). The rule is "never rate these from the model", not "the market is wrong". [V]
7. **Spin cannot be tested.** Spin rate exists on disk for one day. The spin rules are definitions waiting for a feed. [I]

## 2. Scope, data and method

Sport: MLB only (the topic is pitch velocity and spin). All six core sports remain the scope of the standing rules; nothing here touches soccer, tennis or UFC.

| Short | File (under `research/claude_architect/reports/`) | Rows | Use |
|---|---|---|---|
| EV | `CLA-259_scripts/ev.jsonl` | 19,174 starts, 2023–2026 | as-of velocity change, as-of priors, outcomes |
| KL | `CLA-259_scripts/legs259.jsonl` | 28,034 real 2026 Kalshi strikeout quotes, March 25 to September 27 | bid, ask, result, velocity change |
| GF | `CLA-121_scripts/feat.jsonl` | 6,352 games, 2023–2025 | closing total, over price, home closing win probability, final score |
| SS | `CLA-259_scripts/starts_slim.jsonl` | 19,174 | pitcher names for the worked example |

Method notes:

- `python3` is refused in this runner, so every number marked [V] comes from inline `jq` programs. The programs' outputs are saved in `CLA-354_scripts/`. The Python in section 7 is an unexecuted draft.
- All features are as-of: the velocity change uses only starts before the game date, and the priors (`pkbf`, `pbf`) are the as-of values built in CLA-258/259.
- Baseline for outcome floors: Poisson with mean `pkbf × pbf` (as-of strikeout rate times as-of batters faced). It is about 1 point optimistic for steady starters, so every comparison below is against the steady class, not against zero.
- Standard errors on leg cells are clustered by pitcher. Game-level cells use binomial errors.
- Chronology: thresholds were fixed before 2026 quotes are scored (the ±0.5 mph cut comes from CLA-307's 2023–2025 outcome work). But CLA-307 also looked at the 2026 decliner cell, so 2026 is a replication of a known cell, not a fresh holdout. The first clean test is 2027.
- Neither the quote extract nor its source (`CLA-256_scripts/k_legs_2026.jsonl`) has a ticker field, and the source file contains no `PROT` string, so I could not check which 2026 quotes were `*PROT` series. Under the standing order a YES strikeout leg is placeable only on a `*PROT` market.

## 3. Definitions

- **`d3` (mph):** mean fastball velocity over the starter's last three starts minus the mean over the eight starts before those, minus the same change for the league (calendar centring). Built by CLA-259 stage B (`stage_b_asof.jq`; its parameters: at least 2 recent readings inside 60 days, at least 3 baseline readings inside 400 days); a start under 30 pitches has no reading. The stored column pools four-seamers and sinkers, so a mix shift can fake a change (average one-day gap 0.60 mph) [I].
- **Velocity class** (this brief keys on `d3` only):

| Class | Rule | Share of 2026 starts [V] |
|---|---|---|
| `MISS` | `d3` is null (no prior start, too few recent or baseline starts) | 22.3% (1,073 of 4,802) |
| `DN10` | `d3 ≤ −1.0` | 3.1% |
| `DN05` | `−1.0 < d3 ≤ −0.5` | 10.5% |
| `FLAT` | `−0.5 < d3 < +0.5` | 50.4% |
| `UP05` | `+0.5 ≤ d3 < +1.0` | 10.4% |
| `UP10` | `d3 ≥ +1.0` | 3.2% |

  `DN` = `DN05` or `DN10`; `UP` = `UP05` or `UP10`; **eligible** = has a reading and `d3 > −0.5`.
- **Rung `r`:** the "r or more strikeouts" market. **Floor:** a YES rung with ask at 85c or more (real quotes), or baseline probability 85% or more (outcome tests). **Tightest floor:** the highest such rung for that start. **Safer rung:** the next rung down.
- **Right-tail leg:** YES rung with ask between 2c and 25c. **NO ceiling:** NO side with NO ask (1 − YES bid) at 85c or more.
- **Star:** as-of strikeout rate `pkbf ≥ 0.27`.
- **Multiplier efficiency:** `ln(1/ask) ÷ −ln(hit rate)`. A fairly priced leg scores 1.0; below 1.0 the leg adds more risk than multiplier.

## 4. Evidence

### 4.1 Outcome floors by velocity class [V]

Stacked rungs 2+ to 8+ with baseline 85% or more. `res` = hit minus baseline, in points; pitcher-clustered SE in brackets.

| Class | 2023–2025 n | hit | res | 2026 n | hit | res |
|---|---|---|---|---|---|---|
| DN10 | 793 | 91.2% | −2.0 (1.2) | 282 | 91.1% | −2.1 (2.4) |
| DN05 | 2,464 | 90.2% | −2.9 (0.7) | 852 | 88.3% | −4.8 (1.6) |
| FLAT | 11,600 | 92.4% | −0.9 (0.3) | 4,182 | 91.8% | −1.4 (0.5) |
| UP05 | 2,440 | 93.3% | +0.1 (0.6) | 859 | 95.3% | +2.3 (0.8) |
| UP10 | 793 | 92.3% | −0.7 (1.1) | 260 | 94.6% | +1.3 (1.7) |
| MISS | 6,085 | 84.4% | −8.0 (0.6) | 1,420 | 81.3% | −10.9 (1.4) |

Pooled: `DN` −2.7 (2023–2025, 3,257 legs) and −4.1 (2026, 1,134); eligible −0.7 (14,833) and −0.6 (5,301). The decliner gap to steady starters is −1.8 and −2.7 points, matching CLA-307.

Three things weaken a causal reading:

- **No dose-response.** The larger decline (`DN10`) is less bad than the moderate one in both periods.
- **Not consistent by band.** In 2026 the 85–90% band shows decliners no worse than steady starters (−2.9 and −4.2 against −2.8); the gap sits in the 90–95% band (`DN05` −6.7 against −0.4) and 95%+ (−4.2 against −1.3).
- **The star split is unstable.** Against the outcome baseline, all seasons, star starters show no decliner gap: `DN05` −2.0 (1.3), `DN10` −1.7 (2.2), `FLAT` −1.8 (0.5); non-stars carry it: `DN05` −3.8 (0.8) against `FLAT` −0.8 (0.3), a difference of −3.1 (z about −3.5, one of roughly 15 test families in this brief). On real 2026 quotes the pattern flips (section 4.3): star decliners are the worst cell. I read that as "no stable star effect", not as two findings.

### 4.2 What the starts themselves do [V]

| Class (2023–2025 / 2026) | K minus expected | outs minus prior | under 12 outs | 15+ outs | 4+ runs |
|---|---|---|---|---|---|
| DN10 | −0.30 / −0.45 | −0.21 / −0.06 | 11.1% / 10.7% | 71.8% / 68.0% | 33.6% / 33.3% |
| DN05 | −0.19 / −0.39 | −0.04 / −0.28 | 10.0% / 13.5% | 74.7% / 70.8% | 32.5% / 30.8% |
| FLAT | +0.06 / −0.02 | +0.12 / +0.09 | 8.9% / 10.1% | 76.5% / 75.2% | 31.9% / 30.2% |
| UP05 | +0.18 / +0.34 | +0.28 / +0.35 | 8.9% / 7.2% | 77.7% / 76.5% | 30.2% / 29.5% |
| UP10 | +0.14 / +0.34 | +0.34 / +0.46 | 11.9% / 10.3% | 75.4% / 75.0% | 29.5% / 26.3% |
| MISS | −0.48 / −0.70 | −1.23 / −2.17 | 24.6% / 35.4% | 57.0% / 44.6% | 28.2% / 22.9% |

Reading: decliners lose 0.2 to 0.45 strikeouts per start. Runs allowed barely move (4+ runs within 1.7 points of steady starters in 2023–2025), so velocity decline is not a blow-up signal. "15+ outs" is 2 to 7 points lower for decliners with no baseline control beyond a similar prior (16.0 against 16.2 outs); that is a lead for outs legs, logged only. The `MISS` class is a short-outing class: between a quarter and a third of its starts end before 12 outs.

### 4.3 Real 2026 Kalshi floors (YES ask 85c+) [V]

| Class | n | hit | ask | hit − ask | efficiency |
|---|---|---|---|---|---|
| Eligible | 2,679 | 89.8% | 90.3c | −0.5 | 0.95 |
| DN | 531 | 86.6% | 90.4c | −3.8 | 0.70 |
| MISS | 356 | 88.2% | 90.1c | −1.9 (1.8) | 0.84 |

By ask band (class DN / FLAT / UP):

| Band | DN n, hit − ask | FLAT n, hit − ask | UP n, hit − ask | spread |
|---|---|---|---|---|
| 85–90c | 226, −7.2 (2.8) | 890, −1.0 (1.1) | 227, +0.3 (2.2) | 2.0c |
| 90–95c | 238, 0.0 (1.7) | 1,021, −0.7 (0.9) | 248, +1.2 (1.7) | 2.1c |
| 95c+ | 67, −6.1 (3.8) | 215, −1.6 (1.7) | 78, +1.7 (1.8) | 3.2c |

By star tier (as-of strikeout rate 27% or more), hit − ask with pitcher-clustered SE:

| Tier | Eligible n, hit, hit − ask | DN n, hit, hit − ask | MISS n, hit − ask |
|---|---|---|---|
| Star | 506, 88.7%, −1.7 (1.8) | 114, 82.5%, −8.2 (3.8) | 31, −9.7 (8.1) |
| Non-star | 2,173, 90.0%, −0.2 (0.6) | 417, 87.8%, −2.6 (1.8) | 325, −1.1 (1.8) |

Star floors carry no premium: eligible star floors hit 88.7% at a 90.4c ask. Star decliners (114 legs from 78 starts) are the weakest cell on quotes, the opposite of the outcome-side split in 4.1. Neither version is strong enough to exempt or single out stars.

Forward check of the eligibility rule (thresholds fixed beforehand; see the caveat in section 2):

- Eligible minus all excluded, on hit − ask: **+2.5 points, SE 1.4, z 1.82.** Eligible minus `DN` only: +3.3, SE 1.7, z 1.89. Each group's error is clustered by pitcher, but the same pitcher can sit in both groups on different dates and the two errors are combined as if independent, so these z values are approximate.
- Brier score with the mid as the probability: eligible 0.0905, `DN` 0.1148, `MISS` 0.1029 (a constant at each group's own hit rate scores 0.0918, 0.1158, 0.1041, so the mid adds little resolution inside this narrow band).
- Calibration of eligible legs by band: 85–90c 86.3% against mid 86.1% and ask 87.0% (1,117); 90–95c 91.7% against 90.9% and 91.9% (1,269); 95c+ 94.9% against 94.0% and 95.6% (293). Eligible floors settle between mid and ask.
- By month, hit − ask for eligible / excluded: April 0.0 / +2.4; May −0.1 / −4.7; June −0.7 / +2.1; July +0.7 / −6.1; August +0.3 / −5.6; September −3.6 / −5.2. The rule had the right sign in four of six months.

### 4.4 The safer rung on a decliner [V]

Pitcher-games with at least two floor rungs quoted at 85c+ (2026 quotes):

| Class | n | tightest: hit at ask | safer rung: hit at ask |
|---|---|---|---|
| DN | 77 | 77.9% at 87.0c | **85.7% at 94.8c** |
| FLAT | 315 | 84.4% at 86.6c | 93.0% at 94.4c |
| UP | 90 | 91.1% at 86.8c | 96.7% at 94.4c |
| MISS | 30 | 83.3% at 86.3c | 93.3% at 94.8c |

A decliner's safer rung costs 94.8c and hit 85.7%, 9.1 points short (pitcher-clustered SE 3.5, z about −2.6). Moving down a rung on the same pitcher buys the price of safety without the safety. Small cell, one season, unadjusted.

### 4.5 Right tail and NO ceilings on real quotes [V]

| Class | Right-tail YES (ask 2–25c): n, hit, ask | NO ceiling (NO ask 85c+): n, hit − ask |
|---|---|---|
| DN05 | 1,217, 9.3%, 12.5c | 896, +0.6 (1.2) |
| DN10 | 335, 11.0%, 12.6c | 254, −1.2 (2.5) |
| FLAT | 5,894, 12.7%, 12.7c | 4,336, −1.5 (0.6) |
| MISS | 1,394, 11.8%, 12.6c | 1,042, −2.7 (1.1) |
| UP05 | 1,207, 14.3%, 12.6c | 908, −2.8 (1.4) |
| UP10 | 379, 15.3%, 12.6c | 285, −4.9 (2.8) |

Gainers' right-tail YES legs hit 14.6% against a 12.6c ask (1,586 legs, +2.0 points, z about 1.5; first half +2.6, second half +1.2). These are the mirror image of the gainer NO-ceiling shortfall CLA-259 reported, so they are the same evidence seen from the other side. NO ceilings sit under their ask in five of six classes, consistent with the standing "no player NO ceiling traps" order.

### 4.6 Independence [V]

| Pair | n | Result |
|---|---|---|
| Two starters, same game: strikeouts minus expected | 9,587 games | correlation −0.003 |
| Two starters, same game: outcome floors | 8,718 | both hit 75.6%, product 75.4%, correlation 0.020 |
| Two starters, same game: real 2026 floors | 1,101 | both hit 78.8%, product of hit rates 78.7%, product of asks 80.3%, correlation 0.018 |
| Starter's strikeouts minus expected vs his own runs allowed | 19,174 starts | −0.230 |
| Starter's strikeouts vs the opposing starter's runs | 9,587 | +0.034 |
| Floor hit vs own team win (2023–2025) | 12,073 | correlation +0.094; win 52.2% on a hit, 38.2% on a miss |
| Floor hit vs same-game NO Over (close + 4) | 12,073 | +0.087; 82.6% on a hit, 72.5% on a miss |
| Floor hit vs same-game YES Over floor (close − 4) | 12,073 | −0.065 |
| Same slate, starters with a reading | 13,653 floors, 734 dates | variance 1.09 times independent |

The memory index for sibling briefs CLA-350 and CLA-351 lists a strikeout-floor same-game dependence table and "floors independent" [I]; I did not open those reports, so this table is a separate derivation that agrees with their headline, not a new finding.

Floors across pitchers are independent to within measurement. A floor and its own game's moneyline or total are one dependence group. The same-slate factor is small once no-read starters are left out (with them, 1.59 times, driven by the model bias in 4.1).

### 4.7 Game-level legs against the close, 2023–2025 [V]

- **Moneyline.** Home win minus closing probability regressed on (home `d3` − away `d3`), 3,630 games: −1.4 points per mph (SE 1.0). Home decliner against a steady away starter: +3.0 (2.5); the reverse: −2.0 (2.5). No usable signal, and the sign is against the idea.
- **Totals and tails** (bust = total above `floor(close + k)`):

| Starters | n | over (ex-push) | NO Over +3 | NO Over +4 | NO Over +5 | YES Over floor −4 |
|---|---|---|---|---|---|---|
| neither changed | 1,459 | 47.6% | 76.4% | 81.6% (1.0) | 87.1% | 83.4% |
| one decliner | 819 | 50.8% | 74.5% | 80.7% (1.4) | 85.5% | 83.6% |
| two decliners | 113 | 44.9% | 77.9% | 85.8% (3.3) | 89.4% | 82.3% |
| one gainer | 834 | 48.7% | 72.3% | 79.1% (1.4) | 83.8% | 83.3% |
| two gainers | 119 | 44.1% | 81.5% | 84.0% (3.4) | 91.6% | 85.7% |
| any no-read | 2,666 | 49.8% | 75.9% | 81.3% (0.8) | 86.2% | 82.9% |

No ordering by class. Velocity change is not a filter for tail-total or spread boosters; CLA-121's finding that starter features add nothing beyond the close holds for this feature too.

### 4.8 Slate supply (2026 quotes) [V]

182 slate dates. Median 19 pitchers per date with a floor at 85c+; median 14 eligible; mean 2.5 decliners and 1.8 no-read starters per date. On the thinnest tenth of dates only 2 eligible pitchers had a floor.

### 4.9 Ledger of looks

About 15 test families and roughly 160 displayed cells: floor bands by class and period, star split on outcomes, star split on quotes, start outcomes, same-game floors, slate variance, moneyline slope and cells, total tails, floor-to-game dependence, real-quote class cells, right tail, NO ceilings, rung step, eligibility difference, months. All z values are unadjusted; with 15 families a two-sided 5% family-wise test needs about |z| 2.9. The dependence and independence descriptions clear that. The non-star decliner contrast on outcomes (z −3.5) also clears it, but the quote-side star split contradicts it, so I do not lean on it. Items 4.1, 4.3 and the NO-ceiling column re-state cells first seen in CLA-259/307 and are not new evidence.

## 5. Rule set `cla354.v1`

Status of every rule: **shadow** until Blaine has seen it and said yes. Rules marked [P] are policy proposals.

### 5.1 Inclusion (Kalshi protected combos: 100x, 250x, 500x, 1000x)

- **I1. Market form.** A YES strikeout or outs leg must be a `*PROT` market, on a ticket with Protected Picks on. If no `*PROT` strikeout series is listed for a pitcher, there is no leg; do not substitute the plain series.
- **I2. Class.** Anchor floors come only from eligible starters (`d3` present and above −0.5).
- **I3. Price band.** Ask 90c to 95c is the working band (eligible legs 91.7% at 91.9c, efficiency 0.96). 85–90c is allowed only for `FLAT` or `UP` starters and scores 0.94. At 95c+ the spread widens to 3.2c and efficiency falls to 0.86; use those only when the ticket needs the hit rate more than the multiplier. Cross-sport `*PROT` findings [I] (a 96c floor on `*PROT` YES legs in other sports, `*PROT` ask about 1.8c above the standard book) have no MLB data behind them; until MLB `*PROT` quotes exist, log both and let the stricter one bind. If the 96c floor binds, supply is thin: the 2026 quotes held 396 floors at 95c+ over 182 dates, about two per slate [V].
- **I4. Leg probability.** Rate every leg at `min(model, mid)`. Never raise a leg above the mid for an `UP` class.
- **I5. Protected star floors.** A star name earns no exemption and no premium: star decliners are vetoed like any other decliner (V1), and an eligible star floor is rated at `min(model, mid)` like any other leg. On 2026 quotes eligible star floors hit 88.7% at 90.4c; across all velocity classes, the star rungs that priced worst were 3+ and 4+ (88.9% at 92.5c on 172 legs, 85.9% at 90.5c on 290; 5+ was level at 88.6% against 88.2c on 149).
- **I6. Role on the ladder.** A floor at 90c adds 1.11x. Floors are hit-rate anchors, not multiplier sources: four eligible floors give 1.50x at a 64.9% joint hit rate. Multiplier comes from vetted independent boosters.

### 5.2 Vetoes

- **V1. Decliner veto.** No YES floor on a `DN` starter at any rung. One decliner in place of an eligible floor lowers a four-floor group from 64.9% to 62.7%.
- **V2. No-read veto on model ratings.** A `MISS` starter is never rated from the model. If used at all, the rating is the mid and the leg is not an anchor [P]. The class is a short-outing class (25–35% of starts under 12 outs).
- **V3. Switch players, never rungs.** If the chosen rung on a pitcher is vetoed or at its exposure cap, take a different eligible pitcher. Do not move to a tighter rung on the same pitcher, and do not treat a decliner's safer rung as a repair (4.4).
- **V4. No player NO ceilings.** Unchanged standing order; 2026 NO ceilings sat under ask in five of six classes, worst on gainers.
- **V5. Not a game-leg filter.** Do not veto or select a moneyline, spread or total leg on starter velocity class (4.7). Do not use velocity decline as a blow-up veto.
- **V6. Pooled-fastball guard.** If the starter's sinker share changed by 15 points or more between the two windows, set class `MISS` (the pooled column cannot separate mix from velocity) [P; the mix share is not on disk, so this guard is a requirement on the 2027 feed].

### 5.3 Exposure caps, in dollars [P]

Stake per ticket is whatever Blaine requests; the caps scale from it. Example wave: 20 tickets at $2.50 = $50.00.

| Cap | Rule | In the example |
|---|---|---|
| One pitcher | at most 25% of a wave's dollars on any one pitcher, all rungs together | $12.50 (5 tickets) |
| One game | at most 35% of a wave's dollars exposed to any one game, all leg types together | $17.50 |
| Decliners | $0 on `DN` floors | $0 |
| No-read | $0 as anchors; at most 10% of a wave's dollars if used at the mid | $5.00 |
| Right-tail shadow | $0 live; paper only | $0 |
| Strikeout floors per ticket | at most 3 | — |
| Thin slate | if fewer than 6 eligible pitchers have a floor, at most 1 strikeout floor per ticket | — |

The 25% figure follows from supply: a median slate has 14 eligible pitchers, the thinnest tenth has 2, so concentration is the default failure on small slates.

### 5.4 Independence requirements

- **N1.** At most one leg per pitcher per ticket.
- **N2.** Both starters of one game may each carry a floor on the same ticket (correlation 0.02), subject to the one-game dollar cap.
- **N3.** A pitcher floor, his team's moneyline or spread, and that game's total legs form one dependence group. At most one leg from a group counts toward the ticket's independent-leg count.
- **N4.** A tail-total or spread booster is "independent" only if its game has no pitcher floor on the ticket.
- **N5.** Across a wave, vary pitchers: the same pitcher on more than one in four tickets breaches 5.3.

### 5.5 Dabble 16-leg slips

- **D1.** Always exactly 16 legs. Blaine places them.
- **D2.** No "more than" strikeout leg on a `DN` or `MISS` starter.
- **D3.** Velocity direction picks are a tie-break, not a leg source. Decliner unders at the main line hit 56.9% and gainer overs 53.6% on Kalshi main-line quotes [I, CLA-307, 641 and 644 legs]. Sixteen legs at 90% hit 18.5% of the time; swapping one for a 57% leg cuts that to 11.7%.
- **D4.** At most 2 strikeout legs per slip from MLB, from different games [P].
- **D5.** A Dabble leg has no quote, so its band comes from the baseline probability; log class and `d3` on every MLB pitcher leg for the post-mortem.

### 5.6 Right-tail breakouts (shadow only)

Tag `TAIL_VELO_UP` on a YES rung priced 2–25c for an `UP` starter (2026: 14.6% against 12.6c, efficiency 1.08, z about 1.5). Paper-test on single contracts only; a live YES leg would need a `*PROT` series and Blaine's approval.

### 5.7 Spin (definitions only; no data)

`ds3` = four-seam spin, last three starts minus the previous eight, league-centred, in rpm. Provisional log-only tag at `ds3 ≤ −40`. Measured noise [I, one day, 30 starters]: 65 rpm pitch to pitch, so about 10 rpm on a 42-fastball start mean. No rule may depend on spin until a pitch-level feed with `release_spin_rate` and `pitch_type` is captured.

## 6. Worked examples

Slate of August 5, 2026, using the pre-game `d3` and the captured quotes (bid/ask in cents); results are shown afterwards for the audit. 29 pitchers had a floor at 85c+: 4 decliners, 2 gainers, 3 no-read. [V]

**6.1 An eligible anchor.** Paul Skenes, `d3` −0.18, class `FLAT`: 4+ at 92/93. Passes I2, I3. Rating = mid 92.5c. Result: hit.

**6.2 Decliner veto (V1).** Dean Kremer, `d3` −0.85: 2+ at 93/94, 3+ at 82/83. Both vetoed. Results: 2+ hit, 3+ missed.

**6.3 The veto costs winners too.** Sonny Gray (−0.75) 3+ at 89/90, Shota Imanaga (−1.06) 3+ at 85/86, Nick Martinez (−0.66) 2+ at 85/86: all vetoed, all hit. On this slate the four decliner floors went 4 for 4. The rule is worth about 3 points per leg on average, not a per-slate guarantee.

**6.4 No-read (V2).** Drew Anderson, no reading: 1+ at 91/92. Not rated from the model, not an anchor. Result: missed (zero strikeouts).

**6.5 A capped safer rung (V3).** Bryan Woo, `d3` +0.26: 3+ at 95/96 and 4+ at 87/88. Suppose the wave already has $12.50 of a $50.00 wave on Woo 3+. Do not move to Woo 4+. Switch to another eligible pitcher: Kyle Harrison 3+ at 94/95 (`d3` +0.09) or Reid Detmers 4+ at 90/91 (−0.08).

**6.6 An eligible leg that lost.** Eric Lauer, `d3` +0.73, class `UP`: 2+ at 86/87, missed. Casey Mize, `d3` −0.24, `FLAT`: 2+ at 91/92, missed. Class `UP` does not lift a rating above the mid (I4).

**6.7 Ticket arithmetic.** Three floors from three games, $2.50 ticket: Skenes 4+ (93c), Harrison 3+ (95c), Detmers 4+ (91c). Product of asks 0.804, so the group contributes 1.24x; at mids the joint hit estimate is 0.925 × 0.945 × 0.905 = 79.1%. All three hit. A tail-total booster added to this ticket must come from a game other than these three (N4).

**6.8 Right-tail shadow tag.** Hunter Brown, `d3` +0.71: 8+ at 16/18 carries `TAIL_VELO_UP`. Paper only. Result: hit; 9+ at 7/8 missed.

**6.9 Dabble.** A slip holding "Kremer more than 2.5 strikeouts" breaks D2; replace it with a non-MLB or eligible-pitcher leg and keep the count at 16.

**6.10 Post-mortem.** For a missed pitcher floor record: class, `d3`, readings used, rung, ask, mid, whether a safer rung existed and its ask, outs recorded, and miss type (`SHORT_OUTING` under 12 outs, `LOW_K_FULL_OUTING` otherwise). Mize above is `LOW_K_FULL_OUTING` on a `FLAT` starter, which is the ordinary 9% miss, not a rule breach.

## 7. Prototype

### 7.1 What ran

Inline `jq` passes on the files in section 2; outputs in `CLA-354_scripts/`:

| File | Contents |
|---|---|
| `res_p1_floor_bands.json` | outcome floors by period, band, class, star tier; start outcomes by class |
| `res_p2_independence.json` | same-game and same-date independence |
| `res_p3_game_legs.json` | moneyline, totals and tail legs by starter class; floor-to-game dependence |
| `res_p4_real_quotes.json` | 2026 quotes: floors, right tail, NO ceilings, supply, pairs, rung step |
| `res_p5_rule_forward.json` | eligibility rule on 2026 quotes: hit, Brier, months, bands |
| `res_p6_star_quotes.json` | 2026 quotes by star tier and class; star floors by rung; clustered error for the rung step |
| `pass_programs.md` | the `jq` program bodies as run |
| `example_slate.jsonl` | the August 5, 2026 slate |

### 7.2 Logic (Python draft, never executed)

```python
SCHEMA = "cla354.mlb05.velo.legrules.v1"

def velo_class(d3):
    if d3 is None: return "MISS"
    if d3 <= -1.0: return "DN10"
    if d3 <= -0.5: return "DN05"
    if d3 < 0.5:   return "FLAT"
    if d3 < 1.0:   return "UP05"
    return "UP10"

def rate_leg(leg, feat):
    """leg: venue, market, rung, side, prot, yes_bid, yes_ask, p_model, game_pk, pitcher_id.
    feat: d3, n_recent, n_base, sinker_share_shift (None if unknown)."""
    d3 = feat.get("d3")
    shift = feat.get("sinker_share_shift")
    if shift is not None and abs(shift) >= 0.15:
        d3 = None                                   # V6
    cls = velo_class(d3)
    codes, action = [], "none_shadow_only"
    mid = None
    if leg.get("yes_bid") is not None and leg.get("yes_ask") is not None:
        mid = (leg["yes_bid"] + leg["yes_ask"]) / 2
    p_side_mid = None if mid is None else (mid if leg["side"] == "yes" else 1 - mid)
    cands = [p for p in (leg.get("p_model"), p_side_mid) if p is not None]
    p_rate = min(cands) if cands else None          # I4
    if cls == "MISS":
        p_rate = p_side_mid                         # V2: never the model
        codes.append("NO_READ_MID_ONLY")
    ask = leg.get("yes_ask") if leg["side"] == "yes" else (
        None if leg.get("yes_bid") is None else 1 - leg["yes_bid"])
    is_floor = leg["side"] == "yes" and ask is not None and ask >= 0.85
    if leg["side"] == "yes" and leg["venue"] == "kalshi" and not leg.get("prot"):
        codes.append("VETO_NOT_PROT")               # I1
    if leg["side"] == "no" and leg["market"] in ("K", "OUTS"):
        codes.append("VETO_PLAYER_NO_CEILING")      # V4
    if is_floor and cls in ("DN05", "DN10"):
        codes.append("VETO_VELO_DOWN_FLOOR")        # V1
    if is_floor and cls == "MISS":
        codes.append("NOT_ANCHOR_NO_READ")
    if leg["side"] == "yes" and ask is not None and 0.02 <= ask <= 0.25 and cls in ("UP05", "UP10"):
        codes.append("TAIL_VELO_UP")                # 5.6, shadow tag
    if leg["venue"] == "dabble" and leg.get("direction") == "more" and cls in ("DN05", "DN10", "MISS"):
        codes.append("VETO_DABBLE_MORE_K")          # D2
    eligible = is_floor and not any(c.startswith(("VETO", "NOT_ANCHOR")) for c in codes)
    return {"schema": SCHEMA, "velo_class": cls, "d3": d3, "p_rate": p_rate,
            "ask": ask, "anchor_eligible": eligible, "codes": codes,
            "dep_group": "G%s" % leg["game_pk"], "action": action, "stake_usd": 0}

def lint_ticket(legs, wave_dollars_by_pitcher, wave_dollars_by_game, wave_total_usd, eligible_pitchers_on_slate):
    errs = []
    pitchers = [l["pitcher_id"] for l in legs if l.get("pitcher_id")]
    if len(pitchers) != len(set(pitchers)): errs.append("N1_TWO_LEGS_ONE_PITCHER")
    k_floors = [l for l in legs if l.get("anchor_eligible")]
    cap = 1 if eligible_pitchers_on_slate < 6 else 3
    if len(k_floors) > cap: errs.append("CAP_K_FLOORS_PER_TICKET")
    floor_games = {l["game_pk"] for l in legs if l.get("pitcher_id")}
    for l in legs:
        if l.get("role") == "booster" and l["game_pk"] in floor_games:
            errs.append("N4_BOOSTER_SHARES_GAME_WITH_FLOOR")
    for p, usd in wave_dollars_by_pitcher.items():
        if usd > 0.25 * wave_total_usd: errs.append("CAP_PITCHER_25PCT:%s" % p)
    for g, usd in wave_dollars_by_game.items():
        if usd > 0.35 * wave_total_usd: errs.append("CAP_GAME_35PCT:%s" % g)
    return errs
```

The capped-rung rule (V3) lives in the builder: when `CAP_PITCHER_25PCT` fires, remove the pitcher from the candidate list for the rest of the wave; never retry him at another rung.

## 8. Shadow-output schema

One JSON line per candidate leg, schema `cla354.mlb05.velo.legrules.v1`:

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `capture_ts_utc`, `first_pitch_utc` | string | capture must precede first pitch |
| `game_pk`, `pitcher_id`, `pitcher_name`, `team`, `opp` | | identity |
| `venue` | `kalshi` / `dabble` | |
| `market`, `rung`, `side`, `prot`, `ticker` | | leg as written; `prot` true for `*PROT` series |
| `yes_bid`, `yes_ask`, `mid` | number or null | cents ÷ 100 |
| `p_model`, `p_rate` | number or null | `p_rate` = `min(model, mid)`; mid only for `MISS` |
| `d3`, `n_recent`, `n_base`, `v_last3`, `v_base8`, `league_drift` | number or null | velocity inputs, all as-of |
| `ds3`, `spin_source` | number or null, string | null until a spin feed exists |
| `velo_source` | `pooled_ff_si` / `four_seam` | which column fed `d3` |
| `velo_class` | enum of section 3 | |
| `star` | bool | `pkbf ≥ 0.27` |
| `anchor_eligible` | bool | |
| `codes` | string array | vetoes and tags from 7.2 |
| `dep_group` | string | game group for N3/N4 |
| `safer_rung_ask`, `tighter_rung_ask` | number or null | for the rung-step audit |
| `wave_pitcher_usd`, `wave_game_usd`, `wave_total_usd` | number | dollars at capture |
| `action` | always `none_shadow_only` | |
| `stake_usd` | always 0 | |
| `result`, `k_actual`, `outs_actual`, `miss_type` | filled at grading | |
| `protected_picks_on` | always true | standing order |

## 9. Pre-bet audit and post-mortem use

Pre-bet: (1) every YES player leg is `*PROT`; (2) no leg carries a `VETO_*` code; (3) `lint_ticket` returns nothing; (4) every MLB pitcher leg has a `velo_class` and a capture time before first pitch; (5) Dabble slip count is 16. A breach is a block in shadow reporting only; it does not alter any live path until promoted.

Post-mortem, per graded ticket: missed legs by `velo_class`, by `miss_type`, by dependence group (two misses in one group count as one event), and whether any missed leg was a tighter rung taken while a safer rung existed.

## 10. Promotion criteria

Forward 2027 rows only, captured before first pitch, pitcher-clustered errors, every variant counted in the multiple-testing ledger.

| Gate | Claim | Pass | Kill | My estimate of when |
|---|---|---|---|---|
| G1 | V1: excluded classes hit less against ask than eligible on `*PROT` YES floors at 85c+ | difference ≥ 2.0 points, z ≥ 3.0, right sign in at least 5 of 6 months and both halves, on ≥ 1,500 excluded and ≥ 6,000 eligible legs | difference ≤ 0 after 800 excluded legs | 2028 (2026 produced 887 excluded legs) |
| G2 | V3: a decliner's safer rung under-hits its ask | shortfall ≥ 4 points, z ≥ 3.0, on ≥ 300 pitcher-games | shortfall ≤ 0 after 150 | about four seasons at 77 per season; treat as descriptive |
| G3 | 5.6: gainer right-tail YES beats ask | z ≥ 3.0 on ≥ 4,000 legs, both halves positive, paper-tested on single contracts first | hit − ask ≤ 0 after 2,000 | 2028 or later |
| G4 | N2: same-game floors stay independent | monitor: correlation under 0.05 on ≥ 1,000 pairs | re-open N2 if above 0.08 | end of 2027 |
| G5 | spin tag | no test until a pitch-level feed has run a full season | — | not before 2028 |

Passing a gate is a request to Blaine, not a promotion. CLA-307's gate P6 (continuous tilt at 85c+) stays as written; G1 is the class-rule counterpart and the two must be reported together, since they score overlapping legs.

## 11. What was verified, what was not, and limits

Verified here [V]: every table in section 4 except items marked [I]; the August 5 example; the arithmetic in sections 5 and 6.

Not done or not possible:

- No Python ran. The code in 7.2 is a draft with no tests executed.
- No spin data, no pitch-type split, no within-game velocity. The pooled fastball column is the only velocity source, and guard V6 cannot be computed from disk.
- `*PROT` status of the 2026 quotes is unknown; whether Kalshi will list `*PROT` strikeout series in 2027 is unknown. If none are listed, sections 5.1 to 5.4 reduce to logging.
- Game-level tests cover 2023–2025 only (the closing-line table stops there).
- The outs-leg lead (4.2) has no price data behind it.
- The eligibility test on 2026 quotes is a replication of a cell CLA-307 had already seen. z 1.8 to 1.9 is my best estimate of its strength, and it is under the bar.
- The exposure caps are my proposals. The data support their direction (thin slates, independence across pitchers), not the specific percentages.
- The decliner effect has no dose-response, is not consistent across price bands, and its split by star tier changes sign between the outcome baseline and real quotes. My reading is that part of it is selection (which pitchers are in the class) rather than velocity itself, and I would not be surprised if G1 fails.

## 12. Files

- Report: `research/claude_architect/reports/cla-354_leg_selection_rules_velocity_and_spin_decline.md`
- Outputs: `research/claude_architect/reports/CLA-354_scripts/` (`res_p1_floor_bands.json`, `res_p2_independence.json`, `res_p3_game_legs.json`, `res_p4_real_quotes.json`, `res_p5_rule_forward.json`, `res_p6_star_quotes.json`, `example_slate.jsonl`, `pass_programs.md`, `README.md`)
- Inputs reused, read-only: `CLA-259_scripts/ev.jsonl`, `legs259.jsonl`, `starts_slim.jsonl`; `CLA-121_scripts/feat.jsonl`; `CLA-307_scripts/res_direction.json`
