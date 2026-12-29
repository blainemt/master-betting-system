# CLA-505 — Cross-Sport Transfer: Red-Zone Snap Share (catalog NFL-08)

Worker 6 (Claude Architect parallel worker). Written December 28, 2026, around 00:30 PT. Research and spec only: no bets, no RFQs, no production edits, no SQLite access. Every row in this brief is dated December 26, 2026 or earlier, so the December 27+ holdout stays sealed.

---

## 0. Verdict (read this first)

| Sport | Analog of "red-zone snap share" | Tested here? | Result | Recommended status |
|---|---|---|---|---|
| NFL | Red-zone (≤20) / goal-line (≤5) snap or opportunity share | Four prior briefs (CLA-134, 224, 319, 413) | **Null four times.** Overall opportunity share subsumes red-zone share; RB and WR/TE signs flip; it flips 0 placed tickets | **Retire as a selector.** Keep two tags only: last-4 snap share under 25% (NO-TD pool) and the implied-team-total table for QB passing-TD floors |
| NCAAF | Same as NFL | No (no participation or player red-zone play data on the box, and Kalshi has no NCAAF player-prop series) | Not testable | **Dead end for leg selection.** Only a team-level red-zone finishing rate could help tail totals; low priority |
| NHL | Power-play TOI share (PP1 = the "man-advantage zone"); tilt = PP share minus overall TOI share | **Yes, new test:** shots-on-goal floors and right-tail shots breakouts | Floors **null** (Brier worse with the feature). Right-tail shots breakout: top PP-share tercile hits 10.0% against 7.6% expected, z +2.24, h1 +0.6 / h2 +2.6. **Fails the 32-test correction** and does not improve Brier | **Shadow-only lead** for YES breakout ranking. No floor use. The prior same-unit dependence rule (CLA-242/338/340) is the transferable value |
| NBA | Rim-attempt share (restricted-area FGA share of team) and "rim tilt" = rim share minus FGA share | **Yes, new test:** points floors at about 0.6× mean and right-tail breakouts at about 1.5× mean | Floors **null** (max abs z 0.62; Brier 0.07377 baseline vs 0.07413 with the feature). Ceiling: top rim tercile 7.8% vs 9.1% expected (z −1.03) | **Null.** Matches CLA-143 drive/paint. Do not add |
| NCAAB | Rim share (team-level table exists in CLA-143) | Prior team-level tail-total test only (CLA-143: null) | Null on tail totals; player-level twin not built | **Low priority.** NCAAB is excluded from live tickets anyway |
| MLB | Plate appearances with runners in scoring position (RISP) / lineup slot 2–5 share (the "scoring-position zone") | No (off-season; per-PA lineup tables are on Drive, not the box) | Not testable now | **Spec only**, for RBI/runs floors when 2027 data lands; the expected effect is small next to lineup-slot PA volume |

**Bottom line.** "Share of a team's high-leverage scoring-proximity snaps" does not transfer as a leg-probability edge in any sport where it can be measured. In NFL, NBA and NHL the zone share is largely a function of overall usage, and the Kalshi mid and the production models already price it. The part of the idea that does transfer is about **dependence, not probability**: players who share the same scoring-zone deployment (NHL same PP unit, NFL QB + pass-catchers on a team that throws a TD) move together. That belongs in ticket construction (exposure caps), not in leg selection. The one new statistical lead from this brief (NHL top-PP-share right-tail shots) goes to the shadow log at z 2.24. It does not reach the bar for promotion.

Multiple-testing ledger entry for this brief: **32 tests** (Section 9). Promotions: **0**.

---

## 1. The mechanism being transferred

In NFL terms, red-zone snap share is P(player on field | team snap inside the opponent 20). The claim behind catalog NFL-08 is:

1. Touchdown and scoring props are driven by presence in the zone where scoring is concentrated. That zone is a small share of snaps but a large share of points.
2. Two players with the same overall snap share can have different zone shares (a "goal-line back" against a "between-the-20s back"). If that difference persists, the market might price TD legs off overall usage and miss it.

Generalized:

> **Zone-tilt hypothesis.** For a player *i* on team *k*, define the **zone share** `Z_i = (team scoring-proximity opportunities with i involved) / (team scoring-proximity opportunities)` and the **overall share** `S_i = (team opportunities with i involved) / (team opportunities)`. The tilt is `Z_i − S_i`. Hypothesis: as-of tilt predicts the player's scoring-stat floor and ceiling outcomes beyond what overall usage and the market already imply.

Each sport's "scoring-proximity zone":

