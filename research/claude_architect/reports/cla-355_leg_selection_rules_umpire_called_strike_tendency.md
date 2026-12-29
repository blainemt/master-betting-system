# CLA-355: Leg-selection rules for umpire called-strike tendency (catalog item MLB-06)

Claude Architect, Worker 5. Written December 27, 2026, about 8:00 PM PT. Research and spec only: nothing here changes live code, places a bet or touches a protected database.

## 0. Verdict

**The umpire called-strike index does not select, veto, re-rung, re-price or size any leg.** It runs as a shadow tag on every MLB leg and as a post-mortem field, and nothing more. This is the sixth test of catalog item MLB-06 (after CLA-095, 170, 199, 216 and 260), and the first one built on the leg classes we actually bet: one row per starter on real 2026 Kalshi strikeout floors and ceilings at 90c and above. It agrees with the earlier five.

| Question | Answer | Evidence (2026 Kalshi legs; standard errors clustered by date) |
|---|---|---|
| Do pitcher-zone umpires (P tier) lift YES strikeout floors? | Points the right way, but not significant | Safest floor at a 90c+ ask: P minus H = +1.54 points (SE 1.37), slope +0.87 points per SD (SE 0.55, t 1.6) |
| Should hitter-zone umpires (H1, z ≤ −1) veto floors? | No | H1 floors miss the mid by −1.58 points (SE 1.63). A veto removes 30% of supply, and month-ahead fitted shifts make Brier worse |
| Does the index beat the Kalshi mid out of sample? | No, in any leg class | Month-ahead fitted shift: Brier worse on all five classes (floors +0.46e-4, SE 1.75e-4; ceilings +1.51e-4, SE 0.92e-4) |
| Should Dabble side picks follow the umpire? | No | Umpire-favoured side hit 50.45% against a 49.99% mid (4,012 sides). The higher-mid side is the better pick |
| Is an umpire-based same-game or exposure cap needed? | No | Opposing starters' floors are independent (correlation +0.016). In extreme-umpire games the correlation is negative (−0.073), the opposite of a shared umpire factor |
| Tail-total and run-line boosters (NO Over)? | No | CLA-216: 0 of 16 out-of-sample umpire vetoes passed, and both tails moved the same way (not a mean shift) |
| Is there a per-umpire effect at all? | Not detectable | Heterogeneity across 83 umpires z 0.60. The 95% upper bound on the SD of per-umpire hit − mid is 3.4 points on floors and 2.1 on ceilings |

Two practical facts outweigh any umpire signal:

1. **No Kalshi MLB strikeout leg can be placed today.** `fast_parlay_placer.py:62-75` knows only `KXMLBTOTAL`, `KXMLBTEAMTOTAL`, `KXMLBSPREAD` and `KXMLBGAME`. No Protected MLB player series exists in the repo, and the standing orders require `*PROT` on every YES player prop. So every strikeout YES leg below is shadow-only on Kalshi. On Dabble, strikeout legs are allowed under the generic Dabble rules.
2. **MLB is out of season.** The 2027 regular season opens in late March, so these rules lie dormant until then. Every 2026 leg has now been used by at least four briefs (CLA-260, 350, 351, this one), so 2026 is spent as evidence. **2027 is the untouched holdout.**

One unexplained lead is logged, not acted on. Floors in games where our backfill has **no plate-umpire assignment** hit 96.5% against a 91.4% mid (115 legs, +5.1 points, z 3.3). This is not significant after counting about 130 cells, it has no umpire mechanism, and "missing in the backfill" cannot be observed before a bet. Section 4.8 covers it.

## 1. Scope and standing rules applied

- **Sport.** Plate-umpire called-strike tendency exists only in MLB. For the other five core sports (NBA, NFL, NHL, NCAAB, NCAAF), officiating briefs are separate and already written: CLA-148/156/238/246 (referee crew whistle, null), CLA-341 (NHL officiating leg rules), CLA-344 (NCAAB foul matchups). This brief adds no rule for those sports and does not extend MLB-06 to them. No soccer, tennis, UFC or other sports.
- **Kalshi.** Every parlay keeps Protected Picks on. `*PROT` is mandatory on every YES player prop, so MLB strikeout YES legs (no `*PROT` series) cannot be on a live ticket. There are no player NO ceiling traps. If a safer rung is at its exposure cap, switch to a different player rather than taking a tighter rung (lint code `MLB06_TIGHTER_RUNG_AFTER_CAP`).
- **Dabble.** Exactly 16 legs (lint code `MLB06_DABBLE_LEGS_NE_16`). On Dabble, Blaine places the slip himself.
- **Priority.** True leg hit probability and calibration come before quote EV. The leg probability is the Kalshi mid (CLA-184, 204, 273, 274), and nothing here moves it.
- **Stakes in dollars.** The examples use a $5 ticket, the placer default. Blaine sets real stakes.

## 2. Data, provenance and leakage controls

**Sources.** All are jq-readable files under `research/claude_architect/reports/`. No SQLite database was opened.

