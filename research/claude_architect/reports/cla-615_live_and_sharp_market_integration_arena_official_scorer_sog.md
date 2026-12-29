# CLA-615: Live and sharp-market integration of the arena official-scorer SOG bias (NHL-03)

Claude Architect, Worker 8. Written December 28, 2026, 5:14 to about 6:05 AM PT. This is research and spec only. No bets were placed and no RFQs were sent. No production code was edited, no daemon was touched, and no SQLite database was opened. No outcome from December 27, 2026 or later was used: one Dec 27 game found in `data/raw/nhl_box` was filtered out before any statistic was computed. Every pass ran as inline `jq`, because `python3 script.py` is refused in this runner. The Python prototype was written and **never executed**. Scripts and outputs are in `research/claude_architect/reports/CLA-615_scripts/` (the README there lists every file, each pass and the multiple-testing ledger).

Personas: **Devon** built the live gate and the shadow schema. **Maya** ran the positive control and the walk-forward, and wrote the verdicts. **Sora's** cross-domain angle is the shared-recorder test in §3.2.

---

## 0. Verdict (read this first)

| Surface | Decision | Evidence (one season, walk-forward) |
|---|---|---|
| Pregame rink tilt on any SOG leg | **Keep log-only. Weight 0.** | This is the sixth look at NHL-03, after CLA-151/241/336/430: every one is null or wrong-signed. Within-season rink SD on SOG is about 2.3% (an upper bound); it persists at about 1.4% across seasons. |
| Live (intermission) rink tilt | **Log-only** | Brier change −0.000054 ± 0.000044 (game-clustered, z −1.2), 19,530 rung-states over 100 test games |
| Live "scorer is generous tonight" carry-over (P1 → P2+P3) | **Do not use** | Game SOG pace: r 0.04. Pace tilt worsens Brier by +0.00058 ± 0.00033 (z +1.75). On-goal share, cross-team: r 0.094 (about 1.6 SE), worth about 0.02 SOG per skater. |
| Steam × rink | **No interaction. Re-quote on steam; never shift.** | Total move vs rink factor r 0.10 (n 117, SE about 0.09). Rink vs goal residual r −0.007. |
| Injury and goalie news × rink | **No interaction.** News triggers a re-quote or block (CLA-114 rule). | The rink term does not depend on lineups. Nothing new was tested here. |
| Live SOG feed integrity | **Act on it (gate): HOLD when feeds disagree or go stale** | ESPN skater-summed SOG differs from the NHL box in 40 of 314 games (12.7%). The differences are spread across rinks, which points to feed timing or revisions, not a rink pattern. |
| Live SOG NO ceilings (Poisson state model) | **Shadow guard: 2 pp haircut** | Rated Over probability ≤ 0.15: realized 5.8% vs 4.2% rated (n 10,503), so NO legs hit 94.2% vs 95.8% claimed |

**Positive control:** the method does detect real scorer bias. Rink effects on **hits** have a split-half persistence of 0.50 across 32 rinks (true SD about 4.3%). For **blocks** it is 0.30. For **SOG** it is only 0.23 (true SD ≤ 2.3%), and CLA-151 measured SOG at 0.09–0.13 season to season. Scorers do bias the discretionary stats. SOG is the least discretionary of them, and its bias is too small to move any leg we can place.

**Impact on winning legs:** none of our live venues lists an SOG leg. The Dec 28 04:31 PT pool has `KXNHLGAME` (1), `KXNHLSPREAD` (29), `KXNHLTEAMTOTAL` (67) and `KXNHLTOTAL` (8), with no SOG series. SOG exists only on Dabble, which is pregame and placed by Blaine. The practical output is therefore:
1. Keep the rink a zero-weight log column.
2. Use the feed-integrity gates for any future live SOG leg.
3. Do not let anyone add an in-game "generous scorer" boost.

Multiple-testing ledger: 60 looks, 0 promotions.

---

## 1. Question and hypotheses (Prompt Compiler applied)

Catalog row NHL-03 (`research/discovery/niche_micro_stats_catalog.md`, line 73) estimates an arena effect on SOG while controlling for both teams. Official scorers are not identified, so the bias is estimated indirectly. This brief asks how that term should combine with three inputs before placement: sharp-book steam from The Odds API 5-minute feed, injury and goalie news, and live game state.

