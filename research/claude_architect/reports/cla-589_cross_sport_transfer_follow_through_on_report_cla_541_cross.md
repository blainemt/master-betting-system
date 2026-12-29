# CLA-589 — Follow-through on CLA-541: Umpire Called-Strike Tendency (official "zone composition") across the 6 core sports

**Worker:** Claude Architect, Worker 3 · **Run:** 2026-12-28, ~04:17–04:40 PT · **Mode:** research only (no bets, no RFQs, no production edits, no commits)
**Parent:** `research/claude_architect/reports/cla-541_cross_sport_transfer_umpire_called_strike_tendency.md` (0 promotions, log-only shadow tag)
**Scripts and extracts:** `research/claude_architect/reports/CLA-589_scripts/` (README has every jq body and the golden values)
**Personas:** Devon built the follow-through tests (§3–§5). Maya's audit is in §10. Sora's note is in §11.

---

## 0. Verdict

**0 promotions. The CLA-541 verdict holds and is now tighter at the two places it was weakest.** CLA-541 inferred that crew composition cannot reach an NBA star points floor. It got there with a mechanism *assumption*: that the star takes his share of the crew's extra free throws. It also left the NCAAB result ("composition persists, r 0.17") unexplained. This follow-through tests both directly. It also adds the one form of official composition that matters for **winning-side YES anchors**: which *team* the crew's whistle favours.

| # | New test | Sport | Result | What it changes |
|---|---|---|---|---|
| 1 | **Player-level chain.** As-of crew composition z → a star's free throws and points vs his own as-of mean | NBA, 2025-26 + 2026-27 | Star (≥ 6 FTA/game) **−0.085 ± 0.102 FTA per crew SD** (n 1,591 player-games, 956 games); points −0.17 ± 0.21. Realised game composition: +0.161 FTA per unit, **z 10.7** | The chain breaks at the first link, the as-of index. The 95% upper bound on a star points floor is **+0.7 pp per SD**. The +2.6 pp YES-points cell in CLA-541 would need **+1.1 FTA per SD**, about 11 SE outside the data |
| 2 | **Game-clustered SE** on CLA-541's legs | NBA legs, Dec 3–25 | YES points 85c+: +2.5 ± **1.9** (z 1.3), against 1.3 date-clustered. Tier calibration has no monotone HI/LO pattern | The only nominal |z| ≥ 2 cell in CLA-541 is z 1.3 when clustered properly |
| 3 | **Directional composition:** a crew index of home-minus-away FTA | NBA | Persistence r **0.014** (n 523). Against home cover (ATS) r **−0.003** (n 239). Even *realised* home FTA edge vs ATS is only r 0.022 | Nothing for moneyline/spread anchors. Crews do not carry a home lean |
| 4 | **NCAAB confound decomposition** | NCAAB 2026-27 | r(IC, c) 0.173 → **0.043** after home-conference demeaning and → 0.052 after home-team demeaning. Leak-free: crew coefficient 1.58 → **0.94** (z 3.2) once both teams' as-of composition is controlled. Against DK close the crew-only part is +0.72 pts/SD (**z 1.33**) | About 40–75% of CLA-541's NCAAB "official" persistence is team/conference style. A crew-only residual survives in FTA, but it does not beat the close at z ≥ 2. NCAAB stays off live tickets anyway |

**Transfer table (follow-through status, all 6 core sports)**

