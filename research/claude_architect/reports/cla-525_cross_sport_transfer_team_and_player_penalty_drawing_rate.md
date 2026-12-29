# CLA-525 — Cross-sport transfer: team and player penalty-drawing rate

**Claude Architect, worker 7 · 2026-12-28, 00:40–01:15 PT · research only**

Catalog row: NHL-06, "Team and player penalty-drawing rate" (`research/discovery/niche_micro_stats_catalog.md:76`). This is the sixth brief on the row, after CLA-154 (walk-forward), CLA-244 (prototype), CLA-339 (leg rules) and CLA-433 (post-mortem). Two sibling cross-sport briefs closed the neighbouring families: CLA-517 (foul trouble) and CLA-518 (opponent free-throw drawing × usage). This report reuses their numbers where they already answer the question. It adds two tests that no earlier brief ran:

- **MLB lineup walk drawing** (the baseball version of "drawing a free resource"), measured against starting pitchers, 2023–2025: 11,109 starts.
- **NFL defensive pass interference (DPI) drawn by receivers**, parsed from ESPN play text: 81 games.

Safety: no SQLite file, `-wal`/`-shm` file, production file, network source, RFQ or order was touched. Nothing was committed. Holdout: every game read for analysis is dated **before December 27, 2026, PT** (§9 has the details). `python3` needed approval in this runner, so every number below comes from single-line inline `jq` programs. Those programs are in `CLA-525_scripts/README.md`.

---

## 1. Verdict

**The penalty-drawing idea does not transfer to leg selection in any of the six core sports. Promote nothing.** In every sport the drawing trait is partly persistent. That much transfers. Its effect on a leg's hit probability is either already in the price, absorbed by the pitcher or skater model, or too small to detect: 0.5 to 2 percentage points (pp) at most, which would take 10,000 or more flagged legs to show at t ≥ 3.

| Sport | Analog of "penalty drawing" | Does the trait persist as of game time? | Effect on leg hit rate | Verdict |
|---|---|---|---|---|
| **NHL** (home) | Team power-play chances drawn; skater penalties drawn per 60 (`drawnByPlayerId`) | Team: weak (expected vs realised chances r 0.148). Player: yes; a calibrated draw probability beats an ice-time baseline at z −5.2 (CLA-244) | None against price. NO points legs −3.8 ± 3.2 pp flagged (CLA-154); 0 of 24 Brier tests; six game-leg types null against the DraftKings close (CLA-339); a perfect-knowledge drop rescues 0 of 147 tickets (CLA-433). The drawing flag on production SOG legs is **two-sided** for first-unit skaters (NO −3.6 ± 1.6, YES −3.3 ± 1.8; CLA-517): extra spread, not a shift | Closed. Post-mortem tag only |
| **NBA** | Player foul drawing (FTA per point, FTA per 36) × opponent FT allowance | Yes (CLA-147 coefficient 0.47, t 4.0) | The FT-dependence flag alone gives ΔBrier 0.0 against the ask (CLA-518). The flagged interaction cell is matched by placebo markets (−6.8 on REB/AST/3PT against −10.6 on PTS) | Closed |
| **NCAAB** | Team foul drawing × opponent foul rate (KenPom FT rate, fouls per possession) | Weak (r 0.33 with the realised rate; CLA-344) | Priced on every leg class. One shadow lead: high expected whistle → NO Over tail totals, walk-forward z 2.4 (CLA-344) | Closed for players. NCAAB stays off live tickets |
| **NFL** | **DPI drawn per target** (new); team penalty first downs drawn | Team: no (r −0.04; CLA-518). **Player: yes**, χ² 60.8 on 33 df (p ≈ 0.002) across 34 receivers | **New:** a DPI-drawing game costs the receiver −13.2 ± 7.3 receiving yards against his other games (DPI yards are not receiving yards). WR1s draw a DPI in 11% of games, so the expected effect on a floor is about 1 pp, and the predictable part is smaller | Dead for legs. Post-mortem tag only |
| **NCAAF** | Opponent penalties drawn | **No** (r 0.01, n 485; CLA-518). Committed penalties persist (r 0.20) but are worth about 5 yards | Too small to move a leg | Closed |
| **MLB** | **Lineup walk drawing (BB/PA) against starters** (new) | **Yes**: realised BB/PA rises 0.51 for each unit of the as-of rate. Flagged lineups draw +0.155 ± 0.033 walks per start (z 4.7) | **K floors: wrong sign.** Against a K-rate-adjusted Poisson rung, flagged starts hit **+1.7 ± 0.7 pp** more, not less. Unstable across seasons (+1.2 / +4.1 / +0.1). Walk-forward Brier −0.12e-3 in 2024 and +0.09e-3 in 2025. Outs floors could not be tested (no outs field on disk); the bound is about 2 pp | Reject for K floors. Outs floors: hypothesis for the 2027 season |

