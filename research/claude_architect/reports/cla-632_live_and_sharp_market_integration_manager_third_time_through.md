# CLA-632 — Live and sharp-market integration: manager third-time-through quick-hook index (MLB-04)

**Worker:** Claude Architect, worker 3. **Written:** 2026-12-28, 05:47–06:10 PT. **Scope:** MLB only (MLB is one of the six core sports; the brief is about MLB starters). Research and shadow only. No bets, RFQs, production edits, daemon actions or commits. No SQLite database was opened.
**Personas:** Devon builds §4–§9, Maya red-teams in §13, and Sora's open question is in §12.

---

## 0. Bottom line

1. **Kalshi strikeout-ladder steam passes through one for one, with or without a hook label.** On the rung level, the slope of (outcome − T−6h mid) on (final mid − T−6h mid) is β = 1.15 (date-clustered SE 0.18; 18,399 legs whose price moved). For the long-leash team cell, β = 1.00 (SE 0.35). Steam does not need a hook-specific multiplier. The final pre-game mid is the leg probability.
2. **The one striking cell does not hold up walk-forward.** Long-leash team × steam down, on NO strikeout ceilings, hit 97.0% against a 92.2% NO mid (202 legs, 99 starts, z 3.39). It was positive in both season halves (+6.7 and +3.5 points). But a walk-forward haircut keyed on cell × steam loses Brier against the plain mid (z −0.50 over 4,735 Jun–Sep legs). The z of 3.39 is also below the Bonferroni bar for this brief's 121 comparisons (3.53). It is also a NO player ceiling, which live tickets ban. **Shadow tag only.**
3. **Injury and pitch-limit news is priced.** Starters returning after 20+ days off face 19.6 batters against 22.5 for normal rest, and 29.9% of them face 18 or fewer (normal rest: 11.5%). Their Kalshi legs still sit at the mid: YES floors at 85c+ +0.7 points (n 42), NO ceilings +0.4 (n 123), mid ladder +2.0 (n 296, z 0.5). There is no gate to add. The only news class with a real deficit is already known from CLA-496: season-opening first starts bust NO ceilings (−6.5 points, n 187, z −2.0).
4. **The live in-game question has a clean answer, and it is about the pitcher, not the manager.** Once a starter has faced 18 batters, 70.9% go on to face 22+. Over Jun–Sep, a walk-forward survival model using the pitcher's own as-of leash cuts Brier from 0.2096 to 0.2002 (z 5.73). Adding the team quick-hook cell on top changes nothing (0.2003, z −0.18). For 21 → 25 batters the result is the same: z 4.96 for leash, −0.23 for adding the team cell. **The "manager third-time-through" effect is the pitcher's leash under another name, even live.** It cannot be validated against the market, because no live Kalshi or sportsbook pitcher-prop quotes exist on disk.
5. **There is no ticket pathway today.** `prewarm_pool.py` maps no MLB pitcher prop series (its `PROP_STAT` table has no strikeout or outs key). No MLB `*PROT` pitcher market is verified. NO player ceilings are banned. The MLB season ends in October and opens in late March 2027. **MLB-04 stays retired as a selection rule.** This brief adds a 2027 shadow spec (§9) and promotion gates (§10). The only 2027 live component worth building is a pitcher-leash survival model for in-game strikeout and outs legs, and it needs live quote capture first.

**Promotions: 0. Kalshi or Dabble rule changes: none.**

---

## 1. Data, constraints and holdout

| Source | Rows | Window | Use |
|---|---:|---|---|
| `CLA-629_scripts/k_path_2026.jsonl` (sibling run, decoded from the CLA-166 parquet) | 28,034 Kalshi strikeout ladder legs | 2026-03-25 … 2026-09-27 | final pre-game bid/ask, ask at T−60m, bid/ask at T−6h, candle count, quote and first-pitch timestamps |
| `CLA-496_scripts/f496_wf.jsonl` | 3,556 starts | May–Sep 2026 | as-of team cell (labels rebuilt monthly from earlier starts), team index `tq`, pitcher leash `ppa`, batters faced |
| `CLA-447_scripts/f447.jsonl` | 4,423 starts | Mar–Sep 2026 | batters faced, pitches, strikeouts |
| `CLA-255_scripts/pg_2026.jsonl` | 20,800 pitcher-games | 2026 | days since previous appearance |