| Sport | Zone | Zone opportunity unit | Overall unit |
|---|---|---|---|
| NFL / NCAAF | `yardline_100 ≤ 20` (and ≤ 5) | offensive snap / carry / target | offensive snap / carry / target |
| NHL | man-advantage (PP) | PP seconds on ice | total TOI seconds / game seconds |
| NBA / NCAAB | restricted area (within about 4 ft of the rim) | rim field-goal attempts | field-goal attempts |
| MLB | runners on 2B/3B (RISP) | PA with RISP | PA |

---

## 2. What earlier briefs already established (not re-derived here)

**NFL (four briefs on NFL-08).**
- CLA-134: past red-zone share predicts next-game red-zone share no better than overall share does (r 0.61 vs 0.62). RB tilt coefficient 0.46 (t 2.0); WR/TE none. Tilt moved no 90%+ floor or ceiling leg (32 contrasts, largest t 1.69). For WR/TE the sign reversed.
- CLA-224: whole-game snap share is positive in all 16 season-by-position fits, with no Brier gain (−0.00003 on 14,513 rows). Red-zone concentration adds nothing and worsens the NO-TD 85%+ cell.
- CLA-319: third null. QB 1+ passing-TD floor by implied team total: 73% at 19–21 and 92–95% at 29+; calibrated, Brier 0.1627 vs 0.1692. **This is the useful by-product.** Dependence: a pass-catcher's NO-TD vs own team throwing a TD −0.234; two NO-TD legs on one team −0.006 (independent).
- CLA-413: fourth null on placed tickets. Red-zone rules flip 0 tickets. 131 of 141 TD-leg misses were leg types the December 27 orders now ban (non-PROT YES TD, player NO-TD ceilings).
- Exact participation-based red-zone snap share was **never computed**: the parquet is zstd and the runner refuses Python. `CLA-224_scripts/rz_snap_share.py` (523 lines) is an unexecuted port.

**NHL (PP share is the closest analog; four-plus briefs).**
- CLA-152: prior 10-game PP share predicts tonight's share at r 0.88. The slope of NO-leg hits on PP share is −0.88 ± 0.19 against an own-rate ladder, but +0.06 ± 0.30 against the Kalshi mid. **The mid prices it.**
- CLA-242/338/340: same-unit pairs correlate. With `pp1 ≥ 0.20`, same-team pairs correlate 0.21 on 2+ points against 0.05 for other teammates (z 5.5). Opposite-side unit pairs hit 6–18% under the product.
- CLA-431: PP1 misses are team-scoring nights; tickets lost on leg count, not on share.

**NBA / NCAAB.**
- CLA-143/233/328/422: drives, paint touches and rim attempts are null on real legs and tail legs. 342 cells: 2 improved at z ≤ −2 and 47 got worse. Misses are minutes events.

---

## 3. New test A — NBA rim share and rim tilt on points floors and breakouts

### 3.1 Data

- Source: `research/claude_architect/reports/CLA-143_scripts/pg143.jsonl` (344 ESPN NBA summaries, 2026-10-20 to 2026-12-25, coordinate-based restricted-area attempts `ra` per player and team).
- Flat extract: `CLA-505_scripts/nba_pgr.jsonl` (7,578 player-games with minutes > 0). Check: 19,215 rim attempts out of 60,263 FGA = **31.9%**, a plausible league restricted-area share.
- As-of features: `CLA-505_scripts/nba_asof.jsonl` (3,965 rows). Window = last 15 games **strictly before** the game date, at least 8 prior games.

### 3.2 Exact feature definitions

For player *i* and game *g*, with *P* = the player's last ≤15 games strictly before `date(g)` and |P| ≥ 8:

```
m      = mean(pts over P)
rimf   = Σ ra_i / Σ fga_i                      # own shot diet: share of FGA at the rim
rims   = Σ ra_i / Σ team_ra                    # zone share: share of team rim attempts
fgas   = Σ fga_i / Σ team_fga                  # overall share
tilt   = rims − fgas                           # the red-zone "tilt" analog
```

Leg proxies (no prices; these are box-score rungs):
- Floor: `T = 5·floor(0.6·m / 5)`, outcome `f = 1[pts ≥ T]`. This lands at 91.9% hit, which is the 85–95% band the brief targets.
- Breakout: `T2 = 5·ceil(1.5·m / 5)`, outcome `c = 1[pts ≥ T2]`. This hits 9.1%.

Eligibility: `m ≥ 10`. DNP rows are dropped (minutes > 0), matching how a void behaves.

### 3.3 Walk-forward design

