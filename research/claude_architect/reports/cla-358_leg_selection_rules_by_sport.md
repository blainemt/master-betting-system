# CLA-358 — Leg-Selection Rules: By sport

Claude Architect, worker 4. Written Dec 27, 2026, 7:52 to about 8:40 PM PT. Research and specification only. No bets, no RFQs, no production edits, no database opened. Dec 27+ results stay sealed: this report uses Dec 27 **pre-game quotes and fill receipts only**, never outcomes.

Tags: **[R]** = I ran it in this session (jq, programs in `CLA-358_scripts/README.md`). **[C]** = cited from an earlier report and not re-run here. **[S]** = specification or design, not tested.

---

## 1. Verdict

1. **The sport is not a probability feature. The class inside the sport is.** On 12,678 tracked legs (80–98c, quote width up to 5c) the Kalshi mid is calibrated in every sport on both halves of a chronological split. NBA test: 87.8% hit vs 87.7% mid. NCAAB test: 89.3% vs 89.8%. Brier on the mid beats Brier on the ask in every sport-half [R]. Sport-level shifts lost to the raw mid in four earlier briefs [C: CLA-173, 205, 263, 295]. So the by-sport rules below are scope, eligibility and exposure rules, plus one class rule. They do not re-price legs by sport.
2. **The one by-sport class rule with ticket-level support: protected floors (`*PROT` YES) under 96c lose win probability, and ones at 96c or higher do not.** NBA and NFL are the only sports with `*PROT` series. Placed NBA `*PROT` YES legs under 96c hit 84.6% against a 90.1% ask (492 legs, 42 games, gap −5.6 pp, game-clustered SE 2.0) [R]. Legs at 96c or higher hit 100% on both walk-forward halves (44 and 38 legs) [R]. On graded tickets, the 57 tickets carrying sub-96c protected floors (16.2 per ticket) missed 1.18 more legs than their asks implied (SE 0.30). Those legs account for 1.15 of the 1.18. The other 291 tickets missed +0.13 (SE 0.11) [R]. This rests on six slates (Dec 21–26), so it is **not promotable** under the t ≥ 3.0 forward rule. It enters as a pre-bet BLOCK only if Blaine approves it.
3. **Same-game dependence is a game-line problem, not a player-prop problem.** The residual correlation between two legs of the same game is 0.14 for NBA game lines, 0.22 for NCAAB, 0.22 for NFL (10 games) and 0.04 for NHL. Player props sit at 0.02–0.04 in every sport [R]. Cap game-line legs at **one per game** (two for NHL). Player-prop caps come from the RFQ haircut (92–96% credit for a same-game addition [C: GB-145]), not from correlation.
4. **The ladder target is the largest leak, larger than any leg choice.** The 23 Dec 27 tickets staked $68.73. Their value at the mid (P(win) at mids × filled multiplier) was **$14.75, about 21¢ per $1** [R]. By ladder: 50x 43¢, 100x 35¢, 250x 21¢, 500x 11¢, 1000x 4.7¢ per $1. Two things drive this: the half-spread cost of 0.7–2.1% per leg times 40–129 legs, and a fill-to-posted ratio that falls from 0.80 at 50x to 0.18 at 1000x. Four of the five 1000x tickets filled at exactly 492x [R].
5. **Under the strict rules, a Dec 27-sized slate supports about 23x, not 100x.** The rules are: Protected Picks on, `*PROT` YES at 96c or higher, mids at 85c or higher, game-line caps, one leg per player, and no NCAAB. On the Dec 27 prewarm pool they leave 155 eligible legs (NBA 92, NFL 38, NHL 21, NCAAF 4). A greedy build tops out at **23x with 75 legs from 35 games** [R]. Reaching 100x needs an 80c floor and two game lines per game (94 legs, value at mid 33¢ per $1 before the RFQ haircut) [R]. The pool also carried **no NHL total (`KXNHLTOTAL`) markets at all**. That is the booster class GB-145 measured at 99–101% RFQ credit [R].
6. **Dabble by sport:** the anchor (Pinnacle, then book, then Dabble no-vig) is calibrated for NBA (63.5% vs 63.7%, 457 legs) and NHL (69.0% vs 69.4%, 435 legs) [R]. The weak cells are NHL `points less` (56% vs 66%, 70 legs) and NHL `shots less` (59% vs 64%, 116 legs). Both are shadow flags only.

**What changes if Blaine approves (nothing goes live without his yes):**

- (a) Pre-bet BLOCK on `*PROT` YES under 96c.
- (b) Pre-bet BLOCK on NO legs on `*PROT` series.
- (c) Game-line cap of one per game (two for NHL).
- (d) A ticket value floor: value at mid ≥ 0.30 per $1 for 100x, with an explicit warning on every 500x and 1000x rung.
- (e) Add `KXNHLTOTAL`, `KXNBATOTAL` and `KXNFLTOTAL` tail rungs to the prewarm pool.

None of these is a probability model change.

---

## 2. What was run and what was not

- **Ran [R]:** ten inline jq passes over saved extracts from earlier briefs:
  - `CLA-173_scripts/wf_trk.jsonl`: tracked legs, Dec 8–25.
  - `CLA-295_scripts/wf_plc.jsonl`: 7,272 unique placed legs, Nov 8–Dec 26.
  - `CLA-263_scripts/audit_tickets_graded.jsonl`: 568 graded tickets. 348 of them have an ask and a hit/miss outcome on every leg.
  - `CLA-295_scripts/in_pool_dec27.jsonl`: the last pre-game quote for each of 732 Dec 27 pool legs.
  - `CLA-295_scripts/tickets_dec27.jsonl`: the 23 Dec 27 tickets, pre-bet fields and fills, no outcomes.
  - `CLA-088_scripts/legs_u.jsonl`: 962 graded unique Dabble legs.
- **Not run:**
  - Python was refused in this runner (`python3 -c` needs approval), so the prototype in §7 is unexecuted. Its logic mirrors the jq passes, and the parity fixtures are the saved jq outputs.
  - No MLB data: the season is out, and no MLB Kalshi combos exist in December. MLB rules come from the MLB rulebooks [C: CLA-350, 352].
  - NCAAF has 64 placed legs, so its rules are scope rules only.
  - No RFQ was sent. The multiplier-credit facts are from GB-145 (one evening, one base ticket) [C].
