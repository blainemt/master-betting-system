# CLA-602 — Live and Sharp-Market Integration: Rebound-Chance Conversion % (NBA-01)

Claude Architect, Worker 8 · 2026-12-28 (PT) · **research / spec / prototype only.** No bets, no RFQs, no production edits, no daemon restarts, no commits. No SQLite database was opened, and no result for a game on or after 2026-12-27 was opened; the newest outcome used is December 25.
This is the sixth brief on catalog item NBA-01 (`research/discovery/niche_micro_stats_catalog.md:55`), after CLA-138, 228, 323, 417 and 509.
Scripts and extracts are in `research/claude_architect/reports/CLA-602_scripts/`. The README there has every program as run. `cla602_reb_live_gate.py` is a Python port that was **never executed**, because `python3` is refused in this runner. Every measured number came from inline `jq`.

**Evidence tags.** [M] measured in this run. [C] carried from an earlier brief (read, not re-run). [P] proposed design choice. [U] unverified external fact.

---

## 0. Verdict

1. **Conversion % still does not gate legs, and live news and steam do not change that.** The usable integration is about timing and identity. Wait out fresh news, reject stale quotes and stale features, book every leg at the current mid, and keep the CLA-323 cushion rule and the 96c *PROT gate. Nothing in this run moves a YES rebound floor's probability [M].
2. **Kalshi steam on YES rebound floors is priced.** Across 1,377 standard-series YES legs (109 games, Dec 3–25), the last pre-tip mid is calibrated: 82.3% hit against an 82.3% mid. Legs whose side mid moved 2c or more inside T-6h are within one SE of their last mid in both directions: down moves +5.6 ± 4.3 pp (n 92) and up moves −5.4 ± 5.4 pp (n 69). At 90c+ the mids under-state slightly, 94.6% against 92.4% (+2.2 ± 1.3, n 296), but only 16 of those legs moved [M].
3. **DraftKings game-line steam does not predict YES rebound floors.** No cell reaches |z| 2. Total up 2+ gives −2.4 ± 2.0, a low total gives +2.5 ± 1.6, and a big underdog (+10) gives −5.2 ± 4.5 with only 13 games [M]. This agrees with CLA-113 on all NBA props [C].
4. **The new finding: vacated rebounds are not inherited, and the market prices as if they were.**
   - When teammates averaging 6+ rebounds between them are confirmed Out before tip (`VAC6`), the remaining players' rebound **NO ceilings** hit **88.1% against an 80.8% mid** (+7.3 ± 1.8 pp, z 4.0, 360 legs, 37 games). The effect shows in both halves (Dec 3–14: +9.1 ± 2.4; Dec 15–25: +5.6 ± 2.7) [M].
   - The mechanism holds in the box scores. Those players gain **+2.4 minutes**, but their on-floor rebound chances per 36 **fall by 2.5**, and conversion is flat (−0.3 pp). Realised rebounds are **+0.11** over their prior mean (215 player-games, SD 2.3). Players with no absence show −0.09 [M].
   - The mirror case gives no YES boost. Teammates' YES floors are flat under `VAC6` (+0.8 ± 2.1, n 275). Read the other way, the right-tail YES rungs complementary to those NO legs are over-priced by about the same 7 pp.
   - **Walk-forward, the shift fails the bar.** A shift fitted on Dec 3–14 and scored on Dec 15–25 gains +4.9e-4 Brier at **t 1.0**.
   - **Status:** shadow only (`SHADOW_VETO_BREAKOUT_VAC6`, `SHADOW_LESS_LEAD_VAC6`). Kalshi player NO ceilings stay banned by standing order, so the only places this could ever act are a right-tail YES veto and the choice among Dabble "Less" legs.
5. **Moved NO ceilings hit above their last mid, whichever way they moved.** Up 2c+: +7.5 ± 2.2 (n 217). Down 2c+: +9.4 ± 4.2 (n 89). Flat legs are calibrated (+0.4 ± 1.1). The walk-forward shift reaches **t 3.17**. But the test months were already pooled into the cells I looked at, about 100 looks were taken, and the move direction does not matter, so it is not a mechanism. It is a shadow lead for Dabble Less only [M].
6. **Live state: no live YES rebound floor is anchor-grade.** At halftime a YES floor still needing **1** rebound hit **80.4%** (n 275), needing **2** hit **58.9%** (197), and needing 3–4 hit 49.6% (113). With 3+ first-half fouls, need-1 drops to 71.4% (14). A Poisson re-price, λ = 0.5 × pre-game expected rebounds (× 0.8 with 3+ first-half fouls), is roughly calibrated but overconfident at the top: rated 96.9%, hit 95.3% (n 1,187). On YES legs it rated 90%+ and they hit 91.1% (157). Use it only for monitoring and post-mortem tagging. Live cash-out stays locked OFF [M].