The program runs day by day, chronologically. For each game date *d*:
- **Baseline B**: the hit rate of all prior-date rows in the same `T/m` bin (width 0.05), shrunk to the prior overall rate with k = 20. Breakout baseline C uses the same construction on `T2/m` bins (width 0.1).
- **Feature model**: B shrunk toward the prior-date hit rate of rows in the same bin **and** the same rim tercile (k = 30). Tercile cut points come only from prior-date rows. The same is done separately for tilt.
- Warm-up: no predictions until 300 prior rows exist. The first scored date is 2026-11-12.

### 3.4 Results (file `CLA-505_scripts/res_nba_wf.json`)

Scored sample: **1,523 player-games, 182 players, 2026-11-12 to 2026-12-25.** Date-half split at 2026-12-08.

**Points floor (about 0.6× mean), overall hit 91.86%, baseline mean 91.89%:**

| Model | Brier |
|---|---|
| Baseline B | **0.07377** |
| + rim-fraction tercile | 0.07413 (worse) |
| + rim-tilt tercile | 0.07414 (worse) |

| Rim-fraction tercile | n | Hit | Expected (B) | z | H1 z | H2 z |
|---|---|---|---|---|---|---|
| Low | 506 | 91.70% | 91.52% | +0.15 | −0.42 | +0.56 |
| Mid | 527 | 91.27% | 92.00% | −0.62 | −0.85 | −0.09 |
| High | 490 | 92.65% | 92.16% | +0.41 | +0.37 | +0.22 |

| Rim-tilt tercile | n | Hit | Expected | z |
|---|---|---|---|---|
| Low | 499 | 92.18% | 91.47% | +0.58 |
| Mid | 518 | 91.51% | 92.12% | −0.52 |
| High | 506 | 91.90% | 92.07% | −0.15 |

**Points breakout (about 1.5× mean), overall hit 9.06%:**

| Model | Brier |
|---|---|
| Baseline C | **0.08243** |
| + rim-fraction tercile | 0.08297 |
| + rim-tilt tercile | 0.08283 |

| Rim-fraction tercile | n | Hit | Expected | z | H1 z | H2 z |
|---|---|---|---|---|---|---|
| Low | 506 | 9.49% | 9.26% | +0.18 | +0.61 | −0.32 |
| Mid | 527 | 9.87% | 9.30% | +0.45 | +0.29 | +0.34 |
| High | 490 | 7.76% | 9.09% | −1.03 | +0.02 | −1.37 |

**Reading.** The mechanism predicts that rim-heavy scorers are lower-variance: more free throws and fewer three-point swings, so a safer floor and fewer explosions. The floor side shows no sign of this at all; high-rim-share players hit 92.6% against 92.2% expected. The breakout side has the expected sign (7.8% vs 9.1%), but it is weak, appears only in the second half, and is not significant. This is a clean null that agrees with CLA-143. Floors are a minutes event (CLA-422), not a shot-location event.

### 3.5 Caveat

This baseline is a box-score rung model, not the Kalshi mid. Earlier briefs (CLA-143, CLA-152, CLA-273) found the mid is at least as calibrated as box models on these leg types. A null against the weaker baseline therefore implies a null against the mid. The converse would not hold: a positive result here would still have needed a priced test.

---

## 4. New test B — NHL power-play share on shots-on-goal floors and breakouts

Shots-on-goal floors are where NHL `*PROT YES` player floors live, and earlier PP briefs tested points and goals NO legs, not shots floors. That makes this the untested part of the NHL analog.

### 4.1 Data

- Source: `CLA-152_scripts/feat.jsonl` (11,412 skater-games from ESPN grading summaries, 2026-10-28 to 2026-12-26). It holds strictly prior PP share `sh10` (player PP seconds / team PP seconds over the last 10 games), shots rate `s10`, TOI `toi10`, prior games `na`, and the realized line `y.s` (shots on goal).
- Output: `CLA-505_scripts/nhl_wf.jsonl` and `res_nhl_wf.json`.

### 4.2 Exact definitions

```
eligible    : na ≥ 5, s10 ≥ 2.0, sh10 and toi10 present
zone share  : pp_share = sh10
tilt        : pp_tilt  = sh10 − toi10 / 3600        # PP share minus share of game time on ice
floor rung  : k = 2 if s10 ≥ 3.0 else 1;  f = 1[SOG ≥ k]
breakout    : K2 = ceil(s10) + 2;          c = 1[SOG ≥ K2]
baseline B  : prior-date hit rate in bin (floor(s10/0.25), k), shrunk k=20 to the prior overall rate
baseline C  : prior-date hit rate in bin (K2, half-unit of s10), shrunk k=20
feature     : B or C shrunk k=30 toward the prior-date rate in bin × as-of tercile of pp_share (or pp_tilt)
```

