# CLA-279 — Implementation prototype: "Top gaps we are NOT doing yet (prioritized)"

**Worker:** Claude Architect, Worker 4 · **Written:** 2026-12-27 (session from 09:45 PST) · **Status:** research and shadow only, nothing wired, shadow stake $0

**Topic source:** the section of that name in `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 21–43). **Predecessor:** CLA-189, which tested the thirteen ideas walk-forward on Dec 3–25 and kept four in shadow. This brief builds those four (plus two audit fields) as a working prototype, runs it on data on disk, and scores it on the first day after CLA-189's cut-off.

---

## 0. Summary

**What was built.** Six stages that read JSONL files and write shadow rows. All six ran in this session as single-line `jq` programs (Python is refused in this runner). A Python port and unit tests sit beside them and were **not executed**.

| Stage | Computes | Ran on |
|---|---|---|
| A, leg features | last-5/10/20 hit share at the leg's own rung, traffic-light band, per-stat half-life projection, minutes shift, fair price and worst acceptable ask, wide-quote flag | 13,215 tracked NBA legs (Dec 3–25), 972 tracked legs (Dec 26), 2,773 placed legs (Dec 1–25), 307 placed legs (Dec 26), 419 Dabble legs, 720 legs for today |
| B, ladder inversion | tail-rung probability from the near-even rung (main line read as the median) for rungs with no quote | 295 tail rungs (Dec 3–25), 71 rungs (Dec 26) |
| C, ticket audit | per-ticket flag counts, the three standing-rule checks, swap requests | 193 placed tickets |
| D, scorecard | hit rate, gap to price, Brier score by venue, protection and band | Dec 26 |
| E, goalie cells | chance the No.1 NHL goalie starts | 6,352 team-games |
| F, swap finder | for each flagged leg, three green legs on other players in other games at the same or a safer price | 25 flagged legs today |

**What the numbers say.**

1. **The prototype reproduces CLA-189 exactly.** All 7,492 last-10 shares that both runs computed are equal; band counts (935 / 587 / 285), the Dabble bands (28 / 118 / 24) and the goalie Brier scores (0.2018, 0.1950) match to the last digit. Stage A also covers 5,132 legs the earlier extract could not (threes, and players missing from its window file).
2. **The red light failed its first forward day on standard legs.** CLA-189 registered a test from Dec 26. On Dec 26, 41 red legs priced 90c+ hit 95.1% against a 92.6c mid (+2.6 points); green legs hit 91.3% against 93.7c (−2.4). With threes included the Dec 3–25 red gap is also smaller than CLA-189 reported (−1.3 ± 1.1 on 459 legs), and it was already gone in the second half of December (+0.4 ± 1.4).
3. **Swapping a red leg for a green leg on another player at the same price** gained +2.9 ± 1.2 points of hit rate on Dec 3–25 (458 swaps). It was +5.8 in the first half, +0.8 in the second, and −4.2 on Dec 26. Same fading pattern.
4. **New: protected star floors, never scored on this feature before.** On placed `*PROT` YES legs asked 90–99c (Dec 21–25), green floors hit their ask (93.5% against 93.7c, 108 legs) and non-green floors missed it by 7.6 points (85.1% against 92.8c, 121 legs), with the same sign on all four slates. On the Dec 26 holdout it did not repeat (green −3.5, non-green −2.7; 92 legs). Pooled difference 5.1 ± 3.3 points. **A lead, not a rule.**
5. **Ladder inversion with dispersion fitted to quotes** landed within 1.7 points of quoted mids on Dec 26 (71 rungs), against 3.9 points at production dispersion. Usable as a fallback pricer for rungs with no quote; it does not beat a quote.
6. **Wide quotes.** Legs asked 90–99c with a bid–ask width of 8c or more hit 61.5% against a 95.5c ask (109 legs, Dec 3–25). The existing rule holds; `worst_ask = bid + 5c` is now a field.

**Recommendation.** Promote nothing. Run Stages A, C, D and F daily in shadow (log only, $0). Two forward tests are registered in section 8: CLA-189's red-light test continues (28 of 450 legs collected), and a new protected-floor test starts today.

---

## 1. Scope and standing rules

| Rule | How the prototype honours it |
|---|---|
| Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB) | Stage C sets `rule_core_sports` false and raises `OUT_OF_SCOPE_SPORT` for any other sport. Box-score features are built for NBA, the only sport with a large priced and settled 90c+ prop panel on disk; Stage E covers NHL |
| Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop | Stage C sets `rule_prot_on_yes_props` and raises `YES_PROP_NOT_PROT`. Stage F marks every YES replacement `needs_prot_twin: true`. Nothing in the prototype removes protection |
| Dabble slips are exactly 16 legs | Stage C sets `rule_dabble_16` and raises `DABBLE_NOT_16`. A flagged Dabble leg is a replacement request, never a drop |
| Exposure cap on a safer ceiling rung: switch player, not rung | Every swap request carries `rule: different_player_same_or_safer_price` and `never: tighter_rung_same_player`. Stage F only returns legs on a different player in a different game |
| True hit probability and calibration over quote EV | Every test below compares hit rate with the leg's own price and reports Brier scores. No EV ranking is used |
| Dollars | Every row carries `shadow_stake_usd: 0`. No stake change is proposed. Stage C passes the ticket's `stake_usd` through untouched |
| Research only | No SQLite file, order, RFQ, daemon, production file or git command was touched. Web access was not used |

Terms: **YES floor** = YES on "k or more". **NO ceiling** = NO on "k or more". **Mid** = average of the last pre-game bid and ask on the leg's side. **Tight** = bid–ask width of 5c or less. **Points** = percentage points. **± figures** are standard errors clustered by slate date for tracked legs and by player-slate for placed legs, unless marked "iid".

---

## 2. Data and walk-forward protocol

| Dataset | Rows | Dates | Role |
|---|---|---|---|
| NBA player box rows (`CLA-053_scripts/box_rows.jsonl`) | 7,606 player-games, 344 games | Oct 20 – Dec 25, 2026 (Nov 18–30 missing) | history for every feature |
| Tracked Kalshi NBA legs, last pre-game bid and ask, production mean and SD (`CLA-189_scripts/legs_feat.jsonl`) | 13,215 | Dec 3–25, 17 slates | replication and fitting window |
| Tracked legs, Dec 26 (`CLA-173_scripts/dec26.jsonl`, names from `research/forward_tracker/log.jsonl`) | 972 (8 games) | Dec 26 | forward day for standard legs |
| Placed NBA prop legs (`research/loss_autopsy/legs_all.jsonl`), unique by ticker, side and slate | 2,773: 2,268 standard, 505 protected | Dec 1–25; protected on Dec 21, 22, 23, 25 | first protected-floor test |
| Placed legs, Dec 26 (`CLA-175_scripts/tl.jsonl`) | 307: 133 standard, 174 protected (164 with an ask) | Dec 26 | holdout for the protected-floor lead |
| Graded Dabble NBA legs (`CLA-088_scripts/legs_u.jsonl`) | 419; 170 with ten prior games and a Dabble price | 14 dates | Dabble bands |
| NHL team-game goalie table (`CLA-110_scripts/tg.jsonl`) | 6,352 | 2024-25 to Dec 22, 2026 | Stage E |
| Today's tracker pool (`CLA-265_scripts/pool_2026-12-27_0800.jsonl`) | 720 NBA legs, 12 games, 124 players | Dec 27, 8:00 AM PT | today's shadow output |

**Information rule.** A leg's history is the player's box rows whose slate date (tip − 8 h) is strictly earlier than the leg's slate, with minutes above zero. Prices are the last quote before tip (tracked legs) or the ask at placement (placed legs).

**What was fixed before what was scored.**

- Band cut-points (Kalshi 10 / 9 / 8-or-fewer of 10; Dabble 8+ / 5–7 / 4-or-fewer) were written in CLA-189 at 02:06 today from Dec 3–25 tracked legs. They are applied unchanged to Dec 26 and to placed protected legs, a population CLA-189 could not score.
- The last-10 tilt coefficient and the ladder dispersion multiplier were fitted on Dec 3–25 and applied to Dec 26.
- The half-life table is CLA-189's last-fold choice (box scores to Dec 25). Applied to Dec 3–25 legs it is a frozen-table replication, not a fresh walk-forward; CLA-189's fold-by-fold result is quoted beside it.
- The protected-floor question was posed and tabulated on Dec 21–25 before the Dec 26 placed legs were built or read. Dec 26 tracked legs had been read by then; they are a different set of tickers.

**Limits of the data.** One December. NBA carries every leg-level test. The tracked panel holds standard tickers only; protected legs come from placed tickets, so they are the builder's own selection and are priced at the placement ask with no bid. No Dabble legs have been graded since CLA-189. Box rows stop at Dec 25.

---

## 3. Prototype logic

Files are in `research/claude_architect/reports/CLA-279_scripts/`. Each stage is one `jq` program (`stage_*.jq`), mirrored by a function in `gap_shadow.py`.

### 3.1 Stage A — leg features

Input: box rows followed by canonical leg rows `{leg_id, venue, sport, slate, g, player, stat[], thr, side, prot, ask, bid, q?, y?, carry?}`. `stat` is a list of box fields, summed (`["pts"]`, `["pts","reb","ast"]`).

```
hist      = player's rows with slate_date < leg.slate and min > 0, most recent first
value(g)  = sum of leg.stat fields in game g
win(g)    = YES: value >= thr | NO: value < thr | Dabble More: value > line | Less: value < line
lN        = wins in the latest N games / N          (N = 5, 10, 20; null with fewer than N games)

