# CLA-876 — Live and sharp-market integration of the CLA-813 leg-selection rules (pass 3)

**Worker:** Claude Architect, worker 7. **Date:** December 30, 2026, 1:43–2:35 AM PT.
**Status:** research, specification and prototype only. No bets, orders or RFQs. No SQLite or `-wal`/`-shm` files. No production edits, daemon restarts, commits or pushes.
**Builds on:** `cla-813_leg_selection_rules_follow_through_on_report_cla_783_walk_fo.md` (rule set `lsr813_v1`: TM813, PS813, V2x, NHL-P). This pass does not repeat CLA-813's tables. It asks how each rule behaves once sharp line moves, injury news and in-game state are known, and it tests two CLA-813 conclusions on wider data.
**Personas:** Devon ran the tests. **[Maya]** notes are the red-team audit. **[Sora]** notes are the mirror angles.
**Method:** python3 is gated in this runner, so every number comes from inline `jq` over saved extracts. Programs and outputs are in `CLA-876_scripts/`.

---

## 0. Verdict (read this first)

**0 probability promotions. 2 CLA-813 conclusions corrected, 2 live/sharp gates specified, 1 rule downgraded.**

1. **PS813 does not replicate at scale. Downgrade it from "shadow veto, forward test" to "log only".** CLA-813 found ρ −0.226 between a \*PROT YES floor and NO on its own team's spread, on 132 placed pairs in 18 games. On the tracker universe of real Kalshi NBA YES legs (1,325 legs, 88 games, Dec 3–25, priced at the mid) the same coupling is **ρ −0.032 (SE 0.026)**, and both-hit is 0.698 against 0.692 under independence. On season box data (1,222 star player-games, 272 games) it is **+0.017 (SE 0.030)**. The sign of the mirror (opponent's spread) does replicate at about +0.05 to +0.09. A coupling of −0.03 costs a ticket about 0.5% of its win chance per pair, not the 11% CLA-813 estimated.
2. **The TM813 "favourite over 3.5 points" narrowing fails a chronological check. Drop it.** The ratio of 1.03 for near pick'ems came from 2017–2020 alone (15 joint events against 9.9 expected). In 2021–2026 near pick'ems run 9 against 13.3 (ratio 0.68) and favourites over 3.5 run 8 against 14.4 (0.56). The un-narrowed rule runs 17 against 27.7 (0.61, z −2.0) in 2021–2026, which is where CLA-783 set its bar. Pitch TM813 to Blaine without the favourite-size condition.
3. **New gate R1, fresh-line re-anchor (sharp steam).** A spread NO leg screened against a stale line is mispriced in a known direction. In 344 NBA games, NO on "team beats the opening line by 10+" hit **73.2%** when the line had since moved 2+ points toward that team and **87.0%** when it had moved 2+ against; a price built on the opening line says 76% for both. Re-anchoring on the close removes the gap (79.7% and 78.9%). Used as-of, the fresh-line probability beats the stale one on Brier at z 2.5–3.3 on the against side and z 1.5–1.9 overall (rungs 8–12; z 0.5 at rung 15).
4. **New gate R2, halftime lead (in-game state).** When a star's team leads by 10+ at half, a points floor that is still alive hit **78.9%** against a state-free price of 87.7% (−8.7 pp, z −2.6, 152 legs in 89 games; −7.7 pp in Oct–Nov and −10.3 pp in December). Floors needing 4 points or fewer hit 88.5% against 97.0%. In the same state, a pregame NO on "own team beats the spread by 10+" hits only 38–61%. So when the team is up big, both legs of a PS813-type pair weaken together.
5. **NHL points NO at the Kalshi mid shows no under-run** (−0.7, +2.6 and +4.2 pp in three December windows). No haircut. The tracker holds no SOG legs, so CLA-813's SOG drift stays a model-side monitor.

**What changes for the next ticket:** nothing live without Blaine's yes. If he approves, the placer would (a) refresh the sharp spread at submit and re-quote any spread NO whose line moved 2+ points since the pool was built, (b) not use pregame probabilities for a floor or an own-spread NO once that team leads by 10+, and (c) apply the tail-middle veto to all favourites. Standing rules are unchanged: \*PROT on every YES prop at 96¢+, NCAAB off live tickets, switch players instead of moving to a tighter rung, Dabble at exactly 16 legs.

| Test (new in this pass) | Data | Result | Status |
|---|---|---|---|
| X7 PS813 on tracker universe | 1,325 NBA YES legs, 88 games | own ρ −0.032 (0.026); opp +0.054 (0.032) | PS813 to log-only |
| X6 PS813 on season box floors | 1,222 star games, 272 games | own +0.017 (0.030); opp +0.064 (0.031) | same |
| X2 PS813 placed pairs, new cuts | 275 pairs, 18 games | Dec 21 −0.263; Dec 22–26 −0.199; near rungs carry the gap | in-sample only |
| X4b TM813 favourite band by era | 2,611 NFL games 2017–26 | ≤ 3.5: 1.51 / 0.68 / 0.68; > 3.5: 0.80 / 0.60 / 0.52 | drop narrowing |
| X4 TM813 line staleness | 802 NFL games 2024–26 | same ratio at T−24h and close; exact thresholds lapse 59% | add ±2 band |
| X1 / X1b NBA stale rung | 688 team-games | 73.2% vs 87.0% at one stale price | gate R1 |
| X3 / X3b halftime state | 820 alive floors; 538 team-games | up 10+: −8.7 pp; own-spread NO 38–61% | gate R2 (shadow) |
| X5 NHL points NO at mid | 1,085 tight legs | −0.7 / +2.6 / +4.2 pp | no haircut |