### 4.3 Results

Scored sample: **1,898 skater-games, 266 skaters, 2026-11-15 to 2026-12-26.** Half split at 2026-12-01.

**Shots floor, overall hit 84.1%:**

| Model | Brier |
|---|---|
| Baseline B | **0.13274** |
| + PP-share tercile | 0.13347 |
| + PP-tilt tercile | 0.13340 |

| PP-share tercile | n | Hit | Expected | z | H1 z | H2 z |
|---|---|---|---|---|---|---|
| Low | 591 | 82.4% | 84.0% | −1.06 | +0.49 | **−2.08** |
| Mid | 655 | 84.6% | 82.9% | +1.12 | +0.40 | +1.19 |
| High | 652 | 85.1% | 82.6% | +1.74 | +1.43 | +1.01 |

In the 85%+ baseline band (706 rows) the top tercile hits **83.8% against 87.1% expected (z −1.43)**, which is the opposite sign to the full sample. This is a null with sign instability.

By rung: 1+ SOG hits 86.3% (n 1,522, expected 84.9%); 2+ SOG hits 75.3% (n 376, expected 76.2%). A 2+ SOG floor on a 3-shot-per-game skater is about a 75% leg, which is below the 85–90% target band before any feature is applied.

**Shots breakout (SOG ≥ ceil(s10)+2), overall hit 9.0%:**

| Model | Brier |
|---|---|
| Baseline C | **0.08212** |
| + PP-share tercile | 0.08249 |
| + PP-tilt tercile | 0.08250 |

| PP-share tercile | n | Hit | Expected | z | H1 z | H2 z |
|---|---|---|---|---|---|---|
| Low | 591 | 7.4% | 8.4% | −0.88 | +0.71 | −1.98 |
| Mid | 655 | 9.5% | 8.1% | +1.32 | +0.15 | +1.71 |
| **High** | 652 | **10.0%** | 7.6% | **+2.24** | +0.60 | **+2.62** |

For the high tercile by floor rung: k=1 skaters 10.7% vs 8.2% (z +1.89, n 450); k=2 skaters 8.4% vs 6.3% (z +1.21, n 202).

**Reading.** On the right tail the mechanism holds in direction. First-unit PP skaters get the man-advantage minutes where shot volume spikes, so they over-shoot their own rate more often. The effect has a positive sign in both halves and both rungs, and its direction matches CLA-152 (YES 1+ point at share ≥ 0.80 hit 78.4% against production at 65.8%). But:

- z 2.24 does not clear the family-wise bar (|z| ≥ 3.16 for 32 tests).
- The shrunk feature model is **worse** on Brier, so the gain is not usable as a probability adjustment.
- CLA-152 showed the Kalshi mid already prices PP share on points legs (slope +0.06 ± 0.30). No shots quotes were joined here.

It goes in the shadow log as `NHL-PP-SOG-BREAKOUT` for YES-breakout ranking only. Any live use would be a `*PROT YES` SOG leg, and that needs a priced forward test first.

---

## 5. Per-sport transfer: analog, data, expected effect, test plan

### 5.1 NFL (origin)
- **Analog:** red-zone and inside-5 snap share; red-zone carry/target share.
- **Data:** play text from ESPN summaries (`data/raw/grading/espn_nfl_*.json`, 89 files) gives red-zone opportunities for 2026. Participation parquet for 2023–2025 is on disk but zstd-compressed, so it is unreadable in this runner. Kalshi `KXNFLTD` quote snapshot: one, in `CLA-224_scripts/td_quotes.jsonl`.
- **Expected effect on leg hit probability:** about 0 for Protected floors (yardage floors are driven by volume, not red-zone role). YES anytime-TD is the only leg type where it could matter, and it is not a floor; non-PROT YES TD is banned by the orders.
- **Test plan (one remaining test only):** run `CLA-224_scripts/rz_snap_share.py` → pytest → `exact_asof` on 2023–2025 participation where Python is allowed, then the **fidelity test**: does exact red-zone snap share improve the CLA-134 `tdpred` Brier (0.1630) by more than 0.001 on 2024–2025 out of sample? If not, retire NFL-08 permanently.
- **Retained by-products:** QB passing-TD floor by implied team total (CLA-319); the last-4 snap share < 25% tag on the NO-TD pool (research only, since player NO ceilings stay off tickets).