| Sport | Composition analog | Data on disk | Expected effect on leg hit probability | Status after CLA-589 |
|---|---|---|---|---|
| MLB (native) | Called strikes above expected on takes | Takes parquet is zstd (unreadable in runner); 7 prior nulls (CLA-095…449) | 0.15–0.5 pp on K 2+ floors per SD; −0.27 ± 0.68 pp/SD measured on 15,638 real Kalshi K sides | Closed until the 2027-11-15 checkpoint (CLA-216) |
| NBA | FTA per foul above league ratio (shooting-foul boundary); new directional form: home FTA edge | 4,006 games with crews; 32,083 as-of player-games (new); 10,685 Kalshi legs | Star floor ≤ +0.7 pp/SD (95% bound), point estimate −0.5 pp; role ≤ 0.1 pp; spread/ML anchors ≈ 0 | **Closed for legs.** Log-only tag kept to 2027-04-15 retirement check |
| NCAAB | Same as NBA | 2,757 games, crews post-game only, DK close | Total tail ≈ +0.7 pts/SD vs close (z 1.3, unproven) → ≈ 0.4 pp on a far-tail total | Data-blocked pregame; NCAAB excluded live. Parked |
| NHL | Non-PP PIM per PP chance (coincidentals/majors) | 4,535 games (CLA-246) | ≤ 0.1 pp on NO Over 9.5 | Retired in CLA-541 (r 0.015, 4 seasons). Not re-run |
| NFL | Penalty first downs ÷ accepted penalties (drive-extending share) | 81 games, one season; no readable multi-season penalty-type file | ≈ 0 (referee identity vs total r −0.02 over 27 seasons, CLA-148) | Data-blocked. Test plan in §6.5 |
| NCAAF | Same as NFL | 0 of 314 summaries list officials | ≈ 0 | Data-blocked |

**What to wire:** keep CLA-541's log-only `cla541.crew_zone_comp.*` tag. Add the player-chain monitor in §7 as the **cheap early-retirement gate**: player-games pile up about 15× faster than graded 85c+ legs. Nothing reaches a ticket, a rank, a stake or a rung.

---

## 1. Why a follow-through, and what was open

CLA-541 left three things inferred rather than measured.

1. **The leg bound was a calculation, not a measurement.** "One crew SD = +0.32 game FTA, so a star with 35% of his team's FTA gains about 0.056 FTA" assumes the extra free throws flow to players in proportion to usage. A big-zone crew might instead concentrate them on rim attackers, the stars most often carried as `*PROT` points floors. In that case the star effect could be several times larger than the proportional share. That is the only route by which the +2.6 pp YES-points cell could be real, so it had to be tested at the player level.
2. **The legs SE was clustered by date.** All legs in one game share one crew z, so the right cluster is the game. Game clusters are coarser, so the SE should rise.
3. **The NCAAB persistence was not decomposed.** NCAAB crews are regional and repeatedly work the same home courts in November. An "official" index could be re-measuring the home team's or the conference's free-throw style. Books price team style.

A fourth item comes from the brief's priority on **winning-side YES legs**. The MLB umpire idea is about *which way* a borderline call goes. The cross-sport form most relevant to moneyline and spread anchors is *which team* the borderline whistle favours. CLA-541 tested only the total-free-throw direction, so the directional form is new here.

---

## 2. Data and leak controls

| Source | Rows | Window | Use |
|---|---|---|---|
| `CLA-541_scripts/nba_g541.jsonl` | 4,006 games | 2023-10-24 → 2026-12-25 | As-of crew composition `ic`, `nmin`, realised `c` |
| `data/nba_factors/summary_slim/*.json` → `pg_slim.jsonl` | 1,237 games | 2025-10-21 → 2026-10-20 | 2025-26 player and team FTA and points from play text |
| `data/raw/nba_v2/summary/*.json` → `pg_v2.jsonl`, `sp_v2.jsonl` | 344 games | 2026-10-20 → 2026-12-25 | 2026-27 player box, ESPN pickcenter spread |
| `CLA-541_scripts/legs541_nba.jsonl` | 10,685 legs | 2026-12-03 → 2026-12-25 | Real Kalshi NBA legs with side bid/ask |
| `CLA-541_scripts/ncaab_g541.jsonl` + `CLA-148_scripts/ncaab_g.jsonl` + `CLA-044_scripts/analysis_2027.jsonl` | 2,757 games | 2026-11-01 → 2026-12-24 | NCAAB crew index, teams, conferences, DK close |

- **Holdout:** every row is dated before 2026-12-27. The v2 extract filters `d < "2026-12-27"` explicitly. No SQLite file was opened.
- **As-of:** the crew z uses CLA-541's centring rule: same-season rated games with an earlier date (≥ 30), else the prior season. Player baselines `bf` (FTA) and `bp` (points) are means over the player's strictly earlier games in the same season, with ≥ 5 required. NCAAB team priors use strictly earlier dates, with states updated after the whole day.
- **Extract check:** play-text team FTA equals box FTA in 1,222 of 1,227 games (1,226 within 2). Play-text points run 2.2 short per game, so 2025-26 points are a secondary outcome. FTA, the mechanism variable, is exact.
- **Rated:** `nmin > 29` for NBA, the same as CLA-541.

