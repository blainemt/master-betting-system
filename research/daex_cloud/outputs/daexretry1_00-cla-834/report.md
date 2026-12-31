Historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-834 - Failure-mode and post-mortem review: follow-through on CLA-798 (pass 3)

Research/spec/prototype only. No bets, RFQs, database access, production edits, commits or pushes. Auto cash-out stays locked OFF. Stakes are plainly in dollars. All historical results are sport-isolated; no real out-of-sample edge is claimed.

## 0. Bottom line

- **Data:** full public Kalshi 85-95 pregame export, SHA-256 verified (`1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28`); 50,022 raw rows, 50,022 kept, 0 excluded. No fallback. MLB has 0 rows. No SQLite/database, network, recorder or live model was touched.
- **Diagnostic baseline (not a live gate):** 42,864 rows pass `BASE_ALL` (ask 0.85-0.95, spread<=0.04, quote>=2m): hit 0.8922, mean ask 0.9027, gap -0.0104, Brier(mid) 0.0952, mean profit -0.0165 per $1 after fee. All `player_yes` rows are `TAG_UNVERIFIED` proxies for the `*PROT` under-96 problem; production still vetoes unverified YES player props.
- **No promotion.** The counterfactual fixes below are training-selected shadow candidates; no finite test/holdout evidence reaches the +3 promotion bar and nothing goes live without Blaine's approval. The public export lacks *PROT/protected-picks, fill multiple/payout, wave/rung, start time, and settled-sale labels, so CLA-798 structural failure modes are prototype-checked, not reconstructed.
- **Two-sided counterfactual finding:** every veto/floor trade removes misses but also gives up winners. The report shows both sides explicitly per sport and split; hit-rate gains can come from shrinking the denominator, so net hits and winners lost are reported alongside hit delta. No cherry-picked fix is promoted.
- **Progress toward 75%+ main-line / near-perfect alt lines:** baseline hit is above 75% only because these are high-ask favorite legs (mean ask ~0.90); this is quote calibration, not a 75%+ model main-line accuracy proof, and near-perfect alt lines are not demonstrated. No predictive edge is established.

## 1. Data audit and strict sport isolation

Every kept ticker begins with its sport prefix (NBA `KXNBA`, NFL `KXNFL`, NHL `KXNHL`, NCAAB `KXNCAAM`, NCAAF `KXNCAAF`, MLB `KXMLB`). Splits: train <=2026-09-30, test 2026-10-01..2026-11-30, holdout 2026-12-01..2026-12-26. No row overlaps a later split; no cross-sport fitting, calibration, ranking, pooling or backtest.

| Check | Result |
|---|---|
| Raw rows / kept | 50,022 / 50,022 |
| Non-core sport excluded | 0 |
| Date > 2026-12-26 excluded | 0 |
| Ticker/sport mismatch excluded | 0 |
| Ask outside 0.85-0.95 excluded | 0 |
| Row-level *PROT tags present | 0 (column absent; TAG_UNVERIFIED) |

| Sport | Rows | Base rows | Train | Test | Holdout | Games | Dates |
|---|---|---|---|---|---|---|---|
| NBA | 13615 | 13123 | 0 | 4617 | 8506 | 393 | 55 |
| NFL | 5910 | 5887 | 392 | 4992 | 503 | 111 | 41 |
| NHL | 2203 | 2180 | 0 | 702 | 1478 | 372 | 51 |
| NCAAB | 17478 | 13721 | 1702 | 6920 | 5099 | 2677 | 178 |
| NCAAF | 10816 | 7953 | 444 | 7509 | 0 | 1078 | 58 |
| MLB | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

**Split-composition finding:** NBA and NHL have 0 train rows; NFL train/test are player props while NFL holdout is game lines; NCAAF has 0 holdout; MLB has 0 rows. All findings are per sport; no cross-sport pooling is used.

## 2. Features, classes, outcome math and diagnostic baseline

