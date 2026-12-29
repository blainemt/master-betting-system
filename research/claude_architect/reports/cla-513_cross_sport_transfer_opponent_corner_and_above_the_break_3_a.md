# CLA-513 — Cross-Sport Transfer: Opponent corner and above-the-break 3 allowance (NBA-05)

Claude Architect, Worker 8 · 2026-12-28 · research / shadow only. No bets, no RFQs, no production edits, no SQLite access. Every number came from inline `jq` (the runner refuses `python3`). Programs, golden values and extracts are in `CLA-513_scripts/` (see its README).

## 0. Verdict (read this first)

| Sport | Analog of "opponent zone-specific attempt allowance × player zone mix" | Does the defence half persist? | Effect vs our baseline | Verdict |
|---|---|---|---|---|
| NBA | The original: corner / above-the-break 3PA allowed (CLA-142/232/327/421) | Attempts yes (slope 0.61); accuracy no | Null on 90%+ threes and points legs; zone weighting = flat index; H1 flag failed on unseen legs | **Reject** (cited, not rerun) |
| **NHL** | **Opponent point-shot (>45 ft) SOG allowance → defencemen SOG** | Weak by game (r 0.11) but real by team (split half 0.32 share, 0.57 per game) | **Defencemen SOG mean +0.14 per SD vs the production v3 pmf, z 4.63; walk-forward test z 3.19; 5v5-only z 3.92; holds at both rinks.** Out of sample: 2+ SOG +5.4 pp, 3+ SOG +5.3 pp vs pmf in the high tercile. Null on 80%+ floors. | **Shadow lead (only real transfer).** No price test possible yet |
| NCAAB | Opponent 3PA-rate allowed (no corner split in data) | Yes, strongly (z 15.7 on realised 3PA rate) | Total vs close: mean priced; tails slightly wider in high-3PA games (over close+15 19.2% vs 14.1%; \|total − close\| z 1.73) | Null for legs; weak shadow note for tail-total NO. NCAAB is excluded from live tickets anyway |
| NFL | Defence target-direction allowance (deep / middle) → receivers | Deep share r 0.22 (n 94); middle share r −0.22; yards per deep target r 0.02 | Receiver yards fit null (n 353, interaction z −0.66, wrong sign) | Null, underpowered (95 games of 2026) |
| NCAAF | Same as NFL | Not measurable: ESPN college text gives direction only on incompletions (7,438 incompletions, 0 completions) | — | Data gap; Kalshi lists no NCAAF player props |
| MLB | Pitcher/defence location allowance × hitter spray or zone profile | Not testable in December (2026 legs spent; 2027 is holdout) | — | Spec only (§4.6) |

**What changes for winning legs:** nothing goes live. The one transferable mechanism is NHL, and it touches **mid-probability defencemen SOG legs (2+, 3+) and NO/less ceilings on defencemen**, not protected floors. It gives no lift on 85%+ legs, so it does not help protected star floors, the combo multiplier, or the 90%+ leg search. It is a candidate **right-tail breakout tilt** and a candidate **pre-bet caution** on defencemen SOG NO ceilings. Out of sample, "less 1.5" hit 56.3% against a 61.7% pmf when the opponent concedes the most point shots. The NBA lesson carries over to every sport: **attempt-location allowance persists, and accuracy allowed does not.**

Multiple testing: about 68 looks in this brief (§9). The NHL defencemen mean effect passes Bonferroni (|z| ≥ 3.38) in-sample (4.63), and so does the 5v5 rebuild (3.92). The leg-level cells (z 2.2–2.96) do not pass.

---

## 1. The idea and what the NBA already showed

NBA-05 (`research/discovery/niche_micro_stats_catalog.md` row 59): weight an opponent's corner and non-corner 3PA allowance by a shooter's own location mix to predict threes and points legs. Four earlier briefs settled it for the NBA:

- **CLA-142** (walk-forward): a defence's 3PA *frequency* allowed carries over (slope 0.61; corner 0.66; above the break 0.55). *Accuracy* allowed does not (slope about −0.25), and makes allowed per game do not (0.05). Zone weighting equalled a flat opponent index. Nothing on 90%+ threes or points legs. A vendor-snapshot leak faked a Brier gain at t ≈ −2.9.
- **CLA-232** (prototype): the H1 flag went 34/34 in-sample, then 4/6 and 10/13 on legs it had not seen.
- **CLA-327 / CLA-326**: rung-1 threes floors sit at their ask, different players' floors are independent, and the wide-open volume flag is unproven.
- **CLA-421** (post-mortem): zone allowance explains no ticket losses. Threes floor misses are accuracy misses, not volume misses.

