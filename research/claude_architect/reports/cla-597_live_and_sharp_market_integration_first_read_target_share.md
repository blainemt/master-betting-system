# CLA-597 — Live and Sharp-Market Integration: First-Read Target Share (NFL-07)

Claude Architect, Worker 6 · 2026-12-28 · research/spec/prototype only (no bets, no RFQs, no production edits, no SQLite).
Sixth brief on catalog item NFL-07 (after CLA-133, 223, 318, 412, 504). Sister integration brief: CLA-591 (NFL-01).
Scripts and extracts: `research/claude_architect/reports/CLA-597_scripts/` (README lists every program as run).

---

## 0. Verdict (read this first)

1. **First-read share itself still cannot be integrated with steam or news.** FTN `read_thrown` is still not on disk (CLA-133/223), and its free stand-in (8-game WR/TE target share and strict tree rank `rk8`) is null on 80/85/90% floors (CLA-318). Sharp line moves do not change that: across 108 floor cells, none reaches |z| 2 after clustering by game.
2. **The one live/sharp signal that survives is about the quarterback, not the share stat. Right-tail receiving breakouts collapse when the team's starting QB changed from its previous game.**
   - Pre-period, 2022–23 (sharp-identity flag from CLA-591): YES 75+ yards hit **22.7% vs 38.2% rated** (n 75, z −3.06).
   - Re-defined on nflverse and tested on **2024–26, which no fit saw**: 75+ yards hit **24.6% vs 38.7%** (n 69, z −2.85); 100+ yards hit **12.5% vs 21.6%** (n 64, z −2.30). Both pass a 2-look Holm correction at α = 0.05.
   - A haircut fitted on 2022–23 improves 2024–26 Brier by **+8.8e-4 (t 2.19)** on 75+ yards and **+4.4e-4 (t 1.63)** on 100+ yards. It is not positive in every season (2025 is negative on 75+).
   - **Status: shadow veto (`BRK_QB_CHANGE`), not promotable.** It misses the forward t ≥ 3.0 bar, it is measured against our research model (CLA-081 `p2`) rather than quoted prices, and on placed 2026 legs there are no priced breakout legs to test against the market.
3. **A low closing team total (ITT ≤ 19) also cuts breakouts pre-period** (75+: −9.2 pp, z −2.12; 100+: −7.1 pp, z −2.61). It fades out of sample (−8.0 pp z −1.69; −2.8 pp z −0.68). Keep it as a shadow tag only.
4. **Sharp moves are an identity alarm, not a probability shift. This replicates CLA-591.** A drop of 1.5+ points in the sharp implied team total moves floor legs −4 to −7 pp. That is consistent in sign but z ≥ −1.3 at every floor, and the walk-forward haircut gains nothing (t 0.0–1.0). The mechanism is starter changes and other identity news, so the right action is **HOLD and re-verify identity, then re-quote**, not adjust p.
5. **Teammate vacancy (a 10%+ share teammate inactive today) lifts #2/#3 receiver floors pre-period** (+3.8 / +4.1 / +2.4 pp at 80 / 85 / 90%). That **dies out of sample** (OOS Brier t 0.46 / 0.10). It is not a boost. CLA-591's "+4.1 pp for receivers behind a changed starter" also **does not replicate on floors** in 2024–26 (−3.6 / −2.9 / −4.2 pp at 80 / 85 / 90%).
6. **Protected floors: no change.** The gate stack stays: `*PROT` YES needs a 96c+ ask, no sub-85c YES, at most 2 same-team YES receiving legs, and one leg per player. On placed 2026 YES receiving legs, legs carrying the V flag hit 86.4% vs a 79c price paid (44 priced legs, 26 games), so there is no evidence the flag should block floors.

Nothing in this report is promoted. No live code, ticket or Dabble slip should change until Blaine has seen it and a forward test passes.

---

## 1. What is new relative to the earlier NFL-07 briefs