- **Chronological splits:**
  - Tracked panel: train up to Dec 17, test from Dec 18.
  - Placed panel: train up to Dec 15, test from Dec 16.
  - Protected-floor threshold: chosen on Dec 21–23 and tested on Dec 24–26.
  - Every threshold was chosen on the earlier half. Where I report a threshold that was also visible in the later half (96c), I say so.
- **Information timing:** each leg's ask, mid and width is the last quote before tip (pool) or the placed ask (placed legs). No closing or post-tip field enters any rule.

---

## 3. Feature definitions

| Name | Definition |
|---|---|
| `sport` | From the ticker series prefix. `KXNBA*` → NBA, `KXNFL*` → NFL, `KXNHL*` → NHL, `KXNCAAF*` → NCAAF, `KXNCAAMB*`/`KXNCAAWB*` → NCAAB, `KXMLB*` → MLB. Anything else is out of scope and fails closed. The ledger labels NCAAF `cfb`. |
| `class` | `prot_floor_yes` (YES on a series ending in `PROT`); `prot_no` (NO on a `*PROT` series); `std_prop_yes` (YES on a non-PROT player series); `prop_no_ceiling` (NO on a non-PROT player series); `game_line` (allow-list: `GAME`, `SPREAD`, `TOTAL`, `TEAMTOTAL`, `1H*`, `1Q*`, `1P*`, `WINMARGIN`, `OT`). `KXNFL1HTD` and `KXNHLFIRSTGOAL` are player markets [C: CLA-263]. Season futures (`KXNCAAF`, `KXNCAAFFINALIST`) are not legs. |
| `ask`, `bid` | Side-specific. NO ask = 1 − YES bid. |
| `mid` | (ask + bid)/2 of the chosen side. **This is the leg probability.** [C: CLA-184, 273, 274] |
| `width` | ask − bid. Quotes wider than 5c are not usable [C: CLA-125]. |
| `hs_cost` | ln(ask/mid): the log share of payout lost to the half-spread on one leg. |
| `band` | Ask band: `<80`, `80–85`, `85–90`, `90–95`, `95–98`, `98+`. |
| `game_key` | Ticker segment 2 (for example `26DEC27PORDET`). |
| `player_key` | game_key + ticker segment 3 with trailing digits stripped (for example `PORDCLINGAN`). |
| `player_stat_key` | game_key + series + player_key. One rung per key per ticket. |
| `gap` | hit − ask (or hit − mid) in percentage points. SEs are **clustered by game** (sum of residuals per game). |
| `lneff` | ln(hit rate / mean ask) for a set of legs. The per-leg log change in ticket win probability compared with what the asks imply. Twenty legs at lneff −0.055 multiply P(win) by 0.33. |
| `icc` | Same-game residual correlation: Σ over games of [(Σr)² − Σr²] / Σ n(n−1), divided by mean r², with r = y − ask (placed) or y − mid (tracked). |
| `value_at_mid` | Π mid × filled multiplier = Π(mid/ask) × fill_to_posted. Expected return per $1 if mids are true probabilities. |
| `fill_to_posted` | filled multiplier ÷ posted product of asks (`fill_to_fair` in the receipts). |

---

## 4. Evidence

### 4.1 The mid is calibrated in every sport [R]

Tracked legs, 80–98c, width ≤ 5c (`CLA-173_scripts/wf_trk.jsonl`):

| Sport | Half | Legs | Dates | Hit | Mean mid | Mean ask | Brier (mid) | Brier (ask) |
|---|---|---|---|---|---|---|---|---|
| NBA props | train (≤ Dec 17) | 3,663 | 7 | 87.1% | 87.7% | 88.5% | 0.1096 | 0.1097 |
| NBA props | test (≥ Dec 18) | 2,841 | 5 | 87.8% | 87.7% | 88.7% | 0.1047 | 0.1049 |
| NCAAB lines | train | 3,472 | 9 | 89.8% | 89.6% | 90.8% | 0.0888 | 0.0890 |
| NCAAB lines | test | 1,930 | 5 | 89.3% | 89.8% | 90.7% | 0.0923 | 0.0925 |
| NHL points | train | 727 | 7 | 90.1% | 87.0% | 87.9% | 0.0899 | 0.0895 |
| NHL points | test | 45 | 2 | 86.7% | 87.0% | 87.8% | 0.1163 | 0.1174 |

The sport × stat × side × band cells (`trk_band_cells.jsonl`: 113 cell-halves, 79 with 60+ legs) scatter around the mid. Most gaps fall within ±3 pp, with game-clustered SEs of 2–4 pp. Only one cell repeats a gap beyond 2 SE in the same direction on both halves: NCAAB moneyline YES 95–98c, with 15 and 33 legs, positive. NCAAB is excluded anyway. The NHL points NO premium (+4.6, +3.6, +2.2 pp by band in train) is the known shadow lead [C: CLA-173, 205, 263]. Its never-scored replication was −0.8 pp (SE 2.4) [C: CLA-263]. **Rule consequence:** within an eligible class, rank by mid. Do not add a sport offset.

### 4.2 Placed legs by sport × class × band [R]

All unique placed legs (`plc_band_cells.jsonl`; train Nov 8–Dec 15, test Dec 16–26). The table shows cells with 25+ legs. Gap = hit − ask; SE is clustered by game.

