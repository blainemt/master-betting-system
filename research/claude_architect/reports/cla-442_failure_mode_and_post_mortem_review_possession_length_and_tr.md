# CLA-442 — Failure-mode and post-mortem review: possession length and transition frequency

Claude Architect, Worker 6. Written 2026-12-27, 22:25 to about 23:05 PT. Catalog row NCAAB-05 (possession length and transition frequency), applied to the NBA and NCAAB legs we actually placed.

Research only. Nothing here was placed, routed, quoted or sent. No production file was read for editing or changed. No SQLite database, `-wal`/`-shm` file, parquet file or network source was opened. No result for a game on or after December 27, 2026 was read: the ticket table ends with the December 26 slate, and box-score extracts end December 25.

`python3 -c "print(1)"` was refused at the start of the session, so every number below comes from inline single-line `jq` programs run over other reports' JSONL extracts. Each program body is in `CLA-442_scripts/README.md`. The Python in §12 is a port that **has never been executed**.

---

## 0. Verdict

**Possession length and transition frequency do not explain why our tickets lost, and no fix built from them would have raised ticket hit rates.** Detail:

1. **One real failure cell, which an existing rule already covers.** Protected (`*PROT`) YES floors on transition-dependent scorers hit **78.5% against an 88.0c ask** (181 unique placed legs, 33 games, z −2.79 clustered by game). Against other Protected floors the gap is −7.7 points (SE 3.3, z −2.35). But:
   - All of it is **under 96c**. At 96c and up, transition-dependent Protected floors went **21 for 21**.
   - The standing rule ("`*PROT` YES needs 96c+") already removes 160 of the cell's 181 priced unique legs. Another 27 unique legs (69 ticket-legs) have no recorded ask.
   - The cell rests on two slates. Without December 21 and December 26 the contrast is −4.7 points (z −0.8).
2. **The mechanism is not transition.** At the as-of cut used here (top third of transition points share), transition-dependent players who missed lost **transition and half-court points at the same rate**: 1.5 transition points against 3.5 expected, and 6.1 half-court points against 10.4. Their teams' realised transition share was the same as on hits. 58% of those misses played under 75% of their last-20 minutes (15% for other Protected misses). This is a volume failure (minutes and shots) wearing a transition label.
3. **The passed-winner side kills every possession veto.** Tracked YES floors on the same transition-dependent players, which we mostly did not place, hit **92.0% against an 89.9c mid** (464 legs, 97 games). That is above price. Every other cell that looked bad on placed legs also clears its price in the tracked universe:
   - NBA YES floors in long-possession games: 91.3% against 89.6c (805 legs).
   - NCAAB alt-spread NO legs in long-possession games: 90.8% against 91.3c (1,267 unplaced legs).
4. **Ticket rescue is nil.** A Protected transition-dependent veto removes 36 excess missed ticket-legs but rescues **0 of 94** flagged tickets, because each one also lost other legs. The existing 96c Protected rule rescues 16 tickets on its own when applied to NBA legs only, or 26 when applied to every sport and only to priced legs.
5. **Breakouts are half-court and minutes events.** 35 placed points/PRA NO ceilings missed. Only 5 were transition-driven; 16 were half-court spikes and 14 were minutes spikes. Transition added +2.3 of the +11.1 excess points.
6. **Dabble: null.** Every possession cell sits within 1.2 SE of Dabble's implied probability (240 graded NBA legs).
7. **Walk-forward:** a shrunken transition-dependent offset on the ask improves Brier from 0.12156 to 0.12131 over a series-only shift (1,163 test legs, 12 slates, paired z −1.15). That is far from the forward t ≥ 3.0 promotion bar.

**What to change (§10):**
- **F1:** keep enforcing `*PROT` YES at 96c and up. That is where the possession-related loss sits, and nothing more is needed.
- **F2:** add a possession miss-mechanism tag to the post-mortem ledger, so "the game was slow" or "no transition" stops being written without evidence.
- **F3:** log two shadow leads at $0 with forward criteria. S1 is the Protected <96c transition-dependent cell, as a tie-break only. S2 is NCAAB long-possession alt-spread NO, research only, because NCAAB is excluded from live tickets.
- **F4:** the leg-reuse finding repeats here. Five players carry 45 of the 97 missed transition-dependent Protected ticket-legs.

Nothing goes live: promotion needs Blaine's sign-off and a forward t ≥ 3.0.

---

## 1. Scope, rules and inputs

**Sports.** Possession length and transition are basketball concepts, so this review covers **NBA** (props and game legs) and **NCAAB** (game legs; NCAAB player props are not on our Kalshi tickets). NFL, NHL, NCAAF and MLB placed legs are in the ticket table and count in ticket outcomes, but they get no possession features. No soccer, tennis or UFC is included.

**Standing rules respected in every proposal:**
- Protected Picks stay on, and `*PROT` stays mandatory on every YES player prop.
- No player NO ceiling traps are proposed.
- Dabble slips stay at 16 legs.
- If a safer rung is capped, switch players rather than dropping to a tighter rung.
- NCAAB legs stay off live tickets; S2 is research only.
- Stakes are in dollars.