Falsifiable hypotheses (each passes only at forward t ≥ 3.0 with real fees):

- **H1, pregame tilt:** multiplying a skater's SOG mean by `exp(β·e82_host)` improves Brier and calibration on 85%+ legs. Prior result: null (CLA-151/241/336).
- **H2, live tilt:** the same term improves the intermission state model for remaining SOG.
- **H3, in-game recorder carry-over:** one scorer records the whole game. If scorer discretion is material, P1 SOG volume and P1 on-goal share above expectation should carry into P2+P3. The cross-team carry-over should be at least as strong as the same-team carry-over, because the recorder is shared by both teams and team style is not.
- **H4, steam:** if books price a scorer effect, total moves should correlate with the rink factor, and the rink factor should predict goals.
- **H5, settlement:** official SOG counts revised between the live feed and the final record would make a live leg's state unreliable near its line.

EE² expansion: horizontally, the mechanism exists only in the NHL. NBA and NCAAB stat crews have analogous discretion over assists, rebounds and blocks (see the CLA-527 whistle family). NFL, NCAAF and MLB official scoring of tackles or errors does not reach any leg we place, so the other five core sports are out of scope for the term itself. Vertically, the term touches data, calibration, the pre-bet audit and the post-mortem (§5). Mirror: a "stingy" rink as a NO-ceiling booster. This was tested as the low bucket in §3.3. Second-order: books do not move totals with the rink (§3.5).

---

## 2. Data (all jq-readable, all strictly pre-prediction)

| Extract | Rows | Span | Notes |
|---|---|---|---|
| `bx615.jsonl` (NHL box) | 492 games | Oct 16–Dec 26, 2026 | Skater sums of SOG, hits, blocks, giveaways, takeaways and PIM per team. 487 non-neutral games used. |
| `g615.jsonl` / `g615e.jsonl` (ESPN per period, from CLA-613) | 317 / 315 games | Oct 28–Dec 26 | Per-period SOG, misses, blocked attempts and goals per team. DK close. Wall-clock period ends. As-of expected SOG uses box games strictly earlier (308 with ≥ 5 prior games). |
| `pl615.jsonl` | 4,560 skater-games | same | Skaters with ≥ 10 prior games. Prior SOG rate is strictly prior (CLA-613 `ps/pn`). |
| Rink factor | 32 rinks | CLA-151/241 | `e82`, as-of each game date. Dec 26 games use `state241_20261226` (data through Dec 22). |
| Steam | 117 games | Nov–Dec | CLA-113 `games_nhl.jsonl` effective open and close total (ESPN/DK). |

Not available: in-game SOG prop quotes from any venue, and the Odds API 5-minute archive. The parquet is unreadable here, and per CLA-114 the archive holds featured lines every 30–60 minutes and props only at the close. The NHL play-by-play folder that CLA-124 used (`research/nhl/cos050_cos051_2026-12-22/phys/pbp`) is gone, and `data/raw/nhl_pbp` is archived to Drive.

---

## 3. Results

### 3.1 Positive control: do scorers bias anything? (`p1_rink_control.json`)

For each stat, take the both-team game total. Compare it with the mean of the two teams' road-game totals, using leave-one-out for the visiting team. A rink's effect is the mean log residual over its home games. 487 games, 32 rinks.

| Stat (both teams, per game) | Mean | Rink SD | Noise SD | True SD (√(SD²−noise²)) | Split-half r (SE ≈ 0.19) | Extremes |
|---|---|---|---|---|---|---|
| SOG | 55.1 | 0.042 | 0.035 | **0.023** | **0.23** | VAN −10.8%, OTT −9.6% / BOS +4.9%, COL +5.5% |
| Hits | 43.5 | 0.064 | 0.047 | 0.043 | **0.50** | PIT −13.5%, NJD −10.9% / MTL +11.6%, OTT +13.4% |
| Blocks | 27.0 | 0.072 | 0.053 | 0.049 | 0.30 | CHI −15.6% / LAK +15.5% |
| Takeaways | 7.9 | 0.099 | 0.087 | 0.047 | 0.12 | BUF −26.8% / WSH +12.6% |
| Giveaways | 29.7 | 0.046 | 0.054 | 0 | −0.21 | |
| PIM (referees, not scorers) | 17.8 | 0.197 | 0.161 | 0.114 | 0.24 | |