| Brief | What it established | What CLA-597 adds |
|---|---|---|
| CLA-133 | `read_thrown` unavailable; target-share twins null beyond share | — |
| CLA-223 | Band lookup loses to CLA-081; deep-role NO ceiling pre-registered | — |
| CLA-318 | Share fields null at 80/85/90; third-option WR −3 pts (shadow); strict `rk8` | `rk8` × sharp move cells (null) |
| CLA-412 | Placed-leg misses are volume and sub-85c price, 0 rescues | Placed 2026 legs × QB-change / ITT flags |
| CLA-504 | Cross-sport usage rank null | — |
| CLA-591 | Odds API NFL open/close JSON; ITT drop ≥ 2.5 = starter-change alarm (22/32) | Join of those moves to WR/TE floors and breakouts; QB-change breakout veto with a 2024–26 OOS test |

The new joins are:
- `jm.jsonl`: 3,842 WR/TE player-games, 2022–23, from CLA-318 `pp2.jsonl` joined to CLA-591 `glx.jsonl`. They carry the sharp open/close ITT move (`mv`), Pinnacle move (`mvp`), total move (`tlmv`), closing ITT (`ci`) and the starter flag `ok`.
- `jn.jsonl`: 9,363 WR/TE player-games, 2022–26, joined to `tg.jsonl`. That table is built from nflverse `data/raw/nfl_games.csv` and holds closing ITT, starter QB id, `qbchg` and starts in the previous 8 games.

---

## 2. Data, labels and leakage control

- **Outcome and baseline:** CLA-081 walk-forward `p2` (fitted only on earlier seasons) and the box outcome, as carried in CLA-133 `fr.jsonl` → CLA-318 `pp2.jsonl`. Floors are the tightest rung rated ≥ 0.80 / 0.85 / 0.90 (`f80/f85/f90`). Breakouts are 75+ receiving yards with `p2 ≥ 0.30` (`b75`) and 100+ with `p2 ≥ 0.15` (`b100`). The ceiling is 6+ receptions with `p2` 0.30–0.60, scored on the NO side (`c6no`).
- **Sharp lines (2021–23):** Odds API consensus and Pinnacle opens 2–8 days before kickoff, and closes no more than 30 minutes before kickoff (CLA-591 P2). ITT = total/2 ∓ spread/2.
- **Closing ITT (2022–26):** nflverse `spread_line` and `total_line`, with home ITT = total/2 + spread/2. It agrees with the CLA-591 Odds API close within 1 point on 1,673 of 1,678 team-games (mean difference −0.02). The ITT ≤ 19 flag agrees on 1,666 of 1,678.
- **Starter change:** `qbchg = 1` when nflverse `{home,away}_qb_id` differs from the team's previous game in the same season (null in week 1). On the 2021–23 overlap, 154 of 166 non-null sharp `ok = 0` team-games have `qbchg = 1`; 36 `qbchg = 1` games are starter *returns* (`ok = 1`).
  - **Leakage note:** the nflverse QB id is the realised starter. In practice the starter is announced, or flagged by the market, before kickoff in almost all cases (CLA-591: an ITT drop ≥ 2.5 was a starter change 22 of 32 times). The live definition in §5 uses only pre-kick sources.
- **Teammate vacancy:** `fvmax` = the largest 8-game share among WR/TE teammates who played the team's previous game but have no row today. That is only knowable from the inactive list, released about 90 minutes before kickoff, so it is a T-90 feature, not a T-24h feature.
- **Splits:** 2022–23 is the discovery and fit period and 2024–26 is untouched out of sample. The one Brier test fits shifts on 2022–23 (shrunk by n/(n+100)) and scores 2024–26.
- **Clustering:** z and SE are clustered by game (`g`), because same-game legs co-move (CLA-412 YES miss dispersion 1.84).
- **Holdout:** no result for any game on or after Dec 27, 2026 was opened. `pp2.jsonl` stops at week 16 of 2026.

---

## 3. Results

Columns are n, hit, mean model p, residual (pp), clustered SE (pp) and z.

### 3.1 Floors by sharp move and tree rank, 2022–23 (`a1_floor_cells.jsonl`, 102 cells)