### 5.2 NCAAF
- **Analog:** identical to NFL.
- **Data:** no NCAAF participation or player red-zone play extract on the box. `CLA-083_scripts/ncaaf_pg.jsonl` has 1,539 rusher and receiver games from Nov 11 with box-score vacancy only. **Kalshi lists no NCAAF player-prop series** (CLA-083), so there is no leg to win.
- **Expected effect:** none on player legs. A team-level red-zone TD rate (TDs / red-zone trips) is the only route, and it would touch NO-Over tail totals. CLA-134 found the NFL team "finishing" twin had t −2.3 with no Brier gain, failing correction.
- **Test plan (low priority):** if CFBD drive data is pulled, build the as-of team red-zone TD% for both teams; walk-forward NO-Over (close + 17…28) with a total-by-spread control; require z ≥ 3 and a Brier gain over the close.

### 5.3 NHL
- **Analog:** PP TOI share (zone share) and PP tilt (PP share − TOI share). A secondary analog is the offensive-zone start share, tested as NHL-09: four briefs, null.
- **Data:** per-skater `powerPlayTimeOnIce` in ESPN grading summaries (320 files; gaps Dec 13–16 and Dec 19–25 PT). Extract: `CLA-152_scripts/feat.jsonl`.
- **Expected effect:** floors about 0 (this brief); right-tail shots/points +2 to +2.5 pp in absolute hit rate for the top tercile (this brief and CLA-152), probably priced by the mid; dependence +0.17 to +0.21 for same-unit pairs (CLA-340).
- **Test plan:** (1) join `KXNHLSOG*` quotes (if a quote snapshot exists) to `nhl_wf.jsonl` and test the high-PP-share breakout cell against the **mid**; (2) forward shadow for 21 slates; (3) promotion only for YES-breakout ranking inside the `*PROT` pool, never as a probability bump.

### 5.4 NBA
- **Analog:** rim-attempt share of team (zone share), rim tilt (rim share − FGA share), own rim fraction.
- **Data:** `data/raw/nba_v2/summary/*.json` with shot coordinates; extracted in `CLA-143_scripts/pg143.jsonl`.
- **Expected effect:** about 0 on floors (this brief: max abs z 0.62); −1 pp on breakouts for rim-heavy players (not significant).
- **Test plan:** closed. Do not reopen without a new mechanism, for example "rim share × opponent rim protector out", which belongs under injury-context briefs.

### 5.5 NCAAB
- **Analog:** rim share per team (team-level only; `CLA-143_scripts/cbb_rim.jsonl`, 1,767 games).
- **Data:** ESPN summaries `data/cbb/summaries/*.json` (2,757) include box scores; player-level rim coordinates were not extracted.
- **Expected effect:** none usable. NCAAB legs are excluded from live tickets by default, and tail totals were null in CLA-143.
- **Test plan:** none queued. NCAAB is research-only, and the NBA twin of the same feature is null.

### 5.6 MLB
- **Analog:** RISP plate-appearance share, the literal "scoring position". In practice it is the share of a team's RISP PAs that a batter takes, which is mostly lineup slot (2–5) × the on-base rate of the hitters in front of him.
- **Data:** per-PA tables are not on the box. `research/mlb_specialist/features/proj_lineup.py` and `batter_features.py` reference batting order; the parquet is on Drive. It is the off-season, so no forward test is possible before the 2027 season.
- **Expected effect:** on RBI/runs 1+ YES floors, small next to raw PA count. Slot 2–4 has about 4.5+ PA against about 3.8 for slot 8–9. RISP share mostly re-labels that, and the market already prices projected lineup slot.
- **Test plan (2027):** as-of `risp_pa_share = PA_with_RISP / team_PA_with_RISP` over 30 days, and `risp_tilt = risp_pa_share − pa_share`; outcome RBI ≥ 1 and TB floors; baseline = lineup-slot × team implied runs; require Brier gain > 0.001 and z ≥ 3 against the mid.

---

## 6. Impact by brief priority

| Priority | What this topic contributes |
|---|---|
| **Protected star floors (`*PROT YES`)** | Nothing in NBA, NFL or NHL. Rank floors by mid (CLA-204) with the 96c+ `*PROT` gate (CLA-276/296). Zone share adds no floor accuracy in any measured sport |
| **Right-tail breakouts** | One shadow lead: NHL top-PP-share skaters over-shoot their own shot rate (10.0% vs 7.6%, z 2.24). NBA rim-heavy players under-explode slightly (n.s.). Use only as a tie-breaker inside an already-qualified YES pool |
| **Independent extreme tail-total/spread boosters** | None. Expected PP seconds correlate 0.07 with realized PP seconds (CLA-152). The NFL team finishing twin fails correction (CLA-134). NBA and NCAAB rim twins are null (CLA-143) |
| **Dabble 16-leg accuracy** | No selector gain. The dependence lint applies: avoid two same-PP-unit skaters' upside legs, and avoid a QB passing-TD floor with a pass-catcher's NO-TD leg on the same slip |
| **Combo multiplier efficiency** | Indirect: same-zone-unit pairs carry correlated misses, so a 16-leg or 50x+ ticket with three PP1 legs from one team has fewer effective independent legs than it appears. Treat each same-unit cluster as **one exposure unit** (CLA-340 exposure ledger) |
| **Pre-bet / post-mortem auditing** | Add the two lint flags in Section 8. CLA-413/431 showed misses on these leg types are construction and leg-count events, not zone-share events |

