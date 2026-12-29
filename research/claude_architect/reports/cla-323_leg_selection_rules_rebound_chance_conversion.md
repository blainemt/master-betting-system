# CLA-323 — Leg-selection rules from rebound-chance conversion % (catalog item NBA-01)

Written 2026-12-27 (PT) by Claude Architect worker 2. **Research only.** Nothing here is live. No bets, RFQs, production edits, daemon restarts or commits were made.

**Evidence tags.** [M] measured in this run. [C] carried from CLA-138 / CLA-228 or another brief (read, not re-run). [P] proposed design choice, not an empirical optimum. [H] hypothesis, untested.

**What ran and what did not.** Every [M] number comes from inline `jq` programs over files already on disk; programs and outputs are in `CLA-323_scripts/`. Python is refused in this runner, so the Python port in that folder has **not been executed**. True NBA tracking rebound chances are still not on disk; the statistic used is the CLA-138 play-by-play twin (on-floor rebound chances). Results for games on or after 2026-12-27 were not opened; the newest outcome used is from December 26.

---

## 1. What to do

**Conversion % itself does not pick legs. One number built from it does: the cushion, expected rebounds divided by the rung. A rebound YES leg is anchor-grade only when the rung is at most one third of the player's expected rebounds.**

On-floor chances run at about 65 per 36 minutes for everyone, so conversion % is rebounds per minute under another name [C]. Expected rebounds are therefore minutes × 65/36 × conversion, and the only free choice is how far below that number the rung sits.

### 1.1 Rules that the data supports

| # | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| R1 | **Cushion gate.** A rebound YES floor is an `ANCHOR` only at cushion 3+ | expected rebounds ÷ rung ≥ 3.0 (in practice: 2+ on a player expecting 6+) | Walk-forward 98.3% ± 0.5 (688 even-rung cells, 28 dates, every fold 96.7–100%); below 3 the same rungs hit 91–93%. Real legs 18 of 18 | [M] shadow |
| R2 | **Switch player, never a tighter rung** | when the anchor rung is capped or fails price | One rung tighter costs 16.5 ± 0.9 points on the panel (94.3% → 77.8%) and 20.9 on real legs (94.7% → 73.8%) | [M] confirms the standing order |
| R3 | **Protected price band.** A non-anchor Protected YES rebound leg priced 90–95c is not a floor | veto | Real legs 93 of 109 (85.3%) against a mean ask of 0.924, five dates. At 96c+: 46 of 46 | [M] shadow; agrees with the sibling 96c finding [C] |
| R4 | **The class is a gate, not a probability.** Book every leg at its mid | `p_book = mid` | On 697 real YES legs the ask, mid and production calibrated p score Brier 0.0864–0.0866; the class rate scores 0.0958 | [M] |
| R5 | **Rebound floors multiply**, teammates and opponents included | no correlation haircut | Same game: r = −0.004 ± 0.022 (teammates), +0.022 ± 0.025 (opponents). Across games: +0.004 ± 0.006 | [M] |
| R6 | **One exposure per player per ticket** | hard cap | Same-player pairs on placed tickets co-move: r ≈ +0.2 to +0.3 (74 pairs) | [M] small sample |
| R7 | **Rebound-floor budget per ticket** | at most 6 anchors, expected rebound misses ≤ 0.10 | 0.983⁶ = 90.2%. Arithmetic, not an optimum | [P] |
| R8 | **Wave cap** | one player's rebound leg on at most 25% of a wave's dollars (one ticket in a four-ticket ladder) | Standing order to vary players; today one leg rides on 68% of the stake | [P] |
| R9 | **Dabble More / Less classes** | More: rung 2+ at cushion 3+. Less: rung ≥ 3 × expected rebounds | More 98.6% ± 0.4 (836 cells). Less 99.0% ± 0.1 (15,192 cells); 97.2% at 2.5–3× | [M] panel only |

### 1.2 Findings that change current practice

1. **Most rebound legs now being placed are not anchor-grade.** On this morning's 11:57 AM pre-game pool, 6 of 114 Protected rebound YES legs are anchors; 43 have a cushion of 2–3 and 63 are under 2 [M]. On today's 28 receipts, 5 of the 99 distinct rebound legs are anchors. Results for today were not opened.
2. **Today's tickets carry 10 to 45 rebound legs each** (the 24 YES-side tickets) [M]. At the asks alone the chance that every rebound leg on a ticket hits is 4% to 40%; it is lower if the 90–95c shortfall in R3 persists (§5.2).
3. **One rebound leg sits on 19 of 28 tickets**: Jaren Jackson Jr. 2+ at an ask of 0.90, with $55.26 of the wave's $80.88 behind it. 26 rebound legs are on 10 or more tickets [M].
4. **Protection does not cover the usual rebound miss.** Of 62 missed anchor-candidate floors on the panel, 58 were a healthy player at normal minutes who came up short, 38 of them by exactly one rebound. At most 6 (under half the expected minutes) could have been early exits [M].
5. **Four tickets hold NO-side rebound legs** (five distinct legs on the Protected series, asks 0.90–0.94; tag `D27_NBA_NO90`). The runbook's standing order bans player NO ceilings. The receipts do not say whether Blaine asked for these; I am flagging it, not judging it [M].

### 1.3 What the data does not support

- Conversion heat, conversion against position, position, and window minutes as floor filters: all null [M], [C].
- A finer split below cushion 3. On the panel 2–3 hits 92.8% and under 2 hits 91.3% among ladder-rated floors; on real legs the order is not monotone and on December 26 it reversed (18 of 23 against 22 of 23) [M].
- The class rate as a booked probability (R4). On real legs priced 0.85+, band rates average 0.847 against a 90.2% hit rate [M].
- Any claim that the cushion gate beats the 96c price gate on Protected legs. Non-anchor Protected legs at 96c+ went 35 of 35; anchors 11 of 11 [M]. The two gates cannot be separated on this sample. On the standard series, non-anchor legs at 96c+ went 33 of 36 and anchors 6 of 6.
- A team or game correlation cap. The caps in §4 are concentration limits, not correlation fixes [P].

---

## 2. Scope, data and method

**Scope.** NBA rebounds: Kalshi `KXNBAREBPROT` YES floors, rebound right-tail rungs, and Dabble rebound More/Less. The rule shapes (cushion class, anchor rung, one exposure per player) are written so another counting stat can supply its own lookup, but only NBA rebounds were measured. No sport outside the core six is involved.

**Feature definitions (all known before tip).**