---

## 3. NBA player-level chain (test 1)

**Model.** For player-game *i* in game *g*: `y_i = FTA_i − bf_i` (and `PTS_i − bp_i`), `x_g = zc_g`. OLS slope with a game-clustered sandwich SE. Usage classes are set on the as-of FTA mean, so they are fixed before the game.

| Usage class (as-of FTA/game) | Mean bf | n player-games (games) | FTA per crew SD | Points per crew SD | FTA per unit **realised** game c |
|---|---|---|---|---|---|
| Star (≥ 6) | 7.51 | 1,591 (956) | **−0.085 ± 0.102** (z −0.83) | −0.165 ± 0.208 | **+0.161 ± 0.015 (z 10.65)** |
| Mid (3–6) | 4.17 | 4,546 (1,235) | +0.044 ± 0.046 (z 0.96) | +0.099 ± 0.110 | +0.094 ± 0.007 (z 14.4) |
| Low (< 3) | 1.37 | 18,303 (1,260) | −0.007 ± 0.015 | −0.020 ± 0.049 | +0.037 ± 0.002 (z 17.9) |

By season, stars: 2025-26 −0.076 ± 0.117 (n 1,254); 2026-27 −0.114 ± 0.212 (n 337). Both seasons have the same sign, and both are null.

**Reading.**
- **Realised composition flows to stars disproportionately.** Per unit of game composition a star gains 0.161 FTA, against 0.037 for a low-usage player. That is 4.4× for 5.5× the baseline, so roughly proportional with a slight lean away from stars. So the "rim attackers soak up a big-zone crew" route is not a multiplier. CLA-541's proportional assumption was about right.
- **The as-of index transmits nothing.** The mechanism predicted **+0.056 FTA per SD** for stars. The measured value is −0.085 ± 0.102, so the 95% CI is [−0.285, +0.115]. The data cannot tell the mechanism from zero, which is expected. They do exclude anything a ticket could use.
- **Bound on a `*PROT` star points floor.** The star points residual SD is 7.9. At an 85% rung the normal density gives 0.233/7.9 = 2.95 pp per point. The 95% upper bound of +0.243 points per SD is therefore **≤ +0.7 pp per crew SD**, and the point estimate is −0.5 pp.
- **CLA-541's +2.6 pp YES-points cell would need** +0.88 points, or about +1.1 FTA, per SD for the players on those legs. That lies (1.1 + 0.085)/0.102 ≈ **11.6 SE** outside what the player-games show. The cell was noise.

**Power, so nobody re-queues this hoping for more data.** To see the mechanism-size +0.056 FTA at z 2.5, the SE must fall to 0.022. That needs about 1,591 × (0.102/0.022)² ≈ **33,000 star player-games, or roughly 26 NBA seasons.**

---

## 4. NBA legs re-clustered and calibration by tier (test 2)

Leg classes here use **mid ≥ threshold** (CLA-541 used the ask), so the counts are lower than CLA-541's. Slope is `hit − mid` on `x = sgn · zc`, with a game-clustered SE.

| Class | n legs (games) | Slope pp per SD | SE (game) | z | CLA-541 (date-clustered) |
|---|---|---|---|---|---|
| Points 85c+ | 952 (73) | +0.1 | 1.0 | 0.1 | +0.6 ± 0.9 |
| **Points YES 85c+ (`*PROT` floors and other YES)** | 213 (71) | +2.5 | **1.9** | **1.32** | +2.6 ± 1.3 (z 2.02) |
| All 85c+ | 4,008 (73) | −0.2 | 0.6 | −0.3 | −0.4 ± 0.5 |
| All 90c+ | 2,155 (73) | −0.5 | 0.7 | −0.7 | — |

**Calibration by crew tier, all 85c+ legs (hit % vs mid %, Brier)**

