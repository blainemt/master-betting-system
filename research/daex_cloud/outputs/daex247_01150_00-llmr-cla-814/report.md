historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-814 — Leg-Selection Rules for Kalshi Protected Combos and Dabble 16-Leg Slips (pass 3)

Research, spec and prototype only. Written in the DAEX cloud lane for task `daex247_01150_00-llmr-cla-814`. I placed no bets or orders, created or accepted no RFQs, opened no SQLite database or WAL/SHM file, accessed no protected service, printed no secret and edited no production code. This pass **builds on CLA-782** (walk-forward validation of CLA-751/718/689/653) without repeating its NFL/NHL box-score twins. It adds tests on the local Kalshi 85–95c pregame extract, real-quote pair diagnostics, combo-multiplier arithmetic, deterministic 16-leg Dabble proxy slips and an implementable platform/rule engine.

**Worked examples are illustrative arithmetic, not observed bets or fills.** The empirical rows are historical settled legs, not live tickets. All decisions below remain shadow/log-only unless explicitly approved by Blaine.

## 0. Verdict

**NO NOMINATION.** The 60 new variants are `V4240-V4299`:

| Outcome | Count | Meaning |
|---|---:|---|
| `UNTESTABLE (train sample below floor)` | 32 | Train has <100 legs, <30 games or <10 dates, or the archetype is absent. NBA/NHL have zero train rows here; NFL train is thin; NCAAB/NCAAF have no player props; MLB has zero rows. |
| `KILL (fails train calibration)` | 2 | NCAAB tail game booster (train t 0.31) and NCAAF tail Spread booster (train t 1.11) fail the train calibration bar. |
| `NO NOMINATION (holdout empty)` | 2 | NCAAF total booster and combined game booster pass train calibration (t 2.21 / 2.50) but NCAAF has no December/holdout rows, so they cannot be nominated. |
| `diagnostic only` | 24 | 6 high-price comparators, 6 Dabble-16 proxy slips and 12 real-quote pair diagnostics. |

- **What the new data says.** At 85–95c, ask-clearing legs sit close to the tight mid, but after `ask + fee` almost every populated leg rule has negative standalone ROI. NBA/NHL have no train rows; NFL player props have only 1–26 train legs per rule; NCAAB/NCAAF have only game Total/Spread/ML; MLB has no rows. This supports CLA-782's central premise: **do not optimize quote EV; keep `p_leg` equal to the calibrated probability (tight mid absent a better model) and use rules to improve ticket construction and independence.** No rule here changes any leg's true hit probability.
- **Dabble 16-leg proxy.** Deterministic same-sport, same-date slips of exactly 16 legs (max 3/game, max 1/player, no duplicate game market) show that naive product-of-mid is not a safe 16-leg accuracy estimate. Examples: NBA test all-hit **25.0%** vs product-mid **37.3%** (16 slips), NBA holdout **36.4%** vs **39.0%** (11), NHL test **15.4%** vs **23.4%** (13), NCAAB holdout **21.1%** vs **36.4%** (19), while NCAAB train is **27.3%** vs **15.6%** (22). Samples are far too small for promotion; exact-16 and caps are preserved in the prototype.
- **Pair independence.** Real-quote high-price game Total × Spread is close to independence in the largest cells: NCAAB test R **0.979** (SE 0.208; 2,450 pairs / 1,035 games / 28 dates), NCAAB holdout R **1.013** (SE 0.303), NCAAF test R **0.894** (SE 0.236). NBA same-game player-YES × game-booster holdout R **1.049** (SE 0.380; 3,042 pairs) is indistinguishable from its cross-game control R **0.860** (SE 0.308). NFL/NHL cells are small/inconclusive. **CLA-782's structural player-pair vetoes remain the active shadow vetoes**; game Total/Spread boosters can be treated as independent cross-game fillers, with same-game use logged.
- **Combo multiplier efficiency.** With 85–95c-only legs, 100x needs **44 legs at average ask 0.90** and **56 at 0.92**; 250x needs **53/67**; 500x **59/75**; 1000x **66/83**. At a 35-leg working ceiling the maximum gross multiple is **295.4x at 0.85**, but only **39.95x at 0.90** and **18.51x at 0.92**. Ladders therefore require genuine right-tail breakout legs (lower price/probability) with a calibrated floor, not simply more 90c star floors. Worked 35-leg 100x/250x mixes below show positive gross multiples but **expected gross return below $1 per $1** at the stated illustrative probabilities.
- **Accounting.** Prior global cumulative index **4,239** → **4,299**. Prior/cumulative by sport: NBA **781→793**, NFL **906→916**, NHL **776→786**, NCAAB **858→868**, NCAAF **756→766**, MLB **0→8**. New variants 60, ledger rows 180; two-sided global Bonferroni z at 4,299 = **4.231**. All 180 rows are in `variant_ledger.csv`.

## 1. Data, checksum and strict isolation

- **Local dataset used:** `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz` in this worktree. The dataset is not committed. No network request or fallback was used.
- **Full-file SHA-256 expected and observed:** `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` (verified before parsing).
- **Rows:** **50,022** raw rows, **50,022** retained; non-core rows excluded **0**; date > 2026-12-26 **0**; invalid outcome/parse **0**; non-pregame `minutes <= 0` **0**; ask outside 0.85–0.95 inclusive **0**; duplicate `(sport, ticker, side)` **0**.
- **Strict sport isolation:** every analysis, distribution, threshold test, calibration, Brier score, ROI, pair diagnostic and slip proxy is computed **within one sport only**. No feature, model, calibration, ranking or backtest pool mixes sports. Each sport has its own KX prefix and token whitelist.