- **Joined panel `j632s.jsonl`:** 23,898 legs across 3,556 starts. The 6 h path covers 23,170 legs and the 60 min path 23,859. Cells by leg: L (long-leash team) 5,609, M 6,053, H (quick-hook team) 5,263, NA (fewer than 10 prior team starts) 6,973.
- **Rest-gap panel `all632.jsonl`:** all 28,034 legs and 4,423 starts.
- **As-of discipline:** team labels and `tq` are monthly as-of (CLA-496). The pitcher leash `ppa` is as-of before each slate (CLA-447 program 3). Leash thirds in the walk-forward passes are cut from training months only. Rest gaps use only earlier appearances. Steam uses quotes stamped before first pitch (`quote_ts ≤ tip_ts − 60 s`).
- **Holdout:** every row is from the 2026 MLB regular season, which ended before Dec 27. No result dated Dec 27, 2026 or later was opened.
- **Tooling:** `python3` is refused in this runner, so every number comes from inline `jq`. The Python file beside the report is an unrun port (§9.5).
- **What is missing:** live in-game Kalshi or sportsbook pitcher-prop quotes, plate-appearance-level pitch counts for more than one day (`samples/sc.csv`), Odds API MLB pitcher-prop history (the SBR cache has game lines only, through Aug 2025), and real manager or team ids (labels are bullpen co-appearance clusters, CLA-447).

## 2. What MLB-04 had already established (not re-derived)

- **CLA-168:** the team hook bundle in the specialist model barely moves 90%+ outs rungs. Against 2026 Kalshi outs markets it scores Brier 0.2488, against 0.2406 for the mid.
- **CLA-447:** the team index fails the stability gate (split-half r 0.26). The pitcher's own leash separates short-start rates (18% vs 5%) but is priced.
- **CLA-496:** full-season labels were look-ahead. With as-of labels the long-leash NO-ceiling cell is −2.0 points (z −2.0), and its haircut loses Brier. A ticket-level veto broke 11 tickets and rescued 2, because the deficit sits in slate ranks 5–8. The rule is retired. Season-opening first starts bust NO ceilings.
- **Brief-local count before this run:** about 175 comparisons across five briefs.

This brief adds the three things the brief asks for: sharp/steam timing, injury and lineup news, and live in-game state.

## 3. Feature definitions (exact)

| Feature | Definition | Known at |
|---|---|---|
| `m` | (yes_bid_pre + yes_ask_pre)/2 from the last hourly candle closing at least 60 s before first pitch | T−1 min |
| `m6` | (yes_bid_6h + yes_ask_6h)/2, the last candle closing at least 6 h before first pitch | T−6 h |
| `s6` (steam, strikeouts) | Σ over the start's quoted rungs of (m − m6). The ladder sum approximates E[K] over the quoted range, so `s6` is the market's change in expected strikeouts | T−1 min |
| `s60` | Σ over rungs of (ask_pre − ask_60m) | T−1 min |
| steam bucket | D if s6 ≤ −0.10 K (about the 10th percentile), U if s6 ≥ +0.15 K (about the 90th), F otherwise, na if there is no 6 h quote | T−1 min |
| team cell | L/M/H thirds of as-of `tq` (observed minus expected quick hooks, shrunk), cut on prior-month starts; NA if the team has fewer than 10 prior starts | slate morning |
| pitcher leash `ppa` | pitcher's as-of mean batters faced minus league, shrunk; thirds Ps/Pm/Pl cut on training rows; P0 if fewer than 5 prior starts | slate morning |
| rest gap | days since the pitcher's previous MLB appearance: G0 first appearance of the season, G1 ≤ 3, G2 4–7, G3 8–19, G4 ≥ 20 (IL-return proxy) | days before |
| leg fold | F85: YES leg with m ≥ 0.85 (strikeout floor). C85: m ≤ 0.15, held as NO (strikeout ceiling, NO side p = 1 − m) | — |
| live state S18 / S21 | starter has completed 18 or 21 batters faced (end of the second time through the order, or three batters into the third) | in game |

Per-start steam distribution (3,426 starts with a 6 h quote): the median s6 is +0.005 K, the 5th–95th percentile range is −0.165 to +0.215 K, and the mean is +0.013. The 60 min move is smaller (5th–95th percentile −0.05 to +0.06). The mean absolute rung move from 6 h is 1.9c.

## 4. Sharp steam × quick-hook cell

### 4.1 Leg residuals by steam bucket (`r1_steam_cell.json`)

| Class × steam | Legs | Starts | Hit % | Mid % | Excess (pts) | z (date) |
|---|---:|---:|---:|---:|---:|---:|
| F85 YES floors, D | 295 | 281 | 88.5 | 89.2 | −0.73 | −0.40 |
| F85, F | 2,168 | 1,955 | 90.0 | 89.8 | +0.14 | +0.20 |
| F85, U | 343 | 269 | 89.5 | 90.5 | −0.99 | −0.51 |
| C85 NO ceilings, D | 745 | 386 | 94.5 | 92.1 | +2.37 | +2.39 |
| C85, F | 4,581 | 2,612 | 90.2 | 91.6 | −1.44 | −2.76 |
| C85, U | 540 | 326 | 90.6 | 91.2 | −0.66 | −0.41 |
| Mid ladder, D | 1,735 | 402 | 45.4 | 48.3 | −2.98 | −1.68 |
| Mid ladder, U | 1,507 | 333 | 51.0 | 48.7 | +2.27 | +1.05 |

YES floors at 85c+ are calibrated in every steam bucket. The middle of the ladder shows mild continuation (down steam keeps falling, up steam keeps rising), but the rung-level slope in 4.3 says it is within noise of full pass-through. NO ceilings run below the mid overall (the known CLA-447/496 deficit), and the deficit sits in flat-steam starts.