| Sport · class · band | Train n (G) | Train gap (SE) | Test n (G) | Test gap (SE) |
|---|---|---|---|---|
| NBA `*PROT` YES 80–85 | — | — | 125 (27) | −5.6 (5.0) |
| NBA `*PROT` YES 85–90 | — | — | 179 (34) | −2.1 (2.2) |
| NBA `*PROT` YES 90–95 | — | — | 245 (36) | **−6.7 (2.9)** |
| NBA `*PROT` YES 95–98 | — | — | 66 (28) | −0.4 (2.3) |
| NBA `*PROT` YES 98+ | — | — | 40 (18) | +1.5 (0.4) |
| NBA std YES 85–90 | 205 (59) | +1.1 (2.0) | 127 (42) | −2.2 (3.3) |
| NBA std YES 90–95 | 272 (88) | 0.0 (1.6) | 145 (40) | −2.2 (2.5) |
| NBA NO ceiling 85–90 | 267 (65) | +1.6 (1.7) | 331 (58) | +1.0 (1.7) |
| NBA NO ceiling 90–95 | 398 (64) | +0.9 (1.2) | 453 (63) | −0.5 (1.5) |
| NBA NO ceiling 95–98 | 71 (20) | −0.2 (2.0) | 85 (31) | −1.9 (2.3) |
| NBA game line NO 85–90 | — | — | 66 (20) | +2.2 (4.2) |
| NHL NO ceiling 85–90 | 299 (71) | +1.8 (1.8) | 59 (12) | +0.6 (3.1) |
| NHL NO ceiling 90–95 | 187 (44) | +0.6 (2.1) | 133 (20) | +3.6 (2.8) |
| NFL NO ceiling 85–90 | 65 (21) | −0.5 (3.6) | 34 (3) | +0.9 (2.4) |
| NFL NO ceiling 90–95 | 60 (21) | −0.6 (4.9) | 45 (3) | −0.9 (0.8) |
| NFL NO ceiling 95–98 | 75 (22) | −0.2 (2.2) | — | — |
| NFL `*PROT` YES 85–90 | — | — | 25 (4) | −15.2 (10.5) |
| NCAAB game YES 85–90 | 52 (48) | −6.3 (5.5) | — | — |
| NCAAB game YES 90–95 | 92 (67) | −6.4 (4.2) | — | — |
| NCAAB game NO 90–95 | 104 (79) | +1.9 (2.3) | 37 (26) | −2.2 (4.9) |

Reading:

- **Placed** protected floors under 95c run 2–7 pp below their ask. The tracked market as a whole does not [C: CLA-205: tracked NBA YES within 1 pp on the same dates].
- Standard NO ceilings sit on their ask in NBA, NHL and NFL across 85–98c.
- Below 85c, every sport and class is noisy and slightly negative: test 668 legs, −1.3 pp (SE 1.9); train 916 legs, −1.6 (1.8) [R, §4.4]. Those legs add the most multiplier per leg, so selection error there costs the most.

### 4.3 Protected-floor ask threshold, chosen walk-forward [R]

NBA `*PROT` YES placed legs. The threshold is picked on Dec 21–23 (464 legs, 31 games) and tested on Dec 24–26 (226 legs, 11 games). There were no NBA protected legs on Dec 24.

| Ask ≥ | Train n (G) | Train hit / ask | Test n (G) | Test hit / ask |
|---|---|---|---|---|
| 0.80 | 445 (31) | 84.7 / 89.2 | 220 (11) | 86.8 / 90.4 |
| 0.85 | 348 (30) | 87.1 / 91.0 | 187 (11) | 88.8 / 91.8 |
| 0.88 | 274 (29) | 88.3 / 92.4 | 155 (11) | 90.3 / 93.0 |
| 0.90 | 225 (29) | 88.0 / 93.2 | 129 (11) | 90.7 / 93.9 |
| 0.92 | 157 (29) | 89.2 / 94.4 | 101 (11) | 91.1 / 94.9 |
| 0.94 | 94 (28) | 95.7 / 95.7 | 63 (11) | 93.7 / 96.4 |
| **0.96** | 44 (20) | **100 / 97.4** | 38 (11) | **100 / 97.5** |
| 0.97 | 30 (13) | 100 / 98.0 | 28 (10) | 100 / 98.1 |

- The train-only rule "lowest threshold with hit ≥ ask" picks **0.94**. On test it ran −2.7 pp (63 legs).
- **0.96** is the first threshold that holds on both halves. That is a second look, so I count it in the ledger (§4.10).
- By date, the shortfall is present on Dec 21 (82.0% vs 86.8%), Dec 23 (85.1% vs 90.8%), Dec 25 (85.7% vs 88.5%) and Dec 26 (87.7% vs 90.3%) [R].
- An independent cut agrees [C: CLA-359]. Protected YES under 96c on Dec 20–26: 639 legs, gap −6.2 pp (SE 2.0). Dec 23–26 alone: z −2.8, just short of the 3.0 bar.
- NFL protected floors: 84 legs from 7 games, 54 of 73 in band [C: CLA-263]. Receptions floors went 21 of 24 and yardage floors carried the misses. The by-date counts are 9/20, 1/2, 19/24 and 30/38 [R].

**Why the protected floors under-hit is still open.** A first-half exit settles the protected contract at its pre-game fair price, not at YES [C: CLA-295, `rules_secondary`]. If the ledger grades that settlement as a miss, part of the gap is a grading convention rather than a forecasting error. How a fair-price settlement resolves inside a combo is not on disk. Either way the leg costs the ticket, so the rule stands as a ticket rule.

### 4.4 Rule v1 replay on placed legs [R]

The blocks below are applied in order to every placed leg. The NO-ceiling line is reported separately because ceilings are allowed only under the safety conditions in §5.2.

| Block reason | Train n | Train hit / ask (lneff) | Test n | Test hit / ask (lneff) |
|---|---|---|---|---|
| B1 NCAAB (excluded by standing order) | 515 | 83.1 / 85.7 (−0.031) | 139 | 80.6 / 84.5 (−0.048) |
| B2 NHL YES player prop (no NHL `*PROT` series) | 32 | 59.4 / 58.7 | 1 | — |
| B3 YES player prop not `*PROT` | 962 | 84.6 / 83.6 (+0.011) | 416 | 83.7 / 86.2 (−0.030) |
| B4 ask < 0.85 | 916 | 75.9 / 77.5 (−0.021) | 668 | 77.7 / 79.0 (−0.017) |
| B5 ask > 0.985 (adds < 1.5% payout, can drive the best maker away) | 1 | — | 52 | 100 / 99.0 |
| B6 `*PROT` YES < 0.96 | 3 | — | 492 | **84.6 / 90.1 (−0.064)**, SE 2.0 pp |
| NO ceiling, standard series, ask 0.85–0.985 | 1,448 | 91.2 / 90.4 (+0.009) | 1,210 | 91.4 / 90.9 (+0.005) |
| PASS (game lines, `*PROT` ≥ 0.96) | 163 | 92.6 / 90.3 (+0.026) | 254 | 92.1 / 91.2 (+0.010) |
| PASS + ceilings, by sport, test | — | — | NBA 1,104 / NHL 248 / NFL 110 | 91.4/91.0 · 92.7/90.8 · 90.0/90.8 |