| Sport | Ticker prefix | Raw / retained | Train | Test | Holdout | Retained dates | Player rows | Historical `*PROT` rows |
|---|---|---:|---:|---:|---:|---|---:|---:|
| NBA | `KXNBA` | 13,615 | 0 | 4,657 | 8,958 | 2026-10-21..2026-12-26 | 6,105 | 0 |
| NFL | `KXNFL` | 5,910 | 402 | 5,005 | 503 | 2026-09-27..2026-12-26 | 5,407 | 0 |
| NHL | `KXNHL` | 2,203 | 0 | 702 | 1,501 | 2026-10-21..2026-12-26 | 1,059 | 0 |
| NCAAB | `KXNCAAMB` | 17,478 | 2,004 | 9,644 | 5,830 | 2025-11-03..2026-12-23 | 0 | 0 |
| NCAAF | `KXNCAAF` | 10,816 | 523 | 10,293 | 0 | 2026-08-27..2026-11-28 | 0 | 0 |
| MLB | `KXMLB` | 0 | 0 | 0 | 0 | none | 0 | 0 |

- **Ticker verification:** every retained ticker starts with the sport prefix plus an allowed token: NBA GAME 6 / SPREAD 3,340 / TOTAL 4,164 / REB 1,769 / 3PT 1,593 / PTS 1,530 / AST 1,213; NFL GAME 5 / SPREAD 295 / TOTAL 203 / PASSYDS 391 / REC 1,642 / RECYDS 2,260 / RSHYDS 1,114; NHL PTS 1,059 / TOTAL 824 / SPREAD 320; NCAAB GAME 2,194 / SPREAD 5,466 / TOTAL 9,818; NCAAF GAME 433 / SPREAD 6,030 / TOTAL 4,353. Mismatched tickers **0** in every sport.
- **Splits:** train `<= 2026-09-30`; test `2026-10-01..2026-11-30`; historical holdout `2026-12-01..2026-12-26`. All rows end on or before 2026-12-26. No 2026-12-27+ row was read into features.
- **Important gaps.** The extract has no MLB rows, no NCAAB/NCAAF player props, no NBA/NHL train rows, only one NHL player-YES row, and NFL game markets only in holdout. Historical ticker strings contain **no `*PROT` suffix** (`prot_suffix_rows=0`); the suffix rule is a placement-payload requirement enforced by the prototype guard below, not something this extract can prove historically.
- **Price/outcome conventions:** ask is the entry cost; taker fee per contract is `0.07 * P * (1 - P)` with P in dollars (never ×100); profit = `outcome_hit - ask - fee`; ROI denominator = `ask + fee`; baseline probability for calibration is `mid = (bid+ask)/2` (tight placement mid); Brier is `mean((mid - outcome_hit)^2)`. SE is the larger finite game-clustered or date-clustered SE.

## 2. What this pass adds to CLA-782

CLA-782's box-score twins remain the evidence for structural pass-volume vetoes: NFL same-team QB pass × receiver opposite-direction R 0.30/0.39; NHL same-team YES points × teammate NO points R 0.63/0.46; NHL SOG floors independent; `coupling_factor` rejected as a probability adjustment and kept only as an audit field. This pass does **not** re-run those twins. It adds:

1. Kalshi 85–95c archetype tests for protected star floors, 85–90c right-tail breakout proxies, extreme-tail Total/Spread boosters and high-price comparators, with chronological splits, hit rate, mid calibration, Brier, ROI and clustered t.
2. Real-quote pair independence diagnostics for game Total × Spread and player-YES × game booster, same game vs deterministic cross-game same-date control.
3. Deterministic single-sport 16-leg Dabble proxy slips with caps and all-hit/Brier checks.
4. Exact combo ladder efficiency math for 100x/250x/500x/1000x and worked dollar examples.
5. A concrete pre-bet guard, exposure-cap substitution router, shadow-output schema and promotion/kill gates.

## 3. Explicit leg-selection rules (shadow rulebook)

### 3.1 Platform and scope gates

| Gate | Rule | Veto / stop |
|---|---|---|
| Core sports | Single sport from NBA, NFL, NHL, NCAAB, NCAAF, MLB per leg/ticket/slip; never mix sports in one ticket or one model calibrations | `VETO_NON_CORE_SPORT`, `VETO_MIXED_SPORT` |
| NCAAB / MLB status | NCAAB stays research-only, **no live tickets** (prior CLA-782 hard rule); MLB is spec-only here (zero local rows) | `VETO_NCAAB_LIVE`, `MLB_SPEC_ONLY` |
| Date | `date <= 2026-12-26`; no 2026-12-27+; demo/shadow only | `VETO_AFTER_CUTOFF` |
| Quote | Pregame; ask 0.85–0.95; tight quote `ask - bid <= 0.05` preferred; live quote age <=90s | `VETO_STALE_QUOTE`, `VETO_QUOTE_BAND` |
| Kalshi Protected Picks | **ON for every Kalshi parlay/combo**; missing/unknown is reject | `VETO_PROTECTED_PICKS_DISABLED` |
| YES player prop suffix | Case-sensitive `*PROT` required on every **YES player prop** ticker/product code (NO props exempt from suffix but still on protected combo) | `VETO_MISSING_PROT_SUFFIX` |
| Stake | Positive USD with at most 2 decimals; no contracts/shares/NaN/Infinity | `VETO_INVALID_USD_STAKE` |
| Auto cash-out | **Locked OFF** on every ticket/slip/prototype | `VETO_AUTO_CASHOUT_MUST_BE_OFF` |
| Duplicate exposure | One leg per player; max 1 leg per `(game, player, stat_family, side)`; no opposite sides of the same market/line | `VETO_DUPLICATE_PLAYER`, `VETO_OPPOSITE_SAME_MARKET` |
| T-GAME | At most **3 legs per game** (Kalshi and Dabble) | `VETO_MAX_LEGS_PER_GAME` |
| Kalshi leg count | Prototype guard uses 1–35 legs; higher counts require platform confirmation and re-run of multiplier math | `VETO_KALSHI_LEG_COUNT` |
| Dabble leg count | **Exactly 16 legs**, always; a vetoed leg is replaced, never dropped | `VETO_DABBLE_NOT_16` |
| Dabble concentration | Max 3/game, max 1/player, max 2/team, max 2 correlated same-team stacks | `VETO_TEAM_STACK`, `VETO_QB_STACK` |

