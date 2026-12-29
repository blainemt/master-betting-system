# CLA-421 — Failure-mode and post-mortem review: opponent corner and above-the-break 3 allowance (NBA-05)

Claude Architect worker 8, written 2026-12-27 (PT). Research only: no bet, RFQ, production edit, daemon action or commit. Sport scope NBA (the only core sport this catalog row touches). Every placed or tracked result used is from a game on or before **2026-12-26**; nothing from the sealed Dec 27+ holdout was opened.

Scripts, extracts and the shadow file: `research/claude_architect/reports/CLA-421_scripts/` (README lists every file, program and check value).

Prior work this builds on: CLA-142 (walk-forward validation, verdict reject / shadow only), CLA-232 (as-of prototype and H1 forward test), CLA-326 (threes leg rules). This brief asks a different question from those: **of the legs and tickets that actually failed, how many failed for a reason this feature measures, and would any rule built on it have won more tickets than it cost?**

---

## 0. Verdict

**No fix built on opponent corner / above-the-break three allowance would have raised ticket hit rates. Keep NBA-05 at zero weight; keep the shadow log; add the failure-cause tag (section 12) to post-mortems, because that tag is useful on its own.**

The evidence, in order of weight:

1. **The feature does not explain the misses it is supposed to explain.** Opponent allowance is a three-point *attempt* signal (CLA-142: attempt frequency allowed carries over at slope 0.61; accuracy allowed does not). Of 44 missed threes YES floors with a box line, 25 were accuracy misses (player got his normal attempts and missed), 8 were minutes, and only 11 were volume shortfalls. Of the 13 misses against stingy (LO) zones, **1** was a volume shortfall. On placed players who played their minutes, realized three-point attempts ran 1.058x the window average against LO opponents and 1.095x against HI, a difference of about 3.4% of attempts (section 4.2), far inside Poisson noise.
2. **Two-sided ticket counterfactuals are lopsided against every rule.** The broadest rule (veto YES floors against LO zones) would have pulled 296 unique legs that hit 239 times (passed winners) to avoid 57 misses, touched 202 tickets and rescued 4 (stake $28.55). 196 of the 202 touched tickets still lose to other legs. The other three rules rescue one ticket each (section 5).
3. **Placed-panel signals do not survive the tracked panel or the walk-forward.** The largest placed-panel contrasts (points NO ceilings against HI zones −7.7 pp, game-clustered z −2.45; threes NO slope −2.8 ± 1.5 pp per 0.1 log-index) reverse or vanish on the 3,142 tracked 85c+ legs (+0.4 ± 1.2, +1.2 ± 1.5). An expanding-window haircut *worsens* Brier on all five tracked rules (section 6).
4. **One cell to keep watching, not to act on:** protected points YES floors against LO zones hit 25 of 38 (65.8%) at an 86.0c ask, against 76.3% for all protected points floors. That is mostly the known protected points shortfall (CLA-394: shared with standard YES) concentrated on three dates; game-clustered it is −12.7 ± 10.8 pp (z −1.17), and the six LO misses with a box line split 3 minutes, 2 three-point shortfalls, 1 other: not a pattern of fewer attempts allowed (sections 3.3, 4.1). Forward test F-421a, log only (section 12.5).
5. **Dabble and boosters: nothing.** 235 graded Dabble NBA threes/points legs give cells of 2 to 26 with no consistent sign; NBA total and team-total legs split by game three-frequency excess (H2's `game_xtf`) span 4 to 8 dates per cell with no pattern (sections 8, 9).

What *would* have raised hit rates on the tickets reviewed is outside this feature: single-leg sizing (one $24.99 five-leg ticket lost on a 5+ points floor, 0-for-5 from three with normal attempts) and the protected points shortfall already under review in other briefs.

---

## 1. Sources, seals and joins

| Source | What it gives | Dates | Rows used |
|---|---|---|---:|
| `CLA-305_scripts/ticket_legs_rung.jsonl` | every leg of 561 graded Kalshi tickets: market, side, ask, result, stake | Sep 23 – Dec 26 | 18,202 leg instances |
| `CLA-232_scripts/legs232.jsonl` `src: "plc"` | settled placed NBA threes/points contracts with as-of zone features (stage B) | Oct 21 – Dec 25 | 2,107 contracts |
| `CLA-232_scripts/legs232.jsonl` `src: "trk"` | tracked plain NBA threes/points legs (forward tracker), same features | Dec 3 – Dec 25 | 3,142 at ask 85c+, width < 5c |
| CLA-232 stage B re-run (this brief) | features for 92 player-slates the panel lacked, 425 of the leg instances on Dec 26 | Dec 26 and 9 earlier dates | 502 leg instances |
| `CLA-142_scripts/g142.jsonl` | realized box lines with corner / above-the-break attempts | 344 games through Dec 25 (none for Nov 18–30, Dec 22, 23, 26) | 2,336 NBA leg instances with a box |
| `CLA-088_scripts/legs_u.jsonl` + `CLA-232_scripts/stage_b_dabble.jsonl` | graded Dabble NBA threes/points legs with features | Oct 21 – Dec 25 | 235 |
| `CLA-142_scripts/feat142.jsonl` `rt: "tg"` | as-of team defensive three frequency for totals legs | through Dec 25 | 350 total legs with 8+ games on both defences |

**Seal.** The newest result read is Dec 26 (`max(ld)` = 2026-12-26). Dec 27 receipts and tracker rows were not opened.

**Leak control.** Every feature uses games strictly before the slate date (CLA-232 stage B; its parity test reproduced CLA-142's sums on 3,965 of 3,965 rows). The Cleaning the Glass Dec 26 vendor file is not used: CLA-142 showed joining it backwards fakes a result.

**Join quality.** All 3,793 NBA threes/points leg instances got features (3,291 from the panel, 502 from the new stage B run). 125 unique leg-sides are `NA` (no player history on disk: 32 Dec 26 player-slates whose Kalshi prefix did not resolve, plus panel `NO_HISTORY`). 485 leg instances have a null ask and are excluded from calibration but kept in ticket anatomy.

**Zone class.** `HI` if `log_idx_zone ≥ +0.03` (opponent allows more threes from where this player shoots them), `LO` if `≤ −0.03`, `MID` between, `NA` if no history. These are CLA-232's pre-registered cuts; none was tuned here.

---

## 2. Ticket failure anatomy (561 tickets, Sep 23 – Dec 26)

| Item | Count |
|---|---:|
| Tickets | 561 |
| Tickets won (every leg hit) | 10 |
| Tickets with at least one NBA threes/points leg | 337 |
| … of which won | 7 |
| … lost | 330 |
| Lost tickets whose *every* miss was an NBA threes/points leg | 26 |
| Lost tickets with exactly one miss, and that miss an NBA threes/points leg | 10 |

The 10 single-miss tickets are the only ones a leg-level NBA-05 rule could have flipped by itself. Their missed legs by zone class:

| Missed leg (class : series : side) | Tickets |
|---|---:|
| LO : PTS : yes | 2 |
| LO : PTSPROT : yes | 1 |
| LO : 3PT : yes | 1 |
| MID : PTS : yes | 3 |
| MID : 3PT : no | 1 |
| HI : PTS : yes | 1 |
| HI : PTS : no | 1 |

All NBA threes/points misses on all tickets (leg instances), by class: HI 117, MID 205, LO 169, NA 41. LO carries 169 of 532 (31.8%) against a 26.5% share of unique leg-sides (602 of 2,268), so LO legs are slightly over-represented among ticket misses. Section 3 shows that comes from protected points legs on three dates, not from threes.

---

## 3. Real-leg calibration by zone class

### 3.1 Placed legs (unique leg-sides, ask not null)

Gap = hit − ask in percentage points; SE clustered by slate date. Brier is the Brier score of the ask as the forecast.

| Family | Class | n | dates | hit % | ask % | gap | SE | Brier(ask) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 3PT NO | all | 518 | 20 | 90.0 | 89.6 | +0.3 | 0.9 | 0.0853 |
| | HI | 150 | 16 | 88.0 | 89.7 | −1.7 | 1.4 | 0.1030 |
| | MID | 229 | 16 | 89.5 | 89.1 | +0.4 | 1.8 | 0.0893 |
| | LO | 129 | 14 | 92.2 | 90.3 | +1.9 | 1.2 | 0.0637 |
| 3PT YES (plain) | all | 376 | 28 | 83.5 | 83.3 | +0.2 | 1.9 | 0.1309 |
| | HI | 88 | 22 | 86.4 | 84.9 | +1.5 | 4.2 | 0.1174 |
| | MID | 132 | 20 | 87.9 | 82.8 | +5.1 | 3.6 | 0.1146 |
| | LO | 118 | 25 | 80.5 | 84.1 | −3.6 | 4.0 | 0.1444 |
| | NA | 38 | 8 | 71.1 | 78.5 | −7.5 | 5.6 | 0.1770 |
| 3PT YES *PROT | all | 128 | 6 | 86.7 | 87.8 | −1.0 | 2.1 | 0.1097 |
| | HI | 25 | 5 | 84.0 | 88.8 | −4.8 | 7.9 | 0.1404 |
| | MID | 71 | 6 | 88.7 | 87.8 | +0.9 | 3.0 | 0.0943 |
| | LO | 29 | 4 | 82.8 | 86.4 | −3.6 | 10.0 | 0.1314 |
| PTS NO | all | 555 | 22 | 88.5 | 87.6 | +0.9 | 1.2 | 0.0996 |
| | HI | 143 | 20 | 83.2 | 87.9 | −4.7 | 3.4 | 0.1408 |
| | MID | 256 | 20 | 91.8 | 87.0 | +4.8 | 1.4 | 0.0750 |
| | LO | 142 | 19 | 88.0 | 88.2 | −0.2 | 1.8 | 0.0999 |
| PTS YES (plain) | all | 280 | 27 | 82.5 | 82.2 | +0.3 | 2.1 | 0.1380 |
| | HI | 80 | 22 | 85.0 | 84.0 | +1.0 | 4.5 | 0.1201 |
| | MID | 102 | 21 | 83.3 | 82.4 | +1.0 | 3.4 | 0.1367 |
| | LO | 85 | 20 | 82.4 | 82.9 | −0.5 | 3.3 | 0.1356 |
| PTS YES *PROT | all | 152 | 6 | 76.3 | 86.9 | −10.6 | 3.0 | 0.1859 |
| | HI | 26 | 4 | 88.5 | 86.8 | +1.7 | 8.0 | 0.1098 |
| | MID | 82 | 6 | 76.8 | 87.2 | −10.4 | 5.6 | 0.1773 |
| | LO | 38 | 4 | 65.8 | 86.0 | −20.2 | 2.9 | 0.2650 |

Same table restricted to ask 85c+ (the 85%/90% leg band the research priority targets):

| Family | HI n / gap ± SE | MID n / gap ± SE | LO n / gap ± SE |
|---|---|---|---|
| 3PT NO | 134 / −0.9 ± 1.7 (90.3 vs 91.2) | 198 / −0.4 ± 1.3 | 115 / +2.8 ± 1.0 (94.8 vs 92.0) |
| 3PT YES plain | 55 / −0.4 ± 5.8 | 76 / −1.2 ± 4.8 | 66 / **+2.8 ± 2.3** (92.4 vs 89.7) |
| 3PT YES *PROT | 20 / −11.1 ± 7.1 | 47 / +2.3 ± 2.1 | 18 / +5.1 ± 5.8 |
| PTS NO | 108 / −6.7 ± 4.2 (84.3 vs 90.9) | 191 / +2.8 ± 1.5 | 116 / −0.5 ± 2.2 |
| PTS YES plain | 52 / −1.6 ± 5.0 | 55 / −2.2 ± 4.5 | 45 / −1.2 ± 4.6 |
| PTS YES *PROT | 21 / +1.0 ± 4.7 | 61 / −6.2 ± 4.4 | 23 / −19.7 ± 2.9 |

Note the sign of plain threes YES at 85c+: LO floors *out-hit* their ask (92.4% vs 89.7%). A stingy-zone veto on high-probability threes floors would have removed the best-performing cell of that family.

### 3.2 Tracked legs (plain series, ask 85c+, quote width < 5c, Dec 3–25)

| Family | all n / gap ± SE | HI | MID | LO |
|---|---|---|---|---|
| 3PT NO | 1,246 / +0.1 ± 1.1 | 325 / **+1.6 ± 1.5** | 526 / +0.3 ± 1.6 | 395 / −1.2 ± 2.1 |
| 3PT YES | 363 / +2.1 ± 1.6 | 106 / +2.5 ± 3.0 | 166 / +1.7 ± 3.1 | 91 / +2.3 ± 3.2 |
| PTS NO | 1,139 / −1.2 ± 0.7 | 314 / −1.6 ± 1.7 | 489 / 0.0 ± 0.7 | 336 / −2.7 ± 1.4 |
| PTS YES | 394 / −2.0 ± 1.5 | 111 / −4.0 ± 3.7 | 178 / −0.6 ± 2.3 | 105 / −2.2 ± 3.0 |

Halves (Dec 3–14 vs Dec 15–25) flip sign in most cells: e.g. threes YES HI +9.0 ± 2.4 then −2.3 ± 3.7; threes YES LO −2.2 ± 5.7 then +6.8 ± 2.8; points YES MID +5.3 ± 3.1 then −4.2 ± 2.4.

**The right-tail story fails here.** On placed legs, threes NO ceilings against HI zones under-hit (−1.7) and LO over-hit (+1.9). On the larger tracked panel the order is the reverse (HI +1.6, LO −1.2). Points NO is worst against LO on tracked legs, against HI on placed. CLA-232 reported the same tracked-versus-placed sign disagreement on NO legs; it holds on this wider join.

### 3.3 Game-clustered contrasts (placed, class vs rest of family)

Legs in the same game share the opponent and so the zone class; clustering by game is the honest unit.

| Family | LO − rest (pp) | SE | z | HI − rest (pp) | SE | z |
|---|---:|---:|---:|---:|---:|---:|
| plain 3PT NO | +2.4 | 2.9 | 0.83 | −2.6 | 2.6 | −1.01 |
| plain 3PT YES | −7.3 | 4.3 | −1.67 | +0.5 | 4.6 | 0.12 |
| plain PTS NO | −1.6 | 3.0 | −0.53 | −7.7 | 3.1 | **−2.45** |
| plain PTS YES | −1.5 | 5.0 | −0.30 | +0.7 | 5.0 | 0.14 |
| *PROT 3PT YES | −3.0 | 8.0 | −0.38 | −4.3 | 10.6 | −0.41 |
| *PROT PTS YES | −12.7 | 10.8 | −1.17 | +15.1 | 8.0 | 1.90 |

Twelve contrasts; the largest |z| is 2.45, below the Bonferroni bar of about 2.87 for twelve looks, and the same cell is −1.6 ± 1.7 on tracked legs (it is not HI-specific: LO is −2.7 there).

**Protected points YES LO by date** (hits / legs, mean ask):

| Date | LO | rest |
|---|---|---|
| Dec 21 | 11 / 16, 84.0c | 38 / 50, 86.1c |
| Dec 23 | 6 / 9, 88.1c | 15 / 20, 88.4c |
| Dec 25 | 1 / 2, 83.0c | 5 / 7, 87.3c |
| Dec 26 | 7 / 11, 87.7c | 29 / 31, 88.5c |

LO is below the rest on every date, but the whole family is short of its ask on Dec 21 and Dec 23 regardless of class, the LO legs on a date sit in four to six games, and plain points YES LO legs on the same dates show no gap (−0.5 ± 3.3 placed, −2.2 ± 3.0 tracked). The continuous slope for protected points YES points the same way (+6.5 ± 4.4 pp per +0.1 log index, six dates: stingier zones, lower hit rate) but under 1.5 standard errors. Treat as a forward test, not a finding.

### 3.4 Continuous slope of (result − ask) on log zone index

pp per +0.1 of `log_idx_zone` (about 1.5 SD), date-clustered.

| Family | placed slope ± SE (n, dates) | tracked 85c+ slope ± SE (n) |
|---|---|---|
| 3PT NO | −2.8 ± 1.5 (508, 20) | +0.4 ± 1.2 (1,246) |
| 3PT YES plain | +3.8 ± 3.2 (338, 27) | +1.0 ± 3.5 (363) |
| 3PT YES *PROT | −2.2 ± 3.8 (125, 6) | — |
| PTS NO | −2.1 ± 2.4 (541, 22) | +1.2 ± 1.5 (1,139) |
| PTS YES plain | −1.7 ± 3.1 (267, 26) | −1.2 ± 2.6 (394) |
| PTS YES *PROT | +6.5 ± 4.4 (146, 6) | — |

No slope clears two standard errors on either panel, and the two NO-ceiling slopes change sign between panels.

---

## 4. What actually caused the misses

### 4.1 Failure-cause split (unique placed misses with a box line, n = 198 of 310)

Definitions (section 11): `MINUTES` = played under 75% of the 20-game minutes mean; for threes YES, `THREE_VOLUME` = attempts under 60% of the window mean, else `THREE_ACCURACY`; for threes NO busts, `THREE_VOLUME` = attempts over 140% of the window mean, else `THREE_ACCURACY` (hot shooting on normal volume); for points YES misses, `THREES_SHORT` = the three-point shortfall `3 × (mean made − made)` covers at least half the points shortfall; for points NO busts, `THREES_LONG` = the three-point excess covers at least half the excess.

| Family | misses | Minutes | Three volume | Three accuracy | Threes short/long | Non-three |
|---|---:|---:|---:|---:|---:|---:|
| 3PT YES floors | 44 | 8 | 11 | **25** | | |
| 3PT NO ceilings | 40 | 3 | **26** | 11 | | |
| PTS YES floors | 63 | 16 | | | 33 | 14 |
| PTS NO ceilings | 51 | 0 | | | 33 | 18 |

By zone class:

| Family | HI | MID | LO |
|---|---|---|---|
| 3PT YES | 13: acc 9, vol 2, min 2 | 18: acc 6, vol 8, min 4 | 13: acc 10, **vol 1**, min 2 |
| 3PT NO | 14: **vol 12**, acc 2 | 17: vol 9, acc 5, min 3 | 9: vol 5, acc 4 |
| PTS YES | 15: threes 8, other 3, min 4 | 34: threes 17, other 8, min 9 | 14: threes 8, other 3, min 3 |
| PTS NO | 20: **threes 16**, other 4 | 19: threes 10, other 9 | 12: threes 7, other 5 |

Reading:

- **Threes YES floors miss on accuracy, not volume.** That is the part of shooting the opponent does not control (CLA-142: accuracy allowed has slope about −0.25 game to game). Against LO zones, 10 of 13 misses were accuracy and only 1 was a volume shortfall. A "stingy zone" veto on floors targets a failure that did not happen.
- **Threes NO ceilings bust on volume** (26 of 40), and HI-zone busts were volume 12 of 14. This is the one place the mechanism shows up in the misses. It does not show up in the *rate*: HI threes NO ceilings bust no more often than others on the tracked panel (section 3.2). The volume busts are spread across classes in rough proportion to their legs.
- **Points ceilings bust through threes** (33 of 51; 16 of 20 against HI zones). Same caveat: the rate test does not replicate on tracked legs.

### 4.2 Does the zone index move realized attempts at the player level?

Unique placed player-games with a box line, window mean of 2+ attempts, and minutes at least 75% of the mean (854 player-games, 31 dates):

| Class | n | mean log index | attempts / window mean | corner att / expected | above-break att / expected | makes / window mean | 0 threes made |
|---|---:|---:|---:|---:|---:|---:|---:|
| HI | 241 | +0.071 | 1.095 | 1.016 | 1.105 | 1.209 | 14.5% |
| MID | 356 | +0.001 | 1.113 | 1.160 | 1.084 | 1.125 | 16.0% |
| LO | 257 | −0.084 | 1.058 | 1.012 | 1.071 | 1.065 | 19.5% |

OLS slope of attempt ratio on log index: 0.22 per log unit, so the HI-to-LO spread (0.155) is worth about 3.4% of attempts, roughly 0.15 attempts for a five-attempt shooter. The 0-made rate gap (14.5% vs 19.5%) is 5.0 ± 3.4 pp (z about 1.5), and the market already prices it: plain threes YES floors at 85c+ against LO zones hit 92.4% on a 89.7c ask.

---

## 5. Two-sided counterfactuals

Each rule removes legs it flags. "Passed winners" are flagged legs that hit (removing them loses payout); "missed legs avoided" are flagged legs that missed. "Rescued" tickets lost only on flagged legs and would have won with those legs removed. A ticket is "still lost" if it had a flagged leg and another miss.

| Rule | Definition | Leg instances flagged: hit % vs ask % | Unique legs: passed winners / misses avoided | Hit % vs ask % (unique) | Tickets touched | Rescued (stake $) | Won tickets touched | Still lost |
|---|---|---|---|---|---:|---:|---:|---:|
| R1 | NBA threes/points YES floor, zone LO | 555: 78.4 vs 85.7 | 239 / 57 | 80.7 vs 84.3 | 202 | 4 ($28.55) | 2 | 196 |
| R2 | NBA threes/points NO ceiling, zone HI | 492: 87.8 vs 89.2 | 262 / 42 | 86.2 vs 88.8 | 135 | 1 ($2.50) | 4 | 130 |
| R3 | *PROT points YES floor, zone LO | 105: 70.5 vs 88.6 | 30 / 13 | 69.8 vs 86.0 | 52 | 1 ($1.50) | 0 | 51 |
| R4 | points NO ceiling, zone HI, ask 85c+ | 186: 88.7 vs 91.3 | 91 / 16 | 85.0 vs 90.9 | 77 | 1 ($2.50) | 1 | 75 |

The four R1 rescues: the $24.99 five-leg Dec 25 ticket and the $1.50 Dec 25 ticket that both missed only on Stirtz points 5+ (18 minutes, 0 of 5 from three on normal volume, an accuracy miss); and two Dec 1 / Dec 10 tickets that missed only on Dosunmu points 10+ (0 of 5 from three, 37 minutes) and Simons threes 1+ (0 of 5, 28 minutes). All four are accuracy misses on full attempt volume. The rule "rescued" them by coincidence, not through the mechanism it encodes.

**Replacement view.** In practice a vetoed leg is replaced, not dropped. If the replacement is a same-family leg at the same ask that hits at its ask, R1's gain is the flagged legs' shortfall: 3.6 pp per unique leg on 296 legs, but that shortfall is carried by R3's protected points legs (−16.2 pp on 43 legs); R1 without protected points is 231 legs with an ask at 81.8% vs 84.0%, −2.2 ± 2.9 pp (date-clustered), inside one standard error. R2 and R4 are −2.6 and −5.9 pp on placed legs but positive or flat on tracked legs (section 3.2), so a replacement would not have been expected to do better forward.

**Passed winners on the other side (boost rules).** CLA-142's H1 (prefer threes YES 1+ at 90–93c against HI zones) is the opposite move. Tracked analogue through Dec 25: 39 legs, 94.9% vs 90.8% ask, but the walk-forward haircut does not improve Brier (+0.0004 ± 0.0034), and CLA-232 found H1 at 10 of 13 on events CLA-142 had not seen. The formal H1 count started with Dec 27 and stays sealed.

---

## 6. Chronological walk-forward

For each rule, legs are processed date by date. The predicted probability for a flagged leg on date D is `ask + h_D`, where `h_D` = mean (result − ask) of flagged legs on all earlier dates, shrunk by `n / (n + 50)`; clipped to [0.01, 0.995]. Legs on the first flagged date (h = 0) are excluded. ΔBrier < 0 means the haircut helped; SE from date sums.

| Rule | Panel | n | dates | hit % | ask % | mean pred % | Brier(ask) | Brier(walk-forward) | ΔBrier ± SE |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W1 YES floors LO | placed | 258 | 27 | 79.5 | 84.4 | 83.3 | 0.1565 | 0.1556 | −0.0009 ± 0.0012 |
| W2 NO ceilings HI | placed | 289 | 20 | 85.5 | 89.0 | 87.5 | 0.1218 | 0.1217 | −0.0001 ± 0.0006 |
| W3 *PROT PTS YES LO | placed | 22 | 3 | 63.6 | 87.5 | 82.1 | 0.2734 | 0.2506 | −0.0227 ± 0.0152 |
| W3c *PROT PTS YES not LO (control) | placed | 112 | 5 | 81.3 | 87.3 | 82.2 | 0.1516 | 0.1504 | −0.0013 ± 0.0049 |
| W4 PTS NO HI 85c+ | placed | 106 | 18 | 84.0 | 90.9 | 88.9 | 0.1372 | 0.1361 | −0.0011 ± 0.0016 |
| T1 YES floors LO | tracked 85c+ | 185 | 16 | 88.1 | 88.9 | 87.8 | 0.1045 | 0.1055 | **+0.0011 ± 0.0007** |
| T2 NO ceilings HI | tracked 85c+ | 626 | 15 | 91.7 | 91.1 | 90.8 | 0.0745 | 0.0753 | **+0.0008 ± 0.0006** |
| T4 PTS NO HI | tracked 85c+ | 309 | 15 | 90.3 | 91.1 | 90.4 | 0.0858 | 0.0863 | **+0.0005 ± 0.0003** |
| T5 3PT YES HI 90–93c (H1 analogue) | tracked | 39 | 13 | 94.9 | 90.8 | 93.0 | 0.0500 | 0.0504 | +0.0004 ± 0.0034 |
| T6 PTS YES LO | tracked 85c+ | 100 | 16 | 86.0 | 88.8 | 87.3 | 0.1191 | 0.1198 | +0.0007 ± 0.0014 |

Every placed-panel improvement is under one standard error except W3, which rests on 22 legs over three dates. Every tracked rule gets worse. CLA-232 found the same for an expanding shift rule (worse than the ask in 8 of 8 cells).

---

## 7. Near-miss case files (tickets with at most two misses, at least one an NBA threes/points leg)

| Date | Ticket | Legs | Stake | Missed legs (class, log index; realized min/window, 3PA/window, made) | Cause |
|---|---|---:|---:|---|---|
| Oct 30 | S2026JV4HM | 14 | $4.63 | VanVleet 3PT NO 3 at 60c (MID −0.016; 33/30 min, 10/6.5 att, 3 made) | volume |
| Oct 31 | S2026BYRNS | 12 | $1.39 | A. Thompson PTS 10+ at 89c (HI +0.088; 28/35 min, 0/1.2 att, 8 pts) | non-three |
| Oct 31 | S20265IYBZ, S2026YHFPP | 19, 21 | $1.38 each | Achiuwa PTS 10+ at 70c (MID; 25/30 min, 6 pts) | non-three |
| Dec 1 | S2026JROHH | 6 | $1.01 | Adebayo PTS 10+ at 92c (MID −0.022; 36/33 min, 0 of 2 threes, 8 pts) | non-three |
| Dec 1 | S2026X6W7H | 6 | $1.01 | Dosunmu PTS 10+ at 91c (LO −0.061; 37/32 min, 0 of 5 vs 4.6, 6 pts) | threes short (accuracy) |
| Dec 10 | S2026RBMQO | 15 | $1.05 | Simons 3PT 1+ at 83c (LO −0.058; 28/21 min, 0 of 5 vs 5.3) | accuracy |
| Dec 16 | S2026TBP4X | 19 | $2.50 | Marshall PTS NO 15 at 87c (HI +0.050; 29/22 min, 3 of 6, 24 pts) | threes long + minutes up |
| Dec 18 | S2026QNDPX | 46 | $1.00 | Suggs PTS NO 25 at 93c (HI +0.045; 36/27 min, 3 of 9, 45 pts) + Durant REB | non-three (45-point game) |
| Dec 25 | S2026Q4YEA | 5 | $24.99 | Stirtz PTS 5+ (LO −0.064; 18/20 min, 0 of 5 vs 4.5, 2 pts) | threes short (accuracy) |
| Dec 25 | S2026YFZBU | 19 | $1.50 | Stirtz PTS *PROT 5+ at 80c (same game) | threes short (accuracy) |
| Nov 13 | S20267USGF | 41 | $0.90 | D. Jones 3PT NO 4 at 94c (HI +0.152; 29/29 min, 7 vs 4.0 att, 4 made) + Giddey REB | volume |
| Nov 15 | S2026SIYUM | 44 | $1.90 | Marshall 3PT NO 3 at 94c (HI +0.165; 5 vs 3.2 att, 3 made) + Wembanyama 3PT NO 4 (MID; 12 vs 5.6 att) | volume |
| Dec 10 | S2026WKMYS | 47 | $1.04 | Santos 3PT NO 3 (MID; 6 vs 2.2 att) + Cissoko 3PT NO 4 (MID; 7 vs 3.8 att) | volume |
| Dec 10 | S20262UZJF | 38 | $1.05 | Durant 3PT NO 4 at 89c (LO −0.058; 10 vs 3.9 att, 5 made) + Santos REB | volume against a stingy zone |

Pattern: the near-miss threes NO busts are volume spikes, but they hit HI, MID and LO zones alike (Durant took 10 threes against a LO zone). The floors that sank small tickets were 0-for-5-type accuracy nights. Neither failure was predictable from opponent zone allowance. The Dec 25 $24.99 five-leg ticket is a sizing observation (most of that day's NBA stake on one points-5+ floor), not a zone one.

---

## 8. Dabble (16-leg slips)

235 graded NBA threes/points Dabble legs (Oct 21 – Dec 25; 109 with 8+ window games, 85 thin, 41 unjoined):

| Cell | all n: hit % (model p %) | HI | MID | LO |
|---|---|---|---|---|
| threes less (NO-type) | 160: 60.0 (63.9) | 19: 68.4 | 26: 57.7 | 14: 71.4 |
| threes more | 36: 61.1 (63.2) | 7: 57.1 | 11: 63.6 | 9: 55.6 |
| points less | 28: 57.1 (57.8) | 2 | 8 | 3 |
| points more | 11: 54.5 | 3 | 4 | 3 |

Threes unders against HI zones hit *more* (68.4%, 19 legs), the opposite of a right-tail breakout effect. Cells are too small to say anything else. No Dabble rule; Dabble slips stay at exactly 16 legs and NBA-05 does not change which 16.

---

## 9. Independent tail-total and spread boosters

NBA total and team-total legs from the tickets, joined to as-of `game_xtf` (sum of the two defences' three-frequency deviation from league; H2 cut +0.015), both defences with 8+ games:

| Cell | all n (dates): gap pp | H2 (xtf ≥ +0.015) | middle | low (≤ −0.015) |
|---|---|---|---|---|
| TOTAL NO | 48 (8): +8.5 ± 4.2 | 16: +10.6 | 17: +0.5 | 15: +15.3 |
| TOTAL YES | 41 (8): +10.2 ± 3.3 | 15: +12.6 | 11: +6.1 | 15: +10.9 |
| TEAMTOTAL NO | 26 (4): +5.7 | 7: +1.3 | 10: +1.8 | 9: +13.3 |
| TEAMTOTAL YES | 75 (7): +6.3 | 31: +4.0 | 25: +13.5 | 19: +0.8 |

Every cell spans two to six dates. Totals legs on placed tickets beat their asks across the board, which is a selection fact about those tickets, not a three-allowance effect. No booster rule; extreme tail-total boosters keep their existing filters.

---

## 10. Fixes ranked by measured impact on ticket hit rate

| Rank | Fix | Measured effect on reviewed tickets | Recommendation |
|---|---|---|---|
| 1 | Tag every settled NBA prop miss with a failure cause (`MINUTES`, `THREE_VOLUME`, `THREE_ACCURACY`, `THREES_SHORT`, `THREES_LONG`, `NON_THREE`) in the post-mortem | No direct hit-rate effect; it is what showed that 25 of 44 threes floor misses and 4 of 4 LO "rescues" were accuracy | Add to the post-mortem pipeline as a log-only field (section 12). Research artifact until Blaine approves |
| 2 | Protected points YES floors: keep under the existing protected-points review (CLA-393/394) and log the LO cell as F-421a | Would have touched 52 tickets and rescued 1; the family shortfall (−10.6 pp) is the real issue and is class-independent on Dec 21 and 23 | Forward test only |
| 3 | Any zone veto on YES floors (R1) | 239 passed winners for 57 misses avoided; 4 rescues, all coincidental | Reject |
| 4 | Any zone veto on NO ceilings (R2, R4) | 1 rescue each; sign reverses on tracked legs; walk-forward Brier worse | Reject |
| 5 | H1 boost (prefer threes YES 1+ at 90–93c against HI) | Not measurable on tickets; tracked analogue 94.9% vs 90.8% (39 legs) with no walk-forward gain | Keep CLA-232's sealed forward count; no change |
| 6 | H2 total booster | 4–8 dates per cell, no pattern | No change |

No change to Protected Picks: every Kalshi YES player prop stays on `*PROT`. No fix proposes a tighter rung; where a ceiling rung is at its exposure cap, the builder switches player as today.

---

## 11. Exact feature definitions

All sums over games strictly before the slate date (Pacific date = UTC tip − 10 h, CLA-232 convention), from ESPN play-by-play shot coordinates (basket at (25, 0); corner three = `y ≤ 9`; heaves `y > 33` dropped).

```
c3f_opp   = sum(corner 3PA allowed by opponent) / sum(FGA allowed by opponent)
ab3f_opp  = sum(above-break 3PA allowed) / sum(FGA allowed)
c3f_lg, ab3f_lg = same over all team-games before the slate
idx_corner = c3f_opp / c3f_lg            idx_atb = ab3f_opp / ab3f_lg
cs         = (player corner 3PA last 20 + 2.76) / (player 3PA last 20 + 10)
log_idx_zone = ln(cs * idx_corner + (1 - cs) * idx_atb)
zone_class = NA if no player history or no opponent games; HI if log_idx_zone >= +0.03; LO if <= -0.03; else MID
a3, mu3, pmin = player's last-20 means of 3PA, 3PM, minutes
```

Failure cause (settled misses only; needs the realized box line):

```
if minutes < 0.75 * pmin                       -> MINUTES          (any family)
threes YES miss:  tpa < 0.60 * a3              -> THREE_VOLUME   else THREE_ACCURACY
threes NO bust:   tpa > 1.40 * a3              -> THREE_VOLUME   else THREE_ACCURACY
points YES miss:  S = rung - pts;  T = 3 * (mu3 - tpm);   T >= S / 2 -> THREES_SHORT else NON_THREE
points NO bust:   E = pts - rung + 1; T = 3 * (tpm - mu3); T >= E / 2 -> THREES_LONG  else NON_THREE
no box line                                    -> NO_BOX
```

Rules evaluated (R1–R4) are in section 5; walk-forward haircut in section 6.

---

## 12. Implementable output

### 12.1 Where it plugs in

Post-mortem only. After settlement, for each NBA threes/points leg on a settled ticket: attach CLA-232 stage-B features as of the slate (already built for the pre-bet shadow feed), attach the box line, write one `cla421.nba05.pm.v1` row. No pre-bet action, no stake or rung change, `promoted: false`.

### 12.2 Prototype (Python, not executed here; python3 is refused in this runner. The jq equivalent ran and produced the shadow file.)

```python
"""cla421_postmortem.py - NBA-05 post-mortem tagger (log only)."""
import json, math

HI, LO = 0.03, -0.03

def zone_class(status, lz):
    if status == "NO_HISTORY" or lz is None:
        return "NA"
    return "HI" if lz >= HI else ("LO" if lz <= LO else "MID")

def failure_cause(series, side, rung, box, a3, mu3, pmin):
    if box is None or a3 is None or pmin is None:
        return "NO_BOX"
    if box["min"] < 0.75 * pmin:
        return "MINUTES"
    if "3PT" in series:
        if side == "yes":
            return "THREE_VOLUME" if box["tpa"] < 0.60 * a3 else "THREE_ACCURACY"
        return "THREE_VOLUME" if box["tpa"] > 1.40 * a3 else "THREE_ACCURACY"
    if side == "yes":
        short = rung - box["pts"]
        return "THREES_SHORT" if 3 * (mu3 - box["tpm"]) >= short / 2 else "NON_THREE"
    excess = box["pts"] - rung + 1
    return "THREES_LONG" if 3 * (box["tpm"] - mu3) >= excess / 2 else "NON_THREE"

def pm_row(leg, feat, box, n_tickets, stake_usd):
    zc = zone_class(feat.get("status"), feat.get("lz"))
    res = leg["result"]
    is_prot = "PROT" in leg["series"]
    return {
        "schema_version": "cla421.nba05.pm.v1",
        "slate_date": leg["slate_date"], "ticker": leg["ticker"], "series": leg["series"],
        "side": leg["side"], "rung": leg["rung"], "is_prot": is_prot,
        "player_name": feat.get("name"), "opponent": feat.get("opp"),
        "ask": leg.get("ask"), "result": res, "n_tickets": n_tickets, "stake_usd": round(stake_usd, 4),
        "status": feat.get("status"), "log_idx_zone": feat.get("lz"), "log_idx_zone_l10": feat.get("lz10"),
        "log_idx_flat": feat.get("lfl"), "corner_share": feat.get("cs"),
        "threes_att_mean_l20": feat.get("a3"), "threes_made_mean_l20": feat.get("mu3"),
        "minutes_mean_l20": feat.get("pmin"), "zone_class": zc,
        "realized": None if box is None else {k: box[k] for k in ("min", "pts", "tpa", "tpm", "c3a", "ab3a")},
        "failure_cause": None if res != 0 else failure_cause(leg["series"], leg["side"], leg["rung"], box,
                                                             feat.get("a3"), feat.get("mu3"), feat.get("pmin")),
        "rule_hits": {
            "R1_yes_floor_lo": leg["side"] == "yes" and zc == "LO",
            "R2_no_ceiling_hi": leg["side"] == "no" and zc == "HI",
            "R3_prot_pts_lo": leg["side"] == "yes" and "PTSPROT" in leg["series"] and zc == "LO",
            "R4_pts_no_hi_85": leg["side"] == "no" and "PTS" in leg["series"] and zc == "HI" and (leg.get("ask") or 0) >= 0.85,
        },
        "promoted": False, "action": "LOG_ONLY",
    }

def _selftest():
    assert zone_class("OK", 0.03) == "HI" and zone_class("OK", -0.03) == "LO" and zone_class("OK", 0.0) == "MID"
    assert zone_class("NO_HISTORY", 0.2) == "NA"
    box = {"min": 18, "pts": 2, "tpa": 5, "tpm": 0, "c3a": 1, "ab3a": 4}
    # Bennett Stirtz Dec 25: 18 minutes (window mean about 20), 0 of 5 vs 4.45 attempts, 1.85 made per game
    assert failure_cause("KXNBAPTSPROT", "yes", 5, box, 4.45, 1.85, 20) == "THREES_SHORT"
    assert failure_cause("KXNBA3PTPROT", "yes", 1, box, 4.45, 1.85, 20) == "THREE_ACCURACY"
    # Durant Dec 10 threes NO 4: 34 of 34 minutes, 10 attempts vs 3.9, 5 made
    assert failure_cause("KXNBA3PT", "no", 4, dict(box, min=34, tpa=10, tpm=5), 3.9, 1.5, 34) == "THREE_VOLUME"
    assert failure_cause("KXNBA3PT", "yes", 1, dict(box, min=10), 4.45, 1.85, 20) == "MINUTES"
    print("selftest ok")

if __name__ == "__main__":
    _selftest()
```

### 12.3 Shadow-output schema `cla421.nba05.pm.v1`

One JSON object per unique settled NBA threes/points leg-side. File produced here: `CLA-421_scripts/pm421_placed_nba_legs_through_20261226.jsonl` (2,268 rows).

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla421.nba05.pm.v1` |
| `slate_date` | date | Pacific slate date |
| `ticker`, `series`, `side`, `rung`, `is_prot` | | Kalshi market identity; `is_prot` true on `*PROT` series |
| `player_name`, `opponent` | string | ESPN display name and opponent ESPN code |
| `ask` | number or null | side ask at placement |
| `result` | 0/1 | settled leg result |
| `n_tickets`, `stake_usd` | int, dollars | how many tickets carried the leg and their total stake |
| `status` | `OK`, `THIN`, `NO_HISTORY` | player window quality |
| `log_idx_zone`, `log_idx_zone_l10`, `log_idx_flat`, `corner_share` | number | section 11 |
| `threes_att_mean_l20`, `threes_made_mean_l20`, `minutes_mean_l20` | number | player window means |
| `zone_class` | `HI`, `MID`, `LO`, `NA` | section 11 |
| `realized` | object or null | `min, pts, tpa, tpm, c3a, ab3a` from the box |
| `failure_cause` | string or null | section 11; null when the leg hit |
| `rule_hits` | object of booleans | R1–R4 flags, log only |
| `promoted`, `action` | false, `LOG_ONLY` | fixed until Blaine approves a change |

### 12.4 Monitoring query (jq, ran)

```
jq -s -c 'map(select(.result == 0 and .failure_cause != "NO_BOX")) | group_by(.series + ":" + .side) | map({k: (.[0].series + ":" + .[0].side), n: length, by: (group_by(.zone_class) | map({z: .[0].zone_class, causes: (group_by(.failure_cause) | map({(.[0].failure_cause): length}) | add)}))})' CLA-421_scripts/pm421_placed_nba_legs_through_20261226.jsonl
```

### 12.5 Promotion criteria and forward tests

Nothing here is promoted. Any future proposal goes to Blaine first, is paper-tested on single contracts, counted in the multiple-testing ledger, and needs forward t ≥ 3.0 on untouched data (Dec 27 onward, opened only by a later brief at the planned evaluation point).

| Test | Rule | Promote to Blaine for review when | Close when |
|---|---|---|---|
| F-421a | *PROT points YES floor, zone LO | ≥ 60 settled legs on ≥ 8 dates from Dec 27 on; game-clustered (LO − other *PROT points YES on the same dates) ≤ −5 pp with t ≥ 3.0; plain points YES LO on the same dates shows the same sign; misses in LO are not mostly `THREES_SHORT` accuracy (otherwise it is noise the feature cannot see) | after 30 legs the contrast is ≥ 0, or after 60 legs t < 2 |
| F-421b | NO ceilings (threes or points), zone HI, ask 85c+ | ≥ 600 settled legs (tracked plus placed) on ≥ 25 dates; tracked and placed agree in sign; walk-forward ΔBrier ≤ −0.0005 and more than 3 SE below zero; HI-class busts are ≥ 70% `THREE_VOLUME`/`THREES_LONG` | sign disagreement between tracked and placed persists after 300 legs |
| Failure-cause tag | log field only | no promotion needed for a log field; adding it to the live post-mortem code still needs Blaine's yes | n/a |

CLA-232's H1 stop rule (close at the seventh flagged miss) and its 600-leg NBA-05 criterion are unchanged.

---

## 13. Multiple-testing ledger (this brief)

| # | Look | Units | Best statistic | Counted |
|---:|---|---|---|---|
| 1–24 | Placed calibration, 6 families × 4 classes | legs | PTS *PROT LO −20.2 ± 2.9 (date-clustered, 4 dates) | yes |
| 25–42 | Placed 85c+ cells, 6 × 3 | legs | PTS *PROT LO −19.7 ± 2.9 | yes |
| 43–54 | Tracked 85c+, 4 families × 3 classes | legs | 3PT YES LO late half +6.8 ± 2.8 (halves not counted separately) | yes |
| 55–66 | Game-clustered contrasts, 6 × 2 | legs | PTS NO HI z −2.45 | yes |
| 67–76 | Continuous slopes, 6 placed + 4 tracked | legs | 3PT NO placed z −1.9 | yes |
| 77–80 | Ticket counterfactuals R1–R4 | tickets | R1 4 rescues | yes |
| 81–90 | Walk-forward W1–W4, W3c, T1, T2, T4–T6 | legs | W3 −0.0227 ± 0.0152 | yes |
| 91–102 | Dabble 4 cells × 3 classes | legs | none | yes |
| 103–114 | Totals 4 cells × 3 classes | legs | none | yes |

114 looks. At a family-wise 5% Bonferroni bar (|z| ≈ 3.5) nothing survives; the two |z| > 2 cells (PTS NO HI contrast, PTS *PROT LO by-date SE) do not replicate on the tracked panel or under game clustering respectively.

---

## 14. Limits

- **Box coverage.** No box lines for Nov 18–30, Dec 22, 23 and 26 (ESPN summaries not on disk), so 112 of 310 unique misses have no cause, including every Dec 26 miss. The Dec 26 features are as-of and complete; only the cause split lacks that day.
- **Protected series.** Protected threes and points legs exist on six dates only (Nov 10, Dec 20–26). Every protected cell is a handful of dates and few games; date-clustered SEs with four dates understate uncertainty.
- **Placed legs are selected.** They are the builder's picks, not a random sample. The tracked panel is broader but plain-series only.
- **Overlap.** Many placed legs are also tracked legs, and CLA-142 / CLA-232 analysed the tracked panel through Dec 25. This brief's new data are the ticket structure, the Dec 26 placed legs and the failure-cause split; the leg-level zone results are partly a re-read of data those briefs already saw.
- **Cause thresholds** (75% minutes, 60%/140% attempts, half the shortfall) are heuristics set before looking at results, not tuned; changing them moves counts between neighbouring causes but cannot turn accuracy misses into volume misses.
- **Ticket results** use leg results from `ticket_legs_rung.jsonl`; cash-outs and partial fills are not modelled.
- **Tooling.** The Python prototype was not executed (python3 refused in this runner); the jq tagger that produced the shadow file did run.

---

## Appendix A. Analysis programs (ran inline; `T=…/CLA-421_scripts/tl421b.jsonl`)

Zone class and cause definitions are in `CLA-421_scripts/README.md`.

Placed calibration by family and class (date-clustered):
```
jq -s -c 'def zc: …; def cl: length as $n | (map(.y - .a) | add / $n) as $m | (group_by(.ld) | map((map(.y - .a - $m) | add))) as $g | ($g | length) as $G | {n: $n, dates: $G, hit: ((map(.y)|add) / $n * 1000 | round / 10), ask: ((map(.a)|add) / $n * 1000 | round / 10), gap: ($m * 1000 | round / 10), se: (if $G > 1 then (($g | map(. * .) | add) * $G / ($G - 1) | sqrt / $n * 1000 | round / 10) else null end), brier_y: ((map((.y - .a) * (.y - .a)) | add) / $n * 10000 | round / 10000)}; map(select(.nba and .a != null)) | unique_by(.m + .s) | map(. + {zc: zc, fam: ((.ser | sub("KXNBA"; "")) + ":" + .s)}) | group_by(.fam) | map({fam: .[0].fam, all: cl, by: (group_by(.zc) | map({z: .[0].zc} + cl)), hi90: (map(select(.a >= 0.85)) | group_by(.zc) | map({z: .[0].zc} + cl))})' T
```

Game-clustered contrast (class vs rest):
```
def ctr($c): (map(select(.zc != "NA")) | map(. + {g: (.m | split("-")[1]), r: (.y - .a), f: (if .zc == $c then 1 else 0 end)})) as $X | ($X | map(select(.f == 1))) as $A | ($X | map(select(.f == 0))) as $B | ($A | map(.r) | add / length) as $ma | ($B | map(.r) | add / length) as $mb | ($X | group_by(.g) | map({a: (map(select(.f == 1) | .r - $ma) | add // 0), b: (map(select(.f == 0) | .r - $mb) | add // 0)}) | map(pow(.a / ($A|length) - .b / ($B|length); 2)) | add | sqrt) as $se | {diff: ($ma - $mb), se: $se, z: (($ma - $mb) / $se)}
```

Expanding walk-forward haircut:
```
def wf: sort_by(.d) | group_by(.d) as $D | reduce $D[] as $day ({s: 0, n: 0, out: []}; (if .n > 0 then (.s / .n) * (.n / (.n + 50)) else 0 end) as $h | .out += [$day[] | . + {h: $h, p: ([([.a + $h, 0.995] | min), 0.01] | max)}] | .s += ($day | map(.y - .a) | add) | .n += ($day | length)) | .out | map(select(.h != 0)) | …Brier(p) − Brier(a) with date sums…
```

Two-sided counterfactual (per rule `v`): group ticket legs by `tk`; `rescued` = tickets with misses > 0 and every miss flagged; `still_lost` = flagged and another miss; passed winners / misses avoided counted on flagged unique legs.

Continuous slope: OLS of `(y − ask)` on `lz` with date-cluster sandwich SE, reported per +0.1 log index.