- `ask`, `bid`, `mid=(bid+ask)/2`, `spread=ask-bid`; `leg_type` in game_total/game_team/player_no/player_yes; `side` yes/no; `qb=quote_minutes_before_start`.
- `fee = 0.07*ask*(1-ask)`; `profit = outcome_hit - ask - fee`; `gap = hit - ask`; `Brier(mid)=mean((hit-mid)^2)`; fees are never multiplied by 100.
- Classes for the CLA-798 haircut diagnostic (fit per sport only): NCAAB all rows -> `NCAAB`; otherwise `player_yes` -> `PROT_YES_SUB96_PROXY` (all 85-95, tag unverified); `player_no` -> `PLAYER_NO_CEIL`; game lines -> `GAME_YES`/`GAME_NO`.
- `h_c = sum(y-ask)/(n+50)` fit on training rows only per sport and class; `cal_p = clip(ask + h_c, 0.01, 0.995)`. Clustered SE uses `sqrt((G/(G-1))*sum_g(S_g-n_g*m)^2/n^2)` over games and dates; `SE_max` is the larger.

### Baseline by sport and split

| Sport | Split | n | Games | Dates | Hit | Ask | Gap | Brier | Profit | SE_profit_max | t_profit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | train | 0 | - | - | - | - | - | - | - | - |
| NBA | test | 4617 | 248 | 33 | 0.8869 | 0.9066 | -0.0196 | 0.0996 | -0.0255 | 0.0084 | -3.03 |
| NBA | holdout | 8506 | 145 | 22 | 0.8940 | 0.9019 | -0.0080 | 0.0940 | -0.0141 | 0.0062 | -2.29 |
| NFL | train | 392 | 7 | 2 | 0.9107 | 0.9094 | +0.0013 | 0.0807 | -0.0044 | 0.0238 | -0.18 |
| NFL | test | 4992 | 65 | 27 | 0.9028 | 0.9060 | -0.0031 | 0.0870 | -0.0090 | 0.0074 | -1.21 |
| NFL | holdout | 503 | 39 | 12 | 0.9066 | 0.9039 | +0.0027 | 0.0836 | -0.0033 | 0.0208 | -0.16 |
| NHL | train | 0 | - | - | - | - | - | - | - | - |
| NHL | test | 702 | 232 | 32 | 0.9017 | 0.8934 | +0.0083 | 0.0880 | +0.0017 | 0.0116 | +0.15 |
| NHL | holdout | 1478 | 140 | 19 | 0.8884 | 0.8973 | -0.0089 | 0.0992 | -0.0153 | 0.0104 | -1.48 |
| NCAAB | train | 1702 | 900 | 131 | 0.8954 | 0.9007 | -0.0053 | 0.0914 | -0.0115 | 0.0117 | -0.98 |
| NCAAB | test | 6920 | 1103 | 28 | 0.8895 | 0.9036 | -0.0142 | 0.0973 | -0.0202 | 0.0054 | -3.75 |
| NCAAB | holdout | 5099 | 674 | 19 | 0.8919 | 0.9054 | -0.0135 | 0.0956 | -0.0194 | 0.0059 | -3.29 |
| NCAAF | train | 444 | 334 | 15 | 0.9122 | 0.9036 | +0.0086 | 0.0794 | +0.0026 | 0.0162 | +0.16 |
| NCAAF | test | 7509 | 744 | 43 | 0.8852 | 0.8979 | -0.0127 | 0.1006 | -0.0191 | 0.0067 | -2.85 |
| NCAAF | holdout | 0 | - | - | - | - | - | - | - | - |
| MLB | train | 0 | - | - | - | - | - | - | - | - |
| MLB | test | 0 | - | - | - | - | - | - | - | - |
| MLB | holdout | 0 | - | - | - | - | - | - | - | - |

## 3. Failure-mode review: protected proxies, player ceilings and start lead

**PROT_YES_SUB96 proxy ask bands (all player_yes rows; exact *PROT is unavailable and all asks <=0.95):**