### 3.2 Exact features and inclusion thresholds

| Feature | Definition / threshold | Use |
|---|---|---|
| `m_place` | `(bid + ask) / 2` from the tight pregame quote | Baseline probability `p_leg` when no promoted calibrated model exists |
| `p_leg` | Calibrated model probability (or `m_place`); **never** box-quantile proxy and **never** ask alone | Rank and inclusion floor; quote EV is not a selector |
| `ask`, `fee`, `cost` | `cost = ask + 0.07*ask*(1-ask)`; profit `hit - cost` | Reported ROI only; do not promote on quote EV |
| `cal_edge` | `mean(hit) - mean(m_place)` with larger game/date clustered SE and `t_cal` | True hit calibration gate |
| `Brier_mid` | `mean((m_place - outcome_hit)^2)` | Calibration scoring; report sample sizes |
| `R_pair` | `sum(joint misses) / sum((1-mid_a)*(1-mid_b))`; game-clustered SE same game, date-clustered cross-game | Independence/veto accounting; no `p_leg` multiplier unless separately promoted |
| `protected_star_floor` | `leg_type == player_yes` and `side == yes`; local bands `ask >= 0.90` (V4240 etc) and safer `ask >= 0.92`; require `p_leg >= ladder floor` | Core protected floor leg; `*PROT` mandatory |
| `right_tail_breakout` | Local proxy: `player_yes` with `0.85 <= ask < 0.90`, `p_leg >= 0.85` in this extract. True sub-85c breakouts are **outside this dataset** and stay shadow-only: need `p_cal >= 0.70`, positive out-of-sample calibration on >=100 prior legs, max 9 per combo and <=40% of combo legs | Multiplier accelerator with explicit risk cap |
| `extreme_tail_total_booster` | `leg_type == game_total`, `stat_family == Total`, `ask >= 0.90`; for live include only `p_leg >= ladder floor` | Independent game booster; prefer cross-game |
| `extreme_tail_spread_booster` | `leg_type == game_team`, `stat_family == Spread`, `ask >= 0.90`; for live include only `p_leg >= ladder floor` | Independent game booster; prefer cross-game |
| Combined game booster | Total or Spread, `ask >= 0.90` and `p_leg >= ladder floor`; max 40% of combo legs, max 1 per `(game, stat_family, side)` | Filler; no same-game stacking above T-GAME |
| `p_cal` | Forward shadow calibrated probability for a leg/archetype; not fitted on test/holdout here | Promotion only after forward calibration |

**Right-tail breakout policy.** The local extract cannot test true sub-85c right-tail breakouts (it is pre-filtered to 85–95c). Therefore the 85–90c band is only a **proxy** and cannot be used to claim a breakout edge in the wider market. For any future lower-priced breakout leg, the shadow rule is: `p_cal >= 0.70` (not `ask`), require at least 100 settled training legs with positive calibration edge and `t_cal >= 1.645` before shadow entry, cap at 9 legs and 40% of a Kalshi combo, and do not place live until the forward gate in §7 is passed.

### 3.3 Kalshi Protected Combo ladder table

Every Kalshi combo keeps **Protected Picks enabled**, every YES player prop keeps `*PROT`, stakes are USD, auto cash-out stays OFF.

| Ladder target | Minimum `p_leg` for star floors/boosters | Max legs/game | Max player legs | Booster share cap | Breakout share cap | Live status |
|---|---:|---:|---:|---:|---:|---|
| **100x** | 0.90 | 3 | 1 | <=40% | <=40% and <=9 legs | Shadow only |
| **250x** | 0.90 | 3 | 1 | <=40% | <=40% and <=9 legs | Shadow only |
| **500x** | 0.91 | 3 | 1 | <=40% | <=40% and <=9 legs | Shadow only |
| **1000x** | 0.92 | 3 | 1 | <=40% | <=40% and <=9 legs | Shadow only |

Additional ladder rules:

- At least 40% of legs must be **protected star floors** at or above the rung floor. Higher rungs raise the floor because the product of many legs punishes small per-leg calibration misses.
- **Combo multiplier efficiency requirement:** with N legs, average ask must satisfy `avg_ask <= target^(-1/N)`. At the 35-leg working ceiling the ceilings are: 100x `<=0.8767`, 250x `<=0.8541`, 500x `<=0.8373`, 1000x `<=0.8209`; at 30 legs: `0.8577 / 0.8319 / 0.8129 / 0.7943`. Do not add a cheaper leg merely to hit the multiple; the leg still has to clear its archetype probability floor and pair rules.
- **Pair vetoes (shadow; Blaine review):**
  - **U-NFL-SCRIPT v2:** NFL same team, one leg in {PASSYDS, PASSCOMP, PASSTDS} and one in {REC, RECYDS}, **opposite directions** → veto the pair, keep the higher-`p_leg` leg. RB × WR is exempt; same-direction QB × receiver is an allowed stack (CLA-782 R 1.6–2.36), capped at 2 same-team stacks.
  - **U-NHL-SCRIPT:** NHL same team, a YES points/goals/assists floor (`*PROT` when YES player prop) and a different skater's NO points/goals/assists ceiling → veto; keep higher-`p_leg`; refill elsewhere. U-NHL-STACK (same-team NO ceilings) is log only; opposing-team NO×NO is roughly independent; SOG floors are independent.
  - **NBA:** CLA-751 T-ENTITY/T-OPP unchanged; same-player duplicate is always vetoed. No new NBA player twin was built here.
  - **Refill precondition:** replace a vetoed leg only with another same-sport leg at `m_place >= min(m_a, m_b) - 0.005` and same/safer rung; if no equal-or-better replacement exists, keep the pair / skip the ticket rather than importing a worse leg. Never drop below the ladder floor.
