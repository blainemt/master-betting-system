# CLA-786: Walk-forward validation, follow-through on CLA-756 (cross-sport transfer of the CLA-724 leg-selection rules), pass 3

Claude Architect, Worker 4. Written 2026-12-28 (PT). This is research, specification and an **unexecuted** prototype only. No bets were placed and no RFQs were created or accepted. No SQLite, `-wal` or `-shm` file was opened. No production code, daemon, commit or push was touched.

**Scope.** Only the six core sports: NBA, NFL, NHL, NCAAB, NCAAF and MLB. NCAAB stays a control because it is off live tickets. MLB has no December Kalshi legs.

**Method.** The runner needs approval for `python3` and refuses `jq --slurpfile`, so every number comes from inline `jq -s` over two JSONL files. Programs and check values are in `CLA-786_scripts/README.md`. The prototype `CLA-786_scripts/cla786_wf_exposure_gamecap.py` was desk-checked and **not run**.

**Holdout.** Every pass filters first on `date < 2026-12-27` and on a ticker date token of `26DEC01`–`26DEC26`. No Dec 27+ leg or outcome was printed or used.

**Folds.** The window is split into three chronological folds: F1 = Dec 1–9, F2 = Dec 10–18, F3 = Dec 19–26. Walk-forward cells use only earlier dates or folds to set any parameter.

**Personas.** Devon built the tests. **[Maya]** marks red-team notes. **[Sora]** marks cross-domain ideas.

## What this pass adds

CLA-756 (pass 2) left this rule card:

- **T-LATE** withdrawn as a placement-time rule.
- **XS-1** (within-ticket exposure) in shadow: NBA +5.9 pp, z 2.5, fading.
- **A2**: 85c floor in every sport.
- **A3**: NCAAB blocked.
- **M-1**: score at the submit re-quote.
- **CAP-1x**: per-sport unit rule, with NHL C3 at one NO points leg per team.

Every CLA-756 test pooled the whole Dec 1–26 window. This pass runs each item **chronologically** and adds five tests CLA-756 did not run:

| # | New test | Question |
|---|---|---|
| W1 | Expanding-window lead-time probability offset, by sport × class | Does exposure or lead time improve out-of-sample Brier when it is learned only from earlier dates? |
| W2–W3 | XS-1 date by date, with each date's sign forecast from earlier dates only; and XS-1 scored against the tracker's first and last mids instead of the paid ask | Does the NBA gap survive forward, and is it a pricing effect? |
| W4 | The mechanism CLA-756 pre-declared: a stat-share (per-minute rate) shock against L10/L5 | Does it explain at least half the gap? |
| W5–W7 | M-1 placer filter, band calibration (90%+ legs) and class calibration, by fold | Are the card's floors and class rules stable across folds? |
| W8–W9 | Ticket replay: original tickets against card-compliant sub-tickets, with realized wins against Π ask, by fold; and per-leg efficiency by ticket size | Does the card improve realized ticket outcomes, and at what multiplier? |
| W10–W11 | NHL NO-leg pair joint misses and miss overdispersion within team and within game, by fold, on placed legs and on the tracker population | Is C3 (one per **team**) the right unit? |

---

## 0. Bottom line

**Verdict: 0 promotions and no rule changes. XS-1 → REJECT for promotion (kept as a logged field only). C3 (one NHL NO leg per team) is confirmed on the tracker population; the placed-set game effect becomes shadow S786-1.**

1. **Lead time adds nothing out of sample (W1).**
   - An expanding-window offset by sport × class × lead bucket gives Brier 0.0739 on 1,088 NBA prop-NO legs. The class-only offset gives 0.0738 and the raw ask gives 0.0740.
   - In NHL the lead offset makes things worse: 0.0950 against 0.0943 at the ask (397 legs).
   - No sport × class cell gains more than 0.0001 Brier from lead time. **The T-LATE family is closed for probability use.**
2. **The NBA within-ticket gap (XS-1) is gone in the most recent fold (W2).**

   | Fold | Tickets | Weighted gap (pp) |
   |---|---:|---:|
   | F1 | 6 | +5.1 |
   | F2 | 13 | +8.9 |
   | F3 (Dec 21 and Dec 23) | 6 | −1.6 |

   - Each date's sign was forecast from the earlier dates. The forecast was right on the first 4 out-of-sample dates and wrong on the last 2.
   - The largest recent date (Dec 23, 5 tickets, weight 41) is −0.1.
   - Against the tracker mids, the gap is the same as against the ask: +8.8 against the ask, +9.4 against the first mid (m0) and +9.2 against the last mid (m1), on 22 tickets (W3). So it was never a pricing effect.
   - **The pre-declared mechanism fails (W4).** The rate of per-minute stat spikes is the same on long-exposure and short-exposure NO legs (29.0% against 28.4%). The share of starters differs instead: 76% against 69%.
   - So XS-1 fails the §9 mechanism gate of CLA-756, and the last fold reverses it. **Do not use it, even as a tie-break.** Keep `sh_ticket_start_rank` as a logged field only, for the NFL Sunday test.
3. **The card's class exclusions cannot be learned chronologically (W7, W8).**
   - The deciding class, `*PROT` YES under 96c (NBA −4.5 pp on 412 legs; NFL −12.4 on 38), exists **only in F3**. A card that learns its exclusions from earlier folds would have kept it in F3.
   - A learned card would also have dropped 35 NCAAB total legs that ran +5.3.
   - The exclusions stand as Blaine's standing orders. They are **not** walk-forward evidence, and the forward test has to supply that evidence.
4. **On realized tickets, card-compliant legs are calibrated. The card does not make big multipliers (W8).**

   | Tickets | Realized wins | Expected wins (Σ Π ask) | Realized ÷ expected |
   |---|---:|---:|---:|
   | Original tickets (243) | 3 | 10.5 | **0.29** |
   | Card sub-tickets (164) | 52 | 46.3 | **1.12** (F1 0.99, F2 0.89, F3 1.28) |

   - The card sub-tickets have a **median multiplier of only 3–5x**.
   - Per-leg efficiency does not depend on ticket size: −1.2 to −1.9 pp against the ask from 10-leg to 50+-leg tickets, in every fold (W9).
   - The 0.29 loss comes from leg classes and correlation, not from ticket length.