### 4.2 The cell interaction (`r1`, `r2_c85_halves.json`)

NO ceilings (C85) by team cell × steam:

| Cell | Steam D | Steam F | Steam U |
|---|---|---|---|
| L (long leash) | **97.0 vs 92.2, +4.86, z 3.39** (202 legs / 99 starts) | 88.3 vs 91.5, −3.14, z −2.55 (1,020) | 85.8 vs 91.3, −5.46, z −1.46 (141) |
| M | 92.2 vs 92.1, +0.09 (204) | 90.2 vs 91.7, −1.44 (1,166) | 92.8 vs 91.1, +1.64 (138) |
| H (quick hook) | 91.8 vs 92.2, −0.37 (171) | 90.7 vs 91.6, −0.96 (1,028) | 95.3 vs 91.0, +4.29, z 1.47 (106) |

Split halves (H1 before 2026-07-16):

| L cell | H1 | H2 |
|---|---|---|
| D | +6.68 (87 legs, z 3.80; clustered by start, z 4.19) | +3.48 (115, z 1.63) |
| F | −2.81 (489, z −1.59) | −3.45 (531, z −2.01) |
| U | +0.70 (76) | −12.67 (65, z −1.88) |

Read as a story: the long-leash NO-ceiling deficit appears only when the market has *not* marked the pitcher's strikeouts down in the last six hours. When it has, the ceilings over-hit. YES floors show no interaction: L-cell floors run +1.8 to +3.1 points in every steam bucket, and all |z| are 1.33 or less.

### 4.3 Why it is not a rule

- **Pass-through slope** (`r8_passthrough.json`). β is 1.147 (SE 0.178) on all moved legs. By cell, β is 1.003 (0.350) for L, 1.206 (0.332) for M, 0.778 (0.374) for H and 1.477 (0.317) for NA. On tail rungs (m ≥ 0.85 or ≤ 0.15), β is 0.748 (0.218); on mid rungs it is 1.277 (0.202). No cell differs from 1 by two SEs. The L × D bucket is a level effect on 99 starts, not a steeper reaction to steam.
- **Walk-forward haircut** (`r6_c85_steam_wf.json`; Jun–Sep tests, haircut = Σ(hit − mid)/(n + 200) from earlier months, by cell × steam). Over 4,735 NO-ceiling legs, Brier gain against the mid has z −0.50. Steam-only is z −0.01, leash × steam z −0.45, and cell × steam against steam-only z −0.84. By month the z values are −0.22, −0.46, −1.24 and +1.79. The haircut has the right sign in September only.
- **Raw persistence in the test months.** L × D legs hit 97.4% against a 92.2% mid (n 193). Long-leash *pitcher* × D legs hit 93.9% against 92.0% (n 245). L × not-D legs hit 88.5% against 91.4% (n 1,054). The direction persists, but shrunk haircuts learned from earlier months are too small and too noisy to gain Brier.
- **Multiplicity.** The cell is one of 36 class × cell × steam cells and 121 comparisons in this brief. A Bonferroni bar of z 3.53 rejects 3.39.
- **Usability.** It concerns NO player ceilings, which live Kalshi tickets ban. On Dabble the equivalent is a strikeout "under" pick. CLA-496 showed that a leg-level veto on this cell backfires at the ticket level.

**Verdict:** shadow tag `LONG_LEASH_NO_DOWN_STEAM_SHADOW`, 2027 forward test only (§10).

## 5. Injury, IL-return and lineup news (`r3_gap_news.json`)

Starts by rest-gap class (Mar–Sep 2026, 4,423 starts):

| Class | Starts | Mean BF | Mean pitches | ≤ 18 BF % | ≤ 15 BF % |
|---|---:|---:|---:|---:|---:|
| G0 first appearance (139 of 197 in March) | 197 | 20.6 | 80.7 | 15.2 | 5.1 |
| G1 ≤ 3 days (opener or bullpen game) | 11 | 13.9 | 50.9 | 81.8 | 72.7 |
| G2 4–7 days (normal) | 3,901 | 22.5 | 87.4 | 11.5 | 4.6 |
| G3 8–19 days (127 of 237 in July: All-Star break) | 237 | 21.7 | 84.6 | 18.6 | 5.1 |
| G4 20+ days (IL-return proxy) | 77 | 19.6 | 75.6 | 29.9 | 7.8 |

Kalshi legs by class (hit vs mid, excess, date-clustered z):

| Class | F85 YES floors | C85 NO ceilings | Mid ladder |
|---|---|---|---|
| G0 | 93.8 vs 90.4, +3.39 (32) | **85.6 vs 92.0, −6.45, z −2.02 (187)** | +2.60 (496) |
| G1 | 75.0 vs 88.9 (8) | 90.5 vs 92.5 (21) | −5.54 (35) |
| G2 | 90.0 vs 89.8, +0.17 (2,888) | 90.8 vs 91.8, −0.99, z −2.17 (6,423) | −0.17 (15,866) |
| G3 | 91.1 vs 90.0, +1.11 (202) | 94.4 vs 91.5, +2.89, z 1.99 (410) | +1.43 (1,005) |
| G4 IL-return | 90.5 vs 89.7, +0.73 (42) | 91.9 vs 91.5, +0.39 (123) | +2.03, z 0.51 (296) |