- **Booster independence:** cross-game boosters are the default. A same-game Total + Spread pair is allowed only in shadow if historical pair R is within 0.80–1.25 with at least 100 pairs / 20 games / 10 dates; otherwise log as inconclusive and keep one booster in that game. Never put both sides of the same market or a duplicate game market on a ticket.
- **Exposure caps and substitution:** Kalshi **$50/player, $100/game, $250/slate**. Dabble **$25/player, $50/game, $100/slate**. If the desired safer rung would breach a player cap, switch to a different eligible player at the **exact same rung and USD stake**; if none exists, stop with `VETO_EXPOSURE_CAP_NO_SUBSTITUTE` and `rung_changed=false`. **Never drop to a tighter rung to fit the cap.**

### 3.4 Dabble 16-leg slip rules

- **Always exactly 16 legs.** A vetoed, capped or unavailable leg is replaced with a same-sport eligible leg; never submit 15 legs and never add a 17th.
- Max **3 legs per game**, max **1 per player**, max **2 per team**, max **2 correlated same-team stacks**; duplicate player and opposite same-market sides are vetoed.
- Apply the same structural pair vetoes (U-NFL-SCRIPT v2, U-NHL-SCRIPT) and the same `p_leg`/calibration priority. No NCAAB on live slips. NHL slips finalise after the 2:30 PM PT goalie/injury report (prior CLA-782 rule).
- On Dabble, use a flat USD stake per slip (shadow example `$5.00`), USD-only, auto cash-out OFF. Do not treat the product of leg mids as the payout/EV claim; record joint hit probability and all-hit Brier only.
- A self-consistent slip must pass `guard_ticket("dabble", sport, legs, stake, protected_picks=False, auto_cashout_off=True) == []`. Kalshi passes with `protected_picks=True` and every YES player prop carrying `*PROT`.

### 3.5 Prototype router pseudocode

The executable prototype is in `analyze.py` (`guard_ticket`, `route_exposure`, `required_legs`, `required_avg_ask`, `net_payout_multiple`, `joint_hit_probability`). Core logic:

```python
# Pre-bet guard (simplified)
errors = []
if sport not in CORE_SPORTS: errors.append("VETO_NON_CORE_SPORT")
if platform == "kalshi":
    if protected_picks is not True: errors.append("VETO_PROTECTED_PICKS_DISABLED")
    for leg in legs:
        if leg.side == "yes" and leg.is_player_prop and "*PROT" not in leg.product_code:
            errors.append("VETO_MISSING_PROT_SUFFIX")
else:
    if len(legs) != 16: errors.append("VETO_DABBLE_NOT_16")
if not auto_cashout_off: errors.append("VETO_AUTO_CASHOUT_MUST_BE_OFF")
# also: positive USD <=2 decimals; single sport; max 3/game; duplicate player; pair vetoes

# Exposure-cap substitution
if exposures[player] + stake <= cap: -> ACCEPT
else:
    same_rung = [c for c in candidates
                 if c.player != player and c.rung == primary.rung
                 and c.side == "yes" and c.valid and c.stake == stake
                 and exposures[c.player] + stake <= cap]
    if same_rung: choose max c.p_cal -> SUBSTITUTE_SAME_RUNG (rung_changed=False)
    else: -> VETO_EXPOSURE_CAP_NO_SUBSTITUTE, do_not_drop_rung=True
```

## 4. Empirical results

### 4.1 Single-leg archetype calibration and ROI

Compact table below (full 36 leg variants × 3 splits =108 rows in `variant_ledger.csv`). Each cell is `n; hit% / mid% ; cal pp ; ROI% ; Brier ; t_cal`. `cal` is hit minus tight mid; ROI is after ask + fee; empty `0` means no rows. The train sample floor is n ≥100, games ≥30, dates ≥10.