| Field | Definition |
|---|---|
| `dc`, `oc`, `sec` | On-floor defensive and offensive rebound chances and seconds, rebuilt from play-by-play (CLA-138 program P1) [C] |
| `reb_conv_20` | (rebounds over the last 20 games with floor time + 60 × position conversion) ÷ (chances over those games + 60). Position conversion is the as-of league rate at the player's position [C] |
| `pmin_20` | Mean box minutes over the last 20 games with minutes above zero |
| `minutes_used` | min(`pmin_20`, production projected minutes) when a projection exists [P]; `pmin_20` on the historical panel |
| `xreb` | `minutes_used × 65/36 × reb_conv_20`. 65 per 36 is the league on-floor chance rate (64.99 measured) [C] |
| `cushion` | `xreb ÷ rung`. Kalshi "2+" is rung 2; a Dabble line of 3.5 is rung 4 |
| `inverse cushion` | `rung ÷ xreb`, for NO and Less legs |
| `anchor_rung` | `2 × floor(xreb ÷ 6)`: the tightest even rung with cushion 3+; 0 means the player has none |
| Class (YES) | `ANCHOR` cushion ≥ 3; `SUPPORT` 2 to 3; `THIN` under 2; `NONE` fewer than 8 prior games |

**Terms.** *Rung*: one threshold on a player's ladder. *Floor*: a YES leg on a low rung. *Ceiling*: a NO leg on a high rung. *Reference ladder*: the CLA-138 walk-forward logistic rung model [C]. *Chosen rung*: the tightest even rung the reference ladder rates 0.90+.

**Panels.**

| Panel | Rows | Source |
|---|---:|---|
| Walk-forward player-games | 3,398 (28 test dates Nov 11–Dec 25, 184 games); 1,088 with a chosen floor | `CLA-228_scripts/wf228.jsonl` + `hist228.jsonl` → `pg323.jsonl` |
| Rung cells, rungs 1–20 | 67,960 | same |
| Real Kalshi YES rebound legs | 1,389 standard-series (17 dates, Dec 3–25), 181 Protected (Dec 21, 22, 23, 25) | `CLA-138_scripts/legs138x.jsonl` |
| Forward day | 114 graded legs with asks, Dec 26 | `CLA-228_scripts/fwd_dec26.jsonl` |
| Placed tickets | 131 tickets with a rebound leg, 578 unique legs, Dec 1–23 | `research/loss_autopsy/legs_all.jsonl` |
| Pre-game pool, Dec 27 11:57 AM PT | 114 Protected rebound YES legs, 13 games, first tip 12:40 PM PT | `data/prewarm_pool/pool_20261227T1157.json` |
| Receipts, Dec 27 | 28 tickets, $80.88 staked, 99 distinct rebound legs | `data/real_bets/2026-12-27_*.json` |

**Method.** Chronological walk-forward: reference-ladder weights for each test block were fitted on earlier blocks [C]; every feature uses games before the slate date. Standard errors are clustered by slate date for leg cells and by game for pair statistics. Brier score is the mean squared error of the stated probability; lower is better.

**One caveat on the cut.** The cushion cut of 3 was chosen in this run after viewing four bands. Walk-forward protects the cell rates, not that choice. Sixteen looks were taken in total (§7); one rule came out of them.

---

## 3. Evidence

### 3.1 Which rung [M]

Panel, 1,088 player-games with a chosen floor:

| Rung | Legs | Hit | Rated |
|---|---:|---:|---:|
| Chosen (tightest even rung rated 0.90+) | 1,088 | 94.3% ± 0.8 | 93.8% |
| One rung tighter (+2), same player-games | 1,088 | 77.8% ± 1.0 | 78.5% |
| One rung safer (−2), where the chosen rung is 4+ | 313 | 97.8% ± 0.8 | 98.0% |
| Chosen rung on those 313 | 313 | 92.7% ± 1.5 | |
| Tightest rung rated 0.96+ | 482 | 98.1% ± 0.7 | |

The tighter rung costs 16.5 ± 0.9 points. By chosen rung: 2+ hits 95.0% (775), 4+ 93.8% (208), 6+ 89.2% ± 2.8 (93), 8+ 12 of 12. By fold the chosen rung hits 94.5%, 92.3%, 93.6%, 96.3%.

Real standard-series legs, 409 player-dates: the tightest rung with an ask of 0.90+ hits 92.9% against a 92.5% ask. Where the next rung up is also quoted tight (206 player-dates), it hits 73.8% against a 75.7% ask, while the chosen rung on those same player-dates hits 94.7% against 93.5%. The market prices the tighter rung about right. It is simply a different kind of leg: 21 points less likely.

### 3.2 The cushion lookup [M]

Every panel player-game, every rung from 1 to 20, grouped by cushion. No model, only the ratio.

| Cushion | Even rungs | YES hit | Fold range | Odd rungs | YES hit |
|---|---:|---:|---|---:|---:|
| 4+ | 235 | 98.7% ± 0.7 | 97.7–100 | 1,478 | 98.3% ± 0.4 |
| 3–4 | 453 | 98.0% ± 0.6 | 96.7–99.2 | 920 | 95.4% ± 0.7 |
| 2.5–3 | 379 | 93.4% ± 1.4 | 92.2–95.5 | 494 | 90.7% ± 1.4 |
| 2–2.5 | 646 | 91.0% ± 1.1 | 89.0–92.0 | 778 | 90.5% ± 1.2 |
| 1.5–2 | 1,373 | 83.7% ± 0.9 | 79.1–87.2 | 1,058 | 82.6% ± 1.3 |
| 1–1.5 | 2,297 | 66.1% ± 1.2 | | 2,392 | 67.6% ± 1.1 |
| 0.67–1 | 3,559 | 36.2% ± 1.1 | | 3,544 | 36.0% ± 0.8 |
| 0.5–0.67 | 3,463 | 14.0% ± 0.7 | | 3,400 | 14.6% ± 0.6 |
| 0.4–0.5 | 3,135 | 5.5% ± 0.4 | | 3,122 | 5.9% ± 0.3 |
| 0.33–0.4 | 2,952 | 3.0% ± 0.4 | | 2,727 | 2.5% ± 0.3 |
| under 0.33 | 15,488 | 0.5% ± 0.1 | | 14,067 | 0.7% ± 0.1 |

- **Cushion 3+ on even rungs: 98.3% ± 0.5 (688 cells).** 665 of them are the 2+ rung on a player expecting 6 or more (98.2%); 23 are 4+ on a player expecting 12 or more (23 of 23).
- The step is at 3, not gradual: 98.0% just above, 93.4% just below.
- The cushion is not scale-free at rung 1. A 1+ rung at cushion 3–4 hits 94.7% (795 cells); odd rungs of 3 or more at cushion 3+ hit 148 of 148. Any rung of 2 or more at cushion 3+: 98.6% ± 0.4 (836).
- NO side: rung at 3 to 5 times expected rebounds hits 99.0% ± 0.1 (15,192); 2.5 to 3 times, 97.2% ± 0.3 (5,640); 2 to 2.5 times, about 94%.

### 3.3 Does the class add to the reference ladder? [M]

Chosen floors (already rated 0.90+ by the ladder), split by class:

| Class | Legs | Hit | Ladder rating | By fold |
|---|---:|---:|---:|---|
| ANCHOR (3+) | 351 | 98.3% ± 0.6 | 95.7% | 98.0, 97.2, 97.6, 100 |
| SUPPORT (2–3) | 553 | 92.8% ± 1.3 | 93.1% | 92.7, 89.7, 93.3, 94.7 |
| THIN (under 2) | 184 | 91.3% ± 1.8 | 92.4% | 93.0, 90.3, 87.0, 94.0 |

- Anchor minus the rest: **+5.9 ± 1.3 points** (z 4.6), same sign in all four folds.
- The ladder under-rates anchors by 2.6 ± 0.6 points. Inside the ladder's own 0.90–0.96 band, cushion 3+ legs hit 97.8% (186) against a 94.9% rating.
- As a *probability* the class buys nothing. Walk-forward lookup (each fold's class rate taken from earlier folds, 778 legs): Brier 0.0539, against 0.0540 for the ladder and 0.0546 for a constant.
- Nulls on the same legs: position (C 93.5%, F 94.4%, G 95.4%), window minutes (under 22: 96.6%; 22–28: 92.5%; 28–32: 94.3%; 32+: 94.6%). The hot-conversion flag failed replication in CLA-228 [C].

### 3.4 Real legs [M]

**Ask against outcome, YES legs, by price band and class** (Protected: Dec 21–25 plus Dec 26; standard series: Dec 3–25):

| Series | Ask band | Class | Legs | Hits | Hit | Mean ask |
|---|---|---|---:|---:|---:|---:|
| Protected | 96c+ | anchor | 11 | 11 | 100% | 0.980 |
| Protected | 96c+ | not anchor | 35 | 35 | 100% | 0.974 |
| Protected | 90–95c | anchor | 1 | 1 | | 0.90 |
| Protected | 90–95c | not anchor | 109 | 93 | 85.3% | 0.924 |
| Protected | under 90c | not anchor | 84 | 74 | 88.1% | 0.848 |
| Standard | 96c+ | anchor | 3 | 3 | | 0.967 |
| Standard | 96c+ | not anchor | 36 | 33 | 91.7% | 0.966 |
| Standard | 90–95c | anchor | 3 | 3 | | 0.940 |
| Standard | 90–95c | not anchor | 367 | 341 | 92.9% | 0.920 |

- **Anchors: 18 of 18** at a mean ask near 0.967. Expected at the ask: 17.4. That is consistent with fair pricing and too few legs to show an edge.
- **Protected 90–95c, not anchor: 85.3% against 0.924**, a shortfall of 7.1 points (about two standard errors unclustered; five dates). On Dec 21–25 alone it is −5.5 ± 2.3 with date clustering. This is the rebound slice of the sibling finding that Protected YES legs under 96c run about 6 points short [C].
- **Protected 96c+: 46 of 46**, anchor or not. The price gate alone was perfect here, so the cushion gate cannot be shown to add to it on Protected legs.
- Standard-series legs at 0.90+ are calibrated overall (92.9% against 92.5%, +0.4 ± 0.9, 409 legs).
- Below cushion 3 the real-leg order is not monotone: Protected under 2 hits 84.9% (53) and 2–2.5 hits 94.9% (39); standard under 2 hits 94.0% (168) and 2.5–3 hits 85.7% (63).

**Forward day, December 26** (features from games through Dec 25): at asks of 0.90+, anchors 5 of 5, SUPPORT 18 of 23, THIN 22 of 23. The SUPPORT/THIN order reversed, which is why §4 treats everything under 3 as one group.

**Which number is the probability?** 697 real standard-series YES legs at asks of 0.85+ with a quote under 5c wide:

| Stated probability | Brier | Mean |
|---|---:|---:|
| Ask | 0.0864 | 0.903 |
| Mid | 0.0865 | |
| Production calibrated p | 0.0866 | 0.899 |
| Class band rate (§3.2) | 0.0958 | 0.847 |
| min(band rate, mid) | 0.0960 | |

Hit rate 90.2%. The band rate is 5 points too low on legs the market already prices high. **Book the mid.** The class decides whether a leg is eligible; it never replaces the price.

### 3.5 Independence [M]

Residual correlation between two legs (outcome minus stated probability), one leg per player and side:

| Pair | Panel pairs | r (panel, vs ladder) | Both missed / expected | Real pairs | r (real, vs ask) |
|---|---:|---:|---|---:|---:|
| Floor–floor, teammates | 1,233 | −0.004 ± 0.022 | 4 / 4.8 | 313 | −0.002 ± 0.051 |
| Floor–floor, opponents | 1,611 | +0.022 ± 0.025 | 7 / 6.2 | 380 | −0.069 ± 0.044 |
| Ceiling–ceiling, teammates | 13,901 | +0.001 ± 0.008 | 68 / 50.1 | 806 | +0.074 ± 0.061 |
| Ceiling–ceiling, opponents | 15,219 | −0.017 ± 0.009 | 63 / 55.2 | 953 | +0.002 ± 0.039 |
| Floor–ceiling, teammates | 8,953 | +0.004 ± 0.010 | 36 / 32.9 | 1,032 | +0.055 ± 0.039 |
| Floor–ceiling, opponents | 9,879 | −0.005 ± 0.010 | 42 / 36.9 | 1,182 | +0.007 ± 0.034 |

- Every interval includes zero or sits within two standard errors of it. Rebound floors in one game multiply.
- The excess of double ceiling misses (68 against 50) is the ladder under-rating ceilings (242 misses against 201 expected), not co-movement.
- **Across games on one slate:** floors r = +0.004 ± 0.006 (28 dates); daily miss counts are 1.15 times binomial variance. Worst day: 6 misses in 51 legs against 3.0 expected (Dec 12). Ceilings are lumpier: 1.66 times binomial, worst day 24 misses against 11.4 (Dec 2).
- **Same player, two markets** (placed tickets, unique pairs with a rebound leg): YES+YES 19 pairs, both hit 68.4% against an ask product of 76.8%, r = +0.21. NO+NO 55 pairs, both hit 72.7% against 81.5%, r = +0.31. The shortfall comes from the single legs running under their asks (NO legs 85.5% and 81.8% against 0.90), and the pairs then move together. One player is one exposure.
- Not measured: rebound floors against a same-game tail total or spread [H]. CLA-104 found the generic same-game overlay null [C].

### 3.6 Why floors miss [M]

62 misses among the 1,088 chosen floors:

| Cause | Misses | Note |
|---|---:|---|
| Conversion at normal minutes | 58 | mean 93% of expected minutes; on-floor chances 60 per 36 |
| Minutes (under 75% of expected, and the rate would have cleared the rung) | 4 | 3 of them under half the expected minutes |
| Chance volume | 0 | |

38 of the 62 missed by one rebound and 17 by two. 12 had under 75% of expected minutes; 6 had under half. CLA-138's wider split (all floors) was about 70% conversion, 24% minutes, under 10% chance volume [C].

Protection pays the pre-game fair price only when a player enters in the first half and never returns. It can cover at most the 6 under-half cases. The typical rebound miss is a healthy player who had the chances and did not convert them.

### 3.7 Right tail [M]

Reference-ladder YES probability on high rungs against outcomes (23,377 rows; the 83 rows rated above 35% are left out of the table and hit 31.3% against 38.7%):

| Ladder says | Rows | Hit | Gap |
|---|---:|---:|---:|
| under 3% | 10,508 | 1.2% | −0.3 ± 0.2 |
| 3–7% | 5,209 | 5.5% | +0.8 ± 0.4 |
| 7–12% | 3,301 | 10.5% | +1.3 ± 0.6 |
| 12–20% | 2,847 | 17.5% | +2.0 ± 0.8 |
| 20–35% | 1,429 | 22.3% | −2.1 ± 1.6 |

Breakouts in the 3–20% zone happen 1 to 2 points more often than the ladder says. Conversion heat does not find them: hot players hit 14.4% (2,414) against 15.8% for the rest (5,163). Conversion well above position: 14.9% against 15.6%. The cushion lookup in §3.2 gives the same picture without a model: a rung at 1.5–2 times expected rebounds hits about 14%, 2–2.5 times about 5.7%, 2.5–3 times about 2.8%, beyond 3 times about 0.6%. Against real asks, CLA-082 and CLA-109 found no edge on rebound tails [C].

### 3.8 Placed tickets, December 1–23 [M]

- 131 tickets carried a rebound leg; the median ticket held 4, and 43 held 6 or more (up to 42).
- **73 of 131 (56%) had at least one rebound miss**; 31 had two or more.
- 86 tickets held two or more rebound legs on one team, 60 held three or more in one game, 7 held two rebound legs on one player, 34 stacked a rebound leg with another market on the same player.
- Unique placed legs: YES 90–95c hit 92.2% against 0.921 (129); YES under 90c hit 81.0% against 0.837 (121); NO 90–95c hit 94.9% against 0.921 (158); NO under 90c 84.6% against 0.842 (149). All on the standard series. The NO result does not reopen the standing order; it is recorded for completeness.

---

## 4. The rules

Rule IDs are for the shadow feed and the lint. Everything is shadow-only until §7 is met and Blaine says yes.

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

Protected Picks stays on for every ticket and every YES player prop is on a `*PROT` series. Nothing below loosens that.

**Inclusion**

| ID | Rule | Threshold |
|---|---|---|
| K-IN-1 | Series and side | YES on `KXNBAREBPROT` only |
| K-IN-2 | History | 8+ prior games with minutes; shadow status not `NO_HISTORY` / `HISTORY_LT_8` |
| K-IN-3 | Cushion gate | cushion ≥ 3.0 → `ANCHOR`. The leg must be at or below `anchor_rung` |
| K-IN-4 | Minutes | `xreb` uses the lower of window minutes and the production projection [P]. A projection 5+ minutes under the window → `REVIEW` |
| K-IN-5 | Price | Anchors are expected at 96–98c. An anchor quoted under 96c is flagged, not rejected. An anchor at 99c is allowed but spends more hit probability than it buys (table below) |
| K-IN-6 | Quote | Bid ≥ 0.30. Width over 5c → `REVIEW` |
| K-IN-7 | Fresh history | Every team game since the player's last on-disk game is on disk; otherwise `REVIEW` (`STALE_HISTORY`) |
| K-IN-8 | Timing | Pre-game only, built after the injury report |

**Booked probability:** `p_book = mid`. The class rate is never booked (§3.4).

**Open option for Blaine [P].** On 100x only, allow up to two non-anchor legs priced 96c+ with cushion 2–3. For: Protected legs at 96c+ went 46 of 46. Against: non-anchor standard-series legs at 96c+ went 33 of 36, and the panel says 92%. The stage implements the strict version (anchors only).

**Vetoes**

| ID | Code | Trigger | Basis |
|---|---|---|---|
| K-V-1 | `NO_PLAYER_CEILING` | NO side on a player prop | Standing order |
| K-V-2 | `YES_NOT_PROT` | YES leg off a Protected series | Standing order |
| K-V-3 | `NOT_PREGAME` | Game started | Standing order |
| K-V-4 | `NO_SHADOW_ROW` / `HISTORY_LT_8` | No feature row or thin history | K-IN-2 |
| K-V-5 | `CUSHION_UNDER_3` | Cushion 2 to 3 | §3.2, §3.3 |
| K-V-6 | `THIN_CUSHION` | Cushion under 2 | §3.2 |
| K-V-7 | `EMPTY_BOOK` | No bid or bid under 0.30 | CLA-213 [C] |
| K-V-8 | `INJURY_TAG` | Status other than not listed, available or probable | Precaution [P] |
| K-V-9 | `TICKER_UNPARSED`, `AMBIGUOUS_PLAYER_TOKEN`, `NO_CUSHION`, `NO_HISTORY` | Data faults: the leg cannot be classed | Fixed stage only (§6.4) |

Flags that do not veto: `PROT_UNDER_96` (the R3 band), `ASK_ABOVE_CLASS_RATE`, `WIDE_QUOTE`, `STALE_HISTORY`, `MINUTES_BELOW_WINDOW`.

**Exposure caps**

| ID | Cap | Value | Basis |
|---|---|---|---|
| K-E-1 | Rebound legs per player per ticket | 1 | A second rung on one player is the same bet |
| K-E-2 | Other markets on a player who has a rebound leg | 0 on 250x, 500x, 1000x; 1 on 100x | r ≈ +0.2 to +0.3, 74 pairs [M]; [P] |
| K-E-3 | Rebound floors per team per ticket | 2 | Concentration only; r ≈ 0 [M]; [P] |
| K-E-4 | Rebound floors per game per ticket | 3 | [P] |
| K-E-5 | Rebound floors per ticket | 6, and Σ(1 − 0.983) ≤ 0.10 | 0.983⁶ = 90.2% [P] |
| K-E-6 | One player's rebound leg across a wave | ≤ 25% of the wave's dollars; one ticket in a four- or five-ticket ladder | Standing order to vary players [P] |

Dollar form of K-E-6: a ladder of four $2.50 tickets ($10.00) allows $2.50 on any one player's rebound leg. Today's 28-ticket wave ($80.88) would allow $20.22.

**Independence**

| ID | Requirement |
|---|---|
| K-I-1 | Rebound floors in different games multiply, no adjustment |
| K-I-2 | Teammates and opponents multiply, subject to K-E-3 and K-E-4 |
| K-I-3 | Two legs on one player count as one leg for exposure and for the leg count |
| K-I-4 | No restriction against the game's moneyline, spread or tail-total booster is supported or refuted here [H]; existing booster rules apply unchanged |
| K-I-5 | A slate-level allowance: expect daily floor misses to vary about 1.15 times binomial. No haircut follows from that |

**Right-tail breakouts.** A rebound breakout is a YES leg at a rung above expected rebounds. It must be on a Protected series, is booked at its mid, and is limited to one per ticket [P]. It never shares a ticket with a floor on the same player (K-E-1). Use §3.2 as the sanity check: about 14% at 1.5–2 times expected, 6% at 2–2.5 times, under 3% beyond. Conversion heat is not a reason to add one.

**Rung switch.** If the anchor rung is at its cap or fails the quote test, move to another player. Never move up a rung on the same player: 77.8% against 94.3% on the panel, 98.3% for another anchor.

**Multiplier efficiency.** For ask *a* and true probability *q*: `eff = ln(1/a) ÷ ln(1/q)`, multiplier gained per unit of hit probability spent. A leg earns its place when `eff ≥ 1`.

| Leg | Ask | True probability | Multiplier added | eff |
|---|---:|---:|---:|---:|
| Anchor | 0.96 | 0.983 | 1.042x | 2.38 |
| Anchor | 0.97 | 0.983 | 1.031x | 1.78 |
| Anchor | 0.98 | 0.983 | 1.020x | 1.18 |
| Anchor | 0.99 | 0.983 | 1.010x | 0.59 |
| Cushion 2–3 at its panel rate | 0.94 | 0.92 | 1.064x | 0.74 |
| Protected 90–95c at the real-leg rate | 0.93 | 0.875 | 1.075x | 0.54 |
| Cushion 1.5–2 at its panel rate | 0.91 | 0.837 | 1.099x | 0.53 |

Six anchors at an average ask of 0.975 add 1.16x to a ticket and cost 9.8% of its hit probability. Rebound floors are ballast, not the engine of a 250x ticket.

### 4.2 Dabble 16-leg slips

The slip is always exactly 16 legs. Rung = line + 0.5.

| ID | Rule |
|---|---|
| D-1 | A rebound **More** leg qualifies only at rung 2+ with cushion ≥ 3 (98.6% ± 0.4). Rung 1 needs cushion 4+ (98.3%) |
| D-2 | A rebound **Less** leg qualifies at inverse cushion ≥ 3 (99.0%) and, as a second choice, 2.5–3 (97.2%). Below 2.5 it is not a slip leg (about 94%) |
| D-3 | Main lines sit near cushion 1, where More hits between 36% and 68% depending on which side of 1 the line falls. They never qualify on either side |
| D-4 | At most 3 rebound legs per slip, one per player, at most 2 per game [P]. No more than 2 of them Less legs: ceiling misses bunch by slate (1.66 times binomial) |
| D-5 | Only sides the app actually offers. Blaine places the slip |

Slip arithmetic:

| Slip | All-16 probability |
|---|---:|
| 16 legs at 0.99 | 85.1% |
| 14 at 0.99 + 2 rebound More at 0.983 | 83.9% |
| 16 legs at 0.986 | 79.8% |
| 16 legs at 0.983 | 76.0% |
| 14 at 0.986 + 2 rebound legs at 0.92 (cushion 2–3) | 69.5% |
| 16 legs at 0.972 | 63.5% |

Only 59 graded Dabble rebound legs are on disk, and most sit on main lines [C]. Every Dabble number here is from the panel, not from Dabble results. Whether Dabble offers alt lines deep enough to reach cushion 3 was not checked [H].

### 4.3 Pre-bet audit and post-mortem

**Pre-bet, per ticket:**

1. Every rebound YES leg is on a Protected series; no player NO leg is present.
2. Each rebound leg has a shadow row with `decision` of `INCLUDE`, or `REVIEW` signed off by Blaine.
3. K-E-1 to K-E-5 hold inside the ticket; K-E-6 holds across the wave.
4. The snapshot is before tip and after the injury report.
5. The immutable snapshot records ask, bid, mid, `xreb`, cushion, class, flags and `p_book` for every rebound leg, plus the ticket's rebound-leg count and the product of rebound-leg mids.

**Post-mortem, per rebound miss.** One cause, from the box score and play-by-play:

| Code | Test |
|---|---|
| `EARLY_EXIT` | Under 50% of `minutes_used` |
| `MINUTES_SHORT` | 50–75% of `minutes_used`, and rebounds scaled to full minutes would clear the rung |
| `CHANCES` | On-floor chances under 55 per 36, and rebounds scaled to 65 per 36 would clear |
| `CONVERSION` | Everything else |

Also record: rebounds short of the rung, class and flags at entry, how many tickets and dollars the leg carried, and whether another rebound leg in the same game missed. `EARLY_EXIT` is the only cause Protection can pay on.

---

## 5. Worked examples

### 5.1 This morning's pool, before any tip (no results opened) [M]

Pool generated 11:57 AM PT; first NBA tip 12:40 PM PT. 114 Protected rebound YES legs in, 114 rows out.

| Class | Legs | Mean ask | Under 96c | Mean production p |
|---|---:|---:|---:|---:|
| ANCHOR | 6 | 0.977 | 0 | 0.972 |
| SUPPORT | 43 | 0.942 | 27 | 0.911 |
| THIN | 63 | 0.891 | 59 | 0.831 |
| NONE (under 8 games) | 2 | 0.930 | 2 | 0.936 |

Decisions: 108 `VETO`, 6 `REVIEW`, 0 `INCLUDE`. All six anchors are `REVIEW` because every feature row is `STALE_HISTORY`: the game files for December 22, 23 and 26 are not on disk, so today's cushions rest on data two to seven days old.

The production model, which the stage does not use, orders the classes the same way and sits 3 to 6 points under the asks on the two lower classes.

The six anchors, all at the 2+ rung:

| Player | Ask / bid | xreb | Cushion | Production p | eff |
|---|---|---:|---:|---:|---:|
| Danny Wolf | 0.96 / 0.88 (wide) | 6.58 | 3.29 | 0.954 | 2.38 |
| Cameron Boozer | 0.98 / 0.94 | 7.85 | 3.92 | 0.992 | 1.18 |
| Jaden McDaniels | 0.98 / 0.95 | 6.39 | 3.20 | 0.984 | 1.18 |
| Tari Eason | 0.98 / 0.94 | 6.32 | 3.16 | 0.962 | 1.18 |
| Jabari Smith Jr. | 0.98 / 0.95 | 6.28 | 3.14 | 0.957 | 1.18 |
| Jaxson Hayes | 0.98 / 0.94 | 6.09 | 3.04 | 0.984 | 1.18 |

The big rebounders are absent because the pool lists them at tight rungs. Nikola Jokić is offered at 6+ for 0.96 with `xreb` 10.0: cushion 1.67, and the production model itself says 0.838. Domantas Sabonis is offered at 8+ for 0.91 with `xreb` 11.5: cushion 1.44. Their anchor rung is 2+, which is not in the pool. I did not check whether that rung is unlisted or simply priced above the pool's band.

### 5.2 Today's receipts, linted before any result [M]

28 tickets, $80.88 staked.

| Lint | Tickets (of 28) |
|---|---:|
| `REB_MISS_BUDGET` (expected rebound misses over 0.10) | 28 |
| `REB_NON_ANCHOR` (a YES rebound leg below cushion 3) | 24 |
| `REB_COUNT_CAP` (more than 6 rebound legs) | 24 |
| `REB_TEAM_CAP` (more than 2 on one team) | 20 |
| `REB_GAME_CAP` (more than 3 in one game) | 19 |
| `REB_STACKED_PLAYER` (rebound leg plus another market on one player) | 10 |
| `REB_NO_SIDE` (NO-side rebound leg) | 4 |

Chance that every rebound leg on the ticket hits, three ways:

| Ticket | Legs | Rebound legs | Anchors | At the asks | With the R3 shortfall | At panel class rates |
|---|---:|---:|---:|---:|---:|---:|
| `D27_PROT_A_50X` | 39 | 10 | 0 | 39.6% | 21.3% | 31.6% |
| `D27_PM_PROT_100X` | 58 | 14 | 0 | 32.5% | 13.7% | 15.6% |
| `D27_PROT_C90_250X` | 77 | 27 | 0 | 13.1% | 3.0% | 2.5% |
| `D27_NBA_YES90_1000X` | 129 | 43 | 4 | 10.2% | 2.4% | 1.1% |
| `D27_PROT_B_500X` | 76 | 33 | 0 | 4.5% | 0.7% | 0.4% |
| `D27_PROT_C90_1000X` | 124 | 45 | 0 | 3.6% | 0.3% | 0.1% |

"With the R3 shortfall" takes 5.5c off every non-anchor Protected YES leg under 96c; that overstates the penalty for legs under 90c, which ran at their asks (§3.4). "At panel class rates" is a lower bound (§3.4 shows those rates are too low for priced legs). The honest reading is the first column, and it already says the rebound legs alone lose most of these tickets.

Across the wave: 99 distinct rebound legs (5 anchors, 40 SUPPORT, 47 THIN, 2 without history, 5 NO-side). 71 are on three or more tickets, 26 on ten or more, and 34 each carry more than a quarter of the wave's dollars.

| Leg | Class | Ask | Tickets | Dollars | Share |
|---|---|---:|---:|---:|---:|
| Jaren Jackson Jr. 2+ | SUPPORT (2.12) | 0.90 | 19 | $55.26 | 68% |
| Deni Avdija 4+ | THIN (1.80) | 0.92 | 18 | $52.84 | 65% |
| Day'Ron Sharpe 4+ | SUPPORT (2.06) | 0.94 | 18 | $52.83 | 65% |
| Ausar Thompson 4+ | SUPPORT (2.22) | 0.92 | 18 | $52.75 | 65% |
| Brook Lopez 2+ | SUPPORT (2.37) | 0.90 | 17 | $50.42 | 62% |
| Domantas Sabonis 8+ | THIN (1.44) | 0.91 | 17 | $50.34 | 62% |

By its own ask, the Jackson leg has a 10% chance of taking $55.26 of the $80.88 with it. His `xreb` is 4.2, so he has no anchor rung at all.

The NO-side legs (K-V-1), by ticker token: `ORLWCARTER34` NO 14+, `SACPACHIUWA9` NO 12+, `DENNJOKIC15` NO 16+, `GSWYLENDEBORG1` NO 12+, `MEMZEDEY14` NO 12+, asks 0.90–0.94, on the four `D27_NBA_NO90` tickets. All have an inverse cushion under 2.5.

### 5.3 Rung switch [M]

Sabonis 8+ is at 0.91 and already on 17 tickets. The rule does not say "take 10+ instead" or "take 8+ anyway". It says his 8+ is not a floor (cushion 1.44), his anchor rung is 2+, and if 2+ is not quoted in band the ticket takes a different player's anchor, for example McDaniels 2+ at 0.98. On the panel a cushion under 2 hits 84% or less; his ask says 0.91, and §3.4 says to trust the ask over the panel rate. Either number is far from the 98.3% of an anchor.

### 5.4 Post-mortem [M]

- **Joel Embiid, November 12.** Chosen rung 6+ (ladder 0.901). `xreb` 8.83, cushion 1.47: `THIN`. He played 28 of an expected 31.8 minutes, had 45 on-floor chances and 4 rebounds. Cause `CONVERSION`, short by two. His anchor rung was 2+, which hit. Protection would not have paid.
- **Paul Reed, December 5.** 2+ rated 0.962 by the ladder; `xreb` 7.15, cushion 3.58: an `ANCHOR`. He played 12 of an expected 26.5 minutes and had 1 rebound. Cause `EARLY_EXIT`. This is one of the six anchor misses in 351, and the kind Protection may cover; the file does not show whether he played after halftime.

### 5.5 Dabble [M]

A wing with `xreb` 9.4: More 2.5 is rung 3, cushion 3.13, qualifies (D-1). More 3.5 is rung 4, cushion 2.35, does not. A guard with `xreb` 3.9: Less 11.5 is rung 12, inverse cushion 3.08, qualifies at 99.0%. Less 9.5 is rung 10, 2.56, second choice at 97.2%. His main line Less 4.5 is rung 5, inverse cushion 1.28: Less hits about 64% there, never a slip leg.

### 5.6 A four-ticket ladder in dollars [P]

Four tickets at $2.50 ($10.00). Today's six anchors are spread one player per ticket: 100x and 250x take two each, 500x and 1000x one each. No player carries more than $2.50. If one anchor misses (1.7% each), one ticket is lost. The rebound legs cost each ticket 1.7% to 3.4% of its hit probability and add 1.02x to 1.06x.

---

## 6. Prototype

### 6.1 Stages

| Stage | Input | Output | Ran |
|---|---|---|---|
| S0 feature feed | history table, production predictions, scoreboard | `cla228.nba01.v1` rows per player [C] | CLA-228, jq |
| S1 leg rules | S0 rows + a pool or any list of legs | one `cla323.nba01.legrules.v1` row per rebound leg | jq, on the 11:57 AM pool |
| S2 ticket and wave lint | S0 rows + receipts or draft tickets | per-ticket counts, lint codes, three probability products; wave exposure | jq, on 28 receipts |

### 6.2 Pseudocode

```
def leg_rule(leg, shadow):                      # S1
    ser, game, team, token, rung = parse(leg.ticker)   # no match -> VETO row with TICKER_UNPARSED, never drop
    s = shadow.get(team + token) or shadow.get(team + strip_position_code(token))
    f = s.features if s else None
    yes, prot = leg.side == "yes", "PROT" in ser
    mins = min(f.pmin_20, s.prod_projected_minutes or f.pmin_20) if f else None
    xreb = mins * 65 / 36 * f.reb_conv_20 if f else None
    cushion = xreb / rung if xreb else None
    if cushion is None: klass = "NONE"
    elif yes: klass = "ANCHOR" if cushion >= 3 else "SUPPORT" if cushion >= 2 else "THIN"
    else:     klass = "CEIL_3X" if 1/cushion >= 3 else "CEIL_2P5X" if 1/cushion >= 2.5 else "CEIL_TIGHT"
    vetoes = [NO_PLAYER_CEILING if not yes, YES_NOT_PROT if yes and not prot,
              NOT_PREGAME if leg.phase != "pregame", NO_SHADOW_ROW / HISTORY_LT_8,
              THIN_CUSHION, CUSHION_UNDER_3, EMPTY_BOOK if bid is None or bid < 0.30,
              INJURY_TAG if status not in (not listed, available, probable)]
    flags  = [STALE_HISTORY, WIDE_QUOTE if ask - bid > 0.05,
              MINUTES_BELOW_WINDOW if projection <= pmin_20 - 5,
              PROT_UNDER_96 if yes and prot and ask < 0.96, ASK_ABOVE_CLASS_RATE]
    decision = "VETO" if vetoes else "REVIEW" if flags & {STALE, WIDE, MINUTES} else "INCLUDE"
    return row(klass, class_rate, cushion, anchor_rung = 2 * floor(xreb / 6),
               p_book = mid, eff = ln(1/ask) / ln(1/class_rate), promoted = False, action = "NONE")

def ticket_lint(ticket, shadow):                # S2
    R = [leg_rule(l, shadow) for l in ticket.legs if l.series.startswith("KXNBAREB")]
    lint = [REB_NO_SIDE, REB_NON_ANCHOR, REB_DUP_PLAYER,
            REB_TEAM_CAP if max per team > 2, REB_GAME_CAP if max per game > 3,
            REB_COUNT_CAP if len(R) > 6, REB_MISS_BUDGET if sum(1 - rate) > 0.10,
            REB_STACKED_PLAYER if a rebound player has another market on the ticket]
    return counts, lint, product(asks), product(class rates), product(shortfall-adjusted)

def wave_lint(tickets, shadow):
    per leg: tickets carrying it, dollars, share of wave stake; flag share > 0.25
```

### 6.3 Shadow-output schema: `cla323.nba01.legrules.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `mode` | string | `cla323.nba01.legrules.v1`, `shadow` |
| `pool_generated_pt` | string | Snapshot time of the pool the leg came from |
| `ticker`, `series`, `side`, `protected` | string, bool | Kalshi leg identity |
| `game_key`, `team`, `player`, `player_token`, `athlete_id` | string | Join keys (Kalshi game code and token, ESPN athlete id) |
| `rung` | int | Threshold k |
| `ask`, `bid`, `mid` | number | Quote on the leg's side |
| `prod_model_p` | number | Production probability, recorded for comparison only |
| `tip_utc`, `injury_status` | string | From the pool |
| `features.pmin_20`, `.prod_projected_minutes`, `.minutes_used` | number | Minutes inputs |
| `features.reb_conv_20`, `.xreb`, `.cushion` | number | Conversion, expected rebounds, cushion |
| `features.reb_mean_20`, `.reb_median_20` | number | Window context |
| `features.days_since_last_game`, `.team_games_not_on_disk` | number | Staleness |
| `anchor_rung` | int | Tightest even rung with cushion 3+; 0 if none |
| `klass` | string | `ANCHOR`, `SUPPORT`, `THIN`, `NONE`; NO side: `CEIL_3X`, `CEIL_2P5X`, `CEIL_TIGHT` |
| `class_rate` | number | Panel rate for the cushion band. **Gate only** |
| `vetoes`, `flags` | string[] | Codes from §4.1 |
| `decision` | string | `INCLUDE`, `REVIEW`, `VETO` |
| `p_book` | number | The mid |
| `class_rate_is_gate_only` | true | Reminder that `class_rate` must not be booked |
| `eff` | number | ln(1/ask) ÷ ln(1/class_rate) |
| `promoted`, `action`, `stake_change_usd` | false, `NONE`, 0 | Always, until promotion |

Ticket lint (`d27_ticket_lint.json`): per ticket `tag, target, stake, n_legs, n_reb, anchor, support, thin, none, no_side, under96, dup_player, max_team, max_game, stacked_players, p_all_reb_asks, p_all_reb_class, p_all_reb_haircut, exp_reb_miss, lint[]`; per wave `distinct_legs, by_class, top[], on_3_plus, on_10_plus, over_quarter_stake, total_stake`.

### 6.4 Review of the stage programs

A fork saved both stages as run (`s1_leg_rules.jq`, `s2_ticket_lint.jq`), built fixtures (12 shadow rows, 21 pool legs of which 13 are constructed edge cases, three tickets), desk-checked the logic and wrote fixed variants. It found thirteen defects:

| # | Stage | Defect | Fixed variant |
|---|---|---|---|
| D1 | S1, S2 | A leg whose ticker fails the pattern is dropped with no row | Emits `VETO` with `TICKER_UNPARSED`; S2 counts it |
| D2 | S1 | Projected minutes of 0 give class `NONE` with no veto, so the leg reads `REVIEW` | Veto `NO_CUSHION` |
| D3 | S1, S2 | Two players sharing a token resolve to the last row. The real feed has one: `OKCJWILLIAMS` (Jalen and Jaylin Williams) | Veto `AMBIGUOUS_PLAYER_TOKEN` |
| D4 | S1 | A `NO_HISTORY` row is labelled `HISTORY_LT_8` | Own code |
| D5 | S2 | A leg with a null ask aborts the run | Skipped in the products; lint `REB_ASK_MISSING` |
| D6 | S2 | Two rebound rungs on one player counted as a cross-market stack | A stack needs a non-rebound leg |
| D7 | S2 | Duplicate-player test ignored the game | Grouped by game and token |
| D8 | S2 | Wave share divides by a null total stake | Share null when the total is 0 |
| D9 | S1, S2 | Legs without a `series` field were skipped | Filter on series or ticker |
| D10 | S1, S2 | Side compared case-sensitively | Lower-cased |
| D11 | S2 | **Open.** The lint classes legs by cushion only and does not apply S1 vetoes, so a vetoed anchor (injury tag, empty book) counts as a clean anchor | None yet: join S1 rows by ticker before linting |
| D12 | S1 | **Open, by design.** An empty injury string and `Day-To-Day` both raise `INJURY_TAG` | None |
| D13 | S1 | **Open, cosmetic.** `anchor_rung` is 0 when expected rebounds are under 6 and is filled for NO legs | None |

**Effect on this report's numbers: none.** I ran both fixed stages on the real inputs after the fork finished. Fixed S1 on the 11:57 AM pool matches the final S1 on all 114 rows. Fixed S2 on the 28 receipts matches on every ticket field, every wave count and every lint count, with 0 unparsed tickers, 0 ambiguous tokens and 0 missing asks. The fixed variants are the ones to carry forward.

The Python port (`leg_rules_nba01.py`, 20 tests) follows the fixed stages and has never been executed. Run `python3 -m unittest test_leg_rules_nba01 -v` in the scripts folder before using it.

---

## 7. Promotion criteria

Nothing here is promoted. The standing rule applies: forward t-stat ≥ 3.0, paper test on single contracts first, every tested version counted, one untouched holdout.

**Looks taken in this run (for the multiple-testing ledger): 16.** Cushion bands (4 cuts), window minutes, ladder rating band, position, cushion × minutes, cushion × rating, mean-minus-rung margin, rung depth, six pair types counted as one family, two tail flags, class lookup as a probability, class split on real legs. One rule family survives as a hypothesis. Earlier briefs on this statistic took their own looks (CLA-138, CLA-228) [C].

**Pre-registered forward hypotheses** (fixed now; scored on slates from December 27 on, once Blaine opens them):

| ID | Hypothesis | Statistic | Pass |
|---|---|---|---|
| H1 | Anchor legs out-hit non-anchor legs after price | (hit − mid) for anchors minus (hit − mid) for non-anchors, Protected YES rebound legs at 0.85+, game-clustered | t ≥ 3.0, and anchors hit ≥ 97% |
| H2 | Non-anchor Protected YES legs at 90–95c fall short of the ask | hit − ask, game-clustered | t ≤ −3.0 |
| H3 | Anchors show no shortfall at any price | hit − mid for anchors | not below −2 points at n ≥ 150 |

**Sample needed.** With about 6 to 10 anchors a slate, H1 needs roughly 200 anchor legs and 800 others for t ≈ 3 at a true gap of 5 points: about 20 to 33 slates. Stop early for futility if anchors hit under 95% at n ≥ 100.

**What promotion would change, in order.** (1) K-V-5 / K-V-6 and K-IN-3 become placer filters for rebound legs. (2) K-E-5 and K-E-6 become lint failures in the pre-bet audit. (3) Dabble D-1 / D-2 feed the slip builder. Each step needs Blaine's yes. The wave cap (K-E-6) restates a standing order and needs no statistical test, only his decision on the number.

**Paper test.** Log every anchor leg each slate as a single contract at its snapshot ask; settle from Kalshi; report hit, mean ask, Brier of the mid, and dollars per $1.00 staked. The first shadow file is `shadow_legrules_dec27_1157.jsonl`; it is ungraded.

**Holdout.** December 27 onward is untouched by this run. Keep it sealed for H1–H3; do not tune the cut of 3 on it.

---

## 8. Limits and what was not verified

- **One partial season.** 28 test dates on the panel; Protected real legs come from five dates; 18 real anchor legs.
- **Twin, not tracking.** The statistic is the play-by-play on-floor twin. NBA tracking rebound chances (which count only chances near the player) are not on disk and could behave differently.
- **The cut of 3 was chosen in sample.** The fold table shows it holds in each block, but that is not a forward test.
- **Cushion and price gates overlap.** Protected legs at 96c+ went 46 of 46 regardless of class. The cushion gate's distinct value on Protected legs is unproven.
- **Stale features today.** Every December 27 row is `STALE_HISTORY`. The classes in §5.1 and §5.2 are illustrations of the method on real quotes, not a verdict on today's legs.
- **Minutes rule untested.** Taking the lower of window minutes and the production projection was not in the historical panel (no archived projections were joined). It changed the minutes input on 43 of 114 pool legs.
- **Slightly different chance counts.** The panel uses 65 per 36 for everyone; the real-leg file uses a position rate and rounds. Class assignments differ on a few percent of legs near the cut.
- **The 5.5c shortfall is applied broadly** in the lint's middle column, including legs under 90c where real legs ran at their asks.
- **No placement times** on the December 26 grades, so legs placed after tip cannot be excluded there [C].
- **Booster interaction unmeasured.** Rebound floors against same-game totals and spreads were not tested.
- **Dabble.** No Dabble-result validation; alt-line availability unchecked.
- **Python port never executed.** The jq stages are what ran.
- **The NO-side placed legs** did well in December (94.9% against 0.921). This report does not use that to question the standing order.

---

## 9. Files

All under `research/claude_architect/reports/CLA-323_scripts/`.

| File | Content |
|---|---|
| `README.md` | Every analysis program as run, shared definitions, traps |
| `pg323.jsonl` | 3,398 walk-forward player-games with chosen rungs and box outcomes |
| `p1_rung_depth.json`, `p2_gate_explore.json`, `p5_cushion_lookup.jsonl`, `p5b_cushion_by_parity.json`, `p6_class_walkforward.json` | Rung depth, gate exploration, cushion lookup, class walk-forward |
| `p3_pairs_same_game.jsonl`, `p3b_cross_game.json`, `r3_real_pairs.jsonl` | Independence |
| `p4_miss_causes.json` | Miss causes |
| `r1_real_yes_gates.json`, `r2_real_rung_depth.json`, `r4_real_brier.json`, `r5_real_ask_by_anchor.jsonl` | Real legs |
| `f1_fwd_dec26_classes.json`, `f2_fwd_dec26_ask_by_anchor.jsonl` | December 26 forward day |
| `t2_ticket_structure.json` | Placed tickets, December 1–23 |
| `shadow_legrules_dec27_1157.jsonl` | S1 output on the 11:57 AM pool (114 rows, ungraded) |
| `d27_ticket_lint.json` | S2 output on today's 28 receipts (pre-result) |
| `s1_leg_rules.jq`, `s2_ticket_lint.jq` | Stage programs as run for §5.1 and §5.2 |
| `s1_leg_rules_fixed.jq`, `s2_ticket_lint_fixed.jq` | Stages with defects D1–D10 repaired (§6.4) |
| `shadow_legrules_dec27_1157_fixed.jsonl`, `d27_ticket_lint_fixed.json` | Fixed stages on the real pool and receipts; identical to the final outputs |
| `README_stages.md` | Stage commands, fixture cases, full defect list |
| `tests/` | Shadow, pool and ticket fixtures with expected outputs for the final and fixed stages |
| `leg_rules_nba01.py`, `test_leg_rules_nba01.py` | Python port of the fixed stages and 20 unit tests. **Never executed** |

Inputs reused from earlier briefs: `CLA-228_scripts/` (`hist228.jsonl`, `wf228.jsonl`, `fwd_dec26.jsonl`, `shadow_nba01_2026-12-27.jsonl`) and `CLA-138_scripts/legs138x.jsonl`.