The general shape to test elsewhere is this: **a defence concedes attempts from a specific location, and the players who live in that location benefit beyond what a flat "opponent allows X" adjustment captures.** CLA-503 and CLA-502 add a precondition. Check first that the defence half persists game to game; most "defence scheme" traits do not.

## 2. Data, holdout and method

- **NHL:** 600 NHL API play-by-play files (`research/nhl/cos050_cos051_2026-12-22/phys/pbp/`, 2026-09-29 to 12-22). Every SOG and goal has coordinates. The baseline is the **production v3 SOG pmf** joined to outcomes in `CLA-068_scripts/joined.jsonl` (12,861 player-games, Oct 21–Dec 21). There are no placed or tracked Kalshi NHL SOG legs (CLA-430: 0 SOG among 1,829 placed NHL legs), and only 24 defencemen SOG legs in the graded Dabble file. So **the NHL baseline is the model, not the price.**
- **NFL:** ESPN play text, `data/raw/grading/espn_nfl_*.json` plus `data/_guardian_backfill/2026-12-15/finals/nfl_summary/`. That gives 6,072 directional targets in 95 games (Oct 23–Dec 26), de-duplicated by play id.
- **NCAAB:** `CLA-061_scripts/feat.jsonl`, 1,232 games through Dec 23 with as-of shrunk `r3` (own 3PA/FGA) and `d3` (3PA/FGA allowed), DraftKings close and box score.
- **Holdout:** no game on or after Dec 27 PT is in any table. One inspection call printed the opening drive of a Dec 27 NFL file before the date filter was added; none of its outcomes entered any analysis.
- **As-of rule:** features for a date use only games from strictly earlier dates. No same-day games feed the state.
- **Walk-forward:** train before 2026-11-20 (3,972 rows; 1,073 defencemen), test Nov 20–Dec 21 (5,814; 1,902 D). Coefficients are fitted on train and scored on test. Standard errors are clustered by date (NHL), game (NFL) or game id (NCAAB).

## 3. Exact feature definitions (NHL, the surviving transfer)

A shot zone is assigned to every SOG or goal outside the shootout, using NHL API coordinates (net at x = ±89):

```
dist = sqrt((89 − |x|)² + y²)
zone = c (close/slot) if dist ≤ 25 ft;  m (mid) if 25 < dist ≤ 45;  f (point/far) if dist > 45
```
League mix in 2026-27: c 39.2%, m 34.5%, f 26.3% (12,930 / 11,368 / 8,650 SOG).

State as of the slate date:
- `D[opp].z`: SOG from zone z conceded by the opponent across its prior games.
- `D[opp].g`: the opponent's prior games.
- `L.z`, `L.g`: league totals per prior team-game.
- `P[player].z`: the player's own prior SOG by zone.

Eligibility: player prior SOG ≥ 15 and opponent prior games ≥ 8.

```
lpf  = ln( (D[opp].f / D[opp].g) / (L.f / L.g) )            # opponent point-SOG allowance index   (D-men SD 0.1105)
lf   = ln( (D[opp].tot / D[opp].g) / (L.tot / L.g) )        # flat SOG allowance index             (SD 0.077)
w_z  = (P_z + 10·L_z/L_tot) / (P_tot + 10)                  # shrunk player zone mix
lz   = ln( Σ_z w_z · (D[opp].z/D[opp].g) / (L.z/L.g) )
tilt = lz − lf                                               # zone-weighted minus flat              (SD 0.022)
```

The defencemen flag uses the train-window terciles of `lpf` (Oct 21–Nov 19):
- `DPT_HI`: `lpf ≥ +0.061`
- `DPT_LO`: `lpf < −0.059`
- `DPT_MID`: everything else

Forwards get no flag (§4.2).

## 4. Sport-by-sport results

### 4.1 NBA (original; cited)
See §1. Rejected four times. The only reusable lesson is the persistence asymmetry: attempts allowed persist, and accuracy allowed does not.