| Input (read-only) | Rows | Used for |
|---|---:|---|
| `CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 ticket-legs, 277 tickets, Dec 3–26 | Every placed leg: ask `a`, outcome `y`, class `cls`, ticket, stake |
| `CLA-254_scripts/stage_b_asof.jsonl` (NBA rows → `sb_nba.jsonl`) | 764 NBA team-game rows | As-of team, matchup and player possession-type rates (strictly earlier games); realised possession counts |
| `CLA-424_scripts/legs424c.jsonl` | 6,361 placed NBA prop ticket-legs | Same-game box score (minutes, FGA), last-20 minutes and points, SD cushion `cz` |
| `CLA-069_scripts/game_feats_2027.jsonl` | NCAAB games | As-of offensive and defensive possession length (`apl_o`, `apl_d`) and transition share (`tr_o`, `tr_d`); realised possession seconds; DraftKings close; overtime |
| `CLA-441_scripts/gmap.jsonl` | 962 Kalshi game codes → ESPN ids | NCAAB game join (sibling brief, read-only) |
| `CLA-254_scripts/legs254.jsonl`, `prot254.jsonl`, `dabble254.jsonl` | 13,215 / 376 / 476 | Tracked (mostly unplaced) NBA legs, Protected legs and Dabble legs with centred possession features |
| `CLA-278_scripts/ncaab_line_legs.jsonl` | 10,565 tracked NCAAB line legs | Passed-winner universe for NCAAB spread legs |

**Coverage:**
- **NBA:** 6,903 placed ticket-legs. 6,698 have as-of game features (205 legs from one December 25 game code did not join). 5,846 props have player features, and 3,848 legs have realised possession data (games up to December 25).
- **NCAAB:** 1,159 of 1,162 placed ticket-legs joined.
- **Tickets:** 277 tickets, $661.14 staked, 4 won outright, 16 lost by exactly one leg.
- **Leak check:** in all 568 featured NBA history rows, every team and player feature date is strictly before the slate (0 failures).

---

## 2. Feature definitions and frozen cuts

All cuts were fixed on games **before December 3** (the first placed slate) and then applied unchanged. That makes the placed-leg tables out-of-sample with respect to the cut points, though not with respect to the choice of features. Earlier briefs chose those (§9).

### 2.1 NBA

From the CLA-254 possession classifier: possessions rebuilt from ESPN play-by-play, typed by start (steal, defensive rebound, after a make, other) and by the time to first action (within 8 s, 8 to 16 s, after 16 s).

| Name | Definition (as-of, strictly earlier games) | Cuts (pre-Dec 3, 167 games / 1,726 player rows) |
|---|---|---|
| `TRG` game transition expectation | mean over both teams of `m.tr`, the matchup-expected share of possessions that start on a steal or defensive rebound with first action within 8 s (team offence blended with opponent defence) | LO < 0.14941 ≤ MID < 0.16153 ≤ HI |
| `HLG` game possession-length proxy | mean over both teams of `m.hl`, the expected share of possessions whose first action comes after 16 s (late clock) | SHORT < 0.29166 ≤ MID < 0.31286 ≤ LONG |
| `TRP` player transition dependence | `a.trp`: share of the player's points scored on transition possessions over his prior games (players with 8+ ppg define the cuts) | HALFCT < 0.15169 ≤ MID < 0.18861 ≤ **TRDEP**; top decile ≥ 0.23852 |
| realised shocks (hindsight only) | team realised transition share `act.nt/act.n` minus `m.tr`; game late-clock share minus `HLG` | descriptive only. The realised counter runs about +0.035 above the as-of rate on every row (a definition offset), so only differences between hits and misses are read |

`TRG` and `HLG` correlate −0.32 across games. A slow, late-clock game tends to be a low-transition game, but the two are not the same variable.

### 2.2 NCAAB

From the CLA-069 game table (as-of, at least 5 prior games for each team):

| Name | Definition | Cuts (pre-Dec 3, 558 lined games) |
|---|---|---|
| `APL_E` expected seconds per possession | mean of (home `apl_o` + away `apl_d`)/2 and (away `apl_o` + home `apl_d`)/2 | SHORT < 15.7552 ≤ MID < 16.1131 ≤ LONG |
| `TR_E` expected transition share | same blend of `tr_o` and `tr_d` | LO < 0.24181 ≤ MID < 0.25276 ≤ HI |

`APL_E` correlates **−0.76 with the closing total** and `TR_E` +0.47. Expected possession length is mostly a restatement of the total, which the market has already priced. This is the same fact CLA-163 found in the NBA (−0.76).

---

## 3. Placed NBA legs by possession cell

Unique placed legs (one row per market ticker and side, ask averaged over copies). Hit minus ask in percentage points, with z clustered by game. "g" = games.

| Class | All | TRG LO / MID / HI | HLG SHORT / MID / LONG | Player TRP HALFCT / MID / TRDEP |
|---|---|---|---|---|
| `PROT_FLOOR_YES` | 668: 84.9 vs 88.9 (−4.0, z −2.12, 35 g) | 128: +1.3 / 347: −5.9 (z −1.85) / 193: −4.2 | 88: −3.8 / 186: −2.6 / 394: −4.7 (z −1.69) | 247: −1.9 / 199: −2.0 / **181: 78.5 vs 88.0, −9.6 (z −2.79, 33 g)** |
| `STD_PROP_YES` | 598: 85.3 vs 87.7 (−2.4, z −1.44) | 228: −3.1 / 171: −0.6 / 199: −3.0 | 64: −9.8 / 264: +1.4 / 270: −4.3 (z −1.83) | 255: −2.2 / 185: −1.9 / 144: −1.9 |
| `PROP_CEILING_NO` | 1,542: 89.6 vs 89.1 (+0.4) | 486: −0.3 / 587: +1.6 / 469: −0.4 | 220: **+5.1 (z 1.95)** / 570: −1.7 / 752: +0.6 | 571: −0.7 / 427: +1.4 / 478: +2.0 (z 1.56) |
| `TAIL_TOTAL_NO` | 85: 92.9 vs 86.4 (+6.5, z 1.86) | 28: +5.3 / 31: +9.7 / 26: +4.1 | 8: +2.6 / 30: +8.4 / 47: +6.0 | — |
| `TOTAL_FLOOR_YES` | 59: 84.7 vs 86.5 (−1.8) | 10: 50.0 vs 84.2 / 24: +9.5 / 25: +0.3 | 3 / 29: +6.4 / 27: −9.0 | — |
| `ALT_SPREAD_NO` | 92: 82.6 vs 86.0 (−3.4) | 22: −9.5 / 40: −3.7 / 30: +1.5 | 7 / 37: +4.2 / 48: −9.9 (z −1.19) | — |
| `SPREAD_YES`, `MONEYLINE_YES` | 12 and 8 legs | too small to read | | |

Source: `CLA-442_scripts/p1_nba_cells_unique.json`.

How to read this:
- Placed YES legs run below their ask in **almost every cell**: −2 to −5 points regardless of possession features. That is the known placed-leg gap (CLA-295, CLA-396). Possession features do not sort it.
- Only one cell reaches |z| ≥ 2.5: the Protected transition-dependent cell. Its mirror image, NO ceilings on the same players, leans the other way (+2.0). That is what you would expect if those players simply under-produced in December on our slates.
- Breakout risk (NO ceilings) is, if anything, lower in short-possession games (+5.1, z 1.95, 11 games). That is the opposite of the "fast games produce breakouts" intuition, and too few games to use.
- Tail-total boosters (NBA `TAIL_TOTAL_NO`) beat their ask in every possession cell. No possession filter would have helped them.

---

## 4. The one failure cell: Protected floors on transition-dependent scorers

### 4.1 Where it sits

`CLA-442_scripts/p2_prot_trdep.json` (unique legs; contrasts use a joint game-clustered SE):

| Cut | TRDEP | Other Protected | Contrast |
|---|---|---|---|
| All | 181: 78.5% vs 88.0c | 446 | **−7.7 pp (SE 3.3, z −2.35)** |
| Ask < 96c | 160: 75.6% vs 86.9c (−11.2, z −2.87) | 388: 85.3% vs 87.9c (−2.6) | −8.6 (SE 3.8, z −2.29) |
| Ask ≥ 96c | **21 of 21** (ask 97.2c) | 58 of 58 (ask 97.6c) | none |
| Excluding Dec 21 and Dec 26 | 61 | 155 | −4.7 (SE 5.8, z −0.81) |
| Top decile TRP ≥ 0.2385 | 64: 67.2% vs 87.5c (−20.3, z −2.54) | | |

By slate, TRDEP against the rest:

| Slate | TRDEP | Other Protected |
|---|---|---|
| Dec 21 | 85 legs, 77.6% vs 85.3c | 84.1% vs 87.5c |
| Dec 22 | 5 legs | |
| Dec 23 | 48 legs, 79.2% vs 90.1c | 86.9% vs 91.1c |
| Dec 25 | 8 legs, 100% | |
| Dec 26 | 35 legs, 74.3% vs 92.3c (z −2.11) | 91.7% vs 90.1c |

Protected legs exist only on these five slates.

By market:

| Market | TRDEP | Other Protected |
|---|---|---|
| PTS | **41 legs, 63.4% vs 85.7c (−22.3, z −2.55)** | 82.3% vs 87.3c |
| AST | 33 legs, 75.8% vs 89.3c | 88.9% vs 89.4c |
| PRA | 8 legs, 62.5% | |
| REB | 62 legs, 87.1% vs 89.9c | |
| 3PT | 37 legs, 86.5% vs 86.2c | |

The gap is in points, assists and PRA: production-volume markets, not rebounds or threes.

Calibration by ask band (`p12_calibration.json`). Protected TRDEP legs run 8.9 to 18.0 points under the ask in every band below 96c:

| Band | TRDEP | Rest |
|---|---|---|
| < 84c | 44 legs, 61.4% vs 79.4c (Brier 0.282) | 78 legs, 76.9% vs 80.3c (Brier 0.176) |
| 84–87c | 34 legs, 76.5% vs 85.3c | 95 legs, 84.2% vs 85.7c |
| 88–91c | 47 legs, 80.9% vs 90.2c | 106 legs, 90.6% vs 89.9c |
| 92–95c | 35 legs, 85.7% vs 93.3c | 109 legs, 87.2% vs 93.4c |
| 96–99c | 21 legs, 100% vs 97.2c (Brier 0.0009) | 58 legs, 100% vs 97.6c |

Plain (non-Protected) YES props show no TRDEP gap in any band: −2.5 to +2.3 points against −0.2 to −1.9 for the rest.

### 4.2 Confound checks

| Check | Result (`p4_trdep_volume.json`) |
|---|---|
| Cushion (CLA-423/424 found thin-cushion points floors fail) | Points legs with cushion `cz` < 1: TRDEP 23 legs 56.5% vs 83.8c; rest 52 legs 80.8% vs 85.6c. With `cz` ≥ 1: TRDEP 17 legs 70.6% vs 88.9c; rest 41 legs 87.8% vs 89.4c. The TRDEP gap survives the cushion split, but every cell is under 25 legs |
| Role / minutes | TRDEP players have the same last-20 minutes as the rest (28.7 vs 28.4) and lower ppg (14.3 vs 16.5). The gap is in TRDEP players with last-20 minutes ≥ 28 (123 legs, 74.8% vs 88.9c, z −2.82); TRDEP with fewer minutes are at price (55 legs, 85.5% vs 86.1c) |
| Stars | 8 star TRDEP legs (2 players) hit 37.5%; too few to read |
| Matchup | TRDEP in low-TRG games: 22 legs 90.9% vs 92.0c. In mid-TRG games: 87 legs 72.4% vs 86.0c. In high-TRG games: 72 legs 81.9% vs 89.2c. Not monotone, so "transition squeeze" is not the story |

### 4.3 Hindsight: what actually happened in the misses

`p3_hindsight.json` covers 767 unique placed YES prop legs (Protected and plain) with a box and possession data. Hits and misses had the same realised team transition surprise (+0.036 vs +0.033) and almost the same late-clock surprise (−0.006 vs −0.017). Sorting all YES legs by the realised team transition surprise gives 88.8%, 81.8% and 86.7% (against asks of 88.9c, 87.8c and 87.2c), which is not monotone. **Even with hindsight, the game's transition volume does not separate hits from misses.**

For the 31 TRDEP misses (Protected and plain), against the 173 TRDEP hits:

| | Transition points: actual vs expected | Half-court points: actual vs expected | Team transition surprise |
|---|---|---|---|
| Misses (31) | 1.48 vs 3.48 | 6.10 vs 10.39 | +0.032 |
| Hits (173) | 3.70 vs 3.28 | 11.45 vs 10.88 | +0.043 |

Both kinds of scoring fell by about 45% together. Among the 19 TRDEP Protected misses with a box, the player logged 77% of his last-20 minutes and 55% of his FGA; 58% of them played under 75% of their last-20 minutes. Among the 26 non-TRDEP Protected misses: 98% of minutes, 98% of FGA, 15% minutes losses.

**My reading:** at this cut, "transition-dependent" marks young wings and guards whose minutes are less stable: Murray, Dosunmu, Grimes, Sanders, McDaniels and Jenkins on our December slates. The failure is a minutes and shot-volume collapse, which the transition share predicts only as a role proxy.

### 4.4 Leg reuse inside the cell

`p13` (inline): the 97 missed TRDEP Protected ticket-legs came from 39 unique missed legs.

| Player | Missed ticket-legs (copies) |
|---|---:|
| Dejounte Murray | 12 |
| Ayo Dosunmu | 9 |
| Quentin Grimes | 9 |
| Kobe Sanders | 8 |
| Jaden McDaniels | 7 |

Those five players account for 45 of the 97. The same leg reuse CLA-410/423/424 flagged multiplies one player's bad night across many tickets.

---

## 5. Miss-mechanism tags on placed points and PRA legs

`p10_miss_mechanism.json` covers unique placed PTS and PRA legs with a box, a player transition share and last-20 minutes: 170 YES and 287 NO.

Tag rules (exact; `te = trp × ppg`, `he = (1 − trp) × ppg`):
- **YES miss:**
  - `VOLUME_MIN` if minutes < 0.75 × min20;
  - else `TR_SHORTFALL` if transition points < 0.5 × te and half-court points ≥ 0.9 × he;
  - else `HALFCOURT_SHORTFALL` if transition points ≥ 0.5 × te and half-court points < 0.9 × he;
  - else `BOTH_SHORTFALL`.
- **NO miss (breakout):**
  - `MIN_SPIKE` if minutes > 1.15 × min20;
  - else `TR_SPIKE` if (transition points − te) ≥ 0.5 × (points − ppg);
  - else `HALFCOURT_SPIKE`.

| | Tag | Legs | of which TRDEP |
|---|---|---:|---:|
| YES misses (36) | `TR_SHORTFALL` | **0** | 0 |
| | `VOLUME_MIN` | 10 | 6 |
| | `HALFCOURT_SHORTFALL` | 8 | 1 |
| | `BOTH_SHORTFALL` | 18 | 3 |
| NO misses / breakouts (35) | `TR_SPIKE` | **5** | 2 |
| | `MIN_SPIKE` | 14 | 3 |
| | `HALFCOURT_SPIKE` | 16 | 3 |

On average a YES miss was 1.3 transition points and 7.3 half-court points short. A breakout ran +2.3 transition and +8.8 half-court points over the player's average.

**No placed YES points miss was a pure transition failure, and 1 breakout in 7 was transition-driven.** A transition model cannot recover missed legs that transition did not cause.

---

## 6. NCAAB game legs

NCAAB is excluded from live tickets. This section is research only. `p5_ncaab_cells.json`, unique legs, game-clustered.

| Class | All | APL SHORT / MID / LONG | TR LO / MID / HI |
|---|---|---|---|
| `ALT_SPREAD_NO` | 209: 85.2 vs 87.0 | 48: 93.8 (+7.8) / 55: +1.9 / **106: 79.2 vs 87.3 (−8.1, z −2.01, 69 g)** | 98: −5.6 / 61: −5.0 / 50: **96.0 (+9.6, z 2.57)** |
| `TOTAL_FLOOR_YES` | 179: 78.2 vs 83.0 (−4.8) | 47: −4.3 / 56: −2.9 / 76: −6.6 | 78: +3.3 / 46: −9.4 / 55: −12.5 (z −1.43) |
| `TAIL_TOTAL_NO` | 92: 83.7 vs 87.9 (−4.2) | 22: −3.0 / 22: 68.2 (−17.6) / 48: +1.4 | 47: −3.0 / 22: −17.4 / 23: +6.0 |
| `SPREAD_YES`, `MONEYLINE_YES/NO` | 29 / 27 / 12 | too small | |

Hindsight, misses against hits:
- `ALT_SPREAD_NO` misses played +0.73 s slower than expected (hits +0.40) and went to overtime 10% of the time (hits 3%).
- `TOTAL_FLOOR_YES` misses played +0.80 s slower (hits +0.35). Realised slowness hurts overs, which is the obvious direction and is already in the total.

The long-possession alt-spread NO cell (`p6_ncaab_altspread.json`):
- It holds in both halves of the month: −8.8 points (77 legs, z −1.92) before Dec 16 and −6.3 (29 legs, z −0.75) after.
- 8 of its 106 legs were overtime games (MID 1 of 55, SHORT 0 of 48).
- It is mostly the dog-side NO legs (88 legs, −5.1); favourite-side NO legs are at price (121 legs, +0.6). Favourite-side legs in short-possession games went 26 for 26.
- **On the 1,267 unplaced tracked NCAAB alt-spread NO legs** (ask 80–99c, width under 5c), long-possession games hit **90.8% against a 91.3c mid** (−0.5, z −0.47, 287 games). MID is +0.5 and SHORT −0.3. After Dec 16, LONG is −0.8. The universe shows nothing.

So the placed cell reflects which legs we chose plus chance, not a possession-length effect. It is logged as shadow S2 only.

---

## 7. Two-sided counterfactuals

### 7.1 Ticket level

`p7_ticket_cf.json`, all 277 tickets. "Rescued" means every missed leg on the ticket was flagged, so dropping the flagged legs would have produced a winning, smaller ticket. "Winners touched" counts winning tickets that would lose multiplier. Excess misses are missed ticket-legs minus the misses the asks implied.

| Rule | Tickets flagged | Ticket-legs (unique) | Hit vs ask | Excess misses | Rescued | Rescued to ≤ 1 miss | One-miss tickets touched (miss not flagged) | Winners touched | Stake on flagged tickets |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| R1 `*PROT` YES, TRDEP | 94 | 553 (208) | 82.9 vs 90.4 | 36.3 | **0** | 1 | 3 | 0 | $214.04 |
| R1b R1 and ask < 96c | 91 | 466 (189) | 79.1 vs 88.8 | 38.5 | 0 | 1 | 3 | 0 | $211.11 |
| R1c R1 on PTS/AST/PRA only | 80 | 247 (107) | 71.6 vs 89.9 | 36.0 | 0 | 1 | 3 | 0 | $187.61 |
| R1d R1, top-decile TRP | 69 | 194 (72) | 73.8 vs 89.3 | 26.1 | 0 | 0 | 1 | 0 | $157.06 |
| R3 plain YES prop in LONG game | 84 | 464 (334) | 84.6 vs 88.0 | 12.8 | 2 | 0 | 2 | 0 | $184.63 |
| R2 NCAAB alt-spread NO in LONG game | 44 | 191 (106) | 84.8 vs 87.9 | 5.8 | 1 | 1 | 1 | 0 | $56.90 |
| R4 NCAAB total YES in high-TR game | 44 | 115 (55) | 71.9 vs 82.9 | 12.6 | 0 | 0 | 0 | 0 | $47.00 |
| **C1 control: `*PROT` YES under 96c (standing rule)** | 103 | 2,010 (736) | 83.4 vs 89.1 | 96.1 | **16** | 20 | 0 | 0 | $244.98 |

Notes:
- **Null asks.** The flags in this table test `a < 0.96` in jq, where null sorts below any number. So R1b and C1 also flag Protected legs that have no recorded ask: 69 TRDEP ticket-legs, and 430 Protected ticket-legs across all sports. Hit and ask columns use priced legs only. Recounted with priced legs only (inline pass, README "Null-ask recount"):
  - R1b flags 73 tickets and 397 ticket-legs, removes 83 misses, and rescues **0**.
  - C1 applied to every sport's Protected legs (NFL included) flags 85 tickets and rescues **26**, with 26 more brought to one miss.
  - The C1 row in the table is the NBA-only version.
- None of the 4 winning tickets carried a flagged leg under any rule, so "winners touched" is 0 throughout. With 4 winners that column has almost no power.
- C1's 16 rescues include 2 tickets that were entirely Protected legs under 96c (`S2026KW6LHJJRDVW3JWX`, `S2026N43FPNF4GTGUJT6Q`, both Dec 21). Dropping the flagged legs empties them, so the honest count is 14 rescues plus 2 tickets not placed.
- C1 already contains R1b: every R1b leg is a Protected leg under 96c (or unpriced) by construction. Once C1 is enforced, R1 has nothing left to act on, because TRDEP Protected legs at 96c and up went 21 for 21.
- R3's two rescues: `S2026RBMQOTVXM2TCSVP3` (Dec 10, $1.05, 15 legs, one miss) and `S2026STIBYMRJ7225IUVP` (Dec 26, $5.00, 27 legs, one miss). R3 fails the passed-winner test in §7.2, so those rescues are luck, not a rule.
- I do not quote dollar gains from removing legs. Real combo fills price well below the ask product (CLA-290: large tickets fill at roughly $0.40 per $1 of ask-product value), so an ask-product payout figure would overstate any rescue several times over.

### 7.2 Passed winners: what the rules would have thrown away in the tracked universe

| Rule | Universe | Flagged cell | Rest |
|---|---|---|---|
| R1 (TRDEP YES floors) | `legs254` tracked plain NBA YES legs, mid 85–99c, width < 5c, Dec 3–25 (`x.trp ≥ 0.0144`, the centred equivalent of the 0.1886 cut) | **464 legs: 92.0% vs 89.9c mid (+2.1, z 1.53, 97 g)**. Scoring markets: 215 legs, 92.1% vs 90.6c. After Dec 16: 262 legs, 92.4% vs 90.0c | 1,183 legs: 90.7% vs 89.7c |
| R1 Protected version | `prot254` tracked Protected legs | **No independent universe**: 346 of the 349 matched Protected rows were placed | — |
| R3 (YES in LONG game) | `legs254`, game HLG from `sb_nba` | **805 legs: 91.3% vs 89.6c (+1.7, z 1.49)**; after Dec 16: 489 legs, 91.4% vs 89.9c | MID 637 legs: 91.2% vs 89.7c; SHORT 205 legs: 89.8% vs 90.2c |
| R2 (NCAAB LONG alt NO) | `ncaab_line_legs`, unplaced, ask 80–99c, width < 5c | **1,267 legs: 90.8% vs 91.3c mid (−0.5)** | MID 706 legs: 91.5% vs 91.0c; SHORT 646 legs: 90.7% vs 91.1c |

Every possession veto would have removed legs that, outside our own selections, hit at or above their price. The only Protected evidence is our own placed legs, so the S1 lead cannot be checked against an unplaced universe until one is tracked (§10, F3).

---

## 8. Walk-forward, calibration and Brier

`p11_walkforward.json` covers unique placed NBA YES props (Protected and plain) with player features. It uses an expanding window: for each slate from Dec 8 to Dec 26, offsets are learned on all earlier slates. Each offset is the series × TRDEP cell's mean (y − ask), shrunk by n/(n + 30), then added to the ask and clipped to [0.005, 0.995].

| Predictor | Test legs | Brier |
|---|---:|---:|
| Ask | 1,163 (12 slates) | 0.12196 |
| Ask + series shift (Protected / plain) | 1,163 | 0.12156 |
| Ask + series × TRDEP shift | 1,163 | **0.12131** |

Against the series shift, the TRDEP shift's paired Brier difference is −0.00025 (z −1.15), and it wins on 7 of 12 slates.

On the 181 TRDEP Protected test legs, the adjusted forecast averages 84.8% against 78.5% realised and an 88.0c ask, with Brier 0.1652 against 0.1704. So the shift moves the forecast in the right direction but recovers only a third of the gap.

The test hit rate overall was 85.3% against an 88.4c ask. That is the placed-leg gap again, and it is mostly captured by the series shift.

Calibration tables by ask band are in §4.1. The only calibrated band for Protected legs is 96c and up (79 legs, 100% hit, Brier 0.0007 to 0.0009).

---

## 9. Dabble 16-leg accuracy

`dabble254.jsonl`: 240 graded NBA Dabble legs (Oct 30 to Dec 25) with centred possession features, against Dabble's implied probability `pf`.

| Cell | Legs | Hit vs implied |
|---|---:|---|
| All | 240 | 60.4% vs 61.4% (−1.0) |
| Less, TRDEP | 55 | 63.6% vs 62.2% |
| Less, not TRDEP | 128 | 57.8% vs 62.9% (−5.1, z −1.21) |
| More, TRDEP | 24 | 66.7% vs 58.3% |
| More, not TRDEP | 33 | 60.6% vs 56.9% |
| By team transition environment or late-clock flag | | every cell within 1.2 SE |

No Dabble rule. Slips stay at 16 legs, ranked by leg probability as CLA-392 recommends.

---

## 10. Multiple-testing ledger

| Item | Count |
|---|---|
| Looks this brief | about 220 (P1 about 60 cells; P2 about 35; P3 9; P4 8; NCAAB P5 36 and P6 12; Dabble and tracked checks about 40; calibration 20 descriptive) |
| Earlier looks on this family | CLA-163: 114 tests; CLA-253 and 254: about 80; CLA-347, 348 and 349: about 320 |
| Bonferroni 5% two-sided bar for 220 looks | \|z\| ≥ 3.7 |
| Best cell | −2.79 (single-cell); −2.35 (contrast) |

No cell clears the bar. S1 is the second sighting of the CLA-349 lead on largely the same Protected legs (CLA-349 used `prot254`, which is 346 of 349 placed legs), so it is **not independent confirmation**.

---

## 11. Fixes, ranked by their effect on winning each leg

**F1. Keep `*PROT` YES at 96c and up (no change; reaffirmed).**
- The possession-related loss sits entirely under 96c.
- It is the only rule here that rescues tickets. On NBA legs it gives 14 real rescues plus 2 tickets that would not be placed. Across all sports, on priced legs only, it rescues 26.
- If a ladder offers only sub-96c Protected rungs for a player, switch players rather than taking a tighter or cheaper rung. That is the standing rule; do not move down the ladder.

**F2. Add a possession miss-mechanism tag to the post-mortem (audit only; no effect on bets).**
- Every settled NBA points or PRA leg gets the §5 tag (`VOLUME_MIN`, `TR_SHORTFALL`, `HALFCOURT_SHORTFALL`, `BOTH_SHORTFALL`, `MIN_SPIKE`, `TR_SPIKE`, `HALFCOURT_SPIKE`) plus the realised team transition surprise.
- This stops post-mortems blaming "pace" or "transition" for misses that were minutes collapses. In this sample that would have been 0 of 36 YES misses and 5 of 35 breakouts.
- Schema in §12.1.

**F3. Shadow leads, logged at $0 and not used for selection:**
- **S1 `PROT_TRDEP_LT96`:** a `*PROT` YES leg with ask < 0.96 on a player with as-of `trp ≥ 0.18861` (8+ ppg, at least 5 prior games).
  - Action in shadow: `rank_last`. Use it only as a tie-break if an exception ever puts a sub-96c Protected leg on a ticket.
  - Forward criteria are in §13. It also needs a tracked (unplaced) Protected panel: log every offered `*PROT` rung on each slate, not only the ones we place.
- **S2 `NCAAB_ALTNO_LONG`:** an NCAAB alt-spread NO leg with `APL_E ≥ 16.1131`. Research only while NCAAB stays off live tickets. The current unplaced evidence (−0.5 points on 1,267 legs) says it will probably die.

**F4. Leg reuse (repeat of CLA-410/423/424).** Five players carry 45 of the 97 missed TRDEP Protected ticket-legs. Use the existing wave-overlap and entity caps (CLA-356-391 sub-index). This brief adds no new cap.

**Rejected; do not build:**
- any TRDEP veto on plain YES floors (passed winners at +2.1);
- any long-possession or late-clock veto on NBA YES floors (+1.7 on tracked legs);
- transition-squeeze matchup flags;
- possession-based tail-total filters (boosters beat their ask in every possession cell);
- Dabble possession rules.

---

## 12. Implementable output

### 12.1 Shadow and post-mortem schema `cla442.poss_pm.v1`

One JSON line per placed leg. Pre-bet fields are written before placement; post-mortem fields are written after settlement.

```json
{
  "schema": "cla442.poss_pm.v1",
  "written_utc": "2026-12-28T20:00:00Z",
  "slate": "2026-12-28",
  "sport": "nba",
  "ticket": "S2026...",
  "tk": "KXNBAPTSPROT-26DEC28AAABBB-BBBJDOE5-15",
  "sd": "yes",
  "cls": "PROT_FLOOR_YES",
  "prot": true,
  "ask": 0.91,
  "asof": {"g": 24, "ldt": "2026-12-26", "trp": 0.231, "lcp": 0.27, "ppg": 14.8,
           "trg": 0.158, "hlg": 0.309, "team_tr": 0.161, "apl_e": null, "tr_e": null},
  "flags": ["S1_PROT_TRDEP_LT96"],
  "action": "none",
  "post": {"y": 0, "min": 21, "min20": 29.5, "pts": 6, "ptp": 0, "te": 3.42, "he": 11.38,
           "team_tr_shock": 0.012, "mode": "VOLUME_MIN"}
}
```

Rules:
- `action` is always `"none"` in shadow; `rank_last` is the only action allowed after promotion.
- `asof` values must come from games strictly before `slate`, and `asof.ldt < slate` is asserted.
- `post` stays null until settlement.
- Any field computed from a game on or after December 27, 2026 is written but not read for research until the holdout policy changes.

### 12.2 Pseudocode

```
for each candidate or placed leg L on slate S:
    A = asof_state(team(L), S)              # CLA-254 stage B row with A.slate == S, history strictly < S
    P = A.players[player(L)].a              # null if fewer than 4 prior games
    flags = []
    if L.sport == nba and L.prot and L.side == yes and L.ask < 0.96
       and P != null and P.ppg >= 8 and P.g >= 5 and P.trp >= 0.18861:
        flags += S1_PROT_TRDEP_LT96
    if L.sport == ncaab and L.cls == ALT_SPREAD_NO and apl_e(L.game) >= 16.1131:
        flags += S2_NCAAB_ALTNO_LONG
    write shadow row (action none)