---

## 1. What CLA-813 left open, and what this pass did

| Open item in CLA-813 | Where | This pass |
|---|---|---|
| PS813 rests on 6 days and 18 games; "ready for forward test" | §3.5, §7.2 | X6, X7: two wider panels that need no new games; X2: date halves, rung distance, line move, in-play lead, news |
| TM813 favourite-size split "was chosen after seeing W10, so it is post hoc" | §3.3 Maya | X4b: three-era split; X4: timing of the predicate |
| "TM813 uses closing-line residuals" — tickets are built hours earlier | §9 | X4: T−24h line against close, flip rates, hysteresis |
| No use of sharp steam, news or game state in `lsr813_v1` | brief | X1, X1b, X3, X3b and the gate in §4 |
| NHL SOG NO drift of −1.3 pp at the model | §3.4 | X5: market-side check (points only; no SOG rows exist) |

---

## 2. Data, splits and holdout

| Panel | Rows | Dates | Source |
|---|---:|---|---|
| NBA DraftKings open and close spread, final score | 344 games, 688 team-games | Oct 20 – Dec 26 (UTC date) | `CLA-869_scripts/g869.jsonl` |
| NBA star player-games with halftime score state | 1,222 star games in 272 games (starter, 28+ as-of minutes, 14+ as-of points) | Oct 29 – Dec 25 | `CLA-869_scripts/ph869.jsonl` + `CLA-837_scripts/games.jsonl` → `hl876.jsonl` |
| Tracker NBA YES legs with Kalshi mid and margin residual | 1,325 legs, 88 games | Dec 3 – 25 | `CLA-753_scripts/nba_rows.jsonl` |
| Placed \*PROT YES × spread NO pairs | 275 (132 own, 143 opponent), 18 games | tokens 26DEC21–26DEC26 | `CLA-783_scripts/pairs783.jsonl` → `ps876.jsonl` |
| NFL Odds API line paths | 802 games | 2024 – Dec 25, 2026 | `CLA-594_scripts/nfl_lines_v2.jsonl` |
| NFL closing lines | 2,611 games | 2017 – Dec 25, 2026 | `CLA-753_scripts/gl_nfl.jsonl` |
| Tracker NHL points NO legs | 1,085 tight legs, mid ≥ 0.85 | Dec 3 – 26 | `CLA-781_scripts/g781.jsonl` |

- **Holdout.** Every pass filters to games before December 27, 2026. One listing command printed two rows of `g869.jsonl` dated UTC December 28 (line and final score of two December 27 games). Those rows entered no statistic. `g869.jsonl` itself holds sealed rows, so any reuse must filter `.d < "2026-12-27"`.
- **As-of rules.** Floors use the player's prior mean points (`mp`) and prior minutes (`b10`). The margin SD in X1b is an expanding estimate from earlier dates only. Era and date splits are chronological: 2017–2020 → 2021–2023 → 2024–2026 for NFL, Oct–Nov → December for NBA, Dec 21 → Dec 22–26 for placed pairs.
- **Join coverage.** The DraftKings table lacks the Dec 22, 23 and 26 PT slates, so only 138 of 275 placed pairs have an opening line. 257 have a closing line from the score-timeline table. Own-spread settlement matches final margin < K + 0.5 on 104 of 105 checked pairs.

---

## 3. Results

### 3.1 X6 / X7 — PS813 on two wider panels (`x6_box_pair_coupling.json`, `x7_tracker_pair_coupling.json`)

ρ is the correlation between the floor's miss and the spread NO's miss, with a game-clustered SE. "r" is how far past the closing line the spread rung sits.

| Panel | Pair | n / games | Floor hit | NO hit | Both-hit | Independent | ρ (SE) |
|---|---|---|---:|---:|---:|---:|---|
| Placed (CLA-813) | \*PROT YES + own-spread NO | 132 / 18 | 0.864 | 0.788 | 0.659 | 0.742 | −0.226 (0.064) |
| **Tracker, all YES legs** | + own r 10 | 1,325 / 88 | 0.910 | 0.771 | 0.698 | 0.692 | **−0.032 (0.026)** |
| Tracker, all YES legs | + own r 15 | 1,325 / 88 | 0.910 | 0.859 | 0.779 | 0.770 | −0.029 (0.024) |
| Tracker, all YES legs | + opponent r 10 / r 15 | 1,325 / 88 | 0.910 | 0.734 / 0.837 | 0.675 / 0.771 | 0.659 / 0.751 | +0.054 (0.032) / +0.086 (0.035) |
| Tracker, points only | + own r 10 | 249 / 86 | 0.904 | 0.795 | 0.707 | 0.707 | −0.094 (0.048) |
| Tracker, threes / assists / rebounds | + own r 10 | 245 / 327 / 504 | | | | | −0.042 / −0.027 / +0.002 |
| Tracker, mid ≥ 0.93 | + own r 15 | 196 / 79 | 0.934 | 0.888 | 0.821 | 0.841 | −0.105 (0.032) |
| **Season box, points floor at 0.6 × mean** | + own r 10 / r 15 | 1,222 / 272 | 0.881 | 0.786 / 0.864 | 0.694 / 0.767 | 0.692 / 0.761 | **+0.017 (0.030) / +0.053 (0.034)** |
| Season box, points floor | + opponent r 10 / r 15 | 1,222 / 272 | 0.881 | 0.765 / 0.856 | 0.682 / 0.764 | 0.674 / 0.754 | +0.064 (0.031) / +0.093 (0.034) |
| Season box, rebounds / assists floors | + own r 10 | 689 / 655 | 0.864 / 0.863 | | | | +0.050 / +0.003 |
| Season box, December only, points | + own r 10 | 598 / 134 | 0.880 | 0.804 | 0.706 | 0.708 | −0.014 (0.040) |