| Cell | f80 | f85 | f90 |
|---|---|---|---|
| all | 2053 · 84.4 vs 84.1 · +0.3 | 1814 · 89.5 vs 88.9 · +0.5 | 1022 · 93.3 vs 92.4 · +1.0 |
| ITT drop ≥ 1.5 | 108 · 79.6 vs 84.0 · −4.3 (z −1.12) | 95 · 84.2 vs 88.8 · −4.6 (z −1.29) | 47 · 85.1 vs 91.9 · −6.8 (z −1.25) |
| ITT rise ≥ 1.5 | 136 · +1.6 | 124 · +0.4 | 78 · 0.0 |
| Pinnacle drop ≥ 1 | 334 · −1.1 | 292 · +0.6 | 162 · −0.2 |
| total drop ≥ 1.5 | 354 · −2.8 (z −1.30) | 301 · −0.2 | 174 · +2.0 |
| same starter, ITT drop ≥ 1.5 | 77 · −4.9 | 70 · −5.7 (z −1.42) | 34 · −3.8 |
| rk8 = 1 × ITT drop ≥ 1 | 140 · −4.3 (z −1.21) | 138 · −2.0 | 108 · 0.0 |
| rk8 ≥ 3 × flat | 369 · −2.3 | 263 · −2.6 | 76 · −4.9 |
| starter change (`ok = 0`) | 201 · +1.2 | 175 · +3.6 (z 1.76) | 94 · −1.0 |
| vacancy ≥ 0.10, rk8 ≥ 2 (from `jn`, pre-period, `a4`) | 199 · 87.4 vs 83.6 · +3.8 (z 1.61) | 164 · 92.7 vs 88.6 · +4.1 (z 2.04) | 70 · 94.3 vs 91.9 · +2.4 |

Reading: drops in the sharp team total are consistently bad for floors but never significant. Tree rank adds nothing under steam. The `ok = 0` × rk8 = 2 cell (42 of 42 hit at f85, product of p = 0.0070) is one of about 100 looks (Bonferroni p ≈ 0.7). Treat it as noise.

Walk-forward, 2022 → 2023 (`a3_walkforward.jsonl`): the ITT drop ≥ 1.5 haircut gains +0.01 / +0.47 / +0.72e-4 Brier (t 0.01 / 0.54 / 0.98). Null.

### 3.2 Breakouts and ceilings by sharp state, 2022–23 (`a2_tail_cells.jsonl`)

| Cell | 75+ yds YES | 100+ yds YES | 6+ rec NO |
|---|---|---|---|
| all | 785 · 40.9 vs 39.5 | 901 · 22.6 vs 21.1 | 778 · 57.3 vs 59.1 |
| starter change `ok = 0` | **75 · 22.7 vs 38.2 · −15.5 (z −3.06)** | 85 · 11.8 vs 19.8 · −8.1 (z −1.90) | 74 · −5.2 |
| close ITT ≤ 19 | 102 · 26.5 vs 35.0 · −8.5 (z −1.90) | **123 · 11.4 vs 18.2 · −6.9 (z −2.46)** | 114 · +4.1 |
| close ITT ≥ 27 | 128 · +3.9 | 140 · +5.5 (z 1.40) | 102 · −3.9 |
| ITT drop ≥ 1 | 121 · +6.5 | 132 · +3.9 | 117 · −4.7 |

By season, the starter-change cell is −10.7 (2022) and −20.0 (2023) at 75+, and −8.5 and −7.5 at 100+. The ITT ≤ 19 cell is −9.1 and −8.0 at 75+, and −6.8 and −7.0 at 100+. Both effects are present in both seasons. ITT ≤ 19 without a starter change still shows −6.7 at 75+ (n 83).

### 3.3 Out-of-sample test, 2024–26, nflverse flags (`a4_oos_cells.json`)

| Cell (2024–26) | 75+ yds YES | 100+ yds YES | 6+ rec NO | f80 | f85 | f90 |
|---|---|---|---|---|---|---|
| all flagged pool | 985 | 956 | 1152 | 3131 | 2695 | 1431 |
| `qbchg = 1` | **69 · 24.6 vs 38.7 · −14.0 (z −2.85)** | **64 · 12.5 vs 21.6 · −9.1 (z −2.30)** | 96 · +7.3 (z 1.64) | −3.6 (z −1.47) | −2.9 | −4.2 |
| ITT ≤ 19 | 90 · −8.0 (z −1.69) | 87 · −2.8 | 163 · +2.5 | −0.4 | −1.4 | −3.1 |
| V = `qbchg` or ITT ≤ 19 | 127 · −7.7 (z −1.99) | 122 · −3.6 | 215 · +4.2 (z 1.32) | −1.4 | −1.9 | −2.9 (z −1.37) |
| backup (≤ 2 starts in previous 8) | 86 · −0.8 | 82 · +2.8 | 118 · −2.9 | −0.2 | −0.5 | −3.9 |
| vacancy ≥ 0.10, rk8 ≥ 2 | 64 · −1.4 | 62 · −2.1 | 118 · −6.1 | +1.4 | +2.0 | +1.6 |

