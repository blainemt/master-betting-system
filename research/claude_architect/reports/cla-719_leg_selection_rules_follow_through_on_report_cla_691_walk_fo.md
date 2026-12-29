# CLA-719: Leg-selection rules, follow-through on CLA-691 (walk-forward validation of CLA-647, "Live and Sharp-Market Integration"), pass 2

Research only. I placed no bets, sent no RFQs, opened no SQLite, parquet, `-wal` or `-shm` file, edited no production code, restarted nothing and made no git commit or push.
- Every graded row is on a game dated **before 2026-12-27**, so the holdout stays sealed.
- The only Dec 28 input is the 08:10 PT prewarm pool, which holds quotes only (no outcomes).

Run: December 28, 2026, from 08:12 PT, as a Claude Architect run. Every number comes from inline `jq` passes, and their bodies are in `CLA-719_scripts/README.md`. The prototype `cla719_leg_rules_shadow.py` was **not executed**: `python3 script.py` is refused in this runner.

## Executive summary

1. **New real-Kalshi evidence (T6/T8): 3,712 NCAAB spread legs in the booster band, 678 games.**
   - The tight mid is the leg probability for team spreads too: hit 0.942 against a mid of 0.937 (z 0.98).
   - Tighter rungs are **fairly priced**. The safest rung in a game's ladder hit 0.947 against 0.947, the second rung 0.922 against 0.922, and the third and later rungs 0.904 against 0.897.
   - So "switch players or games rather than tighten" is right, but the reason is the **mid drop of about 2.5 pp per step** (eight safest legs win 0.647; eight second rungs win 0.522), not mispricing.
2. **Big-favourite floors beat the Kalshi mid (S691-2 mirror, now on real quotes).**
   - YES "favourite of 15+ wins by k" hit 0.976 against 0.938 (+3.8 pp, z 3.7, 377 legs).
   - The effect **decays**: 153 of 153 in Dec 3–12, then 0.960 against 0.940 (z 1.24) in Dec 13–23.
   - It is also a YES-spread leg the placer cannot use (`fast_parlay_placer.py:360-363`), and NCAAB is excluded from live tickets.
   - Verdict: **watch only (S719-4)**. The usable mirror leg (NO "favourite wins by k" against 15+ favourites) ran −1.7 pp (z −1.0), so it gets a review flag, not a veto.