| Tier | Over/YES side: n, hit, mid, Brier | Under/NO side: n, hit, mid, Brier |
|---|---|---|
| HI (zc ≥ +1) | 170 · 90.0 · 88.8 · 0.0898 | 428 · 92.1 · 91.0 · 0.0735 |
| MID | 783 · 91.4 · 89.8 · 0.0788 | 1,924 · 91.8 · 90.9 · 0.0744 |
| LO (zc ≤ −1) | 203 · 90.1 · 89.5 · 0.0890 | 500 · 90.6 · 91.1 · 0.0836 |

- If the hypothesis were true, over legs would gain most under HI crews and under legs under LO crews. The over gaps are HI +1.2, MID +1.6 and LO +0.6. The under gaps are HI +1.1, MID +0.9 and LO −0.5. Neither ordering is monotone, and the under side runs the *wrong* way for LO crews. All six cells are inside ±1.6 pp of the mid, which matches the known "safe legs run about 1 pp above the mid" result (CLA-103/274).
- **Conclusion:** with the right clustering, no cell in CLA-541's leg table reaches |z| 2, so the Bonferroni discussion there is moot.

---

## 5. Directional composition and NCAAB decomposition (tests 3–4)

### 5.1 NBA: does a crew favour the home side? (winning-side YES anchors)

Feature: official running mean of `dh − league mean dh`, where `dh` = home FTA − away FTA. The league mean uses earlier games only, once there are more than 50. Shrinkage is K = 20, the crew index is the mean over the crew, and rated games have `nmd > 29`. Official histories start in 2025-26, so the rated set is smaller.

| Test | n | r | z |
|---|---|---|---|
| Persistence, pooled | 523 | 0.014 | 0.32 |
| Persistence 2025-26 / 2026-27 | 284 / 239 | −0.007 / 0.055 | −0.11 / 0.85 |
| Crew index → home margin (2026-27) | 239 | 0.075 | 1.16 |
| Crew index → home cover (margin + home spread) | 239 | **−0.003** | −0.05 |
| *Realised* home FTA edge → home cover | 239 | 0.022 | 0.34 |

- The crew index SD is 0.58 FTA and the mean home FTA edge is +0.55. Crews carry no measurable home lean.
- **More useful:** even the *realised* home FTA edge barely relates to covering (r 0.022). Free-throw edges are mostly endogenous, because trailing teams foul late. So the directional form of the umpire idea cannot help a moneyline or spread anchor even with a perfect forecast. **Closed** for NBA. The same endogeneity argument applies to NCAAB (more late fouling) and to NHL power-play differential, where "even-up" calls are documented. No test is needed there to decide that it cannot reach anchors.

### 5.2 NCAAB: how much of "official composition" is really the teams?