V by season at 75+: 2024 −15.0, 2025 −1.9, 2026 −6.2. At 100+: −11.1, −1.0, +3.2.

Reading:
- The driver is the **change** of starter, not a backup being in place. Teams on a settled backup (`bkup`, with the change already in the previous game) are calibrated. The miss is concentrated in the first game after the switch, when the model's 8-game receiver history reflects the old QB.
- Floors are null in both directions.
- Pooling 2022–26, `qbchg` YES 75+ hit 25.3% vs 38.5% (n 150) and YES 100+ hit 10.9% vs 20.6% (n 156).

### 3.4 Out-of-sample Brier, shift fitted on 2022–23, scored on 2024–26 (`a5_oos_brier.jsonl`)

| Rule | Shift (shrunk / raw) | Test n (flagged) | Base Brier | Gain e-4 shrunk (t) | Gain e-4 raw (t) | By season, raw |
|---|---|---|---|---|---|---|
| 75+ YES × `qbchg` | −5.6 / −12.4 pp | 985 (69) | 0.2359 | **+8.76 (2.19)** | +13.63 (1.56) | +37.9 / −12.1 / +14.1 |
| 75+ YES × V | −6.7 / −10.8 | 985 (127) | 0.2359 | +7.56 (1.12) | +6.45 (0.59) | +24.7 / −9.6 / +2.4 |
| 100+ YES × `qbchg` | −4.9 / −10.3 | 956 (64) | 0.1670 | +4.37 (1.63) | +5.45 (1.00) | +20.5 / +1.7 / −12.3 |
| 100+ YES × V | −5.4 / −8.2 | 956 (122) | 0.1670 | +1.22 (0.27) | −1.14 | — |
| f90 × V (haircut) | −0.9 / −1.4 | 1431 (235) | 0.0709 | +0.76 (1.16) | +1.03 (1.05) | — |
| f85 vacancy boost | +2.6 / +4.1 | 2695 (321) | 0.0983 | +0.45 (0.46) | −0.05 | — |
| f80 vacancy boost | +2.5 / +3.8 | 3131 (401) | 0.1210 | +0.11 (0.10) | −0.46 | — |

Hit rate, calibration and Brier for the 75+ `qbchg` rule:
- Flagged legs were rated 38.7%, shrunk-adjusted to 33.1%, and hit 24.6%.
- The shrunk shift is under-corrected, but it is the only version with t > 2.
- The raw shift is closer to calibrated but noisier.

### 3.5 Priced check on placed 2026 Kalshi receiving legs (CLA-412 `legs_mech.jsonl`, 570 contracts, 570 of 570 joined)

| Cell | Graded n | Hit | Priced n | Priced hit | Mean price paid | Games |
|---|---|---|---|---|---|---|
| YES all | 312 | 72.4% | 167 | 73.7% | 81.0c | 73 |
| YES with V | 80 | 80.0% | 44 | 86.4% | 79.0c | 26 |
| YES with `qbchg` | 23 | 78.3% | 11 | 81.8% | 70.1c | 7 |
| NO all | 253 | 87.0% | 250 | 86.8% | 85.0c | 36 |
| NO with V | 69 | 87.0% | 69 | 87.0% | 87.6c | 15 |

Placed YES receiving legs are floors (low rungs), and they show no penalty under the flag. That agrees with §3.1 and §3.3. None of the placed legs is a 75+/100+ breakout YES, so **the veto has no priced test**: we do not know whether Kalshi or book prices already discount breakouts behind a new QB. CLA-412 found that the forward tracker has no `KXNFLREC` rows, so no priced universe of unplaced receiving legs exists.

### 3.6 Multiple-testing ledger for this brief