5. **C3's unit, the team, holds on the population. Placed NHL legs also cluster by game, but that does not replicate (W10, W11).**
   - On placed legs, NHL player NO pairs on **opposite** teams of one game double-miss 1.66x the independence rate (30 joint misses against 16.4 expected). Same-team pairs run 1.56x and cross-game pairs 1.01x. Miss overdispersion is D = 1.69 within a game against 1.40 within a team.
   - On the 2.5x larger tracker population, the order reverses. Team D is 1.67 against game D 1.56, and game D is about 1 in F2 and F3 (1.06, 1.09). That matches CLA-762, where opposite-team tracker pairs double-missed *less* than independence.
   - **C3 stays as written.** The placed-set game effect is logged as shadow S786-1 (`sh_nhl_no_same_game`), an exposure guard to re-test on forward tickets. NHL stays a booster sport, not a ladder carrier (CLA-756: ×1–2 per date).
6. **Results that held up by fold** (all in-sample, and none promotable):
   - `*PROT` YES at 96c+: 83 of 83 hit against about 2.0 expected misses, all in F3.
   - Live-sport tail-total NO: 65 of 67 hit at a mean ask of 89.7, against 6.9 expected misses. It is positive in F2 and F3, in NBA and NHL.
   - Prop-NO bands from 85c to 96c: −0.7 to +4.5 in every fold. The 96–98c prop-NO band is negative (−3.7, 56 legs).
   - The tail-total NO class is already pre-registered as F574-1, and this was its sixth look. **It is judged only on forward data.**

---

## 1. Inputs

