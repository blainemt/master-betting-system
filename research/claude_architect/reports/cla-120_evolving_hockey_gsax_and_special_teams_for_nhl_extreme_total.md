# CLA-120: Evolving-Hockey GSAx, expected goals and special teams as filters for NHL extreme totals and skater legs

**Worker:** Claude Architect, Worker 6. **Written:** 2026-12-26 PT. **Status:** research, specification and prototype only.

**How the numbers were produced.** Every number marked [M] was computed in this session with single-line inline `jq` on JSON and CSV files. Python and DuckDB are refused in the research runner, so no parquet file was read and the Python prototype in `CLA-120_scripts/` was **not executed**. No SQLite database was opened, no production file was edited, no order or RFQ was sent, nothing was committed. Numbers marked [R] are quoted from an earlier report and were not recomputed. The exact programs are in `research/claude_architect/reports/CLA-120_scripts/README.md`.

---

## 1. Findings

| # | Question | Answer | Evidence |
|---|---|---|---|
| 1 | Can the Evolving-Hockey files be backtested? | No. There is one snapshot (Dec 26). Its season-to-date values contain the games being predicted. I built an as-of twin from play-by-play instead; it matches the vendor numbers closely (goalies r = 0.91, team xG against r = 0.90, 25 of 32 team labels agree, none opposite) | §3 |
| 2 | Does goalie GSAx filter tail totals? | No. Bust rates on Over 9.5 by GSAx tercile were 7.6%, 6.7%, 11.5% (best goalies worst). No rung improved on Brier | §4.1 |
| 3 | Does team expected goals filter tail totals? | No. Correlation of the game xG sum with the final total is +0.035 on 463 games. The twin of the production top-5-of-slate veto removes 48% of games and changes nothing: NO Over 9.5 hit 90.9% vetoed against 91.0% kept | §4.1, §4.2 |
| 4 | Do special teams filter tail totals? | No. After the fact they decide the tail (Over 9.5 hits 2.3% of games with no power-play goal and 20.1% with three or more). Before the game they are not predictable at game level: expected against realised power-play goals r = 0.04 on 3,433 games; no tercile, rank or Brier test separates | §4.3 |
| 5 | Why do totals fail when the same features predict a team's goals? | Team xG for and against are negatively correlated (r = −0.43), so the two sides of a matchup cancel. The game sum has an SD of 0.11 goals against 2.39 for the final total | §4.4 |
| 6 | Does opposing-goalie GSAx filter skater legs? | No. Residuals by tercile are within one standard error on every rung, and real Kalshi NO 2+ points legs show +1.9, −1.1, +1.0 points against the ask | §5.2, §6.2 |
| 7 | Does opponent expected goals against filter skater legs? | **Yes in direction, not yet stable enough to act on.** A side scores 2.49, 2.85, 3.10 goals against tight, middle, leaky opponents (five of five periods positive). Real Kalshi NO points legs hit 2.9 points over their ask against tight opponents and 3.8 points under against leaky ones (gap 6.7 ± 2.4, 2,012 legs, out-of-sample cut points). But nearly all of it came from Dec 4 to 13; the last four dates reversed | §5, §6 |
| 8 | Do special teams filter skater legs? | Weak lead. Power-play-unit skaters whose team has high expected power-play xG ran over the ladder on points 3+ (NO hit 92.0% against 95.0% modelled, 314 legs) and shots 4+. Positive in two of three blocks for points, three of three for shots; no real-leg confirmation | §5.3, §5.6 |
| 9 | What should change now? | Nothing in production. Log two flags and a shadow probability from Dec 27, use the opponent label only to order replacement players, and decide on the criteria in §11 after 30 slate dates | §7, §11 |

Sample sizes are small for a tail: 35 Over 9.5 busts in the 2026-27 test games and 14 dates of real legs. About 190 comparisons were run across all sections, so single cells at z near 2 mean little.

---

## 2. Scope and standing rules

- NHL only, one of the six core sports. No soccer, tennis, UFC or other sport appears.
- Every Kalshi parlay keeps Protected Picks enabled. `*PROT` stays mandatory on every YES player prop. This brief proposes no YES skater leg (§5.6 shows none reaches 90%), so the rule is untouched.
- Dabble slips stay at exactly 16 legs. §6.4 found nothing that changes Dabble leg choice.
- If a safer ceiling rung is at its exposure cap, the builder switches to a different player and does not drop to a tighter rung. §7 uses the opponent label only to rank those replacement players.
- Hit probability and calibration come first. Quote EV is reported only as hit rate minus ask. Stakes are in dollars.
- Every backtest uses information dated before the game and chronological splits.

### 2.1 Data used

| Source | Content | Rows |
|---|---|---:|
| `data/_guardian_paid_feeds/evolving_hockey/2026-12-26/` | Goalie GAR, skater GAR, skater even-strength RAPM; captured 09:25 PT on Dec 26 | 77 / 759 / 755 |
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 2026-27 play-by-play with shot coordinates and strength codes, Sep 29 to Dec 22 | 600 games |
| `research/context/ref_history/nhl_games_refs_asof.csv` | Final scores, power-play chances and goals per side, 2023-24 to 2025-26 | 3,935 games |
| `CLA-084_scripts/g_2026.jsonl`, `mp_goalies.jsonl` | Exact 2026-27 totals; prior-season MoneyPuck goalie xG and goals | 600 / 299 |
| `CLA-083_scripts/nhl_legs.jsonl` | Skater ladder legs with a baseline probability from the player's own prior rate | 118,500 |
| `CLA-060_scripts/ft_legs.jsonl`, `ft_results.jsonl` | Real Kalshi NHL points legs with last pre-game ask and production `cal_p` | 2,136 graded |
| `CLA-089_scripts/dabble_nhl_states.jsonl` | Graded Dabble NHL legs | 445 |

Not available in this runner: the odds parquet (so no tail-total price test here; the queued Freebuff job FBQ-797 covers it [R]), shift charts, and any Kalshi shots or goals legs in the tracker (it holds points legs only).

---

## 3. The vendor feed and its as-of twin

### 3.1 Why the snapshot cannot be backtested

The three files are season-to-date tables stamped Dec 26. Using them to score games played before Dec 26 would let each game's own result into its feature. CLA-060 measured what that does for goalies: an in-sample quality label showed a 13-point spread on skater legs that fell to about 3 points with a pre-game version [R]. So every test below uses a twin rebuilt from play-by-play, one game at a time, with state updated only after the game is written.

The vendor columns and what they are:

| File | Columns that matter | Meaning |
|---|---|---|
| Goalie GAR | `FA_EV`, `FA_SH`, `EVD_GAR`, `SHD_GAR` | Unblocked shots faced and goals above replacement at even strength and short-handed: the vendor's GSAx-type number |
| Skater GAR | `PPO_GAR`, `SHD_GAR`, `Take_GAR`, `Draw_GAR` | Power-play offence, penalty-kill defence, penalties taken and drawn, in goals |
| Skater RAPM (even strength) | `xGF/60`, `xGA/60`, `TOI` | Regularised on-ice expected goals for and against; the production builder already reads these (`tail_total_boosters.py:500-533`) |

