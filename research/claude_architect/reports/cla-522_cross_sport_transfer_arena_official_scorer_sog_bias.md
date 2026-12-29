# CLA-522 — Cross-sport transfer: arena official-scorer bias (catalog NHL-03)

Claude Architect, worker 3. Written 2026-12-28, 00:32–01:25 PT. Research only: no bets, no RFQs, no production edits, no SQLite, and no data dated 2026-12-27 or later.

Personas: **Devon** builds the transfer tests. **Maya** red-teams them (placebos, confounders, multiple testing). **Sora** lists the remaining angle worth one more look (section 9).

---

## 0. Verdict (read this first)

**KILL on every live-leg surface in all six sports. Keep a log-only audit column.**

The NHL version has had five looks: CLA-068, CLA-151, CLA-241, CLA-336 and CLA-430. All were null. This brief tests the idea behind it, that the home stat crew records discretionary stats differently, in the other five sports. Where we have data, it fails in the same way:

| Sport | Scorer-discretion stat tested | Cross-season persistence of the arena effect | Effect on a real leg | Verdict |
|---|---|---|---|---|
| NHL | SOG, misses, blocks, secondary assists (prior five looks) | r 0.09–0.13 across 32 rinks | Brier +0.000093 on 90%+ floors (worse); rescues 1 of 118 lost tickets | KILL (already) |
| NBA | Assisted share of FGM, blocks, steals, rebounds | Assists r **0.08**. Home component −0.16, visitor component +0.17. Blocks −0.14, steals −0.14, rebounds −0.24 (n = 30 arenas, 2025-26 → 2026-27) | 2,088 Kalshi assist legs: slope −0.46 ± 0.51 (z −0.9, wrong sign). Walk-forward Brier +0.00007 ± 0.00011 (worse). The points placebo moves more (z −2.1). | KILL |
| NCAAB | Assisted share, blocks, steals | Within-season split-half reliability for assisted share is 0.56, but the FG% placebo shows 0.51 | Home-vs-neutral assist tilt +2.7 pp (z 2.4), but the rebound placebo shows z 5.3. That is a schedule confound, not scorer bias. NCAAB is excluded from live tickets anyway. | KILL (not identified) |
| NFL | Tackles per play, assisted-tackle share | Mean r 0.27 (rate) and 0.32 (assisted share) over six season pairs, decaying to −0.03 and 0.09 for 2025→26 | Walk-forward slope 0.44 ± 0.14 (z 3.2) on visiting assisted share. That is under 0.1 tackle per linebacker, and **no Kalshi or Dabble tackle markets** exist. | Real but unbettable. Log only. |
| NCAAF | Tackles, assisted share | Not estimable: at most 4 home games per venue | Within-game correlation of the two teams' assisted shares is 0.55, the strongest sign that a crew sets the convention. There are no tackle legs. | Log only |
| MLB | Hit vs error calls (visiting-fielder errors, error share) | Visiting-fielder errors r −0.16 and −0.20. Home tilt r 0.13 and −0.04. | Walk-forward slope on hits per game 0.27 ± 0.28, R² 0.001. Hits are park-driven (r 0.62–0.71), not scorer-driven. No MLB prop markets on disk; off-season. | KILL |

**No research change is proposed for live parlays, Dabble slips or model code.** Promotion would require a forward t of at least 3.0 on single contracts and Blaine's sign-off (section 8). Nothing here comes close: the best leg-level z is −0.9, and on the wrong side.

