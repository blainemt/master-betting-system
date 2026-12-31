historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-829 — Failure-mode and post-mortem review: follow-through on CLA-803 (cross-sport transfer of live gate v2, pass 3)

**Verdict: NO LIVE PROMOTION.** This pass turns CLA-803's settled postmortems and factor-model prototype into an implementable failure-mode review for Kalshi combos/ladders and Dabble 16-leg slips, and adds an independent public-data postmortem with two-sided missed-leg/passed-winner counterfactuals. No rule reaches the `t >= 3` forward bar. The cross-sport factor transfer is confirmed for **NHL only** (public proxy SS ratio 1.445, OT 0.554); NBA and NFL public proxies are null (`λ_NBA = 0`; NFL remains provisional only). Ticket-level coupling does not support any upward ticket-p adjustment. S803-5 (formerly S762-5) remains **flag-only** at logging setting (0.5, 3). Dabble S762-6 remains shadow-only with exact 16 legs.

Research/spec/prototype only: no bets, orders, RFQs, production edits, daemon restarts, databases/WAL/SHM, recorder/port 8787, credential reads, or git mutations. Core six sports only; sports are processed separately with no cross-sport features, calibration, rankings, or backtests. MLB has zero rows in the public file and is marked unavailable, not negative.

## 1. Evidence and exact data used