| Sport / rule | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| NBA star >=90 | 0 | 0 | 1047; 91.12/90.80; +0.32; -1.50; .0815; t .32 | UNTESTABLE |
| NBA right-tail 85-90 | 0 | 0 | 1001; 87.61/85.85; +1.76; -0.26; .1079; t 1.61 | UNTESTABLE |
| NBA tail boosters >=90 | 0 | 2973; 90.65/91.68; -1.03; -2.71; .0847; t -1.27 | 1849; 91.51/92.12; -0.61; -2.01; .0775; t -0.45 | UNTESTABLE |
| NBA all >=90 (comp) | 0 | 2973; 90.65/91.68; -1.03; -2.71; .0847; t -1.27 | 5141; 91.36/91.46; -0.09; -1.76; .0789; t -0.15 | diagnostic |
| NFL star >=92 | 2; 100/89.50; +10.50; +7.54; .0111; t n/a | 58; 96.55/92.12; +4.43; +3.48; .0358; t 1.84 | 0 | UNTESTABLE |
| NFL right-tail 85-90 | 26; 88.46/85.85; +2.62; +0.85; .1045; t .28 | 392; 89.54/86.18; +3.36; +2.18; .0951; t 1.99 | 0 | UNTESTABLE |
| NFL tail boosters >=90 | 0 | 0 | 296; 93.58/92.12; +1.46; +0.49; .0602; t .75 | UNTESTABLE |
| NFL all >=90 (comp) | 264; 92.42/92.09; +0.34; -1.06; .0697; t .21 | 3113; 92.10/91.93; +0.17; -1.18; .0726; t .21 | 299; 93.65/92.12; +1.53; +0.56; .0596; t .79 | diagnostic |
| NHL tail Total >=90 | 0 | 266; 92.11/91.47; +0.64; -0.66; .0730; t .39 | 162; 88.89/91.52; -2.63; -4.01; .0996; t -1.08 | UNTESTABLE |
| NHL tail Spread >=90 | 0 | 53; 90.57/91.24; -0.67; -1.99; .0833; t -0.17 | 42; 92.86/91.27; +1.58; +0.52; .0689; t .38 | UNTESTABLE |
| NHL boosters >=90 | 0 | 319; 91.85/91.43; +0.42; -0.88; .0747; t .27 | 204; 89.71/91.47; -1.76; -3.08; .0932; t -0.81 | UNTESTABLE |
| NHL all >=90 (comp) | 0 | 319; 91.85/91.43; +0.42; -0.88; .0747; t .27 | 799; 90.74/91.31; -0.58; -2.15; .0843; t -0.47 | diagnostic |
| NCAAB tail Total >=90 | 22; 63.64/71.73; -8.09; -31.40; .2676; t -.73 | 3895; 90.32/89.85; +0.47; -3.02; .0892; t .75 | 2315; 90.89/90.84; +0.04; -2.21; .0826; t .06 | UNTESTABLE |
| NCAAB tail Spread >=90 | 82; 81.71/78.09; +3.62; -11.50; .1257; t .94 | 1896; 90.66/90.28; +0.39; -2.95; .0860; t .51 | 1296; 91.05/91.62; -0.58; -2.60; .0793; t -.64 | UNTESTABLE |
| NCAAB boosters >=90 | 104; 77.88/76.75; +1.14; -15.73; .1558; t .31 | 5791; 90.43/89.99; +0.44; -3.00; .0881; t .85 | 3611; 90.94/91.12; -0.18; -2.35; .0814; t -.31 | KILL train |
| NCAAB all >=90 (comp) | 1035; 92.27/90.48; +1.79; -0.83; .0675; t 1.73 | 6037; 90.59/90.08; +0.51; -2.83; .0867; t .99 | 3662; 90.88/91.13; -0.25; -2.41; .0820; t -.44 | diagnostic |
| NCAAF tail Total >=90 | 123; 89.43/84.90; +4.53; -3.16; .0817; t 2.21 | 2242; 89.16/88.84; +0.33; -4.16; .0953; t .44 | 0 | NO NOMINATION (holdout empty) |
| NCAAF tail Spread >=90 | 127; 92.91/89.42; +3.49; +0.40; .0668; t 1.11 | 3235; 90.17/89.94; +0.23; -3.00; .0877; t .28 | 0 | KILL train |
| NCAAF boosters >=90 | 250; 91.20/87.20; +4.00; -1.35; .0741; t 2.50 | 5477; 89.76/89.49; +0.27; -3.48; .0908; t .47 | 0 | NO NOMINATION (holdout empty) |
| NCAAF all >=90 (comp) | 334; 92.22/88.50; +3.71; -0.51; .0672; t 2.78 | 5621; 89.74/89.55; +0.18; -3.50; .0910; t .32 | 0 | diagnostic |
| MLB all variants | 0 | 0 | 0 | UNTESTABLE / spec only |

Additional exact rows in the ledger: NBA star >=92 holdout 571; 91.77/92.16; -0.39; -2.08; .0758; t -.33. NFL star >=90 train 7 and test 146; 93.15/90.82; +2.33; +1.22; .0642; t .97. NHL right-tail 85–90 has only 1 holdout row (100% hit, +14.50pp vs mid) and is not usable. NHL protected-star ge90/ge92, NCAAB/NCAAF protected-star and right-tail, and MLB variants are empty/untestable. NCAAB tail Total and Spread fail the train sample floor; NCAAB combined boosters pass sample floor but have train Brier .1558 and t .31, hence KILL.

**Reading.** The high-price tails are not a free calibration edge: mean mid cal edges are small and often negative, and after `ask + fee` virtually every populated rule loses on standalone ROI. NCAAF's positive train edge in tail Total/boosters is interesting but has **no December holdout** and tiny test cal edge (+0.27–0.33pp); it cannot be nominated. NFL player test edges are promising in point estimate (star >=92 +4.43pp, right-tail +3.36pp) but train has only 2–26 legs, so they are untestable. No independent training selection is available for NBA/NHL here.

### 4.2 Real-quote pair independence

Primary exposures: one safest quote per player-YES exposure or game market at ask >=0.90. R = joint misses / sum of independent expected misses using tight mids. Same-game SE clustered by game; cross-game control is deterministic one-to-one same-date, different-game, SE clustered by date.