What this means for each leg surface:
- **Protected star floors (`*PROT` YES, 96c+ rule unchanged):** arena factors do not sort 90%+ assist floors. High-factor arenas hit 90.2% against a 91.3% mid on 357 legs; low-factor arenas hit 90.3% against 91.3% on 349. No veto, no boost.
- **Right-tail breakouts:** no arena lifts the over-tail. The NHL high-rink ceiling cell was traced to a deflated road-team baseline (CLA-241). The NBA cells are null.
- **Extreme tail-total and spread boosters:** recorded stats do not change scores. A scorer can move assists, blocks, tackles or hit/error calls, not points, goals or runs. Host rink does not move NHL 10+ goal games (7.9% / 6.4% / 8.3%, CLA-336). No booster filter.
- **Dabble 16-leg accuracy:** do not use arena tilts to pick Dabble SOG, assist or rebound legs. CLA-151 found 142 Dabble SOG legs wrong-signed, and the NBA assist cells here are null.
- **Combo multiplier efficiency:** no change. Same-game dependence of scorer stats (NHL SOG ρ 0.02 on floors, CLA-336) is already near zero.
- **Pre-bet and post-mortem auditing:** keep `arena_term_share_of_miss` as a log-only column in post-mortems so a future crew change can be noticed. It explained at most 4.3% of any NHL miss margin (CLA-430).

---

## 1. Mechanism and why the transfer was worth testing

Each league's home club or host supplies the official statisticians. Some stats are judgement calls:

| Sport | Discretionary stats (scorer-sensitive) | Objective stats (placebos) |
|---|---|---|
| NHL | SOG vs miss, blocks, hits, giveaways/takeaways, secondary assists | goals, penalties, TOI |
| NBA | assists (the "pass led directly to a score" judgement), blocks, steals, rebound credit | FGM, FTM, points |
| NCAAB | same as NBA. Crews are less audited, so the bias should be larger here if it exists anywhere. | FG%, points |
| NFL | solo vs assisted tackles, QB hits, passes defensed | rushing and receiving yards, receptions, TDs |
| NCAAF | same as NFL | same as NFL |
| MLB | hit vs error (official scorer), earned vs unearned runs, wild pitch vs passed ball | strikeouts, walks, home runs |

**Expected effect on leg hit probability.** Suppose an arena inflates a stat by fraction *f*. A player with mean μ then has mean μ(1+f) there. For a Poisson-like stat, a rung at k moves by about μ·f·P(X = k−1).
- NBA assists: μ = 6, f = 1.6% (one SD of the shrunk as-of factor) gives +0.1 assist and about 1 pp on a mid rung, less on a 90% floor.
- NFL tackles: under 0.1 tackle per linebacker, with no market.
- MLB: about 0.03 errors per game of real venue spread, so a batter's hit probability moves by well under 1 pp.

The ceiling on usable edge is therefore about 1 pp *even if* the effect were stable. The question that decides it is persistence: whether last season's or earlier this season's factor predicts tonight's. That is what every test below measures.

---

## 2. Data used (all read-only, jq only)

| Sport | Source | Rows |
|---|---|---|
| NBA 2025-26 | `data/nba_factors/summary_slim/*.json` play text (assists from "(X assists)", blocks, steals, player rebounds) | 1,233 games (1,225 regular season, not neutral) |
| NBA 2026-27 | `data/raw/nba_v2/summary/*.json` play text. Box check: play-parsed assists, steals and blocks equal the box on the games inspected. | 344 games (342 used) |
| NBA legs | `reports/CLA-053_scripts/nba_panel_box.jsonl` (Kalshi legs Dec 3–25 with production `cp`, bid, ask, result) | 2,088 assists, 2,798 points, 3,019 rebounds and 2,780 threes legs joined, over 88 games |
| NCAAB | `data/cbb/summaries/*.json` team box | 2,754 games (2,389 home sites, 365 neutral) |
| NFL | `reports/CLA-509_scripts/nfl_def.jsonl` plus `data/raw/nfl_games.csv` and the weekly CSVs (solo, with-assist and assist columns) | 1,843 regular-season games 2020–26 (38 neutral excluded) |
| NCAAF | `data/raw/cfb/summary/*.json` defensive group | 313 games (26 neutral) |
| MLB | `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` line scores (hits and errors per side) | 7,289 regular-season games |
| NHL | prior extracts from CLA-151, CLA-241, CLA-336 and CLA-430 (not re-run) | 3,224 games; 12,861 skater-games |