### 3.2 The twin [M]

**Expected-goals model.** 49,586 unblocked shots (shots on goal, misses and goals; shootout and empty-net shots excluded), 3,548 goals (7.16%). Each shot is valued from a bin table of strength class (even / power play or own net empty / short-handed) × seven distance bands × three angle bands × rebound flag, 116 populated bins, shrunk toward the distance-band rate. Bin counts come only from games earlier in (date, game id) order.

| Distance band (ft) | under 8 | 8–15 | 15–22 | 22–30 | 30–40 | 40–55 | 55+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shots | 3,736 | 7,827 | 5,287 | 6,434 | 8,852 | 9,170 | 8,280 |
| Goal rate | 15.7% | 11.2% | 10.7% | 8.9% | 6.4% | 2.9% | 1.3% |

Walk-forward calibration from Oct 20: even-strength xG 1,994.9 against 2,005 goals (−0.5%); power-play xG 542.2 against 579 goals (−6.4%). It is a location model: no shot type, pre-shot movement or score state. A game's summed xG correlates 0.22 with its final total.

**Fidelity to the vendor at the end of the sample** (twin through Dec 22, vendor through Dec 25):

| Vendor number | Twin number | n | r |
|---|---|---:|---:|
| Goalie `(EVD_GAR + SHD_GAR) / (FA_EV + FA_SH)` | `(xGA − GA) / shots faced` | 62 goalies with 300+ shots | 0.913 |
| Goalie GAR total | xGA − GA | 62 | 0.919 |
| Team ice-time-weighted RAPM `xGA/60` | Even-strength xG against per game | 32 | 0.896 |
| Team ice-time-weighted RAPM `xGF/60` | Even-strength xG for per game | 32 | 0.897 |
| Team sum of skater `SHD_GAR` | Penalty-kill xG against per 60 | 32 | −0.814 |
| Team sum of `PPO_GAR` | Power-play goals per second | 28 | 0.977 |
| Team sum of `PPO_GAR` | Power-play xG per 60 | 32 | 0.488 |
| Team sum of `Take_GAR` | Penalties taken per game | 28 | −0.844 |
| Team sum of `Draw_GAR` | Penalties drawn per game | 28 | 0.816 |

`PPO_GAR` tracks power-play goals scored, not power-play shot quality. On the three-level opponent label used in §5 (tight / middle / leaky), twin and vendor agree on 25 of 32 teams and are never opposite. The twin is therefore a fair stand-in: a filter that fails on the twin has no reason to work on the vendor number.

Rows marked 28 come from a first pass that did not map the vendor's dotted codes (`L.A`, `N.J`, `S.J`, `T.B`); the production loader does map them (`tail_total_boosters.py:82-83`).

---

## 4. Extreme tail totals

### 4.1 2026-27: expected goals, GSAx and special teams [M]

Eligible games: both teams with 8 earlier games (463 games, to Dec 22; Over 9.5 hit 39 times, 8.4%). Test games: four two-week blocks from Oct 27 (413 games). Tercile cut points and tercile rates come from eligible games before each block. Test-set base rates: NO Over 8.5 81.4%, NO Over 9.5 91.5% (35 busts), NO Over 10.5 93.2%, YES Over 3.5 87.9%.

Features (definitions in §8): `xev` expected even-strength xG for the game; `stx` expected power-play xG; `ppsec` expected power-play seconds; `ppr2` power-play against penalty-kill rate; `gcur`, `gpri`, `gcmb` the two starters' GSAx per shot from this season, last season, and both (higher is better goaltending).

Hit rate of the leg by tercile (low / middle / high value of the feature), with games per tercile:

| Feature | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 | YES Over 3.5 | r with total |
|---|---|---|---|---|---|---:|
| `xev` | 151 / 141 / 121 | 80.8 / 80.9 / 82.6 | 90.7 / 92.9 / 90.9 | 92.7 / 92.9 / 94.2 | 84.8 / 90.1 / 89.3 | +0.035 |
| `stx` | 113 / 151 / 149 | 81.4 / 80.8 / 81.9 | 92.0 / 90.7 / 91.9 | 93.8 / 92.1 / 94.0 | 85.8 / 88.7 / 88.6 | +0.016 |
| `ppsec` | 247 / 109 / 57 | 81.0 / 79.8 / 86.0 | 91.5 / 89.9 / 94.7 | 93.1 / 90.8 / 98.2 | 89.1 / 86.2 / 86.0 | +0.016 |
| `ppr2` | 77 / 128 / 208 | 81.8 / 81.3 / 81.3 | 93.5 / 88.3 / 92.8 | 94.8 / 89.8 / 94.7 | 83.1 / 90.6 / 88.0 | +0.008 |
| `gcur` | 137 / 139 / 137 | 78.8 / 80.6 / 84.7 | 92.7 / 89.9 / 92.0 | 94.2 / 90.6 / 94.9 | 84.7 / 91.4 / 87.6 | −0.026 |
| `gpri` | 125 / 160 / 128 | 80.8 / 83.1 / 79.7 | 92.0 / 93.1 / 89.1 | 92.8 / 93.8 / 93.0 | 87.2 / 91.9 / 83.6 | −0.054 |
| `gcmb` | 132 / 150 / 131 | 80.3 / 82.0 / 81.7 | 92.4 / 93.3 / 88.5 | 93.2 / 94.7 / 91.6 | 87.9 / 87.3 / 88.5 | −0.055 |

The correlation column uses all 463 eligible games; its standard error is about 0.047. No row is monotone on the 9.5 rung. The one consistent-looking row is `gcur` on Over 8.5 (78.8 → 84.7), 5.9 points with a standard error near 4.7.

Brier score of the walk-forward tercile-rate model minus the base rate (positive means the feature made the forecast worse), ± date-clustered standard error:

| Feature | Over 8.5 (base 0.15296) | Over 9.5 (base 0.07776) | Over 10.5 (base 0.06338) | 3 or fewer (base 0.10693) |
|---|---|---|---|---|
| `xev` | +0.00008 ± 0.00043 | +0.00008 ± 0.00022 | +0.00018 ± 0.00015 | +0.00039 ± 0.00040 |
| `stx` | +0.00094 ± 0.00090 | +0.00027 ± 0.00040 | +0.00028 ± 0.00026 | +0.00039 ± 0.00039 |
| `ppsec` | +0.00077 ± 0.00096 | +0.00054 ± 0.00054 | +0.00072 ± 0.00044 | +0.00034 ± 0.00048 |
| `ppr2` | +0.00090 ± 0.00099 | −0.00005 ± 0.00033 | +0.00011 ± 0.00019 | +0.00045 ± 0.00039 |
| `gcur` | +0.00104 ± 0.00057 | +0.00096 ± 0.00052 | +0.00043 ± 0.00043 | −0.00009 ± 0.00025 |
| `gpri` | +0.00050 ± 0.00074 | +0.00003 ± 0.00018 | +0.00016 ± 0.00026 | −0.00015 ± 0.00079 |
| `gcmb` | +0.00030 ± 0.00050 | +0.00027 ± 0.00016 | +0.00034 ± 0.00017 | +0.00056 ± 0.00033 |