| Sport | Split | Ask band | n | Hit | Ask | Gap | Brier |
|---|---|---|---|---|---|---|---|
| NBA | holdout | 85-89 | 931 | 0.8765 | 0.8707 | +0.0058 | 0.1078 |
| NBA | holdout | 90-92 | 613 | 0.9119 | 0.9088 | +0.0031 | 0.0806 |
| NBA | holdout | 93-95 | 359 | 0.9109 | 0.9393 | -0.0284 | 0.0812 |
| NFL | test | 85-89 | 391 | 0.8951 | 0.8683 | +0.0269 | 0.0950 |
| NFL | test | 90-92 | 121 | 0.9339 | 0.9098 | +0.0241 | 0.0623 |
| NFL | test | 93-95 | 24 | 0.9167 | 0.9404 | -0.0237 | 0.0757 |
| NHL | holdout | 85-89 | 1 | 1.0000 | 0.8600 | +0.1400 | 0.0210 |

Read this as a proxy failure-mode check, not a *PROT verdict: the public export has no *PROT tag, no 96c+ rows, and no sub-80c rows (min ask 0.85); CLA-798's sub-80 warning and 96c+ anchor evidence remain prior-report findings to test on tagged data. Player NO ceilings are shown in the class-haircut table; the standing live trap ban remains.

**Quote-lead start guard proxy:** `qb<15` versus `qb>=15` is a proxy because the export has lead time, not start/fill timestamps. `QUOTE15` rejects short-lead legs; `START_GUARD` in the prototype flags `0<=lead<15m` and vetoes `lead<0` when actual `start_utc` and `fill_ts` are supplied (worked example §6).

## 4. Two-sided counterfactuals: misses removed versus winners lost

For every variant: `misses_removed` = baseline misses rejected; `winners_lost` = baseline winners rejected; `net_hits` = misses_removed - winners_lost; `hit_delta` = variant hit rate - baseline hit rate. A hit-rate rise is not automatically a win: the denominator shrinks. Ledger records every variant per sport and split.

| Sport | Split | Selected fix | n | Hit | Misses removed | Winners lost | Net hits | Hit delta | Profit |
|---|---|---|---|---|---|---|---|---|---|
| NBA | train | VETO_PLAYER_YES | 0 | - | 0 | 0 | 0 | - | - |
| NBA | test | VETO_PLAYER_YES | 4617 | 0.8869 | 0 | 0 | 0 | +0.0000 | -0.0255 |
| NBA | holdout | VETO_PLAYER_YES | 6603 | 0.8938 | 201 | 1702 | -1501 | -0.0001 | -0.0159 |
| NFL | train | FIX_FLOOR93_TIGHT | 85 | 0.9647 | 32 | 275 | -243 | +0.0540 | +0.0188 |
| NFL | test | FIX_FLOOR93_TIGHT | 1258 | 0.9300 | 397 | 3337 | -2940 | +0.0272 | -0.0141 |
| NFL | holdout | FIX_FLOOR93_TIGHT | 143 | 0.9510 | 40 | 320 | -280 | +0.0445 | +0.0066 |
| NHL | train | VETO_PLAYER_YES | 0 | - | 0 | 0 | 0 | - | - |
| NHL | test | VETO_PLAYER_YES | 702 | 0.9017 | 0 | 0 | 0 | +0.0000 | +0.0017 |
| NHL | holdout | VETO_PLAYER_YES | 1477 | 0.8883 | 0 | 1 | -1 | -0.0001 | -0.0154 |
| NCAAB | train | FLOOR95 | 162 | 0.9568 | 171 | 1369 | -1198 | +0.0614 | +0.0035 |
| NCAAB | test | FLOOR95 | 743 | 0.9341 | 716 | 5461 | -4745 | +0.0446 | -0.0193 |
| NCAAB | holdout | FLOOR95 | 537 | 0.9236 | 510 | 4052 | -3542 | +0.0317 | -0.0297 |
| NCAAF | train | FLOOR93 | 116 | 0.9569 | 34 | 294 | -260 | +0.0447 | +0.0135 |
| NCAAF | test | FLOOR93 | 1758 | 0.9369 | 751 | 5000 | -4249 | +0.0517 | -0.0060 |
| NCAAF | holdout | FLOOR93 | 0 | - | 0 | 0 | 0 | - | - |
| MLB | train | VETO_PLAYER_YES | 0 | - | 0 | 0 | 0 | - | - |
| MLB | test | VETO_PLAYER_YES | 0 | - | 0 | 0 | 0 | - | - |
| MLB | holdout | VETO_PLAYER_YES | 0 | - | 0 | 0 | 0 | - | - |