| Specification | n | Crew → game composition `c` | Crew → points − DK close |
|---|---|---|---|
| CLA-541 raw (nmin ≥ 5) | 1,233 / 1,154 | r 0.173 (z 6.06) | r 0.026 (z 0.89) |
| Conference games only | 99 | r −0.041 | r 0.101 |
| Non-conference only | 1,134 / 1,055 | r 0.197 (z 6.62) | r 0.024 |
| Home-conference demeaned (full-sample means; diagnostic) | 1,233 / 1,154 | **r 0.043 (z 1.50)** | r 0.035 (z 1.20) |
| Home-team demeaned (teams ≥ 3 games; diagnostic) | 1,071 | **r 0.052 (z 1.71)** | — |
| **Leak-free: `c ~ ic + tp`** (tp = both teams' as-of composition) | 1,091 / 1,082 | ic 1.58 → **0.94 ± 0.29 (z 3.22)**; teams z 6.19; r(ic, tp) 0.35 | ic **+1.07 per unit (z 1.33)**; teams −0.13 (z −0.57) |

- Almost all of CLA-541's NCAAB persistence comes from November non-conference games, where one regional crew pool works the same home floors. Removing the home side's mean takes out 70–75% of the correlation. The leak-free version is the honest one: it removes about 40% of the crew coefficient, and a crew-only part survives at z 3.2.
- Against the DraftKings close the team part is fully priced (z −0.57). The crew-only part points the hypothesised way: one crew SD (0.673 units) gives **+0.72 points against the close**, but at z 1.33 on a single season. That would be about +0.4 pp on a far-tail NCAAB total NO leg. It is not identified, and NCAAB is excluded from live tickets. No pregame NCAAB crews exist on disk (CLA-238: `not_covered_ncaab`). It is **parked**, not killed (§11).

---

## 6. Per-sport test plans (what would actually move the verdict)

### 6.1 MLB (native)
- **Analog:** called strikes above expected on takes. CLA-095's shrink is about 9 plate games.
- **Data:** plate-umpire ids plus the takes parquet (zstd, unreadable in this runner).
- **Expected leg effect:** 0.15–0.5 pp per SD on K 2+ floors. Measured −0.27 ± 0.68 pp on 15,638 real sides.
- **Test plan:** run once on a box that can read zstd. Use the CLA-541 index form (composition = called strikes − expected strikes on takes, no volume term) and as-of shrink K = 9. Do it *after* the 2027 assignment is public (MLB-06's rule). Gate: forward slope on 2027 K sides z ≥ 2.0 with the right sign, *and* the player-chain analog: starter K − as-of K per SD ≥ +0.05 with the 95% CI excluding 0. Checkpoint 2027-11-15.

### 6.2 NBA
- **Status:** closed for legs. Keep the shadow tag only to run the 2027-04-15 retirement check (§8).
- **Test plan:** monthly, re-run §3 on new player-games (T1 is cheap). Retire early if after ≥ 3,000 star player-games the star FTA slope's 95% upper bound is below +0.1.

### 6.3 NCAAB
- **Test plan (only if Blaine ever clears NCAAB live and a pregame crew feed exists):** rebuild with the leak-free `ic + tp` model on 2027-28 non-conference games. Require the crew-only coefficient against the DK close at z ≥ 2.5 on ≥ 1,500 games, then a far-tail total NO leg slope at forward t ≥ 3.0.

### 6.4 NHL
- **Status:** retired. Composition is driven by fights and misconducts. The directional "even-up" form is endogenous (§5.1). No plan.

### 6.5 NFL
- **Analog:** drive-extending flag share (DPI, defensive holding, roughing) per crew chief.
- **Data needed:** a multi-season penalty-type play file with `penalty_type` and `first_down_penalty`. The nflverse `play_by_play_*.csv.gz` is gzip, and gzip is unreadable here.
- **Test plan:** 2015–2025 crew-chief split-half of the share (≥ 8 games per chief per season), then as-of index → total − close. Gate: split-half r ≥ 0.25 *and* close slope z ≥ 2.0. Prior: null, since referee identity vs total is r −0.02 over 27 seasons.

### 6.6 NCAAF
- **Status:** no officials on disk. Would need a crew feed. Expected effect is at or below NFL's. No plan until a feed exists.

---

## 7. Specification (shadow-only)

### 7.1 New fields (extend CLA-541 schemas; never read by live code)

| Field | Type | Definition |
|---|---|---|
| `player_bf` | float | Player's mean FTA over strictly earlier games this season (null if < 5) |
| `usage_class` | enum | `STAR` if `player_bf ≥ 6`, `MID` if 3–6, `LOW` if < 3, `NA` if null |
| `exp_fta_shift` | float | `zc × β_class`, with β fixed from §3 point estimates set to 0 (`STAR`, `MID`, `LOW` all 0.0 until a gate passes). Display only |
| `chain_ub_pp` | float | 95% upper-bound leg shift for display: `STAR` 0.7 × max(zc, 0); others 0.1 × max(zc, 0) |
| `dir_idx` | float | Crew home-FTA-edge index (diagnostic, NBA only) |

### 7.2 Shadow-output schema

`cla589.crew_chain.player.v1`: one row per rated player-game, written post-game to `research/shadow/cla589/player_<date>.jsonl`:
```
{schema, sport:"nba", gid, d, athlete_id, team_id, ha, zc, nmin, player_bf, player_bp, n0,
 usage_class, fta, pts, fta_resid, pts_resid, game_c, built_at}
```
`cla589.crew_chain.monthly.v1`: one summary row per class per month:
```
{schema, month, usage_class, n_player_games, n_games, slope_fta, se_fta_game, slope_pts, se_pts_game,
 slope_fta_realised_c, ub95_fta, retire_flag}
```
Leg rows keep `cla541.crew_zone_comp.leg.v1` with `action: "LOG_ONLY"` and add `usage_class` and `chain_ub_pp`.

### 7.3 Pseudocode (monthly monitor)

```
rows = [pg for pg in player_games(month_end) if pg.nmin >= 30 and pg.n0 >= 5]      # as-of fields only
for cls in (STAR, MID, LOW):
    R = rows[cls]
    b, se = ols_game_clustered(x = R.zc, y = R.fta - R.player_bf)
    ub = b + 1.96*se
    retire_flag = (cls == STAR and len(R) >= 3000 and ub < 0.10)
    emit(monthly row)
if any(retire_flag): mark cla541 NBA tag RETIRE_RECOMMENDED (human review; no automatic action)
```

### 7.4 Prototype Python (unexecuted; jq programs in `CLA-589_scripts/README.md` are the reference)

```python
"""cla589_crew_chain.py — shadow-only player-level crew-composition monitor. Never imported by live code."""
from collections import defaultdict
from math import sqrt

STAR, MID = 6.0, 3.0

def usage_class(bf):
    if bf is None:
        return "NA"
    return "STAR" if bf >= STAR else ("MID" if bf >= MID else "LOW")

def asof_player_rows(player_games, game_z):
    """player_games: dicts gid, d, s, a, fta, pts (sorted by d). game_z: gid -> {zc, nmin, c}.
    Emits rows whose baselines use strictly earlier games of the same season."""
    st = defaultdict(lambda: [0, 0.0, 0.0])           # n, sum_fta, sum_pts
    out = []
    for r in sorted(player_games, key=lambda r: r["d"]):
        z = game_z.get(r["gid"])
        if z is None:
            continue
        k = (r["s"], r["a"])
        n, sf, sp = st[k]
        bf = sf / n if n else None
        bp = sp / n if n else None
        out.append({**r, **z, "n0": n, "bf": bf, "bp": bp, "usage_class": usage_class(bf)})
        st[k] = [n + 1, sf + r["fta"], sp + r["pts"]]
    return out

def ols_game_clustered(rows, xk, yfn):
    xs = [r[xk] for r in rows]; ys = [yfn(r) for r in rows]
    n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    meat = defaultdict(float)
    for r, x, y in zip(rows, xs, ys):
        meat[r["gid"]] += (x - mx) * ((y - my) - b * (x - mx))
    se = sqrt(sum(v * v for v in meat.values())) / sxx
    return b, se

def monthly(rows):
    rated = [r for r in rows if r["nmin"] >= 30 and r["n0"] >= 5 and r["bf"] is not None]
    res = {}
    for cls in ("STAR", "MID", "LOW"):
        R = [r for r in rated if r["usage_class"] == cls]
        if len(R) < 50:
            continue
        b, se = ols_game_clustered(R, "zc", lambda r: r["fta"] - r["bf"])
        bp, sep = ols_game_clustered(R, "zc", lambda r: r["pts"] - r["bp"])
        res[cls] = dict(n=len(R), slope_fta=b, se_fta_game=se, slope_pts=bp, se_pts_game=sep,
                        ub95_fta=b + 1.96 * se,
                        retire_flag=(cls == "STAR" and len(R) >= 3000 and b + 1.96 * se < 0.10))
    return res
```
Golden check for any port: on `pgz.jsonl` with the T1 filter, `STAR` gives n 1,591, slope −0.085, SE 0.102.

**Hard rules for implementers:** the tag never changes `p`, rank, eligibility, stake, rung or player choice. Pregame crews come only from `research/context/<date>.json` with `fetched_at` before bet time. Protected Picks stay on every Kalshi parlay, `*PROT` stays on every YES player prop, Dabble slips stay exactly 16 legs, switch player rather than drop to a tighter rung when the safer rung is capped, and NCAAB stays off live tickets.

---

## 8. Impact on each leg family (brief priority list)

| Family | Effect after CLA-589 | Action |
|---|---|---|
| **Protected star floors (`*PROT` YES points)** | Measured at the player level: ≤ +0.7 pp per crew SD (95% bound), point estimate −0.5 pp. The YES-points leg cell drops to z 1.3 | Log only. No veto, no selector. CLA-276/296's `*PROT` < 96c cut stays the floor rule that matters |
| **Right-tail breakouts** | Realised composition lifts star FTA (z 10.7), but it cannot be forecast. A 20–40c ceiling would gain ≤ 0.3 pp per SD by the same density argument | Nothing to wire. Post-mortem only |
| **Independent extreme tail-total/spread boosters** | NBA directional index vs ATS r −0.003. NHL retired. NCAAB crew-only +0.72 pts/SD vs close at z 1.3, off live | No booster veto or branch |
| **Winning-side YES anchors (ML/spread)** | Crew home lean r 0.014. Realised FTA edge vs cover r 0.022 (endogenous) | Closed |
| **Dabble 16-leg accuracy** | ≤ 0.7 pp on star legs, about 0 on others. A 16-leg slip gains < 0.1 pp | No slip rule. Still exactly 16 legs |
| **Combo multiplier efficiency** | No price information beyond the mid | Rank by mid only |
| **Pre-bet audit** | Print `tier`, `usage_class` and `chain_ub_pp` on the audit line; no BLOCK code | Display only |
| **Post-mortem** | Keep CLA-541's `miss_cause = ft_composition_shortfall`. Refine it: fire only when `usage_class ∈ {STAR, MID}`, the game c ≤ −1 SD, and the player's FTA ≤ bf − 2. Realised c correlates r 0.268 with star FTA residuals (R² ≈ 7%) | Descriptive; never feeds selection |

---

## 9. Promotion criteria, retirement and multiple testing

**Promotion (unchanged from CLA-541, plus one gate). All must pass on forward 2027 data, with the Dec 27, 2026+ holdout sealed:**
1. **Chain gate (new, checked first):** the star FTA slope on crew zc is ≥ +0.05 per SD with its 95% CI excluding 0, on ≥ 3,000 forward star player-games.
2. CLA-541's mechanism gate (forward r(IC, c) ≥ 0.10 on ≥ 600 games), price gate (points − close slope z ≥ 2.0 with correct sign), leg gate (ΔBrier < 0 on ≥ 2,000 85c+ points legs with **forward t ≥ 3.0**, top-5% placebo, sign right in ≥ 3 of 4 months) and ticket gate (CLA-449 top-k-by-mid simulator lift).
3. Paper test on single contracts, then Blaine's sign-off.

**Retirement:** on **2027-04-15**, retire the NBA tag if CLA-541's gates 1–2 fail *or* the star chain 95% upper bound is below +0.10 FTA. Retire early when ≥ 3,000 star player-games show the same. NHL is already retired. The directional NBA index is retired now. MLB keeps 2027-11-15.

**Power note:** gate 1 at the mechanism size needs about 33,000 star player-games (≈ 26 seasons). It cannot plausibly pass. It is a retirement instrument, built to give an honest "no" faster than legs can.

**Multiple-testing ledger (this brief)**

| Block | Looks | Best unadjusted | Promotable? |
|---|---|---|---|
| Player chain (3 classes × FTA, points, realised, 2 seasons) | 15 | realised z 17.9 (descriptive, not a forecast); forecast best z 0.96 | No |
| Leg re-clustering (4 classes) + tier cells (6) | 10 | YES points z 1.32 | No |
| Directional index (persistence × 3, margin, ATS, realised ATS) | 6 | margin z 1.16 | No |
| NCAAB confound (4 subsets × 2 targets, home-team, leak-free × 2 targets) | 11 | leak-free crew → c z 3.22 (mechanism only); vs close z 1.33 | No |
| **Total** | **42** | | **0** |

Record these 42 looks under the existing officials/whistle family. The cumulative MLB-06 transfer count is CLA-541 68 + CLA-589 42 = **110**. I did not edit the ledger file.

---

## 10. Maya (red-team audit)

1. **Play-text extraction error (2025-26).** FTA matches box totals in 99.6% of games, so the FTA chain is sound. Points are about 2.2 short per game. That biases `pts − bp` only through within-player noise, because the same rule applies to the baseline. The points chain is a secondary check.
2. **Selection in slim player rows.** A player appears only if he attempted a shot or free throw. That drops a few zero-attempt bench rows from the LOW class only. Stars are always present.
3. **Duplicate opener.** 2026-10-20 appears in both slim and v2. The filter keeps slim for `s = 2025` and v2 for `s = 2026`, so it is not double counted.
4. **Usage class is as-of.** It is set from strictly earlier games, so a hot night cannot move a player into STAR. Using ≥ 5 prior games drops each season's first weeks. The star n of 1,591 reflects that, plus `nmin > 29` (official histories need 30 prior games).
5. **The NCAAB diagnostics use full-sample means.** Conference and home-team demeaning use full-sample means, which absorbs some genuine crew signal. That is why the leak-free `ic + tp` regression is the number to quote (crew effect about 40% smaller, z 3.2), not r 0.043.
6. **Directional rated set is small** (523) because official histories start in 2025-26 in these extracts. This is a power weakness. The realised-edge result (r 0.022 vs cover) does not depend on it and is the decisive one.
7. **NCAAB leak-free SE is homoskedastic, not clustered.** Games sharing an official are correlated, so z 3.22 (crew → c) and z 1.33 (crew → close) are, if anything, overstated. That strengthens the "unproven against the close" reading.
8. **Forking paths.** Usage cut-offs 3 and 6 FTA were set before results, and K = 20 / nmin 30 were copied from CLA-541. Nothing was tuned.

**Maya's verdict:** no defect reverses a conclusion. The follow-through removes the last tempting NBA cell and shrinks NCAAB's apparent official effect to a priced or unproven residual.

---

## 11. Sora (open-exploration note; logged for `EXPLORATION_LOG.md`)

- **"Realised but unforecastable" is the signature of the whole officials family.** Realised game composition is z 10–18 on player FTA, and the as-of crew index is z < 1. The value is post-game: a cleaner loss autopsy (§8 refined `miss_cause`), not a pre-bet edge.
- **Endogeneity kills directional whistle ideas before data is needed.** Free-throw edges come from trailing teams fouling, so they follow the margin rather than drive it (realised edge vs cover r 0.022). Any future "official favours side X" brief in NBA, NCAAB or NHL should start from this.
- **Hypothesis for Maya (parked, NCAAB only):** in non-conference November games, the crew-only composition residual (`ic` net of team priors) may move totals about +0.7 points per SD against the close (z 1.33, one season). Re-test on 2027-28 non-conference games if a pregame NCAAB crew source ever appears. Irrelevant to live tickets while the NCAAB exclusion stands.
- **Dead end:** the "stars absorb a big-zone crew" amplification. Realised composition reaches stars roughly in proportion to usage (0.161 vs 0.037 per unit for 5.5× the baseline), with no amplification.

---

## 12. Limitations

- Two NBA seasons for the player chain (2025-26 and 2026-27 to Dec 25), because the 2023-25 player box is not in a readable extract. Official histories in `nba_g541` do go back to 2023, so the crew z is mature.
- One NBA leg window (Dec 3–25) and one NCAAB season. Forward 2027 data is the only new information that can change §4–§5.
- MLB, NFL and NCAAF were not re-run. They are data-blocked in this runner (zstd and gzip, no NCAAF officials). The test plans are in §6.
- No Python was executed, because `python3` needed approval in this runner. Every number comes from inline jq (README), and §7.4 is an unexecuted port with a golden check.

## 13. Reproduction

Run E1–E3, B1 and T1–T4 from `research/claude_architect/reports/CLA-589_scripts/README.md`. Golden values: star FTA slope −0.085 ± 0.102 (n 1,591); YES-points legs +2.5 ± 1.9 (n 213, game-clustered); directional persistence r 0.014 (n 523); NCAAB leak-free crew coefficient 0.94 (z 3.22) and crew vs close z 1.33.