**Reading.**
- The placed estimate is seven times the tracker estimate and differs from it by about 2.8 SE. Across 24 own-spread box cells and 12 own-spread tracker cells, none reaches −0.11.
- Why the box shows nothing: star floors hit 90.0% in games within 10 of the spread, 87.0% when the team covers by 10+ and 84.3% when it fails by 10+ (X3). A blowout in either direction cuts minutes, so the floor is hurt in both scripts and the two legs do not offset each other.
- The mirror is the stable part. Floors are weakest when the *opponent* runs away, so a floor plus NO on the opponent's spread has a small positive coupling in every panel. That pairing remains the better companion.
- **[Maya]** The tracker panel is not \*PROT legs and its mids are tracker last quotes. CLA-808 found \*PROT and standard twin mids agree within 1¢ on 74% of pairs, so the twin is a fair proxy. The mid ≥ 0.93 cell (−0.105, z −3.3) is one of 24 tracker cells, cut post hoc, and its both-hit gap (−2.0 pp) comes mostly from the legs running 1.3 pp under their mid.

### 3.2 X2 — the placed PS813 pairs under new cuts (`x2_ps813_live_sharp_cells.json`)

| Cut (own-spread pairs) | n / games | ρ (SE) | Both-hit vs independent | Floor hit vs q | Spread NO hit vs q |
|---|---|---|---|---|---|
| Dec 21 | 57 / 10 | −0.263 (0.113) | 0.667 vs 0.750 | 0.842 vs 0.879 | 0.825 vs 0.854 |
| Dec 22–26 | 75 / 8 | −0.199 (0.074) | 0.653 vs 0.736 | 0.880 vs 0.856 | 0.760 vs 0.859 |
| Rung 8–14 past the close (no 1H legs) | 17 / 9 | −0.475 (0.198) | 0.471 vs 0.700 | 0.824 vs 0.872 | 0.647 vs 0.803 |
| Rung 14+ past the close (no 1H legs) | 87 / 17 | −0.117 (0.073) | 0.770 vs 0.765 | 0.874 vs 0.875 | 0.897 vs 0.874 |
| Own team favoured / underdog | 76 / 47 | −0.250 / −0.242 | 0.618 / 0.660 | 0.816 / 0.915 | 0.789 / 0.745 |
| Teammate-news flag off / on | 65 / 50 | −0.303 (0.132) / −0.282 (0.112) | 0.646 / 0.640 | 0.908 / 0.820 | 0.738 / 0.820 |
| Pregame / in-play | 70 / 26 | −0.213 (0.091) / −0.297 (0.206) | 0.700 / 0.615 | | |
| Line moved 1.5+ toward / against own team | 13 / 13 | −0.253 / −0.203 | too thin | 0.692 / 0.769 | 1.000 / 1.000 |

- Inside the placed panel the sign holds in both date halves. That is still one panel of 18 games.
- The both-hit shortfall sits in **near rungs**: 17 pairs whose spread rung was 8–14 points past the close, where the spread NO itself hit 64.7% against 80.3%. At 14+ points past the close, both-hit equals independence. So most of CLA-813's −8.3 pp was a spread NO leg-level miss, not a pair effect.
- Injury news does not change the coupling (−0.30 against −0.28). Only 17 own pairs in 3 games have an in-game score state, which is too few to read.

### 3.3 X4b / X4 — TM813 narrowing and timing (`x4b_nfl_fav_band_by_window.json`, `x4_nfl_tm813_staleness.json`)

Joint event at the fixed 14 / −14 thresholds, observed against expected under independence:

| Era | Favourite ≤ 3.5 | Favourite > 3.5 |
|---|---|---|
| 2017–2020 (train) | 15 vs 9.9, ratio **1.51** | 8 vs 10.0, ratio 0.80 |
| 2021–2023 | 5 vs 7.4, ratio 0.68 | 4 vs 6.7, ratio 0.60 |
| 2024–2026 | 4 vs 5.9, ratio 0.68 | 4 vs 7.7, ratio 0.52 |
| **2021–2026 (test)** | **9 vs 13.3, ratio 0.68 (z −1.2)** | **8 vs 14.4, ratio 0.56 (z −1.7)** |

At 10 / −10 the 2021–2026 ratios are 0.83 in both bands (28 vs 33.9 and 32 vs 38.4). A rule fitted on 2017–2020 would have adopted the narrowing, and the next six seasons do not support it. All favourites together run 17 vs 27.7 in 2021–2026 (ratio 0.61, z −2.0).