Not available on disk: NBA or NCAAB player-tracking "potential assists" (which would separate a real pass from a scorer credit), NHL Edge shot locations, MLB play-level scoring decisions (the Statcast sample is one day), and any per-game scorer identity in any sport. The catalog row itself notes that the API does not identify scorers. Every estimate here is therefore indirect: an arena or venue effect after team controls.

---

## 3. NBA (Devon builds, Maya audits)

### 3.1 Feature definitions

For each game *g* at venue *v* with home team *H* and visitor *A*:
- `share_H = assisted FGM_H / FGM_H` (play text; same for A).
- `road_H` = mean of `share_H` over H's road games in the same season; `road_A` likewise for A.
- Home component `ch = share_H(g) − road_H`. This is the home team at home relative to itself on the road.
- Visitor component `cv = share_A(g) − road_A`. This is the visitor here relative to itself elsewhere. Visitors rotate, so this is the cleanest arena measure.
- Both-teams component `cb = (ch + cv)/2`.
- Arena factor `F_v` = mean of the chosen component over v's home games. As-of version: only games with date before the leg date, shrunk as `sum/(n + 10)`.
- Generic both-team residuals for blocks (per 100 FGA), steals per game and player rebounds per 100 missed FG: game value minus the mean of the two teams' road-game values.

### 3.2 Persistence (`res_nba_arena.json`, `res_nba_tilt.json`)

| Metric | Across-arena SD of F (2025-26) | Split-half within 2025-26 (odd/even games) | Split-half 2026-27 (about 11 games per arena) | Cross-season r (n = 30) |
|---|---|---|---|---|
| Assisted share, both teams | 1.8 pp | 0.54 | 0.31 | **0.08** |
| Home component `ch` | 2.0 pp | 0.49 | — | −0.16 (slope −0.37) |
| Visitor component `cv` | 2.3 pp | 0.50 | — | +0.17 (slope +0.19) |
| Blocks per 100 FGA | 0.47 | 0.46 | 0.23 | −0.14 |
| Steals per game | 1.08 | 0.50 | −0.23 | −0.14 |
| Player rebounds per 100 misses | 1.20 | 0.31 | −0.03 | −0.24 |

League home-minus-road assisted share is +0.6 pp (`mean_h` 0.0063). There is effectively no league-wide home assist inflation in the NBA.

**Maya's reading.** Within a season the factor is about half reliable, which is what a stable crew *or* a stable roster and style would produce. Across seasons it is zero, although most arena crews carry over. A scorer convention would persist; a roster-dependent home/road style would not. The data therefore favour style and noise over scorer bias.

**Correction disclosed.** My first tilt pass reported a cross-season tilt correlation of 0.51. That pass had a control bug: it subtracted the shares of teams *hosting* H instead of H's own road share. The corrected components above replace it. `res_nba_arena.json` still contains the buggy `r_tilt` field; ignore it.

### 3.3 Leg test, walk-forward (`nba_legs522.jsonl`, `res_nba_legs.json`, `res_nba_wf_brier.json`)

Setup:
- For each Kalshi leg, the feature `fs` is the as-of 2026-27 component for the player's side: `ch` if his team is home, `cv` if away. It uses games strictly before the leg date, shrunk with K = 10.
- `p_over` is the mid of the over side, and `y_over` is whether the over hit.
- Standard errors are clustered by game.

| Market | Legs (games) | Slope of (y − mid) on fs | Slope vs production cp | Low tercile resid | High tercile resid | Walk-forward ΔBrier (adj − mid) |
|---|---|---|---|---|---|---|
| **Assists** (target) | 2,088 (88) | −0.46 ± 0.51 (z −0.9) | −0.54 ± 0.50 | +0.8 ± 1.4 pp | −0.2 ± 1.6 pp | +0.00007 ± 0.00011 (worse) |
| Points (placebo) | 2,798 (88) | −1.07 ± 0.50 (z −2.1) | −1.15 ± 0.50 | +1.6 ± 1.4 | −2.4 ± 1.3 | −0.00021 ± 0.00030 |
| Rebounds | 3,019 (88) | −0.21 ± 0.41 | −0.23 ± 0.41 | −0.4 ± 1.3 | −0.3 ± 1.6 | +0.00028 ± 0.00018 (worse) |
| Threes (placebo) | 2,780 (88) | −0.41 ± 0.58 | −0.42 ± 0.58 | −0.2 ± 1.6 | −1.0 ± 1.6 | +0.00020 ± 0.00015 (worse) |