- **IL returns are priced.** The market already shortens the ladder for a pitcher coming back on a pitch limit, and every leg class sits at the mid. A pool-time "IL return" haircut would double-count, the same trap as CLA-089's haircut double count.
- **Season-opening first starts** repeat CLA-496 (−9.5 points there on the safest ceiling rung; −6.5 here on all 85c+ NO rungs). They are a NO-ceiling problem only, and NO ceilings are already banned.
- **Openers and bullpen games (G1)** are rare (11 starts) and appear on Kalshi at 81.8% short-start rates. They are small enough that the starter-confirmation gate (§9.2) is the right control, not a model term.
- **Lineup news.** MLB lineups post about 3–4 h before first pitch, inside the 6 h → T−1 min window. Section 4 shows the ladder's reaction to everything in that window (lineups, weather, umpire, late scratches) passes through one for one. There is no separate lineup lever to add.
- **Starter scratches** void or reprice every rung for that pitcher at once. The panel holds no scratched starts (the legs are settled), so the gate is procedural (§9.2).

## 6. Live in-game state: third pass through the order

### 6.1 Conditional survival (`r4_live_survival.json`, May–Sep, 3,556 starts)

| Group | Reached 18 BF | P(19+ \| 18) | P(22+ \| 18) | Reached 21 | P(25+ \| 21) | ≤ 18 BF % of all starts |
|---|---:|---:|---:|---:|---:|---:|
| All | 3,254 | 94.8 | 70.9 | 2,636 | 39.4 | 13.2 |
| Team cell L | 737 | 97.4 | 79.8 | 644 | 46.6 | 9.2 |
| Team cell M | 815 | 95.5 | 74.4 | 679 | 38.4 | 13.0 |
| Team cell H | 705 | 93.2 | 68.7 | 567 | 39.5 | 14.8 |
| Team cell NA | 997 | 93.6 | 63.1 | 746 | 33.9 | 15.2 |
| Pitcher leash long | 991 | 98.5 | 82.8 | 879 | 52.1 | 5.9 |
| Pitcher leash mid | 950 | 95.5 | 74.0 | 790 | 39.0 | 11.0 |
| Pitcher leash short | 930 | 91.7 | 62.4 | 702 | 30.3 | 18.5 |
| September | 545 | 93.2 | 67.3 | 416 | 38.0 | 21.4 |

(Leash thirds in this table use the CLA-447 in-sample cuts; the walk-forward below re-cuts them each month.)

### 6.2 Walk-forward survival Brier (`r5_live_survival_wf.json`; Jun–Sep tests; rates shrunk with 50 pseudo-starts)

| State → event | n | Base % | League | + team cell | Pitcher leash | Leash + cell |
|---|---:|---:|---:|---:|---:|---:|
| 18 → 22+ BF | 2,534 | 70.2 | 0.2096 | 0.2069 (z 2.30 vs league) | **0.2002 (z 5.73 vs league)** | 0.2003 (z −0.18 vs leash) |
| 21 → 25+ BF | 2,036 | 39.6 | 0.2394 | 0.2380 (z 1.34) | **0.2292 (z 4.96)** | 0.2294 (z −0.23) |

The team cell's monthly Brier change once the leash is in (×10⁻⁴): 18 → 22 is +1, −6, +3 and −2 for Jun–Sep; 21 → 25 is +27, −9, −35 and +14. There is no consistent sign.

**Reading.** At the exact decision point a "third time through the order quick hook" index is meant to capture, the team or manager label holds no information beyond the pitcher's own leash. The leash itself is a strong live survival input: 20 points of P(22+ | 18) between thirds. Whether Kalshi's or sportsbooks' *live* strikeout and outs prices already use it cannot be tested. No live quotes exist on disk, and the specialist's pull has one outs market per pitcher-game (CLA-168). Pre-game, CLA-447 showed the leash is priced.

### 6.3 What a live strikeout-ceiling or outs leg needs

For a live NO "K ≥ r" leg at state (BF b, strikeouts k, pitches n, inning, score margin), the bust probability is P(k + K_rem ≥ r). Here K_rem = Σ over remaining batters of Bernoulli(k_rate × TTO decay), and the remaining-batter count comes from the survival model. Inputs and status:

| Input | Live source | Status |
|---|---|---|
| batters faced, K, pitches, inning, margin | MLB Stats API live feed (`/api/v1.1/game/{pk}/feed/live`) or the ESPN summary | live source available; history on disk only per game (pg_2026 totals), not per plate appearance |
| pitcher leash | `ppa` as-of (this panel) | validated (§6.2) |
| team or manager hook | as-of cell | adds nothing (§6.2) |
| in-game pitch count at state | live feed | **not testable**: pg_2026 has only end-of-game totals, and using them would be look-ahead |
| bullpen availability (prior-day reliever pitches) | pg_2026 by team cluster | spec only |
| live Kalshi or book quote | Kalshi candles / Odds API live events | **not captured**: no calibration test against the market is possible |

## 7. Quote staleness and hygiene (`r7_staleness.json`)

| Check | F85 YES floors | C85 NO ceilings |
|---|---|---|
| Candle count < 6 (thin market) | 87.9 vs 89.5 (66) | 93.5 vs 91.8 (168) |
| Candle count 6–11 | 90.0 vs 90.2 (481) | 92.1 vs 92.4 (881) |
| Candle count 12+ | 89.8 vs 89.8 (2,333) | 90.5 vs 91.5, z −2.09 (5,001) |
| Last quote > 60 min before first pitch | 93.1 vs 90.7, z 0.99 (145) | 90.9 vs 93.7, z −1.09 (164) |
| Last quote ≤ 60 min | 89.6 vs 89.8 (2,735) | 90.8 vs 91.6 (5,886) |
| Width > 5c | none in panel | none in panel |

Staleness does not predict misses on YES floors. The old-quote bucket for NO ceilings is −2.8 points on 164 legs, the same direction as the CLA-607 NBA re-quote gate. It is kept as a hygiene re-quote rule, not a model term. The CLA-166/629 panel holds no quote wider than 5c, so the CLA-125 quote-width filter cannot be re-tested here. It stays in force.

## 8. Impact on each leg type the brief prioritises

| Leg type | Effect of MLB-04 + steam + news + live | Action |
|---|---|---|
| Protected star floors (Kalshi `*PROT` YES) | MLB strikeout or outs floors: no cell, steam or news term beats the mid (§4.1, §5). There is no verified MLB `*PROT` pitcher market, and the pool has no MLB pitcher series | None. If MLB `*PROT` appears in 2027: use the final mid, require 96c+ (CLA-276/296 standing rule), switch pitchers rather than tighten a rung |
| Right-tail breakouts (YES high strikeout rungs) | Long-leash and steam-up mid-ladder legs run +2.3 (z 1.05); not significant | None |
| Independent extreme tail-total boosters (game NO Over) | Quick-hook moves runs from starter to bullpen; CLA-121 showed starter and bullpen features add nothing beyond the close. A bullpen-game (G1) slate flag is a booster veto candidate only | Spec: veto a game-total NO Over booster when either starter is unconfirmed or a G1 opener (procedural, no data claim) |
| Dabble 16-leg accuracy | Strikeout unders on long-leash teams with no down-steam run −3 points (shadow). Season-opening first-start unders −6.5 | Shadow only: in Mar–Apr 2027, prefer not to use first-start strikeout unders among Dabble's 16. Blaine places Dabble himself; no rule change without his yes |
| Combo multiplier efficiency | Nothing to add. MLB legs are 85c+ supply of about one 96c+ floor per slate (CLA-351) | None |
| Pre-bet audit | Starter confirmation, re-quote after ≥ 3c moves, quote-age check | Spec §9.2 (procedural, mirrors existing gates) |
| Post-mortem | Tag every MLB pitcher-leg miss with exit class (BF ≤ 18), rest class, steam bucket, team cell, leash third | Spec §9.4 |

## 9. Implementable spec (2027 shadow)

### 9.1 Timing

| Time (PT, relative to first pitch T) | Step |
|---|---|
| Morning of slate | Freeze as-of team cells (monthly) and leash thirds (training-only cuts); compute rest gaps from appearance history |
| T−6 h | Snapshot Kalshi strikeout and outs ladders (bid/ask per rung), store `m6` |
| T−4 h to T−3 h | Probable starters and lineups confirmed. Odds API `baseball_mlb` event odds pull for pitcher props (market keys such as `pitcher_strikeouts` / `pitcher_outs`; **key names not verified this run, since web access is withheld**), 5M plan at markets × regions credits per call (`research/FREE_ODDS_SOURCES.md:225-243`) |
| T−90 to T−5 min | Final Kalshi re-quote; compute `s6`, `s60`; run gates §9.2 |
| In game, at S18 / S21 | Live shadow only: survival estimate (§6.3) logged against any live quote captured |

### 9.2 Gates (pseudocode)