---

## 7. Prototype (Python, unexecuted)

The runner refuses Python, so the analysis above was done in jq; the programs are in `CLA-505_scripts/README.md`. The following is a port for a Python-capable worker, written but **not executed**.

```python
# cla505_zone_share.py  (research prototype, NOT production; never executed in this runner)
"""Cross-sport zone-share / zone-tilt features and walk-forward cell test.
Inputs: per-player-game rows with columns
  date, player_id, team, zone_opp, team_zone_opp, opp, team_opp, stat, (optional) mean_rate
Sport adapters map raw fields:
  NBA : zone_opp=ra,           team_zone_opp=team ra,        opp=fga,     team_opp=team fga,     stat=pts
  NHL : zone_opp=pp_seconds,   team_zone_opp=team pp_seconds,opp=toi,     team_opp=3600,         stat=sog
  NFL : zone_opp=rz_snaps,     team_zone_opp=team rz_snaps,  opp=snaps,   team_opp=team snaps,   stat=td / yds
  MLB : zone_opp=pa_risp,      team_zone_opp=team pa_risp,   opp=pa,      team_opp=team pa,      stat=rbi
"""
import numpy as np, pandas as pd

WINDOW = {"NBA": 15, "NHL": 10, "NFL": 4, "NCAAF": 4, "NCAAB": 10, "MLB": 30}
MIN_PRIOR = {"NBA": 8, "NHL": 5, "NFL": 3, "NCAAF": 3, "NCAAB": 6, "MLB": 15}

def asof_features(df: pd.DataFrame, sport: str) -> pd.DataFrame:
    """Strictly-prior rolling sums; row for game g uses games with date < date(g)."""
    w, mp = WINDOW[sport], MIN_PRIOR[sport]
    df = df.sort_values(["player_id", "date"]).copy()
    g = df.groupby("player_id", group_keys=False)
    for c in ["zone_opp", "team_zone_opp", "opp", "team_opp", "stat"]:
        df[f"p_{c}"] = g[c].transform(lambda s: s.shift(1).rolling(w, min_periods=mp).sum())
    df["n_prior"] = g["stat"].transform(lambda s: s.shift(1).rolling(w, min_periods=1).count())
    df["zone_share"] = df.p_zone_opp / df.p_team_zone_opp
    df["overall_share"] = df.p_opp / df.p_team_opp
    df["zone_tilt"] = df.zone_share - df.overall_share
    df["zone_frac"] = df.p_zone_opp / df.p_opp          # NBA rim fraction analog
    df["m"] = df.p_stat / df.n_prior.clip(upper=w)
    return df[df.n_prior >= mp]

def walk_forward_cells(df, outcome, bin_col, feat, k_base=20, k_feat=30, warmup=300):
    """Chronological: tercile cuts and bin rates from strictly earlier dates only."""
    out, prior = [], pd.DataFrame()
    for d, day in df.groupby("date", sort=True):
        if len(prior) >= warmup:
            c1, c2 = np.quantile(prior[feat], [1/3, 2/3])
            tq = lambda x: np.select([x < c1, x < c2], [0, 1], 2)
            P = prior.assign(q=tq(prior[feat].values)); G = P[outcome].mean()
            for _, r in day.iterrows():
                q = int(tq(np.array([r[feat]]))[0])
                Pb = P[P[bin_col] == r[bin_col]]
                B = (Pb[outcome].sum() + k_base * G) / (len(Pb) + k_base)
                Pbq = Pb[Pb.q == q]
                Bq = (Pbq[outcome].sum() + k_feat * B) / (len(Pbq) + k_feat)
                out.append(dict(date=d, player_id=r.player_id, q=q, y=r[outcome], B=B, Bq=Bq))
        prior = pd.concat([prior, day])
    res = pd.DataFrame(out)
    brier = lambda p: float(((res[p] - res.y) ** 2).mean())
    cells = res.groupby("q").apply(lambda x: pd.Series(dict(
        n=len(x), hit=x.y.mean(), exp=x.B.mean(),
        z=(x.y.sum() - x.B.sum()) / np.sqrt((x.B * (1 - x.B)).sum()))))
    return res, dict(brier_base=brier("B"), brier_feat=brier("Bq")), cells

# Golden values (jq run, this brief):
#   NBA floor  n=1523 brier_base=0.07377 brier_rimf=0.07413 ; top-tercile z=+0.41
#   NBA ceil   n=1523 brier_base=0.08243 brier_rimf=0.08297 ; top-tercile z=-1.03
#   NHL floor  n=1898 brier_base=0.13274 brier_pp=0.13347   ; top-tercile z=+1.74
#   NHL ceil   n=1898 brier_base=0.08212 brier_pp=0.08249   ; top-tercile z=+2.24
```