| Block | Looks |
|---|---|
| a1 floors | 102 |
| a2 tails | 36 |
| a3 walk-forward | 15 |
| a4 OOS cells | ≈ 118 |
| a5 OOS Brier | 7 |
| priced | 6 |
| **Total** | **≈ 284** |

- Bonferroni across all 284 looks puts the |z| bar near 3.76.
- The only *confirmatory* test is the 2024–26 replication of the 2022–23 starter-change breakout cell, with two pre-chosen markets: z −2.85 (p 0.0044) and z −2.30 (p 0.021). Both pass a 2-look Holm correction.
- Stouffer-pooled with discovery, the z values are −3.70 and −3.69, but the discovery half was selected, so that pooling is optimistic.
- Entries to add to `hypothesis_families.jsonl`:
  - `nfl07_steam_floor`: dead
  - `nfl07_vacancy_floor_boost`: dead OOS
  - `nfl_qb_change_breakout_veto`: live lead, forward test

---

## 4. Integration architecture: timing, sources, staleness

### 4.1 Timeline for an NFL Sunday slate (all times relative to kickoff, PT)

| Clock | Event / source | Action on receiving legs |
|---|---|---|
| T-7d … T-2d | Odds API featured lines (open): spread, total → ITT_open | Compute `ts8`, `rk8`, `itt_open`. Register the provisional starter from the ESPN depth chart and injury report |
| Wed–Fri | Practice and injury reports (ESPN); Odds API refresh every 30–60 min (CLA-114: featured lines every 30–60 min; props only near the close) | Track `itt_now − itt_open`. If it drops ≥ 2.5 with no identity news, raise `QB_ALARM` (CLA-591: 69% precision for a starter change) |
| T-24h … T-3h | Starter announced, or listed as Questionable/Doubtful/Out | Set `qbchg_live`. If true, emit `BRK_QB_CHANGE` on every same-team WR/TE breakout YES (shadow) |
| T-90m | Official inactives | Compute `fvmax`/`fvs` (vacancy); tag only (no boost; dead OOS). Re-verify that the QB is active |
| T-60m … T-5m | Pinnacle and consensus close; Kalshi quotes | Staleness checks (§4.2). Re-quote any leg whose game ITT moved ≥ 1.5 since the leg was rated. Re-price; never shift p |
| In-game | `research/live_game/capture/*.jsonl` (`live_state_v1`, 45 s; NFL `sb_situation`) | Post-mortem labels only (auto cash-out is locked OFF). No in-game NFL player target data is jq-readable, so live share tracking is unspecified and untested |

**Placement guidance this implies:**
- Early pregame placement stays fine for floors. Earlier briefs found early placement safe, and floors are null under every flag here.
- For any ticket carrying an NFL receiving breakout YES, do not place it before the team's starter is confirmed. A QB listed Questionable means those legs wait until the inactives at T-90.

### 4.2 Staleness checks (all must pass before a leg is scored; otherwise state `STALE`, and the leg can be gated but never boosted)

| Check | Threshold | Source / evidence |
|---|---|---|
| Odds API featured-line snapshot age at decision | ≤ 20 min (T-3h onward); ≤ 75 min earlier | CLA-114 cadence; CLA-591: Pinnacle `market_last_update` at the close is a median 9–10 min old, 2 of 1,674 over 20 min |
| Pinnacle `market_last_update` | ≤ 30 min, else fall back to consensus and set `pin_stale = 1` | CLA-591 |
| Close age for the ITT used in `itt_close` | ≤ 30 min before kickoff | CLA-591 P2 filter |
| Injury and starter snapshot age | ≤ 30 min inside T-2h; ≤ 3 h earlier | CLA-114: our archive sees ESPN items a median 21 min after the stamp (p90 55); Kalshi reprices 10–20 min after the ESPN stamp |
| Kalshi quote | Ask age ≤ 5 min and bid/ask width ≤ 5c | CLA-125 quote-width trap |
| Identity consistency | `QB_ALARM` open and starter unconfirmed → `HOLD` | CLA-591 |

### 4.3 How the outputs gate or boost legs before placement