```
for leg in mlb_pitcher_legs(slate):
    st = start_state(leg)                      # as-of cell, leash, rest gap, steam
    if not st.starter_confirmed or st.starter != leg.pool_starter:
        HOLD(leg, "STARTER_UNCONFIRMED_OR_CHANGED")      # all rungs of that pitcher
    if leg.side == "no" and leg.is_player_ceiling:
        VETO(leg, "NO_CEILING_BANNED")                   # standing order
    if leg.kalshi_quote_age_min > 60 or abs(leg.mid - leg.pool_mid) >= 0.03:
        REQUOTE(leg)                                      # hygiene (§7), use fresh mid
    if leg.odds_snapshot_age_min > 10:
        FLAG(leg, "STALE_ODDS_SNAPSHOT")                  # book used only as a cross-check
    p_used = leg.mid                                      # steam passes through; no MLB-04 term
    if leg.series_is_yes_prop and not leg.is_prot:
        VETO(leg, "PROT_REQUIRED")                        # *PROT mandatory on YES player props
    if leg.is_prot and leg.ask < 0.96:
        VETO(leg, "PROT_UNDER_96C")                       # CLA-276/296
    tags = shadow_tags(st)    # SEASON_FIRST_START, IL_RETURN_PRICED, LONG_LEASH_NO_DOWN_STEAM_SHADOW
    write_shadow(leg, st, p_used, tags)                   # §9.3; never alters p_used
```

Exposure rule: if a pitcher's safer floor rung is at its exposure cap, move to a different pitcher's safer rung. Never step that pitcher down to a tighter rung (CLA-306).

### 9.3 Shadow-output schema (`cla632_shadow_v1`, JSONL, one row per candidate MLB pitcher leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla632_shadow_v1` |
| `ts_eval` | ISO-8601 PT | evaluation time |
| `date`, `game_pk`, `pitcher`, `ticker`, `rung`, `side` | — | identity; `side` yes/no |
| `leg_class` | str | F85 / C85 / mid |
| `mid`, `bid`, `ask`, `mid_6h`, `ask_60m`, `pool_mid` | float | price path |
| `kalshi_quote_age_min`, `n_candles`, `odds_snapshot_age_min` | int | staleness |
| `steam_s6_k`, `steam_s60`, `steam_bucket` | float, float, str | §3 |
| `team_cell`, `team_tq`, `team_n` | str, float, int | as-of hook index |
| `leash_ppa`, `leash_third`, `leash_n` | float, str, int | as-of pitcher leash |
| `rest_gap_days`, `gap_class`, `prev_pitches` | int, str, int | news proxy |
| `starter_confirmed`, `lineup_confirmed` | bool | procedural |
| `live` | object or null | `{bf, k, pitches, inning, margin, p_surv_22_given_18, p_surv_25_given_21, p_bust_model, live_mid, live_quote_age_s}` |
| `p_used` | float | always equals `mid` until promotion |
| `flags`, `action` | list, str | gate outcomes: pass / hold / requote / veto |
| `y`, `bf_final`, `k_final`, `exit_class` | settled later | post-mortem join |

### 9.4 Post-mortem tags

`exit_class` is one of: `early` (BF ≤ 15), `tto3_hook` (16–19 BF), `normal` (20–24), `deep` (25+). Also log the steam bucket, rest class, team cell and leash third. Report every miss table at the **ticket level inside the top-4 mid pool** (CLA-496 lesson), with replacements logged.

### 9.5 Prototype

`CLA-632_scripts/cla632_hook_live_sharp_shadow.py` (standard library only, **unrun**):
- `--check` recomputes the r1, r5 and r6 headline numbers from the extracts.
- `--shadow OUT` writes 2026 replay rows in the §9.3 schema with `p_used = mid`.

Constants at the top of the file match the thresholds above.

## 10. Promotion criteria (2027 season; nothing is promotable now)

Each gate must pass in order. Gates are graded on 2027 data only, with walk-forward splits, and every version tried is counted in the multiple-testing ledger.