| File | What it holds | Used for |
|---|---|---|
| `CLA-351_scripts/starters351.jsonl` | 4,423 starter-game rows for 2026. Each row has the safest and tightest strikeout floor, the safest and tightest NO ceiling, pre-game ask and mid, and the settled result. There is one row per starter, so nested rungs are never double counted | Leg outcomes and prices |
| `CLA-289_scripts/replay2026_games.jsonl` | 2,375 games of 2026. Each has the plate-umpire id (`hp_id`, from the final box backfill), prior plate games (`games_prior`) and `csae_z`: shrunk called strikes above expected per game, z-scored across qualified umpires, **frozen at the 2025-12-31 seed state** | Umpire index |
| `CLA-355_scripts/st355.jsonl` | The join of the two files above (4,423 rows) with `hp`, `z`, `gpr` and `tier` | All leg-class cells |
| `CLA-355_scripts/q50_355.jsonl` | 4,413 mid-band (35–70c) strikeout quotes, one per starter, with umpire z | Dabble-style side picks |

**Provenance of the join.** An earlier attempt of this brief, launched at 6:43 PM PT, built `st355.jsonl`, `q50_355.jsonl` and `res_a/c/d`. Then its session ended before it wrote any report or method notes. I reconstructed its definitions and checked them against the sources:

- `z` equals CLA-289 `csae_z` on all 4,020 rated rows.
- `hp` matches `hp_id` on all 4,423 rows.
- P means z ≥ +0.4307 and H means z ≤ −0.4307 (normal tercile cuts); N lies between them.
- U0 means no assignment in the backfill (135 games). U1 means an unqualified umpire with 3–6 prior games. X means no game row (6 starters).
- P1 means z ≥ 1, H1 means z ≤ −1, and "extreme games" means |z| ≥ 1.

I then re-ran the leg-class cells with an independent program (`res_v1_cells_wf.jsonl`). Every overlapping figure matches to four decimals. U in my tables is U0 + U1 (173 floors). The earlier file's 176 also counted X.

**Leakage controls.**

- The umpire index uses only 2023–2025 games, because the state is frozen at the 2025-12-31 seed. No 2026 outcome enters any 2026 tag. The cost is staleness: the index is never refreshed in season, and 2026 is the first season of the challenge system, so a frozen pre-challenge index may overstate the zone effects.
- Plate-umpire assignments come from a final backfill (`assign_src = final_backfill`, flag `NO_CLOCK`). The replay assumes the assignment was public before the bet, and no file records posting times. This is the only look-ahead assumption, and it can only flatter the index. Even with it, the index is null.
- Prices are the last pre-game ask and mid carried in `starters351.jsonl` (CLA-351 build).
- Nothing from December 27, 2026 onward was opened. MLB had no games then.

**Test count.** I examined about 130 cells: 7 leg classes × 11 cells, the walk-forward, the unrated breakdown, side picks, dependence and ticket replays. With a two-sided 0.05 family-wise bar, a cell needs |z| ≥ 3.6. None reaches it.

## 3. Feature definitions (exact)

| Field | Definition |
|---|---|
| `ump_id` | MLB person id of the plate umpire for `game_pk`. Taken only from a pre-game source with a `hp_first_seen_utc` timestamp. The backfill is used for replay only |
| `ump_csae_z` | CLA-289 stage B: called strikes above expected per plate game, shrunk toward 0 by prior plate games, z-scored over qualified umpires in the same as-of state. Positive means more called strikes than the league zone (pitcher-friendly) |
| `ump_games_prior` | Plate games in the as-of state |
| `ump_tier` | `U0` if `ump_id` is missing. `U1` if `ump_csae_z` is missing or `ump_games_prior` < 20. Otherwise `P` if z ≥ 0.4307, `H` if z ≤ −0.4307, else `N` |
| `ump_ext` | `P1` if tier P and z ≥ 1; `H1` if tier H and z ≤ −1; else null |
| `ump_favours_leg` | (+1 for P, −1 for H, 0 otherwise) × (leg sign). Leg sign is +1 for a strikeout YES, −1 for a strikeout NO, +1 for a total or team-total NO Over, −1 for Over YES, and 0 for spreads and moneylines |
| `assignment_public_prebet` | `hp_first_seen_utc` < `first_pitch_utc` (null if either is missing) |
| Mechanism size | One SD of umpire ≈ 0.04–0.08 strikeouts per starter. That is 0.15–0.5 point on a 2+ floor and about 0.2 point on a NO Over close + 6.5 total (CLA-095, CLA-170) |

## 4. Results

### 4.1 Floors and ceilings by umpire tier (one leg per starter)

Gap means hit − mid in points. SE is clustered by date.

**Safest YES strikeout floor, ask ≥ 90c** (2,037 legs, 179 dates; overall hit 92.05% against a 91.48% mid and 92.65% ask; Brier 0.0730 for both mid and ask)

| Tier | Legs | Hit | Mid | Gap (SE) | Brier (mid) |
|---|---|---|---|---|---|
| H | 612 | 90.85 | 91.43 | −0.58 (1.10) | 0.0831 |
| N | 596 | 91.95 | 91.50 | +0.45 (1.07) | 0.0739 |
| P | 653 | 92.50 | 91.54 | +0.96 (1.01) | 0.0693 |
| U (U0 + U1) | 173 | 95.38 | 91.36 | +4.01 (1.46) | 0.0443 |
| H1 (z ≤ −1) | 343 | 89.80 | 91.38 | −1.58 (1.63) | 0.0921 |
| P1 (z ≥ 1) | 271 | 94.46 | 91.55 | +2.91 (1.37) | 0.0535 |