| Sport / pair class | Split | Pairs / games / dates | Joint / expected misses | R (SE) | Label |
|---|---|---|---:|---:|---|
| NBA player YES × game booster, same game | holdout | 3042 / 109 / 17 | 18 / 17.17 | 1.049 (0.380) | CONSISTENT WITH INDEPENDENCE |
| NBA player YES × game booster, cross game | holdout | 1039 / 108 / 16 | 5 / 5.82 | 0.860 (0.308) | CONSISTENT WITH INDEPENDENCE |
| NBA Total × Spread, same game | test | 505 / 248 / 33 | 3 / 2.12 | 1.417 (0.815) | CONSISTENT (pooled) |
| NBA Total × Spread, cross game | test | 493 / 247 / 32 | 2 / 2.06 | 0.971 (0.678) | INCONCLUSIVE (CI wide) |
| NFL Total × Spread, same game | holdout | 78 / 39 / 12 | 0 / 0.34 | 0.000 (0.000) | UNTESTABLE (<100 pairs) |
| NFL Total × Spread, cross game | holdout | 61 / 32 / 5 | 0 / 0.27 | 0.000 (0.000) | UNTESTABLE |
| NHL Total × Spread, same game | test | 65 / 51 / 28 | 1 / 0.49 | 2.022 (2.041) | INCONCLUSIVE (high R, CI wide) |
| NHL Total × Spread, cross game | holdout | 154 / 131 / 18 | 1 / 1.09 | 0.920 (0.950) | INCONCLUSIVE (low R, CI wide) |
| NCAAB Total × Spread, same game | test | 2450 / 1035 / 28 | 21 / 21.45 | 0.979 (0.208) | CONSISTENT WITH INDEPENDENCE |
| NCAAB Total × Spread, same game | holdout | 1604 / 702 / 19 | 11 / 10.86 | 1.013 (0.303) | CONSISTENT WITH INDEPENDENCE |
| NCAAB Total × Spread, cross game | test | 2241 / 1162 / 27 | 20 / 19.84 | 1.008 (0.248) | CONSISTENT WITH INDEPENDENCE |
| NCAAF Total × Spread, same game | test | 1626 / 897 / 43 | 16 / 17.90 | 0.894 (0.236) | CONSISTENT WITH INDEPENDENCE |
| NCAAF Total × Spread, cross game | test | 1497 / 917 / 38 | 13 / 15.23 | 0.854 (0.201) | INCONCLUSIVE |

No real-quote class met a veto threshold; game boosters did not show harmful anti-clustering. Small NFL/NHL and NBA cross cells remain inconclusive. **Do not infer that same-game player × Total/Spread is universally independent**—only the NBA holdout high-price cell was testable, and CLA-782's structural player-pair vetoes remain authoritative.

### 4.3 Dabble 16-leg proxy slips

One deterministic slip per sport-date where feasible: dedupe exposures, rank by highest `mid`, select exactly 16 with max 3/game, max 1/player and max 1 game Total/Spread market per game. Predicted = product of leg mids; won = all 16 hit. These are **proxy slips**, not real Dabble entries, and dates overlap; t values are descriptive and tiny-cell t is unstable.

| Sport | Split | Slips (dates) | All-hit % | Product-mid % | Calibration pp | Brier | t_cal |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | test | 16 | 25.00 | 37.31 | -12.31 | .2025 | -1.10 |
| NBA | holdout | 11 | 36.36 | 39.05 | -2.68 | .2263 | -0.18 |
| NFL | train | 1 | 0.00 | 40.24 | -40.24 | .1619 | n/a |
| NFL | test | 4 | 0.00 | 39.29 | -39.29 | .1545 | tiny sample |
| NFL | holdout | 2 | 50.00 | 38.97 | +11.03 | .2663 | 0.22 |
| NHL | test | 13 | 15.38 | 23.35 | -7.97 | .1433 | -0.75 |
| NHL | holdout | 11 | 18.18 | 30.38 | -12.20 | .1583 | -1.02 |
| NCAAB | train | 22 | 27.27 | 15.61 | +11.66 | .1920 | 1.27 |
| NCAAB | test | 27 | 33.33 | 35.22 | -1.88 | .2235 | -0.20 |
| NCAAB | holdout | 19 | 21.05 | 36.40 | -15.35 | .1854 | -1.62 |
| NCAAF | train | 6 | 16.67 | 27.73 | -11.06 | .1458 | -0.68 |
| NCAAF | test | 10 | 50.00 | 39.53 | +10.47 | .2588 | 0.63 |
| NCAAF | holdout | 0 | - | - | - | - | - |
| MLB | all | 0 | - | - | - | - | - |

**Reading:** product-of-mid is not reliable enough for a 16-leg slip on these small samples. NBA/NHL and NCAAB holdout all-hit rates are below product-mid, while NCAAB train and NCAAF test are above; this is noise/overlap, not an edge. The exact-16 rule, spacing caps and no-auto-cashout rule stay mandatory; do not promote a Dabble slip rule from this proxy.

### 4.4 Combo multiplier efficiency and ladder feasibility

Required legs from `ceil(log(target)/log(1/avg_ask))` (gross multiple is product of `1/ask`; net fee illustration assumes 7% on profit only, `net = 1 + (G-1)*(1-0.07)`):

| Average ask | Legs for 100x | 250x | 500x | 1000x | Max gross at 35 legs |
|---:|---:|---:|---:|---:|---:|
| 0.85 | 29 | 34 | 39 | 43 | 295.35x |
| 0.90 | 44 | 53 | 59 | 66 | 39.95x |
| 0.92 | 56 | 67 | 75 | 83 | 18.51x |
| 0.95 | 90 | 108 | 122 | 135 | 6.02x |

| Legs N | Max avg ask for 100x | 250x | 500x | 1000x |
|---:|---:|---:|---:|---:|
| 20 | 0.7943 | 0.7588 | 0.7329 | 0.7079 |
| 25 | 0.8318 | 0.8018 | 0.7799 | 0.7586 |
| 30 | 0.8577 | 0.8319 | 0.8129 | 0.7943 |
| 35 | 0.8767 | 0.8541 | 0.8373 | 0.8209 |

Per-sport descriptive efficiency using all high-price >=0.90 rows (not a selection rule; all splits combined for accounting only):

| Sport | Rows | Mean ask | Hit rate | Cal vs ask | Legs 100x / 250x / 500x / 1000x | Joint hit 100x / 1000x (indep.) |
|---|---:|---:|---:|---:|---|---|
| NBA | 8114 | .925842 | .911018 | -.014824 | 60 / 72 / 81 / 90 | .00373 / .000228 |
| NFL | 3676 | .927361 | .922470 | -.004891 | 62 / 74 / 83 / 92 | .00671 / .000597 |
| NHL | 1118 | .922120 | .910555 | -.011565 | 57 / 69 / 77 / 86 | .00479 / .000316 |
| NCAAB | 10734 | .927036 | .908515 | -.018521 | 61 / 73 / 83 / 92 | .00287 / .000147 |
| NCAAF | 5955 | .924910 | .898741 | -.026170 | 59 / 71 / 80 / 89 | .00184 / .000075 |
| MLB | 0 | - | - | - | - | - |