after settlement of leg L (NBA, PTS or PRA, box available):
    te = P.trp * P.ppg ; he = (1 - P.trp) * P.ppg
    tag YES miss:  VOLUME_MIN | TR_SHORTFALL | HALFCOURT_SHORTFALL | BOTH_SHORTFALL   (rules in section 5)
    tag NO miss:   MIN_SPIKE | TR_SPIKE | HALFCOURT_SPIKE
    tag hits:      hit
```

### 12.3 Prototype Python (port of the jq logic; NOT executed)

Saved as `CLA-442_scripts/cla442_poss_pm.py`. Run `python3 cla442_poss_pm.py --selftest` first. The self-test sends one hand-built fixture through each tag branch and the S1 boundary; I checked each assertion by hand against the §5 rules. Until it runs, and until it has been checked against the jq outputs in `p10_miss_mechanism.json`, the jq is the reference.

```python
"""cla442.poss_pm.v1: possession shadow flags and miss-mechanism tags (research only, never executed here)."""
import json, sys

TRDEP_CUT = 0.18861      # top third of player transition-points share, players 8+ ppg, games before 2026-12-03
APL_LONG = 16.1131       # NCAAB expected seconds per possession, top third, games before 2026-12-03
PROT_FLOOR = 0.96

def s1_flag(leg, p):
    """leg: dict(sport, prot, sd, ask); p: as-of player dict(trp, ppg, g) or None."""
    return (leg["sport"] == "nba" and leg.get("prot") and leg["sd"] == "yes"
            and leg["ask"] is not None and leg["ask"] < PROT_FLOOR
            and p is not None and p.get("g", 0) >= 5 and p.get("ppg", 0) >= 8
            and p.get("trp") is not None and p["trp"] >= TRDEP_CUT)