P − H = +1.54 points (SE 1.37). It is positive in both half-seasons (+1.23 and +1.77). The slope on z is +0.87 points per SD (SE 0.55, t 1.58), against a mechanism prediction of 0.15–0.5 per SD. The observed gap is 3 to 10 times what the mechanism allows, which points to noise rather than signal.

**Tighter cuts of the same floors**

| Class | Legs | Hit − mid overall | H | P | H1 | P1 | Slope per SD (SE) |
|---|---|---|---|---|---|---|---|
| Ask ≥ 93c | 1,002 | +0.09 (0.81) | −1.51 (1.58) | +0.75 (1.26) | −3.66 (2.49) | +0.58 (2.01) | +1.43 (0.81) |
| Ask ≥ 96c | 184 | +0.61 (1.47) | −1.92 (3.14) | −0.75 (2.93) | −0.80 (4.21) | +1.91 (3.54) | +0.43 (1.53) |
| Mid ≥ 90c | 1,246 | +0.42 (0.71) | −0.93 (1.40) | +0.91 (1.33) | −3.33 (2.29) | +0.84 (2.12) | +1.03 (0.81) |

At 96c+, P − H flips sign between half-seasons (+3.43, then −2.35).

**Safest NO strikeout ceiling, NO ask ≥ 90c** (3,944 legs; 93.33% against a 94.00% mid and 95.01% ask)

| Tier | Legs | Gap (SE) |
|---|---|---|
| H | 1,199 | −0.36 (0.74) |
| N | 1,195 | −0.47 (0.64) |
| P | 1,182 | −1.01 (0.70) |
| U | 364 | −1.03 (1.27) |
| H1 | 646 | −0.83 (0.99) |
| P1 | 472 | −0.31 (1.19) |

P − H = −0.65 (SE 1.05). The sign is the one the mechanism expects (more called strikes hurt NO ceilings), but the size is a third of an SE per tier. The tightest NO ceiling at 90c+ (3,944 legs) runs −0.99 points against the mid in every tier (−0.84 to −1.40), so the shortfall is a ceiling problem, not an umpire problem. This matches the standing ban on player NO ceiling traps.

**Mid-band strikeout quotes, 35–70c** (4,413 legs, one per starter): hit − mid −0.18 (SE 0.75). P − H +1.10 (SE 1.91), with opposite signs by half-season (−1.27, +3.71).

### 4.2 Calibration of the mid by bucket (floors at ask ≥ 90c; safest NO ceilings at 90c+)

| Mid bucket | Floor legs | Floor hit | Floor mid | Ceiling legs | Ceiling hit | Ceiling NO mid | Ceiling NO ask |
|---|---|---|---|---|---|---|---|
| < 90 | 422 | 89.10 | 89.03 | 136 | 91.18 | 89.05 | 90.19 |
| 90–92 | 810 | 92.84 | 90.97 | 539 | 89.42 | 91.03 | 91.85 |
| 92–94 | 571 | 91.77 | 92.75 | 971 | 93.72 | 92.97 | 93.86 |
| 94–96 | 223 | 95.07 | 94.46 | 1,534 | 93.81 | 94.76 | 95.73 |
| 96+ | 11 | 100 | 96.41 | 764 | 95.03 | 96.77 | 98.11 |

Floors are calibrated to the mid within about 2 points in every bucket with real sample. NO ceilings priced at 96c+ hit 95.0%, which is 3.1 points under the ask. Neither pattern depends on the umpire.

### 4.3 Walk-forward: does a fitted umpire shift beat the mid?

For each month M from May to September 2026, I fit b = Σ(hit − mid)·z / Σz² on rated legs before M, then applied p = clip(mid + b·z, 0.01, 0.995) to the legs in M. ΔBrier is the shifted forecast minus the mid; positive means worse.

| Class | Test legs | Mean fitted b (per SD) | ΔBrier × 1e4 (SE) | Months worse |
|---|---|---|---|---|
| Floor, ask ≥ 90c | 1,850 | +0.0146 | +0.46 (1.75) | 4 of 6 |
| Floor, ask ≥ 93c | 919 | +0.0171 | +2.30 (2.66) | 3 of 6 |
| Floor, ask ≥ 96c | 154 | +0.0139 | +2.14 (5.70) | 2 of 5 |
| Safest NO ceiling, 90c+ | 3,515 | +0.0064 | +1.51 (0.92) | 5 of 6 |
| Tightest NO ceiling, 90c+ | 3,515 | +0.0090 | +1.88 (1.15) | 2 of 6 |

The fitted shift is worse than the mid on all five classes. On ceilings, the fitted b even has the wrong mechanism sign (positive means pitcher-zone umpires help NO ceilings).

### 4.4 Dabble-style side picks on mid-band quotes

| Rule | Sides | Hit | Mid | Gap (SE) |
|---|---|---|---|---|
| Take the umpire-favoured side (YES if z > 0) | 4,012 | 50.45 | 49.99 | +0.46 (0.78) |
| Same, extreme umpires only (\|z\| ≥ 1) | 1,247 | 50.84 | 49.92 | +0.92 (1.33) |
| Take the higher-mid side | 4,012 | 54.96 | 55.10 | −0.14 (0.73) |