Maya's reading:
- Hits are the well-known scorer-discretion stat, and they show it: split-half 0.50, Spearman-Brown full-season reliability 0.67.
- SOG has a full-season reliability of 0.37. That is an upper bound, because "home team at home" style (last change, deployment) sits inside the within-season effect. Season to season it falls to 0.09–0.13 (CLA-151), so the persistent part is about 1.4%.
- Translation: a 2.3% shift at λ = 2.5 moves Over 1.5 (2+) by +1.2 pp and a 1+ floor by +0.45 pp. At the persistent 1.4%, those become +0.7 and +0.3 pp. Both are smaller than the calibration noise on any slate.

### 3.2 Live: does tonight's scorer carry over within the game? (`p2_live_game.json`, 308 games)

| Correlation, P1 residual → P2+P3 residual | r | n | Approx. SE |
|---|---|---|---|
| Game total SOG volume | 0.043 | 308 | 0.057 |
| Same-team SOG volume | 0.014 | 616 | 0.057 (game-clustered) |
| Cross-team SOG volume | 0.021 | 616 | 0.057 |
| Slope of P2+P3 game SOG on the P1 residual | 0.060 SOG/SOG | | |
| Game on-goal share S/(S+M) | 0.090 | 308 | 0.057 |
| Same-team on-goal share | −0.012 | 616 | 0.057 |
| **Cross-team on-goal share** | **0.094** | 616 | 0.057 |

Sora's shared-recorder test gives the only structured hint. The on-goal share carries across teams (0.094) but not within a team (−0.01). That is the signature of something shared by both benches: the recorder, ice and boards, or the score state. Even taken at face value it is tiny. A 1-SD P1 share (about 13 pp) predicts about +1.2 pp of the opponent's P2+P3 share, or about +0.3 SOG for a team over two periods. Spread across about 18 skaters, that is about 0.02 SOG each. Volume carry-over is zero: a game 6 SOG above expectation in P1 adds 0.36 SOG over the rest of the game.

The pregame rink factor does not predict total game SOG either. The slope of the game SOG residual on `e82_host` is 4.5 ± 28 SOG per log unit, against 55 if the effect were fully real: a ratio of 0.08 ± 0.52.

### 3.3 Live leg walk-forward: intermission state model (`p3`, `p4`, `p4b`)

Setup:
- States are the end of P1 (2/3 of the game left) and the end of P2 (1/3 left).
- Rungs are k = 1–4 SOG (Dabble 0.5 / 1.5 / 2.5 / 3.5), scored only while unsettled.
- Base model: remaining SOG ~ Poisson(cs · prior rate · fraction left).
- Train is Oct 28–Nov 30 (9,778 rung-states). On train, cs = 0.95 was the best of {0.80 … 1.05}. On the 36-combination train grid, the best combination has β = γ = δ = 0. The rink tilt β = 1 came second, with a Brier 0.0000045 worse, and every pace (γ = 0.5) or own-rink (δ = −1) combination was worse still.
- Test is Dec 1–26: 19,530 rung-states, 100 games.

| Test variant (vs base Brier 0.12952; constant-rate Brier 0.17897) | ΔBrier | Game-clustered SE | z |
|---|---|---|---|
| Host rink tilt β = 1 | −0.000054 | 0.000044 | −1.2 |
| Host rink tilt β = 3 | −0.000080 | 0.000134 | −0.6 |
| In-game pace tilt γ = 0.5 (live "scorer generous tonight") | **+0.000582** | 0.000332 | **+1.75 (worse)** |
| Road skater's own-rink correction δ = −1 (CLA-241 contamination) | +0.000008 | 0.000032 | +0.3 |
| All combined | +0.000547 | | (worse) |

Calibration of the base on test:

| Band | n | Rated | Realized |
|---|---|---|---|
| Live YES Over, p ≥ 0.85 | 140 | 0.879 | 0.843 |
| Live YES Over, p ≥ 0.90 | 29 | 0.916 | 0.897 |
| Live NO Over (p_over ≤ 0.15) | 10,503 | Over 4.2% | **Over 5.8%** (NO hits 94.2%) |
| Live NO Over (p_over ≤ 0.10) | 9,038 | Over 2.9% | Over 4.4% (NO hits 95.6%) |
| By rung after P1: k = 3 / k = 4 | 2,962 / 3,036 | 0.192 / 0.091 | 0.220 / 0.105 |
| By rung after P2: k = 3 / k = 4 | 2,710 / 2,927 | 0.126 / 0.063 | 0.147 / 0.071 |

Rink split inside the confident bands (e82 cut ±0.008):

| Band | High rink | Mid | Low rink |
|---|---|---|---|
| YES ≥ 0.85 hit rate (n) | 77.1% (48) | 92.3% (52) | 82.5% (40) |
| NO-band Over rate (n) | 6.1% (3,435) | 5.2% (4,517) | 6.5% (2,551) |

Neither row is monotone. A generous scorer should help Overs in high rinks, but those YES legs did worst, which matches the dispersion and contamination reading of CLA-241/336/430. **The real live failure is overdispersion.** Poisson under-states the right tail for k ≥ 3 by 1.5–3 pp in every rink bucket. It needs a dispersion fix (negative binomial or player-rate uncertainty), not a scorer term. Until a negative-binomial version is walk-forward tested, use the 2 pp haircut on NO ceilings.

### 3.4 Settlement source, revisions and timing (`p5_settlement_timing.json`)

- **ESPN vs NHL box (final):** team SOG differs in 40 of 314 games (12.7%). The mean absolute difference is 0.16 SOG per game, signed +0.07 (ESPN higher). By host rink the maximum is PIT with 4 of 12 games; the next five rinks have 3 each. Home and away are about equal (26 vs 23 SOG). It is not a rink pattern; it looks like feed timing or late scorer corrections. About 0.4% of skater-games carry a count that differs between sources, enough to flip a leg sitting exactly on its line.
- **NHL box vs goalie game log:** 128 of 315 games differ. My reading is that goalie-charged shots exclude empty-net shots (CLA-073 trap). For any rink or shots-against work, never mix the goalie-log SOG with skater SOG.
- **Decision windows (wall clock, median and q10–q90):** P1 ends 36.6 minutes after `w0` (33.2–40.7). P2 ends 57.1 minutes after P1 ends (53.5–61.5); that span includes the roughly 18-minute intermission. So the 1st-intermission window is about T+37 to T+55 minutes and the 2nd about T+94 to T+112.

### 3.5 Steam and the rink (117 games with an open and close total)

| Correlation | r | Reading |
|---|---|---|
| Effective total move (close − open) vs host rink e82 | 0.10 | Null (SE about 0.09). Books do not shade totals by rink. |
| Total move vs realized game SOG residual | 0.08 | Null |
| Host rink e82 vs goal residual (final − close) | −0.007 | The rink does not predict goals, so it cannot boost tail totals (CLA-336: 10+ goal games occur at 7.9% / 6.4% / 8.3% across rink buckets). |
| Game SOG residual vs goal residual | 0.23 | Expected: more shots produce more goals. This is not scorer bias. |

32 of 117 games had an effective total move of at least 0.15 goals; the mean absolute move was 0.13. NHL prop steam stays untestable: no props in the readable archive.

### 3.6 Injury and goalie news

Nothing new was measured. The rink term is a fixed property of the building, and lineup news cannot change it. Existing rules apply unchanged:
- CLA-114: Kalshi reprices 10–20 minutes after the ESPN stamp. Re-quote; never shift the probability.
- NHL goalie confirmations land around 2:30 PM PT (standing Dabble rule).
- Own-player scratch: BLOCK.
- Teammate or goalie flip: REQUOTE from the refreshed production pmf.

---

## 4. Rules (what the gate does before placement)