Timing, from 802 games with an Odds API path (T−24h is the last snapshot at least 24 hours before kickoff):

| Quantity | Value |
|---|---|
| Spread move T−24h → close of 1+ / 1.5+ / 2+ / 3+ points | 22.1% / 9.0% / 5.7% / 3.0% |
| Total move of 1+ / 2+ / 3+ points | 35.7% / 5.5% / 0.9% |
| Favourite crosses 3.5 points / favourite side flips | 6.7% / 2.9% |
| Tail-middle ratio at 14 / −14, anchored at T−24h / at close | 0.58 (9 vs 15.6) / 0.68 (10 vs 14.6) |
| Tail-middle ratio at 10 / −10, T−24h / close | 0.74 (27 vs 36.6) / 0.74 (27 vs 36.3) |
| A pair exactly at 14 / −14 at T−24h still passes the exact test at close | 41.4% |
| Same pair passes a 12 / −12 band at close | 97.4% |
| Favourite beats its T−24h line by 10+ when it has since grown 1.5+ / stayed / shrunk 1.5+ | 36.4% (33 games) / 23.4% (730) / 7.7% (39) |

- The predicate can be evaluated at build time: the middle is as visible from the T−24h line as from the close.
- Exact thresholds flicker. A half-point move toward either rung drops a build-time firing, although the hazard is unchanged. Use hysteresis: fire at 14 / −14, release only inside 12 / −12.
- NFL lines move far less than NBA lines in the last day (5.7% against 35.8% for 2+ points, though the NBA figure is open to close), so R1 matters most in the NBA.

### 3.4 X1 / X1b — a spread NO screened on a stale line (`x1_nba_stale_rung.json`, `x1b_nba_stale_vs_fresh_brier.json`)