**Nothing is promoted.** No live code, ticket or Dabble slip should change until Blaine has seen this and a forward test on newly opened data passes the bar in §8.

---

## 1. What is new relative to earlier NBA-01 briefs

| Brief | Established | CLA-602 adds |
|---|---|---|
| CLA-138 | Play-by-play twin of rebound chances (about 65 per 36 for everyone). Conversion does not carry forward (r −0.016) | — |
| CLA-228 | Walk-forward ladder and shadow writer | — |
| CLA-323 | Cushion ≥ 3 is the only gate (98.3%). Switch player, never a tighter rung. *PROT 90–95c fails. Book at the mid. Legs are independent | These rules survive news, steam and game lines unchanged |
| CLA-417 | Misses are in-game conversion draws. F1 *PROT band, F2 wave exposure, F3 stale-feature NO ceilings | Staleness gates (G0) that make F3 machine-checkable |
| CLA-509 | Cross-sport transfer null | — |
| CLA-113 / 114 / 124 | Steam passes through one for one. Kalshi reprices 10–20 min after an ESPN stamp. Live Tier-A cushion tables | Rebound-specific joins: Kalshi move × leg, DK lines × leg, confirmed absences × leg, halftime state × leg |

---

## 2. Data, timing and leakage control

| Source | Use | Rows |
|---|---|---|
| CLA-114 `ft.jsonl` (forward tracker slim quotes) | Kalshi rebound bid/ask time series before tip | 24,385 quotes, 4,448 contract-sides |
| CLA-138 `legs138x.jsonl` | Graded standard-series rebound legs with as-of features (`mu0`, `pmin`, `c20s`) | 3,744 standard legs, 3,632 joined |
| CLA-113 `games_nba.jsonl` | DraftKings open/close total and home spread | 88 of the 109 games joined (2,919 legs) |
| CLA-114 `ev.jsonl` | ESPN status events with item stamp `d`, realised minutes, prior-10 minutes | 937 Out-type events |
| CLA-228 `hist228.jsonl` | Realised on-floor seconds, rebound chances and rebounds; as-of priors | 7,605 player-games |
| CLA-033 `pq_2026_27.jsonl` | Per-player rebound event times and fouls by quarter | 2,919 legs (88 games) matched |

**Timing.** The last tracker quote sits a median **48 min** before tip, and the first quote inside T-6h sits a median **285 min** before tip [M]. In 1,218 of the 1,384 legs with a confirmed rotation absence, the ESPN Out stamp came before the last quote, with a median gap of **380 min**. So these are priced, post-news mids, not stale ones. The 69 YES and 97 NO "late" legs (news after the last quote) are too few to judge: −1.7 ± 5.4 and +2.8 ± 4.4 [M].