**Reading:** 85–95c tails alone are multiplier-inefficient for 250x–1000x: they need many legs whose joint hit probability collapses and whose average ask is above hit rate. The ladder needs a deliberate, capped sleeve of **calibrated right-tail breakouts** (lower price, higher variance), not a cheaper quote or a tighter-rung substitute. Because the dataset is truncated at 85c, sub-85c calibration is a forward-test requirement, not a measured result.

## 5. Worked examples (illustrative, research only)

1. **Protected star floor + veto (NFL).** A draft holds KC QB YES 225+ passing yards (`*PROT`, `p_leg` 0.91, ask 0.92) and KC WR NO 80+ receiving yards (ask 0.89). U-NFL-SCRIPT v2 vetoes the pair (opposite-direction QB × receiver). Keep the higher-`p_leg` QB floor; if refilling, use a KC WR **YES** receiving floor (same-direction stack) or another game with `m_place >= min(m_a,m_b)-0.005`; do not accept a worse leg just to keep 16 or hit a multiple. A KC RB YES rushing floor next to the WR NO is exempt from this veto.
2. **Worked Kalshi 100x and 250x mixes.** Hypothetical 35-leg combos using assumed asks star 0.92 / booster 0.90 / breakout 0.70 and assumed true probabilities 0.91 / 0.89 / 0.68:
   - **100x mix:** 20 star + 9 booster + 6 breakout = **116.27x gross**, **108.20x net** after assumed 7% fee on profit, independence joint hit **0.005253**, expected gross return **$0.6108 per $1**. At **$5.00** stake: gross payout **$581.36**, net profit **$536.01** if it hits (arithmetic only; expected return below cost).
   - **250x mix:** 18 star + 8 booster + 9 breakout = **258.22x gross**, **240.22x net**, joint hit **0.002241**, expected gross return **$0.5787 per $1**. At **$5.00** stake: gross payout **$1,291.12**, net profit **$1,196.09** if it hits. The illustrative mixes show why the ladder can be reached mathematically but **not** why it is +EV; actual quotes must clear `fill/fair >= 0.60`, and no fee/payout claim is made for actual Kalshi terms.
3. **Worked Dabble 16-leg accuracy.** With 16 independent legs at `p_leg=0.90`, all-hit probability = **0.18530** (18.53%). Three opposite-direction pairs with CLA-782 R = 0.30 (for example NFL QB YES × WR NO or NHL YES points × teammate NO) lower it to **0.18145** (about −2.1% relative); three same-direction stacks with R = 1.60 raise it to **0.18867**, and R = 2.36 raises it to **0.19302**. At a `$5.00` flat slip stake these are hit-rate illustrations only; Dabble payout/EV is not modelled here. Replace vetoed pairs rather than leaving 15 legs.
4. **Exposure cap substitution.** Player A has `$40.00` exposure, cap `$50.00`; a `$15.00` stake on A at 500x would total `$55.00` (breach). Candidates: A is blocked; B at 500x `p_cal=.94` with `$10.00` existing exposure fits; C at 500x `p_cal=.95` fits; D at 1000x does not match the rung. Route selects **C on 500x**, `rung_changed=false`, exposure after `$15.00`. If only the 1000x candidate exists, return **`VETO_EXPOSURE_CAP_NO_SUBSTITUTE`** with `do_not_drop_rung=true`; do not move to 1000x/tighter rung.
5. **Independent booster example.** Two cross-game Total/Spread boosters are independent by construction (different games, no cross-sport pooling). A same-game Total + Spread pair in NCAAB/NCAAF is allowed only as shadow when pair R stays in 0.80–1.25 and sample floors are met; the observed test R 0.979 (NCAAB) and 0.894 (NCAAF) support no veto but do not justify a probability uplift. Keep `coupling_factor_twin` as an audit field only.

## 6. Shadow output schema, pre-bet and post-mortem auditing

Every candidate ticket/slip writes one JSON row per event, `action="log_only"`, `shadow_stake_usd=0.0` until promotion. Required fields (`SHADOW_SCHEMA_FIELDS` in `analyze.py`):

```json
{
  "schema_version": "cla814.leg_rules.v1",
  "run_id": "string",
  "slate_date": "YYYY-MM-DD",
  "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
  "platform": "kalshi|dabble",
  "ticket_id": "string",
  "stake_usd": 5.0,
  "protected_picks_enabled": true,
  "auto_cashout_off": true,
  "legs": [
    {
      "leg_id": "string", "game_id": "string", "player_id": "string|null",
      "ticker": "string", "side": "yes|no", "is_player_prop": false,
      "stat_family": "string", "archetype": "protected_star_floor|right_tail_breakout|extreme_tail_total_booster|extreme_tail_spread_booster|other",
      "bid": 0.90, "ask": 0.92, "mid": 0.91,
      "quote_minutes_before_start": 45.0,
      "p_leg": 0.91, "calibrated_model_prob": null,
      "inclusion_floor": 0.90, "vetoes": []
    }
  ],
  "pair_classes": {"U_NFL_SCRIPT_v2": 0, "U_NHL_SCRIPT": 0, "game_total_spread_same": 0},
  "vetoes": [],
  "max_legs_per_game": 3,
  "mid_product": 0.0,
  "coupling_factor_twin": 1.0,
  "exposure_checks": {"player_cap_usd": 50.0, "game_cap_usd": 100.0, "slate_cap_usd": 250.0, "substitutions": [], "rung_changed": false},
  "action": "log_only",
  "shadow_stake_usd": 0.0,
  "pre_bet_checks": {"guard_errors": [], "quote_age_ok": true, "protected_rule_ok": true},
  "postmortem": {"outcomes": [], "hit_rate": null, "calibration": null, "brier_mid": null, "veto_false_negatives": 0}
}
```