def s2_flag(leg, apl_e):
    return leg["sport"] == "ncaab" and leg["cls"] == "ALT_SPREAD_NO" and apl_e is not None and apl_e >= APL_LONG

def mechanism(sd, y, mins, min20, pts, ptp, trp, ppg):
    """Section 5 tag for a settled PTS or PRA leg. Returns 'hit' for hits."""
    if y == 1:
        return "hit"
    te, he = trp * ppg, (1 - trp) * ppg
    nontr = pts - ptp
    if sd == "yes":
        if mins < 0.75 * min20:
            return "VOLUME_MIN"
        if ptp < 0.5 * te and nontr >= 0.9 * he:
            return "TR_SHORTFALL"
        if ptp >= 0.5 * te and nontr < 0.9 * he:
            return "HALFCOURT_SHORTFALL"
        return "BOTH_SHORTFALL"
    if mins > 1.15 * min20:
        return "MIN_SPIKE"
    if (ptp - te) >= 0.5 * (pts - ppg):
        return "TR_SPIKE"
    return "HALFCOURT_SPIKE"

def shadow_row(leg, p, game, written_utc):
    flags = []
    if s1_flag(leg, p):
        flags.append("S1_PROT_TRDEP_LT96")
    if s2_flag(leg, (game or {}).get("apl_e")):
        flags.append("S2_NCAAB_ALTNO_LONG")
    if p is not None and p.get("ldt") is not None:
        assert p["ldt"] < leg["slate"], "as-of leak"
    return {"schema": "cla442.poss_pm.v1", "written_utc": written_utc, "slate": leg["slate"],
            "sport": leg["sport"], "ticket": leg.get("ticket"), "tk": leg["tk"], "sd": leg["sd"],
            "cls": leg["cls"], "prot": bool(leg.get("prot")), "ask": leg["ask"],
            "asof": {"g": (p or {}).get("g"), "ldt": (p or {}).get("ldt"), "trp": (p or {}).get("trp"),
                     "ppg": (p or {}).get("ppg"), "trg": (game or {}).get("trg"), "hlg": (game or {}).get("hlg"),
                     "apl_e": (game or {}).get("apl_e"), "tr_e": (game or {}).get("tr_e")},
            "flags": flags, "action": "none", "post": None}