Selection rule (training only): eligible variants need train support >=max(30, 5% of that sport's baseline train rows) and positive train hit delta; choose highest train hit delta, tie-break higher hit, lower Brier, larger net hits/n. If none qualifies (or zero train rows), fallback is pre-specified `VETO_PLAYER_YES` (the CLA-798 under-96 protected proxy failure). NBA/NHL/MLB use the fallback. No test/holdout outcome enters selection.

**Full ledger:** 16 variants x 6 sports = 96 rows in `variant_ledger.csv`. The variants span protected proxies, player ceilings, ask floors 90/93/95, spread caps 2/3c, quote lead 15/30m, and four combined fixes. The counterfactual table is the place to see both sides: a fix that looks good on hit rate but loses more winners than misses is explicitly identified by negative `net_hits`.

## 5. Per-sport class-haircut walk-forward diagnostic (CLA-798 §4.2)

Haircuts are fit per sport and class on training rows only with k=50; no cross-sport pooling. `cal_p` is clipped to [0.01,0.995]. Brier is compared on every split.

| Sport | Class | Train n | Haircut h |
|---|---|---|---|
| NFL | PLAYER_NO_CEIL | 364 | +0.0024 |
| NFL | PROT_YES_SUB96_PROXY | 28 | -0.0063 |
| NCAAB | NCAAB | 1702 | -0.0051 |
| NCAAF | GAME_NO | 259 | +0.0010 |
| NCAAF | GAME_YES | 185 | +0.0149 |

| Sport | Split | n | Hit | Mean ask | Mean cal_p | Brier ask | Brier cal_p | Delta cal-ask |
|---|---|---|---|---|---|---|---|---|
| NBA | train | 0 | - | - | - | - | - | - |
| NBA | test | 4617 | 0.8869 | 0.9066 | 0.9066 | 0.0999 | 0.0999 | +0.0000 |
| NBA | holdout | 8506 | 0.8940 | 0.9019 | 0.9019 | 0.0940 | 0.0940 | +0.0000 |
| NFL | train | 392 | 0.9107 | 0.9094 | 0.9112 | 0.0806 | 0.0806 | -0.0000 |
| NFL | test | 4992 | 0.9028 | 0.9060 | 0.9075 | 0.0870 | 0.0871 | +0.0001 |
| NFL | holdout | 503 | 0.9066 | 0.9039 | 0.9039 | 0.0836 | 0.0836 | +0.0000 |
| NHL | train | 0 | - | - | - | - | - | - |
| NHL | test | 702 | 0.9017 | 0.8934 | 0.8934 | 0.0879 | 0.0879 | +0.0000 |
| NHL | holdout | 1478 | 0.8884 | 0.8973 | 0.8973 | 0.0993 | 0.0993 | +0.0000 |
| NCAAB | train | 1702 | 0.8954 | 0.9007 | 0.8956 | 0.0915 | 0.0914 | -0.0000 |
| NCAAB | test | 6920 | 0.8895 | 0.9036 | 0.8985 | 0.0975 | 0.0974 | -0.0001 |
| NCAAB | holdout | 5099 | 0.8919 | 0.9054 | 0.9003 | 0.0957 | 0.0956 | -0.0001 |
| NCAAF | train | 444 | 0.9122 | 0.9036 | 0.9104 | 0.0791 | 0.0790 | -0.0001 |
| NCAAF | test | 7509 | 0.8852 | 0.8979 | 0.9022 | 0.1008 | 0.1009 | +0.0002 |
| NCAAF | holdout | 0 | - | - | - | - | - | - |
| MLB | train | 0 | - | - | - | - | - | - |
| MLB | test | 0 | - | - | - | - | - | - |
| MLB | holdout | 0 | - | - | - | - | - | - |

Reading: the haircut is a small calibration correction, not a rescue; negative delta means cal_p improves Brier. With one dense class or no train rows (NBA/NHL/MLB), cal_p equals ask. This is a shadow diagnostic only; no class haircut is promoted.

## 6. Structural CLA-798 failure modes: prototype checks and worked examples

The public export has no fills, rungs, waves, start timestamps or sale labels, so these are exact prototype functions unit-tested on synthetic inputs and specified as shadow gates, not claimed as historical reconstruction:

- **Fill efficiency:** `ask_joint=prod(ask)`, `eff=fill_multiple*ask_joint`, `ev_ask_bound=eff-1`; `<0.50` -> `EFF_BLOCK`, `<0.75` -> `EFF_WARN`. Worked example: ten legs each ask 0.97 -> ask_joint 0.7374; fill multiple 1.00 -> eff 0.7374 (`EFF_WARN`, EV ceiling -26.3%); fill multiple 0.50 -> eff 0.3687 (`EFF_BLOCK`, EV ceiling -63.1%).
- **Dominated rungs:** rung A is dominated if a sibling has <= legs and >= fill multiple with one strict. Worked example: rungs W_100X(11 legs, 100x), W_250X(13, 250x), W_500X(15, 148x) -> W_500X dominated by W_250X. Prototype `dominated_rungs` returns this list; never promote a dominated rung.
- **Wave ceiling and single points of failure:** `wave_ceiling_ask=prod(shared legs on all rungs)`; a SPOF leg has ask<0.80 and sits on >=50% of wave stake. Worked example: three rungs share 11 legs, ten at 0.97 and one at 0.66 -> ceiling `0.97^10*0.66 = 0.4738`; the 0.66 leg is SPOF and kills all three stakes; builder switches player at the same tier, never tighter rung.
- **Start guard:** `lead_min=floor((start_utc-fill_ts)/60)`. `lead<0` -> `STARTED_BEFORE_FILL` (veto); `0<=lead<15` -> `START_GUARD` (warn). Worked example: fill 12:35 PT (20:35Z), start 20:40Z -> lead 5, `START_GUARD`; start 20:30Z -> lead -6, `STARTED_BEFORE_FILL`. This reproduces the CLA-798 OKC@HOU timing example.
- **Held-ticket label fix:** `held_ticket_won(results) = all(results)`; a sale price or `ticket_won` flag never overrides a missed leg. Worked example: 44/45 legs hit -> held false even if sold for $99.74; 10/10 -> true. Post-mortem uses held-to-settlement legs only.
- **Dabble 16 lint:** exactly 16 legs; NCAAB, non-core sports, unverified/protected YES issues and game caps are reported; game cap is a parameter (default 3) not a tested value. Fewer than 16 returns `LEG_COUNT_15_NOT_16`, never pads.

## 7. Pre-bet/post-mortem prototype and shadow schema

**Pre-bet:** compute `eff`, `EFF_WARN/EFF_BLOCK`, dominated rungs, wave ceiling, SPOF list, class haircut/cal_p, and start guard on the dry-run candidate before acceptance. A SPOF or capped safer rung switches to a different player at the same tier; never a tighter rung. **Post-mortem:** count unique legs once, use held-to-settlement labels (not sale flags), split by sport, class, action, and failure reason; report hit, ask, calibration gap, Brier, mean profit after fee, n, game/date clustered SE and the larger SE; never pool sports.

```text
cla834.leg.v1: schema, snapshot_utc, sport, game, ticker, side, leg_type, class, ask, bid, mid, spread, quote_minutes_before_start, start_utc, fill_ts, lead_min, cal_p, haircut_h, flags[], veto, ticket_tag
cla834.ticket.v1: schema, snapshot_utc, ticket_tag, wave, sport, n_legs, stake_usd, payout_usd, fill_multiple, ask_joint, cal_joint, eff, eff_flags[], ev_ask_bound, start_flags[], n_veto_legs, held_won, leg_results[]
cla834.wave.v1: schema, snapshot_utc, wave, sport, rungs[], stake_usd, unique_legs, legs_on_all, wave_ceiling_ask, dominated_rungs[], single_points_of_failure[], top_kill_legs[]
```

**Pseudocode:**

```text
for candidate in dry_run:  # pre-bet
    t = ticket_features(candidate)  # ask_joint, eff, ev_ask_bound, start_guard, cal_p
    if any leg.veto: mark REBUILD
    if EFF_BLOCK in eff_flags: mark REQUOTE_OR_SKIP
    if any leg.flag in (START_GUARD, STARTED_BEFORE_FILL): START_GUARD / veto
for wave in waves:
    for spof in wave.single_points_of_failure: builder.swap_player_same_tier(spof)
    for rung in wave.dominated_rungs: drop_or_requote(rung)
post_mortem: unique legs; held_won = all(leg_results); score by sport/class/action; report n, hit, ask, gap, Brier, profit, SE_max
```

## 8. Promotion criteria, risks and recommended next tests

- **Promotion bar:** forward walk-forward t>=3 on a pre-registered metric with larger game/date clustered SE, one untouched holdout, every variant counted, Blaine's approval. Current status: **0 promotions**; `PROMOTION_STATUS = NONE`.
- **Process gates:** exact *PROT on every YES player prop; Protected Picks enabled; Dabble exactly 16 legs; same-tier player switch when a safer rung is capped; no live placement path in this prototype.
- **Risks:** (1) Public export has no *PROT, fill/payout/rung/wave, start timestamps or sale labels; structural gates are prototype-tested only. (2) All player_yes rows are below 96c and untagged, so the protected failure mode is represented only by a proxy. (3) Train/test composition shifts by sport and NBA/NHL/MLB have no training rows; fallback selection is not fitted. (4) Hit-rate counterfactuals can improve by discarding volume while losing winners; always report misses_removed, winners_lost and net_hits together. (5) Fill efficiency is an arithmetic EV ceiling only when asks are >= true p and legs independent; correlation can worsen it.

**Recommended next tests:** (T1) join the safety export to real fills/rungs/waves and reproduce fill-eff, dominated-rung and wave-ceiling flags on the next 10 slates. (T2) forward paper-log `cla834.*` shadow records and verify SPOF/eff flags against held-to-settlement outcomes with t>=3. (T3) collect tagged *PROT YES rows at 96c+ and below 96/80c per sport; test the sub-80 warning and 96c floor before any veto loosens. (T4) measure actual start-source error against ESPN/Odds commence and replace the 15-minute placeholder. (T5) run per-sport class-haircut walk-forward on real ticket legs once tag/status fields exist; require t>=3 and no cross-sport pooling. (T6) audit Dabble 16-leg slips with `lint_dabble_slip` on real Dabble legs and test exact-16/game-cap behavior. (T7) post-mortem freeze any class/sport calibration cell whose residual exceeds 2pp for two consecutive weeks.

## 9. Limitations

- All historical metrics are from the public Kalshi 85-95 pregame export; no real market data beyond it, no database, no network. Synthetic prototype tests are not historical findings. No real out-of-sample edge, no 75%+ model accuracy proof and no near-perfect alt-line claim are made.
- `BASE_ALL` is a diagnostic panel, not a live ticket gate: it includes untagged player_yes proxy rows and omits the 96c+ anchor band, so it cannot authorize live selection. Live rules still require Protected Picks, exact *PROT, core-6, dollar stakes, dates <=2026-12-26 and no live placement.