| Output | Applies to | Effect today | Effect if promoted |
|---|---|---|---|
| `BRK_QB_CHANGE` | WR/TE receiving-yards YES at 75+/100+ (any right-tail receiving YES) on a team whose starter changed from its previous game | Shadow tag | Veto the leg; switch to a different player, never a tighter rung on the same player |
| `QB_ALARM` | All same-team player legs | Shadow tag | `HOLD` until identity is confirmed, then re-quote |
| `ITT_DROP15` | All same-team receiving floors | Tag; re-quote required | Same (no probability shift) |
| `ITT_LOW19` | Breakout YES | Shadow tag | None unless a forward test confirms |
| `VAC_BENEF` | rk8 ≥ 2 floors with a 10%+ teammate inactive | Tag only | None (dead OOS) |
| `NO_FTN` | All | Note that true first-read share is unavailable | — |

No output ever raises a probability or relaxes `*PROT`, the 96c `*PROT` YES floor, the sub-85c YES ban, the same-team stack cap, or the NCAAB live-ticket exclusion.

---

## 5. Exact feature definitions

All features are computed strictly as of the decision timestamp `t_dec`.

```
ts8(p, t)       = Σ targets_p over team's last 8 completed games before t / Σ team targets in those games
rk8(p, t)       = rank of p by ts8 among team WR/TE over the same 8 games (9 if not top 8)
itt(team, t)    = total/2 + s*spread/2 from the latest featured-line snapshot ≤ t
                  (s = +1 if spread is quoted as the team's expected margin, -1 if quoted as the team's handicap;
                   Odds API home spread sign is opposite to nflverse — CLA-591 trap)
itt_open        = itt at the first snapshot 2–8 days before kickoff (consensus; Pinnacle in parallel)
itt_move(t)     = itt(team, t) − itt_open
qb_prev         = starting QB id of the team's previous game this season (null in week 1)
qb_expected(t)  = starter per latest ESPN depth/injury snapshot ≤ t (or team announcement)
qbchg_live(t)   = 1 if qb_expected(t) != qb_prev, 0 if equal, null if either unknown
qb_alarm(t)     = (itt_move(t) <= -2.5) AND (no identity news for the team in the last 6 h)
itt_low19       = itt_close <= 19 (close = last snapshot ≤ 30 min before kickoff)
fvmax(t)        = max ts8 among WR/TE teammates who played the previous game and are on today's inactive list (needs T-90 inactives)
```

**Backtest equivalents:**
- `qbchg` uses the nflverse realised starter, which equals the announced starter in nearly all cases. The live version must use `qbchg_live`; the forward test checks the gap.
- `itt_close` uses the nflverse or Odds API close.

---

## 6. Prototype

`CLA-597_scripts/first_read_live_gate.py` is a standard-library Python prototype, **never executed** because `python3 script.py` is refused in this runner. It mirrors the jq programs in the README and contains:
- `build_team_games(nfl_games_csv)` → closing ITT, `qbchg`, `qs8`
- `staleness(row, now)` → list of failing checks
- `score_leg(leg, ctx)` → shadow row (schema below) with tags and `action ∈ {NONE, TAG, HOLD, VETO_SHADOW}`
- `oos_report(rows)` → hit / mean p / clustered z / Brier gain

Core rule (pseudocode):

```
for leg in candidate_receiving_legs:
    ctx = team_context(leg.team, t_dec)            # itt_open, itt_now, qb_prev, qb_expected, injuries, inactives
    fails = staleness(ctx, leg.quote, t_dec)
    tags = []
    if ctx.qb_alarm and not ctx.qb_confirmed:        tags += ["QB_ALARM"];  action = "HOLD"
    if leg.side == "yes" and leg.is_breakout and ctx.qbchg_live == 1:
                                                     tags += ["BRK_QB_CHANGE"]; action = max(action, "VETO_SHADOW")
    if ctx.itt_move <= -1.5:                         tags += ["ITT_DROP15"]; require_requote = True
    if leg.side == "yes" and leg.is_breakout and ctx.itt_close is not None and ctx.itt_close <= 19:
                                                     tags += ["ITT_LOW19"]
    if ctx.fvmax is not None and ctx.fvmax >= 0.10 and leg.rk8 >= 2:  tags += ["VAC_BENEF"]
    if fails:                                        tags += ["STALE"]   # gates may still fire; nothing may boost
    p_leg = kalshi_mid(leg)                          # mid is the leg probability; never shifted by these tags
    emit shadow_row(leg, ctx, tags, action, p_leg, promoted=False, stake_usd=0.00)
```