- The passing set hits at or above its ask on both halves.
- B6 is the only block whose test-period legs fall clearly below their ask.
- B3 changed sign between halves. On test (Dec 16–26) the standard YES props under-hit as much as the protected ones did. CLA-263 found the same thing: on those dates the shortfall is a date effect shared by all YES props, while on the other December dates standard YES ran +0.8 pp [C]. B3 is a standing-order compliance block. It is not a performance claim.

### 4.5 Ticket level [R]

348 graded Kalshi tickets with an ask and an outcome on every leg (Sep–Dec 26):

| Set | Tickets | Mean legs | Expected misses at ask | Actual misses | Excess (SE) |
|---|---|---|---|---|---|
| All | 348 | — | 4.70 | 5.00 | +0.30 |
| With any sub-96c `*PROT` YES leg | 57 | 16.2 such legs | — | — | **+1.18 (0.30)**, of which +1.15 from those legs |
| Without | 291 | — | — | — | +0.13 (0.11) |

- The 106 protected legs at 96c or higher on the same 57 tickets missed 2.47 fewer times than their asks implied.
- Excess misses per leg also rise with the share of legs that break rule v1: 0.000 with under 25% breaking (34 tickets) and 0.012 with over half breaking (234 tickets).
- **Only 7 of 348 tickets broke no rule.** Six tickets hit every leg, and 40 missed at most one.
- The ticket SE treats tickets as independent. They are not: tickets on one slate share legs, and the protected tickets come from about 5 slates. The honest reading is "consistent with §4.3", not "t = 3.9".

### 4.6 Same-game dependence by sport and class [R]

Placed legs, 80–99c, residual r = y − ask:

| Sport · class | Legs | Games | Same-game pairs | icc |
|---|---|---|---|---|
| NBA game lines | 414 | 88 | 3,554 | **0.144** |
| NCAAB game lines | 503 | 191 | 1,308 | **0.224** |
| NFL game lines | 30 | 10 | 120 | 0.217 (10 games) |
| NHL game lines | 121 | 61 | 216 | 0.043 |
| NCAAF game lines | 38 | 20 | 38 | −0.06 |
| NBA NO ceilings | 1,880 | 141 | 35,660 | 0.021 |
| NBA `*PROT` YES | 665 | 42 | 13,806 | 0.026 |
| NBA std YES | 1,025 | 149 | 9,924 | 0.026 |
| NHL NO ceilings | 900 | 111 | 12,492 | 0.036 |
| NFL NO ceilings | 395 | 40 | 7,564 | −0.024 |
| NFL `*PROT` YES | 74 | 7 | 966 | 0.090 (7 games) |

On tracked legs (residual against the mid): NBA props 0.004, NHL points 0.055, NCAAB lines 0.104 [R]. A spread NO and a total NO from one game are partly the same bet. That is why a sport's game-line cap is the binding independence rule, and why NHL can take two (its goal totals and spreads move less together). NFL protected floors on one offence (QB yards and a receiver's yards) correlate at 0.09 [R]. The same-QB dependence in CLA-312 points the same way [C].

The sibling by-series brief, finished the same evening, measured pair correlations by contract type on 10,217 placed contracts. Its results agree with these caps [C: CLA-359]:

| Pair type | Correlation |
|---|---|
| Moneyline + spread | 0.39 |
| Spread + team total | 0.22 |
| Total + spread | about 0 |
| Same-player protected pair | 0.34 |
| Nested rungs of one total ladder | 34 joint misses vs 3.2 expected |

Those numbers support the one-leg-per-player rule and the one-rung-per-ladder rule. They suggest a total NO could share a game with a spread NO. I keep the stricter single game-line cap until a forward test shows it costs hit rate.

### 4.7 What the Dec 27 pool can support under the rules [R]

`in_pool_dec27.jsonl` holds 732 legs. Their series mix:

| Sport | Series in the pool |
|---|---|
| NBA | 364 protected floors; 42 spread, 30 team-total and 3 total legs |
| NFL | 171 protected floors; 22 spread, 27 team-total and 6 total legs |
| NHL | 19 spread and 35 team-total legs; **no `KXNHLTOTAL`** |
| NCAAF | 9 legs |

Rule v1 eligibility (mid ≥ 0.85, width ≤ 5c, ask ≤ 0.985, `*PROT` ask ≥ 0.96, no NCAAB, safest rung per player-stat key) leaves 155 legs:

| Sport | Eligible legs | Games | Σ −ln(ask) |
|---|---|---|---|
| NBA | 92 | 12 | 3.28 |
| NFL | 38 | 10 | 2.18 |
| NHL | 21 | 11 | 2.03 |
| NCAAF | 4 | 2 | 0.18 |

Uncapped, the product of every eligible ask is about 2,150x. With the caps applied, a greedy build ordered by mid gives the following. Caps: one game line per game (NHL two), protected floors ≤ 3 per NBA game and ≤ 2 per NFL game, ≤ 4 legs per game, one leg per player, each leg on at most 2 of the 4 ladder tickets.