light, Kalshi : green l10 = 10/10 | yellow 9/10 | red 8/10 or fewer
light, Dabble : green l10 >= 8/10 | yellow 5-7/10 | red 4/10 or fewer
p_ref          = mid if bid and ask exist, else ask, else Dabble implied probability
light_scope    = Dabble: always | Kalshi: p_ref >= 0.90
flag_red_light = light == red and light_scope

fair_price = mid          worst_ask = bid + 0.05          flag_wide = (ask - bid) >= 0.08

w_a(h)        = 0.5 ^ (a / h)                 a = 0 for the latest game
minutes(h)    = sum(w * min) / sum(w)
rate_s(h)     = sum(w * stat_s) / sum(w * min)
proj_per_stat = sum over leg stats of rate_s(h_rate) * minutes(h_min)
                (h_rate, h_min): points (40, 3), rebounds (flat, 3), assists (flat, 2), threes (40, 3)
proj_global   = same with h = 10 for both parts       proj_flat = season means
min_short     = minutes(2)     min_flat = season mean     min_shift = min_short - min_flat
                (projections and min_shift are null with fewer than 5 games)

feature_status = no_history (0 games) | short_history (1-9) | stale_history (box store ends
                 more than one slate before the leg's slate) | ok
```

The projection and minutes fields are logged for the model-rebuild queue. No flag is derived from them: CLA-189 and CLA-058 both found that minutes and projection shifts predict box scores and add nothing once the price is known, and section 5.4 finds the same.

### 3.2 Stage B — ladder inversion (fallback pricer)

For each player-stat ladder with a tight rung whose YES-probability mid `q0` is in 0.35–0.65 (the one nearest 0.5 is the main rung `k0`):

```
alpha = production dispersion (points 0.24, rebounds 0.14, assists 0.104, threes 0.144) * m
mu    = solve  P_NB2(X >= k0; mu, alpha) = q0          (40 bisection steps on [0.05, 90])
p_inv_median(k) = P_NB2(X >= k; mu, alpha)             for every other rung k
```

The stage emits the price at six multipliers `m` (0.25, 0.4, 0.5, 0.65, 0.8, 1). **Use `m = 0.5`**, the value that minimised the squared gap to quoted tail mids on Dec 3–25 (section 5.5). Fitting `m` to quotes is a change from CLA-189, which fitted it to outcomes and found the choice unstable; quotes carry far more information per rung. The output is for rungs with no quote and for Dabble alternate lines. A rung with its own tight quote keeps the quote.

### 3.3 Stage C — ticket audit

Input: `{ticket_id, venue, slate, stake_usd, n_legs_ticket?, legs: [Stage A rows]}`. Output: counts (`n_green`, `n_yellow`, `n_red`, `n_red_flag`, `n_prot_yes`, `n_prot_nongreen_90`, `n_wide`, `n_no_history`), expected misses at `p_ref`, three rule checks, a list of swap requests and `audit_flags` drawn from `YES_PROP_NOT_PROT`, `DABBLE_NOT_16`, `OUT_OF_SCOPE_SPORT`, `PROT_FLOOR_NOT_GREEN`, `RED_LIGHT`, `WIDE_QUOTE`. `action` is always `log_only`.

### 3.4 Stage D — scorecard

Graded Stage A rows grouped by `venue | prot or std | in_scope, below_90 or over_worst_ask | light`; each cell holds legs, misses, hit rate, mean `p_ref`, gap, iid standard error, Brier of `p_ref` and Brier of raw `l10`. It also counts legs toward each registered test.

### 3.5 Stage E — NHL starting-goalie cells

Cell = second night of a back-to-back (B/S) × No.1 played the previous game (P/N) × No.1's share of starts (lo under 0.55, md under 0.70, hi). `p_n1_start = (cell starts + 5 × base) / (cell games + 5)`, updated after each date. The stage writes the current cell table (`goalie_cells_state.json`) so a slate job can look a team up.

### 3.6 Stage F — swap finder

For each leg with `flag_red_light`, or a protected floor in scope that is not green: candidates are tight green legs priced 90c+ on a **different player in a different game** with `mid ≥ p_ref` of the flagged leg, nearest price first, three returned. A YES leg is only replaced by a YES leg, and the builder must quote that leg's `*PROT` twin.

### 3.7 Daily flow

```
box   = box rows up to yesterday
legs  = normalise(builder candidates, Kalshi and Dabble)        # mapping commands in README
A     = stage_a(box, legs)            -> shadow_gap_legs_<slate>.jsonl
S     = stage_f(A)                    -> shadow_gap_swaps_<slate>.jsonl
T     = stage_c(tickets built from A) -> shadow_gap_tickets_<slate>.jsonl
B     = stage_b(A)                    -> p_inv_median for unquoted rungs (optional)
after settlement: fill y; D = stage_d(A with y) -> scorecard_<slate>.json
nothing above blocks, re-ranks or sizes a ticket
```

---

## 4. Shadow-output schemas

### 4.1 `cla279.gap_leg.v1` (41 keys, one line per candidate leg)

```json
{"schema":"cla279.gap_leg.v1","leg_id":"KXNBAPTS-26DEC27MILORL-MILTHERRO11-10:yes","venue":"kalshi",
 "sport":"nba","slate":"2026-12-27","g":"401910199","player_key":"tylerherro","stat":["pts"],"thr":10,
 "side":"yes","prot":false,"ask":0.94,"bid":0.91,"mid":0.925,"width":0.03,"p_ref":0.925,
 "fair_price":0.925,"worst_ask":0.96,"flag_wide":false,"n_prior":24,"last_game":"2026-12-25",
 "days_since_last":2,"hist_asof":"2026-12-25","hist_gap_days":1,"l5":0.8,"l10":0.8,"l20":0.9,
 "light":"red","light_scope":true,"flag_red_light":true,"min_short":31.2,"min_flat":30.1,
 "min_shift":1.1,"proj_per_stat":17.4,"proj_global":17.0,"proj_flat":16.8,
 "feature_status":"stale_history","action":"log_only","shadow_stake_usd":0,"y":null,"carry":{}}
```

The identifying fields and `l10`, `light` and the flags in this example are real (first row of today's swap file); the numeric history fields are illustrative. `carry` passes the caller's own fields through (`cp`, `mp`, injury label).

### 4.2 `cla279.gap_ticket.v1` (25 keys)

`schema, ticket_id, venue, slate, stake_usd, n_legs, n_legs_ticket, n_scored, n_green, n_yellow, n_red, n_red_flag, n_prot_yes, n_prot_nongreen_90, n_wide, n_no_history, exp_miss_ref, rule_prot_on_yes_props, rule_dabble_16, rule_core_sports, swap_requests[], audit_flags[], action, shadow_stake_usd, misses`.

Each swap request: `{leg_id, player_key, reason: "red_light" | "prot_floor_not_green", instruction: "different_player_same_or_safer_price", never: "tighter_rung_same_player"}`.

### 4.3 Other rows

- `cla279.gap_swap.v1`: `slate, leg_id, player_key, side, p_ref, light, l10, reason, candidates[{leg_id, player_key, side, mid, ask, l10, g, needs_prot_twin}], rule, never, action, shadow_stake_usd`.
- Stage B rows: `slate, base, stat, k, q, w, ev, tail, k0, q0, pmed[6]`; `p_inv_median = pmed[2]`.
- `cla279.gap_scorecard.v1`: `slates[], n_graded, cells{key: {n, misses, hit, p_ref, gap, se_iid, brier_ref, brier_l10}}, promotion_counters{}`.
- `goalie_cells_state.json`: `rows, last_date, base, by_season[], cells{key: {n, rate, p}}`.

### 4.4 Who reads what

| Consumer | Reads | Use while in shadow |
|---|---|---|
| Parlay builder | `gap_leg`: `light`, `flag_red_light`, `fair_price`, `worst_ask`, `flag_wide`, `feature_status`; `gap_swap` | log beside each chosen leg; no change to selection |
| Dabble 16-leg builder | `gap_leg` rows with `venue: dabble`: `l10`, `light` | log; if a rule is later promoted, replace the leg and keep 16 |
| Pre-bet audit | `gap_ticket`: `audit_flags`, the three `rule_*` fields, `swap_requests` | print as warnings; `YES_PROP_NOT_PROT`, `DABBLE_NOT_16` and `OUT_OF_SCOPE_SPORT` restate standing rules and can block today on the audit's own authority |
| Post-mortem | `gap_scorecard`; `gap_leg` with `y` | daily cell table and the test counters of section 8 |

---

## 5. Evidence

### 5.1 Replication of CLA-189

| Check | CLA-189 | This prototype |
|---|---|---|
| Last-10 share, legs scored by both | — | 7,492 of 7,492 equal |
| Kalshi bands on CLA-189's leg set (green / yellow / red) | 935 / 587 / 285 legs; 94.87% / 93.53% / 90.18% | identical |
| Dabble bands (green / yellow / red) | 28 / 118 / 24; 57.1% / 67.8% / 41.7% | identical |
| Goalie Brier, 2025-26 and 2026-27 | 0.2018, 0.1950 | 0.2018, 0.1950 (2024-25: 0.1986 against 0.2459 base) |
| Extra coverage | — | 5,132 more legs with a last-10 share (3,274 threes; 1,858 others) |

### 5.2 Traffic light on standard tracked legs

Tight legs, mid 0.90 or higher, ten prior games.

**Dec 3–25, threes now included (3,023 legs, 17 slates):**

| Band | Legs | Hit | Mid | Hit − mid | Brier, mid | Brier, raw last-10 |
|---|---|---|---|---|---|---|
| Green | 1,548 | 94.70% | 93.66c | +1.04 ± 0.51 | 0.0499 | 0.0530 |
| Yellow | 1,016 | 93.21% | 92.93c | +0.28 ± 0.77 | 0.0633 | 0.0643 |
| Red | 459 | 91.07% | 92.34c | −1.27 ± 1.11 | 0.0815 | 0.1053 |
| All | 3,023 | 93.65% | 93.21c | +0.44 ± 0.50 | 0.0592 | 0.0647 |

| Red legs only | Legs | Hit − mid |
|---|---|---|
| Points, rebounds, assists | 342 | −2.21 ± 1.17 |
| Threes | 117 | +1.46 ± 2.19 |
| YES floors | 159 | −1.96 ± 1.69 |
| NO ceilings | 300 | −0.91 ± 1.74 |
| Dec 3–14 | 194 | −3.59 ± 1.08 |
| Dec 15–25 | 265 | +0.42 ± 1.43 |

Threes do not share the effect, and the whole red gap sits in the first half of the month.

**Dec 26, the first registered forward day (246 legs, 8 games; iid errors):**

| Band | Legs | Misses | Hit | Mid | Hit − mid |
|---|---|---|---|---|---|
| Green | 126 | 11 | 91.27% | 93.66c | −2.39 ± 2.5 |
| Yellow | 79 | 3 | 96.20% | 92.63c | +3.57 ± 2.2 |
| Red | 41 | 2 | 95.12% | 92.56c | +2.56 ± 3.4 |
| Red, CLA-189 definition (no threes) | 28 | 2 | 92.86% | 92.71c | +0.14 ± 4.9 |
| All | 246 | 16 | 93.50% | 93.15c | +0.35 ± 1.6 |

Brier on Dec 26: mid 0.0607, raw last-10 0.0711. A one-parameter tilt, `logit(p) = logit(mid) + b × (l10 − mid)`, with `b = 0.279` fitted on 11,923 legs from Dec 3–25, scored 0.06072 against the mid's 0.06066 on the 246 legs and 0.12749 against 0.12738 on all 910 tight legs. No gain. The mid remains calibrated (+0.35 points).

One slate decides nothing, but the direction agrees with the second half of December, not the first. **Registered test status: 28 of 450 red legs, 1 of 15 slates, running gap +0.1 points.**

### 5.3 Price-matched swap: red leg against green legs on other players

For each red leg, the comparison set is every green leg on the same slate, on a different player, with a mid from equal to 1c higher. This is the standing "switch player" rule expressed as a test.

| Window | Red legs | Red hit | Swap hit | Swap − red | Mean candidates |
|---|---|---|---|---|---|
| Dec 3–14 | 193 | 88.60% | 94.37% | +5.77 ± 1.22 | 19 |
| Dec 15–25 | 265 | 92.83% | 93.64% | +0.81 ± 1.09 | 32 |
| Dec 3–25 | 458 | 91.05% | 93.94% | +2.90 ± 1.16 | 26 |
| Dec 26 | 41 | 95.12% | 90.93% | −4.19 | 25 |
| All | 499 | 91.38% | 93.70% | +2.31 ± 1.15 | 26 |

The swap set is priced 0.5c higher on average (92.85c against 92.35c), so about half a point of the gain is price. Replacement legs are always available (26 per red leg). The benefit is not stable: it would have been sold at +5.8 and delivered +0.8, then −4.2.

### 5.4 Placed legs, including protected star floors

Ask 90–99c, unique legs. No bid is on file, so the benchmark is the ask (about one point above the mid on tracked legs).

**Standard placed legs:**

| Band | Legs | Hit | Ask | Hit − ask |
|---|---|---|---|---|
| Green, Dec 1–25 | 516 | 93.60% | 93.34c | +0.27 ± 1.14 |
| Yellow, Dec 1–25 | 294 | 91.50% | 92.45c | −0.95 ± 1.72 |
| Red, Dec 1–25 | 201 | 88.06% | 92.20c | −4.14 ± 1.94 |
| Red, Dec 1–14 | 89 | 85.39% | 91.91c | −6.52 ± 3.84 |
| Red, Dec 15–25 | 112 | 90.18% | 92.43c | −2.25 ± 2.77 |
| Red, Dec 26 | 5 | 100% | 92.60c | 5 of 5 |

Placed red legs lag by more than tracked red legs, and again mostly in the first half.

**Protected YES floors (`*PROT`), the first test of this feature on them:**

| Set | Band | Legs | Misses | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|---|
| Dec 21–25 | Green | 108 | 7 | 93.52% | 93.67c | −0.15 ± 2.37 |
| Dec 21–25 | Yellow | 66 | 8 | 87.88% | 93.12c | −5.24 |
| Dec 21–25 | Red | 55 | 10 | 81.82% | 92.33c | −10.51 |
| Dec 21–25 | Not green (yellow + red) | 121 | 18 | 85.12% | 92.76c | −7.64 ± 3.28 |
| Dec 21–25 | Under ten games | 13 | 4 | 69.23% | 93.38c | −24.2 |
| Dec 26 holdout | Green | 35 | 3 | 91.43% | 94.94c | −3.51 ± 4.56 |
| Dec 26 holdout | Not green | 57 | 5 | 91.23% | 93.93c | −2.70 ± 3.71 |
| Dec 21–26 pooled | Green | 143 | 10 | 93.01% | 93.98c | −0.97 ± 2.11 |
| Dec 21–26 pooled | Not green | 178 | 23 | 87.08% | 93.13c | −6.06 ± 2.53 |

By slate, green against not green: Dec 21 −0.3 against −8.0 (52 and 52 legs); Dec 22 none against −7.6 (7); Dec 23 +0.7 against −7.5 (44 and 48); Dec 25 −2.4 against −6.6 (12 and 14); Dec 26 −3.5 against −2.7 (35 and 57).

Reading it:

- On Dec 21–25 the whole protected-floor shortfall reported by earlier briefs (about 5 points under the ask at 90–99c: 88.0% against 93.2c on 242 legs) sat in floors the player had missed at least once in ten games. Green floors were worth their ask. Difference 7.5 ± 4.0 points, z = 1.85.
- The holdout day did not show it. Pooled, the difference is 5.1 ± 3.3 points, z = 1.5. At 90–95c pooled: green −2.4 ± 3.0 (101 legs), not green −7.8 ± 3.0 (148).
- At 96c and above all 39 protected floors on Dec 21–25 hit, whatever the band, in line with the 96c result of CLA-210.
- Below 90c there is no ordering (green −5.3, yellow +2.0, red −4.9).
- By stat on Dec 21–25: points −11.1 (32 legs), assists −6.2 (47), rebounds −2.2 (105), threes −0.3 (39).

This is the only result in the brief that bears directly on protected star floors, and it is five slates of the builder's own picks. It goes to a registered forward test (section 8), not into the gate.

### 5.5 Per-stat half-life projection as a leg probability

Tight tracked legs, mid 0.90–0.985, Dec 3–25, probability `Φ(±(projection − rung + 0.5) / production SD)`.

| | NO ceilings | YES floors |
|---|---|---|
| Legs | 2,346 | 775 |
| Hit / mean mid | 93.78% / 93.44c | 92.26% / 92.48c |
| Brier, mid | **0.05816** | **0.07139** |
| Brier, production calibrated probability | 0.05810 | 0.07147 |
| Brier, flat season mean | 0.05915 | 0.07865 |
| Brier, single half-life of 10 | 0.05914 | 0.07746 |
| Brier, per-stat table | 0.05934 | 0.07624 |
| Per-stat minus single | +0.00020 ± 0.00026 | −0.00121 ± 0.00060 |
| Per-stat minus mid | +0.00118 ± 0.00075 | +0.00486 ± 0.00076 |

The frozen table repeats CLA-189's fold-by-fold result (−0.00133 ± 0.00042 on floors against a single half-life; +0.00518 against the mid). Better than one half-life on YES floors, worse than the mid everywhere. It stays a model-build input. The Dec 26 legs cannot be scored this way: the Dec 26 extract carries no production SD.

### 5.6 Ladder inversion

**Choosing the dispersion multiplier on Dec 3–25 (295 tail rungs, 16 slates), mean squared gap to the quoted tail mid:**

| Multiplier | 0.25 | 0.4 | **0.5** | 0.65 | 0.8 | 1.0 (production) |
|---|---|---|---|---|---|---|
| All tail rungs | 0.00069 | 0.00043 | **0.00041** | 0.00058 | 0.00094 | 0.00162 |
| Mean absolute gap, floors (points) | 2.12 | 1.28 | **1.02** | 1.36 | 2.17 | 3.30 |
| Mean absolute gap, ceilings (points) | 1.79 | 1.65 | 1.69 | 1.87 | 2.14 | 2.59 |

**Dec 26 with the multiplier frozen at 0.5 (71 rungs from ladders that have a tight near-even rung):**

| Rungs | n | Mean absolute gap to quote, m = 0.5 | Same at production dispersion | Brier, inversion | Brier, quote |
|---|---|---|---|---|---|
| Floors (quote 0.88+) | 12 | 1.34 points | 3.07 | 0.0722 | 0.0723 |
| Ceilings (quote 0.12 or less) | 10 | 1.67 | 4.06 | 0.0113 | 0.0096 |
| Middle rungs | 49 | 1.75 | 4.02 | 0.1937 | 0.1883 |
| All | 71 | 1.67 | 3.86 | 0.1474 | 0.1435 |

Halving the production dispersion more than halves the pricing gap, on a day the multiplier never saw. The inversion is 0.004 worse than the quote in Brier terms, so it is a stand-in for a missing quote and nothing more. CLA-189's bar is a 1.5-point gap on 500 rungs; 71 are in hand at 1.67.

### 5.7 Quote width

Tracked legs asked 90–99c, Dec 3–25:

| Bid–ask width | Legs | Hit | Ask | Mid | Hit − ask | Hit − mid |
|---|---|---|---|---|---|---|
| 1–3c | 3,533 | 92.75% | 93.32c | 92.50c | −0.56 | +0.25 ± 0.45 |
| 4–5c | 298 | 91.95% | 94.49c | 92.34c | −2.54 | −0.39 ± 1.78 |
| 6–7c | 70 | 91.43% | 94.90c | 91.71c | −3.47 | −0.28 ± 4.20 |
| 8c or more | 109 | 61.47% | 95.46c | 67.23c | −33.99 | −5.77 ± 4.46 |

Dec 26: 277 legs at 1–3c hit 93.1% against a 92.5c mid; 31 at 4–5c hit 96.8%; 6 at 6–7c hit 4 of 6; 4 at 8c or more hit 4 of 4. The mid is the fair price at every width up to 7c, and an ask more than 5c above the bid overpays by the excess. `worst_ask = bid + 5c` and `flag_wide` encode that.

### 5.8 Dabble 16-leg accuracy

170 graded NBA legs with ten prior games and a Dabble price (14 dates):

| Band | Legs | Hit | Dabble implied | Hit − implied |
|---|---|---|---|---|
| Green (8+ of 10) | 28 | 57.1% | 61.5% | −4.4 ± 9.8 |
| Yellow (5–7) | 118 | 67.8% | 57.5% | +10.3 ± 2.6 |
| Red (4 or fewer) | 24 | 41.7% | 56.8% | −15.1 ± 10.8 |

Brier: Dabble price 0.2367, raw last-10 0.2385. No Dabble leg has been graded since CLA-189, so there is no forward day. The numbers stand as before: green is no reason to add a leg, red is a lead on 24 legs. Stage A now emits the band for any Dabble candidate, and Stage C checks the slip stays at 16.

### 5.9 Ticket audit on placed tickets

193 placed tickets hold at least one scored NBA prop leg (16 slates); 64 hold protected floors. Flags raised: `YES_PROP_NOT_PROT` on 114 tickets (older tickets carried standard YES props; under today's standing rule the audit would stop them), `RED_LIGHT` on 86, `PROT_FLOOR_NOT_GREEN` on 53.

| Non-green protected floors on the ticket | Tickets | Scored legs | Expected misses at the asks | Realised | Excess |
|---|---|---|---|---|---|
| 0 | 10 | 28.5 | 4.43 | 3.70 | −0.73 |
| 1–2 | 14 | 18.2 | 2.44 | 3.07 | +0.63 |
| 3–5 | 15 | 38.5 | 3.21 | 2.87 | −0.34 |
| 6 or more | 24 | 44.0 | 3.95 | 5.79 | +1.84 |

The heaviest bucket carries the excess, the order is not monotone, and these tickets share legs, so they are not 63 independent observations. Two of the 63 had no miss among scored legs. The table shows the stage works on real tickets; it is not evidence for a ticket rule.

### 5.10 Goalie cells

| Cell (back-to-back night 2?, No.1 played last game?, share band) | Games | P(No.1 starts) |
|---|---|---|
| Second night, played last, high / mid / low share | 405 / 143 / 168 | 0.097 / 0.066 / 0.097 |
| Second night, rested, high / mid / low | 113 / 121 / 40 | 0.871 / 0.824 / 0.573 |
| Other nights, played last, high / mid / low | 2,204 / 923 / 783 | 0.664 / 0.504 / 0.334 |
| Other nights, rested, high / mid / low | 577 / 648 / 227 | 0.826 / 0.730 / 0.417 |

Walk-forward Brier 0.199 / 0.202 / 0.195 by season against 0.246 / 0.249 / 0.248 for the base rate. CLA-189 showed this moves a team's goals-against tail and not the game-total tail, and no goals-against leg is priced on disk. The table is logged for NHL legs; nothing is tested here.

---

## 6. Today's shadow output

`shadow_gap_legs_2026-12-27.jsonl`: 720 NBA legs from the 8:00 AM pool (12 games, 124 players).

| | Count |
|---|---|
| Legs priced 90c+ (all tight) | 153 |
| Green / yellow / red / under ten games | 79 / 46 / 25 / 3 |
| `flag_red_light` | 25 legs on 22 players (11 YES, 14 NO) |
| `flag_wide`, or ask above `worst_ask` | 0 |
| `feature_status` | 697 `stale_history`, 23 `short_history` |

**Stale history.** Box rows end on Dec 25 and no Dec 26 box score is on disk, so a player who played yesterday has a last-10 window one game old. Every row says so (`hist_gap_days: 1`). A production job must refresh box rows before the build; until then today's bands are approximate.

`shadow_gap_swaps_2026-12-27.jsonl`: 25 swap requests, each with three candidates. First row: Tyler Herro 10+ points YES at a 92.5c mid, 8 of the last 10; candidates Trey Murphy III 1+ threes (92.5c, 10 of 10), Stephon Castle 4+ assists (92.5c, 10 of 10), Andrew Nembhard 4+ assists (93c, 10 of 10), each in a different game and each needing its `*PROT` twin quoted. Log only.

`scorecard_2026-12-26.json` is Stage D on Dec 26 tracked and placed rows together. A leg that was both tracked and placed appears in it twice (once priced at the mid, once at the ask), so section 5 quotes the per-source tables instead.

---

## 7. Unit tests and the Python port

- `stage_a_leg_features.jq` … `stage_f_swap_finder.jq` hold the programs as executed, one line each. `jq -f` is refused in this runner, so they were run by pasting the body between single quotes.
- `tests/` holds a synthetic box fixture, canonical leg inputs covering each branch (YES at the rung, NO at the rung, Dabble More and Less on half and whole lines, a three-stat sum, short and missing history, a missing bid, a wide quote, a zero-minute game), ticket fixtures for each audit flag (unprotected YES prop, 15-leg and 16-leg Dabble slips, an out-of-scope sport), a ladder fixture, and golden outputs produced by running the stages.
- `gap_shadow.py` is a standard-library port of the stages with a small command line; `test_gap_shadow.py` asserts equality with the golden files and adds hand-computed examples. **Neither has been executed.** Run `python3 -I test_gap_shadow.py` before trusting the port; where it disagrees with a `.jq` file, the `.jq` file is the reference.
- `README.md` lists the commands, the input mappings used for each file above, and check values.

---

## 8. Promotion criteria

All tests use slates from the dates given, with cut-points and thresholds as written in section 3. No stake changes at any stage; a promoted rule changes which leg is chosen, at the same dollar stake.

| Item | Status today | Promote when | Drop when |
|---|---|---|---|
| **Protected floor not green → switch to another player's green protected floor** (new; registered here, from Dec 27) | Dec 21–26: 5.1 ± 3.3 points | 300+ new green and 400+ new non-green `*PROT` YES legs asked 90–95c on 12+ slates; green minus non-green in (hit − ask) of at least 4 points with player-slate z ≥ 2.5 on the new legs alone; positive in both halves of the new sample | Same sample with a difference under 2 points |
| Kalshi red light on standard legs (CLA-189's test, from Dec 26) | 28 of 450 legs, +0.1 | Unchanged from CLA-189: 450+ new red legs on 15+ slates at hit − mid ≤ −1.5; pooled z ≤ −2.5; both halves negative | 450 new red legs above −0.5. Early stop: 150 new red legs at or above +1.0 |
| Dabble red light | 24 legs, −15 ± 11; none new | 100+ new red legs at hit − implied ≤ −8 points, z ≤ −2 | 100 new red legs above −3 |
| Ladder inversion as fallback pricer (m = 0.5) | 71 of 500 rungs, gap 1.67 | 500+ rungs after Dec 25 with mean absolute gap ≤ 1.5 points and Brier within 0.0005 of the quote on rungs that have one | Gap above 2.5 points |
| `worst_ask = bid + 5c` shown on the audit line | holds on 477 legs wider than 3c | Already an existing rule; display only | — |
| Per-stat half-lives in the production projection | replicated | CLA-189's bar: paired Brier ≤ −0.0005, z ≤ −2 on YES floors over 20+ slates, and no worse than min(model, mid) | No gain after 30 slates |
| Goalie cells | logged | A priced goals-against leg class exists and 200+ legs under 30% hit 3+ points under their mid | — |

Sample size for the first row: one protected floor near 90% has a standard deviation of about 0.30, so a 5-point difference between two groups of 350 has a standard error near 2.4 points after a modest clustering allowance. At roughly 60–90 protected floors per slate, the sample takes about two weeks.

If the protected-floor rule is ever promoted, the action is: keep Protected Picks on, keep `*PROT`, keep the ticket's dollar stake, and replace the leg with a green protected floor on a different player at the same or a higher ask. Never a tighter rung on the same player. Floors at 96c or above are left alone.

---

## 9. What this means for the six priority areas

| Area | Result |
|---|---|
| Protected star floors | First direct evidence: on Dec 21–25 non-green floors carried the whole shortfall (−7.6 against −0.2); Dec 26 did not repeat; pooled 5.1 ± 3.3. Forward test registered. Floors at 96c+ went 39 of 39 |
| Right-tail breakouts (NO ceilings) | Nothing to act on. Red NO ceilings −0.9 ± 1.7 on Dec 3–25 and 25 of 26 on Dec 26. The half-life projection is worse than the mid on ceilings |
| Tail-total and spread boosters | Untouched by this topic. Goalie cells do not move the game-total tail (CLA-189) |
| Dabble 16-leg accuracy | Bands emitted for every Dabble leg; evidence unchanged (red 42% against 57% implied on 24 legs). The audit enforces 16 |
| Combo multiplier efficiency | `fair_price` and `worst_ask` give the builder the price at which a leg stops being worth its place: legs over the 5c bound overpaid by 2.5 to 34 points. No feature here earns a leg a better price-to-probability ratio than its mid |
| Pre-bet and post-mortem audit | Working ticket audit with three standing-rule checks and three shadow flags; daily scorecard with test counters; swap file that names concrete replacements |

---

## 10. Limitations

- One month, one sport for leg-level work. Every forward statement rests on a single slate (Dec 26: 8 games, 246 tight 90c+ tracked legs, 92 protected floors).
- Protected legs are placed legs: chosen by the builder, priced at the placement ask, with no bid and no tip time on file. Selection could produce the Dec 21–25 pattern on its own. Some placements may have been made after tip; the ledger does not let me exclude them.
- Player matching is by letters-only full name. 41 standard and 16 protected placed legs found no history, and 138 ledger rows needed the player name rebuilt from the ticker.
- Box rows skip Nov 18–30 and stop at Dec 25. "Last ten games" skips the missing stretch, and today's output is one slate stale.
- Standard errors on five or fewer slates are indicative only. The protected-floor errors are clustered by player-slate, which ignores slate-wide shocks.
- The half-life table was chosen on box scores that include Dec 3–25; section 5.5 is a replication, not new out-of-sample evidence.
- The ladder test needs a tight near-even rung, which only 71 Dec 26 rungs had; the tracker follows high-probability rungs.
- NFL, NCAAF, NCAAB and MLB props, and NHL props beyond the goalie table, are not covered. The leg schema is sport-neutral (a list of box fields), but no box table was built for them here.
- The scorecard file for Dec 26 double-counts legs that were both tracked and placed.
- The Python port and its tests have not been run. External claims in the audit note were not re-checked (no web access).

---

## 11. Files

All under `research/claude_architect/reports/CLA-279_scripts/`.

| File | Content |
|---|---|
| `stage_a_leg_features.jq` … `stage_f_swap_finder.jq` | the six stage programs as executed |
| `gap_shadow.py`, `test_gap_shadow.py` | Python port and unit tests (not executed) |
| `tests/` | fixtures and golden outputs |
| `in_trk.jsonl`, `in_d26.jsonl`, `in_placed.jsonl`, `in_tl26.jsonl`, `in_dabble.jsonl`, `in_d27.jsonl` | canonical leg inputs (13,215 / 972 / 2,773 / 307 / 419 / 720 rows) |
| `out_trk.jsonl`, `out_d26.jsonl`, `out_placed.jsonl`, `out_tl26.jsonl`, `out_dabble.jsonl` | graded Stage A rows for the same sets |
| `shadow_gap_legs_2026-12-27.jsonl`, `shadow_gap_swaps_2026-12-27.jsonl` | today's shadow rows and swap requests |
| `shadow_gap_tickets_placed_replay.jsonl` | Stage C on 193 placed tickets |
| `inv_d26.jsonl` | Stage B on Dec 26 ladders |
| `scorecard_2026-12-26.json` | Stage D on Dec 26 |
| `goalie_cells_state.json` | Stage E cell table to Dec 22 |
| `names26.jsonl` | ticker-to-player map for Dec 26 |
| `README.md` | commands, input mappings, check values |