Multiple-testing ledger for this brief: **8 new leg-level looks** (MLB: floor residual, low-tail mirror, two walk-forward Brier folds, three opponent-K strata counted as one look; NFL: yard cost, half-mean floor, dispersion). 0 reach t 3 in the hypothesised direction. The one |z| > 2 result (MLB K floors +1.7 pp) points the opposite way, and one season drives it.

---

## 2. What "penalty drawing" means per sport

The NHL idea has two parts. Some teams and players reliably earn free resources (power plays) from their opponents. Those resources should lift scoring floors and tails, or should warn against NO ceilings. The analog in each sport:

| Sport | Free resource the offence earns | Team-level drawing | Player-level drawing | Usage channel to the leg | Leg types touched |
|---|---|---|---|---|---|
| NHL | Power-play time | Net PP chances drawn per game | Penalties drawn per 60 | PP1 share / PP TOI | 1+ point, SOG floors; 2+ point tails; game totals; NO ceilings (vetoed by standing order) |
| NBA | Free throws (bonus) | Team FTA/FGA | FTA per 36, FTA per point | Usage, minutes | Points YES floors (*PROT), points tails |
| NCAAB | Free throws (bonus / double bonus) | Team FT rate × opponent foul rate | FTA per point | Shot share | Points floors, team totals, NO Over tails |
| NFL | Penalty yards and automatic first downs (DPI, holding, roughing) | Penalty first downs drawn | **DPI drawn per target** | Target share, aDOT | **Receiving-yards floors (a DPI removes yards from the prop)**, team totals, alt spreads |
| NCAAF | As NFL | Penalties drawn | Not readable | As NFL | As NFL |
| MLB | **Walks and hit-by-pitches** (free bases) | **Lineup BB/PA drawn** | Batter BB%, chase rate | Pitch count → starter exit; PA count → batter hit chances | **Pitcher K floors, outs floors**; batter hits/TB floors (a walk removes an at-bat); run totals |

The NFL mechanism has a twist that the hockey idea lacks. In hockey, drawing a penalty helps the drawer's team score. In football, drawing a DPI helps the team but **hurts the drawer's own receiving-yards prop**: the play is a no-play, and its yards are scored as penalty yards, not receiving yards. MLB has a similar inversion. A lineup that draws walks shortens the opposing starter's outing, but it may not cut his strikeouts.

---

## 3. Data used