| Variant | Target | Reached | Legs | Games | Product of asks | P(win) at mids | Value at mid per $1 (before RFQ) |
|---|---|---|---|---|---|---|---|
| Rule v1 | 100x | no | 75 | 35 | 23x | 0.0154 | 0.35 |
| v1, game-line cap 1 everywhere | 100x | no | 70 | 35 | 13.5x | 0.0277 | 0.37 |
| v1, game-line cap 2 | 100x | no | 89 | 35 | 44.8x | 0.0078 | 0.35 |
| Floor 0.80, cap 2, `*PROT` ≥ 0.96 | 100x | yes | 94 | 38 | 103x | 0.0032 | 0.33 |
| Floor 0.80, cap 2, `*PROT` ≥ 0.92 | 100x | yes | 99 | 37 | 118x | 0.0027 | 0.31 |
| Floor 0.80, cap 3, `*PROT` ≥ 0.90 | 250x | yes | 108 | 38 | 273x | 0.0010 | 0.28 |
| Floor 0.80, cap 3, `*PROT` ≥ 0.85 | 250x | yes | 109 | 36 | 276x | 0.0010 | 0.27 |

In the same wave, the 500x and 1000x builds then reach only 6.6x with 36 legs, because the 100x and 250x builds have used up the reuse cap of 2 per leg (`pool_build_v1.json`). The pool is built from 95c+ game lines and protected floors, so each leg adds only 1–5% to the multiplier. Below 23x, every route to a higher ladder loosens a rule. Each loosening costs about 2–3¢ of value per $1, while the half-spread alone already takes 63–73¢. Ceilings would raise capacity, but the pool carries none.

### 4.8 Multiplier efficiency on the Dec 27 tickets [R]

`dec27_ticket_value.jsonl` covers the 23 tickets (pre-bet quotes and fills; outcomes not opened):

| Ladder | Tickets | Staked | Mean legs | Mean fill ÷ posted | Mean value at mid per $1 | Value at mid |
|---|---|---|---|---|---|---|
| 50x | 3 | $8.47 | 41 | 0.80 | 0.43 | $3.62 |
| 100x | 5 | $15.42 | 55 | 0.77 | 0.35 | $5.43 |
| 250x | 5 | $15.24 | 70 | 0.53 | 0.21 | $3.23 |
| 500x | 5 | $14.88 | 89 | 0.34 | 0.11 | $1.73 |
| 1000x | 5 | $14.72 | 100 | 0.18 | 0.047 | $0.74 |
| **All** | 23 | **$68.73** | — | — | 0.21 | **$14.75** |

- The four NO-heavy NBA tickets (`D27_NBA_NO90_*`, owner-requested high-ceiling NO and extreme team NO) filled at or above their posted product up to 500x (fill ÷ posted 0.99–1.02), and at 0.66 at 1000x.
- The protected-floor tickets (`D27_PROT_*`, `D27_NBA_YES90_*`) filled at 0.70–0.86 at 50–100x, 0.35–0.46 at 250x, and 0.01–0.33 at 500–1000x.
- `D27_PROT_A_1000X`, `PROT_B_1000X`, `PROT_C90_1000X` and `PROT_A_500X` all filled at **492x** against posted products of 5,007–38,301x. That looks like a maker payout ceiling: about $1,190 on a $2.42 stake.
- If mids are true probabilities, these tickets kept 0.3–0.4¢ per $1. Protected floors under-hit their mids (§4.3), so the true figure is lower still.

### 4.9 Dabble by sport [R]

`CLA-088_scripts/legs_u.jsonl`, 962 graded unique legs, Oct 21–Dec. Anchor = Pinnacle, else book, else Dabble no-vig, else slip estimate.

| League · cell | Legs | Hit | Anchor |
|---|---|---|---|
| NBA all | 457 | 63.5% | 63.7% |
| NBA anchor ≥ 0.85 | 38 | 89.5% | 89.3% |
| NBA threes less | 159 | 60% | 63% |
| NBA double-double less | 42 | 93% | 88% |
| NHL all | 435 | 69.0% | 69.4% |
| NHL anchor 0.75–0.80 | 92 | **68.5%** | 77.6% |
| NHL anchor ≥ 0.85 | 39 | 92.3% | 91.0% |
| NHL points less | 70 | **56%** | 66% |
| NHL shots less | 116 | **59%** | 64% |
| NHL assists less | 129 | 79% | 76% |
| NHL goals less | 35 | 97% | 91% |
| NFL all | 40 | 67.5% | 73.1% (2 dates) |

The Dabble anchor is calibrated at the league level. The NHL 75–80 band and the NHL points/shots `less` cells are the only places where 16-leg slips lost accuracy, and they are small. They become shadow flags, not vetoes.

### 4.10 Count of looks (multiple-testing ledger) [R]

| Look | Versions |
|---|---|
| Tracked sport × stat × side × band cell-halves | 113 |
| Placed sport × class × side × band cell-halves | 150 |
| Protected-floor thresholds | 8 (two selection rules: train-only 0.94, both-halves 0.96) |
| Rule v1 replays | 2 |
| Ticket-level splits | 2 |
| icc tables | 2 |
| Dabble groupings | 3 |
| Pool feasibility variants | 8 |

**Promotions: 0.** The only performance-based block (B6) rests on 6 slates, and its threshold was seen on both halves.

---

## 5. The rulebook

### 5.1 Scope by sport (all tickets)

| Sport | Kalshi combo legs allowed | `*PROT` series | YES player props on Kalshi | Dabble | Notes |
|---|---|---|---|---|---|
| NBA | game lines; `*PROT` YES floors; standard-series NO ceilings (§5.2) | yes (PTS, REB, AST, 3PT, PRA, STL, BLK, STOCK, 2D, 3D) | `*PROT` only | yes | YES-only events: `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE` |
| NFL | game lines; `*PROT` YES floors; standard-series NO ceilings | yes (PASSYDS, PASSTDS, PASSINT, REC, RECYDS, RSHYDS, RRYDS, TD) | `*PROT` only | yes (Blaine places) | Weather and wind veto on totals [C: CLA-086] |
| NHL | game lines (tail totals, spreads, team totals); standard-series NO ceilings | **none** | **none**: a YES player prop cannot be `*PROT`, so it is not allowed | yes; finalize after the ~2:30 PM PT goalie report | Goalie, xG and referee veto on tail totals [C: CLA-110, 120, 341] |
| NCAAF | game lines only | none | none | only if Blaine adds it | Bowl close contamination: use the corrected close [C: CLA-062] |
| MLB (2027) | game lines and total legs per the MLB rulebook | none listed in GB-145 | none | yes | Total-leg distance thresholds [C: CLA-352] |
| NCAAB | **none** (standing order; no `--include-ncaab`) | — | — | **none** on live tickets | Research only |
| Soccer, tennis, UFC, darts, cricket, international basketball | **never** | — | — | never | Out of scope even when eligible on Kalshi |