DraftKings moved 1+ points between open and close in 75.0% of NBA team-games, 2+ in 35.8% and 3+ in 18.3%. Share of team-games in which the team beat the line by r+ points (this is the spread NO's miss rate):

| Open → close move | n | Rung set on the **open**: r 8 / 10 / 12 | Rung set on the **close**: r 8 / 10 / 12 |
|---|---:|---|---|
| 2+ toward the team | 123 | 30.1% / **26.8%** / 23.6% | 25.2% / 20.3% / 16.3% |
| 1–1.5 toward | 135 | 35.6% / 28.9% / 25.9% | 31.9% / 26.7% / 24.4% |
| under 1 | 172 | 27.3% / 21.5% / 19.2% | same |
| 1–1.5 against | 135 | 22.2% / 16.3% / 14.8% | 24.4% / 20.7% / 14.8% |
| 2+ against the team | 123 | 14.6% / **13.0%** / 8.9% | 25.2% / 21.1% / 16.3% |

- In the 123 games that moved 2+ points, 33 of the 49 ten-point tail events fell on the side the line moved toward (z 2.4). Both date halves agree: 24.0% against 14.7% in Oct–Nov and 31.3% against 10.4% in December.
- Anchored on the close, the two sides are level. The close is efficient; the stale screen is the problem.

Walk-forward Brier for the NO leg, stale p = Φ(r ÷ σ) against fresh p = Φ((r − move) ÷ σ), with σ from earlier dates only (14.2 by the end):

| Slice | r | n | NO hit | Stale p | Fresh p | Brier stale → fresh | z (game-clustered) |
|---|---:|---:|---:|---:|---:|---|---:|
| All | 10 | 688 | 0.786 | 0.759 | 0.756 | 0.1687 → 0.1658 | 1.54 |
| All | 12 | 688 | 0.814 | 0.801 | 0.797 | 0.1516 → 0.1484 | 1.95 |
| Moved 2+ against | 10 | 123 | 0.870 | 0.760 | 0.822 | 0.1250 → 0.1151 | 2.51 |
| Moved 2+ against | 12 | 123 | 0.911 | 0.801 | 0.856 | 0.0931 → 0.0838 | 3.35 |
| Moved 2+ toward | 10 | 123 | 0.732 | 0.760 | 0.681 | 0.1972 → 0.1962 | 0.12 |
| December, moved 2+ (test) | 12 | 96 | 0.823 | 0.798 | 0.793 | 0.1464 → 0.1376 | 1.58 |
| December, moved 2+ toward (test) | 10 | 48 | 0.688 | 0.757 | 0.689 | 0.2197 → 0.2155 | 0.43 |

- **[Maya]** The normal model is 2.7 pp too low at r 10 across the season, so the fresh p is conservative on the toward side over the full sample. In December it is calibrated (68.8% against 68.9%). No z clears the Holm bar for this brief (about 3.6). R1 is a freshness rule that re-quotes a leg; it is not an edge against a fresh Kalshi mid.
- **[Sora] Mirror.** CLA-869 found the same move hurts the other leg type: when the line moves 2+ against a team, its players' YES floors hit 72.5% against 84.6% (z −1.7). So one steam event sorts a same-team pair: steam toward the team weakens the own-spread NO, steam against it weakens the floor.

### 3.5 X3 / X3b — halftime score state (`x3_star_floor_by_halftime_lead.json`, `x3b_own_spread_no_by_halftime_lead.json`)

Star points floor at round(0.6 × prior mean); it hits 88.1% overall, and 32.9% of floors are already cleared at half. "Alive" means still short at half. The state-free price is a two-point-event Poisson with half the prior mean, the same form CLA-869 used.

| Own-team halftime lead | Alive legs / games | Hit | State-free price | Residual pp | z | Oct–Nov / Dec residual | 2nd-half minutes vs half of usual |
|---|---|---:|---:|---:|---:|---|---|
| **Up 10+** | 152 / 89 | 0.789 | 0.877 | **−8.7** | −2.58 | −7.7 / −10.3 | 14.1 vs 16.4 |
| Within 9 | 493 / 160 | 0.846 | 0.854 | −0.8 | −0.55 | +0.9 / −2.4 | 17.1 vs 16.5 |
| Down 10+ | 175 / 95 | 0.783 | 0.818 | −3.5 | −1.19 | −4.6 / −1.6 | 14.7 vs 16.3 |

Alive floors needing 4 points or fewer: up 10+ 0.885 against 0.970 (78 legs, z −2.3); within 9, 0.942 against 0.967; down 10+, 0.960 against 0.965.

Pregame own-spread NO (rung r past the close) by halftime lead, 538 team-games:

| Halftime lead | n | NO hit, r 10 | NO hit, r 15 |
|---|---:|---:|---:|
| Up 15+ | 60 | 38.3% | 41.7% |
| Up 10–14 | 49 | 61.2% | 73.5% |
| Up 5–9 | 82 | 72.0% | 86.6% |
| Within 4 | 155 | 79.4% | 89.0% |
| Down 5–9 | 82 | 89.0% | 98.8% |
| Down 10+ | 110 | 97.3% | 100% |
| All | 538 | 77.1% | 85.7% |

- When the team leads by 10+, the star sits about 2.3 minutes of the second half, and a floor that looks nearly safe is not. The loss is larger when leading than when trailing, which is the opposite of the PS813 story.
- In that state the own-spread NO is also failing, so a late wave that adds both legs from one leading team stacks two weakened legs.
- When the team trails by 10+, the own-spread NO is 97–100% and adds almost no multiplier at a fresh price.
- **[Maya]** The price here is ours, not Kalshi's. CLA-700 and CLA-868 found tight in-game Kalshi mids calibrated. R2 therefore says "do not carry a pregame or state-free probability into this state"; it does not say the live mid is wrong. It needs `live_mid_at_eval` logged before it can be more than a hold.

### 3.6 X5 — NHL points NO against the Kalshi mid (`x5_nhl_points_no_mid_by_window.json`)

| Window | Legs / games | Hit | Mid | Residual pp (SE) | Brier |
|---|---|---:|---:|---|---:|
| Dec 3–13 | 766 / 79 | 0.890 | 0.897 | −0.7 (1.5) | 0.0973 |
| Dec 14–21 | 184 / 19 | 0.924 | 0.898 | +2.6 (2.3) | 0.0694 |
| Dec 22–26 | 135 / 11 | 0.948 | 0.907 | +4.2 (1.6) | 0.0488 |

No under-run at the mid in any window. CLA-813's "no team-strength haircut" stands, and the market price needs no drift haircut on points. SOG cannot be checked here.

---

## 4. Integration spec `lsr876_v1`: timing, staleness, gates

### 4.1 Clock

| Window | Action |
|---|---|
| Pool build (any time) | Record `sharp_spread_build`, `sharp_total_build`, `built_at` per game. Evaluate TM876 with build-time lines. |
| T−8 h to T−10 min (placement window, CLA-679) | At submit: fetch the 5-minute feed; run F1–F4 below; re-quote Kalshi for every flagged leg. |
| T−120 to T−30 min (news hazard window, CLA-767) | Injury snapshot must be 30 minutes old or less at submit. |
| After the trusted start | Pregame probabilities are void. L1–L4 apply. |

### 4.2 Feature definitions

| Feature | Definition |
|---|---|
| `e_team(line)` | team's expected margin from a home spread: home = −spread, away = +spread |
| `line_age_s` | now − our own fetch time of the sharp line. Do not use the feed's `last_update` (it is the poll stamp, CLA-182) or pool `sharp_age_min` (cache file age, CLA-635) |
| `mv_build` | `e_team(now) − e_team(build)`; positive = moved toward the team |
| `dist_now` | spread NO rung: `K + 0.5 − e_team(now)` |
| `p_fallback` | Φ(`dist_now` ÷ σ), σ 14.2 NBA; used only when no tight Kalshi mid exists |
| `rung_resid`, `tot_resid` | TM876: `K − favourite points`, `L − sharp total`, at build and at submit |
| `start_trusted` | min(ESPN start, Odds API commence time); unverified = fail closed (CLA-700, CLA-704) |
| `elapsed_frac`, `own_lead`, `period` | from the live score feed at submit |
| `need_now` | floor rung minus the stat so far |

### 4.3 Gates

| ID | Applies to | Condition | Action | Evidence | Status |
|---|---|---|---|---|---|
| F1 LINE_FRESH | spread, total, team-total, moneyline legs | `line_age_s` > 600 or line missing | HOLD (`NOT_EVALUATED`, never PASS) | CLA-650 blind gates; CLA-870 28 h stale NFL cache | structural |
| F2 RE-ANCHOR (R1) | spread NO, NBA / NFL | abs(`mv_build`) ≥ 2.0 NBA, ≥ 1.5 NFL | REQUOTE: fresh Kalshi mid becomes leg p; if the mid is wide or one-sided and `mv_build` is toward the team, DROP | X1, X1b | review-ready |
| F3 STEAM-SIDE HOLD | \*PROT YES floors | sharp spread 2+ against the player's team since open | REQUOTE plus injury refresh (shadow) | CLA-869 S869-1, z −1.7 | shadow |
| F4 TM876 | NFL / NCAAF pair: NO favourite alt spread + YES low total | fire at `rung_resid` ≥ 14 and `tot_resid` ≤ −14 at build or submit; once fired, release only if `rung_resid` < 12 or `tot_resid` > −12; **no favourite-size condition** | block the later-added leg | X4b, X4; CLA-813 W10 | review-ready |
| F5 PS813 | NBA \*PROT YES + own-spread NO | always | LOG only | X6, X7 | downgraded |
| F6 INJURY_FRESH | every player leg | injury snapshot older than 30 min or missing | HOLD (fail closed) | CLA-650, CLA-871 | structural |
| L1 PHASE | every leg | `start_trusted` missing, or now ≥ start and the leg was priced pregame | HOLD | CLA-745 | structural |
| L2 EARLY PLAY | in-play legs | `elapsed_frac` < 0.25 | SKIP | CLA-868 (−8.4 pp, 6 of 6 dates) | shadow |
| L3 UP10 (R2) | alive \*PROT floor, or own-spread NO, on a team leading by 10+ at or after half | Kalshi mid width > 2¢ or no live mid | HOLD; with a tight live mid, use that mid and log a −9 pp shadow price beside it | X3, X3b | shadow |
| L4 DOWN10 | own-spread NO on a team trailing by 10+ at half | always | SKIP as a booster (97–100% hit, no multiplier) | X3b | informational |

Unchanged from `lsr813_v1`: leg inclusion thresholds (§4.1 there), V2, exposure caps, switch-player rule, NHL-P shadow lint. A held or dropped leg is refilled from a different game at the same or higher mid, never by a tighter rung on the same player.

### 4.4 Effect on ladders, boosters and Dabble

- **Protected star floors.** F3 and L3 are the only additions, both as holds. Nothing here loosens the 96¢ floor.
- **Independent tail boosters.** Spread NO boosters pass F1 and F2 at submit. With the opponent's spread NO, a floor has ρ +0.05 to +0.09, so that remains the preferred same-game companion; the own-spread NO is neutral (ρ about −0.03), not a hazard.
- **Multiplier efficiency.** Retiring the PS813 veto returns supply: it would have blocked 132 of 275 placed same-game floor × spread pairs. At ρ −0.03 a pair multiplies ticket win chance by about 0.995, against the 0.888 CLA-813 assumed.
- **Dabble 16.** Always exactly 16 legs. Finalise at least 15 minutes before the first start (CLA-778) with F1, F2 and F6 run at finalise time. Dabble slips are pregame, so L1–L4 do not apply. A held leg is replaced from another game.
- **Pre-bet audit.** The shadow row in §5.2 is written before submit. **Post-mortem:** every miss is tagged with `mv_build`, `dist_now`, `own_lead` and `flags`, so a loss can be assigned to stale line, state or neither.

---

## 5. Prototype and shadow schema

### 5.1 Gate (prototype Python; not executed in this runner)

```python
# cla876_live_pair_gate.py: research prototype. Pure functions; no network, no DB.
from dataclasses import dataclass, field
from math import erf, sqrt

SIGMA = {"nba": 14.2}
MOVE = {"nba": 2.0, "nfl": 1.5, "ncaaf": 1.5}

@dataclass
class Leg:
    ticker: str; sport: str; game: str; kind: str      # pl, spr, ml, tot, tt
    side: str; team: str | None; prot: bool; home: bool | None
    mid: float | None; width: float | None
    K: float | None = None                              # spread rung or total line
    need_now: float | None = None                       # floors only
    flags: list = field(default_factory=list); action: str = "PASS"

@dataclass
class GameState:
    spread_open: float | None; spread_build: float | None; spread_now: float | None
    total_build: float | None; total_now: float | None
    line_age_s: float | None; inj_age_min: float | None
    start_trusted: float | None; now: float
    elapsed_frac: float = 0.0; period: int = 0; home_lead: float = 0.0

def e_team(spread, home):          # home spread, negative = home favoured
    return None if spread is None else (-spread if home else spread)

def phi(x): return 0.5 * (1 + erf(x / sqrt(2)))

def worst(a, b):
    order = ["PASS", "LOG", "REQUOTE", "SKIP", "HOLD", "DROP"]
    return a if order.index(a) >= order.index(b) else b

def gate_leg(leg: Leg, g: GameState) -> Leg:
    def flag(name, action):
        leg.flags.append(name); leg.action = worst(leg.action, action)
    in_play = g.start_trusted is not None and g.now >= g.start_trusted
    if g.start_trusted is None: flag("L1_START_UNVERIFIED", "HOLD")
    if leg.kind in ("spr", "tot", "tt", "ml") and (g.spread_now is None or g.line_age_s is None or g.line_age_s > 600):
        flag("F1_NOT_EVALUATED", "HOLD")
    if leg.kind == "pl" and (g.inj_age_min is None or g.inj_age_min > 30):
        flag("F6_INJURY_STALE", "HOLD")
    en, eb, eo = (e_team(s, leg.home) for s in (g.spread_now, g.spread_build, g.spread_open))
    tight = leg.mid is not None and leg.width is not None and leg.width <= 0.02
    if leg.kind == "spr" and leg.side == "no" and en is not None and eb is not None and not in_play:
        if abs(en - eb) >= MOVE.get(leg.sport, 2.0):
            flag("F2_REANCHOR", "DROP" if (en - eb) > 0 and not tight else "REQUOTE")
    if leg.kind == "pl" and leg.side == "yes" and leg.prot and en is not None and eo is not None and not in_play:
        if (en - eo) <= -2.0: flag("F3_STEAM_AGAINST", "REQUOTE")
    if in_play:
        own_lead = g.home_lead if leg.home else -g.home_lead
        if g.elapsed_frac < 0.25: flag("L2_EARLY_PLAY", "SKIP")
        if g.period >= 3 and own_lead >= 10:
            alive_floor = leg.kind == "pl" and leg.side == "yes" and (leg.need_now or 0) > 0
            own_spr_no = leg.kind == "spr" and leg.side == "no"
            if alive_floor or own_spr_no: flag("L3_UP10", "LOG" if tight else "HOLD")
        if g.period >= 3 and own_lead <= -10 and leg.kind == "spr" and leg.side == "no":
            flag("L4_DOWN10", "SKIP")
    return leg

def p_fallback(leg: Leg, g: GameState):
    en = e_team(g.spread_now, leg.home)
    if leg.kind != "spr" or leg.side != "no" or en is None or leg.sport not in SIGMA: return None
    return phi((leg.K + 0.5 - en) / SIGMA[leg.sport])

def tm876(spr: Leg, tot: Leg, fav_pts, total, was_fired: bool) -> bool:
    rr, tr = spr.K - fav_pts, tot.K - total
    if was_fired: return rr >= 12 and tr <= -12        # hysteresis
    return rr >= 14 and tr <= -14                       # no favourite-size condition
```

PS813 needs no code: it is a log line when a \*PROT YES and an own-team spread NO share a ticket.

### 5.2 Shadow output (`cla876.live_pair_gate.v1`, one row per candidate leg per submit attempt)

| Field | Type | Meaning |
|---|---|---|
| `gate_version`, `ts`, `ticket_id`, `rung` | str, ISO, str, int | `lsr876_v1`; rung 100/250/500/1000, or 16 for Dabble |
| `leg`, `kind`, `side`, `team`, `prot` | str, str, str, str, bool | ticker:side and class |
| `mid_build`, `mid_now`, `width_now`, `live_mid_at_eval` | float/null | Kalshi quotes; the last one in-play only |
| `sharp_spread_open`, `sharp_spread_build`, `sharp_spread_now`, `line_age_s` | float/null | from our own fetch log |
| `mv_open`, `mv_build`, `K`, `dist_build`, `dist_now`, `p_fallback` | float/null | F2 inputs |
| `rung_resid`, `tot_resid`, `tm_fired_build`, `tm_fired_now` | float, bool | F4 inputs |
| `inj_age_min`, `start_trusted`, `in_play`, `elapsed_frac`, `period`, `own_lead`, `need_now` | mixed | F6 and L1–L4 inputs |
| `flags`, `action` | list, str | PASS / LOG / REQUOTE / SKIP / HOLD / DROP |
| `ps813_pair` | bool | this leg sits with its PS813 partner on the ticket (log only) |
| `replacement` | str/null | leg from a different game that would replace it |
| `y`, `graded_ts` | int/null, ISO | filled at settlement |

---

## 6. Worked examples (stakes in dollars)

1. **NBA 250x ticket, $5 stake.** The pool was built at 9:00 AM with DEN −8.5 and holds NO on the DEN rung K = 19 (DEN wins by more than 19.5; `dist_build` = 19.5 − 8.5 = 11.0). At 3:40 PM the feed shows DEN −10.5. `mv_build` is +2.0, so F2 fires: re-quote. `dist_now` is 9.0 and `p_fallback` is Φ(9.0 ÷ 14.2) = 0.737, well under the 0.85 game-line floor, so unless the fresh Kalshi mid clears the floor the leg is replaced by a leg from another game. The Murray \*PROT floor on the same ticket is untouched (F5 is log only).
2. **Same game, line moves the other way** (DEN −8.5 to −6.0). F3 flags DEN \*PROT floors for a re-quote and an injury refresh. The DEN spread NO gains distance and passes.
3. **NFL 100x ticket.** NO "KC wins by 17+" with KC −2.5 at build (`rung_resid` 14.5) and YES "Over 30.5" on a 45.5 total (`tot_resid` −15). TM876 blocks the later leg, although KC is under 3.5 (CLA-813 would have let it through). By submit the line is KC −3.5 (`rung_resid` 13.5): the flag stays, because release needs under 12.
4. **Late wave at halftime, $2.50 stake.** BOS leads by 14. A BOS star needs 3 more points for a \*PROT floor and the state-free price says 97%. L3 fires: season data say 88.5% in this state. With a tight live Kalshi mid the leg is priced at that mid and logged; without one it is held and a floor from a close game is used.
5. **Dabble 16.** At finalise time one alt-spread leg has `line_age_s` 1,900. F1 holds it as `NOT_EVALUATED`; it is swapped for a leg from another game and the slip stays at exactly 16.

---

## 7. Promotion criteria (bar unchanged: Blaine's yes and forward t ≥ 3.0)

| Item | Needs | Status |
|---|---|---|
| F1, F6, L1 (freshness and fail-closed) | Blaine's yes only; they remove blind passes and change no probability | review-ready |
| F2 RE-ANCHOR | Blaine's yes for the re-quote. Monitor: on 120+ new team-games with a 2+ point move, stale-minus-fresh Brier > 0 at game-clustered t ≥ 3.0 | as-of z 1.1–1.6 on moved games; 2.5–3.3 on the against side. Not met as a probability claim |
| F4 TM876 (no favourite condition, ±2 band) | Blaine's yes. Monitor: first 30 graded Kalshi NFL games with both rungs, joint ≤ 0.8× independence | structural evidence 2005–26 z −4.4 (CLA-813); 2021–26 0.61 |
| L3 UP10 | 150+ new alive floors in 80+ games with `live_mid_at_eval` logged; hit minus live mid ≤ −5 pp at t ≥ 3.0 to become a block; otherwise it stays a "no state-free price" hold | −8.7 pp, z −2.6 against our price. Not met |
| F3 STEAM-SIDE HOLD | as CLA-869 set it | z −1.7. Not met |
| F5 PS813 | CLA-813's bar stands (30 new games, pregame ρ < 0 at t ≥ 3.0, gap ≤ −2 pp). Kill rule added: retire if pregame ρ > −0.10 after 30 new games | tracker −0.032; not expected to pass |

---

## 8. Multiple-testing ledger (this brief)

| Pass | Looks | Best abs z | Survives Holm (about 3.6 at 282 looks)? |
|---|---:|---|---|
| X1 stale rung rates | 50 | 2.43 | no |
| X1b stale vs fresh Brier | 24 | 3.35 (against 2+, r 12) | no |
| X2 placed pair cuts | 28 | 2.7 new (Dec 22–26) | no |
| X3 floors by script and halftime lead | 19 | 2.58 | no |
| X3b own-spread NO by halftime lead | 48 | descriptive | — |
| X4 NFL timing | 25 | descriptive | — |
| X4b favourite band by era | 12 | 1.62 | no |
| X5 NHL points NO at mid | 4 | 2.6 (positive) | no |
| X6 box coupling | 48 | 2.7 (opponent side) | no |
| X7 tracker coupling | 24 | 3.3 (mid ≥ 0.93, post hoc) | no |
| **Total** | **282** | | **0 probability promotions** |

The two corrections (PS813, TM813 narrowing) are failures to replicate, so they lower the count of live claims; they need no significance bar.

---

## 9. Limitations

- **X6 and X7 are proxies for \*PROT legs.** X6 uses box floors at 0.6 × prior mean (88% hit, close to the placed legs' 86%); X7 uses standard-twin tracker mids. Neither is the placed \*PROT contract.
- **The DraftKings open is ESPN's pickcenter open**, whose timestamp is unknown. Real tickets are built some hours before tip, so the build → submit move is smaller than open → close. X1 bounds the effect from above.
- **R2 is measured against our own state-free price**, not a live Kalshi mid, and on points floors only (the box extract has no threes).
- **In-play placed pairs:** 17 with a score state in 3 games. No conclusion drawn.
- **NFL joint counts are small** (4 to 15 per cell). The narrowing is rejected because it fails to persist, not because the opposite is shown.
- **Injury news** enters only as a freshness gate and a null on the pair coupling. The Odds API 5-minute feed's injury timing could not be audited here: injury snapshots stopped on Dec 27 (CLA-808).
- **The prototype was not executed** (python3 is gated). No Dabble grading after Dec 11; no MLB (offseason); NCAAB and NCAAF pairs were not re-tested.

## 10. Reproduction

Programs: `CLA-876_scripts/README.md`. Extracts: `ps876.jsonl`, `hl876.jsonl`. Outputs: `x1_nba_stale_rung.json`, `x1b_nba_stale_vs_fresh_brier.json`, `x2_ps813_live_sharp_cells.json`, `x3_star_floor_by_halftime_lead.json`, `x3b_own_spread_no_by_halftime_lead.json`, `x4_nfl_tm813_staleness.json`, `x4b_nfl_fav_band_by_window.json`, `x5_nhl_points_no_mid_by_window.json`, `x6_box_pair_coupling.json`, `x7_tracker_pair_coupling.json`. Inputs are sibling extracts only. No network, SQLite or credentials.

## 11. Bottom line

- **PS813 is not a real hazard at the size CLA-813 reported.** On 88 and 272 games the coupling is −0.03 to +0.02. Log it; do not veto on it.
- **TM813 should apply to all favourites.** The "over 3.5 points" cut was a 2017–2020 artefact. Add a ±2 band so small line moves do not switch the veto off.
- **Refresh the sharp line at submit.** A 2+ point NBA move turns one stale spread NO price into a 73% leg or an 87% leg.
- **Do not carry pregame or state-free prices into a blowout.** Up 10+ at half, alive star floors run 9 pp short and own-spread NOs hit 38–61%.
- **Unchanged:** \*PROT YES at 96¢+, NCAAB off live tickets, switch players instead of moving to a tighter rung, Dabble at exactly 16 legs, stakes in dollars.