def _selftest():
    # fixture values chosen to hit each branch once
    assert mechanism("yes", 0, 20, 30, 6, 1, 0.25, 16) == "VOLUME_MIN"
    assert mechanism("yes", 0, 30, 30, 12, 0, 0.25, 16) == "TR_SHORTFALL"
    assert mechanism("yes", 0, 30, 30, 9, 3, 0.25, 16) == "HALFCOURT_SHORTFALL"
    assert mechanism("yes", 0, 30, 30, 6, 1, 0.25, 16) == "BOTH_SHORTFALL"
    assert mechanism("no", 0, 36, 30, 30, 6, 0.2, 18) == "MIN_SPIKE"
    assert mechanism("no", 0, 31, 30, 26, 10, 0.2, 18) == "TR_SPIKE"
    assert mechanism("no", 0, 31, 30, 26, 4, 0.2, 18) == "HALFCOURT_SPIKE"
    leg = {"sport": "nba", "prot": True, "sd": "yes", "ask": 0.91, "slate": "2026-12-28", "tk": "X", "cls": "PROT_FLOOR_YES"}
    assert s1_flag(leg, {"trp": 0.20, "ppg": 12, "g": 10})
    assert not s1_flag(dict(leg, ask=0.97), {"trp": 0.20, "ppg": 12, "g": 10})
    assert not s1_flag(leg, {"trp": 0.18, "ppg": 12, "g": 10})
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        for line in sys.stdin:
            r = json.loads(line)
            print(json.dumps(shadow_row(r["leg"], r.get("p"), r.get("game"), r.get("written_utc"))))