### 4.2 NHL — point-shot allowance → defencemen SOG

**Persistence of the defence half** (`res_nhl_persist.json`):

| Defence trait | As-of → next game r (n 944) | Split half, 32 teams |
|---|---|---|
| Point (f) share of SOG allowed | 0.114 | 0.320 |
| Close (c) share allowed | 0.062 | 0.045 |
| Point SOG allowed per game | 0.168 | 0.565 |
| Total SOG allowed per game | 0.214 | 0.661 |

The close-range share allowed is noise. Point-shot allowance is a modest team trait. Per game, it rides mostly on total volume; as a share, it is weaker but not zero. On offence, the point share is similar (split half 0.40).

**Process fits against the production pmf** (`res_nhl_ols513.json`, date-clustered; b per SD):

| Outcome | n | b(lf) z | b(zone term) z |
|---|---|---|---|
| SOG − mu, all skaters, tilt | 9,786 | +0.015 (1.07) | **+0.060 (5.46)** |
| SOG − mu, **defencemen, lpf** | 2,975 | −0.083 (−2.77) | **+0.139 (4.63)** |
| SOG − mu, forwards, tilt | 6,811 | +0.021 (1.21) | +0.036 (1.45) |
| 1+ SOG − p1, p1 ≥ 0.85, tilt | 2,453 | +0.005 (0.99) | +0.009 (1.29) |
| 2+ SOG − p2, p2 ≥ 0.70, tilt | 864 | +0.006 (0.44) | −0.003 (−0.16) |
| 1+ SOG − p1, D with p1 ≥ 0.80, lpf | 674 | −0.028 (−1.74) | +0.011 (0.68) |
| 4+ SOG − p4, all, tilt | 9,786 | 0.000 (0.04) | +0.007 (2.41) |
| 3+ SOG − p3, D, lpf | 2,975 | −0.019 (−2.33) | +0.028 (2.89) |

How to read it: the production model already absorbs the flat opponent allowance (`lf` is near zero for all skaters). Holding total allowance fixed, **defencemen shoot more against teams that concede point shots and slightly less against teams that concede volume in close.** That matches the mechanism: a collapsing defence gives up the blue line. The all-skater tilt signal comes almost entirely from defencemen. Forwards are null.

**Robustness** (`res_nhl_robust513.jsonl`, `res_nhl_ev513.json`; defencemen, b(lpf) per SD on SOG − mu):

| Split | n | b | z |
|---|---|---|---|
| Opponent at home (its own rink scorer) | 1,494 | +0.165 | 3.54 |
| Opponent away | 1,481 | +0.114 | 2.86 |
| Oct–Nov | 1,775 | +0.153 | 4.24 |
| Dec | 1,200 | +0.099 | 1.82 |
| 5v5-only index (r 0.96 with the all-situations index) | 2,975 | +0.128 | 3.92 |
| Player's own point share (instead of the opponent) | 2,975 | −0.013 | −0.55 |