**Prior settled evidence (embedded CLA-803 report; not recomputed here).**
- Tracker/placed panels: NBA tracker 2,957 legs/117 games (`SS 1.107×, z 1.17`, h1 1.321, h2 0.944); placed NBA h2 1.426; walk-forward NBA fails in both tracker and placed panels, so `λ_NBA=0`. NHL tracker 1,717 legs/109 games (`SS 1.465×, z 7.57`; `OT 0.571×, z -7.41`), h1/h2 stable and null rejected on h2 (`0.997/0.007`), mostly points-NO ceilings; fitted `λ=0.6`, shrunk to **0.55**, `ρ_ot=-0.21`. NFL placed `λ=0.43, ρ_ot=-0.28` provisional (12 games). NCAAB/NCAAF/MLB unmeasured or zero.
- Ticket-level check: 140 complete tickets / 4,888 legs / 80 waves. Misses observed 739 vs 695.2 expected from mids; Σ(M−E)² 428.5 vs variance 572.5 independent (`z=-2.40`, wave-clustered); factor model variance 619–626, worse (`z≈-2.6`). Complete tickets won 1 against 4.29 expected; the dominant negative term is cross-game (`−192.97`, z −3.08; −3.11 without worst wave D21), unexplained. No upward ticket-p multiplier is supported; `ticket_p_coupled` retired; `ticket_p_factor` display-only.
- S762-5 / S803-5 cap: on h2 waves (25 waves/142 tickets), cap 0.5/3 cuts worst-unit wipe share 0.949→0.768 (−19%) and raises P(≥1 win) 0.076→0.089 under null, but costs exact E[wins] −2.8% at 1c (placed fit −5.2%); 0.35/2 cuts wipe 34% but costs −5.4%/−11.1%. Pre-registered bar was wipe −30%, E[wins] ≥−2%, no Protected Picks/*PROT violation; **no policy passes**. S803-5 stays flag-only at (0.5, 3) with swap list; whether to trade expected wins for lower variance is Blaine's sizing decision.
- Dabble S762-6: 31 complete 16-leg slips; 13 with ≥1 SO pair mean misses 6.23 vs 6.37 expected, 18 without SO 4.22 vs 4.11; 0/31 hit 16/16; SO rule still rests on pass-2b pair evidence (Dabble NHL SO 0.45×, z −2.23). `dabble16_factor` reports exact P(16/16) beside independent product; exactly 16 or `NOT_BUILDABLE`.
- Prototype: exact 2-D quadrature `ticket_p_factor`, `leg_var_cov`, wave simulator, `exposure_cap`, `dabble16_factor`, combined shadow record `cla803.wave_exposure_audit.v1`; 22 unit tests passed. Zero promotions; 335 cumulative z-cells, Bonferroni |z|≥3.792; only NHL dependence cells clear.

**New public-data postmortem (this pass).** Named derived exports (`research/claude_handoff/real_tickets_export.csv`, `real_ticket_legs_export.csv`) and CLA-803 JSONL scripts were absent from this checkout; no database/network retrieval was used. New quantitative tests use the local public file `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`, SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28`: 50,022 raw rows; 47,391 base-eligible; 20,245 `gate_ref` eligible (`mid>=.90`, width<=5, base); dates 2025-11-03..2026-12-26; 0 out-of-core, 0 after cutoff, 0 ticker/sport mismatches. MLB has 0 rows.

### Exclusions and scope

| Check | Rows | Handling |
|---|---:|---|
| Non-core sport | 0 | Drop |
| Date > 2026-12-26 | 0 | Drop |
| Ticker/labelled-sport mismatch | 0 | Drop |
| YES player props | 2,620 | Excluded by standing *PROT rule |
| — missing `*PROT` | 2,620 | Drop (NBA 2,048; NFL 571; NHL 1; train 33/test 538/holdout 2,049) |
| Tickers ending `*PROT` | 0 | Protected floor has zero public coverage |
| One-sided quotes | 11 | `REQUOTE` |
| Same date+ticker both sides | 16 pairs / 32 rows | Flagged; never co-selectable |
| Ask outside 0.85–0.95 | 0 | — |

Base counts by sport/split (train/test/holdout): NBA 0/4,657/6,910; NFL 369/4,467/503; NHL 0/702/1,500; NCAAB 2,004/9,636/5,829; NCAAF 523/10,291/0; MLB 0/0/0. Train `<=2026-09-30`; test `2026-10-01..2026-11-30`; historical holdout `2026-12-01..2026-12-26`. Sport-local train selection over rule variants chose only **NCAAB `LOOSEN_NO_WIDTH`** (same as `mid>=.90`; research-only); all other sports NONE (NBA/NHL zero train; NFL 2 dates/7 games; NCAAF 15 dates; MLB absent).

## 2. New public-data failure postmortems and counterfactuals

### 2.1 Pair coupling: confirms NHL, rejects NBA/NFL transfer

Panel: one player leg per `(sport,date,game,player,side)` closest to mid 0.90; 5,093 legs; all sports separate. Null: misses shuffled within game keeping each game's miss count fixed; 400-replicate cluster bootstrap over games and dates, report larger SE (`se_max`). `SS` = same team same direction; `SO` = same team opposite direction; `OT` = opposite team same direction; `OD` = opposite team opposite direction.

| Sport/split | Legs/games | SS pairs, exp, obs, ratio (se, z) | SO ratio (se, z) | OT ratio (se, z) | OD ratio (se, z) |
|---|---|---|---|---|---|
| NBA holdout | 2,508/109 | 6,358, 50.4, 50, **0.992** (0.140, -0.06) | 1.010 (0.114, +0.09) | 0.862 (0.111, -1.24) | 1.142 (0.091, +1.56) |
| NFL test | 1,410/63 | 4,148, 40.1, 42, **1.047** (0.105, +0.45) | 0.916 (0.185, -0.45) | 0.943 (0.151, -0.38) | 1.106 (0.228, +0.46) |
| NFL train | 116/7 | 306, 5.0, 3, .595 (0.296, -1.37) | 1.681 (0.962, +0.71) | .747 (.367, -.69) | 1.375 (.985, +.38) |
| NHL holdout | 1,059/99 | 2,682, 50.5, 73, **1.445** (0.177, +2.52) | 5 pairs / exp~0 (n/a) | 2,816, 50.5, 28, **0.554** (0.164, -2.71) | 4 pairs / exp~0 |

This independently reproduces the CLA-803 direction: **NHL coupling is real** (`SS 1.445×`, `OT 0.554×`, same magnitude as tracker 1.465/0.571); **NBA is at 1.0** (supports `λ_NBA=0`); **NFL test is also at 1.0** (does not confirm provisional NFL `λ=0.43`, so NFL remains provisional/logging only). The public z values are below 3 (weaker sample/bootstrap than CLA-803's game permutation), so this is directional corroboration, not a promotion.

### 2.2 Factor model prototype (exact deterministic quadrature)

Implemented in `analyze.py`: `ticket_p_factor(legs, sport)` uses 25×25 normal-quantile quadrature of the two team factors with `λ, ρ_ot` from the CLA-803 table; player leg hit probability is `Φ((λ s T_t − c)/√(1−λ²))`, `c=Φ⁻¹(1−mid)`, game-level legs independent. Variance of misses exits from the same quadrature. `joint_hit_prob`/`leg_var_cov` give same-team same-direction positive covariance and same-team opposite-direction negative covariance; `λ=0` reproduces independent product exactly (tested). `LAMBDA_TABLE`: NBA 0/0; NHL .55/-.21; NFL .43/-.28; NCAAB/NCAAF/MLB 0/0.

On public 5-leg reference tickets, factor ratios are tiny and never support a probability uplift: NFL test mean p_indep .7536 vs p_factor .7584 (ratio 1.0064); NHL holdout .7221 vs .7271 (1.0070); NBA exact 1.0000 (`λ=0`); NCAAB/NCAAF 1.0000. `ticket_p_factor` is **audit display only**, never a replacement for `p_leg=mid` and never a sizing input without forward approval.

### 2.3 Ticket miss dispersion and two-sided rule counterfactuals

5-leg ticket proxy built from `gate_ref` (base, mid>=.90, width<=5) per sport/date with one per player, max2/game, max1 game-level/game; single-ticket fee `0.07*P*(1-P)`, plain $1.00 shadow stake. `p_factor` differs from p_indep only where λ>0 (NFL/NHL), by <1¢ per ticket.

| Sport/split | Tickets | All-hit | Mean p_indep | Mean p_factor | Obs misses / expected | Var indep / factor | Net $ P&L | t profit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA test | 26 | 0.6154 | 0.7472 | 0.7472 | 10 / 7.4 | 6.9 / 6.9 | -21.66pp | -1.75 |
| NBA holdout | 17 | 0.8235 | 0.7487 | 0.7487 | 3 / 4.8 | 4.5 / 4.5 | +4.85pp | +0.40 |
| NFL test | 9 | 0.7778 | 0.7536 | 0.7584 | 2 / 2.5 | 2.3 / 2.3 | -1.05pp | -0.06 |
| NFL holdout | 2 | 0.5000 | 0.7536 | 0.7536 | 1 / 0.6 | 0.5 / 0.5 | -36.39pp | — |
| NHL test | 20 | 0.7500 | 0.6857 | 0.6857 | 5 / 7.3 | 6.7 / 6.7 | +3.95pp | +0.29 |
| NHL holdout | 17 | 0.5882 | 0.7221 | 0.7271 | 7 / 5.4 | 5.0 / 5.0 | -23.94pp | -1.50 |
| NCAAB test | 27 | 0.7778 | 0.7388 | 0.7388 | 6 / 7.9 | 7.5 / 7.5 | -0.72pp | -0.07 |
| NCAAB holdout | 18 | 0.7222 | 0.7471 | 0.7471 | 5 / 5.1 | 4.8 / 4.8 | -8.12pp | -0.59 |
| NCAAF test | 14 | 0.7143 | 0.7488 | 0.7488 | 4 / 3.9 | 3.7 / 3.7 | -8.48pp | -0.53 |

The public proxy does not show a consistent excess or deficit of complete-ticket misses; factor variance is effectively unchanged because most 5-leg tickets have at most one player leg per game. The stronger prior CLA-803 underdispersion (z −2.40, cross-game residual −3.08) remains the primary ticket-level warning: **do not multiply a ticket p upward for team coupling, and keep cross-game residual under investigation.**

Two-sided leg-level counterfactuals vs `REF_GATE` (removed misses/winners from tightening; added winners/misses from loosening; all test/holdout, all splits in ledger):

| Fix / sport / split | Δhit vs REF | Removed misses | Removed winners | Added winners | Added misses | Ticket matched hit Δ |
|---|---:|---:|---:|---:|---:|---:|
| FIX_FRESH NCAAB test | +0.02pp | 7 | 73 | 0 | 0 | 0.00pp |
| FIX_FRESH NCAAB holdout | -0.04pp | 2 | 38 | 0 | 0 | 0.00pp |
| FIX_FRESH NBA test | +0.34pp | 45 | 386 | 0 | 0 | 0.00pp |
| FIX_FRESH NFL test | -0.06pp | 0 | 20 | 0 | 0 | 0.00pp |
| FIX_WIDTH3 NCAAB test | +0.54pp | 103 | 1,042 | 0 | 0 | 0.00pp |
| FIX_WIDTH3 NCAAB holdout | -0.28pp | 17 | 277 | 0 | 0 | 0.00pp |
| FIX_WIDTH3 NBA test | +0.15pp | 16 | 126 | 0 | 0 | 0.00pp |
| LOOSEN_NO_WIDTH NCAAB test | -0.14pp | 0 | 0 | 314 | 33 | 0.00pp |
| LOOSEN_NO_WIDTH NCAAB holdout | +0.05pp | 0 | 0 | 97 | 7 | 0.00pp |
| LOOSEN_MID85 NBA test | -2.41pp | 0 | 0 | 1,900 | 308 | 0.00pp |
| LOOSEN_MID85 NCAAB test | -3.79pp | 0 | 0 | 5,160 | 835 | 0.00pp |
| RESEARCH YES missing PROT NBA holdout | — | — | — | 1,831 | 217 | forbidden |
| RESEARCH YES missing PROT NFL test | — | — | — | 487 | 51 | forbidden |

**Reading.** Opening width/nofreshness lost far more passed winners than missed losers (e.g., NCAAB test width<=3 removes 103 misses but also 1,042 winners), so ticket hit rate does not improve. Loosening width adds 314 winners but 33 misses and slightly lowers hit rate; lowering the mid floor adds many winners and more misses, lowering hit rate 2–4pp. The mandatory *PROT gate blocks 1,831 NBA holdout / 487 NFL test winning YES props that are missing `*PROT`; even though their hit-minus-mid is positive (+1.02pp NBA, +3.08pp NFL test), the standing rule is non-negotiable: **do not admit them.** No tested fix raises matched 5-leg ticket hit rate.

### 2.4 S803-5 exposure cap public replay

New public proxy: 8 overlapping 5-leg tickets per sport/date from `gate_ref`, units = `(date, game, team, direction)` for player legs; cap `max(3, ceil(0.5*8)) = 4`; swap cost 1¢ per swapped leg; exact independent E[wins]. Only waves with repeated units bind.

| Sport/split | Waves | Swap legs | ΔE[wins] at 1c | Wipe share before → after |
|---|---:|---:|---:|---:|
| NBA holdout | 17 | 156 | **-1.21%** | 0.765 → 0.382 |
| NFL test | 9 | 216 | **-3.11%** | 1.000 → 0.500 |
| NHL holdout | 17 | 256 | **-1.99%** | 0.824 → 0.412 |
| Other splits/waves | 26/20/27/18/14/2 | 0 | 0% | no binding swaps |

This independently reproduces CLA-803's trade: cap cuts wipe share ~50% but costs 1.2–3.1% expected wins at 1c (before the higher 2c real swap cost). It does not pass the prior ≤2% bar in all sports; keep S803-5 **flag-only (0.5, 3)**; never silently swap.

### 2.5 Dabble 16-leg and priority families

**Dabble S762-6 public proxy** (exact 16, cap2, no SO pair; base has no YES props so SO is vacuous in production proxy):

| Variant/sport/split | Slips | All-hit | Mean p_indep | Mean p_factor | Net $ P&L |
|---|---:|---:|---:|---:|---:|
| D16_REF_CAP2 NBA holdout | 6 | .3333 | .4017 | .4017 | -27.12pp |
| D16_REF_CAP2 NHL holdout | 6 | .3333 | .3330 | .3422 | -12.11pp |
| D16_REF_CAP2 NCAAB test | 24 | .3750 | .3601 | .3601 | -16.19pp |
| D16_REF_CAP2 NCAAB holdout | 13 | .3077 | .3745 | .3745 | -31.32pp |
| D16_REF_CAP2 NCAAF test | 8 | .3750 | .4034 | .4034 | -18.01pp |
| D16_CAP3 NBA holdout | 8 | .2500 | .4003 | .4003 | -45.06pp |
| D16_UNCAPPED NBA holdout | 16 | .4375 | .3731 | .3731 | -0.99pp |
| D16_UNCAPPED NFL test | 26 | .4615 | .3718 | .4123 | +7.33pp |

All-hit remains far below the 75% main-line target; cap2 costs supply and does not show a uniform accuracy gain. Keep S762-6 as shadow only; exact 16 legs or `NOT_BUILDABLE`; no SO pair; <=2/game; no live.

**Priority families (test/holdout, public proxy):**
- Protected star floors / right-tail: public `*PROT` tickers 0; `mid>=.955` floor has zero coverage. Research missing-PROT YES props (NBA holdout n2,048 hit .8940 vs p .8838, gap +1.02pp, Brier .0944, t profit -1.03; NFL test n538 hit .9052 vs p .8744, gap +3.08pp, Brier .0867, t profit +1.15) are **excluded**. Keep `*PROT` mandatory + S762-3 mid>=.955; switch player below floor.
- Tail-total NO boosters: NBA test n1,341 gap +1.29pp (Brier .0836, tprofit -0.28); NBA holdout n773 gap +1.80pp (Brier .0768, tprofit +0.15); NCAAB test n3,053 gap +0.46pp (Brier .1014, tprofit -2.76); NHL holdout n157 gap -2.81pp (Brier .1062, tprofit -1.38). Mixed; no accuracy selection rule.
- Alt-spread NO boosters: NBA test n2,004 gap -1.94pp (Brier .1058, tprofit -2.32); NCAAB test n2,490 gap -0.89pp; NCAAB holdout n1,771 gap -0.72pp; NHL test/holdout gaps +2.78/+3.14pp but tprofit +0.64/+0.63 only. No promotion; keep boosters independent and capped.
- Multiplier efficiency (NCAAB public proxy): 2-leg test/holdout hit .889/.947; 4-leg .852/.833; 5-leg .778/.722; 8-leg .667/.444; 16-leg .375/.308; net $ P&L generally deteriorates with length (5-leg test -0.72pp/holdout -8.12pp; 16-leg -16.19pp/-31.32pp). Prior CLA-803 45-leg gap cuts P(win) to ~0.55× at same multiplier. No long-ticket multiplier uplift.
- Pre-bet audit actions on base: DROP 17,469; REQUOTE 1,462; EXCLUDE 16,086; KEEP 12,374. Flags: `NCAAB_LIVE_BLOCKED` 17,469; `MID_BELOW_90` 26,557; `WIDTH_GT_5` 5,195; `STALE_REQUOTE` 2,297. No live gate is bypassed.

## 3. Implementable rules (`cla829` postmortem follow-through)

### Feature definitions and thresholds

| Feature | Exact definition |
|---|---|
| `p_leg` | `mid = (bid+ask)/2`; never one-sided top price. Fee `0.07*P*(1-P)` in dollars; profit `y - ask - fee`. |
| `width_c` | `round(100*(ask-bid),6)`; ordinary gate `width_c <= 5.0`. |
| `quote_age_min` | `quote_minutes_before_start`; must be >0; audit freshness props `<=30m`, games `<=120m`; stale -> `REQUOTE`, not permanent DROP. |
| `is_prot` / `is_floor` | `player_yes` must end `*PROT`; floor `*PROT` YES with `mid >= 0.955` (S762-3; no width cap). Missing `*PROT` or protected YES below .955: DROP or SWAP_PLAYER (never lower to tighter rung). |
| `gate_ref` | core-6, date<=2026-12-26, ticker/sport match, two-sided quote, `p_leg >= 0.90`, `width_c <= 5`, base exclusions (no missing-*PROT YES). |
| `unit` | `(date,game,team,sign)` for player families; sign +1 YES/floor, −1 NO ceiling. |
| `p_factor` | deterministic quadrature of team factors with `λ,ρ_ot`: NBA 0/0; NHL .55/-.21; NFL .43/-.28 provisional; NCAAB/NCAAF/MLB 0/0. Display only. |
| `cap_tickets_per_unit` | `max(3, ceil(0.5 * n_tickets))` (S803-5 logging setting; flag-only). |
| `worst_unit_wipe_share` | maximum fraction of wave tickets carrying one unit. |
| `same_team_opp_dir_pairs` | count of same-team, opposite-direction player pairs on a Dabble slip; must be 0 (S762-6). |
| `dabble_legs` | exactly 16; `15`/`17` reject; no fill from lower tier/sub-90. |

**Vetoes / gates:**
- V1 core-6 only, date<=2026-12-26, ticker/sport match; NCAAB live ticket blocked.
- V2 Kalshi `protected_picks=True`; `*PROT` mandatory on every YES player prop; S762-3 floor `mid>=.955`; below floor swap player (different player at same tier), never lower tier.
- V3 ordinary `mid>=.90`, `width_c <= 5`; pregame two-sided quote; no cross-sport/date mixing.
- V4 independence: one leg/player; max 2 legs/game; max 1 game-level leg/game; one non-player leg per `(game,series)`; max 2 tail-total/booster legs per slip on distinct games; unique ticker, no opposite sides same ticker; no correlation credit (`K15` rejected).
- V5 Dabble: exactly 16; zero SO pairs; max 2 legs/game; same gate; no `NOT_BUILDABLE` fill.
- V6 audit/state: no database/live code changes without Blaine; auto cash-out locked OFF; plain dollar stakes only; stale/one-sided -> REQUOTE; divergence from these gates -> BLOCK/SHADOW.
- S803-5 exposure cap: **flag-only** (`share 0.5, min 3`) with swap list; do not apply automatically. Ticket factor model is display-only; never claim P(win) uplift.
- Kalshi ladder 100x/250x/500x/1000x: use same clean gate; minimum clean legs at 90% floor are 44/53/59/66; cap 45 legs per ticket pending forward evidence (CLA-803 45-leg penalty ~0.55×); therefore 100x is the only rung remotely within clean-leg cap, and 250x/500x/1000x are blocked from live until explicit forward approval. No probability offset or factor multiplier.

**Exposure caps (plain dollars, shadow defaults):** per ticket $1.00; per player $1.00; per game $2.00; per sport $10.00; per slate $20.00; total open $50.00. Same-tier replacement: if a safer ceiling rung (`*PROT` floor) is at its cap, switch to a different player at the same tier; if none, refuse; never drop to a tighter rung.

## 4. Worked examples (actual public evidence)

### Example 1 — NHL pair coupling (actual public holdout)

NHL holdout had 1,059 selected player legs over 99 games. Under within-game exchangeable null, 2,682 same-team same-direction (SS) pairs expected 50.5 double misses; observed **73** → ratio **1.445** (bootstrap se 0.177, z +2.52). Opposite-team same-direction pairs expected 50.5, observed **28** → **0.554** (se 0.164, z -2.71). This matches CLA-803's tracker `1.465 / 0.571` and confirms including NHL coupling for exposure/Dabble only; it is dependence structure, not leg-probability edge. NBA holdout SS 6,358 pairs expected 50.4 observed 50 → **0.992**; NFL test SS **1.047**: both null, so NBA λ=0 and NFL stays provisional.

### Example 2 — Ticket factor is display-only (actual 5-leg proxies)

NFL test 5-leg tickets (n=9, hit 0.7778): mean independent product p=0.7536; exact factor p=0.7584; factor ratio **1.0064**; net $ P&L -1.05pp, t -0.06. NHL holdout (n=17, hit 0.5882): p_indep .7221 → p_factor .7271 (ratio 1.0070); net P&L -23.94pp, t -1.50. NBA (λ=0) p_factor=p_indep exactly. The factor adjustment moves p by <1¢ and does not fix misses; it must never replace p_leg=mid or justify a bigger ticket-p.

### Example 3 — S803-5 cap tradeoff (actual public wave replay)

NBA holdout wave replay (17 waves, 156 swaps at 1¢): wipe share **0.765 → 0.382** (−50%), but exact expected wins **-1.21%**. NFL test (9 waves, 216 swaps): wipe **1.000 → 0.500**, E[wins] **-3.11%**. NHL holdout (17 waves, 256 swaps): wipe **0.824 → 0.412**, E[wins] **-1.99%**. The cap lowers variance/P(wipe) but costs expected wins; prior CLA-803 bar of ≤2% E[wins] loss is not met everywhere. Keep flag-only (0.5, 3); switch to a real same-tier player only if approved; never auto-apply.

### Example 4 — Protected floor vs near-miss / later swap

A `*PROT` YES at **97¢ mid .96** passes S762-3 and is tier 1 (width cap does not apply to floor; public file has zero such rows). A `*PROT` YES at **95¢ mid .945** fails (`PROT_BELOW_955_SWAP_PLAYER`): switch to a different player on the same floor tier, never lower to 94¢/90¢. A YES player prop **missing `*PROT`** is DROP even though its public research hit rate exceeds mid (+3.08pp NFL test). Sixteen-leg Dabble slip with 15 clean legs is `NOT_BUILDABLE`; do not add a 16th leg below .90. Booster cap: at most 2 tail-total/spread NO legs per slip on distinct games.

### Example 5 — Pre-bet/post-mortem audit schema (actual clean ticker)

Actual clean NCAAF test row 2026-10-01 `KXNCAAFSPREAD-26OCT01UNTTLSA-TLSA18` side no, ask .92, bid .91, mid .915, width 1, age 60, y=1: record `cla829.prebet_audit.v1` has `class_canon="GAME_LEVEL"`, `flags=[]`, `action="KEEP"`, `selection_effect="none_shadow_only"`, `would_order=false`, `d=0.074848`. A NCAAB row gets `NCAAB_LIVE_BLOCKED` and `DROP` for a live ticket; a one-sided row gets `ONE_SIDED_REQUOTE` (`REQUOTE`); `STALE_REQUOTE`; `WIDTH_GT_5`/`MID_BELOW_90` -> `EXCLUDE`; missing `*PROT` -> `DROP`.

## 5. Shadow-output schemas

**`cla829.prebet_audit.v1`** (one row per candidate leg):

```json
{
  "schema": "cla829.prebet_audit.v1",
  "sport": "NCAAF", "date": "2026-10-01", "game": "NCAAF:26OCT01UNTTLSA",
  "ticker": "KXNCAAFSPREAD-26OCT01UNTTLSA-TLSA18", "side": "no",
  "leg_type": "game_team", "class_canon": "GAME_LEVEL", "flags": [],
  "ask": 0.92, "bid": 0.91, "mid": 0.915, "p_leg": 0.915,
  "width_c": 1.0, "quote_age_min": 60.0, "action": "KEEP",
  "selection_effect": "none_shadow_only", "would_order": false,
  "fee": 0.005152, "y": 1.0, "d": 0.074848
}
```

**`cla829.ticket_factor_audit.v1`** (one per ticket/wave): `sport`, `date`, `n_legs`, `p_indep=∏mid`, `p_factor`, `factor_ratio`, `var_miss_factor`, `use="AUDIT_DISPLAY_ONLY"`, `selection_effect="none_shadow_only"`, `would_order=false`, `y`, `d`. **`cla829.wave_exposure_audit.v1`**: `n_tickets`, `cap_share`, `cap_min`, `cap_tickets_per_unit`, `n_swap_legs`, `swaps[]`, `wipe_before`, `wipe_after`, `ewins_delta_pct`, `action="FLAG_ONLY"`, `selection_effect`, `would_order=false`, `promotion_status="NOT_PROMOTED"`. **`cla829.dabble16_factor.v1`**: `status` (`BUILT`/`NOT_BUILDABLE`), `n_legs=16`, `legs[]`, `expected_hits`, `p_all16_indep`, `p_all16_factor`, `factor_ratio`, `rejected_same_team_opp_dir`, `promotion_status="SHADOW_ONLY"`, `selection_effect`, `would_order=false`.

## 6. Prototype and pseudocode (stdlib `analyze.py`)

Implemented and tested: data loader/audit; `_ticket_factor_stats`, `ticket_p_factor`, `joint_hit_prob`, `leg_var_cov`; `pair_ratio_stats` with game/date cluster bootstrap; `build_tickets`, `ticket_metrics`, `ticket_metrics_summary`, `independent_pick`; `exposure_cap`, `evaluate_cap_wave`, `wave_exposure_audit`; `parse_ticker`, `prebet_audit`, `shadow_leg_record`, `ticket_factor_audit`; `dabble16_factor`; `validate_ticket`; `select_on_train`; `compute_metrics`.

```python
# gate
is_floor = leg_type == "player_yes" and ticker.endswith("*PROT") and mid >= 0.955
drop = sport not in CORE6 or date > MAX_DATE or not ticker_matches_sport(sport, ticker)
drop |= leg_type == "player_yes" and (not ticker.endswith("*PROT") or mid < 0.955)
keep = not drop and (is_floor or (mid >= 0.90 and width_c <= 5)) and fresh_or_requote
# ticket factor is display-only
p_ticket_factor = quadrature_team_factors(legs, LAMBDA_TABLE[sport]) # never replaces mid
# cap
cap = max(3, ceil(0.5 * n_tickets))  # S803-5 flag only; log swaps, do not apply
# Dabble
assert len(legs) == 16 and same_team_opp_dir_pairs(legs) == 0 and per_game_count(legs) <= 2
# same-tier replacement
if capped and no_same_tier_different_player: REFUSE  # never drop to tighter rung
```

## 7. Risks, limitations, and false-positive checks

1. **Derived ticket exports/JSONL absent** — CLA-803 numbers are prior embedded evidence; public 85–95¢ leg data is a proxy. Do not pool them into one estimate; never cite public proxy as placed-ticket proof.
2. **Cross-game residual unexplained** — prior ticket underdispersion z −2.40 and cross-game −3.08 remain unresolved. Do not introduce `p_factor` as sizing input or correlation credit; keep display-only.
3. **Factor model is coarse and sport-specific** — grid λ/ρ; NBA λ=0, NHL points-NO dominated (YES floors untested), NFL provisional; public pair z≤2.71 below Bonferroni |z|3.792. No cross-sport pooling.
4. **Cap simulation is synthetic** — public wave replay uses overlapping rotated tickets, not actual placed waves; swap pricing is synthetic p−1¢. It confirms direction/cost, not a production edge. S803-5 flag-only; Blaine decides variance tradeoff.
5. **Dabble data scarce** — 31 complete prior slips 0/31 all-16; public proxy Kalshi asks not actual Dabble no-vig; S762-6 SO rule rests on pair evidence, not slip outcomes; exact16/noSO/cap2 shadow only.
6. **Protected floor zero public coverage** — *PROT tickers absent; no width cap per CLA-789/803; keep collecting; never admit missing-PROT YES props, even with apparent hit edge.
7. **Multiple testing** — 570 ledger rows across variants/splits/sports; no new OOS effect exceeds t 3; forward criteria must be frozen before Dec 27+ holdout opens.
8. **Small clusters** — NFL/NCAAF cells small; game/date SE max reported; directional pair bootstrap not significant at Bonferroni.

## 8. Promotion criteria and recommended next tests (nothing promoted here)

All forward tests use Dec 27, 2026+ data (currently sealed), report hit rate, calibration, Brier, sample sizes, game/date-clustered SEs (larger), and require `t >= 3` plus Blaine approval.

| Item | Current status | Forward bar / next test |
|---|---|---|
| `ticket_p_factor` | Display/audit only | ≥300 forward complete tickets on ≥20 slates; wave-clustered Brier/logloss of p_factor better than ∏mid with date-block t≥3; cross-game underdispersion explained or absent. No sizing/ladder use before that. |
| S803-5 exposure cap | Flag-only logging `(0.5, 3)` | ≥15 forward slates with ≥6-ticket waves and real same-tier player swaps: wipe share −30% or more, exact E[wins] loss ≤2%, P(≥1 win) no lower; Blaine sizing sign-off. |
| S762-3 protected floor | Protect; shadow | ≥200 forward *PROT YES mid≥.955 legs with hit≥ask and exact 95% lower bound ≥ask−1pp; no width cap; switch player below .955. |
| NHL λ / NFL λ | NHL .55/-.21 retained; NFL .43 provisional | NHL YES floors: ≥300 same-team pairs SS with walk-forward check; NFL: ≥20 games h1-fit→h2 predictive check percentile .05–.95 and null rejection. NBA λ=0 unless a new forward check reverses. |
| Dabble S762-6 | Shadow | ≥300 forward Dabble SO pairs with ratio≤0.7 and |z|≥3; expected hits fall ≤0.05. Exact16/noSO/cap2 shadow only; public proxy no promotion. |
| Tail-total/alt-spread boosters, ladders | No accuracy promotion | Forward shadow per sport; ≥100 unique legs/tickets, calibration plus t≥3; keep booster ≤2/slip independent; 250x+ ladders blocked pending separate review; no factor uplift. |
| Pre-bet/post-mortem auditing | Required | Run `prebet_audit`/schemas on every slate; fail closed on NCAAB live, non-core, missing *PROT, floor violation, invalid stake, auto cash-out; log all flags/reasons/y/d and review weekly. |

## 9. Reproduce

From `/home/node/Projects/daex-cloud-bundles`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B outputs/daexretry1_00-cla-829/analyze.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s outputs/daexretry1_00-cla-829 -p 'test_*.py' -v
```

Deliverables: `report.md`, `analyze.py`, `test_analyze.py`, `variant_ledger.csv` (570 rows: leg rule/family, ticket proxies, multiplier efficiency, Dabble proxies, S803 cap replay, ticket model checks; every sport/split separate; zero MLB rows). No `__pycache__`, databases, network, orders, or git mutations.