**Leakage.**
- Features (`mu0`, `pmin`, the absent player's mean rebounds) use games strictly before the slate.
- The absence flag keeps only Out stamps with realised minutes 0, which uses the outcome of the *absent* player's status. The live definition in §6 uses the status at evaluation time instead. CLA-114 found that about 2% of cleanly listed players and 28–33% of players returning from a miss still sit, so the live flag will be noisier than this backtest [C].
- Outcomes are used only to grade.
- Chronological split: Dec 3–14 for fitting, Dec 15–25 for scoring.
- Dec 27+ is sealed.

**What is not on disk.** Sharp-book (Pinnacle / Circa) rebound prop history at 5-minute resolution is not on disk. The Odds API archive holds featured lines every 30–60 min and props only at the close (CLA-114) [C]. The "sharp-market" arm of this study therefore uses DraftKings open/close game lines and Kalshi's own pre-tip moves. The 5-minute feed integration in §6 is a specification and has not been backtested on prop steam.

---

## 3. Feature definitions (all known at evaluation time)

| Field | Definition | Source / refresh |
|---|---|---|
| `conv20` | (rebounds over the last 20 games + 60 × as-of position conversion) ÷ (on-floor chances over those games + 60) | Box + play-by-play, nightly (CLA-323) |
| `xreb` | `min(pmin20, projected minutes) × 65/36 × conv20` | Nightly; minutes refreshed with each projection |
| `cushion` | YES: `xreb ÷ k`. NO / Less: `k ÷ xreb` | Derived |
| `vac_reb` | Sum of `prior20_reb` over same-team players with prior-10 minutes ≥ 20 whose status is OUT at evaluation time | ESPN injuries + official NBA report, every 5 min from T-6h |
| `VAC6` | `vac_reb ≥ 6` | Derived |
| `news_age_min` | Minutes since the latest status change of the player or any rotation teammate (prior-10 minutes ≥ 20) | Status feed |
| `mid_now`, `q_width`, `q_age_min` | Side mid, ask − bid and age of the latest Kalshi quote | Kalshi GET, every 5 min from T-90 |
| `kmove` | `mid_now − mid at first quote inside T-6h` (side contract). `KMOVE2` when \|kmove\| ≥ 0.02 and width ≤ 5c | Derived |
| `team_spread_close`, `total_move` | Player team's spread (negative = favoured) and total move from open | Odds API featured markets, every 5 min [P] |
| `box_age_days` | Slate date minus the newest box score date in the features | Feature build log |
| `model_age_min` | Age of the production forecast snapshot | Tracker `mg` |
| `h1_reb`, `h1_pf`, `need` | Live rebounds and fouls at the half. `need = k − h1_reb` | Live play-by-play |
| `p_live` | `P(Poisson(λ) ≥ need)` with `λ = xreb × remaining fraction × (0.8 if 3+ fouls at the half)`; NO side = 1 − that | Derived |

---

## 4. Results

Each cell gives n, games, hit %, mean last mid %, residual (hit − mid, pp) and game-clustered SE.

### 4.1 Kalshi pre-tip moves (`j1.jsonl`, legs with a T-6h quote) [M]

| Side · bucket | n | games | hit | mid | resid ± SE | Brier last mid / T-6h mid |
|---|---:|---:|---:|---:|---:|---|
| YES all | 1,377 | 109 | 82.3 | 82.3 | −0.1 ± 1.0 | 0.1375 / 0.1372 |
| YES down 2c+ | 92 | 54 | 81.5 | 76.0 | +5.6 ± 4.3 | 0.1388 / 0.1357 |
| YES flat | 1,216 | 109 | 82.6 | 82.8 | −0.2 ± 1.1 | 0.1352 / 0.1354 |
| YES up 2c+ | 69 | 42 | 76.8 | 82.2 | −5.4 ± 5.4 | 0.1750 / 0.1720 |
| YES mid ≥ 0.90 | 296 | 102 | 94.6 | 92.4 | +2.2 ± 1.3 | — |
| NO all | 2,003 | 109 | 84.3 | 82.7 | +1.6 ± 1.0 | 0.1262 / 0.1269 |
| NO down 2c+ | 89 | 42 | 83.1 | 73.7 | +9.4 ± 4.2 | 0.1507 / 0.1449 |
| NO flat | 1,697 | 109 | 83.7 | 83.3 | +0.4 ± 1.1 | 0.1283 / 0.1283 |
| NO up 2c+ | 217 | 79 | 89.4 | 81.9 | +7.5 ± 2.2 | 0.1000 / 0.1087 |

Robustness of NO up 2c+:
- width ≤ 5c: +7.1 ± 2.4 (194)
- Dec 3–14: +5.3 ± 3.5 (77)
- Dec 15–25: +8.8 ± 2.8 (140)
- up 4c+: +12.2 ± 3.8 (42)
- mid ≥ 0.85: 96.6% vs 90.4 (+6.3 ± 1.8, 89)
- mid < 0.85: +8.4 ± 3.6 (128)

NO down 2c+ with width ≤ 5c: +10.1 ± 4.1 (87). Moved NO legs with no rotation absence: +8.9 ± 2.5 (197).

**Reading.**
- On YES floors the last mid is as good as anything, and moves carry no usable sign. The legs that moved down beat their fallen mid and the legs that moved up fell short of it, but both effects sit within about one SE.
- Moved NO ceilings are under-priced in **both** directions. That points to a mid that is noisy on moved high rungs, not to information arriving.

### 4.2 Game lines (DraftKings open → close; `j2.jsonl`) [M]

| Cell | YES resid ± SE (n) | NO resid ± SE (n) |
|---|---|---|
| all | +0.2 ± 1.1 (1,197) | +1.5 ± 1.1 (1,722) |
| total up 2+ | −2.4 ± 2.0 (414) | +1.1 ± 2.0 (583) |
| total down 2+ | +0.8 ± 1.8 (376) | +1.8 ± 1.6 (537) |
| close total ≥ 235 | −1.5 ± 4.0 (67, 5 g) | +1.6 ± 2.4 (101) |
| close total ≤ 222 | +2.5 ± 1.6 (446) | −0.6 ± 1.6 (634) |
| team favoured by 10+ | +1.1 ± 4.1 (90, 13 g) | **+8.5 ± 2.5 (133, 13 g)** |
| team underdog by 10+ | −5.2 ± 4.5 (74, 13 g) | +2.8 ± 4.7 (105) |
| spread moved toward team 1.5+ | +1.9 ± 2.5 (194) | +0.4 ± 2.6 (290) |
| spread moved away 1.5+ | −0.4 ± 2.4 (194) | +1.1 ± 2.6 (270) |

**Reading.**
- YES floors are null everywhere.
- The heavy-favourite NO cell (z 3.4) has the blowout-minutes mechanism behind it, but it comes from only 13 games. It is a Dabble Less shadow tag (`SHADOW_LESS_LEAD_FAV10`) and nothing more.

### 4.3 Injury news: vacated rebounds (`j3.jsonl`) [M]

Confirmed absences are rotation players (prior-10 minutes ≥ 20) stamped Out before tip who then played 0 minutes. `big5` means the absent player averaged 5+ rebounds. `VAC6` means the absent teammates' prior rebounds sum to 6+.

| Cell | YES resid ± SE (n) | NO resid ± SE (n) | NO Brier mid / production cp |
|---|---|---|---|
| no absence | +0.5 ± 1.2 (900) | +1.0 ± 1.3 (1,348) | 0.1261 / 0.1302 |
| any absence | −1.4 ± 1.7 (588) | +1.7 ± 1.6 (796) | 0.1344 / 0.1343 |
| big5 | 0.0 ± 2.3 (252) | +5.0 ± 2.0 (343) | 0.1159 / 0.1164 |
| big8 | −3.9 ± 6.1 (44, 7 g) | +7.8 ± 4.3 (60, 7 g) | — |
| **VAC6** | +0.8 ± 2.1 (275) | **+7.3 ± 1.8 (360, 37 g)** | 0.1058 / 0.1048 |
| big5, leg player F/C | +3.0 ± 2.9 (134) | +8.9 ± 2.7 (158) | — |
| big5, leg player G | −3.4 ± 3.1 (118) | +1.7 ± 2.6 (185) | — |
| news after last quote | −1.7 ± 5.4 (69) | +2.8 ± 4.4 (97) | — |

The production calibrated p (`cp`) shows the same NO shortfall (VAC6 +6.1 ± 1.8), so the model is anchored to the price and offers no independent view (CLA-586) [C].

VAC6 NO splits:
- mid ≥ 0.85: **97.4% vs 90.5** (+6.8 ± 1.2, 151)
- mid < 0.85: +7.6 ± 3.1 (209)
- rung ≤ 1.5 × prior mean: +12.8 ± 3.8 (104)
- rung > 1.5 × prior mean: +5.0 ± 1.9 (256)
- starters (prior minutes ≥ 28): +10.8 ± 2.1 (165)
- bench: +4.3 ± 3.1 (195)

VAC6 YES at mid ≥ 0.90: 95.6% vs 92.9 (68), the same as no-absence legs at 95.4% vs 92.4 (175).

**Mechanism (box scores, one row per player-game, prior 20 games):**

| Class | Player-games | Δ rebounds vs prior | Δ minutes | Δ on-floor chances / 36 | Δ conversion |
|---|---:|---:|---:|---:|---:|
| no absence | 537 | −0.09 | +0.04 | −0.41 | −0.3 pp |
| small absence | 254 | +0.30 | +1.81 | −1.65 | 0.0 pp |
| VAC6 | 215 | +0.11 | +2.44 | −2.48 | −0.3 pp |

Remaining players play longer, but the game around them produces fewer rebound chances per minute. One plausible cause is that the line-up without the big plays slower or concedes more offensive rebounds to the opponent; this is [H]. Their conversion does not rise, so the vacated rebounds are spread across teammates **and the opponent**. A price that hands the absent player's rebounds to teammates over-states their ceilings.

**Walk-forward (fit Dec 3–14, score Dec 15–25, shift shrunk n/(n+100)):**

| Rule (NO side) | Train n | Raw / shrunk shift | Test flagged n (games) | Brier gain | t |
|---|---:|---|---|---:|---:|
| VAC6 | 173 | +9.1 / +5.8 pp | 187 (20) | +4.95e-4 | 1.00 |
| big5 × F/C | 75 | +12.2 / +5.2 | 83 (18) | +2.47e-4 | 0.87 |
| KMOVE2 | 115 | +5.2 / +2.8 | 191 (53) | +7.56e-4 | 3.17 |

### 4.4 Live in-game state at halftime (`pq_2026_27` × `j1`) [M]

YES floors, by rebounds still needed at the half:

| Need | n | hit | pre-game mid | 3+ first-half fouls: n · hit |
|---|---:|---:|---:|---|
| cleared | 572 | 100.0 | 84.6 | 40 · 100 |
| 1 | 275 | 80.4 | 80.9 | 14 · 71.4 |
| 2 | 197 | 58.9 | 79.9 | 17 · 47.1 |
| 3–4 | 113 | 49.6 | 76.3 | 10 · 30.0 |
| 5+ | 40 | 40.0 | 73.6 | 4 · 50.0 |

NO ceilings, by headroom left at the half (`k − h1`):

| Headroom | ≤ 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7+ |
|---|---|---|---|---|---|---|---|---|
| n | 30 | 37 | 93 | 183 | 302 | 308 | 309 | 460 |
| hit % | 0 | 16.2 | 51.6 | 72.7 | 82.5 | 90.3 | 94.2 | 94.6 |

Poisson live re-price on every unsettled leg (n 2,317):

| Rated | 50–60 | 60–70 | 70–80 | 80–90 | 90+ |
|---|---|---|---|---|---|
| n | 116 | 128 | 238 | 400 | 1,187 |
| rated % | 55.7 | 65.3 | 75.6 | 85.6 | 96.9 |
| hit % | 47.4 | 75.8 | 67.2 | 83.0 | 95.3 |

At 95%+ the model rated 98.4% and legs hit 97.4% (874). Brier is 0.1148. The pre-game mid scores 0.1528, but that is not a fair comparison, because halftime Kalshi quotes are not on disk.

**Reading.**
- A floor needing one rebound with 24 minutes left is an 80% leg. With 3+ fouls it is about 71%. That matches CLA-124's finding that no live YES player floor reaches 99% [C].
- Live adds of rebound floors are never anchor-grade.
- The NO headroom table is a live **audit** of the ceilings already banned on Kalshi. With 7+ headroom at the half, about 1 NO in 19 still busts.

---

## 5. Impact on winning each leg, by priority

| Priority | What changes | Evidence |
|---|---|---|
| **Protected star floors (*PROT YES)** | Nothing new. Keep the 96c+ *PROT ask, cushion ≥ 3 for anchors, one leg per player, and switch player rather than tighten a rung. Add the G0 staleness holds so a floor is never placed on a quote older than 15 min, within 20 min of rotation news, or on features more than 2 days stale | §4.1 to §4.3 YES null. CLA-323 / 417 [C] |
| **Right-tail breakouts (YES high rungs)** | Shadow veto `SHADOW_VETO_BREAKOUT_VAC6`: under VAC6, do not add a teammate's rung ≥ 1.5 × `xreb` YES as a "big man out" breakout. The NO complement shows those rungs over-priced by about 7 pp | §4.3 mechanism and NO cells; WF t 1.0, so shadow only |
| **Independent extreme tail-total / spread boosters** | None derived. Rebound conversion has no game-total link here, and NBA game-line steam passes through one for one (CLA-113) [C]. Keep the existing tail-total NO lead | §4.2 |
| **Dabble 16-leg accuracy** | Rebound Less legs: inverse cushion ≥ 3 (CLA-323 R9: 99.0%) stays the gate. Among qualifying Less legs, prefer `VAC6`, `FAV10` or `KMOVE2` legs as tie-breakers, logged in shadow until the forward test passes. Slip stays exactly 16 legs, at most one rebound leg per player | §4.1 to §4.3; R9 [C] |
| **Combo multiplier efficiency** | Do not pay up for "teammate of an absent big" YES floors. They are fairly priced (+0.8 ± 2.1). Tie-break among equal-mid anchors by staleness, not by news | §4.3 |
| **Pre-bet audit** | Add G0 fields to the immutable pre-bet snapshot: `news_age_min`, `q_age_min`, `q_width`, `box_age_days`, `model_age_min`, `vac_reb` | §6 |
| **Post-mortem audit** | Add tags `NEWS_AFTER_PLACEMENT`, `STALE_QUOTE`, `STALE_FEATURES`, `VAC6`, plus `p_live` at the half. A miss with `p_live ≥ 0.9` at the half is a second-half `CONVERSION_DRAW` (CLA-417 taxonomy) | §4.4 |

---

## 6. Integration spec: timing, staleness, gates

### 6.1 Timeline (all PT, NBA slate)

| Time | Action |
|---|---|
| T-6h | Snapshot Kalshi mids for every candidate (`mid_t6h`). Snapshot statuses. Check that `box_age_days ≤ 2`; otherwise mark the slate `HOLD_FEATURES_STALE` (the CLA-417 Dec 26 failure) |
| T-6h → T-90 | Poll ESPN injuries and the official report every 5 min. Poll Odds API featured lines (spread, total) every 5 min within the paid allowance. Record `book_last_update` and treat any line older than 10 min as stale [P][U] |
| Any status change of a rotation player (prior-10 minutes ≥ 20) on either team | `HOLD_NEWS_FRESH` on every rebound leg in that game for 20 min (Kalshi reprices 10–20 min after the stamp; CLA-114 [C]). Then re-quote and re-book at the new mid. **Do not shift probabilities** |
| T-90 → placement | Kalshi GET every 5 min. Placement requires `q_age ≤ 15 min` and `q_width ≤ 5c`. Book `p = mid_now` |
| Placement | Write the G0 fields and shadow tags into the pre-bet snapshot (never `--skip-audit`) |
| Live | Halftime `p_live` is written to the shadow ledger only. No live adds, no cash-out (locked OFF) |
| Post-game | Tag misses per §5 |

### 6.2 Gate pseudocode (shadow; port in `CLA-602_scripts/cla602_reb_live_gate.py`)

```
for leg in rebound_candidates:
    G0  if news_age_min < 20            -> HOLD (re-verify identity, re-quote)
        if q_age_min > 15 or q_width > 0.05 -> HOLD
        if box_age_days > 2             -> HOLD (features stale)
        if model_age_min > 90 and tip - now < 2h -> book at mid only
    G1  p_book = mid_now
        if side == YES and *PROT and ask < 0.96 -> VETO
        anchor = side == YES and xreb / k >= 3.0
        if side == NO                    -> Kalshi ticket ineligible (standing order); Dabble Less only
        if anchor rung capped            -> switch player, never a tighter rung
    G2  if vac_reb >= 6:
            tag VAC6
            if side == YES and k >= 1.5 * xreb -> SHADOW_VETO_BREAKOUT_VAC6
            if side == NO                    -> SHADOW_LESS_LEAD_VAC6
    G3  if |kmove| >= 0.02: tag KMOVE2; if side == NO -> SHADOW_LESS_LEAD_KMOVE
    G4  if team_spread_close <= -10 and side == NO -> SHADOW_LESS_LEAD_FAV10
    LIVE p_live = Poisson tail(need, xreb * rem_frac * (0.8 if 3+ PF at half)) -> monitor only
```

No gate changes `p_book` on any leg. The shadow tags only record what a promoted rule would have done.

---

## 7. Shadow output schema `cla602.reb.live.v1` (one JSONL row per leg per evaluation)

| Field | Type | Notes |
|---|---|---|
| `schema`, `eval_utc` | str | |
| `ticker`, `side`, `k`, `player_id`, `game_id` | str/int | |
| `ask`, `p_book` | float | `p_book = mid_now` |
| `xreb`, `conv20`, `cushion`, `anchor` | float/bool | CLA-323 definitions |
| `vac_n`, `vac_reb`, `vac6`, `news_age_min` | int/float/bool | |
| `q_age_min`, `q_width`, `mid_now`, `mid_t6h`, `kmove` | float | |
| `team_spread_close` | float | negative = favoured |
| `box_age_days`, `model_age_min` | float | |
| `live`, `reb_now`, `pf_now`, `need`, `lam_rem`, `p_live` | | live rows only |
| `flags` | list[str] | `HOLD_*`, `VETO_PROT_UNDER_96C`, `KALSHI_NO_CEILING_BANNED`, `VAC6`, `KMOVE2`, `SHADOW_*`, `LIVE_MONITOR_ONLY` |
| `action` | str | `PASS` / `HOLD` / `VETO`. Shadow only, never wired to the placer |
| graded later | `hit`, `actual` | appended by the post-mortem job, never read before settlement |

The writer appends under `research/` only and refuses any other path.

---

## 8. Promotion criteria

1. **Pre-registration.** Freeze the thresholds in §6 (VAC6 = 6.0 rebounds, prior-10 minutes ≥ 20, rung ≥ 1.5 × `xreb`, KMOVE 2c, FAV10 −10) before any forward data is opened. The Dec 27+ games stay sealed as the untouched holdout. Forward data starts only from slates opened after Blaine approves the shadow run.
2. **Forward test, per rule.** At least 30 flagged game clusters and 150 flagged legs. Brier gain of the shifted price over `mid_now` with game-clustered **t ≥ 3.0**. Calibration of flagged legs within ±2 pp after the shift. Positive gain in each half of the forward window.
3. **Priced test.** The test runs against the Kalshi mid at placement time (or Dabble's implied price), not against the model.
4. **Mechanism check.** For VAC6, Δ on-floor chances per 36 must stay ≤ 0 and Δ conversion ≤ +1 pp on forward box scores. If redistribution starts appearing, the rule dies.
5. **Scope of any promotion.** VAC6 / KMOVE2 / FAV10 can only ever (a) veto YES right-tail breakouts on Kalshi and (b) rank Dabble Less legs. They never add a Kalshi NO ceiling while the standing order stands, and never raise a YES floor's probability.
6. **Staleness holds (G0)** are operational controls, not probability changes. Even so they go to Blaine before any wiring, because they would block placements.

---

## 9. Multiple-testing ledger (this brief)

| Family | Looks |
|---|---:|
| Kalshi move buckets + robustness | 22 |
| Game-line cells | 18 |
| Absence cells + splits | 37 |
| Mechanism classes (descriptive) | 3 |
| Live tables + Poisson calibration | 3 |
| Walk-forward tests | 3 |
| **Total** | **≈ 86, rounded up to 100 for Bonferroni** |

The two-sided Bonferroni bar at α 0.05 over 100 looks is |z| > 3.48.
- VAC6 NO (z 4.0) and its 85c+ sub-cell pass. The sub-cell is not independent of VAC6.
- NO up 2c+ (3.41), FAV10 NO (3.4) and big5 × F/C NO (3.3) fall just short.
- The KMOVE2 walk-forward t 3.17 used test months already pooled into §4.1, so it is not a clean confirmation.
- No YES-side cell comes within reach of the bar.

---

## 10. Limitations

- Only one season-month (Dec 3–25, 109 games) has graded legs with quote time series, and the VAC6 cells rest on 37 games.
- No sharp-book rebound prop history at 5-minute resolution, and no halftime Kalshi quotes, are on disk. The sharp arm uses DraftKings game lines, and the live arm cannot be priced.
- The absence flag uses realised zero minutes to confirm the Out. The live flag will include some late scratches and returns (CLA-114: 28–33% of returners sit).
- *PROT legs (188) had no tracker time series in `ft.jsonl`. Every move and absence result is on the standard series. CLA-303 found the *PROT mid equals the standard mid [C], but that is not re-verified here.
- `mu0` is a prior mean, not the CLA-323 `xreb`. The breakout cut (rung ≥ 1.5 × prior mean) is a proxy.
- The Python port has not been run.

## 11. Sport scope

Rebound-chance conversion is an NBA tracking stat. NCAAB has rebound legs, but NCAAB is excluded from live tickets by standing order, and CLA-509 found the transfer null [C]. NFL, NHL, NCAAF and MLB have no rebound market. The staleness and news-hold gates in §6 are written sport-agnostically and have been measured only on NBA. No soccer, tennis or UFC data was touched.