| Input | Rows used (pre-holdout) | Role |
|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` | Ticket-legs Dec 1–26 with an ask, not void, pregame or no lead: 243 tickets. Unique legs at 85c+: NBA 2,343, NHL 467, NCAAB 381, NFL 174, NCAAF 2 | Ask, hit, `lead_h`, combo, player, team, game, minutes, L5 minutes, L10 mean |
| `CLA-688_scripts/p688.jsonl` | 32,356 tracker legs, Dec 3–26 (NBA 15,312, NCAAB 14,615, NHL 2,429) | First and last pre-tip quotes (m0, m1), widths, outcome |

Data limits:

- `lead_h` is null for every Dec 25–26 leg, so the exposure tests (W1–W4) run on Dec 2–23.
- `*PROT` legs appear only on Dec 21–26 (F3).
- `ticket_won` in `legs_all` counts cash-outs as wins (a known ledger trap), so ticket outcomes are recomputed from leg grades.
- NFL has 45 legs with a lead, on 2 games. NCAAF has 2 unique legs at 85c+. MLB has none. Those three sports get specifications, not results.

---

## 2. W1: Is lead time a usable probability offset out of sample?

**Design.**

- Data: unique pregame legs with `lead_h`, ask 0.85–0.99.
- For each date D, the offset is learned only from dates before D:
  - class offset = (mean of hit − ask for the sport × class) shrunk by n/(n + 100);
  - lead offset = class offset + (bucket mean − class mean) shrunk the same way.
  - Lead buckets: 0–0.5, 0.5–1.5, 1.5–3, 3–6 and 6+ h.
- The adjusted probability is clamped to [0.5, 0.995].
- The first date of each cell is dropped, since it has no training data. Only cells with at least 30 out-of-sample legs are shown.

| Sport | Class | OOS legs | Hit % | Mean ask | Brier at ask | Brier, class offset | Brier, class + lead offset |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | prop NO | 1,088 | 91.9 | 90.7 | 0.0740 | 0.0738 | 0.0739 |
| NBA | standard YES (vetoed live) | 367 | 88.6 | 89.9 | 0.1008 | 0.1008 | 0.1007 |
| NBA | `*PROT` YES < 96c | 78 | 85.9 | 90.2 | 0.1208 | 0.1191 | 0.1190 |
| NBA | team lines | 39 | 92.3 | 88.7 | 0.0713 | 0.0710 | 0.0710 |
| NBA | total NO | 30 | 93.3 | 89.1 | 0.0615 | 0.0614 | 0.0613 |
| NHL | prop NO | 397 | 89.4 | 90.0 | 0.0943 | 0.0944 | **0.0950** |
| NCAAB | team lines | 155 | 92.3 | 90.7 | 0.0698 | 0.0704 | 0.0703 |
| NCAAB | total YES | 81 | 82.7 | 90.7 | 0.1517 | 0.1501 | 0.1510 |
| NCAAB | total NO | 42 | 81.0 | 90.2 | 0.1644 | 0.1648 | 0.1643 |

**Reading.**

- Going from the class offset to the class + lead offset changes Brier by −0.0001 to +0.0001 in every NBA cell. It adds +0.0006 in NHL and +0.0009 in NCAAB total YES.
- Lead time carries no out-of-sample calibration information in any sport with data. This settles the T-LATE probability reading, which CLA-756 had already settled for placement timing.
- **[Maya]** The class-only offset helps only NBA `*PROT` YES under 96c (−0.0017). Those 78 out-of-sample legs are all Dec 21–23, so that is one regime, not a walk-forward replication.

---

## 3. XS-1 within-ticket exposure, walk-forward

### 3.1 W2: date by date, with the sign forecast from earlier dates

Setup:

- Non-`*PROT` ticket-legs, ask 0.85–0.98.
- Per ticket: mean (hit − ask) on legs starting < 1.5 h after submit, minus the same on legs starting ≥ 3 h after submit.
- Weight = min(n_short, n_long). The "prior" column is the cumulative weighted gap over strictly earlier dates.

| Sport | Date | Fold | Tickets | Weight | Gap (pp) | Prior forecast | Sign right? |
|---|---|---|---:|---:|---:|---:|---|
| NBA | Dec 3 | F1 | 5 | 18 | +0.8 | — | — |
| NBA | Dec 8 | F1 | 1 | 9 | +13.8 | +0.8 | yes |
| NBA | Dec 10 | F2 | 5 | 79 | +6.9 | +5.1 | yes |
| NBA | Dec 12 | F2 | 6 | 30 | +7.5 | +6.5 | yes |
| NBA | Dec 16 | F2 | 2 | 9 | +30.5 | +6.7 | yes |
| NBA | Dec 21 | F3 | 1 | 3 | −22.0 | +8.2 | **no** |
| NBA | Dec 23 | F3 | 5 | 41 | −0.1 | +7.5 | **no** (about 0) |
| NHL | Dec 3 / 8 / 16 / 21 | — | 5 / 2 / 1 / 1 | 31 / 2 / 3 / 6 | +1.7 / −25.5 / +2.0 / −17.0 | — | 1 of 3 |
| NCAAB | Dec 3 / 8 / 21 | — | 4 / 7 / 3 | 7 / 19 / 4 | +1.3 / −42.5 / −26.1 | — | 0 of 2 |

NBA by fold: F1 +5.1 (6 tickets), F2 +8.9 (13), **F3 −1.6 (6)**. The pooled estimate is +5.9.

**Date-clustered SE** (7 dates): 2.0, or 2.1 with the small-sample factor, giving t(6) ≈ 2.8.

**[Maya]**

- That t comes from 7 clusters, and Dec 10 alone carries 42% of the weight.
- The forward-most fold carries 23% of the weight, and its estimate is about zero.
- The effect is a front-loaded run that ended. CLA-756 had already seen the fade (H2 +3.8, SE 6.7). The fold split shows the most recent third is null.

### 3.2 W3: is it a pricing effect? (legs joined to the tracker, widths ≤ 5c)

| Sport | Joined legs | Tickets | Dates | Gap against ask | Gap against m0 (first quote, about 9 h out) | Gap against m1 (last pre-tip quote) | Tickets positive |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 1,359 | 22 | 6 | +8.8 (3.5) | +9.4 (3.5) | +9.2 (3.5) | 14–15 |
| NHL | 208 | 5 | 4 | −8.2 (16.1) | −8.1 | −8.8 | 2 |
| NCAAB | 101 | 5 | 2 | −36.1 (16.1) | −35.4 | −35.4 | 1 |

The gap is identical against the ask and against both tracker mids. So the short-exposure legs were not mispriced at submit relative to later quotes. If anything was there, it was in which legs ended up on early games, at equal price information. This matches CLA-756 §3.2.

### 3.3 W4: the pre-declared mechanism (stat-share shock)

Setup:

- NBA non-`*PROT` player props, unique legs, minutes ≥ 10.
- `rr` = (actual ÷ minutes) ÷ (L10 mean ÷ L5 minutes), the per-minute rate relative to recent form.
- A spike is `rr > 1.3`; a slump is `rr < 0.7`.

| Side | Exposure | Legs | Misses | Miss % | Implied miss % (1 − ask) | Median rr | Spike % | Slump % | Median rr on misses | Misses with a spike | Starter % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO | < 1.5 h | 532 | 38 | 7.1 | 9.5 | 0.96 | 28.4 | 28.2 | 1.81 | 36 | 68.8 |
| NO | 1.5–3 h | 203 | 14 | 6.9 | 9.9 | 0.98 | 27.1 | 29.6 | 2.19 | 11 | 70.9 |
| NO | ≥ 3 h | 286 | 29 | 10.1 | 9.6 | 0.93 | **29.0** | 35.3 | 2.09 | 27 | **76.2** |
| YES | < 1.5 h | 257 | 22 | 8.6 | 9.8 | 0.92 | 22.2 | 24.9 | 0.27 | 0 | 84.0 |
| YES | 1.5–3 h | 51 | 7 | 13.7 | 10.8 | 0.92 | 19.6 | 29.4 | 0.49 | 0 | 90.2 |
| YES | ≥ 3 h | 85 | 10 | 11.8 | 10.4 | 0.99 | 27.1 | 34.1 | 0.22 | 0 | 89.4 |

**Reading.**

- Almost every NO miss is a rate spike (74 of 81 across buckets), as it must be. But spikes are **equally frequent** at short and long exposure: 28.4% against 29.0%.
- CLA-756 §9 required a pre-declared mechanism field to explain at least half the gap. Spike frequency explains **none** of the 3.0-pp miss gap on NO legs (10.1% against 7.1%). The gate fails.
- What does differ is composition. Long-exposure NO legs are more often on starters (76% against 69%), and they run long the median rate on misses. That is a selection difference, not post-submit news, which matches W3.
- YES legs at ≥ 3 h show more slumps (34% against 25%), on 85 legs. These are standard YES props that are vetoed on live tickets.

**XS-1 verdict: REJECT for promotion and tie-break use.** It fails both the walk-forward check (F3 −1.6) and the mechanism gate. Keep `sh_ticket_start_rank` and `sh_avail_gap_h` as logged fields so the pre-registered NFL Sunday test (CLA-756 §6) can still run. Its kill test (NFL estimate ≤ 0 after 15 tickets) stands.

---

## 4. W5: M-1, the placer as a filter, by fold

Tracker legs at m1 85–98c, width ≤ 5c, flagged as placed if the ticker appears in `legs_all`. Within game: placed residual minus unplaced residual against m1 (SE), with the number of games.

| Sport | F1 | F2 | F3 |
|---|---|---|---|
| NBA | +3.4 (2.1), 5 games; placed 110 legs at +3.5 | +0.9 (1.3), 49; placed 813 at +1.4 | +0.8 (2.5), 38; placed 359 at −0.4 |
| NHL | +0.9 (3.5), 22; placed 89 at −2.2 | +10.0 (4.9), 3; placed 29 at +6.4 | +2.5 (5.5), 12; placed 56 at −0.2 |
| NCAAB | −3.2 (3.5), 82; placed 187 at −2.5 | −10.6 (10.0), 18; placed 34 at −10.6 | +0.5 (4.0), 35; placed 67 at +2.8 |

- The placer's selection adds nothing in NBA in any fold (+0.8 to +3.4, every cell inside 1.7 SE). NHL cells are too small to read.
- NCAAB is negative in F1 and F2 and flat in F3. That is consistent with CLA-756's −3.3 pooled result, and it is not a regime that fixed itself.
- **M-1 stands as a method rule:** tracker calibration is never evidence about the placed subset.

---

## 5. Bucket tables: 90%+ legs, protected floors, NO ceilings and tail-total boosters

### 5.1 W6: band × class × fold

Unique legs, live-eligible sports (NBA, NHL, NFL, NCAAF; no NCAAB), ask ≥ 0.85. Hit − ask in pp (game-clustered SE), with legs. "Game" means team lines and totals.

| Class | Band | Legs | Hit % | Mean ask | Hit − ask (SE) | Brier | F1 | F2 | F3 |
|---|---|---:|---:|---:|---|---:|---|---|---|
| `*PROT` YES | 85–90 | 191 | 83.2 | 87.1 | −3.8 (0.9) | 0.140 | — | — | 191: −3.8 |
| `*PROT` YES | 90–94 | 187 | 85.0 | 91.5 | −6.5 (0.9) | 0.132 | — | — | 187: −6.5 |
| `*PROT` YES | 94–96 | 72 | 88.9 | 94.4 | −5.5 (3.1) | 0.102 | — | — | 72: −5.5 |
| **`*PROT` YES** | **96–98** | 35 | 100 | 96.5 | +3.5 | 0.0013 | — | — | 35: +3.5 |
| **`*PROT` YES** | **98+** | 48 | 100 | 98.5 | +1.5 | 0.0003 | — | — | 48: +1.5 |
| prop NO | 85–90 | 699 | 89.3 | 87.2 | +2.0 (1.3) | 0.096 | 171: −0.1 | 287: +3.7 | 241: +1.5 |
| prop NO | 90–94 | 731 | 92.1 | 91.5 | +0.5 (1.1) | 0.073 | 77: +4.5 | 372: −0.7 | 282: +1.1 |
| prop NO | 94–96 | 230 | 95.2 | 94.2 | +1.1 (1.4) | 0.046 | 32: +2.7 | 99: +0.9 | 99: +0.7 |
| prop NO | 96–98 | 56 | 92.9 | 96.5 | **−3.7 (2.8)** | 0.068 | 9: −7.7 | 6: +3.5 | 41: −3.8 |
| prop NO | 98+ | 75 | 100 | 98.4 | +1.6 | 0.0003 | — | 2: +2.0 | 73: +1.6 |
| standard YES (vetoed) | 85–90 | 201 | 87.6 | 87.3 | +0.3 (2.4) | 0.109 | 45: +7.9 | 122: −3.6 | 34: +4.4 |
| standard YES (vetoed) | 90–94 | 225 | 89.8 | 91.3 | −1.6 (2.1) | 0.092 | 53: −8.1 | 157: +1.6 | 15: −11.7 |
| standard YES (vetoed) | 94–96 | 54 | 90.7 | 94.2 | −3.4 (3.8) | 0.085 | 18: +0.2 | 30: −7.5 | 6: +5.7 |
| game NO | 85–90 | 79 | 88.6 | 87.3 | +1.4 (4.0) | 0.102 | 4: +12.8 | 11: +3.8 | 64: +0.2 |
| game NO | 90–94 | 53 | 98.1 | 91.7 | +6.5 (1.9) | 0.023 | 2: +10.0 | 16: +8.2 | 35: +5.5 |
| game YES | 85–90 | 28 | 92.9 | 87.4 | +5.5 (5.3) | 0.069 | — | 1 | 27: +5.3 |
| game YES | 90–94 | 13 | 92.3 | 91.0 | +1.3 (7.7) | 0.071 | — | — | 13: +1.3 |

Readings by family:

- **Protected star floors.** Below 96c, `*PROT` YES is negative in every band (−3.8 to −6.5). At 96c+ it is 83 of 83 (about 2.0 expected misses, P ≈ 0.14 under the ask).
  - The game-clustered SEs shown understate the uncertainty. Every `*PROT` leg is from Dec 21–26, about 15 NBA games on four dates.
  - The 96c rule is consistent with the data, but it is **one regime**. There is no fold replication, because `*PROT` did not trade on tickets before F3.
- **NO ceilings (prop NO).** The legs from 85c to 96c are at or a little above the ask in every fold (−0.7 to +4.5). The **96–98c prop-NO band is negative** (−3.7, 56 legs; F1 −7.7, F3 −3.8). This repeats the "98c / width veto" note in the leg-rules index and adds a fold check.
  - The standing orders still bar player NO ceiling traps on live tickets. These rows are calibration evidence, not a licence.
- **90%+ legs generally.** No 90%+ band in any class is materially above the ask outside the zero-miss cells. The ask (or tight mid) remains the leg probability (CLA-780).

### 5.2 W7: tail-total boosters and team lines by sport × fold (unique legs)

| Sport | Class | Legs | Hit % | Mean ask | Hit − ask | F1 | F2 | F3 |
|---|---|---:|---:|---:|---:|---|---|---|
| NBA | total NO | 46 | 95.7 | 89.1 | +6.6 | 2: +11.5 | 12: +2.2 | 32: +7.9 |
| NHL | total NO | 13 | 100 | 91.6 | +8.4 | 1: +10.0 | 4: +7.5 | 8: +8.6 |
| NFL | total NO | 7 | 100 | 89.9 | +10.1 | — | — | 7: +10.1 |
| NCAAF | total NO | 1 | 100 | 92.0 | +8.0 | — | — | 1 |
| NCAAB (control) | total NO | 61 | 86.9 | 89.9 | −3.0 | 9: +11.1 | 30: −10.5 | 22: +1.5 |
| NCAAB (control) | total YES | 133 | 84.2 | 90.8 | −6.6 | 120: −8.6 | — | 13: +11.6 |
| NBA | team NO | 50 | 94.0 | 88.6 | +5.4 | 2 | 9: +10.2 | 39: +3.9 |
| NHL | team NO | 13 | 76.9 | 88.6 | −11.7 | 1 | 3 | 9: −21.9 |
| NBA | prop NO | 1,265 | 92.1 | 90.8 | +1.2 | 133: +4.6 | 639: +1.4 | 493: +0.1 |
| NHL | prop NO | 429 | 90.0 | 90.0 | −0.1 | 156: −1.7 | 126: +0.2 | 147: +1.5 |

**Tail-total NO boosters, live sports pooled:** 65 of 67 hit, mean ask 89.7 (+7.3 pp). That is 2 misses against 6.9 expected (Poisson P(≤ 2) ≈ 0.03). It is positive in every populated fold in NBA and NHL.

- **[Maya]** This is the class's sixth look (CLA-298, 452, 493, 550, 574, here), and the legs overlap those earlier looks. CLA-574's walk-forward shift (mid + δ/2) had paired t −1.63, so even a real hit-rate edge did not convert to a better probability once the shift was learned from earlier data.
- It stays on the **F574-1** forward test: ≥ 15 forward dates, ≥ 150 legs, date t ≥ 3.0, positive in NBA and NHL separately. This pass adds no promotion evidence.
- NCAAB moves the other way again, so it must never be pooled into booster evidence.

### 5.3 Can the card's exclusions be learned chronologically? (from §5.2 and W7)

A card that learns its exclusions from earlier folds only would drop a sport × class with n ≥ 30 and z ≤ −1 (binomial SE at the ask):

| Fold | Learned from | Drops | Effect on that fold |
|---|---|---|---|
| F2 | F1 | NCAAB total YES (120 legs, −8.6, z −3.3) | That class has 0 legs in F2, so no effect |
| F3 | F1 + F2 | NCAAB total YES; NCAAB total NO (39 legs, −5.5, z −1.1) | It drops 35 legs that ran **+5.3**. It keeps NBA `*PROT` < 96c (no earlier data), which ran −4.5 on 412 legs |

The card's decisive exclusions (`*PROT` < 96c, standard YES, NCAAB) are therefore **not** walk-forward validated in this window. The `*PROT` < 96c evidence is entirely F3. The NCAAB exclusion is supported by three independent routes (CLA-724, CLA-748, CLA-756 X6), but none of them is chronological either. They stand as Blaine's standing orders. Forward tickets are the only test left.

---

## 6. W8–W9: ticket-level replay and combo multiplier efficiency

### 6.1 Card replay

The cards:

- **Card V** (the CLA-756 rule card):
  - Drop NCAAB, asks below 85c, `*PROT` < 96c and standard YES props.
  - Then C1 (keep the highest-ask leg per player) and C3 (keep the highest-ask NHL player NO leg per team).
- **Card S** (the standing-order reading): card V, keeping only `*PROT` YES at 96c+, winning-side team YES and tail-total NO. It also drops player NO ceilings.

How tickets are scored:

- Only tickets with at least 2 kept legs are counted.
- W counts sub-tickets on which every kept leg hit.
- E = Σ Π ask, the expected wins if the ask were the true probability and legs were independent.

| Fold | Original: tickets / mean legs / W / E / median multiplier | Card V: tickets / legs / W / E / median multiplier | Card S: tickets / legs / W / E / median multiplier |
|---|---|---|---|
| F1 | 78 / 26.2 / 2 / 4.82 / 142x | 30 / 10.5 / 11 / 11.12 / 3x | 3 / 2.0 / 3 / 2.34 / 1x |
| F2 | 61 / 40.8 / 0 / 1.29 / 188x | 49 / 23.4 / 9 / 10.09 / 5x | 16 / 2.6 / 16 / 12.73 / 1x |
| F3 | 104 / 42.4 / 1 / 4.39 / 161x | 85 / 21.0 / 32 / 25.05 / 5x | 37 / 10.0 / 35 / 25.19 / 1x |
| **All** | 243 / — / **3 / 10.50 (0.29)** | 164 / — / **52 / 46.26 (1.12)** | 56 / — / **54 / 40.26 (1.34)** |

**Reading.**

- On what was actually placed, the original tickets realized **0.29** of their claimed win expectation.
- The same tickets cut down to card-compliant legs realized **1.12** (V) and **1.34** (S).
  - Card V is at the ask in F1 and F2 (0.99, 0.89) and above it in F3 (1.28).
  - Card S is above the ask in every fold.
- **Caveat 1:** the comparison is not at equal multiplier. The card sub-tickets are 3–5x (V) and 1x (S), because historical tickets held few `*PROT` 96c+ or tail-total legs (none at all before F3).
- **Caveat 2:** the card's exclusions were not learned chronologically (§5.3), so the F3 ratio is partly in-sample.
- **What it does show:** the card's legs are not worse than their price at the ticket level, and multiplying them did not destroy calibration (no "parlay correlation tax" once same-player and same-team legs are removed). The card **cannot** be said to reach the 50x–1,000x rungs from the legs placed in December. That is CAP-1 in realized form.

### 6.2 W9: per-leg efficiency by ticket size (ticket-legs, residual against the ask)

| Ticket legs | Tickets | Ticket-legs | Misses | Expected misses | Hit − ask per leg | Median multiplier | F1 | F2 | F3 |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| 2–9 | 14 | 81 | 16 | 17.0 | +1.2 | 2x | 9 tickets: +1.5 | — | 5: +0.4 |
| 10–24 | 68 | 1,214 | 284 | 260.3 | −1.9 | 126x | 30: −3.1 | 19: −0.7 | 19: −1.4 |
| 25–49 | 106 | 3,741 | 531 | 486.9 | −1.2 | 101x | 33: −1.5 | 22: −1.7 | 51: −0.7 |
| 50+ | 56 | 3,910 | 421 | 354.3 | −1.7 | 847x | 6: +0.2 | 20: −1.5 | 30: −2.1 |

There is no size gradient, so per-leg efficiency does not get worse as tickets get longer. The −1.2 to −1.9 pp per ticket-leg (against +1.2 on unique prop-NO legs) is the copy effect: the legs repeated across tickets missed more. That is consistent with the CLA-715 copy guard and the wave-duplicate exposure finding (CLA-293).

For combo efficiency, the binding constraint is which legs go in, not how many.

---

## 7. W10–W11: is C3 (one per team) the right NHL unit?

### 7.1 W10: NHL player NO pairs on the same ticket (unique pairs; joint misses against Π(1 − ask))

| Relation | Pairs | Joint misses | Expected at ask | Lift vs. empirical independence | F1 obs / exp | F2 | F3 |
|---|---:|---:|---:|---:|---|---|---|
| Same player (two rungs) | 54 | 4 | 2.0 | 1.26 | 3 pairs: 0 / 0.0 | 51: 4 / 2.0 | 0 |
| **Same team** | 1,291 | 21 | 14.2 | 1.56 | 354: 11 / 5.4 | 484: 7 / 5.3 | 453: 3 / 3.5 |
| **Opposite team, same game** | 1,384 | 30 | 16.4 | **1.66** | 377: 13 / 5.1 | 535: 15 / 7.5 | 472: 2 / 3.8 |
| Different game | 6,590 | 98 | 111.2 | 1.01 | 1,827: 55 / 53.9 | 3,173: 41 / 44.6 | 1,590: 2 / 12.6 |

### 7.2 W11: overdispersion of NO-leg misses, D = Σ(M − E)² / Σ a(1 − a)

Unique legs at 85c+. Units with ≥ 2 legs. D = 1 means independence.

| Sport | Unit | Units | D (all) | F1 | F2 | F3 |
|---|---|---:|---:|---:|---:|---:|
| NHL | team in a game | 63 | 1.40 | 1.08 | 1.22 | 1.97 |
| NHL | **game** | 38 | **1.69** | 1.33 | 2.27 | 1.55 |
| NBA | team in a game | 157 | 1.18 | 0.95 | 1.27 | 1.11 |
| NBA | game | 87 | 1.27 | 0.56 | 1.49 | 1.17 |

### 7.3 W11b: the same test on the tracker population (NHL points NO, m1 85–98c, width ≤ 5c, one rung per player, p = m1)

| Unit | All: units / legs / misses / expected / D | F1 | F2 | F3 |
|---|---|---:|---:|---:|
| Team in a game | 213 / 1,090 / 107 / 110 / **1.67** | 2.17 | 1.17 | 1.42 |
| Game | 110 / 1,097 / 107 / 111 / **1.56** | 2.14 | 1.06 | 1.09 |

The team is read from the player segment of the ticker against the game code.

**Reading.**

- **Placed legs:** NHL player NO misses cluster by **game**. Opposite-team pairs double-miss 1.66x, and game D (1.69) exceeds team D (1.40) overall and in F1 and F2.
- **Tracker population** (2.5x the legs, 3x the games): the reverse. Team D (1.67) is at least game D (1.56), and in F2 and F3 game D is about 1 (1.06, 1.09) while team D stays above 1 (1.17, 1.42).
  - Game D below team D implies opposite-team legs are, if anything, slightly negatively coupled. That matches CLA-762, where tracker opposite-team points-NO pairs ran 47 against 75.7 double misses (z −2.16) and did not replicate on placed legs.
- So the game-level clustering is a property of the **placed subset** (which skaters, which games and which waves the placer chose), not of the NHL points-NO market. It does not replicate on the population, and in the two later folds the population shows no game effect at all.
- **C3 (one per team) is the right population unit and stays.** The placed-set game effect is the M-1 lesson again: the builder's subset carries its own correlation.
- **[Maya]**
  - Pairs overlap. One high-scoring game creates many pairs, so the pair table overstates the evidence. D is the cleaner unit statistic.
  - On 38 games, placed-leg D has a rough SE of about 0.25 (a χ² approximation with clustering ignored), so 1.69 is roughly 2.5–3 SE above 1.
  - F3 had very few NHL misses (cross-game 2 against 12.6), so the F3 pair lifts are uninformative.
- NBA placed legs show the same pattern, weaker (game 1.27 against team 1.18). It is not strong enough to tighten C1 beyond one leg per player.

**No C3 change.** Log `sh_nhl_no_same_game` as shadow **S786-1**, an exposure guard on the placed set, alongside CLA-762's S762-4. Re-test it on forward paper tickets (§11).

- With or without a game cap, NHL reach stays at CLA-756's ×1–2 per date. NHL is a booster sport, not a ladder carrier.
- **Same-game stack check (SG-1).** A tail-total NO booster and a player NO leg on the same NHL game would share a game shock if one exists. No ticket on disk had both (13 NHL total-NO legs, all hits), so this could not be measured. Pre-register it as a logged flag. It becomes a rule only if forward pairs show a joint-miss lift above 1.2.

---

## 8. Per-sport walk-forward summary

| Sport | What was tested | Walk-forward result | Effect on leg hit probability | Status |
|---|---|---|---|---|
| **NBA** | XS-1 by date; lead offset; mechanism; placer filter by fold; bands by fold; card replay | XS-1 +5.1 / +8.9 / **−1.6** by fold; lead offset ΔBrier ≤ 0.0001; spike rate equal; placer filter null in every fold; prop NO 85–96c at the ask in every fold; 96–98c prop NO −3.7 | None from timing. `*PROT` 96c+ 78 of 78 (F3 only) | XS-1 rejected; card unchanged |
| **NHL** | Same, plus NO-pair and D tests on placed and tracker legs | XS-1 −2.2; lead offset hurts (+0.0006); prop NO at the ask by fold (−1.7, +0.2, +1.5); placed game D 1.69 > team D 1.40, but tracker team D 1.67 ≥ game D 1.56 | Same-team NO legs co-miss in the population; the opposite-team effect is placed-set only | C3 confirmed; S786-1 shadow; booster only; G-GOALIE stays |
| **NFL** | Bands; card replay | 174 unique legs at 85c+, all F3 except 1; `*PROT` < 96c −12.4 (38); `*PROT` 96c+ 5 of 5; tail-total NO 7 of 7 | No fold replication possible | NFL Sunday XS-1 test (CLA-756 §6.2) still open; it is the only remaining XS-1 test |
| **NCAAF** | Coverage | 2 unique legs at 85c+ | — | Spec only |
| **MLB** | Coverage | No December legs | — | Spec only; the 2027 lineup-card test stays |
| **NCAAB (control)** | Placer filter by fold; class by fold | Placed −3.2 / −10.6 / +0.5 within game; totals change sign across folds | Unstable | The live exclusion stands |

**Impact on the brief's priority families:**

- **Protected star floors:** 96c+ only. It is consistent with the data but rests on one regime (F3). Forward tickets must supply the fold replication.
- **Right-tail breakouts:** no admissible class below 96c `*PROT`. No change.
- **Independent extreme tail-total / spread boosters:** tail-total NO is strong in-sample (65 of 67) and judged only on F574-1. Log the same-game stack flag (SG-1) so independence from the ticket's NHL player legs can be checked forward. NBA team NO lines were +5.4 on 50 legs (F2 +10.2, F3 +3.9), which is in-sample and not a rule.
- **Dabble 16:** no Dabble grades after Dec 11 and no start times on slips, so nothing here is testable on Dabble. Slips stay exactly 16 legs. The same-game NHL count (`sh_nhl_no_same_game`) can be shown in slip review as a logged flag only.
- **Combo multiplier efficiency:** per-leg efficiency is size-flat (W9). Card-compliant sub-tickets were calibrated (1.12) but small (3–5x). Reach, not ticket length, is the constraint (CAP-1).
- **Pre-bet and post-mortem audit:** add `sh_nhl_no_same_game` and `sh_c3g_violation` to the immutable snapshot. Keep `sh_ticket_start_rank` for the NFL test. Drop `sh_long_exposure` as a review cue, because it has no forward value.

---

## 9. Rule card after pass 3

| # | Rule | Status | Evidence in this pass |
|---|---|---|---|
| A2 | Floor = Blaine's request (default 0.85), same in every sport | STANDING | Prop NO 85–96c at or above the ask in every fold |
| A3 | NCAAB blocked on live tickets | STANDING | Placer filter negative in F1 and F2; classes unstable |
| P96 | `*PROT` YES only at 96c+ | STANDING (one regime) | 83 of 83 at 96c+; −3.8 to −6.5 below. F3 only |
| M-1 | Score leads at the submit re-quote | STANDING (method) | Placer filter null in NBA in every fold |
| T-LATE | No placement-time or probability use | **CLOSED** | W1: lead offset ΔBrier ≤ 0.0001 (NBA), worse in NHL |
| XS-1 | Within-ticket exposure | **REJECTED for promotion or tie-break**; fields logged for the NFL test only | F3 −1.6; mechanism gate failed (spike 29.0% against 28.4%) |
| C3 | One NHL player NO leg per team | STANDING, unit confirmed on the population | Tracker team D 1.67 ≥ game D 1.56; game D about 1 in F2 and F3 |
| S786-1 | `sh_nhl_no_same_game` (placed-set game clustering) | SHADOW (exposure guard, with S762-4) | Placed game D 1.69 > team D 1.40; not replicated on the tracker |
| SG-1 | Flag a tail-total NO booster on an NHL game that already carries a player NO leg | SHADOW (pre-registered check) | No pair data yet |
| CAP-1x | Reach per sport unit rule | PROPOSED (construction) | Card sub-tickets 3–5x on December's placed legs |

None of this touches live tickets until Blaine has seen it and said yes. Stakes stay flat dollars at Blaine's request. The placer default is $5, so always pass `--stake`.

---

## 10. Specification

### 10.1 Feature definitions

| Field | Definition |
|---|---|
| `sh_lead_h` | `(start_ts − t_submit)/3600`, using the ESPN or league start, never the Kalshi fallback start |
| `sh_exposure_bucket` | `short` if `sh_lead_h` < 1.5; `long` if ≥ 3.0; else `mid`. Logged only |
| `sh_ticket_start_rank` | Rank of the leg's `start_ts` among the distinct starts on the ticket (0 = earliest). Kept for the NFL Sunday test |
| `is_nhl_player_no` | sport = NHL, side = NO, market matches `KXNHL(PTS|GOAL|AST)` |
| `sh_nhl_no_same_game` | Count of `is_nhl_player_no` legs on the ticket with the same `event_id` (including this leg) |
| `sh_c3g_violation` | `sh_nhl_no_same_game > 1` (S786-1 flag; C3 itself stays per team) |
| `sh_sg_stack` | The ticket carries a total-NO leg and an `is_nhl_player_no` leg on the same `event_id` |
| `D_unit` (monitor) | Σ_u (M_u − E_u)² / Σ_u Σ a(1 − a) over units u (team or game) with ≥ 2 legs, with M = misses and E = Σ(1 − ask) |

### 10.2 Shadow schema `cla786.wf_exposure_gamecap_shadow.v1`

- Per leg: `schema`, `leg_id`, `sport`, `game_id`, `p_leg` (= mid, never altered), `sh_lead_h`, `sh_exposure_bucket`, `sh_ticket_start_rank`, `sh_nhl_no_same_game`, `sh_c3g_violation`, `outcome` (filled only after settlement).
- Companion record `cla786.od_monitor.v1`, one per settled week: `week`, `sport`, `unit` (team or game), `units`, `D`, `pairs_same_game`, `joint_miss_obs`, `joint_miss_exp`.

### 10.3 Pseudocode

```
# pre-bet (shadow only; does not change admission or rank)
for ticket in paper_tickets:
    for leg in ticket.legs:
        snapshot.append(shadow_row(leg, ticket.legs))          # cla786 schema
    if any(row.sh_c3g_violation): flag "S786-1: >1 NHL player NO in one game (shadow)"
    if sh_sg_stack(ticket):       flag "SG-1: total NO stacked on NHL player NO game (shadow)"