Every Kalshi ticket keeps Protected Picks on. Any YES player prop must be a `*PROT` market. A YES leg on a standard player series is BLOCK (B3). An NHL YES player prop is BLOCK (B2).

### 5.2 Inclusion thresholds

All thresholds are on the leg's **mid** unless marked "ask". The quote must be 5c wide or less and must be the last quote before tip, no older than 15 minutes at build time.

| Class | Sport | Include if | Rationale |
|---|---|---|---|
| `*PROT` YES floor | NBA | ask ≥ **0.96** and mid ≥ 0.94; player listed active; safest rung of that player-stat | §4.3–4.5 (6 slates) |
| `*PROT` YES floor | NFL | ask ≥ 0.96; receptions floors preferred over yardage floors; ≤ 1 yardage floor per offence | §4.3 [C: CLA-263, 314] |
| NO on any `*PROT` series | NBA, NFL | **BLOCK**: it loses on the first-half exit case that a standard-series NO wins [C: CLA-263] | owner decision pending [C: CLA-295] |
| NO ceiling (standard series) | NBA, NHL, NFL | mid ≥ **0.90**; safest available rung for that player-stat; rung ≥ 1.5 × the player's 20-game SD above his mean where the box model exists [C: CLA-329, 332] | ask-calibrated on both halves (§4.4); 0.90 rather than 0.85 is the "no ceiling traps" safety margin, a choice and not a fit |
| Game-line YES (winner side, team-total floor) | NBA, NFL, NHL, NCAAF | mid ≥ 0.85 | §4.2 |
| Game-line NO (alt spread, extreme total, team-total ceiling) | NBA, NFL, NCAAF | mid ≥ 0.88 | tail rungs; NCAAF bowls thin |
| Tail-total booster NO Over | NHL | mid ≥ 0.85; both starting goalies confirmed; no backup-goalie veto; xG and referee filters pass | [C: CLA-110, 120, 341, 343] |
| Any leg | all | ask ≤ 0.985 (B5); width ≤ 5c; mid ≥ 0.85 overall floor (B4) | §4.4; GB-145 maker-dropout finding |

The probability floor Blaine names on a request (for example "90%+") is applied to the **mid**. It replaces the 0.85 floor when it is higher. It never lowers the `*PROT` 0.96 ask floor.

### 5.3 Vetoes (BLOCK)

1. Out-of-scope sport, or NCAAB (B1).
2. YES player prop that is not `*PROT` (B3), or any NHL YES player prop (B2).
3. `*PROT` YES with ask < 0.96 (B6). **Pending Blaine's yes**: until then it is WARN.
4. NO leg on a `*PROT` series. **Pending Blaine's yes**: until then it is WARN.
5. A tighter rung of a player-stat whose safer rung is excluded or at its exposure cap. **Switch player instead.**
6. Player listed doubtful or out, or minutes-restriction news after the pool snapshot [C: CLA-114: Kalshi lags ESPN by 10–20 minutes].
7. A quote older than 15 minutes, or wider than 5c [C: CLA-125].
8. Game started (pool `start_utc` can be shifted 3 h [C: CLA-303]; use the ticker date plus the league schedule).

### 5.4 Exposure caps and independence

| Cap | NBA | NFL | NHL | NCAAF | MLB |
|---|---|---|---|---|---|
| Game-line legs per game | **1** | **1** | **2** | 1 | 1 |
| `*PROT` YES legs per game | 3 | 2 (≤ 1 yardage floor per offence) | — | — | — |
| NO ceilings per game | 3 | 2 | 3 | — | — |
| All legs per game | 4 | 4 | 4 | 2 | 2 |
| Legs per player (any stat) | 1 | 1 | 1 | — | — |
| Rungs per player-stat | 1 | 1 | 1 | — | — |

- **Across a wave of tickets:** each leg appears on at most 2 of the 4 ladder tickets. Each game's dollars at risk are tracked in the exposure ledger [C: CLA-298, 340]. When a leg hits its cap, the next candidate is a **different player** (or a different game for game lines), never a tighter rung of the same player.
- **Independence requirement:** a ticket may take a same-game leg only when the next-best leg from an unused game has a lower mid. It must then be re-quoted and must keep the best maker (GB-145: same-game additions paid 92–96% of their standalone multiplier).
- **Cross-game legs are treated as independent.** The cross-game residual correlation is zero [C: CLA-087].

### 5.5 The four ladders

Fix the leg count L and the mean ask ā. The ladder target M then sets ā ≈ M^(−1/L). The half-spread costs about 0.7% per game line and 1.8–2.1% per protected floor (Dec 27 pool [C: CLA-295]), so value at mid ≈ exp(−L × mean hs_cost) × fill ÷ posted.

| Ladder | Max legs (L) | Mean ask needed at L | Value at mid if hs = 1.2%/leg, before RFQ | Observed fill ÷ posted (Dec 27) | Rule |
|---|---|---|---|---|---|
| 100x | 40 | 0.891 | 0.62 | 0.70–1.01 | Default top rung. Require value at mid ≥ 0.30 after the fill. |
| 250x | 50 | 0.896 | 0.55 | 0.35–0.99 | Only when the strict pool reaches it **without** relaxing §5.2. Re-quote and require fill ÷ posted ≥ 0.60. |
| 500x | 60 | 0.902 | 0.49 | 0.10–1.02 | **Owner request only.** Print value at mid before placement. Require fill ÷ posted ≥ 0.60 or cancel. |
| 1000x | 70 | 0.906 | 0.43 | 0.01–0.66 | **Owner request only**, same checks. Expect a payout ceiling near 492x on protected-floor tickets. |