1. **Rink term: weight 0 everywhere.** It never boosts, never vetoes and never moves a probability. Log `rink_e82`, `rink_bucket`, `own_rink_e82` and `rink_cutoff` for the post-mortem only.
2. **No in-game pace or "generous scorer" adjustment.** Remaining SOG uses the pregame rate times the fraction of the game left.
3. **Live SOG decisions only at intermissions,** in the T+37–55 and T+94–112 minute windows. During play, HOLD.
4. **Feed integrity before any live SOG leg:**
   - Tape `last_play_age_s` ≤ 120 s.
   - The player SOG count was fetched ≤ 90 s ago.
   - `score_mismatch_sb_vs_pbp` is false.
   - Two sources (ESPN and the NHL API) agree on the player's SOG.

   If any check fails, HOLD. Also check the tape against the previous poll (CLA-124 stale-score trap).
5. **Live NO-Over ceiling:** require `p_over + 0.02 ≤ 0.10` (a NO probability of at least 0.90 after the haircut). If the count already meets the rung, BLOCK. **Live YES Over:** Poisson p ≥ 0.90. The 0.85–0.90 band hit 84% against 88% rated.
6. **Steam:** an effective-total move of at least 0.25 goals, or a no-vig moneyline move of at least 2 pp since the pool was built, means REQUOTE. A book's `book_last_update` older than 10 minutes counts as stale and also means HOLD.
7. **News:** own-player scratch means BLOCK. A goalie flip or teammate scratch since the build means REQUOTE.
8. **Standing rules are unchanged:**
   - Every Kalshi parlay uses Protected Picks, with `*PROT` on every YES player prop.
   - No NCAAB legs on live tickets.
   - Dabble slips are exactly 16 legs, finalized after the NHL goalie and injury reports.
   - SOG caps from CLA-334/336 (2–3 per game, 4–6 per slip) await Blaine's choice.
   - If a safer rung is at its exposure cap, switch player rather than drop to a tighter rung.
   - Stakes in dollars.

Pipeline impact:

| Pipeline | Effect of CLA-615 |
|---|---|
| Protected star floors (Kalshi `*PROT` YES) | None: there is no SOG series, and the rink does not predict points or goals (CLA-151/430). |
| Right-tail breakouts | None: the rink sorts the high tail the wrong way. Poisson under-states the tail (dispersion). |
| Independent extreme tail-total and spread boosters (`KXNHLTOTAL` / `TEAMTOTAL`) | None: rink vs goal residual r −0.007. Keep CLA-110/298 filters (goalies, xG, referees). |
| Dabble 16-leg accuracy | Pregame SOG legs keep the production pmf. Dabble SOG legs hit 60% (CLA-336), so use them only when the engine has a calibrated edge. The rink adds nothing. |
| Combo multiplier efficiency | None: no legs added or removed |
| Pre-bet audit | Add the shadow row (§5), with `p_shift_from_rink = 0` asserted |
| Post-mortem | Log `rink_share_of_miss` (CLA-430), `sog_source_disagree` and the live dispersion residual |

---

## 5. Implementation spec

### 5.1 Features (exact)

- `rink_e82` = CLA-241 `state241_<cutoff>.jsonl` rink row `e82` for the host team. Cutoff = last completed date before the slate. Neutral sites (schedule `neutralSite` or CLA-241 `neutral_sites.json`) give null.
- `rink_bucket` = high if e82 ≥ 0.008, low if ≤ −0.008, else mid.
- `own_rink_e82` = the e82 of the player's own team's rink (CLA-241 contamination diagnostic).
- `p_live` (Poisson) = `1 − Σ_{i<need} Pois(i; λ)`, where `λ = 0.95 · rate_prior · f_left`, `f_left` is 0.6667 after P1 and 0.3333 after P2, and `need = floor(line) + 1 − sog_now`. For NO, report `1 − min(1, p_over + 0.02)`.
- `sog_source_disagree` = ESPN skater SOG ≠ NHL API skater SOG at the same poll.
- `total_move_eff` = effective total now − effective total at pool build, from the Odds API 5-minute feed. Convert prices to an effective line first (CLA-113 trap: NHL totals move in price more than in number).

### 5.2 Pseudocode

```
for leg in candidate_sog_legs:                      # Dabble only; Kalshi has no SOG series
    row = log_rink_terms(leg)                       # weight 0
    if own_scratch(leg): BLOCK
    elif news_since_build(leg) or steam(leg): REQUOTE
    if live(leg.game):
        if not intermission or stale(tape, 120s) or stale(sog, 90s)
           or score_mismatch or sources_disagree: HOLD
        p = poisson_remaining(leg)                  # no pace, no rink
        if leg.side == NO and (count_met or p_over + 0.02 > 0.10): BELOW_BAR / BLOCK
        if leg.side == YES and p < 0.90: BELOW_BAR
    write_shadow(row)                               # schema cla615.nhl03.live.v1
```