# C3 stays per team. c3g_filter() exists only to build the counterfactual paper ticket
# for the S786-1 forward test; it never edits a live or paper ticket's admitted legs.
counterfactual = c3g_filter(ticket.legs)

# weekly post-mortem
for sport in (nba, nhl):
    od_team = overdispersion(settled_no_legs, key=(game, team))
    od_game = overdispersion(settled_no_legs, key=game)
    write od_monitor row
wf = wf_within_ticket(settled_nfl_rows)  # NFL Sunday XS-1 test only
```

### 10.4 Prototype

`CLA-786_scripts/cla786_wf_exposure_gamecap.py` uses the standard library only (about 230 lines) and is **not executed**. It contains:

- `wf_within_ticket()`: date-ordered walk-forward with prior-sign checks, scored against `submit_mid` when it exists, else the ask.
- `overdispersion()`
- `c3g_filter()`, which builds the counterfactual one-per-game ticket for the S786-1 test only
- `shadow_row()`
- the holdout filter `pre_holdout()`
- `--selftest` with 9 hand-checkable asserts. Examples: a ticket whose short legs hit while its long leg misses gives a gap of +1.0 at weight 1; a second date with the opposite sign is flagged `sign_ok = False`; two NHL NO legs in one game keep the higher mid; Dec 27 dates and tokens are dropped.

It reads JSONL only and is not wired into `fast_parlay_placer.py` or `prewarm_pool.py`.

---

## 11. Promotion and kill criteria (frozen now; scored only on slates logged after this report)

1. **S786-1 (placed-set game clustering).**
   - Evidence to collect forward: ≥ 40 settled NHL games carrying ≥ 2 paper NO legs on opposite teams.
   - To propose a per-game cap to Blaine, it needs placed-set within-game D ≥ 1.3, an opposite-team joint-miss lift ≥ 1.3, **and** the tracker population showing game D > team D over the same weeks. Population agreement is required because the December placed-set effect did not replicate on the tracker.
   - Kill it if the forward opposite-team lift is ≤ 1.1 after 40 games.
   - No `p_leg` change either way. Any cap stays Blaine's decision.
2. **SG-1.** Log `sh_sg_stack` on every paper ticket. After ≥ 30 settled same-game booster and player-NO pairs, propose a rule only if the joint-miss lift is > 1.2. Otherwise close it.
3. **XS-1 (rejected).** Only the NFL Sunday test survives. It needs ≥ 30 window-spanning tickets over ≥ 8 Sundays, with a within-ticket t ≥ 3.0 against the submit mid **and** a mechanism field (inactives posted after submit) explaining ≥ 50% of the gap. Kill if the estimate is ≤ 0 after 15 tickets. NBA is closed.
4. **P96 and tail-total NO (F574-1).** Count only forward tickets.
   - P96: the 96c+ `*PROT` miss rate stays ≤ 1 − ask + 1 SE over ≥ 150 forward legs on ≥ 10 dates.
   - F574-1 is unchanged.
5. Every promotion still needs forward t ≥ 3.0, an untouched holdout, a ledger entry, and Blaine's yes.

---

## 12. Multiple-testing ledger (this pass)

Cells inspected, by pass:

| Pass | Cells |
|---|---:|
| W1 lead offset (9 cells × 2 offsets) | 18 |
| W2 XS-1 per date and fold | 17 |
| W3 XS-1 against the mids | 9 |
| W4 mechanism | 24 |
| W5 placer filter × fold | 9 |
| W6 band × class × fold | 80 |
| W7 class × fold (counted at about 60%) | 60 |
| W8 ticket replay | 9 |
| W9 ticket size | 16 |
| W10 NHL pairs | 16 |
| W11 overdispersion (placed) | 16 |
| W11b overdispersion (tracker) | 8 |

That is about **283 cells**. With CLA-658 (101), CLA-686 (97), CLA-724 (187) and CLA-756 (210), the family total is about **880**. Holm at m ≈ 880 needs |z| ≥ 4.0.

- No forecast cell reaches it.
- The tail-total NO pooled cell (Poisson p ≈ 0.03) and the placed-set NHL game D (about 2.5–3 SE, and not replicated on the tracker) are below it.

**No cell is promotable. Add these 283 cells to the program ledger.**

---

## 13. Maya and Sora

**[Maya]**

1. *"W8's 1.12 is survivorship: the card keeps the safe legs."* The card uses only pre-bet fields (class, ask, sport, player, team), so there is no outcome leakage. But the class choices were learned on this window (§5.3), and the F3 ratio (1.28) rides on `*PROT` 96c+ and tail-total legs that only existed in F3. Read it as "not worse than the ask", not "better".
2. *"The W4 rate ratio uses the game's own minutes."* Yes. It is a post-game mechanism diagnostic, not a feature. It is used only to test whether exposure changed the stat distribution, and it says no.
3. *"W1 shrinkage k = 100 may be too strong for lead to show."* At k = 100 the populated NBA prop-NO lead buckets (about 210–360 legs each, CLA-756 §3.1) keep 68–78% of their raw offset. The class + lead offset still moved Brier by ≤ 0.0001, so a weaker prior would not change the verdict.
4. *"NHL D uses ask-implied variance, and the NHL points-NO ask runs about 1.8 pp low (CLA-545)."* That bias inflates E and lowers M − E evenly. It does not create between-game clustering, and the cross-game pair lift of 1.01 is the internal control.

**[Sora]: three contrarian hypotheses for `research/dreamer/CONTRARIAN_BACKLOG.md`.** They are listed here only, because this brief allows writes to the report folder only.

1. **Copula by game environment.** Treat each NHL game as one latent "scoring-temperature" factor and fit a one-factor Gaussian copula to player NO legs, with ρ fitted from D_game on earlier games only (D − 1 ≈ (m − 1)·ρ for m legs per game, so D ≈ 1.69 implies a small but non-zero ρ). Price a multi-leg NHL block as a single tranche. Test whether the tranche's realized joint-miss rate matches the copula better than independence on forward games, Fit it separately on the tracker population and on the placed set. A gap between the two ρ values measures how much correlation the builder's selection adds (the S786-1 question).
2. **Mirror of S786-1: the same-game hedge.** If placed opposite-team NO legs share a shock, a tail-total **YES** leg on the same game is a natural hedge. As a research-only Dabble review cue, check whether 16-leg slips that pair an NHL player NO with the same game's Over (a structural "under" pairing reversed) have lower slip variance at equal leg count. Exactly 16 legs, no padding.
3. **Copy-tax accounting.** W9's per-ticket-leg −1.6 against the unique-leg +1.2 says legs repeated across waves miss more. Estimate a "copy hazard": the residual as a function of how many tickets a leg appears on, learned on earlier dates. Test whether capping each leg's appearances across waves (CLA-293's duplicate check) lifts ticket-level realized ÷ expected at equal multiplier. That is a pure construction test using legs that already exist.

---

## 14. Files

- `research/claude_architect/reports/cla-786_walk_forward_validation_follow_through_on_report_cla_756_cro.md` (this report)
- `research/claude_architect/reports/CLA-786_scripts/README.md` (passes, filters, check values)
- `research/claude_architect/reports/CLA-786_scripts/cla786_wf_exposure_gamecap.py` (prototype, not executed)

Inputs were read only. No database, network call, production file or Dec 27+ leg outcome was used.

Related briefs: CLA-293, 298, 385, 545, 550, 574, 649, 658, 686, 715, 724, 748, 756, 780.