How the walk-forward works: the slope is refit on all legs before each date and applied to that date (first date with 300 or more training legs onward). Overall calibration is fine. On the side taken, assist legs hit 83.3% against an 83.2% mid; rebound legs hit 83.0% against 82.0%.

**90%+ legs (`pside` ≥ 0.85):**
- Assists: high-factor tercile 90.2% hit vs 91.3% mid (n 357); low tercile 90.3% vs 91.3% (n 349). The difference is zero.
- Points: 89.9% vs 90.1% (n 405) and 90.2% vs 90.1% (n 368).

**Maya's audit:**
1. Sign. A scorer inflating assists should make overs hit *more* in high-`fs` arenas. The slope is negative.
2. Placebo. Points are not scorer-discretionary, yet they show the largest slope (z −2.1). Whatever `fs` picks up, it is not assist crediting, and after 8 slope tests the points cell is not significant either.
3. Scale. Even the point estimate is −0.5 pp per 1 pp of factor, and the factor SD is 1.6 pp, so the result is of order 1 pp either way.
4. Sample. 88 games over 23 slates with 30 arenas is thin for venue terms. The cross-season null, though, uses 1,225 + 342 games and does not depend on the leg sample.

---

## 4. NCAAB

### 4.1 Venue split-half (`res_ncaab_venue.json`)

There are 41 venues with at least 3 home games both before and after Dec 1, using the same `ch`/`cv` construction.

| Metric | split_h | split_w | split (h + w) |
|---|---|---|---|
| Assisted share | 0.54 | 0.61 | 0.56 |
| Steals per 100 opponent TO | 0.52 | −0.07 | 0.30 |
| Blocks per 100 opponent FGA | 0.34 | 0.22 | 0.23 |
| **FG% (placebo)** | 0.54 | 0.39 | **0.51** |
| Turnovers (placebo) | 0.40 | 0.26 | 0.25 |

Assisted-share reliability is no higher than the FG% placebo's, so venue reliability reflects who plays there, not who scores the game. (The SE fields in that file are wrong because of a jq precedence error. Only the split-half correlations are used.)

### 4.2 Home vs neutral tilt at fixed shooting (`res_ncaab_tilt.json`)

Regression: home-minus-visitor stat on home-minus-visitor FG%, at true home sites against neutral sites, with SEs clustered by home team. The tilt is the difference in intercepts.

| Stat | Home-site intercept | Neutral intercept | Difference (z) |
|---|---|---|---|
| Assisted share | +3.9 ± 0.5 pp | +1.3 ± 1.0 pp | **+2.7 pp (z 2.4)** |
| Blocks per 100 opponent FGA | +0.82 ± 0.13 | +0.17 ± 0.28 | +0.65 (z 2.1) |
| Steals per 100 opponent TO | −0.16 | −0.16 | 0.0 (z 0.0) |
| **Rebounds (placebo)** | +2.94 ± 0.23 | −0.04 ± 0.52 | **+2.98 (z 5.3)** |

**Maya:** NCAAB home games are often buy games against much weaker visitors, while neutral sites host evenly matched tournament games. FG% does not absorb that strength gap. Rebounds, an objective stat, show the biggest "home tilt" of all. The assist tilt (z 2.4) is therefore not identified as scorer bias. It is consistent with the published finding that NCAAB home crews over-credit assists, but this data cannot separate the two. A clean test needs team-strength control (KenPom-style as-of ratings, available in `reports/CLA-061_scripts/feat.jsonl`) and is queued as the single Sora follow-up (section 9).