Twenty-five of 28 cells are worse than the base rate and none is better by one standard error. **No feature in the feed, in twin form, improves the tail-total forecast.**

Other cells checked: both starters with negative combined GSAx (88 games, Over 9.5 11.4%) against one (225, 5.3%) and none (150, 11.3%), not monotone; a large even-strength mismatch between the teams (top third, 155 games, 8.4%) against the rest (308, 8.4%).

This agrees with the three-season result in CLA-084, where prior-season GSAx showed 2.6 points on the 10.5 rung (z = 2.0), carried no weight once starter quality was in the model, and a four-input logistic did not beat the base rate on any rung [R].

### 4.2 Audit of the production xG vetoes with a real xG twin [M]

The booster builder refuses an NHL total leg when the two teams' RAPM `xGF + xGA` sum exceeds 0.05 and when the matchup is among the five highest on the slate (`tail_total_boosters.py:37-39, 870-895`). CLA-094 audited these with a shot-volume stand-in [R]; this is the first audit with an xG-based twin.

| Rule (twin form) | Group | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 |
|---|---|---:|---:|---:|---:|
| Top five `xev` on slates of more than five eligible games | Vetoed | 175 | 80.6 | 90.9 | 93.7 |
| | Kept | 188 | 80.9 | 91.0 | 92.0 |
| Top 26% of `xev` (in-sample cut 4.394) | Vetoed | 121 | 83.5 | 91.7 | 95.9 |
| | Kept | 342 | 79.5 | 91.5 | 92.4 |

The slate-rank rule removes 48% of games on those slates and the kept games hit at the same rate. Neither rule earns its cost in candidates.

### 4.3 Special teams over three seasons [M]

Eligible: 3,433 games of 2023-24 to 2025-26 with 10 earlier games for both teams. `ppo_x` is expected power-play chances, `conv` the matchup conversion index, `st_x` expected power-play goals (§8).

**After the fact, special teams decide the tail:**

| Power-play goals in the game | Games | Mean total | Over 8.5 | Over 9.5 | Over 10.5 | 3 or fewer |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 1,050 | 5.12 | 7.7% | 2.3% | 1.4% | 26.8% |
| 1 | 1,237 | 5.95 | 12.6% | 4.0% | 1.9% | 11.9% |
| 2 | 729 | 6.92 | 24.8% | 11.0% | 7.3% | 4.4% |
| 3 or more | 417 | 8.06 | 41.5% | 20.1% | 14.6% | 0.5% |

**Before the game, almost none of it is predictable at game level:** expected against realised power-play goals r = 0.042; expected against realised chances r = 0.184; `st_x` against final total r = 0.004; `ppo_x` r = 0.022; `conv` r = −0.011.

Walk-forward terciles (test seasons 2024-25 and 2025-26, 2,287 games, 154 Over 9.5 busts; cut points from earlier seasons):

| Feature | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 | Brier change on 9.5 (base 0.06283) |
|---|---|---|---|---|---|
| `ppo_x` | 1,473 / 653 / 161 | 82.9 / 84.2 / 82.0 | 92.8 / 94.0 / 94.4 | 95.6 / 96.2 / 96.9 | +0.00001 ± 0.00005 |
| `conv` | 758 / 723 / 806 | 80.2 / 83.7 / 85.6 | 92.1 / 93.9 / 93.8 | 95.5 / 96.0 / 96.0 | +0.00024 ± 0.00013 |
| `st_x` | 1,080 / 753 / 454 | 81.9 / 85.1 / 83.0 | 93.0 / 94.2 / 92.5 | 96.3 / 95.9 / 94.7 | −0.00000 ± 0.00010 |

`conv` runs the wrong way (better power plays against worse penalty kills, fewer overs) and makes the forecast worse out of sample, which is what noise looks like. A within-slate version (top two `st_x` on slates of six or more, 2,792 games): Over 9.5 6.9% for the top two (548 games) against 7.0% for the rest. The referee-crew index was already a null in CLA-084 (92.6 / 93.1 / 92.7 by tercile) [R].

The uneven tercile sizes for `ppo_x` are a drift artefact: league chances per game went 5.88, 5.28, 5.64 across the three seasons, so cut points from one season misplace the next.

### 4.4 Why the game total does not respond [M]

At team level the same twin does predict goals (926 team-games, 2026-27):

| Split of the opponent or matchup | Low | Middle | High | r |
|---|---:|---:|---:|---:|
| Goals scored, by opponent even-strength xG against | 2.49 ± 0.09 | 2.85 ± 0.09 | 3.10 ± 0.10 | +0.126 |
| Power-play goals, by own power-play rate × opponent penalty-kill rate | 0.51 ± 0.04 | 0.63 ± 0.05 | 0.76 ± 0.05 | +0.127 |
| Goals conceded, by own starter's combined GSAx (worst to best) | 2.93 ± 0.09 | 2.78 ± 0.10 | 2.73 ± 0.10 | −0.061 |