The umpire side agrees with the higher-mid side on only 1,987 of 4,012 contracts (49.5%), which is a coin flip. Every umpire pick that overrides the price gives up about 5 points of hit probability per leg (50.5% against 55.0%). CLA-260 found the same on 7,128 two-sided contracts: 49.99% for the umpire-favoured side against 58.12% for the higher-mid side.

### 4.5 Dependence and per-umpire heterogeneity

**Opposing starters' floor pairs, ask ≥ 90c.** "Exp." is the count expected under independence at the mids.

| Pair set | Pairs | Residual correlation | z | Both missed (exp.) |
|---|---|---|---|---|
| All | 523 | +0.016 | 0.35 | 4 (3.7) |
| Extreme-umpire games (\|z\| ≥ 1) | 163 | −0.073 | −2.24 | 0 (1.2) |
| P-tier games | 179 | +0.054 | 0.57 | 2 (1.2) |
| H-tier games | 156 | +0.009 | 0.11 | 1 (1.1) |

**Opposing starters' safest NO ceiling pairs, 90c+**

| Pair set | Pairs | Residual correlation | z | Both missed (exp.) |
|---|---|---|---|---|
| All | 1,665 | −0.040 | −2.18 | 3 (6.1) |
| Extreme-umpire games | 472 | −0.005 | −0.11 | 2 (1.7) |
| H-tier games | 523 | −0.073 | −3.60 | 0 (1.9) |

A shared umpire factor would make same-game legs **positively** correlated, most of all in extreme-umpire games. The data show zero or negative correlation. So the umpire creates no dependence, and the existing per-game caps are enough.

**Per-umpire random effect** (moment estimator on hit − mid):

| Class | Umpires | Legs | Median legs per umpire | Heterogeneity z | 95% upper bound on SD |
|---|---|---|---|---|---|
| Floors | 83 | 1,919 | 23 | 0.60 | 3.4 points |
| Ceilings | 84 | 3,714 | 46 | 0.67 | 2.1 points |
| Mid band | 84 | 4,160 | 51 | −0.41 | 3.1 points |

No umpire-level "list" (avoid umpire X, seek umpire Y) is supported. One umpire-season gives about 23 floors at 90c+, and resolving a 2-point umpire effect at z 2 would need about 10 such seasons for that one umpire.

### 4.6 Veto capacity and ticket replays (eligible = safest floor with mid ≥ 90c; 1,246 legs, 184 slates)

| Policy | Legs kept | Hit | Mid | Gap | Median eligible per slate | Slates with 4+ | Slates with 0 |
|---|---|---|---|---|---|---|---|
| No umpire rule | 1,246 | 92.46 | 92.04 | +0.42 | 7 | 126 | 19 |
| Veto H | 878 | 93.05 | 92.07 | +0.98 | 5 | 109 | 24 |
| Veto H and U | 764 | 92.41 | 92.11 | +0.29 | 4 | 102 | n/a |
| P only | 391 | 93.09 | 92.19 | +0.91 | 2 | 40 | n/a |

The H veto looks like +0.56 points per kept leg, but that is in-sample, it is the same season CLA-260/350/351 already used, and the month-ahead version (section 4.3) loses. It also costs 17 four-leg slates and 30% of supply.

**Top-k block per slate.** Ranking is by mid; ties are broken by the safer rung.

| Rule | Slates | All legs hit | Product of mids | Mean leg mid |
|---|---|---|---|---|
| Top 4, neutral | 126 | 72.2% | 75.1% | 93.08 |
| Top 4, umpire as tie-break toward P | 126 | 73.0% | 75.1% | 93.08 |
| Top 4, umpire as tie-break toward H | 126 | 73.8% | 75.1% | 93.08 |
| Top 4, umpire first (P), then mid | 126 | 74.6% | 72.1% | 92.14 |
| Top 4, umpire first (H), then mid | 126 | 69.0% | 71.7% | 92.02 |
| Top 2, neutral | 156 | 86.5% | 87.3% | 93.45 |
| Top 2, umpire first (P) | 156 | 84.6% | 85.1% | 92.22 |
| Top 2, umpire first (H) | 156 | 81.4% | 84.8% | 92.06 |

With 126 slates, the SE of an all-hit rate is about 4 points, so no row differs from the neutral rule. Both tie-break directions beat neutral by similar amounts, which is the signature of noise. Ranking by umpire first gives up about 1 point of mid per leg (92.14 against 93.08), and 3 points of product-of-mids on a four-leg block. The tie at the fourth cut occurs on 42 of 126 slates, so state the tie-break whenever a block is replayed (CLA-351 trap).

### 4.7 Game totals, run lines and tail-total boosters

I did not re-test these here, because there is no 2026 Kalshi total quote panel with an umpire join on disk and 2023–2025 is already spent. The record:

- CLA-170: totals minus close moved −0.39 runs per index unit (z −2.5, pre-2026 only), and the result fails correction over 52 tests.
- CLA-216 (FBQ-801): 0 of 16 out-of-sample umpire vetoes passed on tail-total, team-total and run-line cells. On the only 90%+ cell (under at close + 6.5, 91.7%), the veto moved the realised hit rate by −0.09 point while discarding 27% of games.
- Low-index umpire games hit **both** the under tail (+1.68, SE 0.98) and the over floor (+1.93, SE 0.96). A run mean shift would need opposite signs.

Rule: the umpire never enters a total, team-total, spread or moneyline leg decision. For NO Over boosters, use the CLA-352 distance thresholds (close + 7/8/9 for 92/94.5/96%) and the CLA-121 tail-total parity model.

### 4.8 The unrated-umpire anomaly (logged lead, not a rule)

| Cell | Legs | Hit | Mid | Gap (SE) |
|---|---|---|---|---|
| U0 floors (no assignment in backfill), ask ≥ 90c | 115 (82 games) | 96.52 | 91.43 | +5.09 (1.56) |
| ↳ first half (to June 30) | 56 | 94.64 | 91.36 | +3.29 (2.61) |
| ↳ second half | 59 | 98.31 | 91.51 | +6.80 (1.66) |
| U0 NO ceilings, 90c+ | 226 | 94.25 | 93.97 | +0.28 (1.51) |
| U1 floors (unqualified umpire, 3–6 prior games) | 58 | 93.10 | 91.22 | +1.89 (3.23) |
| Floors with umpires on fewer than 40 prior games (U1 plus rated umpires with 29–39) | 101 | 90.10 | 91.36 | −1.26 (2.95) |

The surplus is confined to the missing-assignment flag. It does not appear in new or low-experience umpires (the 43 rated legs with 29–39 prior games hit about 86%), and it does not appear on ceilings. That points to whatever makes a game's officials missing from our backfill source, not to any umpire zone. With about 130 cells examined, z 3.3 does not clear the family-wise bar (3.6). It also cannot be a pre-bet feature, since "missing in the final backfill" is not knowable before first pitch.

Logged as lead **L355-U0**. In 2027, record `NO_ASSIGNMENT` on every pre-game tag and re-check at season end. Separately, a data task (not a betting task) should identify which feed gap produces it.

## 5. Leg-selection rules (MLB-06)

### 5.1 Inclusion thresholds

- **R1. The umpire is not an inclusion criterion.** Eligibility for any MLB leg is decided by price, the existing class rules and supply alone. From CLA-350, CLA-351 and CLA-352:
  - strikeout floors: mid ≥ 0.90, width ≤ 3c (`((ask - bid) * 100 | round) <= 3`), lowest listed rung;
  - NO Over totals: close + 7/8/9 for 92/94.5/96%.
  
  The umpire tag never moves a leg across any threshold.
- **R2. The leg probability is the mid**, with `p_shift = 0` for the umpire term. Lint code `MLB06_UMP_PROB_SHIFT` blocks any non-zero umpire shift.
- **R3. Kalshi strikeout legs** stay off live tickets until a Protected MLB strikeout series exists and Blaine approves it. Lint codes `MLB06_NO_KALSHI_K_SERIES` and `MLB06_PLAIN_YES` enforce this.

### 5.2 Vetoes

- **R4. No umpire veto** on any class: floors, ceilings, totals, team totals, spreads or moneylines. Lint code `MLB06_UMP_GATE` blocks a leg whose `ump_action` is anything other than `log` or `none`.
- **R5. Veto classes that are already standing apply regardless of umpire.** These are player NO ceilings (`MLB06_PLAYER_NO_CEILING`), nested rungs on the same starter (`MLB06_NESTED_RUNG`), and tighter rungs taken after the safer rung is capped (`MLB06_TIGHTER_RUNG_AFTER_CAP`: switch players instead).

### 5.3 Exposure caps

- **R6. No umpire-specific cap.** A plate umpire covers exactly one game, so a per-umpire cap is the per-game cap. Keep CLA-351's ledger (`CLA-351_scripts/stage_x_exposure.jq`): starter at most 30% and game at most 40% of a wave's dollars.
- **R7. No umpire-tier diversification requirement.** A wave does not need to spread its MLB legs across P/N/H games. On the 2026-09-25 example (section 6.1), forcing diversification would have swapped a 95.5c leg for a 92.5c leg.

### 5.4 Independence