NCAAB is excluded from live Kalshi tickets by standing order, so the live consequence is nil either way.

---

## 5. NFL and NCAAF (fork; `README_fork.md`, `nfl_res_*.json`, `cfb_res_tilt.json`)

- **NFL tackles.** The stat crew is hired by the home club, so factors are keyed on home team. Year-to-year correlation across 32 stadiums, averaged over six season pairs: total tackles per play 0.27, visiting-defence tackles 0.22, assisted share 0.32, visiting assisted share 0.28, home tilt 0.11.
  - Persistence decays after 2023: for 2025→26, total −0.03 and assisted share 0.09.
  - Walk-forward with a prior-season factor (K = 8): visiting assisted share slope 0.44 ± 0.14 (z 3.2, R² 0.017; 0.38 ± 0.14 on 2024–26). Total rate 0.60 ± 0.28 (z 2.1); 0.31 ± 0.32 on 2024–26.
  - This is the only real, persistent scorer convention found in the six sports, and it is a crew convention on **assisted** tackles. Size: about 1.3 combined tackles per game spread over about 22 defenders, so under 0.1 tackle per linebacker.
  - Maya: the pooled within-game correlation of the two assisted shares (0.23) is inflated by a league-wide drift from 0.34 to 0.46. Within a season it is 0.03–0.18.
- **NCAAF.** 136 venues with at most 4 home games each, so no venue factor is estimable. Home minus away tackles per play −0.003 ± 0.028; assisted share +0.009 ± 0.007. The within-game correlation of the two teams' assisted shares is 0.55 (tackle rate 0.05). That points to a crew-set convention, but it is untestable for legs.
- **Leg relevance.** No Kalshi tackle series in `latest_pool.json` or `real_kalshi_combos.jsonl` (19 NFL series seen), and no tackle market in the Dabble board files. NFL Kalshi player legs are yards, receptions and TDs, which are not scorer-discretionary. Verdict: log only.

## 6. MLB (fork; `mlb_res_persistence.json`, `mlb_res_walkforward.json`)

- Convention assumed: `linescore.teams.home.errors` counts errors made by home fielders. That is the standard Stats API line-score meaning. The fork could not check it play by play.
- **Visiting-fielder errors per game**, charged by the home scorer to rotating visitors (the cleanest measure): cross-season r −0.16 (2023→24, n 30) and −0.20 (2024→25, n 28). Venue-season SD is 0.084 on a mean of 0.49, against about 0.078 expected from Poisson noise alone, so the real venue spread is at most about 0.03 errors per game.
- Home tilt (home-fielder minus visiting-fielder errors): r 0.13 and −0.04.
- Home-fielder errors do persist (0.64 and 0.36), but so does the team's own road error rate (0.33 and 0.53). That is fielding quality and surface, not the scorer.
- Walk-forward with the prior-season factor (K = 81): visiting errors slope −0.36 ± 0.19 (R² 0.0004, n 4,685). Hits per game after both teams' prior hit rates: 0.27 ± 0.28 (R² 0.001). Venue hits persist at r 0.62–0.71, which is a park factor already in any park-adjusted model.
- Leg relevance: no `KXMLB` prop series in the pools; only `KXMLBGAME` appears, 9 times in the combo log. MLB is in the off-season, and `dabble_hedge_legs.csv` is gone. Verdict: KILL. Batter hits props and pitcher hits or earned-runs props would get under 1 pp even if the effect were real.

## 7. NHL (recap; no re-run)