The prototype is `CLA-615_scripts/cla615_scorer_live_gate.py`. It includes `--selftest`, with seven cases covering no rink shift, a NO-ceiling pass, a stale feed, source disagreement, steam re-quote, own scratch and not-intermission. It has **never been executed.**

### 5.3 Shadow-output schema `cla615.nhl03.live.v1` (one JSON row per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla615.nhl03.live.v1` |
| `leg_id`, `venue`, `game_id`, `game_date` | str | identity (`venue` = `dabble`) |
| `host_rink`, `player`, `is_home`, `side`, `line` | | leg description |
| `p_pregame` | float | production or market probability of the stated side |
| `p_live` | float/null | intermission Poisson probability of the stated side (NO includes the haircut) |
| `rink_e82`, `rink_bucket`, `rink_cutoff`, `own_rink_e82` | | log-only rink terms |
| `rink_weight_applied` | float | must be 0.0 |
| `p_shift_from_rink` | float | must be 0.0 (the audit asserts this) |
| `period`, `sog_now` | int | live state at evaluation |
| `flags` | list | `RINK_MISSING`, `OWN_SCRATCH`, `NEWS_SINCE_BUILD`, `TOTAL_STEAM`, `ML_STEAM`, `SCORE_MISMATCH`, `TAPE_STALE`, `SOG_FEED_STALE`, `SOG_SOURCE_DISAGREE`, `NOT_INTERMISSION`, `SETTLED_OVER` |
| `action` | str | `PASS` / `BELOW_BAR` / `REQUOTE` / `HOLD` / `BLOCK` |
| `evaluated_utc` | str | timestamp |

The post-mortem adds `result`, `final_sog_official`, `sog_revised` (final ≠ last live poll) and `rink_share_of_miss`. The last is CLA-430's: the rink term's share of the miss margin.

### 5.4 Promotion criteria (all required; Blaine signs off)

**Any non-zero rink weight** needs all of:
- (a) A prior-season-only rink factor with season-to-season persistence ≥ 0.4 across 32 rinks.
- (b) Forward walk-forward Brier improvement on SOG legs with t ≥ 3.0, game-clustered, on ≥ 30 games and ≥ 150 first-observation legs.
- (c) The 90%+ leg band, split by rink bucket, moving monotonically in the hypothesized direction on both floors and ceilings.
- (d) A real venue offering the leg.

None holds today.

**Live SOG legs** need all of:
- (a) A venue with in-game SOG quotes.
- (b) The state model beating the venue's in-game ask on Brier out of sample (`LIVE_LEG_STATUS.md`).
- (c) The NO-band realized Over rate within 0.5 pp of the rated rate after the dispersion fix.

**The 2 pp NO haircut** is shadow only until a negative-binomial version is walk-forward tested. Count it in the ledger.

---

## 6. Limits and red-team notes (Maya)

- One season. The live tests use the 315 games CLA-613 extracted from ESPN, not every game. Test window: 100 games.
- The base is a prior-rate Poisson model, not the production v3 SOG pmf. No production live SOG model exists, and the production pregame pmf was already tested against the rink in CLA-151/241/336.
- `w0` is the first recorded wall time in the CLA-613 extract, not necessarily the scheduled puck drop.
- The cross-team share signal (0.094) could be score-state or ice, not the scorer. It was not decomposed, because its size makes it irrelevant to legs.
- No in-game SOG quotes exist anywhere readable, so every live result is model-relative, not price-relative.
- Sixth look at NHL-03. The family should be marked **closed** in `hypothesis_families.jsonl` for leg selection. Keep only the log columns and the feed-integrity gates.

Exploration note (Sora, for `EXPLORATION_LOG.md`): the positive control suggests a hits and blocks scorer index (split-half 0.50 and 0.30). It has no leg today, because no core venue lists hits or blocks props. If one ever does, that is the first place a recorder bias would pay.