**Pre-bet checks (hard):** verify SHA only for batch research; live path verifies quote freshness <=90s, pregame, ask band, sport/ticker tokens, protected picks true, `*PROT` case-sensitive on every YES player prop, USD stake positive/2 decimals, auto cash-out off, exact 16 for Dabble, max 3/game, max 1/player, max 2/team, duplicate/opposite-market veto, structural pair vetoes, ladder/archetype floors, average-ask feasibility and exposure caps with same-rung substitution. Never override a veto to hit a ladder or fill a 16th leg with a weaker rung.

**Post-mortem (after settlement):**
- Grade **each leg from settled outcome only**, never from a cash-out field. Store outcome, `hit - mid`, squared error, Brier and calibration by sport × archetype × band × split/date; report n, games, dates and clustered SE/t.
- Record every pair's joint miss / expected miss / R and whether a veto avoided a loss or rejected a winner (false-veto cost). Record cap substitutions and confirm `rung_changed=false`.
- For each Dabble slip record all-hit (0/1), product-mid prediction, Brier and n slips; do not treat overlapping slips as independent.
- Record actual RFQ fill/fair when available; **absolute floor 60% of fair (`fill/fair >= 0.60`) is never relaxed**; any under-target exception must be explicit.
- Keep `coupling_factor_twin` audit-only unless a future ticket-level forward test overturns CLA-782's rejection; no auto cash-out and no live action without Blaine.

## 7. Promotion, kill rules and next tests

The standing **forward promotion bar is t-stat >= 3**. Historical results here use the stricter-than-zero but exploratory nomination gate t_cal >= 1.645, train n≥100/games≥30/dates≥10, and positive test/holdout calibration; **no live rule is created by this report**.

| Candidate | Required forward evidence before any live use | Kill / hold |
|---|---|---|
| Star-floor / booster / right-tail leg rule | Per sport and archetype separately: pre-registered forward shadow, >=300 legs across >=30 dates and >=100 games, calibration hit-minus-mid >0 with clustered **t ≥ 3**, positive Brier skill vs mid baseline, and positive net ROI after ask+fee as secondary; no mixed-sport pooling | Kill if forward t_cal < 0, Brier worse than mid baseline, or calibration flips negative in two consecutive 4-week windows; continue shadow if sample incomplete |
| U-NFL-SCRIPT v2 / U-NHL-SCRIPT pair veto | Forward box-score/ticket shadow counts, pre-registered; NFL kill if forward R >=0.85; NHL forward R <=0.8 in next unsealed month; keep refill precondition | Never live until Blaine approval; revert to log if refill worsens net hit probability or R crosses kill |
| Game Total × Spread boosters | Cross-game first; same-game only after >=100 pairs/20 games/10 dates in forward shadow and R CI includes 1; monitor per-sport R every 4 weeks | Log-only if sample floor missed; stop same-game use if forward R <0.8 or >1.25 with CI excluding 1 |
| Dabble 16-leg slip | Forward shadow >=100 slips across >=30 dates, all-hit calibration >0 and **t ≥ 3**, Brier no worse than product-mid, exact16/caps audit clean; separate per sport, NCAAB excluded | Kill if calibration t <0 at >=100 slips or 2 consecutive 4-week windows negative; never fill to 16 with below-floor leg |
| Combo ladder 100x–1000x | No promotion from research/backtest; need live RFQ quotes with fill/fair >=60%, actual fee schedule, executable leg prices, and forward shadow showing average-ask ceiling plus independent pair constraints | Do not display as +EV; stop any ladder whose legs fail pair/calibration floors or whose average ask exceeds the ceiling |

The forward shadow should begin only on new dates after 2026-12-26 with no leakage; all historical dates in the extract were previously researched and results here are **not blind**. All 60 new variants are in the ledger; global cumulative index 4,299 gives a two-sided Bonferroni z of 4.231, so t≥3 remains a practical standing bar but is not multiple-testing proof by itself.

## 8. Verified vs hypothesised / limits

**Verified on local data (synthetic-research analysis):** full-file SHA-256 and strict per-sport filtering counts; ticker prefix/token verification; date cap and split counts; fee/profit/ROI arithmetic; game/date clustered SE; all 60 new variants (180 ledger rows) and exact key ledger values; real-quote pair diagnostics; deterministic 16-leg proxy slips with caps; multiplier math and worked dollar arithmetic; platform guards and same-rung exposure substitution.

**Hypothesised / limits:** local extract is only Kalshi 85–95c pregame rows, with no sub-85c right-tail breakouts, no order book/queue/fills, no team/star/usage covariates, no live model probabilities, no actual parlay tickets, no RFQ fill/fair quotes, and no MLB rows. NBA/NHL have zero train rows, NFL train is thin, NCAAF has no December holdout, NCAAB/NCAAF have no player props. Historical tickers contain no `*PROT` suffix so suffix enforcement is verified only on the prototype guard, not historically. Pair diagnostics are observational and high-price only; small NFL/NHL/NBA cross cells are inconclusive. Dabble proxy slips overlap dates and are not independent live slips. The illustrative 7% combo fee formula and assumed breakout probabilities are unverified assumptions. `p_leg` changes for no rule; all worked examples are research arithmetic, not observed outcomes. No bets, orders, RFQs, production edits, commits outside this output folder, or live deployments were made.