Five prior looks, all null:
- Arena SOG effects persist at r about 0.1. Carolina (−6.5%, steady) is the lone stable rink.
- There is no on-goal vs miss discretion (prior SOG effect predicts this season's on-goal share at −0.01).
- The 90–95% NO-ceiling cell is baseline contamination from a deflated road-team rate.
- There is no Kalshi SOG series (only `KXNHLPTS` player props).
- Rink vetoes rescue at most 1 of 118 lost tickets.

The one cross-sport echo: the NHL secondary-assist analogue ("assists per goal by rink", CLA-151) is null, matching the NBA assist null here.

---

## 8. Implementable output (log-only), shadow schema and promotion gates

### 8.1 Features (exact)

```
F_nba_ast_side(v, side, D) = sum_{g at v, date<D, season=S} c_side(g) / (n + 10)
   c_home(g) = ast_H/fgm_H - mean_{H road games, date<D} ast_H/fgm_H
   c_vis(g)  = ast_A/fgm_A - mean_{A road games, date<D} ast_A/fgm_A
F_nhl_sog(v, D)      = CLA-241 stage-2 own-form K=82 log factor (unchanged)
F_nfl_asst_tkl(H, S) = prior-season visiting assisted-tackle share residual at H's stadium, shrunk K=8 games
F_mlb_vis_err(v, S)  = prior-season visiting-fielder errors per game at v minus league, shrunk K=81
```

Thresholds: **none active**. Every factor is written to the shadow log; no factor gates, boosts or vetoes a leg.

### 8.2 Prototype (Python, NOT executed: `python3` is refused in this runner; jq programs in `README_main.md` are the reference)

```python
def asof_component(games, venue, side, before_date, k=10):
    """games: dicts with d, v, h, a, hast, hfgm, aast, afgm (non-neutral, same season)."""
    prior = [g for g in games if g["d"] < before_date]
    road = {}
    for g in prior:
        road.setdefault(g["a"], []).append(g["aast"] / g["afgm"])
    total, n = 0.0, 0
    for g in prior:
        if g["v"] != venue:
            continue
        rh, ra = road.get(g["h"], []), road.get(g["a"], [])
        if len(rh) < 3 or len(ra) < 3:
            continue
        if side == "home":
            total += g["hast"] / g["hfgm"] - sum(rh) / len(rh)
        else:
            total += g["aast"] / g["afgm"] - sum(ra) / len(ra)
        n += 1
    return total / (n + k), n

def shadow_row(leg, comp, n):
    return {
        "schema": "cla522.scorer_bias.v1", "sport": leg["sport"], "ticker": leg["ticker"],
        "event_id": leg["event_id"], "venue_id": leg["venue_id"], "player_side": leg["home_away"],
        "stat": leg["stat"], "factor": round(comp, 5), "factor_n": n,
        "mid": leg["mid"], "p_model": leg["cp"], "action": "LOG_ONLY",
    }
```

### 8.3 Shadow-output schema `cla522.scorer_bias.v1` (one row per candidate leg)

| Field | Type | Notes |
|---|---|---|
| schema | str | `cla522.scorer_bias.v1` |
| asof_utc | str | build time; must be before the event start |
| sport | str | NBA / NHL / NFL / MLB (NCAAB and NCAAF logged only, never live) |
| ticker, event_id, venue_id | str | |
| player_side | str | home / away |
| stat | str | assists / sog / tackles_ast / hits |
| factor, factor_n, factor_season_prior | float, int, float | as-of in-season and prior-season factors |
| mid, p_model | float | over-side mid and production probability |
| action | str | always `LOG_ONLY` |
| post: y, miss_margin, arena_term_share_of_miss | int, float, float | filled by the post-mortem grader |

### 8.4 Promotion criteria (all required; none met)

1. Cross-season persistence r ≥ 0.4 across arenas, with the same-direction placebo (an objective stat) below 0.15.
2. On single-contract paper legs, a walk-forward ΔBrier below 0 with |t| ≥ 3.0 on at least 1,000 forward legs from at least 40 games, using SEs clustered by game.
3. On 90%+ legs, the hit-minus-mid gap between high and low tercile at least 2 pp in the hypothesised direction, and the gap larger than the placebo market's.
4. Logged in the multiple-testing ledger (section 10) with an untouched holdout (the Dec 27+ results stay sealed).
5. Blaine sees it and says yes. Even then it could only act as a tiebreaker between two otherwise equal legs. It would never override `*PROT` (mandatory on every YES player prop), the 96c+ rule for `*PROT` YES, the 16-leg Dabble count, or the switch-player-not-tighter-rung rule.

**Current status:** NBA fails 1, 2 and 3. NHL fails 1, 2 and 3 (CLA-151/241). MLB fails 1 and 2. NFL passes a weak form of 1 (assisted share, z 3.2) but has no market. NCAAB fails 1 on the placebo.

---

## 9. Sora — what is left, and dead ends

Logged for `research/alpha_scanner/EXPLORATION_LOG.md` (not written there by this brief, which writes only its own report):
- **One follow-up worth a slot:** the NCAAB assist tilt with as-of team-strength control. Rerun the section 4.2 regression with the KenPom-style as-of efficiency gap from `CLA-061_scripts/feat.jsonl` as a covariate, using rebounds as the placebo. Kill it if the assist tilt minus the rebound tilt is under 2 SE. There is no live use (NCAAB is excluded), but it would settle whether ESPN NCAAB assist counts are contaminated as *features* for other models. CLA-069 saw ESPN shot-type words depend on the home scorer.
- **Dead end:** NBA arena assist crediting. It is half-reliable within a season and zero across seasons, and wrong-signed on Kalshi legs.
- **Dead end:** MLB hit/error scoring. Venue spread sits at the Poisson noise floor.
- **Real but unbettable:** NFL assisted-tackle conventions (z 3.2). Keep the factor if a tackle market ever appears on Kalshi or Dabble.
- **Mirror/inverse check (EE²):** a scorer *suppressing* a stat would help NO ceilings. The NHL ceiling cell was the only candidate and it is baseline contamination, and the NBA low-factor tercile is null. So both sides are dead.

## 10. Multiple-testing ledger entries (this brief)

| # | Test | Result |
|---|---|---|
| 1–4 | NBA cross-season r for assists, blocks, steals, rebounds | 0.08, −0.14, −0.14, −0.24 |
| 5–6 | NBA home and visitor assist component cross-season r | −0.16, +0.17 |
| 7 | NBA buggy tilt pass (superseded) | 0.51 — invalid, counted anyway |
| 8–15 | NBA leg slopes (4 markets × mid and cp) | best |z| 2.3, on the points placebo |
| 16–19 | NBA walk-forward ΔBrier (4 markets) | all within 2 SE; 3 of 4 worse |
| 20–24 | NCAAB venue split-half (5 metrics) | assists equal to the placebo |
| 25–28 | NCAAB home-vs-neutral tilt (4 stats) | rebound placebo largest (z 5.3) |
| 29–40 | NFL persistence and walk-forward (fork) | assisted share z 3.2, no market |
| 41–43 | NCAAF tilt and within-game correlation (fork) | null tilt |
| 44–50 | MLB persistence and walk-forward (fork) | null |

With about 50 tests run, the single z 3.2 (NFL assisted share) is borderline under a Bonferroni-style bar (about 3.3 for 50 tests at 5%), and it has no leg to act on.

## 11. Reproducibility

Folder `research/claude_architect/reports/CLA-522_scripts/`:
- **Main-thread extracts:** `nba_g2026.jsonl`, `nba_g2027.jsonl`, `nba_asof_venue.jsonl`, `nba_legs522.jsonl`, `ncaab_g.jsonl`.
- **Main-thread results:** `res_nba_arena.json`, `res_nba_tilt.json`, `res_nba_legs.json`, `res_nba_wf_brier.json`, `res_ncaab_venue.json`, `res_ncaab_tilt.json`.
- **Programs:** `README_main.md`.
- **Fork files:** `mlb_*`, `nfl_*`, `cfb_*`, with programs in `README_fork.md`.

Caveats:
- NBA play-text counts were checked against the box on sample games only, not all 344.
- 2025-26 venue ids are keyed on ESPN venue id. Arena moves between seasons would drop out of the cross-season join.
- The MLB error convention is assumed, not verified play by play.
- The NBA leg panel covers Dec 3–25 only (88 games joined).