| Sport | Source | Rows | Window | Notes |
|---|---|---:|---|---|
| MLB | `CLA-063_scripts/games_pp.jsonl` (Stats API schedule: game pk, home/away team ids, probable pitchers) | 7,303 games | 2023–2025 regular seasons | 2026 has no schedule on disk, so no team ids |
| MLB | `CLA-255_scripts/pg_2023..2025.jsonl` (pitcher-game lines: PA, K, BB, pitches) | 62,190 pitcher-games | same | No outs, hits or HBP field |
| MLB | `CLA-517_scripts/mlb_asof.jsonl` (per start: as-of expected BF `bf_exp`, shrunk K rate `k_s`, realised `apa`, `ak`, `api`) | 17,839 starts | 2023–2026 | Joined on `gp|pid` |
| MLB | → `CLA-525_scripts/mlb_sp_games.jsonl` (probable starter's line, tagged with the batting team) | 14,568 | 2023–2025 | 99.7% of 2 × 7,303 |
| MLB | → `CLA-525_scripts/mlb_wd.jsonl` (start + as-of opponent walk/K drawing) | 12,446 | 2023–2025 | 11,109 in the analysis population |
| NFL | `data/raw/grading/espn_nfl_4018*.json` (ESPN summaries: drives → play text; boxscore receiving with targets) | 81 games after the holdout filter | Oct 23 – Dec 26, 2026 (PT) | Only graded games are on disk |
| NFL | → `CLA-525_scripts/nfl_dpi.jsonl` | 81 games, 1,286 receiver-games, 86 DPI plays | same | |
| NHL, NBA, NCAAB, NCAAF | Cited from CLA-154, 244, 339, 433, 517, 518, 147, 344 extracts | — | to Dec 26 | Not re-run (§6) |

---

## 4. New test A — MLB lineup walk drawing against starting pitchers

### 4.1 Feature definitions (exact)

For each season, iterate dates in order. All starts on a date are scored before any of them updates the state.

- `wd(T, d)` = (BB drawn by team T against opposing **probable starters** on dates before d + 150 × `lb`) / (PA by T against those starters + 150). This is shrinkage toward the league with 150 pseudo-PA.
- `lb(d)` = league BB/PA against starters on earlier dates of the season. It falls back to 0.085 until 2,000 PA exist.
- `wdr` = `wd / lb`: relative walk drawing. **Flag `WD_HIGH`** = `wdr ≥ 1.10`. The threshold was fixed before any outcome was looked at, and 17.4% of starts carry the flag. The quantiles of `wdr` are 0.85 / 0.91 / 1.00 / 1.09 / 1.14 (10th / 20th / 50th / 80th / 90th percentiles).
- `kd`, `kdr`: the same construction for K/PA drawn (fallback 0.225). This is the opponent-K control.
- Population: `npa ≥ 300` (the opponent has about 12+ games of history), the pitcher has 3+ earlier starts, and `bf_exp` and `k_s` are present. That leaves 11,109 starts (3,634 / 3,693 / 3,782 by season).
- **K floor rung:** `mu2 = bf_exp × k_s × kdr` (pitcher-only expected K, adjusted for the opponent's K drawing). `r85` = the largest integer k with Poisson(mu2) P(K ≥ k) ≥ 0.85, and `p` = that probability. `hit` = (realised K ≥ `r85`). This is a synthetic 85%+ floor. **No market price exists for 2023–2025 here**, so the baseline is a model, not the mid.

`dck(flag; v)`: the flagged-minus-unflagged difference in the mean of v, with a standard error clustered by date.

### 4.2 Mechanism (the trait persists and has a cost)

| Quantity | Flagged | Unflagged | Diff ± SE | z |
|---|---:|---:|---:|---:|
| Realised walks per start | 1.861 | 1.706 | **+0.155 ± 0.033** | 4.7 |
| Pitches per start | 89.6 | 88.5 | **+1.08 ± 0.31** | 3.5 |
| BF − expected BF | +0.12 | +0.29 | −0.17 ± 0.09 | −1.9 |
| Short start (≤ 18 BF) | 9.8% | 9.2% | +0.5 ± 0.7 pp | 0.7 |
| K − mu2 | +0.057 | +0.001 | +0.055 ± 0.055 | 1.0 |

- Persistence: regressing a start's realised BB/PA on the opponent's as-of `wd` gives a slope of **0.51**, so about half of the as-of edge carries forward. The game-level correlation is 0.08, which is low because one start holds only about 24 PA.
- Walk drawing is independent of K drawing: corr(`wdr`, `kdr`) = −0.02. It is a separate trait, not a disguised contact or K tendency.

### 4.3 Effect on K floors (the hypothesis was a negative effect)

All 85%+ synthetic floors together hit 89.4% against a model p of 90.4%.

| Cell | n flagged / unflagged | Hit − p, flagged | Hit − p, unflagged | Diff ± SE (pp) |
|---|---|---:|---:|---:|
| All seasons | 1,935 / 9,174 | +0.4 | −1.3 | **+1.7 ± 0.7** |
| 2023 | 665 / 2,969 | −0.2 | −1.4 | +1.2 ± 1.2 |
| 2024 | 608 / 3,085 | +2.4 | −1.6 | +4.1 ± 1.1 |
| 2025 | 662 / 3,120 | −0.9 | −1.0 | +0.1 ± 1.3 |
| Opponent K low (`kdr` < 0.95) | 556 / 2,559 | | | +0.8 ± 1.3 |
| Opponent K mid | 1,093 / 3,854 | | | +2.2 ± 1.0 |
| Opponent K high (`kdr` ≥ 1.05) | 286 / 2,761 | | | +1.6 ± 1.8 |
| Mirror: `wdr ≤ 0.90` (free swingers) | 2,116 / 8,993 | | | −0.6 ± 0.8 |

**Walk-forward Brier** (the flag shift and an intercept recalibration are learned on earlier seasons only):

| Test season | n | Brier, recalibrated baseline | Brier, + flag shift | ΔBrier ×10⁻³ |
|---|---:|---:|---:|---:|
| 2024 (train 2023) | 3,693 | 0.09397 | 0.09386 | −0.12 |
| 2025 (train 2023–24) | 3,782 | 0.09271 | 0.09280 | +0.09 |

**Reading.** Lineups that draw walks keep drawing them, and they cost a starter about one pitch and 0.17 batters faced per start. They do **not** hurt his strikeout floor. If anything, the floor hits more often, plausibly because patient hitters run deeper counts and so reach two strikes more often. The sign is the opposite of the hypothesis. Its size swings from +0.1 to +4.1 pp across seasons, and the walk-forward Brier is a wash. There is no K-floor veto here. Two limits apply. The baseline is a Poisson model, not a Kalshi mid; CLA-517 found real 2026 Kalshi K floors calibrated to the mid (91.4% mid against 92.0% hit). And there are no 2026 team ids on disk, so the 2026 Kalshi ladders (`CLA-351_scripts/starters351.jsonl`) could not be keyed to the opponent.

**Outs floors (not tested, bound only).** Outs are not in `pg_*.jsonl`. If hits are unchanged, outs fall by about 0.17 + 0.155 ≈ 0.3 per start. The SD of starter outs is about 3.5, so at an 85% floor (density about 0.066 per out) that is **about 2 pp**. This is the only MLB cell where the bound is big enough to be worth a forward test, and it agrees with CLA-517's note that high P/PA ran −2.3 ± 1.7 against the mid on K floors. It stays a 2027-season hypothesis (§8).

---

## 5. New test B — NFL defensive pass interference drawn by receivers

### 5.1 Definitions

- A **DPI event** is a play whose text matches `Defensive Pass Interference` and is not `…, declined`. The target is parsed from `pass [incomplete] [short|deep] [left|right|middle] to X.Surname`. The offence is the team that was not penalised (`PENALTY on TEAM-…`). The yards come from `Defensive Pass Interference, N yards`.
- Match to the box: same team, letters-only surname with suffixes stripped, and the first-name prefix from the play text. 69 of 81 accepted DPIs match exactly one receiver. Most misses are targets with 0 catches, whom ESPN leaves out of the receiving box.
- `dpi_per_target` = matched DPIs / ESPN targets. ESPN does **not** count a DPI no-play as a target, so this is DPIs per completed-or-incomplete target.

### 5.2 Results (81 games, Oct 23 – Dec 26)

| Quantity | Value |
|---|---|
| Accepted DPIs | 81 (0.50 per game, 0.25 per team-game); 5 declined |
| Yards per DPI | mean 15.3, median 14; 37 of 81 at 15+ |
| DPIs per 100 targets | 1.41 |
| P(receiver draws ≥ 1 DPI in a game), 6+ targets | **11.0%** (291 receiver-games) |
| Same, 3–5 targets | 4.1% |
| Over-dispersion across 34 receivers with 30+ targets | χ² 60.8 on 33 df (p ≈ 0.002): a player trait exists |
| Most frequent drawers | Ja'Marr Chase 4 on 72 targets; Jaylen Waddle 3 on 33; Caleb Douglas 3 on 39; Chris Olave 3 on 49 |
| Yard cost in a DPI game (4+ targets, against the same player's other games) | **−13.2 ± 7.3 yards** (42 DPI games against 472 others) |
| Half-mean floor (yards ≥ 0.5 × other-game mean, players averaging 40+) | DPI games 70% (21/30), other games 79% (172/217) |

**Reading.** The mechanism is real and runs in an unexpected direction: drawing a DPI takes about one DPI's worth of yards off the drawer's receiving prop, and the targets are the same. The trait is persistent and concentrated in deep-target WR1s. But a WR1 draws a DPI in about 1 game in 9. The floor cost in that game is about 9 pp, so the unconditional effect is about 1 pp. The part that can be **predicted** (top drawer against average) is a fraction of that, and it overlaps with aDOT and deep-target share, which the yards ladders already price through their variance. Detecting it at t 3 would take more than 10,000 flagged legs. One NFL season produces a few hundred. Team-level DPI is worth 0.25 × 15 ≈ 4 yards per team-game, which is negligible for team totals and spreads. **Dead for legs.** It is worth a post-mortem tag, because a receiving-yards NO-hit or floor miss with an accepted DPI on the player is a "yards moved to penalty" miss, not a model miss.

---

## 6. Cited results for NHL, NBA, NCAAB, NCAAF (not re-run)

These are not repeated, because six earlier briefs already measured them on the same data with walk-forward splits:

- **NHL** (CLA-154 / 244 / 339 / 433 / 517):
  - Expected vs realised power-play chances: r 0.148 (926 team-games).
  - Four-season tail totals: Over 9.5 at 6.3 / 8.1 / 7.4% by tercile; Brier worse on 5 of 5 targets.
  - Real Kalshi NO points legs: −3.8 ± 3.2 pp (1,759 legs); 0 of 24 Brier tests reach |z| 2.
  - Six game-leg types null against the DraftKings close.
  - `PP_CHANCES_HIGH` failed its first forward day.
  - The CLA-244 index drifts upward through the season (it flagged 66% of December legs); centre it by date.
  - Oracle drop of power-play-driven misses: 0 of 147 tickets rescued.
  - Player draw probability is well calibrated (12.6% predicted against 12.3% realised), but no market prices the event.
  - On production SOG legs, the drawing flag misses both YES floors and NO ceilings for first-unit skaters. That is dispersion, so it argues for a wider pmf, not a side. Dabble NHL unders on low takers (tk60 < 0.481): −15.4 pp (z −2.3), shadow only, partly a TOI proxy.
- **NBA** (CLA-147 / 237 / 332 / 438 / 518): the FT-dependence main effect gives ΔBrier 0.0. The interaction cell is placebo-matched, concentrated in Dec 15–26 and DEN games, and tied to the Protected-under-96¢ control. Usage terciles are null against the mid.
- **NCAAB** (CLA-159 / 249 / 344 / 518): priced on every leg class. Player floor interaction −0.4 ± 2.9 pp. The NO Over tail-total lead (z 2.4) is shadow only and does not carry to the NBA (opposite sign, z −1.0).
- **NCAAF** (CLA-518): penalties drawn do not persist (r 0.01). Committed penalties persist (r 0.20) and are worth about 5 yards for +1 SD.

---

## 7. Impact by priority

| Priority | Effect of penalty-drawing features | Action |
|---|---|---|
| Protected star floors (*PROT YES) | None in any sport. MLB K floors move the wrong way; NBA FT dependence is null; NHL drawing is two-sided | No rule. The *PROT ≥ 96¢ rule and the CLA-518 Protected-under-96¢ control carry more information than any drawing feature |
| Right-tail breakouts | NHL: two-sided spread for PP1 drawers. NFL: DPI cuts the drawer's yards. MLB: not tested | No rule |
| Independent extreme tail-total / spread boosters | NHL Over 9.5 null across four seasons; NFL team DPI ≈ 4 yards; NCAAB NO Over z 2.4 lead (NCAAB off live tickets) | No rule. NCAAB lead stays shadow only |
| Dabble 16-leg accuracy | NHL low-taker under lead −15.4 pp (z −2.3, shadow only); nothing else | Shadow only; no Dabble rule |
| Combo multiplier efficiency | None. No drawing feature changes the leg probability enough to change the rung or multiplier choice | None |
| Pre-bet / post-mortem audit | Realised drawing explains misses after the fact (NHL 4+ own chances: NO props 72.9% vs 85.0 ask; NFL DPI game −13 yards; MLB +1 pitch) | **Wire post-mortem tags only** (§8.3) |

---

## 8. Specification for the shadow-only pieces

### 8.1 Features (exact)

| Feature | Sport | Definition | Flag |
|---|---|---|---|
| `nhl_xo_c` | NHL | CLA-244 `xo / lo_r`, divided by the same-date mean over all team-games (CLA-433 fix) | top third of same-date values |
| `nhl_dr60` | NHL | Penalties drawn per 60, shrunk 48,000 s toward the rolling league rate (CLA-244) | none (dispersion input only) |
| `mlb_wdr` | MLB | §4.1 `wd / lb`, 150 pseudo-PA, against probable starters, current season only | `WD_HIGH` = `wdr ≥ 1.10` |
| `mlb_kdr` | MLB | §4.1 K-drawing ratio | control |
| `nfl_dpi_pt` | NFL | (DPIs drawn + 0.0141 × 50) / (targets + 50) over the current season | top decile among receivers with 30+ targets |
| `nfl_dpi_game` | NFL | Realised: accepted DPI on the player in this game (post-mortem only) | — |

### 8.2 Shadow output schema `cla525.penalty_draw_xsport.v1` (one JSONL row per leg)

```json
{
  "schema": "cla525.penalty_draw_xsport.v1",
  "slate_date": "YYYY-MM-DD",
  "sport": "MLB|NFL|NHL",
  "event_id": "string",
  "ticker": "string",
  "side": "yes|no",
  "leg_class": "k_floor|outs_floor|rec_yds_floor|pts_no|sog_yes|...",
  "entity_id": "player or team id",
  "opp_team": "string",
  "feature": "mlb_wdr|nfl_dpi_pt|nhl_xo_c",
  "value": 0.0,
  "flag": false,
  "ask": 0.0,
  "mid": 0.0,
  "p_prod": 0.0,
  "computed_at_utc": "ISO-8601, must precede event start",
  "action": "none",
  "realised": {"hit": null, "bb": null, "pitches": null, "dpi_drawn": null, "pp_chances_own": null},
  "pm_tag": null
}
```

`action` is always `"none"`. This feed never changes a ticket.

### 8.3 Post-mortem tags (worth wiring once Blaine approves; zero dollars)

- `NFL_DPI_YARDS_MOVED`: a receiving-yards leg on a player who drew an accepted DPI in the game.
- `MLB_WALK_EXIT`: a K or outs floor miss where the opposing lineup drew 4+ walks off the starter.
- `NHL_PP_CHANCE_GAME` (existing CLA-154 tag): own-team realised chances ≥ 4 on a points or SOG leg.

### 8.4 Pseudocode

```python
def mlb_wdr(team, date, season_rows, k=150, fallback=0.085):
    prior = [r for r in season_rows if r.date < date]          # strictly earlier dates
    lpa = sum(r.pa for r in prior); lbb = sum(r.bb for r in prior)
    lb = lbb / lpa if lpa > 2000 else fallback
    t = [r for r in prior if r.bat == team]
    wd = (sum(r.bb for r in t) + k * lb) / (sum(r.pa for r in t) + k)
    return wd / lb

def nfl_dpi_pt(player, date, rows, k=50, league=0.0141):
    t = [r for r in rows if r.player == player and r.date < date]
    return (sum(r.dpi for r in t) + k * league) / (sum(r.targets for r in t) + k)

def shadow_row(leg, feat_value, flag):
    assert leg.computed_at < leg.event_start                    # leakage guard
    return {**leg.core_fields, "feature": ..., "value": feat_value, "flag": flag, "action": "none"}
```

`CLA-525_scripts/README.md` holds the jq reference programs that produced every number above. No Python was executed.

### 8.5 Promotion criteria (all must hold; none is met today)

1. A forward test on legs dated after the sealed holdout, with priced Kalshi legs (ask and mid at bet time), and n ≥ 300 flagged legs for MLB outs floors or ≥ 1,000 for NFL receiving yards.
2. Flagged-minus-unflagged hit − mid at **t ≥ 3.0**, in the hypothesised direction, and the same sign in both halves of the forward window.
3. Walk-forward ΔBrier < 0 against the mid in every fold, with the overall gain at z ≤ −2.
4. A placebo market (MLB hits allowed; NFL receptions) shows no matching dip (the CLA-518 lesson).
5. The test is counted in the multiple-testing ledger (this brief adds 8 looks), and Blaine signs off before any live use.

**Kill rule:** MLB outs floors are killed if, after 300 flagged priced legs, the 95% interval excludes −1.5 pp. NFL DPI is not forward-tested at all; it stays a post-mortem tag only.

---

## 9. Limitations and holdout notes

- **The MLB baseline is a Poisson model, not a market.** The test shows that the flag does not *hurt* K floors relative to a pitcher-only model with an opponent-K adjustment. It cannot show any edge over Kalshi. The 2026 ladders could not be tested because there is no 2026 schedule with team ids on disk; a test plan would map each opposing starter to his 2025 team, or read the team codes in Kalshi tickers.
- The MLB starter is the **probable** pitcher. Openers and late scratches create a small amount of mismatch (14,568 of 14,606 sides matched).
- The NFL file covers 81 graded games, about 30% of the season. The receiver-trait χ² does not control for aDOT or deep-target share. The yard-cost SE treats receiver-games as independent.
- **Holdout:** NFL games with a kick-off at or after Dec 27, 2026, 00:00 PT (08:00 UTC) were filtered out before any statistic was computed. A first count-only scan of pass-interference text (a total of 127 plays) did include Dec 27 files. No Dec 27 result or leg was examined, and that raw extract was deleted. MLB inputs end in October 2025. Cited NHL, NBA and NCAAB extracts stop on Dec 26 or earlier.
- Standing rules restated: Protected Picks on every Kalshi parlay; *PROT on every YES player prop; Dabble slips exactly 16 legs; no player NO ceiling legs; switch players rather than tightening a capped rung; NCAAB off live tickets; stakes in dollars.

---

## 10. Recommendation for the queue

- **Close the penalty, whistle and foul-drawing family in all six sports.** Do not queue more NHL-06, NHL-07, NBA-10 or NCAAB-01 briefs.
- One open item, for the 2027 MLB season only: a priced forward test of `WD_HIGH` on **outs** floors (bound about 2 pp), with the kill rule in §8.5.
- Wire the three post-mortem tags (§8.3) through the normal sign-off path; they cost nothing and label misses correctly.