`leg.is_breakout` is true for receiving-yards YES legs with line ≥ 75, or any receiving YES rung whose mid is ≤ 0.45.

---

## 7. Shadow-output schema (`cla597.nfl07_live.v1`, one JSON line per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | str | `"cla597.nfl07_live.v1"` (route on this before any other field; CLA-223 trap) |
| `ts_decision_utc` | str | Decision timestamp |
| `slate_date`, `game_id`, `kickoff_utc` | str | nflverse-style game id |
| `ticker`, `side`, `rung`, `market` | str/int | Kalshi leg (`KXNFLREC…`/`KXNFLRECYDS…`) or Dabble leg id |
| `team`, `player_id`, `player_name`, `pos` | str | Join on `norm(player_name)` (suffix trap) |
| `ts8`, `rk8` | float/int | Strict as-of share and rank |
| `itt_open`, `itt_now`, `itt_move`, `itt_close` | float | Consensus; `pin_itt_now` and `pin_move` in parallel |
| `odds_snap_age_min`, `pin_last_update_age_min` | float | Staleness inputs |
| `qb_prev`, `qb_expected`, `qbchg_live`, `qb_confirmed`, `qb_alarm` | str/int/bool | Identity channel |
| `inj_snap_age_min`, `inactives_seen` | float/bool | Injury channel |
| `fvmax`, `fvs` | float | Vacancy (null before inactives) |
| `kalshi_mid`, `kalshi_ask`, `quote_age_s`, `quote_width_c` | float | Price; `kalshi_mid` is the leg probability |
| `model_p` | float | CLA-081 `p2` if available (diagnostic only) |
| `tags` | list[str] | Any of `BRK_QB_CHANGE`, `QB_ALARM`, `ITT_DROP15`, `ITT_LOW19`, `VAC_BENEF`, `STALE`, `NO_FTN` |
| `action` | str | `NONE`, `TAG`, `HOLD` or `VETO_SHADOW` |
| `would_switch_to` | str/null | Alternate player (never a tighter same-player rung) |
| `promoted` | bool | Always `false` |
| `stake_usd` | float | Always `0.00` |
| `outcome`, `graded_utc` | int/str | Filled by the post-mortem only, after the game is final |

There is also a ticket-level companion, `cla597.nfl07_live_ticket.v1`. Per ticket it records: `ticket_id`, `legs`, `n_brk_qb_change`, `n_qb_alarm`, `n_itt_drop15`, `prot_enabled` (must be true), `all_yes_props_prot` (must be true), `same_team_yes_receiving_max`, and `est_hit_prob_mid_product`.

---

## 8. Promotion criteria and forward test (pre-registered)

**Rule under test:** veto YES receiving breakouts (75+ yards, or 100+ yards, at a pregame rating of 0.15–0.45) on teams with `qbchg_live = 1`.

- **Forward window:** NFL week 17 of 2026 through the 2027 regular season. NCAAF is a secondary forward check, using the same rule on CFB receiving-yards legs where a starter change can be identified. Sunset: week 10 of 2027 if fewer than 60 flagged legs.
- **Metric 1:** priced residual = hit − Kalshi mid (or the book no-vig over price where Kalshi has no quote) on flagged legs, clustered by game. Promote only if the forward residual ≤ −6 pp with t ≤ −3.0 against the **price**, not the model.
- **Metric 2:** Brier gain of `mid` → `mid + fitted shift` on flagged legs, with t ≥ 3.0 in the forward window, and positive in at least 2 of 3 forward blocks (by month).
- **Identity check:** the forward run must also show `qbchg_live` agreeing with the realised starter in ≥ 95% of team-games. Otherwise the live definition is the failure.
- **Counting:** count every variant tested (line 75 vs 100, `qbchg` vs `qbchg ∪ ITT ≤ 19`) in the multiple-testing ledger. Keep one untouched holdout (2027 weeks 11–18).
- **After promotion:** the veto may only remove legs. It may not add a leg, raise a p, or lower a rung.
- **Kill rule:** if the forward priced residual is ≥ −2 pp after 60 flagged legs, close family `nfl_qb_change_breakout_veto`.

---

## 9. Impact by pipeline