```

---

## 13. Promotion criteria (all required, then Blaine's yes)

**S1 `PROT_TRDEP_LT96` (tie-break use only):**
1. Forward legs only. Slates from December 28, 2026 onward; the December 27 slate is the sealed holdout and is not opened.
2. At least 150 new unique sub-96c Protected legs flagged S1, across 8+ slates and 40+ games. Comparator: at least 300 unflagged sub-96c Protected legs on the same slates.
3. Contrast against unflagged sub-96c Protected legs ≤ −5 points, with a game-clustered **t ≤ −3.0**. The same sign must hold with one leg per player-game and with any two slates removed.
4. The same sign on a tracked panel of **unplaced** offered Protected rungs, which does not exist yet: at least 200 legs, with the contrast at t ≤ −2.0.
5. Walk-forward Brier of ask + S1 shift beats ask + series shift on at least 70% of forward slates, with paired t ≤ −3.0.
6. Logged in the multiple-testing ledger as a second-sighting lead (CLA-349 → CLA-442).

Even after promotion, S1 can only reorder legs that F1 has already allowed in. While F1 holds, that set is empty.

**S2 `NCAAB_ALTNO_LONG`:** the same thresholds on unplaced tracked legs first: at least 1,500 forward legs with t ≤ −3.0. It can go live only if Blaine lifts the NCAAB exclusion. On current evidence (−0.5 points, z −0.47 on 1,267 unplaced legs) it is expected to fail.

**F2 tagger:** no promotion needed; it changes no bet. It can be added to the post-mortem pipeline whenever the owner of `research/loss_autopsy/` wants it.

---

## 14. Caveats

- **Same-sample overlap.** The Protected placed legs are essentially the same legs CLA-349 used, so §4 restates CLA-349's lead on the placed-ticket table with a different cut. It is not new evidence.
- **Sibling cross-checks.** Two sibling post-mortems finished during this run. I have only read their memory notes:
  - CLA-443 (charted possession types) reports that its transition-dependent YES gap is placement-only, with a null tracked universe, and is driven by minutes and stacking.
  - CLA-441 (tempo) reports 0 to 4 tickets rescued and fast-pace floor misses that are blowouts.

  Both agree with §4.3 and §7.2. They share this brief's placed-ticket table, so the agreement is about method, not new data.
- **Few Protected slates.** Protected legs exist on five slates (Dec 21 to 26), and two of them carry the effect.
- **Unmatched legs.** 205 Dec 25 NBA legs (one game code) and about 8% of props (name join) have no features. The name join is first initial plus surname, so two players sharing those would collide; none was seen.
- **Realised transition counter.** It runs about +0.035 above the as-of rate on every row (a definition offset in the CLA-254 realised counter). Hindsight tables compare hits with misses, not levels.
- **Missing boxes.** There is no box score on disk for Dec 22, 23 or 26, so the hindsight and mechanism tables come from Dec 3–21 and Dec 25 games.
- **Winners.** The ticket table has only 4 winning tickets, so the "winners touched" column has almost no power. The passed-winner check in §7.2 is the real two-sided test.
- **NCAAB.** NCAAB results are research only. The live NCAAB exclusion stands.

## 15. Files

`research/claude_architect/reports/CLA-442_scripts/`:

| File | Content |
|---|---|
| `sb_nba.jsonl` | NBA rows of the CLA-254 stage B as-of state |
| `nba442.jsonl`, `nba442b.jsonl` | 6,903 placed NBA ticket-legs with game, matchup and player possession features and realised possession counts (b adds cushion and last-20 minutes from CLA-424) |
| `ncaab442.jsonl` | 1,162 placed NCAAB ticket-legs with APL, TR, close and realised fields |
| `tk442.jsonl` | 277 tickets with every leg and rule flags |
| `p1_nba_cells_unique.json` … `p12_calibration.json` | Analysis passes quoted above |
| `cla442_poss_pm.py` | Unexecuted Python port of the flags and the tagger |
| `README.md` | Every jq program body as run, plus run order |