A port reproduces the jq numbers only if it uses the same bins (`T/m` width 0.05 for the NBA floor, 0.1 for the NBA ceiling; NHL `(floor(s10/0.25), k)` and `(K2, half-unit)`) and the same treatment of ties at the cut (strict `<`).

---

## 8. Shadow-output schema and lint flags

One JSON line per candidate leg per slate, written to a research-only path (for example `research/claude_architect/shadow/cla505_zone_share_<date>.jsonl`). It is **never** read by `fast_parlay_placer.py`, `prewarm_pool.py` or any live gate.

```json
{
  "schema": "cla505.zone_share.v1",
  "slate_date": "2027-01-03",
  "built_utc": "2027-01-03T18:05:00Z",
  "sport": "NHL",
  "ticker": "KXNHLSOG-...",
  "side": "yes",
  "is_prot": true,
  "player_id": "4062251",
  "team": "WSH",
  "asof_last_game_date": "2027-01-01",
  "n_prior": 10,
  "zone_share": 0.61,
  "overall_share": 0.26,
  "zone_tilt": 0.35,
  "zone_tercile": 2,
  "tercile_cuts": [0.31, 0.62],
  "mid": 0.12,
  "ask": 0.13,
  "base_p": 0.076,
  "flags": ["NHL_PP_SOG_BREAKOUT_SHADOW"],
  "same_zone_unit_cluster": "WSH-PP1",
  "cluster_size_on_ticket": 1,
  "action": "log_only",
  "graded": null
}
```

Flags (all **log-only**):
- `NHL_PP_SOG_BREAKOUT_SHADOW`: NHL skater with `s10 ≥ 2` and PP share in the as-of top tercile, on a YES SOG rung ≥ ceil(s10)+2. Ranking tie-break only.
- `ZONE_UNIT_CLUSTER_GE2` (lint): two or more same-side legs on a ticket or Dabble slip whose players share a zone unit (same NHL PP unit with `pp1 ≥ 0.20`; or an NFL QB passing-TD floor plus a same-team pass-catcher TD leg). It reports the effective leg count as `legs − (cluster_size − 1)` per cluster. This is an audit field; it does not block.
- `NFL_LOW_SNAP_NO_TD_TAG`: NFL non-QB with last-4 snap share < 25%. Research only, because player NO legs are off live tickets.

Grading fields to fill after settlement: `graded = {"result": 0|1, "stat": <int>, "void": bool}`.

---

## 9. Multiple-testing ledger (this brief)

| # | Test family | Count |
|---|---|---|
| 1 | NBA floor × {rimf, tilt} × 3 terciles | 6 |
| 2 | NBA ceiling × {rimf, tilt} × 3 terciles | 6 |
| 3 | NBA Brier {floor, ceil} × {rimf, tilt} | 4 |
| 4 | NHL floor × {pp share, pp tilt} × 3 terciles | 6 |
| 5 | NHL ceiling × {pp share, pp tilt} × 3 terciles | 6 |
| 6 | NHL Brier {floor, ceil} × {share, tilt} | 4 |
| | **Total** | **32** |

Date-half splits, by-rung splits and the 85% band are diagnostics on the same cells, not extra hypotheses. Bonferroni two-sided α 0.05 / 32 → |z| ≥ 3.16. **Largest |z| = 2.24 (NHL PP-share top tercile, shots breakout). 0 survive. 0 promotions.** Across the topic, the cumulative NFL-08 family now holds 4 NFL briefs plus this brief, and none has produced a promotable rule.

---

## 10. Promotion criteria (for any zone-share rule, any sport)

A rule from this family may be proposed to Blaine (research cannot promote it itself) only if **all** of these hold:

1. **Priced:** evaluated against the Kalshi **mid** at the leg's pre-tip timestamp (quotes under 5c wide; CLA-125), not against a box model.
2. **Brier:** the walk-forward Brier with the feature beats the mid by ≥ 0.001 on ≥ 500 graded legs.
3. **Significance:** forward t-stat ≥ 3.0 (standing order) on legs placed after the rule was frozen, with clustered SEs by game date. The rule must also survive this brief's family correction (|z| ≥ 3.16 in the frozen form).
4. **Stability:** same sign in each chronological half and in ≥ 2 of 3 month blocks.
5. **Leg-type compliance:** applies only to permitted leg types (`*PROT YES` player legs at 96c+ for floors; winning-side YES; vetted tail-total NO boosters). It must never create a player NO ceiling or a tighter-rung substitution on a capped player; if a capped safer rung blocks a player, switch players.
6. **Single-contract paper test first**, logged in the multiple-testing ledger, with one untouched holdout. The December 27+ results remain sealed for this family.
7. **Ticket replay:** on replayed placed tickets it must rescue more tickets than it breaks, counting a flip only if ≥ 2 legs remain (CLA-413 trap).

Current status against these: NBA rim share fails 2; NHL PP shots breakout fails 2 and 3 and is unpriced; NFL fails 2, 3 and 7.

---

## 11. Red-team (Maya) notes on this brief's own tests

- **Baseline weakness cuts one way only.** Both baselines are bin-rate box models. A null against them implies a null against the mid, because the mid was shown at least as calibrated (CLA-103/273). The positive NHL lead is the result most likely to vanish against the mid, as PP share did on points in CLA-152.
- **Selection of rung.** The NBA floor at `0.6·m` and the NHL `k` rule are synthetic rungs, not quoted ones. Real `*PROT` floors cluster at 96c+, which is a far thinner tail (about 4% miss) than the 8% misses here. A zone effect on 4% misses would need about 10× more data to detect.
- **Tercile on an eligible-only population.** In NHL the `s10 ≥ 2` filter makes the PP-share cut points high (the top-tercile minimum `sh10` is about 0.70). The "top tercile" here is close to "PP1 regulars among high-volume shooters", the same leg class CLA-152 found priced.
- **Leakage check.** All features use strictly earlier dates. Tercile cut points and bin rates are recomputed each date from earlier rows only. DNP exclusion uses the outcome's minutes (>0), which matches void behaviour on Kalshi but slightly inflates the floor hit rate for both arms equally.
- **Season coverage.** NBA has one partial season (44 scored dates); NHL has 42 scored dates with an ESPN file gap in mid-December. Both are below the power needed for a 1 pp effect at 90%+.

---

## 12. Exploration notes (Sora, 15% slot)

- **Hypothesis (testable):** the transferable object is the *zone-unit graph*. It links players who share a scoring-zone deployment: NHL PP units, NFL red-zone personnel groupings, NBA closing lineups. Its edges carry the positive miss correlation that inflates real ticket failure versus the product of leg probabilities. A per-ticket "effective independent legs" metric built from this graph could explain part of the +0.60 ticket-miss gap against asks (CLA-295). Send to Maya: replay `CLA-431`/`CLA-436` graded NHL tickets and compute realized vs product win rates by number of same-unit clusters.
- **Dead end:** RISP share in MLB is mostly lineup slot × on-base rate of the hitters in front, which the market and projected lineups already carry. Do not build it ahead of 2027 data.
- **Dead end:** NCAAF has no Kalshi player props, so the direct transfer has no leg to win.

---

## 13. Reproduction

All extracts and programs are in `research/claude_architect/reports/CLA-505_scripts/`. `README.md` there has the one-line jq programs exactly as run.

| File | Rows | Content |
|---|---|---|
| `nba_pgr.jsonl` | 7,578 | NBA player-games with rim attempts and team totals |
| `nba_asof.jsonl` | 3,965 | Strictly-prior 15-game NBA features (m, sd, rimf, rims, fgas, tp3, ftr) |
| `nba_wf.jsonl` | 1,523 | NBA walk-forward predictions (B, Bq, Bt, C, Cq, Ct) and outcomes |
| `res_nba_wf.json` | 1 | NBA summary |
| `nhl_wf.jsonl` | 1,898 | NHL walk-forward predictions and outcomes |
| `res_nhl_wf.json` | 1 | NHL summary |

Inputs (read-only, all from earlier briefs): `CLA-143_scripts/pg143.jsonl`, `CLA-152_scripts/feat.jsonl`. No SQLite database, `-wal`/`-shm` file, live model or production file was opened. All tools used were jq, grep, ls and cat.