| Pipeline | Impact |
|---|---|
| Protected star floors (`*PROT` YES) | None. Floors are null under steam, starter change, vacancy and tree rank (OOS f90 × V −2.9 pp, t 1.16). Keep the 96c `*PROT` YES floor, one leg per player, and at most 2 same-team YES receiving legs. `ITT_DROP15` forces a re-quote, not a cut |
| Right-tail breakouts | The only real impact. Behind a fresh starter change, YES 75+ legs rated about 38% hit about 25%, and 100+ legs rated about 21% hit about 11–12%. A leg rated 0.385 that hits 0.25 needs about 1.54× the multiplier to break even. If the veto were applied, about 7% of breakout candidates would be removed (69 of 985 OOS) |
| Extreme tail-total / spread boosters | No new information. CLA-133 found team target concentration null on NFL tail totals and spreads (0 of 20). The steam to tail-total channel is CLA-113's: re-price at the close |
| Dabble 16-leg | Shadow lean: on teams with a fresh starter change, avoid receiving overs near the median. The NO side of 6+ receptions out-hits by +4.3 pp (pre) and +7.3 pp (OOS, z 1.64). Dabble slips stay exactly 16 legs; this only changes which 16 |
| Combo multiplier efficiency | The veto removes legs whose real probability is about 0.65× the rating. Removing them raises the realised-to-quoted hit ratio of any ticket that carried one. Stakes are unchanged (for example, a $2.50 ticket stays $2.50) |
| Pre-bet audit | Add `qbchg_live`, `qb_alarm`, `itt_move` and the staleness fields to the immutable pre-bet snapshot. A ticket with `QB_ALARM` open should fail the audit (HOLD) |
| Post-mortem | Label each missed receiving leg with `qbchg`, `itt_move` and `fvmax`, and keep counting flagged-leg misses. CLA-407/412 found share flags saved 0 tickets; this brief adds an identity label so the next post-mortem can test it |

---

## 10. Red team (Maya)

1. **Model-relative, not price-relative.** Every OOS number is against CLA-081 `p2`, which does not know the QB changed. Books certainly do. The veto may be "the market already knows". Only the forward priced test (§8) can show otherwise. This is the main reason it is not promoted.
2. **Realised-starter leakage.** `qbchg` uses the realised nflverse starter. Last-minute switches, about 1–2% of team-games by my rough guess (not measured), would not be known at decision time. The forward test measures the gap.
3. **Selection.** The 75+ cell was found as the largest |z| among 36 tail cells. The OOS replication is the honest number (z −2.85), and 2025 alone is null (−1.9 pp).
4. **Small n.** There are 69 and 64 OOS flagged legs across about 50 team-games, and individual teams recur (multi-week backup stints are split into the first game, flagged, and later games, not flagged).
5. **Multiple testing.** About 284 looks in this brief; only a 2-look confirmatory Holm correction is passed.
6. **Not a first-read result.** True first-read share (`read_thrown`) is still unavailable, and this does not test it. The finding sits in the NFL-07 series only because the share feature is the vehicle through which a QB change breaks the history.
7. **CLA-591 "+4.1 behind a changed starter" is not supported on floors in 2024–26.** CLA-591's sample was 2021–23 at T = 0.85; in 2024–26 the sign is negative. Do not build a floor boost on it.

---

## 11. Limitations and what was not done

- No in-game NFL player data is readable (CLA-124), so live in-game first-read or target tracking is specified only as post-mortem labels.
- The Odds API 5M feed's NFL player props are not in a jq-readable form here (the parquet is zstd), so steam on receiving props themselves was not measured. Line moves are team-level.
- Python was unavailable. All statistics were computed with inline jq (programs in the README) and cross-checked on group counts.
- No 2026-12-27-or-later outcome was opened.
- No exploration slot was used in this brief.

## 12. Files

- `CLA-597_scripts/jm.jsonl` (3,842), `jn.jsonl` (9,363), `tg.jsonl` (3,392 team-games 2021–26)
- `CLA-597_scripts/a1_floor_cells.jsonl`, `a2_tail_cells.jsonl`, `a3_walkforward.jsonl`, `a4_oos_cells.json`, `a5_oos_brier.jsonl`
- `CLA-597_scripts/first_read_live_gate.py` (prototype, not executed), `README.md`