A side scores 0.6 more goals against a leaky opponent than against a tight one. But good teams are high on xG for and low on xG against (r = −0.43 across team-games), so in most matchups one side's expectation rises as the other's falls (r = −0.43 between the two sides' expectations). The sum `xev` has an SD of 0.11 goals; the final total has an SD of 2.39. **These features say who scores, not how many goals there are.** That points them at skater legs.

GSAx is the weakest of the three even at team level: 0.2 goals between worst and best tercile (z about 1.5), and no difference in the 6+ goals-against tail (5.8%, 5.2%, 6.1%).

---

## 5. Skater legs on the ladder

### 5.1 Design

`CLA-083_scripts/nhl_legs.jsonl` holds one row per skater-game and rung with a baseline probability `p0` from the player's own shrunk prior rate (Poisson for points and goals, negative binomial for shots). It has no opponent term, so the residual `hit − p0` shows what a feature adds. Rows used: 88,875 (points 1+ to 3+, goals 1+ and 2+, shots 2+ to 5+; 9,875 skater-games), Nov 12 to Dec 22, in four date blocks; 7,429 skater-games per rung in test blocks 2 to 4. Features for a skater on team T against opponent O:

- `og`: O's starter, combined GSAx per shot (low = weaker goalie).
- `oxa`: O's even-strength xG against per game (high = leaky).
- `opk`: O's penalty-kill xG against per 60. `ppr`: T's power-play xG per 60. `ppsx`: T's expected power-play seconds.
- `stxt`: T's expected power-play xG in this game.
- PP1: the skater's share of his team's power-play shot attempts is 0.12 or more (CLA-083 flag).

### 5.2 Walk-forward terciles [M]

Cut points from earlier blocks. Cells are `hit − p0` in points, low / middle / high tercile, with the high-minus-low gap ± date-clustered standard error.

| Feature | Rung | All skaters | Gap | PP1 skaters | Gap |
|---|---|---|---:|---|---:|
| `og` goalie GSAx | Points 1+ | +0.6 / −1.5 / −1.8 | −2.3 ± 1.6 | +4.1 / +0.6 / +0.3 | −3.8 ± 3.3 |
| | Points 2+ | −0.5 / −0.8 / −1.1 | −0.6 ± 1.0 | +1.4 / −1.9 / −1.0 | −2.4 ± 2.8 |
| | Points 3+ | −0.3 / +0.1 / −0.4 | 0.0 ± 0.5 | +0.1 / −1.1 / −0.3 | −0.3 ± 1.6 |
| | Goals 1+ | +0.5 / −0.3 / −0.3 | −0.8 ± 0.8 | +4.0 / +0.6 / +4.4 | +0.4 ± 2.8 |
| | Shots 4+ | −0.1 / +0.3 / −0.3 | −0.3 ± 0.8 | +0.3 / +2.8 / −1.0 | −1.3 ± 2.3 |
| `oxa` opponent xG against | Points 1+ | −2.6 / −1.9 / +1.7 | **+4.2 ± 1.8** | −3.4 / +1.6 / +7.3 | **+10.7 ± 3.5** |
| | Points 2+ | −2.2 / −1.1 / +0.9 | **+3.1 ± 0.9** | −5.1 / +0.2 / +4.3 | **+9.4 ± 2.4** |
| | Points 3+ | −0.7 / −0.3 / +0.3 | +0.9 ± 0.4 | −1.7 / −1.0 / +1.4 | +3.1 ± 1.3 |
| | Goals 1+ | −0.9 / −0.5 / +1.3 | +2.2 ± 0.9 | 0.0 / +2.7 / +6.7 | +6.7 ± 2.8 |
| | Shots 3+ | −2.2 / +1.2 / +1.3 | +3.5 ± 1.1 | −2.8 / +4.7 / +5.5 | +8.4 ± 2.7 |
| | Shots 4+ | −1.3 / +0.5 / +1.0 | +2.2 ± 0.8 | −3.5 / +1.0 / +4.8 | +8.2 ± 2.1 |
| `stxt` team power-play xG | Points 1+ | −1.1 / −2.1 / +0.4 | +1.5 ± 2.2 | +1.3 / −0.6 / +4.5 | +3.2 ± 3.8 |
| | Points 2+ | −1.2 / −1.5 / +0.3 | +1.5 ± 1.3 | −2.1 / −2.0 / +3.3 | +5.5 ± 2.9 |
| | Points 3+ | −0.6 / −0.2 / +0.2 | +0.9 ± 0.5 | −2.0 / −0.3 / +1.6 | +3.6 ± 1.7 |
| | Shots 3+ | −1.4 / −0.2 / +1.6 | +3.0 ± 1.1 | −1.0 / +0.8 / +7.2 | +8.1 ± 3.2 |
| | Shots 4+ | −1.2 / −0.5 / +1.8 | +3.0 ± 1.0 | −1.6 / −1.7 / +5.7 | +7.4 ± 2.3 |
| `opk` opponent penalty kill | Points 2+ | −1.3 / −1.5 / +0.1 | +1.4 ± 1.2 | −3.3 / −0.7 / +1.8 | +5.1 ± 2.5 |
| | Points 3+ | −0.6 / −0.2 / 0.0 | +0.6 ± 0.5 | −2.8 / +0.3 / +0.7 | +3.5 ± 1.7 |

Hit rates behind the bold cells: points 1+ 34.3% / 35.2% / 38.6% (all skaters) and 51.4% / 55.8% / 62.7% (PP1); points 2+ 7.4% / 8.7% / 10.7% and 15.0% / 19.9% / 25.0%.

Reading: goalie GSAx does nothing. Opponent xG against moves every rung the expected way, most for PP1 skaters. Team power-play xG moves PP1 skaters on shots and on the 3+ points rung. 84 tercile comparisons were run in this table's full version (six rungs, two skater sets, seven features); the largest z is 3.9, where a Bonferroni bar for 84 tests is about 3.4.

### 5.3 The block table changes the reading [M]

Fixed cut points from block 1 (Nov 12 to 22): `oxa` 2.098 and 2.212; `stxt` 0.555 and 0.626. High-minus-low gap in `hit − p0` by test block:

| Effect | Rung | Nov 23–Dec 3 | Dec 4–13 | Dec 14–22 |
|---|---|---:|---:|---:|
| `oxa`, all skaters | Points 1+ | +0.3 | **+12.7** | 0.0 |
| | Points 2+ | +0.6 | **+7.3** | +1.7 |
| | Points 3+ | +0.8 | +1.9 | 0.0 |
| | Goals 1+ | +1.3 | +5.4 | 0.0 |
| `stxt`, PP1 skaters | Points 2+ | +4.5 ± 2.9 | +13.8 ± 5.7 | −2.2 ± 4.9 |
| | Points 3+ | +5.1 ± 2.2 | +8.2 ± 3.2 | −3.3 ± 2.1 |
| | Shots 3+ | +2.8 ± 7.2 | +12.8 ± 4.4 | +4.8 ± 5.3 |
| | Shots 4+ | +4.6 ± 4.0 | +10.8 ± 3.3 | +3.3 ± 4.8 |

The pooled `oxa` effect on points is one ten-day block. Clustering by date or by team (32 clusters: points 2+ gap 3.2 ± 1.0) does not catch this, because the same few leaky teams gave up goals for ten days running. The underlying team-level relation is steadier, positive in all five periods, but its size swings from +0.2 to +1.3 goals:

| Period | Goals vs tight opponent | Goals vs leaky opponent | Gap |
|---|---:|---:|---:|
| Oct 20–Nov 11 | 2.57 (109) | 3.15 (114) | +0.58 ± 0.21 |
| Nov 12–22 | 2.55 (49) | 3.25 (53) | +0.70 ± 0.34 |
| Nov 23–Dec 3 | 2.52 (61) | 2.76 (54) | +0.24 ± 0.32 |
| Dec 4–13 | 2.29 (59) | 3.55 (53) | +1.26 ± 0.31 |
| Dec 14–22 | 2.62 (60) | 2.82 (51) | +0.20 ± 0.30 |

So the honest size is closer to the quiet blocks (about +1 point on points 2+) than to the pooled +3.

### 5.4 Walk-forward offsets, Brier and calibration [M]

A logit offset per cell is learned on earlier blocks and applied to the next block. Baseline: the ladder plus one global offset. Brier change (negative is better) ± date-clustered standard error, 7,429 test rows per rung:

| Cells | Points 1+ (0.21375) | Points 2+ (0.07669) | Points 3+ (0.01829) | Goals 1+ (0.12793) | Shots 3+ (0.15332) | Shots 4+ (0.08234) |
|---|---|---|---|---|---|---|
| `oxa` tercile | +0.00034 ± 0.00065 | −0.00014 ± 0.00017 | −0.00002 ± 0.00005 | −0.00012 ± 0.00015 | −0.00021 ± 0.00020 | −0.00009 ± 0.00010 |
| `oxa` × PP1 | +0.00017 ± 0.00065 | −0.00001 ± 0.00025 | −0.00003 ± 0.00005 | −0.00027 ± 0.00020 | −0.00034 ± 0.00024 | −0.00011 ± 0.00011 |
| `stxt` tercile | +0.00030 ± 0.00029 | +0.00009 ± 0.00013 | +0.00005 ± 0.00004 | +0.00020 ± 0.00009 | −0.00005 ± 0.00005 | +0.00004 ± 0.00008 |
| `og` tercile | −0.00005 ± 0.00020 | +0.00030 ± 0.00019 | +0.00006 ± 0.00006 | +0.00002 ± 0.00009 | +0.00003 ± 0.00009 | +0.00005 ± 0.00005 |

No cell improves the forecast by two standard errors (the only cell beyond two is `stxt` on goals 1+, and it is worse). The `oxa` cells improve five of six rungs by a hair; goalie GSAx worsens five of six.

Calibration of the `oxa` × PP1 cell model on points 2+ (test rows): the cells sort correctly, and the offset overshoots where it was learned on the hot block.

| Cell | Legs | Observed | Ladder | Cell model |
|---|---:|---:|---:|---:|
| PP1, tight opponent | 555 | 15.3% | 19.9% | 18.5% |
| PP1, middle | 359 | 19.8% | 19.6% | 19.4% |
| PP1, leaky opponent | 489 | 24.9% | 20.4% | 27.2% |
| Other, tight | 2,314 | 5.5% | 7.0% | 5.9% |
| Other, middle | 1,591 | 6.2% | 7.4% | 7.3% |
| Other, leaky | 2,121 | 7.4% | 7.1% | 7.2% |

### 5.5 Expected goals against the plain goals-against number [M]

CLA-083 already carried the opponent's goals allowed per game (`oga`). The two correlate 0.62. With block-1 cut points, high-minus-low gap in blocks 2 to 4:

| Rung | `oga` (goals) | `oxa` (expected goals) |
|---|---:|---:|
| Points 1+ | +2.9 ± 2.1 | +4.3 ± 1.8 |
| Points 2+ | +2.4 ± 1.3 | +3.2 ± 0.9 |
| Points 3+ | +0.2 ± 0.6 | +0.9 ± 0.4 |
| Goals 1+ | +1.5 ± 1.1 | +2.2 ± 0.9 |

The xG version is the sharper of the two on every rung. Inside the middle goals-against tercile the xG split is +1.8 ± 2.7 on points 1+ and +0.2 ± 1.6 on points 2+, so the two cannot be told apart cleanly at this sample size. Use the xG version; do not stack both.

### 5.6 Ninety-percent ceilings and floors on the ladder [M]

NO legs the ladder puts at 90% or better (`p0 ≤ 0.10`), blocks 2 to 4. Cells: legs, NO hit rate, ladder NO probability.

| Leg | Split | Low | Middle | High |
|---|---|---|---|---|
| NO points 2+ | `oxa` | 1,957: 95.9 (95.2) | 1,146: 95.7 (95.2) | 1,712: 94.2 (95.3) |
| NO points 3+ | `oxa` | 2,887: 98.8 (98.3) | 1,744: 98.3 (98.2) | 2,546: 97.9 (98.3) |
| NO points 3+, PP1 only | `stxt` | 530: 97.7 (96.1) | 339: 95.3 (95.4) | 314: **92.0 (95.0)** |
| NO shots 4+ | `stxt` | 2,055: 96.7 (95.4) | 1,225: 95.8 (95.5) | 1,332: 94.7 (95.7) |
| NO shots 5+ | `oxa` | 2,674: 97.8 (97.1) | 1,577: 97.5 (97.2) | 2,368: 97.2 (97.2) |

The one cell that falls materially short of 90%-plus calibration is NO 3+ points on a power-play-unit skater whose team has high expected power-play xG: 92.0% against 95.0% (3.0 points, binomial standard error 1.5). Everything else stays within about one point of the ladder.

YES floors: no ladder leg for shots 2+ or higher reaches `p0 ≥ 0.90`; at `p0 ≥ 0.80` there are 88 legs (hit 88.6% against 82.8%). None of these features creates an NHL skater YES floor at 90%.

---

## 6. Real Kalshi points legs

### 6.1 Sample [M]

2,136 graded tracker legs with a last pre-game ask (Dec 3 to 21, 14 slate dates); 2,066 joined to the feature table (96.7%). All but 54 are NO legs. Baseline against the ask:

| Leg | Legs | Hit | Ask | Hit − ask (± date-clustered SE) |
|---|---:|---:|---:|---:|
| NO 1+ | 266 | 68.4% | 71.6% | −3.2 ± 3.0 |
| NO 2+ | 1,505 | 84.7% | 84.1% | +0.6 ± 1.2 |
| NO 2+, ask 0.90+ | 429 | 92.3% | 92.4% | −0.1 ± 1.0 |
| NO 3+ | 241 | 86.7% | 90.4% | **−3.7 ± 1.3** |
| NO 3+, ask 0.90+ | 157 | 89.2% | 92.8% | −3.6 ± 2.3 |

NO 3+ legs ran 3.7 points under their ask over these 14 dates, with or without any filter. CLA-110 saw the same sign in the subset against backups (39 legs, 79.5% at a 90.6c ask) [R].

### 6.2 Goalie GSAx and special teams [M]

In-sample terciles (the cut points are plain terciles of the leg set, not tuned). Hit − ask in points:

| Feature | NO 2+ (about 500 legs per cell) | NO 3+ (about 80 per cell) |
|---|---|---|
| Opposing goalie GSAx (weak → strong) | +1.9 ± 1.9 / −1.1 ± 2.2 / +1.0 ± 1.9 | −3.8 ± 4.5 / −2.1 ± 3.7 / −5.1 ± 2.5 |
| Opponent penalty-kill xG against | +0.1 ± 2.1 / +1.7 ± 1.7 / −0.1 ± 2.5 | −3.8 ± 4.5 / −4.9 ± 4.2 / −2.3 ± 4.1 |
| Team expected power-play xG | +1.2 ± 3.1 / +2.8 ± 2.0 / −2.2 ± 2.7 | −2.9 ± 3.6 / −8.2 ± 4.1 / −0.2 ± 3.3 |
| Own power-play xG rate | +0.6 ± 2.7 / +1.3 ± 1.9 / −0.2 ± 2.5 | −5.9 ± 4.0 / −0.6 ± 3.5 / −4.6 ± 4.3 |

Nothing here. PP1 skaters on NO 2+: 573 legs, 80.5% against a 78.5c ask (+1.9 ± 1.5); the market prices the power-play role.

### 6.3 Opponent expected goals against, with out-of-sample cut points [M]

Cut points 2.097 and 2.213 come from ladder rows dated before Dec 3, so no real leg contributed to them.

| Leg set | Tight opponent | Middle | Leaky opponent |
|---|---|---|---|
| All NO points legs | 778: 86.2% vs 83.4c, **+2.9 ± 1.6** | 434: 83.6% vs 83.6c, 0.0 ± 2.8 | 800: 79.0% vs 82.8c, **−3.8 ± 1.8** |
| NO 2+ | 600: 88.7% vs 84.7c, +3.9 ± 2.0 | 320: 85.0% vs 84.6c, +0.4 ± 3.1 | 585: 80.5% vs 83.2c, −2.7 ± 1.9 |
| NO 2+, ask 0.90+ | 155: 95.5% vs 92.4c, +3.1 ± 1.9 | 99: 94.9% vs 92.7c, +2.2 ± 1.6 | 175: 88.0% vs 92.2c, −4.2 ± 2.7 |
| NO 2+, PP1 skaters | 262: 86.6% vs 80.6c, +6.0 ± 2.0 | 110: 80.0% vs 78.3c, +1.7 ± 4.0 | 201: 72.6% vs 75.8c, −3.2 ± 3.3 |
| NO 3+ | 72: 90.3% vs 91.2c, −0.9 ± 4.2 | 50: 88.0% vs 90.1c, −2.1 ± 6.6 | 119: 84.0% vs 90.0c, −5.9 ± 2.7 |
| NO 3+, ask 0.90+ | 54: 94.4% vs 93.5c, +0.9 ± 3.9 | 34: 88.2% vs 92.2c, −4.0 ± 7.9 | 69: 85.5% vs 92.5c, −7.0 ± 3.8 |
| NO 1+ | 106: 69.8% vs 70.6c, −0.8 ± 5.6 | 64: 73.4% vs 73.4c, 0.0 ± 5.2 | 96: 63.5% vs 71.6c, −8.0 ± 5.6 |

- Pooled tight-minus-leaky gap in hit − ask: 6.7 points, standard error about 2.4 (treating the two cells as independent), z about 2.7. On the 0.90+ NO 2+ legs: 7.3 ± 3.2.
- The ask moves 1.5 cents from tight to leaky on NO 2+ (84.7c to 83.2c) and production `cal_p` moves 1.3 points (85.7, 85.5, 84.4). The realised hit rate moved 8.2. Neither the market nor our model carried much of an opponent-defence term in this window.
- **Stability:** on NO 2+, Dec 3 to 12 (ten dates): tight +4.7 ± 1.9 (459 legs), leaky −5.3 ± 1.8 (461). Dec 13 to 21 (four dates): tight +1.4 ± 5.9 (141), leaky **+7.0 ± 1.8** (124). NO 3+ flipped the same way (leaky −9.7 on 91 legs, then +6.4 on 28). The first ten dates overlap the hot block of §5.3 and hold about three-quarters of the tight and leaky legs.

### 6.4 Dabble [M]

445 graded NHL Dabble legs (Oct 28 to Dec 17), all joined. Less legs by opponent label: tight 71.8% (124), middle 67.3% (113), leaky 68.7% (115). Points Less: 53.8% (26), 57.1% (21), 52.0% (25). Nothing at this size, so no change to how the 16 legs of a Dabble slip are chosen.

---

## 7. What to do

| Item | Decision | Why |
|---|---|---|
| Goalie GSAx (vendor `EVD_GAR`, `SHD_GAR`, or the twin) as a veto or probability input for totals or skater legs | **Do not use.** Keep logging it in the shadow row | Null in §4.1, §5.2, §5.4, §6.2 and in CLA-084 and CLA-110 [R] |
| Production xG vetoes on NHL totals (`nhl_high_event_xg`, top-5-of-slate) | **Recommend demoting to logged flags.** Owner's decision; no code was edited | Vetoed 90.9% against kept 91.0% on NO Over 9.5 while removing 48% of slate games (§4.2); same conclusion as the shot-volume audit in CLA-094 [R] |
| Special-teams veto or tilt on totals | **Do not add** | Unpredictable at game level (§4.3) |
| Opponent-defence label on skater points legs | **Shadow only**, plus one free use: as a tie-break when ranking replacement players | Real but block-dependent (§5.3, §6.3) |
| `ST_HOT` flag (PP1 skater, team power-play xG in the top third) on NO 3+ points and NO 4+ shots | **Shadow only** | 92.0% against 95.0% on the ladder; no real-leg test possible yet |
| YES skater props | No change. `*PROT` stays on every YES player prop; none is added here | No 90% floor exists (§5.6) |

**The tie-break.** The standing rule says that when a safer ceiling rung is at its exposure cap the builder takes a different player, never a tighter rung. When it does, rank the eligible replacement players so that those facing a TIGHT opponent come first and those facing a LEAKY opponent come last. This changes no probability and no cap. If the effect is zero it costs nothing; if it is what §6.3 measured it is worth several points of hit rate on that leg.

**In dollars, if §6.3 held exactly.** Per $100 staked on single 0.90+ NO 2+ legs: leaky-opponent legs returned 88.0 / 92.2, a loss of $4.56; tight-opponent legs returned 95.5 / 92.4, a gain of $3.35. In a $20 six-leg parlay of 92c legs (payout $32.98), swapping one leaky leg for a tight one moves expected value from $19.13 to $20.76, about $1.63 per ticket. These are the upper end; the quiet blocks imply roughly a third of that.

---

## 8. Feature definitions and thresholds

All state is season-to-date from games on earlier dates. A feature is null until both teams have 8 games.

| Name | Definition | Source |
|---|---|---|
| Shot xG | Bin rate `(goals + 40·band_rate) / (shots + 40)`; `band_rate = (band goals + 50·league) / (band shots + 50)`; bin = strength class, distance band (cuts 8, 15, 22, 30, 40, 55 ft from the net at x = 89), angle band (cuts 25°, 50°), rebound (same-side unblocked shot within 3 s) | Play-by-play |
| `xf`, `xa` | Team even-strength xG for and against per game: `(sum + 10·league mean) / (games + 10)`; league mean 2.168 on Dec 22 | Twin |
| `pp60`, `pk60` | Power-play xG for and penalty-kill xG against per 60: `(sum + 3000·league rate) / (seconds + 3000) · 3600`; league 6.766 | Twin |
| `pps`, `pks` | Power-play and short-handed seconds per game, shrunk with 10 games; league 309.9 | Twin |
| `xev` | `(xf_h + xa_a + xf_a + xa_h) / 2` | Twin |
| `stxt` | `((pps_T + pks_O) / 2) / 3600 · pp60_T · pk60_O / 6.766` | Twin |
| `st_xg` | `stxt` summed over both sides | Twin |
| Goalie `cur` | `(xGA − GA) / (shots faced + 1000)` this season | Twin |
| Goalie `cmb` | `((xGA − GA) + 0.5·(xg − g)_prior) / (shots + 0.5·ush_prior + 1500)`; without a prior season `(xGA − GA) / (shots + 1500)` | Twin + MoneyPuck prior season |
| `ppo_x`, `conv`, `st_x` | Three-season chance-based versions (README program P3) | Referee file |
| PP1 | Skater's share of team power-play shot attempts ≥ 0.12 | CLA-083 |

Thresholds (twin scale; shadow use only):

| Label | Rule | Share of legs in §6.3 |
|---|---|---:|
| `TIGHT` | opponent `xa` < 2.0975 | 39% |
| `MID` | 2.0975 ≤ `xa` < 2.2126 | 22% |
| `LEAKY` | `xa` ≥ 2.2126 | 40% |
| `ST_HOT` | PP1 and `stxt` ≥ 0.6259 | about 6% of points legs |

**Vendor form for daily use.** From the day's RAPM file: team value = ice-time-weighted mean of skater `xGA/60` (what `load_evolving_hockey_xg` already returns as `xga`); rank the 32 teams; lowest 11 are `TIGHT`, highest 11 `LEAKY`. A within-snapshot rank is used because fixed levels drift between seasons (§4.3, and CLA-094 [R]). Map `L.A`, `N.J`, `S.J`, `T.B` and strip parenthesised positions from names first. Log both labels; they agreed on 25 of 32 teams on Dec 22.

**Shadow probability.** For a points leg with model `P(YES)` = p: `p_no_shadow = 1 − sigmoid(logit(p) + offset)`, with offsets set at half of the pooled values in §5.4 because one of three blocks carries the effect. That halving is my judgment, not a fitted number.

| Skater | TIGHT | MID | LEAKY |
|---|---:|---:|---:|
| PP1 | −0.16 | 0 | +0.13 |
| Other | −0.13 | 0 | 0 |

(Pooled values before halving: −0.32, +0.26, −0.26, +0.04.) Example: model P(YES 2+) = 0.08 for a PP1 skater against a LEAKY opponent gives `p_no_shadow` = 0.910 instead of 0.920.

---

## 9. Pseudocode

```
build_state(games sorted by (date, game_id)):
    for g in games:
        for shot in g.unblocked_non_empty_net_shots:
            shot.xg = bin_rate(state, key(shot))          # from earlier games only
        emit pre-game features for g from state           # team_features, goalie_features
        update bins, goalie sums, team sums, league sums with g

label(team O) = TIGHT if xa_O < 2.0975 else LEAKY if xa_O >= 2.2126 else MID   # null if either team < 8 games

for each candidate skater leg (player on T vs O), at build time, after goalies are confirmed:
    row.opp_def_label        = label(O)                    # twin
    row.opp_def_label_vendor = rank label from today's RAPM file
    row.team_pp_xg           = stxt(T, O)
    row.st_hot               = PP1(player) and team_pp_xg >= 0.6259
    row.opp_goalie_gsax_cmb  = cmb(confirmed starter of O) # logged, never acted on
    row.p_no_shadow          = 1 - sigmoid(logit(p_yes_model) + OFFSET[pp1][label])   # points legs only
    row.action               = LOG_ONLY

replacement ordering (existing cap rule, unchanged otherwise):
    when a ceiling rung is at its exposure cap -> candidates = other players at the same rung
    sort candidates by (label == LEAKY, st_hot, existing rank)     # TIGHT and not-hot first
```

Prototype: `CLA-120_scripts/cla120_nhl_xg_st_shadow.py` (`XgState`, `opp_def_label`, `team_pp_xg`, `shadow_leg_row`, `shadow_game_row`, `vendor_team_xga_rank`, `--selftest` with eleven golden checks from the jq passes). It has not been run.

---

## 10. Shadow-output schema

One JSONL file per slate date, `research/shadow/cla120_nhl_xg_st/<YYYY-MM-DD>.jsonl`, written once at build time after goalie confirmation and completed at grading. Rows are never read by the placer.

Leg row (`schema: "cla120.nhl_xg_st.leg.v1"`):

| Field | Type | Note |
|---|---|---|
| `asof_utc`, `tip_utc` | string | `asof_utc` must precede `tip_utc`; rows that do not are dropped at scoring |
| `ticker`, `game_id`, `player`, `team`, `opp` | string | Kalshi ticker and NHL game id |
| `stat`, `rung`, `side` | string, int, string | `points` / `shots` / `goals`; `yes` / `no` |
| `ask`, `bid`, `cal_p`, `p_yes_model` | number | Last pre-build quote and production probabilities |
| `own_games`, `opp_games` | int | Games behind the features |
| `opp_xa`, `opp_def_label`, `opp_def_label_vendor` | number, string, string | `TIGHT` / `MID` / `LEAKY` / `NA` |
| `opp_pk60`, `own_pp60`, `exp_pp_sec`, `team_pp_xg` | number | Special-teams inputs |
| `pp_share`, `pp1`, `st_hot` | number, bool, bool | |
| `opp_goalie_id`, `opp_goalie_gsax_cmb`, `opp_goalie_fa` | int, number, int | Logged only |
| `p_no_shadow` | number or null | Points legs only |
| `placed`, `stake_usd` | bool, number | Whether the leg went into a ticket and the ticket stake in dollars |
| `action` | string | Always `LOG_ONLY` until promotion |
| `result`, `graded_utc` | string, string | `yes` / `no`, filled at settlement |

Game row (`schema: "cla120.nhl_xg_st.game.v1"`): `asof_utc`, `game_id`, `home`, `away`, `tip_utc`, `xev`, `st_xg`, `exp_pp_sec`, `gsax_cmb_sum`, `veto_would_fire` (the production xG veto decision and reason string, copied), `consensus_total`, `action`, `total`, `graded_utc`.

Example leg row (WPG @ MIN on Dec 26; team features from the Dec 22 state; the player, quotes, model probability and power-play share are placeholders, not observed):

```json
{"schema":"cla120.nhl_xg_st.leg.v1","asof_utc":"2026-12-26T23:10:00Z","tip_utc":"2026-12-27T00:00:00Z",
 "ticker":"KXNHLPTS-<event>-<player>-2","game_id":"2026020608","player":"<name>","team":"MIN","opp":"WPG",
 "stat":"points","rung":2,"side":"no","ask":null,"bid":null,"cal_p":null,"p_yes_model":0.08,
 "own_games":null,"opp_games":null,"opp_xa":2.386,"opp_def_label":"LEAKY","opp_def_label_vendor":"LEAKY",
 "opp_pk60":8.2,"own_pp60":7.5,"exp_pp_sec":null,"team_pp_xg":null,"pp_share":0.15,"pp1":true,"st_hot":null,
 "opp_goalie_id":null,"opp_goalie_gsax_cmb":null,"opp_goalie_fa":null,"p_no_shadow":0.9099,
 "placed":false,"stake_usd":0,"action":"LOG_ONLY","result":null,"graded_utc":null}
```

---

## 11. Promotion and kill criteria

Review after **30 slate dates** of shadow rows (about 3,200 NO 2+ points legs at the December rate, roughly 1,100 per outer label). Score in four consecutive blocks of 7 or 8 dates. All errors date-clustered.

| Candidate | Promote when all hold | Drop when any holds |
|---|---|---|
| **A. LEAKY veto on NO points legs at ask 0.90+** | (1) LEAKY legs hit at least 2.5 points under their ask, z ≤ −2. (2) TIGHT-minus-LEAKY gap in hit − ask ≥ 4 points, z ≥ 2.5. (3) Gap positive in at least 3 of 4 blocks. (4) At least 400 graded legs in each outer label at ask 0.90+ | Gap under 1.5 points, or negative in 2 of 4 blocks |
| **B. `p_no_shadow` replaces the model probability for points legs** | (1) Brier of `p_no_shadow` below Brier of the production probability, paired z ≥ 2, on at least 5,000 tracked legs. (2) Calibration slope between 0.9 and 1.1. (3) In the 0.90+ band, hit rate within 1.5 points of the mean `p_no_shadow` in both outer labels | Paired Brier difference ≥ 0, or the 0.90+ band misses by more than 3 points |
| **C. `ST_HOT` veto on NO 3+ points and NO 4+ shots** | (1) At least 300 graded flagged legs. (2) Flagged legs hit at least 3 points under both their ask and the model, z ≤ −2. (3) Negative in at least 3 of 4 blocks | Shortfall under 1 point |
| **D. Remove the xG vetoes on totals** | Already supported by 363 twin-audited games. To confirm on real decisions: over at least 150 vetoed and 150 kept Over 9.5 candidates, the vetoed set's NO hit rate is not lower by 3 points (z ≥ 2) | If it is lower by that much, keep the vetoes |
| **E. Goalie GSAx** | Not a candidate. Revisit only if a full season of logged rows shows a tercile gap above 3 points on any 0.90+ leg family | |
| Tie-break ordering (§7) | In use from the start; no gate | Remove if A is dropped |

Before promotion A or B is applied, refit the cut points and offsets on all data to that date and state the refit values. A promotion that touches `preplacement_gate.py`, `place_combo.py` or `tail_total_boosters.py` is a Bet Placer change and needs the owner's sign-off.

---

## 12. Worked example: Dec 26 slate, labels as of the Dec 22 state [M]

Team table (twin even-strength xG against per game; twin label / vendor-rank label):

- **TIGHT (13):** CAR 1.934 (T/T), DAL 1.940 (T/T), OTT 1.977 (T/T), FLA 1.983 (T/M), MIN 1.992 (T/T), UTA 2.009 (T/T), WSH 2.046 (T/M), NJD 2.052 (T/T), VGK 2.061 (T/T), TBL 2.063 (T/T), EDM 2.065 (T/T), COL 2.070 (T/T), MTL 2.076 (T/M).
- **MID (7):** DET 2.102 (M/M), LAK 2.132 (M/T), BUF 2.161 (M/M), NYR 2.188 (M/M), BOS 2.191 (M/L), PIT 2.195 (M/M), PHI 2.201 (M/M).
- **LEAKY (12):** ANA 2.217 (L/L), TOR 2.226 (L/M), STL 2.259 (L/M), SJS 2.270 (L/L), CBJ 2.276 (L/L), NYI 2.290 (L/L), CHI 2.337 (L/L), NSH 2.357 (L/L), WPG 2.386 (L/L), VAN 2.396 (L/L), CGY 2.434 (L/L), SEA 2.475 (L/L).

What a NO points ceiling on a skater from each side would have been labelled on the eleven Dec 26 games (label is the opponent's):

| Game | Away skaters face | Home skaters face |
|---|---|---|
| TBL @ FLA | FLA: TIGHT | TBL: TIGHT |
| NYI @ BOS | BOS: MID | NYI: LEAKY |
| NJD @ BUF | BUF: MID | NJD: TIGHT |
| TOR @ MTL | MTL: TIGHT | TOR: LEAKY |
| PIT @ CAR | CAR: TIGHT | PIT: MID |
| DET @ NSH | NSH: LEAKY | DET: MID |
| WPG @ MIN | MIN: TIGHT | WPG: LEAKY |
| CBJ @ WSH | WSH: TIGHT | CBJ: LEAKY |
| VAN @ CGY | CGY: LEAKY | VAN: LEAKY |
| UTA @ LAK | LAK: MID | UTA: TIGHT |
| VGK @ SJS | SJS: LEAKY | VGK: TIGHT |

The state is four days stale (the play-by-play folder ends Dec 22) and the slate is not graded here. It shows the output shape only.

---

## 13. Limits

- **One season for anything xG-based.** The twin exists only for 2026-27 (600 games). The total-tail tests have 35 to 39 Over 9.5 busts; a tercile gap needs to be about 7 points to reach z = 2.
- **Fourteen dates of real legs, points only.** No Kalshi shots or goals legs are in the tracker, so the `stxt` shot findings have no price test.
- **The skater effect is block-dependent** (§5.3, §6.3). The pooled z values overstate certainty.
- **Location-only xG.** A richer model (shot type, rush, score state) could differ, but the vendor's own numbers correlate about 0.9 with this twin at team and goalie level, so a different verdict on the vendor feed is unlikely.
- **Ladder baseline, not the production pmf,** for §5. Production `cal_p` was flat across opponent labels on real legs (§6.3), so the same gap should appear against it, but that was checked only through the 14-date sample.
- **Bin table and same-night games.** Shots from games earlier in the same night's sort order enter the bin table (never the team or goalie sums). The effect on any feature is negligible but it is not zero.
- **No tail-total price test.** Whether Kalshi's Over 9.5 ask already reflects any of this was not tested here.
- **Multiple comparisons.** About 190 comparisons in total (44 on totals, about 130 on ladder legs, about 20 on real legs).
- **The prototype is unexecuted.** Its self-test has not been run.
- Session state of referenced production code: `tail_total_boosters.py` at 1,281 lines, read-only.

## 14. Files

- This report: `research/claude_architect/reports/cla-120_evolving_hockey_gsax_and_special_teams_for_nhl_extreme_total.md`
- `research/claude_architect/reports/CLA-120_scripts/README.md`: fields, the five build programs, the method of every test pass, traps.
- `shots.jsonl`, `gf26.jsonl`, `final_state.json`, `gk_names.jsonl`, `st3.jsonl`, `sk.jsonl`, `sk2.jsonl`, `kl.jsonl`: reusable extracts.
- `cla120_nhl_xg_st_shadow.py`: unexecuted prototype.