- **R8. Opposing starters' floors may share a ticket.** Their correlation is +0.016 overall and −0.073 in extreme-umpire games. Do not add an umpire-based same-game penalty.
- **R9. A starter's floor is still a script leg.** It is not independent of its own game's winner and totals (CLA-350: after a missed floor, that starter's team won 36.7% against 51.9%). Lint code `MLB02_SAME_GAME_OTHER` from CLA-351 keeps warning on a floor plus a game leg from the same game. The umpire adds nothing to that warning.

### 5.5 By product

| Product | Umpire rule |
|---|---|
| Kalshi 100x / 250x / 500x / 1000x ladders | No effect on leg choice, rung or count. MLB contributes only game-level legs on Kalshi (total, team total, spread, game), and the umpire is barred from all of them (R4) |
| Protected star floors | Not applicable to MLB today (no `*PROT` strikeout series). When one exists, R1–R4 still hold: price first, and the umpire is a log field |
| Right-tail breakouts (strikeout ceilings) | Shadow only. The 90c+ NO ceilings are a banned trap class anyway, and mid-band YES ceilings show no umpire effect (section 4.1) |
| Independent extreme tail-total and spread boosters | The umpire never vetoes or re-rungs a booster. Use the CLA-352 thresholds |
| Dabble 16-leg slips | Pick the side by price (higher mid), never by umpire (section 4.4). Exactly 16 legs. Strikeout legs from opposing starters may both appear (R8) |
| Combo multiplier efficiency | Any umpire-driven swap that lowers the mid lowers the ticket's hit probability by the ratio of mids (section 6.3) |
| Pre-bet audit | Each MLB leg carries an `ump_tag` row; the lint blocks the codes above |
| Post-mortem | Missed legs get `ump_tier` and `ump_ext` attached, for the season-end review only (section 8) |

## 6. Worked examples

### 6.1 Real 2026 slate: September 25, 2026 (nine eligible floors, mid ≥ 0.90)

Shadow tags are from `stage_u_ump_tag.jq` (`shadow_tags_20260925.jsonl`). Leg keys in the fixture are synthetic (game + pitcher + rung), not Kalshi tickers.

| Starter id | Rung | Mid | Ask | Umpire z | Tier | Favours leg | Result |
|---|---|---|---|---|---|---|---|
| 696149 | 2+ | 0.955 | 0.97 | n/a | U0 | 0 | hit |
| 642547 | 2+ | 0.925 | 0.93 | +0.52 | P | +1 | hit |
| 650911 | 3+ | 0.925 | 0.94 | +0.52 | P | +1 | hit |
| 680732 | 3+ | 0.925 | 0.94 | +0.18 | N | 0 | hit |
| 669373 | 4+ | 0.925 | 0.94 | +0.50 | P | +1 | hit |
| 667755 | 3+ | 0.920 | 0.94 | −1.36 | H (H1) | −1 | **miss** |
| 668909 | 4+ | 0.920 | 0.93 | −0.20 | N | 0 | hit |
| 686613 | 3+ | 0.920 | 0.93 | −0.38 | N | 0 | hit |
| 702070 | 2+ | 0.910 | 0.92 | −0.20 | N | 0 | hit |

How each rule builds a four-leg block (shadow, Dabble-style; not placeable on Kalshi):

| Rule | Legs | Product of mids | Product of asks | Result |
|---|---|---|---|---|
| **Neutral (R1)**: mid, then safer rung, then id | 696149, 642547, 650911, 680732 | 0.7558 | 0.7971 | all hit |
| H veto | same four | 0.7558 | 0.7971 | all hit |
| Umpire first (z descending), then mid | 642547, 650911, 669373, 680732 | 0.7321 | 0.7724 | all hit |

What this slate shows:

- The H1 leg that missed (667755) was already outside the neutral top four on price, so the veto changed nothing.
- Umpire-first ranking dropped the best-priced leg (95.5c, U0) for a 4+ rung at 92.5c, cutting the block's fair probability from 75.6% to 73.2%.
- 642547 and 650911 are opposing starters in game 823409. R8 allows both.
- The post-mortem records the 667755 miss with `ump_ext = H1`. One miss in an H1 game is the expected rate: H1 floors hit 89.8% against a 91.4% mid.

### 6.2 Lint on seven fixture tickets (`fixture_tickets.jsonl` → `golden_lint355.jsonl`)

| Ticket | What it does | Verdict | Codes |
|---|---|---|---|
| T1 | Kalshi ticket with a plain YES strikeout floor | BLOCK | `MLB06_NO_KALSHI_K_SERIES`, `MLB06_PLAIN_YES` |
| T2 | Kalshi NO Over 12.5 kept because an H1 umpire "passed" a veto | BLOCK | `MLB06_UMP_GATE` |
| T3 | Dabble 16 legs; one strikeout leg priced at mid + 2c for a P1 umpire | BLOCK | `MLB06_UMP_PROB_SHIFT` |
| T4 | Dabble slip with 15 legs | BLOCK | `MLB06_DABBLE_LEGS_NE_16` |
| T5 | Dabble 16 legs; two opposing-starter floors in an H1 game; umpire only logged | PASS | `MLB06_INFO_H1_FLOOR` (information only) |
| T6 | Kalshi team-total NO leg on a tighter rung after the safer rung was capped | BLOCK | `MLB06_TIGHTER_RUNG_AFTER_CAP` |
| T7 | Kalshi NO Over leg whose umpire tag was built after first pitch | WARN | `MLB06_TAG_LATE` |

### 6.3 Dollar arithmetic of an umpire swap on a ladder ticket

Take a $5 Kalshi ticket at 250x with an MLB NO Over leg at a 0.94 mid. Suppose an umpire rule swaps it for another qualifying leg at a 0.92 mid:

- The ticket's hit probability scales by 0.92 / 0.94 = 0.979, a 2.1% relative loss.
- At 250x, the gross payout is $1,250, so expected payout falls from $1,250·P to $1,224·P on the same $5. That is a loss of about $26·P.
- The umpire evidence offers at most +0.2 point on that leg (mechanism size, section 3) against a −2.0 point price cost.

On four-leg MLB floor blocks, umpire-first ranking costs 3 points of product-of-mids (75.1% to 72.1%, section 4.6). For a block worth 1.33x fair, that is about $0.20 of expected value per $5 ticket. Without umpire ranking, a $5 Dabble slip loses none of that. The rule is to never trade mid for umpire.

## 7. Implementation (prototype; research only)

### 7.1 Stage U: per-leg umpire tag

File: `CLA-355_scripts/stage_u_ump_tag.jq`. Its input is one leg per line, joined to the game's umpire state. It was executed inline on `fixture_legs_20260925.jsonl`.

```
jq -c '<body of stage_u_ump_tag.jq>' legs.jsonl > shadow_tags.jsonl
```

### 7.2 Stage L: ticket lint

File: `CLA-355_scripts/stage_l_lint355.jq`. It was executed inline on `fixture_tickets.jsonl`, and its output is the golden file `golden_lint355.jsonl`.

- BLOCK codes: `MLB06_UMP_GATE`, `MLB06_UMP_PROB_SHIFT`, `MLB06_PLAIN_YES`, `MLB06_NO_KALSHI_K_SERIES`, `MLB06_PLAYER_NO_CEILING`, `MLB06_NESTED_RUNG`, `MLB06_TIGHTER_RUNG_AFTER_CAP`, `MLB06_DABBLE_LEGS_NE_16`, `MLB06_NON_CORE_SPORT`.
- WARN codes: `MLB06_TAG_LATE`, `MLB06_TAG_MISSING`.
- Information only: `MLB06_INFO_H1_FLOOR`, `MLB06_INFO_UNRATED`.

The lint runs alongside CLA-351's `stage_l_lint.jq` and does not replace it.

### 7.3 Python pseudocode, for a future port (not executed; the runner refuses `python3` here)

```python
TERCILE = 0.4307
MIN_GAMES = 20

def ump_tier(ump_id, z, games_prior):
    if ump_id is None:
        return "U0"
    if z is None or (games_prior or 0) < MIN_GAMES:
        return "U1"
    if z >= TERCILE:
        return "P"
    if z <= -TERCILE:
        return "H"
    return "N"

def leg_sign(market, side):
    if market == "pitcher_k":
        return 1 if side == "yes" else -1
    if market in ("game_total", "team_total"):
        return 1 if side == "no" else -1   # NO Over favours a pitcher zone
    return 0

def tag_leg(leg, ump_state, built_utc):
    t = ump_tier(ump_state.get("ump_id"), ump_state.get("csae_z"), ump_state.get("games_prior"))
    z = ump_state.get("csae_z")
    ext = "P1" if t == "P" and z >= 1 else ("H1" if t == "H" and z <= -1 else None)
    sgn = {"P": 1, "H": -1}.get(t, 0) * leg_sign(leg["market"], leg["side"])
    seen, fp = ump_state.get("hp_first_seen_utc"), leg.get("first_pitch_utc")
    return {
        "schema": "cla355.mlb06.ump_tag.v1", "mode": "shadow",
        **{k: leg.get(k) for k in ("leg_key", "venue", "slate_date", "game_pk", "market",
                                     "side", "rung", "player_id", "mid", "ask")},
        "ump_id": ump_state.get("ump_id"), "ump_csae_z": z,
        "ump_games_prior": ump_state.get("games_prior"),
        "ump_tier": t, "ump_ext": ext, "ump_favours_leg": sgn,
        "assignment_public_prebet": (seen < fp) if seen and fp else None,
        "tag_built_utc": built_utc,
        "p_leg": leg["mid"], "p_shift": 0.0, "stake_delta_usd": 0.0,
        "action": "log", "gate_effect": "none", "outcome": None,
    }
```

The index itself is CLA-289 stage B (`CLA-289_scripts/stage_b_asof.jq`). For 2027, re-seed it with the 2026 season so that the first challenge-system season sets the centre (gate G0).

### 7.4 Shadow-output schema (`cla355.mlb06.ump_tag.v1`, one row per MLB leg considered)

| Field | Type | Notes |
|---|---|---|
| `schema`, `mode` | string | `"cla355.mlb06.ump_tag.v1"`, `"shadow"` |
| `leg_key` | string | Ticker plus side |
| `venue` | `kalshi` or `dabble` | |
| `slate_date`, `game_pk` | string, int | |
| `market` | `pitcher_k`, `game_total`, `team_total`, `spread` or `game` | |
| `side`, `rung`, `player_id` | | |
| `mid`, `ask` | float | Pre-build quote |
| `ump_id`, `ump_csae_z`, `ump_games_prior` | int, float, int | Null when unassigned |
| `ump_tier` | `P`, `N`, `H`, `U0` or `U1` | |
| `ump_ext` | `P1`, `H1` or null | |
| `ump_favours_leg` | −1, 0 or +1 | |
| `assignment_public_prebet` | bool or null | |
| `tag_built_utc` | ISO-8601 | Must be earlier than first pitch |
| `tag_flags` | list | `BACKFILL_ASSIGNMENT`, `NO_CLOCK`, `NO_ASSIGNMENT`, `UNQUALIFIED_UMP` |
| `p_leg` | float | Always equals `mid` |
| `p_shift`, `stake_delta_usd` | 0 | Constant |
| `action`, `gate_effect` | `"log"`, `"none"` | Constant |
| `outcome` | 0, 1 or null | Filled at grading |

## 8. Pre-bet and post-mortem audit

- **Pre-bet.**
  - Every MLB leg in a candidate pool gets a stage U row, built before first pitch and stored with the immutable pre-bet snapshot.
  - The stage L lint runs on each ticket. Any BLOCK code stops the ticket.
  - Do not use the tag in any ranking: the ranking must be byte-identical with and without the `ump_*` fields.
- **Post-mortem.**
  - For each missed MLB leg, record `ump_tier`, `ump_ext` and `ump_favours_leg`.
  - Attribute a miss to the umpire only in a season-end aggregate (hit − mid by tier, date-clustered), never on a single ticket. One H1 miss is expected about 10% of the time anyway.
  - Count each aggregate in the multiple-testing ledger.
- **CLV / mid audit.** Compare each tagged leg's build mid with its last pre-game mid. If umpire postings moved prices, P-tier floors would rise into first pitch. This is a free check that the market already prices the umpire. Log it; do not gate on it.

## 9. Promotion criteria (all must hold; checked on 2027 only)

| Gate | Test | Pass bar |
|---|---|---|
| G0, centring | Mean `ump_csae_z` over 2027 rated games, re-seeded on 2026 | Within ±0.10 by May 31, 2027; otherwise re-centre and restart the clock |
| G1, clock | Share of rated legs with `assignment_public_prebet = true` and `tag_built_utc` before first pitch | ≥ 95% |
| G2, forward leg effect | Pre-registered: floor (ask ≥ 90c) hit − mid, P tier minus H tier, date-clustered, one-sided positive | Forward t ≥ 3.0 (standing promotion bar) |
| G3, forward Brier | Month-ahead fitted shift against the mid, all floor and ceiling classes pooled | ΔBrier < 0 with t ≥ 3, and better in ≥ 5 of 6 months |
| G4, mechanism | Strikeout and walk slopes in 2027 starter outcomes (CLA-170 method) | Strikeout slope z ≥ 2 with the expected sign |
| G5, approval | Blaine has seen the result and said yes | Required for any change to a live ticket or model |

**Power.** Even if the 2026 in-sample P − H gap of +1.54 points were true, one season gives an SE of about 1.37. Reaching t 3.0 needs an SE of 0.51, which is about (1.37 / 0.51)² ≈ 7 seasons. At the mechanism size (0.15–0.5 point per SD), CLA-170 and CLA-260 estimate about 35 seasons. **Expect G2 to fail in 2027.**

**Retirement.** If G2's forward t is below 1.0 on 2027-11-15, retire MLB-06 to log-only permanently and stop queuing new MLB-06 briefs.

## 10. Multiple-testing ledger entry

| Field | Value |
|---|---|
| Brief | CLA-355 (MLB-06 leg rules) |
| Versions tested | 7 leg classes × 11 cells; 5 walk-forward fits; 3 side-pick rules; 18 dependence cells; 16 veto and block replays; 13 unrated cells. About 130 in all |
| Data | 2026 Kalshi strikeout legs (spent); umpire index frozen at 2025-12-31 |
| Largest \|z\| | 3.3 (U0 floors; no mechanism, not pre-bet observable). Next largest are t 2.3 for U floors and −2.2 for extreme-game pair correlation |
| Promoted | 0 |
| Holdout | 2027 season, untouched |
| Shadow leads | L355-U0 (missing-assignment floors); P1 floors (+2.91, SE 1.37), tagged only |

## 11. Files (`research/claude_architect/reports/CLA-355_scripts/`)

| File | Content |
|---|---|
| `st355.jsonl`, `q50_355.jsonl` | Joined starter and mid-band tables (built by the earlier attempt; definitions verified in section 2) |
| `res_a_tiers.jsonl`, `res_c_dependence.jsonl`, `res_d_veto_capacity.json` | Earlier attempt's results; all figures quoted here were re-derived or cross-checked |
| `res_v1_cells_wf.jsonl` | My independent pass: tier, extreme, half-season and calibration cells, plus the walk-forward |
| `stage_u_ump_tag.jq`, `fixture_legs_20260925.jsonl`, `shadow_tags_20260925.jsonl` | Tag stage, its input and its output |
| `stage_l_lint355.jq`, `fixture_tickets.jsonl`, `golden_lint355.jsonl` | Lint stage, fixtures and golden output |
| `q00_probe.py` | Earlier attempt's environment probe (not run in this session) |
| `README.md` | The jq programs used for each section |

## 12. Limitations

- One season (2026), the first with the challenge system. A frozen pre-challenge index may understate a 2027 effect, or overstate it.
- Plate-umpire posting times are unknown, and the replay assumes pre-bet availability.
- 2026 strikeout quotes are plain Kalshi series; there are no `*PROT` strikeout legs to test.
- Game totals were not re-tested on 2026 Kalshi totals: no umpire-joined panel is jq-readable here. The rule rests on CLA-170 and CLA-216.
- The leg panel is one row per starter at the safest and tightest rungs only. Middle rungs are not tested separately, by design, to avoid nested-rung double counting.