1. **Market pathway exists.** A verified Kalshi MLB pitcher `*PROT` YES series quoted at 96c+ on at least 20 slates, and the series mapped in `prewarm_pool.py` (production change, Blaine's sign-off).
2. **Live capture.** At least 300 live quotes on strikeout or outs rungs at states S18 / S21, stored with timestamps under 60 s old, before any live claim is graded.
3. **Live survival vs live market.** The leash survival model's implied bust probability beats the live mid on Brier with date-clustered **t ≥ 3.0** over at least 30 slates. Report the hit rate, a 10-bin calibration table and sample sizes.
4. **Steam × long-leash shadow cell (NO side → Dabble unders only).** Walk-forward Brier gain over the final mid with t ≥ 3.0, plus a Dabble-slip replay showing 16-leg all-hit does not fall, with replacements logged. Kalshi NO player ceilings stay banned regardless.
5. **Season-first-start tag.** Applies to Dabble strikeout unders in Mar–Apr 2027 only if the 2027 first-week cell repeats at z ≤ −2 on new data. This is the third season-opening sample after CLA-256 and CLA-496.
6. **Holdout.** One untouched 2027 month (proposal: August) is graded once after gates 3–5 pass.
7. **Blaine's explicit yes** before any change to live parlays, Dabble slips or model code.

Kill rules: a gate failing on its first full pass is retired for 2027. The team or manager cell is not re-tested live unless it adds Brier over the pitcher leash at t ≥ 3.0 in 2027 rows.

## 11. Multiple-testing ledger (this brief)

| Pass | Comparisons |
|---|---:|
| r1 class × steam (12) and class × cell × steam (36) | 48 |
| r2 half × cell × steam (18) and L vs not-L (2) | 20 |
| r3 rest-gap leg cells | 15 |
| r5 survival contrasts (2 states × 3) | 6 |
| r6 walk-forward haircut contrasts and test cells | 7 |
| r7 staleness and width cells | 18 |
| r8 pass-through slopes | 7 |
| **Total** | **121** |

The Bonferroni two-sided 5% bar is z 3.53. Survivors: the pitcher-leash survival gains over the league rate (z 5.73, 4.96). These are descriptive of baseball, not an edge over any price. The MLB-04 family's running total is about 296 comparisons with zero promotions.

## 12. Limitations and Sora's open question

- One season (2026); team labels are inferred clusters, not manager ids. The September short-start spike (21.4% ≤ 18 BF) makes month folds heterogeneous.
- Steam is measured on Kalshi's own ladder, not on a sharp book. No Odds API or Pinnacle MLB pitcher-prop history exists on disk, so "sharp steam" here means Kalshi's final 6 h repricing. The SBR cache (CLA-046) holds game lines only.
- In-game pitch counts at S18 are not on disk. The live survival model is validated without them, so real live use would only get sharper. That cuts both ways, because the market sees the pitch count too.
- `s6` sums only the quoted rungs, so its scale varies with ladder width (median about 6.7 rungs per start).
- **Sora:** the L × D over-hit (97% on 202 legs) may be the market fading lineup or weather news less for long-leash pitchers, whose depth makes strikeout totals more sensitive to per-batter rate. CLA-496 found two thirds of long-leash extra strikeouts come from K per batter. A 2027 test: regress the residual on (s6 × expected BF) rather than s6. One pre-registered comparison, logged for Maya.

## 13. Maya red-team

- **Fee or price trap:** all comparisons use the mid. At the ask, YES floors would read 0.5–1c worse. Nothing was promoted, so no fee claim is made.
- **Leakage:** steam uses the last candle closing at least 60 s before first pitch. The 6 h and 60 m snapshots are earlier. Cells and leash thirds are as-of. One leak remains in `r4` (leash thirds cut on the full sample, CLA-447 cuts); `r5` re-cuts on training months, and the conclusions come from `r5`.
- **Sample-size illusion:** the headline L × D cell is 99 starts on about 60 slates. Same-start rungs are perfectly correlated, so the start-clustered z (3.36) is the honest one, and it is under the Bonferroni bar.
- **Proxy-price trap:** `m6` uses the 6 h bid/ask, but `s60` uses asks only (no 60 m bid stored). `s60` is reported but not used for any decision.
- **Selection:** the panel covers starters with quoted ladders and tight quotes only (CLA-166 filter). Scratched starts are absent, so the scratch gate rests on procedure, not data.
- **Multiple testing:** counted (§11). The pass-through slope, rather than the bucket table, is the primary steam test because it was named before the cells were inspected.

---

## Appendix A — jq bodies for r5 and r6 (as run)

r5, run as `jq -s -c '<body>' R/CLA-496_scripts/f496_wf.jsonl > R/CLA-632_scripts/r5_live_survival_wf.json`:
```
def pt($lo; $hi): if .pn < 5 then "P0" elif .ppa <= $lo then "Ps" elif .ppa >= $hi then "Pl" else "Pm" end; def rate($k; $base; $sh): (map(select(.yy == 1))|length) as $x | (($x + $sh * $base) / (length + $sh)); . as $A | [ ["06","07","08","09"][] as $M | [$A[] | select(.date < ("2026-"+$M+"-01"))] as $T | ([$T[] | select(.pn >= 5) | .ppa] | sort) as $Q | ($Q[($Q|length*0.333|floor)]) as $lo | ($Q[($Q|length*0.667|floor)]) as $hi | [ [18,22],[21,25] ][] as $c | [$T[] | select(.pa >= $c[0]) | . + {yy: (if .pa >= $c[1] then 1 else 0 end), pt: pt($lo; $hi)}] as $TT | ($TT | rate(0; 0; 0)) as $b0 | ($TT | group_by(.pt) | map({key: .[0].pt, value: rate(0; $b0; 50)}) | from_entries) as $B1 | ($TT | group_by(.pt + .cell) | map({key: (.[0].pt + .[0].cell), value: rate(0; $B1[.[0].pt]; 50)}) | from_entries) as $B2 | ($TT | group_by(.cell) | map({key: .[0].cell, value: rate(0; $b0; 50)}) | from_entries) as $BC | $A[] | select(.date[5:7] == $M and .pa >= $c[0]) | pt($lo; $hi) as $p | {date, mo: $M, cond: ($c|tostring), y: (if .pa >= $c[1] then 1 else 0 end), cell, p0: $b0, pc: ($BC[.cell] // $b0), p1: ($B1[$p] // $b0), p2: ($B2[$p + .cell] // $B1[$p] // $b0)} ] | group_by(.cond) | map(. as $R | {cond: .[0].cond, n: length, base: (map(.y)|add/length*1000|round/10), brier: ({p0: (map((.y - .p0)*(.y - .p0))|add/length), pc: (map((.y - .pc)*(.y - .pc))|add/length), p1: (map((.y - .p1)*(.y - .p1))|add/length), p2: (map((.y - .p2)*(.y - .p2))|add/length)} | map_values(. * 10000 | round / 10000)), z_c_vs_0: ((map(((.y-.p0)*(.y-.p0)) - ((.y-.pc)*(.y-.pc)))|add) / (group_by(.date)|map(map(((.y-.p0)*(.y-.p0)) - ((.y-.pc)*(.y-.pc)))|add|.*.)|add|sqrt) * 100 | round/100), z_1_vs_0: ((map(((.y-.p0)*(.y-.p0)) - ((.y-.p1)*(.y-.p1)))|add) / (group_by(.date)|map(map(((.y-.p0)*(.y-.p0)) - ((.y-.p1)*(.y-.p1)))|add|.*.)|add|sqrt) * 100 | round/100), z_2_vs_1: ((map(((.y-.p1)*(.y-.p1)) - ((.y-.p2)*(.y-.p2)))|add) / (group_by(.date)|map(map(((.y-.p1)*(.y-.p1)) - ((.y-.p2)*(.y-.p2)))|add|.*.)|add|sqrt) * 100 | round/100), months: (group_by(.mo) | map({mo: .[0].mo, n: length, d10: ((map(((.y-.p1)*(.y-.p1)) - ((.y-.p2)*(.y-.p2)))|add/length) * 10000 | round / 10000)}))})
```

r6, run as `jq -s -c '<body>' R/CLA-632_scripts/j632s.jsonl > R/CLA-632_scripts/r6_c85_steam_wf.json`:
```
def sb: if .s6 == null then "na" elif .s6 <= (0 - 0.10) then "D" elif .s6 >= 0.15 then "U" else "F" end; def pt($lo; $hi): if .pn < 5 then "P0" elif .ppa <= $lo then "Ps" elif .ppa >= $hi then "Pl" else "Pm" end; [.[] | select(.m <= 0.15) | . + {h: (1 - .y), p: (1 - .m), sb: sb}] as $A | [ ["06","07","08","09"][] as $M | [$A[] | select(.date < ("2026-"+$M+"-01"))] as $T | ([$T[] | select(.pn >= 5) | .ppa] | sort) as $Q | ($Q[($Q|length*0.333|floor)]) as $lo | ($Q[($Q|length*0.667|floor)]) as $hi | ($T | group_by(.cell + .sb) | map({key: (.[0].cell + .[0].sb), value: ((map(.h - .p)|add) / (length + 200))}) | from_entries) as $HA | ($T | map(. + {pt: pt($lo; $hi)}) | group_by(.pt + .sb) | map({key: (.[0].pt + .[0].sb), value: ((map(.h - .p)|add) / (length + 200))}) | from_entries) as $HB | ($T | group_by(.sb) | map({key: .[0].sb, value: ((map(.h - .p)|add) / (length + 200))}) | from_entries) as $HS2 | $A[] | select(.date[5:7] == $M) | pt($lo; $hi) as $pp | {date, mo: $M, y: .h, cell, sb, pt: $pp, q0: .p, qs: ([[.p + ($HS2[.sb] // 0), 0.995]|min, 0.01]|max), qa: ([[.p + ($HA[.cell + .sb] // 0), 0.995]|min, 0.01]|max), qb: ([[.p + ($HB[$pp + .sb] // 0), 0.995]|min, 0.01]|max)} ] | def bz(a; b): (map(((.y - a)*(.y - a)) - ((.y - b)*(.y - b)))) as $g | {gain_e4: (($g|add/length) * 10000 | round / 100), z: (($g|add) / (group_by(.date)|map(map(((.y - a)*(.y - a)) - ((.y - b)*(.y - b)))|add|.*.)|add|sqrt) * 100 | round / 100)}; {n: length, steam_only: bz(.q0; .qs), cell_x_steam: bz(.q0; .qa), leash_x_steam: bz(.q0; .qb), cell_vs_steam: bz(.qs; .qa), by_month_cell: (group_by(.mo) | map({mo: .[0].mo, n: length} + bz(.q0; .qa))), LD_test: ([.[] | select(.cell == "L" and .sb == "D")] | {n: length, hit: (map(.y)|add/length*1000|round/10), mid: (map(.q0)|add/length*1000|round/10)}), PlD_test: ([.[] | select(.pt == "Pl" and .sb == "D")] | {n: length, hit: (map(.y)|add/length*1000|round/10), mid: (map(.q0)|add/length*1000|round/10)}), LnotD_test: ([.[] | select(.cell == "L" and .sb != "D")] | {n: length, hit: (map(.y)|add/length*1000|round/10), mid: (map(.q0)|add/length*1000|round/10)})}
```
(The `gain_e4` field is the mean Brier gain × 100, so −0.01 means −1 × 10⁻⁴.)