3. **Horizontal extension of S691-1 to NFL implied team totals (T9; 12,800 walk-forward events, 800 games, 2024–26).**
   - Team-total **YES floors hit 0.935 against the Normal's 0.911** (+2.35 pp, z 5.04, the same sign in all 3 seasons).
   - The 1999+ empirical map E still under-states them by 1.5 pp (z 3.24).
   - NO ceilings are calibrated to N (−0.45 pp).
   - This is lead **S719-1**, and it survives Bonferroni over the cumulative 305-look family.
   - Kalshi lists `KXNFLTEAMTOTAL` (NYG 4+ YES at a 0.975 mid in today's pool), so the forward test is feasible once the tracker logs it.
4. **Same-game coupling (T7, T10, NHL finals).**
   - **Independent:** total × spread pairs on real NCAAB Kalshi mids (|ρ| ≤ 0.053), NFL NO Over × spread floors, and NFL home × away team floors.
   - **Strongly coupled:**
     - Same-team stacks: NFL team floor × spread floor φ 0.41; favourite ML × its team floor φ 0.30.
     - The NHL triple that recurs in today's pool (team NO 6 + team spread NO 3 + opponent YES 2) hits jointly 0.690 against 0.582 under independence.
   - **Negatively coupled:** spread NO on team X with team-total YES or ML YES on X (NHL φ −0.55; NFL ML × "not cover big" φ −0.15). The misses are mutually exclusive, so the cost is exactly m1·m2.
5. **New rules (`cla719.legrules.v1`, shadow).**
   - Price every leg at the mid.
   - Veto negatively coupled same-team pairs when (1 − mid₁)(1 − mid₂) ≥ 0.003.
   - Treat an aligned same-game stack as one exposure unit, at most 3 legs per game per ticket, and keep any one game in at most half the wave's tickets.
   - Drop the placer's `model_p − ask ≥ 0.05` shared-leg exemption (`fast_parlay_placer.py:82`) and rank by mid, not ask (`:424`).
   - The full spec, pseudocode, schema and promotion criteria are in sections 5–8.
6. **Worked example on today's pool (08:10 PT, 235 legs).**
   - The rules veto 131 `*PROT` YES legs priced under 96c, 12 negative-pair legs, and send 24 wide quotes to re-quote.
   - The **58 legs that pass (24 games) multiply to only 84.8x fair**, so 100x–1000x rungs cannot be built today without legs from cells already known to hit below their mid.
   - That is a decision for Blaine (section 6.3).
   - **Promotions: 0. The December 27 research-only hold stays in force.**

---

## 1. What CLA-691 left open and what this pass adds

| CLA-691 open item | This pass | Status |
|---|---|---|
| Is the mid calibrated beyond NCAAB **totals** on real Kalshi team markets? | T6: 6,261 NCAAB **spread** legs from the forward tracker (CLA-635 extract), joined to the DK close and finals | **Done.** Mid calibrated, pooled +0.5 pp, z 0.98 |
| S691-2 (big-favourite floors) had no Kalshi quotes to test | T6 big-favourite cells on real Kalshi NCAAB spread mids | **Done.** +3.8 pp, z 3.7, but decaying and unusable live; watch only |
| "If a safer rung is capped, switch games rather than tighten": the evidence was for player ceilings (CLA-305/306), not team ladders | T8: rung rank within each real Kalshi team ladder | **Done.** Tighter rungs are fair; the cost is the mid drop |
| Independence requirements for boosters | T7 (Kalshi NCAAB), T10 (NFL), NHL exact finals | **Done** (section 3.5) |
| S691-1 horizontal: other floor markets | T9: NFL implied team totals | **Done.** New lead S719-1 |
| Real NFL and NHL Kalshi total ladders with outcomes | The tracker logs no NBA, NHL, NFL or NCAAF team markets. I checked the series counts in `research/forward_tracker/log.jsonl`: only `KXNCAAMB*` team series and player props appear | **Still not done** (section 9) |
| Leg-selection rules for 100x–1000x and Dabble 16 | Sections 5–7, plus a shadow run on today's pool | **Done** (shadow) |

## 2. Data and design

- **T6, T7 and T8 (real Kalshi NCAAB).**
  - Source: `CLA-635_scripts/st635.jsonl`, the forward-tracker legs with F/H/L side mids, widths and outcome `y`, Dec 3–23. Joined to `CLA-044_scripts/analysis_2027.jsonl` (DK close, `sp_fav`, `fav`, finals) on the ESPN id.
  - Spread rung `TEAMk` means "TEAM wins by k or more". The team is matched to the away or home side by the event-code prefix or suffix.
  - The rung parse reproduces the stored outcome on **7,246 of 7,246 totals and 6,186 of 6,261 spreads** (98.8%). The 75 mismatched spreads are dropped.
  - Band: L mid ≥ 0.85, L width ≤ 5c (as in CLA-643 and CLA-691).
  - z is game-clustered. Near-all-hit cells also get an exact binomial tail.
- **T9 (NFL team totals).**
  - The implied home total is `(close total + home expected margin)/2`, and the away total is the difference.
  - The residual is `score − implied`.
  - Walk-forward by (season, week), training on every team row before the week's first game from 1999 on: about 13,400–15,000 rows, σ 9.41–9.44.
  - Strikes are half-points at implied ± kσ, k ∈ {1, 1.25, 1.5, 2}.
  - Arms: N (fixed-SD Normal), E (tie-safe empirical count) and EB (E on big-favourite rows).
  - z is date-clustered.
- **T10 (NFL coupling).**
  - Events from T9 and the CLA-691 `t4_nfl_events.jsonl`, keyed by game and k.
  - ρ is computed on `y − E` residuals; φ on hit indicators.
  - The favourite ML is the realised win indicator, because no ML prices are on disk.
- **NHL triple.** `CLA-084_scripts/g_hist.jsonl` and `g_2026.jsonl` exact finals give 7,890 team-rows, 2023-24 to Dec 26, 2026. Unconditional frequencies.
- **Shadow pool.** `data/prewarm_pool/latest_pool.json` (generated 08:10 PT, quotes only), with `mid = (side_ask + side_bid)/2`.

## 3. Results

### 3.1 T6: real Kalshi NCAAB spread legs, booster band (3,712 legs, 678 games, 19 dates)

| Leg type (Kalshi form) | Favourite size | Legs | Games | Hit | Mid | hit − mid | z | Exact binomial tail |
|---|---|---|---|---|---|---|---|---|
| **fav floor** (YES fav by k; not placeable) | 15+ | 377 | 166 | **0.976** | 0.938 | **+3.8 pp** | **3.70** | 0.0005 |
| fav floor | 10–15 | 15 | 15 | 0.800 | 0.866 | −6.6 pp | −0.64 | 0.32 |
| fav floor | all | 392 | 181 | 0.969 | 0.936 | +3.4 pp | 3.19 | 0.0021 |
| dog cover NO (NO fav by k) | <5 | 619 | 236 | 0.956 | 0.936 | +2.0 pp | 1.83 | 0.020 |
| dog cover NO | 5–10 | 477 | 164 | 0.916 | 0.936 | −2.0 pp | −1.06 | 0.053 |
| dog cover NO | 10–15 | 251 | 83 | 0.976 | 0.939 | +3.7 pp | 3.02 | 0.0052 |
| dog cover NO | 15+ | 561 | 177 | 0.918 | 0.935 | −1.7 pp | −1.01 | 0.065 |
| dog cover NO | all | 1,908 | 660 | 0.938 | 0.936 | +0.2 pp | 0.20 | 0.41 |
| fav not blown (NO dog by k) | all | 1,412 | 547 | 0.940 | 0.938 | +0.2 pp | 0.19 | 0.43 |
| **All spread legs** | all | **3,712** | 678 | **0.942** | **0.937** | **+0.5 pp** | 0.98 | 0.11 |

Split of the 15+ cells:

| Leg type | Cell | Legs | Hit | Mid | z | Mean cushion (pts) |
|---|---|---|---|---|---|---|
| fav floor | Dec 3–12 | 153 | **1.000** | 0.936 | (all hit) | 19.0 |
| fav floor | Dec 13–23 | 224 | 0.960 | 0.940 | 1.24 | 19.4 |
| fav floor | mid 85–90 | 60 | 0.967 | 0.872 | 3.61 | 13.5 |
| fav floor | mid 90–95 | 129 | 0.961 | 0.925 | 2.10 | 17.0 |
| fav floor | mid 95+ | 188 | 0.989 | 0.969 | 2.59 | 22.6 |
| dog cover NO | Dec 3–12 / Dec 13–23 | 250 / 311 | 0.920 / 0.916 | 0.934 / 0.936 | −0.53 / −0.89 | 20 |
| dog cover NO | mid 90–95 | 189 | 0.873 | 0.923 | −1.78 | 18.7 |

On the DK close, favourites of 15–20 had a mean cover residual of +0.29 in December (n 62) and favourites of 20+ had +1.47 (n 192). So the Kalshi cell is a **pricing** gap on that ladder in early December, not a large mean shift, and half of it is gone in the second half of the month.

Reading:
- The mid is the leg probability on the legs the placer can use (NO spreads): +0.2 pp on both NO types.
- The one large cell is a YES-spread form that `fast_parlay_placer.py:360-363` refuses ("YES on spread/game-total market is not a supported YES leg"), in a sport excluded from live tickets.
- It is cross-sport support for S691-2's direction (big favourites run up the score), but it is decaying. It gets **no promotion path while YES spreads stay unsupported**.

### 3.2 T8: rung rank inside a game's real Kalshi ladder (NCAAB totals and spreads)

| Rank in ladder (by L mid) | Market | Legs | Games | Hit | Mid | hit − mid (z) | Brier |
|---|---|---|---|---|---|---|---|
| r1 (safest in band) | all | 2,667 | 687 | 0.947 | 0.947 | 0.0 pp (0.07) | 0.0485 |
| r2 | all | 2,369 | 665 | 0.922 | 0.922 | 0.0 pp (0.09) | 0.0696 |
| r3+ | all | 2,320 | 620 | 0.904 | 0.897 | +0.7 pp (0.94) | 0.0860 |
| r1 / r2 / r3+ | spread | 1,388 / 1,220 / 1,104 | | 0.968 / 0.939 / 0.911 | 0.963 / 0.937 / 0.903 | +0.5 / +0.2 / +0.8 | |
| r1 / r2 / r3+ | total | 1,279 / 1,149 / 1,216 | | 0.924 / 0.904 / 0.897 | 0.929 / 0.906 / 0.890 | −0.5 / −0.2 / +0.7 | |

On team ladders, a tighter rung is **not** a trap. It is priced at its own lower mid. The cost of moving down one rung is about 2.5 pp of leg hit probability, and that cost compounds:

| 8-leg ticket | P(all hit) | Fair multiple |
|---|---|---|
| All r1 (0.947) | 0.647 | 1.55x |
| All r2 (0.922) | 0.522 | 1.91x |

Switching to another game's r1 keeps the 0.947 and is independent (section 3.5). That matches the standing rule.

This differs from player ceilings, where CLA-305 found the safest rung +14.6 pp better. That result stands for player legs; team ladders are fair.

### 3.3 T9: NFL implied team totals, walk-forward 2024–26 (new lead S719-1)

| Leg | Cell | Events | Games | Hit | N | E | hit − N (z) | hit − E (z) | ΔBrier E − N (z) |
|---|---|---|---|---|---|---|---|---|---|
| **Team-total YES floor** | all | 6,400 | 800 | **0.935** | 0.911 | 0.919 | **+2.35 pp (5.04)** | +1.51 pp (3.24) | −0.00030 (−4.33) |
| YES floor | N ≥ 0.90 | 3,435 | 800 | 0.971 | 0.952 | 0.961 | +1.96 pp (5.73) | +0.97 pp (2.84) | −0.00028 (−4.30) |
| YES floor | 2024 / 2025 / 2026 | 2,280 / 2,280 / 1,840 | | 0.940 / 0.927 / 0.938 | 0.911 | 0.919 / 0.919 / 0.920 | +2.9 (3.63) / +1.6 (2.37) / +2.6 (2.72) | | |
| YES floor | favourite of 7+ / underdog of 7+ / middle | 828 / 828 / 4,744 | | 0.940 / 0.925 / 0.935 | 0.911 | 0.920 | +2.8 (2.34) / +1.4 (1.17) / +2.4 (4.37) | | |
| Team-total NO ceiling | all | 6,400 | 800 | 0.907 | 0.911 | 0.898 | −0.45 pp (−0.77) | +0.83 pp (1.41) | +0.00005 (0.32) |
| NO ceiling | N ≥ 0.90 | 3,481 | 800 | 0.945 | 0.951 | 0.938 | −0.60 pp (−1.30) | +0.76 pp (1.65) | +0.00001 (0.11) |

Reading:
- NFL team scoring has a **thin left tail**: teams rarely collapse far below their implied total, and that is truer in 2024–26 than in 1999–2023. E, which is trained mostly on the earlier era, still under-states it by 1.5 pp.
- The right tail is close to Normal. A team-total NO ceiling is priced fairly by N and slightly too safe under E.
- This is the game-total S691-1 result reproduced on a second market. Any slip or booster model that prices NFL team-total floors with a fixed-SD Normal under-rates them by about 2.3 pp per leg.
- **Rule:** `p_leg` stays the Kalshi or Dabble mid. A model is used only to **rank** or flag (S719-1: Kalshi NFL team-total YES mid at least 2 pp below the recent-era empirical map → REVIEW). No model may raise `p_leg`.

### 3.4 Same-game coupling on real Kalshi mids (T7, NCAAB booster band)

| Pair (same game) | Pairs | Games | ρ (residual vs mid) | z (game-clustered) | Joint hit / product of mids | Joint miss / independent |
|---|---|---|---|---|---|---|
| total NO × dog cover NO | 5,332 | 613 | −0.006 | −0.20 | 0.863 / 0.851 | 0.004 / 0.006 |
| total NO × fav floor | 1,085 | 172 | −0.053 | −1.35 | 0.885 / 0.849 | 0.000 / 0.006 |
| total NO × fav not blown | 3,986 | 505 | −0.011 | −0.37 | 0.861 / 0.853 | 0.004 / 0.006 |
| total YES × dog cover NO | 5,351 | 638 | −0.003 | −0.11 | 0.840 / 0.852 | 0.006 / 0.006 |
| total YES × fav floor | 1,155 | 178 | +0.050 | 0.77 | 0.892 / 0.854 | 0.004 / 0.006 |
| total YES × fav not blown | 3,895 | 525 | −0.052 | −2.28 | 0.834 / 0.855 | 0.003 / 0.005 |

On real quotes, a booster-band game total and a booster-band spread from the same game are **independent conditional on their mids**. This matches the CLA-104 and CLA-348 findings for player legs.

### 3.5 Same-game coupling in the NFL and NHL (T10 and exact finals)

| Pair (same game, same k) | n | Coupling | Joint miss / independent | Joint hit / independent | Type |
|---|---|---|---|---|---|
| NFL home team floor × away team floor | 3,200 | ρ 0.006 | 0.007 / 0.004 | 0.876 / 0.848 (E product) | independent |
| NFL total NO Over × fav or dog spread floor | 4,000 | ρ −0.018 / −0.008 | 0.002 / 0.002; 0.004 / 0.003 | | independent |
| NFL total NO Over × either team's YES floor | 2,400 | φ −0.06 | 0.000 / 0.003 | 0.882 / 0.885 | ≈ independent (misses exclusive) |
| NFL fav ML × total NO Over | 4,000 | φ 0.028 | 0.022 / 0.019 | 0.641 / 0.638 | independent |
| NFL home team NO ceiling × away team NO ceiling | 3,200 | ρ 0.106 | **0.020 / 0.009** | | positive (shootouts) |
| NFL game-total YES floor × team-total YES floor | 2,400 | ρ 0.41 | **0.018 / 0.002** | | nested |
| NFL team floor × same team's spread floor | 2,400 | φ 0.41 (fav), 0.32 (dog) | 0.021 / 0.002 | 0.926 / 0.907 | **aligned stack** |
| NFL fav ML × fav team floor | 3,200 | φ 0.295 | 0.053 / 0.020 | 0.669 / 0.636 | **aligned stack** |
| NFL fav spread floor × dog spread floor | 4,000 | ρ −0.069 | 0.000 / 0.002 | | negative (exclusive) |
| **NFL fav ML × NO "fav wins by k"** | 4,000 | **φ −0.152** | 0.000 / 0.015 | **0.632 / 0.646** | **negative (exclusive)** |
| NHL team NO 6 × same team spread NO 3 | 7,890 | φ 0.463 | | | aligned |
| NHL team spread NO 3 × opponent YES 2 | 7,890 | φ 0.428 | | | aligned |
| NHL team NO 6 × opponent YES 2 | 7,890 | φ −0.041 | | | ≈ independent |
| **NHL triple** (A < 6, A − O < 3, O ≥ 2) | 7,890 | | any miss 0.310 / 0.418 | **0.690 / 0.582 (×1.185)** | **aligned stack** |
| **NHL spread NO 3 on A × A YES 4** | 7,890 | **φ −0.553** | | **0.203 / 0.311** | **negative** |

What this means for a single parlay ticket:
- Any one miss kills the ticket, so **aligned (positively coupled) legs raise P(ticket)** above the product of their probabilities. Negatively coupled legs lower it.
- For a negatively coupled pair whose misses are mutually exclusive, the loss against independence is **exactly (1 − p₁)(1 − p₂)**. That is cheap for two 97c legs (0.1 pp) and expensive for 85c legs (2–3 pp).
- An aligned stack's benefit depends on whether the RFQ maker prices the correlation. CLA-268 found that same-game legs cost price, not accuracy. Without RFQ data I cannot tell whether today's makers charge the full +18.5% joint lift on the NHL triple, so it is treated as neutral for hit rate.
- An aligned stack is also a **concentration risk across a wave**: one blowout kills every ticket that holds that stack.

## 4. Gaps found in the current placer (read-only audit; line numbers as of 08:2x PT Dec 28)

| Ref | Current behaviour | Evidence | Shadow recommendation |
|---|---|---|---|
| `research/live_snipe/fast_parlay_placer.py:406-448` (`dedupe_conflicts`) | Caps only NO team legs: 1 total or team-total NO per game, 1 spread NO per team. YES team totals and ML YES are never checked against same-team spread NOs | Negative pairs cost (1 − p₁)(1 − p₂); there are 12 such legs at ≥ 0.3 pp cost in today's pool | **G1:** add the negative-pair veto (rule R4) |
| `fast_parlay_placer.py:82`, `:962` (`SHARED_LEG_EDGE = 0.05`) | A leg may enter more than 2 tickets if `model_p − side_ask ≥ 0.05` | CLA-691 T3: "model over mid" is not evidence (77 winners for 1 loser when used as a veto; a pooled +0.9 pp in the other direction). CLA-682: every recalibrator loses to the mid | **G2:** no exemption; the shared-leg cap of 2 applies to every leg |
| `fast_parlay_placer.py:424` (`safest` = highest `side_ask`) | Ranks and dedupes by ask | The ask overstates the probability as width grows (price-anchor sub-index); the mid is the calibrated anchor (T6, T8) | **G3:** rank by tight mid, and re-quote when the width exceeds 5c |
| `fast_parlay_placer.py:77` (`TAIL_TOTAL_MIN_LINE`) | NHL 9.5, NBA 255.5, NFL 58.5 game-total NO | Unchanged by this pass | Keep |
| No per-game leg cap across a ticket or a wave | A wave can put the same aligned stack in every ticket | NHL triple: any-miss 0.31, fully shared | **G4:** at most 3 legs per game per ticket; a game in at most half the wave's tickets |

None of these were changed. All four go to Blaine for review.

## 5. Leg-selection rules `cla719.legrules.v1` (shadow; thresholds fixed before any forward look)

### 5.1 Feature definitions (at decision time `T_dec`, from data stamped before it)

| Feature | Definition |
|---|---|
| `sport` | Core 6 only. NCAAB legs are excluded from live tickets |
| `kind` | `prot_prop`, `team_total`, `game_total`, `spread`, `moneyline` (pool `kind`) |
| `team` | The last ticker segment without its trailing digits (`KXNHLSPREAD-…-CHI3` → `CHI`); null for props |
| `mid`, `width` | `(side_ask + side_bid)/2` and `side_ask − side_bid` at the quote time |
| `p_leg` | **= `mid`**, never replaced by a model number |
| `neg_partners` | Legs in the same game on the same team X forming (spread NO X) with (team-total YES X or ML YES X) |
| `neg_cost` | `max over partners of (1 − mid)(1 − mid_partner)` |
| `aligned_stack` | Same game, same team X: (team-total NO X) with (spread NO X); plus any (fav ML, fav team-total YES, NO "dog by k") or (team NO, team spread NO, opponent YES) set |
| `ladder_key` | (game, kind, side, team or player); `rank` = position by mid inside the ladder |
| `flag_s719_1` | NFL team-total YES leg whose mid is at least 2 pp below the recent-era empirical map (REVIEW) |
| `flag_bigfav_no` | Spread NO "favourite wins by k" against a favourite of 10+ (NFL/NCAAF) or 15+ (NBA) (REVIEW) |

### 5.2 Rules

| Id | Rule | Threshold | Evidence |
|---|---|---|---|
| R0 | Scope | Core 6; no NCAAB on live tickets; never soccer, tennis or UFC | Standing orders |
| R1 | Price anchor | `p_leg = mid`; width over 5c → REQUOTE, never priced off the ask | T6, T8, CLA-691 T3 |
| R2 | Protected props | YES props must be `*PROT`, designated protected, with **mid ≥ 0.96**; no player NO ceilings | CLA-276/296 (−6 pp under 96c); standing orders |
| R3 | Team-market band | Team legs need mid ≥ 0.85 and width ≤ 5c; game-total NO only at the BP-88 extreme lines | T6, T8, `fast_parlay_placer.py:77` |
| R4 | **Negative-pair veto** | Same team, same game: (spread NO X) with (team-total YES X or ML YES X) is vetoed if `neg_cost ≥ 0.003`. Keep the higher-mid leg and replace the other from **another game** | Section 3.5 (φ −0.55 NHL, −0.15 NFL; cost exactly m₁m₂) |
| R5 | Aligned stacks | Allowed, but counted as **one exposure unit**. At most 3 legs per game per ticket, including props | Section 3.5 (NHL triple ×1.185 joint; makers likely price it) |
| R6 | Wave exposure | A leg sits in at most 2 tickets, with **no model-edge exemption**. A game sits in at most ⌊N_tickets/2⌋ tickets of a wave (2 of 4 for a 100/250/500/1000 ladder) | G2, G4 |
| R7 | Rung choice | Take the **safest in-band rung** of each ladder. If it is at its exposure cap, switch to another game's or player's safest rung; never step down the same ladder | T8 (tightening costs about 2.5 pp; cross-game legs are independent) |
| R8 | No model-vs-mid veto or uplift | Disagreement is logged (`info_gap`), never acted on | CLA-691 T3, CLA-682 |
| R9 | NFL floor models | A builder that needs a model number for NFL team or game total floors uses the empirical map (recent-weighted), never a fixed-SD Normal; ranking only | T9, CLA-691 T4 |
| R10 | Review flags | `flag_s719_1`, `flag_bigfav_no` and S647-1 (MLB/NHL/NFL only) → REVIEW; they never add or remove a leg | T6, T9, CLA-691 |
| R11 | Live and in-play | Pregame only. Freshness, news and book-age gates come from CLA-643/647 | CLA-641/643/647 |
| R12 | Audit | Immutable pre-bet snapshot with these fields (section 8). Never `--skip-audit` | Standing orders |

### 5.3 Pseudocode (implemented in `CLA-719_scripts/cla719_leg_rules_shadow.py`, not executed)

```
for leg in pool:
    mid, width = (ask+bid)/2, ask-bid
    p_leg = mid
    if sport not in CORE6 or sport == NCAAB:            decision = VETO
    elif width > 0.05:                                  decision = REQUOTE
    elif kind == prot_prop and (not protected or mid < 0.96): decision = VETO_PROT
    elif neg_cost(leg) >= 0.003:                        decision = VETO_NEG_PAIR   # keep higher-mid partner
    elif kind != prot_prop and mid < 0.85:              decision = INFO_BELOW_BAND
    elif aligned_stack(leg):                            decision = PASS_STACK_UNIT
    else:                                               decision = PASS
build each rung low->high:
    best[ladder] = safest PASS leg not yet in 2 tickets   # capped -> skip ladder, do NOT tighten
    add legs by mid desc, skipping: game already has 3 legs in ticket;
        new game already in floor(N/2) tickets of the wave; any neg pair with cost >= 0.003
    stop at the first leg count whose product of mids reaches the rung multiple
    if the PASS set cannot reach the multiple: report target_met = false (do not fill with vetoed cells)
```

## 6. Worked examples (today's 08:10 PT pool, quotes only)

### 6.1 Shadow verdicts, all 235 legs (`shadow_cla719_pool_20261228_0810.jsonl`)

| Decision | Count | Detail |
|---|---|---|
| VETO_PROT_LT96 | 131 | `*PROT` YES legs with mid < 0.96 (of 146 props) |
| REQUOTE | 24 | 10 props and 14 team totals with width > 5c |
| VETO_NEG_PAIR | 12 | 8 spread NO, 3 team-total YES, 1 ML YES |
| INFO_BELOW_BAND | 10 | Team legs with mid < 0.85 |
| PASS_NEG_PAIR_CHEAP | 11 | Negative pair, but cost < 0.3 pp |
| PASS_STACK_UNIT | 26 | Aligned NO stacks (mostly NHL team NO 6 + spread NO 3) |
| PASS | 21 | 5 props, 1 game-total NO (NFL 71), 6 spreads, 9 team totals |

### 6.2 Pair decisions

- **ECU at SCAR (NCAAF).**
  - SCAR ML YES (mid 0.825) and NO "SCAR by 36" (mid 0.930): the misses are exclusive (a SCAR loss or a 36+ win). Cost = 0.175 × 0.070 = **0.0122 → veto**. Keep NO SCAR 36 (higher mid). Replace the ML with an independent leg from another game.
  - SCAR team total 10+ YES (0.970) with NO SCAR 36: cost 0.030 × 0.070 = 0.0021 → cheap, so pass.
- **CLE at BOS (NBA).** NO "BOS by 36" (0.965) with BOS 99+ YES (0.945): cost 0.0019, so pass. Both may sit on one ticket.
- **NJ at UTA (NHL).** NO "NJ by 3" (0.795, below band) with NJ 2+ YES (0.840, width 6c): cost 0.0328 → veto the pair. Neither leg is in band anyway.
- **VGK at CHI (NHL), aligned triple.**
  - CHI NO 6 (0.925, width 7c → REQUOTE), NO "CHI by 3" (0.885) and VGK 2+ YES (0.870, width 6c → REQUOTE).
  - Only the spread leg is usable now. If both re-quote tight, the three legs form one stack unit (product 0.712; the NHL base-rate joint lift is about 1.18x). They take 3 of the ticket's per-game slots and may sit in at most 2 of the wave's 4 tickets.

### 6.3 Ladder feasibility (Kalshi 100x / 250x / 500x / 1000x)

The 58 legs that pass (24 games, mean mid 0.927), ordered by mid:

| Legs taken | Fair multiple (1/∏ mid) |
|---|---|
| 10 | 1.34x |
| 20 | 1.97x |
| 30 | 3.39x |
| 40 | 7.81x |
| **58 (all)** | **84.8x** |

Leg counts needed for each rung at a constant mid:

| Constant mid | 100x | 250x | 500x | 1000x |
|---|---|---|---|---|
| 0.947 (r1) | 85 | 101 | 114 | 127 |
| 0.92 | 55 | 66 | 75 | 83 |
| 0.85 | 28 | 34 | 38 | 43 |

Under calibrated mids, P(ticket) ≈ 1/M whatever the composition. Leg selection can only help by:
- avoiding cells that hit **below** their mid: `*PROT` under 96c, NCAAB, unprotected YES (the follow-through sub-index), negative pairs and wide quotes;
- using cells that hit **above** it: none promotable today;
- spreading misses across independent games, which lowers wave variance.

**Today's pool cannot reach 100x without vetoed cells.** That leaves two options, and both are Blaine's call:
- (a) Place lower posted multiples (the placer already reports `posted_target_met`).
- (b) Accept `*PROT` legs between 90c and 96c, at a measured cost of about −6 pp per leg against the ask (CLA-296).

I recommend (a). Filling a 1000x rung with sub-96c protected props turns a 1/1000 ticket into a much worse one.

### 6.4 Dabble 16-leg slip

| 16 legs at | P(slip) |
|---|---|
| 0.95 | 0.440 |
| 0.947 | 0.418 |
| 0.935 (NFL team floor true hit) | 0.341 |
| 0.911 (same floors priced by Normal) | 0.225 |
| 0.922 (r2 rungs) | 0.273 |

Two consequences:
- A slip modeller that prices NFL team-total floors with a fixed-SD Normal under-rates a 16-floor slip by 0.341/0.225, a factor of 1.5. It will rank the wrong legs.
- Each one-rung tightening costs about 2.5 pp per leg, or about 35% of slip probability over 16 legs.

Rules:
- Exactly **16 legs**.
- At most **2 per game**.
- **No negative pairs at any cost.** Dabble pays per leg, so even a cheap negative pair is pure loss.
- Aligned pairs only if Dabble does not reprice same-game picks (unverified, so assume it does).
- Rank by tight mid or de-vigged price. Use the empirical map, never the Normal, for NFL floors.
- A vetoed leg is replaced by the next-safest leg **from a different game**. Never build a 15-leg slip.
- NHL slates wait for the goalie and injury report (about 2:30 PM PT).

## 7. Prototype and shadow-output schema

`CLA-719_scripts/cla719_leg_rules_shadow.py` (unexecuted) reads a pool JSON and writes one row per leg plus a plan row. The plan row holds the per-rung tickets with `target_met` and a 16-leg Dabble list, or null if 16 independent legs cannot be found.

Schema `cla719.legrules.v1`, one append-only row per candidate leg, joined at the immutable pre-bet snapshot:

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `"cla719.legrules.v1"` |
| `ticker`, `side`, `sport`, `kind`, `game_key`, `team`, `player` | str | Core 6 |
| `side_ask`, `side_bid`, `mid`, `width`, `quote_ts` | float/ISO | |
| `p_leg` | float | Always equals `mid` |
| `model_p` | float or null | Info only |
| `protected` | bool | Must be true for YES props |
| `neg_partners` | list[[ticker, cost]] | |
| `neg_cost_max` | float | |
| `aligned_stack` | bool | |
| `ladder_rank` | int | 1 = safest in band |
| `flag_s719_1`, `flag_bigfav_no`, `flag_s647_1` | bool | REVIEW only |
| `decision_shadow` | enum | `PASS`, `PASS_STACK_UNIT`, `PASS_NEG_PAIR_CHEAP`, `INFO_BELOW_BAND`, `VETO_NEG_PAIR`, `VETO_PROT_LT96`, `VETO_NOT_PROT`, `VETO_NCAAB_LIVE`, `REQUOTE` |
| `ticket_ids` | list | Tickets that hold the leg (at most 2) |
| `cla647_row_id`, `cla691_row_id` | str | Joins to the steam-tail and tail-shape rows |
| `outcome` | 0/1/null | Post-settlement join only |

Post-mortem use:
- Attribute a ticket miss to `neg_pair` only if the missed leg had `neg_cost_max ≥ 0.003`.
- Attribute it to `stack_blowout` if two or more legs of one aligned stack missed together.
- Report `model_p − mid` as information, never as a cause.

## 8. Promotion criteria (all required, then Blaine's yes)

1. **R4 (negative-pair veto) and R6 (no model-edge exemption).** These are construction rules, not probability claims.
   - Paper replay over Dec 1–26 placed tickets (`data/real_kalshi_combos.jsonl`, graded rows only): count tickets that held a pair with cost ≥ 0.003, and compare their leg-level miss rates against the mids.
   - Then 2 weeks of shadow logging after the holdout opens.
   - Promote if the vetoed pairs' realised joint-hit shortfall is at or above the predicted m₁m₂ (one-sided t ≥ 3.0, or the binomial equivalent) and no cell gets worse.
2. **S719-1 (NFL team-total floors).**
   - Requires a tracker logging change for `KXNFLTEAMTOTAL`, which is a production change that needs sign-off.
   - Then 150 or more forward quotes from at least 40 games: flagged legs must hit ≥ 2 pp above their mid, with a game-clustered t ≥ 3.0 after Holm across the 305-look family (CLA-647 + 691 + 719).
   - Realistically this is a September 2027 test, because only about 4 regular-season weeks and the playoffs remain.
3. **S719-4 (big-favourite floors).** No path while YES spreads are unsupported and the cell is decaying. Re-open only on 2027 real Kalshi NCAAF or NFL quotes with t ≥ 3.0.
4. **R5 (stack as one exposure unit).** Requires RFQ maker quotes for stacked against unstacked tickets, which research workers may not request (GB-145 control). Shadow only.
5. The single-contract paper test comes first, one untouched holdout is kept, and every version is logged in the multiple-testing ledger.

## 9. Multiple testing, limits and what is not done

- **Looks in this pass: 75.**
  - T6 cells: 14.
  - T6 splits: 10.
  - T7: 6.
  - T8: 9.
  - T9: 16.
  - T10 and T10b: 15.
  - NHL coupling: 5.
- Bonferroni at 75 looks needs |z| ≥ 3.40. The cumulative family (CLA-647 230 looks + 75) needs |z| ≥ 3.77.
- **Survivors at 75 looks:** T9 YES floor against N (z 5.04, 5.73 at 90%+, and ΔBrier −4.33). The T6 big-favourite floor (z 3.70, binomial 0.0005) passes at 75 but **not** at 305, and its second half is z 1.24.
- **Survivors at 305 looks:** T9 YES floor against N only.
- The coupling φ values are mostly structural (they share the margin or score identity) and are not significance claims.
- **No outcome data for non-NCAAB Kalshi team markets.** The forward tracker logs only NCAAB team series and player props. T9 and T10 are scored on sportsbook closes, not Kalshi mids, so whether Kalshi prices NFL team floors like the Normal is **unverified**.
- **The NHL triple is unconditional.** It is not conditioned on team strength or on the pool's actual rung levels, and the +18.5% joint lift is a base rate, not a ticket estimate.
- **Maker pricing of stacks is unverified.** No RFQs were sent. CLA-268 is the only prior evidence.
- **NCAAB.** 19 December dates. 75 spread parse mismatches were dropped (1.2%).
- **Today's pool:** a single 08:10 PT snapshot; legs will re-quote. `pool_by_phase` reports all 235 legs as pregame. Placer line numbers refer to the 1,116-line `fast_parlay_placer.py` as read at about 08:25 PT. A `git log` check on that file was refused in this runner, so a later edit by another agent would not show here.
- **Not done:** real NHL and MLB Kalshi ladders (still absent), S647-2 forward weeks (sealed), and the paper replay of R4 on placed tickets (queued as the next step).
- **Holdout:** no row dated 2026-12-27 or later was read for outcomes.

## 10. Files (`research/claude_architect/reports/CLA-719_scripts/`)

- `README.md`: inputs, outputs and jq bodies.
- `t6_ncaab_team_legs.jsonl`, `res_t6_spread_cells.jsonl`, `res_t7_samegame_coupling.jsonl`, `res_t8_rung_rank.jsonl`.
- `t9_nfl_team_total_events.jsonl`, `res_t9_cells.jsonl`, `res_t10_nfl_samegame_coupling.jsonl`, `res_t10b_nfl_coupling_ml.jsonl`.
- `shadow_cla719_pool_20261228_0810.jsonl` (235 shadow rows).
- `cla719_leg_rules_shadow.py` (unexecuted prototype).

## 11. Verdicts

| Item | Verdict |
|---|---|
| Mid as `p_leg` on real Kalshi team spreads | **CONFIRMED** (+0.5 pp, z 0.98, 3,712 legs) |
| Tighter team rungs mispriced | **REJECT**: fair at their mid; the cost is the mid drop. R7 (switch, don't tighten) stands |
| Same-game total × spread independence (NCAAB Kalshi) | **CONFIRMED** (\|ρ\| ≤ 0.053) |
| Negative same-team pairs (spread NO X with YES or ML on X) | **SHADOW rule R4**: veto at cost ≥ 0.003 |
| Aligned stacks | **SHADOW rule R5**: one exposure unit, at most 3 per game, at most half the wave |
| Shared-leg model-edge exemption | **SHADOW rule R6**: remove (G2) |
| NFL team-total YES floors under-priced by the Normal | **SHADOW lead S719-1** (z 5.04; needs Kalshi logging) |
| Big-favourite floors beat the Kalshi mid (NCAAB) | **WATCH S719-4** (decaying; YES spread not placeable) |
| Today's pool supports 100x+ rungs under these rules | **No** (84.8x maximum); a decision for Blaine |
| Promotions to live | **0** |