- It is not a rink-scorer coordinate artefact (it holds away from the opponent's rink).
- It is not power-play volume from penalty-prone opponents (5v5 holds).
- It is about the opponent, not the shooter's own profile.
- It is weaker in December.

**Walk-forward** (`res_nhl_wf513.jsonl`; train before Nov 20, test after):

| Spec | n train / test | train z | test z (refit on test) | Test score: base → slope-only offset |
|---|---|---|---|---|
| D SOG mean, lpf | 1,073 / 1,902 | 2.39 | **3.19** | MSE 1.5319 → **1.5227** (−0.6%) |
| D 2+ SOG, lpf | 1,073 / 1,902 | 2.28 | 2.96 | Brier 0.2168 → **0.2160**; LL 0.6246 → 0.6228 |
| D 3+ SOG, lpf | 1,073 / 1,902 | 0.57 | 2.62 | Brier 0.1398 → 0.1396 |
| D 4+ SOG, lpf | 1,073 / 1,902 | 0.05 | 1.40 | Brier 0.0652 → 0.0652 |
| D 1+ SOG at p1 ≥ 0.80, lpf | 292 / 382 | 0.30 | −0.75 | Brier 0.1084 → 0.1085 (worse) |
| All 1+ SOG at p1 ≥ 0.85, tilt | 1,128 / 1,325 | 0.91 | 1.08 | Brier 0.08774 → 0.08769 |
| All 2+ SOG at p2 ≥ 0.70, tilt | 429 / 435 | 0.42 | −0.57 | Brier 0.1831 → 0.1833 (worse) |
| All 4+ SOG, tilt | 3,972 / 5,814 | 1.51 | 2.10 | Brier 0.08950 → 0.08947 |

**Out-of-sample defencemen cells** (`res_nhl_dcells_oos513.json`; train tercile cuts applied to Nov 20–Dec 21, 24 dates):

| Tercile | n | SOG / pmf mu | 1+ hit / p1 | 2+ hit / p2 (±SE) | 3+ hit / p3 (±SE) | Under 1.5 hit / pmf |
|---|---|---|---|---|---|---|
| DPT_LO (lpf < −0.059) | 499 | 1.293 / 1.313 | 67.7 / 68.8 | 35.9 / 36.0 (±2.0) | 16.4 / 16.0 (±1.6) | 64.1 / 64.0 |
| DPT_MID | 941 | 1.408 / 1.328 | 73.1 / 69.6 | 38.8 / 36.7 (±1.7) | 17.4 / 16.3 (±1.1) | 61.2 / 63.3 |
| **DPT_HI (lpf ≥ +0.061)** | 462 | **1.574 / 1.385** | 74.0 / 70.7 | **43.7 / 38.3 (±2.5)** | **22.9 / 17.6 (±2.3)** | **56.3 / 61.7** |
| DPT_HI, p1 ≥ 0.80 | 107 | 2.449 / 2.169 | 85.0 / 86.1 | 67.3 / 60.9 (±5.6) | 43.0 / 36.2 (±5.5) | 32.7 / 39.1 |
| DPT_LO, p1 ≥ 0.80 | 95 | 2.179 / 2.187 | 88.4 / 86.3 | 64.2 / 61.3 (±5.5) | 33.7 / 36.7 (±6.6) | 35.8 / 38.7 |

The effect is **one-sided**. The low tercile is priced by the pmf, so the flag gives no "fade" signal for YES legs, and it gives no safer NO ceilings in low-allowance matchups. The **high tercile under-predicts defencemen volume by about 0.19 SOG (+14%)**. On 1+ floors at p1 ≥ 0.80 it does nothing.

**Expected effect on leg hit probability (NHL):**
- Protected floors at 85%+: none. Do not use it to choose floors.
- Defencemen 2+/3+ SOG (YES / "more"): about +4 to +5 pp over the production pmf against DPT_HI. This is unpriced against the model; it is untested against any market price.
- Defencemen SOG NO ceilings / "less 1.5" against DPT_HI: about −5 pp below the pmf. This is a **pre-bet caution candidate**, the mirror image of the breakout.

### 4.3 NCAAB — opponent 3PA-rate allowance (no corner split available)

The data has no shot coordinates, so this tests the coarse version: own 3PA rate plus opponent 3PA rate allowed (`res_ncaab513.json`).

- **The defence half persists.** Realised 3PA/FGA on own `r3` gives b 1.21, z 25.6, and on opponent `d3` gives b 1.33, z 15.7 (2,464 team-games, game-clustered). This is the same "attempt allowance is real" result as the NBA.
- **Totals against the DraftKings close**, by terciles of the game 3PA index `g3 = F.r3 + D.d3 + D.r3 + F.d3`:

| g3 tercile | n | mean total − close | SD | Over close+15 | Under close−15 | Within 10 | \|margin res\| ≥ 15 |
|---|---|---|---|---|---|---|---|
| Low (≤ 1.612) | 410 | −0.45 | 15.55 | 14.1% | 18.3% | 48.3% | 21.2% |
| Mid | 411 | −0.02 | 17.04 | 17.3% | 20.2% | 45.5% | 18.0% |
| High (> 1.661) | 411 | +0.56 | 16.99 | 19.2% | 17.0% | 44.5% | 23.1% |

- The \|total − close\| fit on `g3`, controlling for the close total, gives z 1.73. The \|margin residual\| fit gives z 1.28.
- The close prices the mean. The tails widen a little in high-3PA games, which is the expected variance effect of more threes. It does not reach significance and does not survive the correction.
- Implication: for an independent **NO Over close+15 tail booster**, low-g3 games are about 5 pp safer than high-g3 games. NCAAB is excluded from live tickets, so this is a note for the booster backlog only.

### 4.4 NFL — defence target-direction allowance → receivers

`res_nfl_persist513.json`, `res_nfl_proc513.json`. League mix: deep 18.9% of targets, middle 22.0%.

| Defence trait | As-of r (n 94 team-games, ≥3 prior) | Split half (32 teams) |
|---|---|---|
| Deep share of targets allowed | 0.22 (SE ≈ 0.10) | 0.17 |
| Middle share allowed | −0.22 | −0.19 |
| Yards per deep target allowed | 0.02 | — |
| Offence middle share (reference) | 0.38 | 0.46 |

- Direction is mostly an offence trait.
- The defence's deep share is faintly persistent. Its middle share and its yards per target allowed are not (the NBA accuracy lesson again).
- In the receiver fit (353 receiver-games in 56 games, yards over prior mean), opponent deep allowance gives z 1.06, and the deep-profile × deep-allowance interaction gives −0.66 (wrong sign). Targets give z 0.77.
- Null, but underpowered: 2026 play text covers only weeks 7–16.
- Expected leg effect: none detectable. The prior from the NBA and NHL says any real effect would be on volume (targets/receptions) for deep specialists, not on yards per catch.

### 4.5 NCAAF
ESPN college play text labels direction only on incompletions ("pass incomplete short right": 7,438 rows across 628 games). Completions carry no direction, so any allowance measure would be biased toward failed throws. Kalshi lists no NCAAF player props (CLA-505). For totals, the NCAAB variance result (§4.3) suggests a pass-rate-allowed analog, but play text cannot support it. **Data gap; spec only.** If charting data (direction for every attempt) is ever added, reuse the NFL program unchanged.

### 4.6 MLB (spec only; offseason)
- **Analog:** the opponent pitching staff's location allowance (share of pitches up in the zone or on the glove side), or the opposing infield's pull-side ground-ball conversion, weighted by a hitter's spray and zone profile.
- **Expected effect:** small on 1+ hit floors (contact-quality noise dominates), possibly real on total bases and HR right tails for pull-air hitters facing staffs that live up in the zone.
- **Data:** Statcast pitch location and spray angle, which are public and free. None of it is on disk for 2027.
- **Test plan:** the same as §3, with zone cells = 9 pitch-location bins (or 3 spray sectors).
  1. Persistence check first: staff location share split half ≥ 0.3.
  2. Then the hitter-mix-weighted index minus the flat staff index, against the Kalshi mid on hits and total-bases rungs.
  3. Walk-forward by week from April 2027.
  4. Kill if staff split half < 0.2.

## 5. Impact on each priority surface

| Surface | Effect | Action |
|---|---|---|
| Protected star floors (`*PROT` YES, 85%+) | None in any sport. NHL 1+ floors at p1 ≥ 0.80: HI 85.0 vs 86.1, LO 88.4 vs 86.3 | No rule. `*PROT` stays mandatory; nothing here changes floor choice |
| Right-tail breakouts | NHL defencemen 2+/3+ SOG vs DPT_HI: +5.4 / +5.3 pp over the pmf out of sample | Shadow tilt (§7); forward test F-513a |
| Independent tail-total / spread boosters | NCAAB high-3PA games: over close+15 is 5 pp more frequent (z 1.73); NHL untested on goals | Log `g3` beside NCAAB tail legs (research only; NCAAB is off live tickets). NHL goals mirror is a Sora hypothesis (§10) |
| Dabble 16-leg accuracy | Defencemen SOG legs: "more" against DPT_HI, avoid "less" against DPT_HI. Only 24 graded D SOG Dabble legs exist, so there is no price check | Shadow tag on Dabble candidate lists; slips stay exactly 16 legs and Blaine places them |
| Combo multiplier efficiency | None (no 85%+ lift) | — |
| Pre-bet / post-mortem audit | A defencemen SOG NO ceiling against DPT_HI is about 5 pp worse than the pmf | Add the log-only `dpt_flag` column; post-mortem tag `D_SOG_NO_vs_DPT_HI` |

The exposure rule is unchanged: if a safer ceiling rung on a defenceman is capped, switch players rather than taking a tighter rung.

## 6. Prototype

`CLA-513_scripts/nhl_point_allowance.py` (never executed; `--selftest`, `--golden PBP_DIR nhl_panel513.jsonl` for parity with jq P2). Pseudocode:

```
for each slate date d (ascending):
    state = sums over all games with date < d                     # P, D, L by zone
    for each game on d, for each rostered player p (team t, opponent o):
        if prior_sog(p) >= 15 and games(o) >= 8:
            lpf  = ln((D[o].f/D[o].g) / (L.f/L.g))
            lf   = ln((D[o].tot/D[o].g) / (L.tot/L.g))
            tilt = ln(Σ_z w_z(p)·idx_z(o)) − lf
            flag = (pos == D) ? (lpf >= 0.061 ? DPT_HI : lpf < −0.059 ? DPT_LO : DPT_MID) : null
            z    = clamp((lpf − 0)/0.1105, −2, 2)
            shadow_pmf(k) ∝ prod_pmf(k) · exp(0.058·z)^k              # logged only
            emit shadow row (schema cla513.nhl_dpoint.v1)
    then add day d games to state
```
`γ = 0.058` comes from the train-window mean fit (+0.081 SOG per SD on a 1.40 mean). It is a shadow value only and must be refitted, and counted in the ledger, before any forward grading.

## 7. Shadow-output schema `cla513.nhl_dpoint.v1` (one JSON line per eligible skater per game)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla513.nhl_dpoint.v1` |
| `slate_date`, `game_id` | str, int | NHL game date (local), NHL API id |
| `player_id`, `player`, `pos`, `team_id`, `opp_team_id` | | identity; `pos` ∈ {F, D} |
| `lpf`, `lf`, `tilt` | float | §3 definitions, as of `slate_date` |
| `opp_games`, `player_prior_sog` | int | eligibility counts |
| `opp_point_sog_pg`, `league_point_sog_pg` | float | raw inputs to `lpf` |
| `prod_mu`, `prod_p1`, `prod_p2`, `prod_p3` | float | production v3 SOG pmf summary |
| `flag` | str/null | `DPT_HI` / `DPT_MID` / `DPT_LO` (D only) |
| `shadow_p2`, `shadow_p3` | float/null | tilted pmf tails (D only) |
| `no_ceiling_caution` | bool | true when `flag == DPT_HI` (D SOG NO / less legs) |
| `action` | str | always `LOG_ONLY` |
| `created_utc` | str | write time; must be before puck drop |

Write location for a future shadow job: `research/claude_architect/reports/CLA-513_scripts/shadow/` (not created; no slate inputs after Dec 22 are on disk in this runner).

## 8. Forward tests and promotion criteria

**F-513a (NHL defencemen breakout / NO caution)**
1. Log shadow rows pre-game for every NHL slate.
2. Grade them only under the forward-tracker protocol. Dec 27+ results stay sealed for research until Blaine allows it.
3. Join to every quoted defencemen SOG market: Kalshi SOG ladders if listed, Dabble SOG lines, sportsbook alternates.
4. Count every variant (cut points, γ) in `hypothesis_families.jsonl` / the multiple-testing ledger. Keep one untouched holdout month.

**Promotion (all required, then Blaine's yes):**
1. At least 300 DPT_HI defencemen rows with a market quote, at least 30 dates.
2. 2+ (or the quoted line) "more" hit minus the market mid ≥ 0, with a date-clustered **t ≥ 3.0**. Beating the pmf is not enough.
3. Brier (mid → mid + tilt) improves on DPT_HI rows and is no worse on DPT_LO/MID.
4. Both chronological halves have the same sign. Forward calibration slope is in [0.8, 1.2].
5. The NO-caution side: defencemen SOG NO / less legs against DPT_HI hit below their mid by ≥ 3 pp with t ≥ 3.0 before any veto is proposed.

**Kill rule:** after 150 graded DPT_HI rows, kill if hit − pmf < +1 pp on 2+, or hit − mid < 0.

**F-513b (NCAAB booster note):** log `g3` beside every NCAAB tail-total research leg. Promote nothing, since NCAAB is excluded from live tickets; reopen only if Blaine changes that rule. Kill if forward high-minus-low over close+15 is under 2 pp after 400 games.

## 9. Multiple-testing ledger (this brief)

| Block | Looks |
|---|---|
| NHL persistence (defence 5 + offence reference 4) | 9 |
| NHL OLS (8 fits × 2 feature coefficients) | 16 |
| NHL walk-forward specs | 9 |
| NHL robustness (5 splits + terciles) | 6 |
| NHL out-of-sample cells (5 cells × 2 rungs) | 10 |
| NHL 5v5 rebuild | 4 |
| NFL persistence (4) + receiver fits (3 specs) | 7 |
| NCAAB link (1) + tail cells (3) + fits (2) | 6 |
| **Total** | **≈ 67–68** |

Bonferroni for 68 two-sided tests at α 0.05 needs |z| ≥ 3.38.
- **Passes:** NHL defencemen mean (4.63), all-skater tilt (5.46, carried by defencemen), and the 5v5 rebuild (3.92).
- **Fails:** every leg-level cell (2.2–2.96) and the walk-forward test refit (3.19; a replication, not an independent discovery).

## 10. Red team (Maya) and next ideas (Sora)

**Maya, what could still be wrong:**
1. **Baseline is the model, not the price.** Sportsbooks and Dabble may already shade defencemen SOG against point-allowing teams. CLA-142's NBA zone signal also "worked" against the box model and died against the ask. This is the main risk.
2. **December decay.** The Dec-only z is 1.82 (b 0.099 vs 0.153 in Oct–Nov). Opponent indices stabilise and the pmf may adapt. A shrinking effect is the usual sign of an early-season sample artefact.
3. **Production pmf drift.** The v3 pmf has a +0.05 SOG mean bias overall. A position-specific bias that correlates with schedule could mimic the effect. The opponent-not-shooter test (own point share z −0.55) argues against that, but the fit does not control for defencemen time on ice.
4. **Coordinate definitions.** 45 ft is a hand-picked cut. A second cut tried and logged would be another look. The prototype fixes 25/45 ft so that variants are counted.
6. **The production pmf is a known soft baseline.** CLA-507 found that the same v3 SOG pmf is beaten by player blocked-share (attempts) volume: 1+ SOG +6.1 pp, t ≈ 3.0. CLA-149/239/499 found that an attempts-based model absorbs such gaps. Before F-513a starts, rerun §4.2 against the CLA-499 attempts model. The point index is an *opponent* feature and the attempts tilt is a *shooter* feature, so they may be additive, but that has not been shown. Separately, the NCAAB tail widening in §4.3 agrees in direction with CLA-511's NCAAB three-point over-tail lead (z 2.3). Treat the two as one family in the ledger, not two discoveries.
7. **Usable leg volume is small.** Kalshi NHL SOG legs have not been placed. If no liquid defencemen SOG market exists, the finding has no place to bet even if it is real.

**Sora, contrarian follow-ups (not run; for the backlog):**
1. *Mirror on goals:* teams that concede point shots trade volume for shot quality. Test whether high-`lpf` opponents give **more SOG but fewer goals per SOG**, which would mean goalie saves Over or a tail-total NO Over on goals. This is a booster idea, with independence from player SOG legs to be checked.
2. *Network version:* opposing defencemen pairs that face high-`lpf` teams on the same night are correlated (same mechanism). Before any two such legs share a ticket, measure the same-game defencemen SOG pair correlation (CLA-340 found same-unit pairs correlate at 0.21).
3. *NBA re-read through the NHL lens:* the NHL signal is in **volume to a location-specialist role**, not in accuracy. The NBA tests weighted zone *accuracy and makes*. A pure "corner 3PA volume to corner-specialist role players" volume test on threes attempts (not makes) has not been run against the mid. It is one look, and it should be pre-registered before running.

## 11. Files

`CLA-513_scripts/`: `README.md` (all programs, golden values), `nhl_zone_games.jsonl`, `nhl_zone_games_ev.jsonl`, `nhl_panel513.jsonl`, `nhl_ev_feat513.jsonl`, `res_nhl_persist.json`, `res_nhl_ols513.json`, `res_nhl_wf513.jsonl`, `res_nhl_robust513.jsonl`, `res_nhl_dcells_oos513.json`, `res_nhl_ev513.json`, `nfl_targets513.jsonl`, `res_nfl_persist513.json`, `res_nfl_proc513.json`, `res_ncaab513.json`, `nhl_point_allowance.py` (never run).