- The leg budget L is a ceiling. A ticket that reaches M in fewer legs keeps the fewer legs.
- When the pool cannot reach M under §5.2–5.4, report "not reachable" with the closest multiplier. Do not loosen the rules silently. On Dec 27 the strict pool reached 23x (§4.7).
- Stake in plain dollars, as Blaine requests. The placer defaults to $5, so always pass `--stake`.

### 5.6 Dabble 16-leg slips

1. **Exactly 16 legs.** Blaine places them himself.
2. Sports: NBA, NHL, NFL (and MLB in season). No NCAAB.
3. Rank by the Dabble anchor (Pinnacle no-vig, then book, then Dabble no-vig). Take legs with anchor ≥ 0.75 first, and keep at least 12 of the 16 at ≥ 0.80.
4. NHL slates: finalize after the ~2:30 PM PT goalie and injury report.
5. Shadow flags (annotation only): NHL `points less` and NHL `shots less` with anchor < 0.80; NHL anchor 0.75–0.80 overall (§4.9).
6. Caps: ≤ 3 legs per game, ≤ 1 leg per player, at least 8 distinct games. If a player's safer line is at its cap, switch player.
7. Report P(all 16 hit) = Π anchor alongside Dabble's payout. For example, 16 legs at 0.80 give 2.8%.

### 5.7 Pre-bet audit and post-mortem

- **Pre-bet** (immutable snapshot; never `--skip-audit`): for each leg, record sport, class, mid, ask, width, quote age, rule verdict and reasons, plus game/player keys. For the ticket, record legs per game, game-line count per game, posted product, mid product, value at mid, and the ladder rule result. After fill, record filled multiplier, fill ÷ posted, value at mid, and the best maker present.
- **Post-mortem:**
  - Grade each leg against its mid. Report misses against expected misses by class and sport, with game-clustered SE.
  - Split protected floors by ask band (< 0.96 / ≥ 0.96) and by settlement type (fair-price settlement shown separately, not counted as a miss).
  - Keep the Dec 27+ slates out of any threshold fit until Blaine releases the holdout [C: CLA-296].

---

## 6. Worked examples

All are Dec 27 pre-game quotes or receipts. No outcomes were used.

**6.1 Switch player, do not tighten [R].** `KXNBAREBPROT-26DEC27PORDET-PORDCLINGAN23-6` (Clingan 6+ rebounds, protected YES) is ask 0.97, bid 0.93, mid 0.95, so it is eligible. The next rung, `-8`, is ask 0.86 and mid 0.825, so it fails B6 and the 0.85 mid floor. Suppose the `-6` rung is already on 2 tickets of the wave. The builder skips the whole player-stat key and takes the next player by mid. It never takes `-8`. Three more pairs in the same pool follow the same pattern:

| Safer rung (eligible) | Tighter rung (blocked) |
|---|---|
| Markkanen 1+ threes, 0.96 / mid 0.945 | 2+ threes, 0.81 / 0.80 |
| Isaiah Likely 2+ receptions, 0.96 / 0.935 | 3+ receptions, 0.87 / 0.83 |
| Mendoza 125+ passing yards, 0.96 / 0.92 | 150+, 0.90 / 0.885 |

The Mendoza 0.96 rung's 8c width also fails the 5c width rule, so on Dec 27 that player would be skipped outright.

**6.2 A 100x request on the Dec 27 strict pool [R].**

- The builder returns *not reachable*: 23x from 75 legs across 35 games (44 NBA, 16 NHL, 13 NFL, 2 NCAAF).
- The legs are 35 protected floors at 96c+, 20 spread NO, 10 team-total NO, 9 team-total YES and 1 tail total. P(win) at mids is 1.54% and value at mid is 0.35 before the RFQ.
- The planner then lists the relaxations needed and their cost. Floor 0.80 with two game lines per game reaches 103x with 94 legs, P(win) 0.32%, value 0.33.
- It recommends asking Blaine for a lower ladder. It does not relax the rules silently.

**6.3 Audit of `D27_PROT_A_1000X` [R].**

- 73 legs from 18 games (4.1 per game): 57 protected floors, 3 spread NO, 13 legs with no pool type.
- Posted product 38,301x, filled 492x, fill ÷ posted 0.013. Π(mid/ask) = 0.33, so value at mid = 0.004 per $1 on a $2.42 stake.
- Under §5.5 it fails "fill ÷ posted ≥ 0.60" and is printed as **CANCEL/BLOCK before acceptance**. Under §5.3 every protected floor under 96c in it would also be WARN.

**6.4 Audit of `D27_NBA_NO90_100X` [R].**

- 49 legs from 11 games (4.5 per game): 32 owner-requested high-ceiling NO and 17 extreme team NO.
- Posted 119x, filled 120x, fill ÷ posted 1.01, value at mid 0.55: the best value of the 23 tickets.
- It still gets WARN lines: NO legs on `*PROT` series such as `KXNBASTLPROT … NO` (rule 5.3-4), more than 4 legs per game, and a game-line count above 1 in several games. The owner-requested flag passes it [C: CLA-348]. The audit records the WARNs so the post-mortem can test them.

**6.5 NHL booster gap [R].** The Dec 27 pool had 19 NHL spread and 35 team-total legs and no `KXNHLTOTAL` legs. On Dec 26 those NO Over 9.5 legs were the cleanest independent boosters measured: 99.2–100.8% RFQ credit, ask 85–99c [C: GB-145]. Adding them requires a prewarm-pool change, which is production code. **Proposal only.**

---

## 7. Prototype (Python, unexecuted; parity target = the jq passes in `CLA-358_scripts/README.md`)

Saved as `CLA-358_scripts/by_sport_rules.py`. Core logic:

```python
SPORT_PREFIX = [("KXNCAAMB", "ncaab"), ("KXNCAAWB", "ncaab"), ("KXNCAAF", "ncaaf"),
                ("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb")]
GAME_LINE_SUFFIX = ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "TOTALPRECISE", "1HSPREAD", "1HTOTAL",
                    "1QSPREAD", "1QTOTAL", "1PSPREAD", "1PTOTAL", "WINMARGIN", "OT")
CAPS = {  # game-line, prot, ceilings, all legs per game
    "nba": (1, 3, 3, 4), "nfl": (1, 2, 2, 4), "nhl": (2, 0, 3, 4), "ncaaf": (1, 0, 0, 2), "mlb": (1, 0, 0, 2)}

def leg_verdict(leg, floor=0.85):
    sp, cls = leg["sport"], leg["class"]
    mid, ask, w = leg["mid"], leg["ask"], leg["ask"] - leg["bid"]
    r = []
    if sp not in CAPS: r.append("B1_scope_or_ncaab")
    if cls == "std_prop_yes": r.append("B2_nhl_yes_prop" if sp == "nhl" else "B3_yes_not_prot")
    if w > 0.05 + 1e-9: r.append("W_width")
    if ask > 0.985 + 1e-9: r.append("B5_above_0985")
    if mid < floor - 1e-9: r.append("B4_below_floor")
    if cls == "prot_floor_yes" and ask < 0.96 - 1e-9: r.append("B6_prot_below_096")
    if cls == "prot_no": r.append("B8_no_on_prot_series")
    if cls == "prop_no_ceiling" and mid < 0.90 - 1e-9: r.append("B9_ceiling_below_090")
    return ("PASS" if not r else "BLOCK"), r
```

The builder (`build_ticket`) runs these steps:

1. Filter by `leg_verdict`.
2. Keep the highest-mid rung per player-stat key.
3. Sort by (−mid, ask − mid).
4. Add legs greedily under `CAPS`, one leg per player, and the per-wave leg cap of 2.
5. Stop when Σ −ln(ask) ≥ ln(M).

`ticket_audit` returns posted product, mid product, value at mid, fill ÷ posted and the ladder verdict (§5.5). B6 and B8 are emitted as `WARN` until a config flag `owner_approved_cla358` is set. Expected outputs on the Dec 27 pool are stored in `CLA-358_scripts/pool_build_v1.json`: 155 eligible legs, 23x at 75 legs.

---

## 8. Shadow-output schema `cla358.by_sport_rules.v1`

One JSON line per candidate leg per build, and one per ticket. Write to `research/shadow/cla358/<slate>.jsonl` (the directory does not exist yet [C: CLA-205]; creating it is a research-side write).

```json
{"schema":"cla358.by_sport_rules.v1","row":"leg","slate":"2026-12-28","build_ts":"…Z",
 "ticker":"…","side":"yes","sport":"nba","class":"prot_floor_yes","game_key":"…","player_key":"…",
 "ask":0.97,"bid":0.93,"mid":0.95,"width":0.04,"quote_age_s":312,"band":"95_98",
 "verdict":"PASS","reasons":[],"warn":[],"rank_mid":14,"selected_for":["100x"],"wave_uses":1,
 "outcome":null,"settle_type":null}
{"schema":"cla358.by_sport_rules.v1","row":"ticket","slate":"2026-12-28","label":"…","ladder":100,
 "legs":38,"games":24,"max_legs_per_game":3,"max_game_lines_per_game":1,"by_sport":{"nba":20,"nhl":10,"nfl":8},
 "posted_mult":104.2,"mid_product":0.0061,"value_at_mid_posted":0.64,"filled_mult":null,"fill_to_posted":null,
 "value_at_mid_filled":null,"n_block":0,"n_warn":2,"verdict":"PASS","reachable":true,"stake_usd":2.50}
```

`outcome` (`hit`/`miss`/`fair_settle`) and `filled_*` are filled in after settlement, from `data/real_bets/<slate>_<label>.json` and `data/real_kalshi_combos.jsonl` only.

---

## 9. Promotion and kill criteria

| Item | Kind | Promote (with Blaine's yes) | Kill |
|---|---|---|---|
| B6 `*PROT` YES ask ≥ 0.96 | performance | Forward (Dec 28+) shadow sample: ≥ 300 sub-96c protected legs from ≥ 40 games on ≥ 8 slates show gap vs ask ≤ −3 pp with game-clustered t ≤ −3.0, **and** ≥ 96c legs show gap ≥ −1 pp | sub-96c gap within ±1.5 pp on that sample |
| B8 NO on `*PROT` series | contract terms | Owner decision; no statistical test needed | — |
| Game-line cap 1 (NHL 2) | dependence | Forward icc on game lines ≥ 0.10 (NBA, NFL) on ≥ 60 games | icc < 0.05 on ≥ 60 games |
| Ladder value floor (§5.5) | arithmetic | Blaine's yes; no test needed | — |
| Prewarm adds `KXNHLTOTAL` | coverage | Blaine's yes; then paper-test NO Over 9.5 legs on single contracts first | — |
| Dabble NHL `points/shots less` flag | performance | ≥ 200 forward legs, gap ≤ −5 pp, t ≤ −3.0 | gap > −2 pp |

Every version above, including the 0.94 threshold that failed, goes in the multiple-testing ledger. The Dec 27 slate stays the untouched holdout.

---

## 10. Limits

- Protected-floor evidence comes from six slates (Dec 21–26) and 42 NBA games. NFL has seven games.
- Ticket-level SEs treat tickets as independent.
- The pool feasibility result is for one slate (Dec 27: 12 NBA, 10 NFL, 11 NHL, 2 NCAAF games). It would differ on a slate with more games, or with ceilings and NHL totals in the pool.
- The value-at-mid figures assume mids are true probabilities. That is supported for every class except protected floors, which under-hit their mid.
- No RFQ was sent. The 492x fill ceiling is an inference from four receipts.
- MLB rules are inherited, not tested here.

## 11. Files

`research/claude_architect/reports/CLA-358_scripts/`:

- `plc_band_cells.jsonl`: placed sport × class × band, train/test.
- `trk_band_cells.jsonl`: tracked cells against the mid.
- `replay_rule_v1_placed.jsonl`: rule v1 replay on placed legs.
- `dec27_ticket_value.jsonl`: Dec 27 ticket value at mid.
- `pool_build_v1.json`: Dec 27 pool eligibility and greedy builds.
- `README.md`: every jq program and the golden values.
- `by_sport_rules.py`: unexecuted prototype.
