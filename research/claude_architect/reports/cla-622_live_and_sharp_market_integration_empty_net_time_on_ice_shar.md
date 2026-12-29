# CLA-622 — Live and sharp-market integration: empty-net time-on-ice share (NHL-10)

**Claude Architect, worker 3 · 2026-12-28 05:30–06:00 PT · research/spec/prototype only**

Catalog row: NHL-10, "Empty-net time-on-ice share" (`research/discovery/niche_micro_stats_catalog.md`). This is the sixth NHL-10 brief. Earlier ones: CLA-158 (walk-forward, null), CLA-248 (prototype, null forward day), CLA-343 (leg rules), CLA-437 (post-mortem), CLA-529 (cross-sport). This brief adds three layers the others left out: **live in-game state**, **sharp pre-game steam** and **goalie/injury news**.

Hard rules kept: no SQLite opened, no parquet read, no network access, no production code touched, no bets, no RFQs, no daemon restarts, no git commit or push. No game dated 2026-12-27 or later was read (every extract filters on Pacific date `< 2026-12-27`). Python was refused in this runner ("requires approval"), so all analysis ran as inline jq. The Python prototype beside this report was **never executed**.

---

## 0. Verdict (read this first)

1. **Live state is where empty-net time matters, and there it matters a lot.** At 57:00 with a one-goal lead, the leader goes on to win by 2+ in **38.5%** of games (n 218). A clock model with no empty-net branch says 11.7%. With empty-net goals removed the rate is 3.7%. With a two-goal lead at 57:00 the leader extends to 3+ in **59.1%** of games (n 110), against 11.7% for the clock model. With a one-goal lead at 57:00, at least one more goal is scored in **59.2%** of games; without empty-net goals it would be 25.2%.
2. **A clock model without empty-net goals is badly wrong on the late-game NO sides.** In a chronological walk-forward (test Nov 16–Dec 26, 262 games), the Poisson clock model's 90%+ "at most one more goal" sides hit **74.2%** against 95.4% predicted (n 1,173). Its 90%+ "leader does not extend" sides hit **74.9%** against 94.0%. An empirical state-cell model fitted only on earlier games cuts late-state Brier by 0.078 ± 0.018 (extend) and 0.133 ± 0.022 (one more goal), with z of −4.3 and −6.0. In its own 90%+ band it still runs **2–4 pp hot**: 91.6% hit on 94.8% predicted, and 90.9% on 94.6%.
3. **The in-game Kalshi ask already prices the empty-net branch.** On 1,367 first-observation 85–99c sides (406 tickers, 28 games, Dec 9–13), the hit rate was 93.0% against an ask of 94.0% (−1.0 ± 1.5). The empty-net-aware model does not beat the mid (Brier 0.0634 against 0.0629). Where the model and the ask disagreed by more than 3c, the ask was closer both times. **No live value signal comes out of this. It works as a pricing reference and a safety gate only.**
4. **Sharp steam passes through. Goalie news is null.** On 317 games, the DraftKings open-to-close move in the no-vig favourite probability adds nothing beyond the close for any empty-net outcome. The largest |z| is 0.99 (favourite wins by 3+), and signs flip between halves. The totals-odds move adds nothing to over-the-close-total either (z 0.61). A backup goalie for either side, from the rolling No. 1 flag, is null beyond the close (all |z| ≤ 1.9, wrong or mixed signs).
5. **Staleness is the binding constraint, not the model.** From 57:00 with a two-goal lead, a goal comes within 60 s **32.3%** of the time, and 26.3% of the time it is an empty-net goal. With a one-goal lead the figures are 19.0% and 12.3%. The live state tape runs on a 45 s cadence with a median play age of 79 s (CLA-614). In those states a "current" state or quote is wrong about a third of the time. **Proposed hard gate: no live NHL game-line or player NO rating from 57:00 of P3 when the margin is 1–2, unless the state and quote are both ≤ 20 s old.** Today no feed meets that, so in practice it is a lockout.
6. **Pre-game legs: nothing changes.** Steam and news are null, and CLA-158 and CLA-248 already rejected a pre-game share tilt. The existing rules stand: NO spread over 1.5 and 2.5 never counts as 85%+ (CLA-343); switch game rather than step down from the over-3.5 rung; no empty-net haircut on `*PROT` YES floors. A star with 0 points at 55:00 is rescued only **4–18%** of the time (best case: leading by one, mostly via empty-net assists). This is post-mortem and monitoring information, because live cash-out stays locked OFF.

**Promotions: 0.** About 150 looks went into the multiple-testing ledger (§9). Three forward tests are registered: F622-1 (staleness lockout, shadow), F622-2 ("beyond-reach" late NO sides, a lead), F622-3 (empty-net-aware reference with a 3 pp band haircut, monitoring only).

---

## 1. Data, holdout and method

| Source | Rows | Window | Use |
|---|---:|---|---|
| `CLA-075_scripts/nhl_goals.jsonl` (NHL API play-by-play) | 600 games | Sep 29–Dec 22 | Goal times, empty-net and six-on-five flags |
| `CLA-248_scripts/stage1c_espn_goals.jsonl` (ESPN) | 317 games (11 used to extend to Dec 26) | Oct 28–Dec 26 | Goal times, empty-net label, scorer and assist name keys |
| `data/raw/grading/espn_nhl_*.json` pickcenter | 317 games | Oct 28–Dec 26 | **DraftKings open and close** moneyline and total odds (new extract `gl622.jsonl`) |
| `CLA-343_scripts/g343.jsonl` + `CLA-339_scripts/gm339.jsonl` | 611 / 317 joined | Sep 29–Dec 26 | Final score, empty-net goals by side, pulled seconds, ESPN↔NHL id map |
| `CLA-075_scripts/kq_join.jsonl` | 5,511 NHL in-game quotes | Dec 9–13 (28 games) | **In-game Kalshi spread and total bid/ask** with state and result |
| `CLA-060_scripts/gctx.jsonl` | 234 games joined | 2026-27 | Pre-game goalie context (rolling No. 1 flag) |
| `CLA-437_scripts/legs437_uniq.jsonl` | 1,890 unique placed NHL legs | Oct 13–Dec 26 | Placed game-line legs with ask and empty-net counterfactual |
| `CLA-613_scripts/asof2.jsonl` | 11,412 skater-games | Oct 28–Dec 26 | Prior points per game, used to pick each team's top-2 "stars" |
| `CLA-614_scripts/res_tape.json` | 79 tape games | Dec 9–23 | Live tape cadence and play age |

**Odds API 5M feed.** The Odds API snapshots on disk are zstd parquet and could not be read in this runner. The DraftKings open/close pair from ESPN is the sharp-steam proxy here. It catches the net pre-game move but not its timing. §5 gives the exact feed-side definition for when the 5M paths can be read (the CLA-606 runner has pyarrow).

**Live state panel (`st622.jsonl`, 17,108 rows).** For each of 611 games there is one row per clock checkpoint: every 300 s through 40:00, then every 60 s from 40:00 to 59:00. Each row holds the score at the checkpoint, the final score (shootout goal included, matching Kalshi settlement), and the regulation goals, empty-net goals and six-on-five goals still to come after the checkpoint. Validation: 200 of 611 games (32.7%) have an empty-net goal, against 32.4% in CLA-343. All 139 rows where score plus later regulation goals differ from the final score are overtime or shootout games (22.7%).

**Walk-forward.** There are three chronological test folds: Nov 16–30, Dec 1–12 and Dec 13–26. Each is trained on all games strictly before the fold start. Errors are clustered by game, because one game contributes up to 21 checkpoint rows.

**Models.**
- **M0 (clock, no empty net):** each team scores Poisson at the training non-empty-net regulation rate (2.88 goals per team per 60 minutes), independent. A regulation tie goes to OT/SO at 50/50 with margin 1 and total +1.
- **M2 (empirical state cell, empty-net-aware):** P(target | checkpoint T, lead L ∈ {1, 2, 3}) from training games, shrunk toward M0 with weight 20 games. Tied states and leads of 4+ are left out of scoring, because the targets are trivial there.

Targets, from the leader's side: **ext** = final margin ≥ L+1 (the leader extends: spread "over L.5" YES); **keep** = final margin ≥ max(L, 1) (the cushion holds); **add1** = at least one more goal; **add2** = at least two more goals.

---

## 2. What was already known (do not re-test)

- Pulled-goalie time is about 61 s per game and nearly unforecastable before the game (as-of r 0.11–0.12; moneyline r 0.08 for seconds, 0.18 for empty-net goals). A pre-game share tilt changed 90%+ Brier by about 0 (CLA-158, CLA-248).
- An empty-net goal happens in 32% of games, always by the winner. It makes **38% of 3+ margins**. The pool's normal-margin formula is generous on close games and conservative on heavy favourites (CLA-343).
- On placed tickets, empty-net goals killed only 2 of 255 losing tickets. 70% of pulled-goalie misses were player NO ceilings, which are now banned. The live exposure is **NO spread over 1.5 and 2.5** (34% of its misses were made by empty-net goals), and the over-3.5 rung hits 92% (CLA-437).
- The in-game Kalshi ask is calibrated at 90–99c. Confident clock models were wrong on overtime and late-run branches (CLA-075). In-game NHL totals are calibrated at 85c+ at the intermissions (CLA-613).

---

## 3. Live in-game results

### 3.1 L1 — state table (611 games, descriptive, all games pooled)

`res_L1_state_table.json`. "EN" = leader scores an empty-net goal after T. "ext cf" = extension with every empty-net goal removed. "Trail scores" = trailing team scores again in regulation. The L = 3 row pools leads of 3+, so its "ext" column is contaminated by bigger leads and is shown for reference only.

| Clock | Lead | n | EN after | Ext (fact) | Ext, no EN | Ext, M0 | Keep (fact) | Keep, M0 | 1+ more goals | 1+ more, no EN | 2+ more | Trail scores |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 40:00 | 1 | 209 | 30.1 | 42.1 | 25.8 | 34.2 | 76.1 | 76.6 | 91.9 | 83.7 | 79.9 | 63.6 |
| 40:00 | 2 | 154 | 42.2 | 50.0 | 27.3 | 34.2 | 64.3 | 65.8 | 100 | 89.0 | 72.7 | 70.8 |
| 50:00 | 1 | 206 | 36.9 | 41.7 | 16.5 | 26.2 | 80.1 | 84.1 | 78.6 | 57.8 | 56.8 | 42.2 |
| 50:00 | 2 | 129 | 48.8 | 51.9 | 21.7 | 26.2 | 75.2 | 73.8 | 90.7 | 63.6 | 40.3 | 45.0 |
| 55:00 | 1 | 207 | 35.3 | 37.7 | 7.7 | 17.3 | 85.0 | 90.4 | 66.2 | 37.7 | 38.6 | 30.4 |
| 55:00 | 2 | 121 | 59.5 | 54.5 | 8.3 | 17.3 | 81.8 | 82.7 | 83.5 | 38.0 | 21.5 | 29.8 |
| 57:00 | 1 | 218 | 38.1 | 38.5 | 3.7 | 11.7 | 90.4 | 93.7 | 59.2 | 25.2 | 29.4 | 22.0 |
| 57:00 | 2 | 110 | 62.7 | 59.1 | 2.7 | 11.7 | 87.3 | 88.3 | 76.4 | 20.9 | 10.9 | 18.2 |
| 58:00 | 1 | 213 | 36.6 | 36.2 | 0.5 | 8.4 | 90.6 | 95.6 | 55.4 | 20.7 | 24.9 | 20.2 |
| 58:00 | 2 | 88 | 50.0 | 47.7 | 1.1 | 8.4 | 86.4 | 91.6 | 63.6 | 17.0 | 5.7 | 15.9 |
| 59:00 | 1 | 161 | 22.4 | 23.0 | 0.6 | 4.5 | 93.2 | 97.7 | 37.3 | 14.9 | 14.9 | 14.3 |
| 59:00 | 2 | 110 | 30.9 | 27.3 | 0.9 | 4.5 | 90.9 | 95.5 | 40.0 | 13.6 | 4.5 | 12.7 |

What the table shows:
- **From 55:00 on, nearly all late extension is empty-net goals.** Removing them takes the extend rate from 37.7% to 7.7% at 55:00 (L1) and from 59.1% to 2.7% at 57:00 (L2). The clock model sits in between and is wrong for both the real world and the counterfactual.
- **The empty-net branch also lowers "keep" late.** At 58:00 with a one-goal lead the leader keeps the win 90.6% of the time, against M0's 95.6%. A trailing team at six-on-five scores more often than a flat rate allows (20.2% from 58:00).
- **Late totals.** "No more goals" (NO Over current + 0.5) at 57:00 with a one-goal lead is only 40.8%. "At most one more" (NO Over current + 1.5) is 70.6% (L1) and 89.1% (L2).

### 3.2 L2 — walk-forward: empty-net-aware cell model (M2) against the clock model (M0)

`res_L2_walkforward.json`. 4,061 test rows with lead 1–3 (262 games). "Late 1–2" = 55:00 or later, lead 1 or 2 (757 rows, 186 games). ΔBrier = M2 − M0, game-clustered.

| Target | Brier M0 → M2 (all) | ΔBrier all (z) | Brier M0 → M2 (late 1–2) | ΔBrier late 1–2 (z) |
|---|---|---|---|---|
| ext | 0.2630 → 0.2333 | −0.0296 ± 0.0094 (−3.2) | 0.3031 → 0.2250 | −0.0781 ± 0.0180 (−4.3) |
| keep | 0.1576 → 0.1552 | −0.0024 ± 0.0013 (−1.9) | 0.1089 → 0.1075 | −0.0014 ± 0.0015 (−1.0) |
| add1 | 0.2054 → 0.1507 | −0.0547 ± 0.0093 (−5.9) | 0.3625 → 0.2291 | −0.1334 ± 0.0223 (−6.0) |
| add2 | 0.2832 → 0.2173 | −0.0659 ± 0.0117 (−5.6) | 0.2318 → 0.1811 | −0.0507 ± 0.0119 (−4.3) |

High-band calibration, on the side the model favours (p ≥ 0.90):

| Target / side | M0 n · pred · hit | M2 n · pred · hit |
|---|---|---|
| ext, NO side (leader does not extend) | 374 · 94.0 · **74.9** | 95 · 94.8 · 91.6 |
| keep, YES side (cushion holds) | 699 · 94.2 · 89.0 | 445 · 92.8 · 90.6 |
| keep, late 1–2 | 604 · 94.2 · 88.1 | 352 · 92.6 · 90.3 |
| add1, NO side (no more goals) | 182 · 91.6 · **69.8** | 776 · 93.3 · 93.6 (mostly the YES side) |
| add2, NO side (at most one more) | 1,173 · 95.4 · **74.2** | 331 · 94.6 · 90.9 |
| add2, late 1–2 | 757 · 96.5 · **74.9** | 199 · 93.7 · 89.9 |

Reading: any live NHL rating that ignores the empty-net branch overstates late NO spreads and NO totals by **20 pp in its 90%+ band**. M2 fixes most of that. It still runs about 3 pp hot in its own 90%+ band (cells are thin, and the shrinkage pulls toward the overconfident M0), so a −3 pp band haircut belongs in any reference use (F622-3).

### 3.3 L3 — against the in-game Kalshi ask (the test that decides)

`kq622.jsonl` and `res_L3_kalshi_live.json`. Every NHL in-game spread and total quote from P1–P3 (Dec 9–13) is joined to M2, which is trained only on games before Dec 9. Each side's market price is its own ask, kept at 85–99c. "First observation" = the first quote per ticker, side and 5-minute block (cuts autocorrelation).

| Slice | n | Games | Ask | Mid | M2 | Hit | Hit − ask | Brier mid | Brier M2 |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| All rows | 2,074 | 28 | 94.1 | 93.1 | 93.6 | 92.9 | −1.2 ± 1.8 | 0.0641 | 0.0647 |
| First observation | 1,367 | 28 | 94.0 | 92.9 | 93.4 | 93.0 | −1.0 ± 1.5 | 0.0629 | 0.0634 |
| Late (50:00+) lead 1–2 | 48 | 9 | 94.3 | 93.3 | 93.9 | 97.9 | +3.6 ± 2.3 | 0.0227 | 0.0245 |
| M2 > ask + 3c | 203 | 28 | 90.6 | 90.0 | 95.3 | **88.2** | −2.4 ± 4.5 | 0.1032 | 0.1084 |
| M2 < ask − 3c | 257 | 27 | 92.5 | 90.1 | 85.0 | **90.3** | −2.2 ± 3.3 | 0.0815 | 0.0790 |
| Agree within 3c | 907 | 28 | 95.2 | 94.3 | 95.4 | 94.8 | −0.3 ± 1.4 | 0.0487 | 0.0488 |
| Quote age ≤ 60 s | 416 | 27 | 93.9 | 92.8 | 93.1 | 92.8 | −1.1 ± 1.5 | 0.0643 | 0.0662 |
| Quote age > 60 s | 951 | 27 | 94.0 | 92.9 | 93.6 | 93.1 | −1.0 ± 1.9 | 0.0623 | 0.0621 |

- **The ask is calibrated, and M2 does not beat the mid.** Where they disagree, the hit rate sits nearer the ask both ways (88.2 against ask 90.6 and model 95.3; 90.3 against ask 92.5 and model 85.0). This repeats CLA-075 and CLA-613: in live NHL states, treat a large model-over-ask gap as a model or feed error.
- **Late NO sides are the one lead** (§3.4 table). From 50:00 on, NO spread sides at 85c+ went 53 for 53 (16 games, ask 95.0) and NO total sides 41 for 41 (17 games, ask 94.8). Zero misses on 16–17 games is not a measurable edge: it is one week, and the game-clustered SE collapses when nothing misses.
- Quote age above 60 s made no difference **at 85c+**, because those sides are mostly far from the strike. The age effect lives in the empty-net-exposed states near the strike (§3.5), which the 85c+ filter mostly removes.

### 3.4 L4 — in-game NO sides by distance to the strike (P3, 80–99c, first observation)

`res_L4_kalshi_no_distance.json`. Distance = strike − leader's current margin (spread) or strike − current total (total).

| Market | Distance | Phase | n | Games | Ask | M2 | Hit | Hit − ask |
|---|---|---|---:|---:|---:|---:|---:|---|
| Spread NO | 1–2 goals | 40:00–49:59 | 33 | 19 | 84.6 | 85.5 | 81.8 | −2.8 ± 8.0 |
| Spread NO | 1–2 goals | 50:00+ | 27 | 14 | 90.5 | 91.8 | 96.3 | +5.8 ± 3.6 |
| Spread NO | 2+ goals | 40:00–49:59 | 103 | 23 | 95.9 | 97.7 | 96.1 | +0.2 ± 2.3 |
| Spread NO | 2+ goals | 50:00+ | 27 | 12 | 97.9 | 98.9 | 100 | +2.1 ± 0.3 |
| Total NO | 2+ goals | 40:00–49:59 | 109 | 23 | 93.1 | 94.5 | 97.2 | +4.2 ± 2.1 |
| Total NO | 2+ goals | 50:00+ | 36 | 15 | 94.2 | 95.8 | 100 | +5.8 ± 0.6 |
| Total NO | 1–2 goals | 50:00+ | 7 | 6 | 89.9 | 88.3 | 100 | — |
| Spread / Total NO | under 1 goal | 50:00+ | 2 + 2 | 2 + 2 | 93.5 / 86.5 | 81.6 / 69.4 | 100 | — |

The empty-net-exposed cells (distance under 1 goal late) hardly trade at 80c+: 4 sides in a week. Kalshi makers quote them below 80c, consistent with §3.1. The "beyond reach" cells (distance 2+ goals, or 1–2 goals after 50:00) look slightly under-priced. That is **F622-2**, a lead and not a rule.

### 3.5 Staleness hazard and pull timing

`res_T1_stale_hazard.json` (611 games) and `res_T2_pull_timing.json` (600 games, NHL API pulled seconds):

| Window | Lead | n | Goal within 60 s | Empty-net goal within 60 s | Goal within 120 s |
|---|---:|---:|---:|---:|---:|
| 54:00–56:59 | 1 | 636 | 6.8 | 0.0 | 14.0 |
| 54:00–56:59 | 2 | 356 | 14.0 | 2.5 | 33.4 |
| 57:00–59:00 | 1 | 431 | 19.0 | 12.3 | 35.3 |
| 57:00–59:00 | 2 | 198 | **32.3** | **26.3** | **52.7** |

| Margin at 55:00 | n | Trailer pulls goalie | Median pulled s (if pulled) | p90 |
|---:|---:|---:|---:|---:|
| 1 | 203 | 92.1% | 82 | 130 |
| 2 | 121 | 94.2% | 95 | 184 |
| 3 | 88 | 62.5% | 93 | 201 |
| tied | 114 | 52.6% | 28 | 117 (delayed penalties) |

The empty-net window is the last 1:20–3:00 of regulation, with a one- or two-goal margin. The live tape samples every 45 s and its median play age is 79 s (p90 85 s; CLA-614, 79 games). A state that old misses a goal in a third of late two-goal states. Staleness, not modelling, is what limits any live NHL leg here.

---

## 4. Sharp-steam and news results

### 4.1 S1 — DraftKings open → close steam beyond the close (317 games)

`res_S1_steam.json`. Logistic fit of outcome on [1, logit(close no-vig favourite p), steam per 10 pp]. Steam = close − open favourite probability (median |move| 2.1 pp, p90 4.8 pp). The early half is Oct 28–Nov 30 (217 games) and the late half Dec 1–26 (100).

| Outcome | Base rate | Steam coef (all) | z all | z early | z late |
|---|---:|---|---:|---:|---:|
| Favourite wins | 63.4 | +0.21 ± 0.41 | 0.53 | 1.40 | −1.27 |
| Favourite by 2+ | 39.1 | −0.20 ± 0.41 | −0.50 | −0.68 | 0.19 |
| Favourite by 3+ | 26.2 | −0.46 ± 0.46 | −0.99 | −1.03 | −0.24 |
| Favourite empty-net goal | 23.0 | −0.13 ± 0.46 | −0.27 | −0.48 | 0.12 |
| Underdog empty-net goal | 12.9 | −0.01 ± 0.57 | −0.02 | −0.31 | 0.47 |
| Any empty-net goal | 36.0 | −0.10 ± 0.40 | −0.23 | −0.64 | 0.48 |
| Over close total (total-odds steam; 261 games, same line) | 52.5 | +0.35 ± 0.58 | 0.61 | 0.65 | 0.21 |

**Steam passes through.** Nothing reaches |z| 1.5 and every sign is unstable. The close favourite probability itself carries the favourite's empty-net goal only weakly (0.66 ± 0.47 logit per logit), which repeats CLA-248.

`res_S3_mlsteam_totals.json`: moneyline steam toward the favourite does not move the total either. Over-the-close-total rates are 50.5% toward (n 109, market 50.0), 57.1% flat (147, 50.3) and 42.6% away (61, 50.2).

### 4.2 S2 — placed Kalshi NHL game-line legs by steam bucket

`res_S2_placed_gameline_steam.json`: CLA-437 unique placed legs joined to `g622` with an ask (game-clustered).

| Family | Steam bucket | n | Games | Ask | Hit | Hit − ask | Empty-net-made misses |
|---|---|---:|---:|---:|---:|---|---:|
| NO spread | toward favourite | 21 | 18 | 80.6 | 71.4 | −9.2 ± 9.2 | 2 |
| NO spread | flat | 26 | 21 | 81.5 | 80.8 | −0.8 ± 7.4 | 1 |
| NO spread | away | 12 | 8 | 78.7 | 83.3 | +4.7 ± 10.1 | 1 |
| NO total | toward favourite | 24 | 20 | 84.0 | 66.7 | −17.3 ± 10.5 | 2 |
| NO total | flat | 27 | 23 | 83.3 | 88.9 | +5.6 ± 5.9 | 1 |
| NO total | away | 10 | 9 | 83.3 | 90.0 | +6.7 ± 10.2 | 0 |
| YES total | toward favourite | 17 | 12 | 84.1 | 100 | +15.9 ± 1.0 | — |

The "toward favourite → more goals" pattern on placed NO totals (z −1.65) **does not appear in the population** (§4.1, S3). The placed legs are a selected, reused sample, and the S2 cells are mutually dependent. This goes in the ledger as noise. It is not a veto.

### 4.3 N1 — goalie news (backup start) beyond the close (234 games)

`res_N1_goalie_news.json`. Logistic fit of outcome on [1, logit(close favourite p), favourite backup, underdog backup]. "Backup" = the rolling No. 1 did not start (CLA-060 `gctx`, built strictly from earlier games).

| Outcome | Favourite backup: coef (z) | Underdog backup: coef (z) |
|---|---|---|
| Favourite wins | +0.12 (0.42) | +0.09 (0.30) |
| Favourite by 2+ | −0.28 (−0.99) | −0.52 (−1.87) |
| Favourite by 3+ | −0.52 (−1.61) | −0.04 (−0.11) |
| Favourite empty-net goal | −0.10 (−0.32) | −0.43 (−1.37) |
| Underdog empty-net goal | +0.45 (1.10) | −0.30 (−0.72) |

Null, and the underdog-backup sign is the opposite of "a backup concedes more". The close is posted after goalie confirmation (BP-85 requires both goalies CONFIRMED at T−90), so the news is already in the price. **Keep BP-85 as a gate (timing and void protection). There is no boost.**

---

## 5. Integration spec: timing, staleness checks, gates and boosts

### 5.1 Feature definitions (exact)

| Feature | Definition | Source and timing |
|---|---|---|
| `T` | Game seconds elapsed = 3600 − `sec_remaining` (P1–P3; OT is out of scope) | Live tape row, ≤ 45 s cadence |
| `L` | abs(home score − away score) at the tape row | Tape; cross-check against the Kalshi quote's state |
| `dist` | Spread: strike − selected team's current margin. Total: strike − current total | Ticker strike (`KXNHLSPREAD-…-TEAMk` = over k−0.5; `KXNHLTOTAL-…-k` = over k−0.5) |
| `en_window` | `T ≥ 3240` (54:00) **and** `L ∈ {1, 2}` | Derived |
| `en_hot` | `T ≥ 3420` (57:00) **and** `L ∈ {1, 2}` | Derived (goal-within-60 s 19–32%) |
| `state_age_s` | now − `fetched_at` of the last tape row; also `last_play_age_s` | Tape |
| `quote_age_s` | now − time of the last Kalshi quote snapshot for the ticker | Quote feed |
| `p_m2` | Empirical state-cell probability (§1), trained on games strictly before today, shrink weight 20, then −3 pp on the side above 0.90 | `state_cells_<asof>.json` |
| `steam_ml` | close − open no-vig favourite probability (DraftKings via ESPN today; Odds API 5M: last snapshot ≤ T−5 min minus the first snapshot ≥ T−24 h, median across sharp books) | Pre-game |
| `steam_tot` | Same for the over no-vig probability on an unchanged total line; a line change counts as ±1 per half goal | Pre-game |
| `gk_conf` | Both goalies CONFIRMED (BP-85) | DailyFaceoff / `near_tip`, T−90 |
| `star_zero_55` | A `*PROT` YES points floor whose player has 0 points at `T ≥ 3300` | Tape + ESPN box |

### 5.2 Rules (shadow; none promoted)

| ID | Leg class | Rule | Type | Evidence |
|---|---|---|---|---|
| R1 | Any live NHL spread, total, team total, or player points NO | If `en_hot` and (`state_age_s > 20` or `quote_age_s > 20`): **no rating, no placement** (`STALE_EN`) | Gate (veto) | §3.5: 19–32% goal within 60 s; tape 79 s median |
| R2 | Same | If `en_window` and `dist < 1` (strike within one goal of the current state, on the NO side): leg probability = `min(p_m2, mid)`, never counted as 85%+ | Cap | §3.1, §3.4 (makers price it below 80c) |
| R3 | Live NHL legs, all states | Leg probability = **mid**. `p_m2` is a reference only; flag a gap above 5c as `MODEL_FEED_CHECK`, never as value | Anchor | §3.3: ask calibrated, M2 does not beat mid |
| R4 | Pre-game NHL spread and total legs | No adjustment from `steam_ml`, `steam_tot` or goalie backup flags | No-op | §4.1, §4.3 |
| R5 | Pre-game NO spread over 1.5 / 2.5 | Never counts as 85%+; switch game rather than step down from the over-3.5 rung (CLA-343 and CLA-437 unchanged) | Existing | CLA-343, CLA-437 |
| R6 | `*PROT` YES points floors (pre-game) | No empty-net haircut (empty-net and six-on-five points are about 5% of 1+ floors) | No-op | CLA-437 |
| R7 | Post-mortem | Tag every live or late miss with `en_made`, `x6_made`, `state_age_s` at placement, `dist` and `en_window` | Audit | §3.5 |
| R8 | Tail-total boosters (NO Over 9.5) | No pre-game empty-net filter (91.2% with an empty-net goal against 91.0% without, CLA-158). Live monitoring only: from 8 goals at 55:00 the over-9.5 risk is 12.8%; from 9 it is 53% | Monitor | CLA-158 T11 |

There are **no boosts**. No live or pre-game state pushed a leg above its ask out of sample, except the F622-2 lead (one week, zero misses).

### 5.3 Timing

1. **T−24 h to T−90:** read the Odds API 5M paths for steam features (log only; R4 is a no-op). Pre-game legs follow the existing rules.
2. **T−90 to puck drop:** BP-85 goalie confirmation is required. An unconfirmed goalie blocks NHL legs (existing). No empty-net feature changes the leg probability.
3. **In-game, P1–P2:** if anything is placed live (live legs stay UNMODELED per `research/live_game/LIVE_LEG_STATUS.md`), R3 applies and the model is a reference only.
4. **P3, 50:00–54:00:** R2 begins to bite on near-strike NO sides.
5. **P3, 54:00–57:00 (`en_window`):** R2 is active; log the `p_m2` versus mid gap.
6. **P3, 57:00–60:00 (`en_hot`):** R1 lockout unless both feeds are ≤ 20 s old. With today's feeds that is a full lockout.
7. **Settlement + 1 h:** the post-mortem writes the R7 tags.

### 5.4 Pseudocode

```
def en_live_gate(leg, tape_row, quote, cells, now):
    T = 3600 - tape_row.sec_remaining
    if tape_row.period > 3: return GATE("OT_OUT_OF_SCOPE")
    L = abs(tape_row.home_score - tape_row.away_score)
    s = selected_team_margin(leg, tape_row)          # spread legs
    dist = leg.strike - (s if leg.market == "SPREAD" else tape_row.home_score + tape_row.away_score)
    en_window = T >= 3240 and L in (1, 2)
    en_hot    = T >= 3420 and L in (1, 2)
    state_age = now - tape_row.fetched_at
    quote_age = now - quote.ts
    if en_hot and (state_age > 20 or quote_age > 20):
        return GATE("STALE_EN")                       # R1
    mid = (quote.ask + quote.bid) / 2 on leg.side
    p_m2 = cells.prob(leg, T_grid(T), L, s, dist)    # trained on games before today
    if p_m2 > 0.90: p_m2 -= 0.03                     # F622-3 band haircut
    p_leg = mid                                       # R3
    flags = []
    if en_window and leg.side == "no" and dist < 1:
        p_leg = min(p_m2, mid); flags.append("EN_NEAR_STRIKE_CAP")   # R2
    if abs(p_m2 - mid) > 0.05: flags.append("MODEL_FEED_CHECK")
    return RATE(p_leg, flags, en_window, en_hot, state_age, quote_age, p_m2, dist)
```

The prototype `CLA-622_scripts/cla622_en_live_gate.py` (unexecuted) implements this with an offline cell builder and a `--selftest`.

### 5.5 Shadow output schema (`cla622.nhl10.live.v1`, one JSON line per leg evaluation)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla622.nhl10.live.v1` |
| `ts` | str (ISO, PT) | Evaluation time |
| `event_id`, `ticker`, `side` | str | Kalshi leg |
| `market` | str | `SPREAD`, `TOTAL`, `TEAMTOTAL` or `PLAYER_PTS` |
| `period`, `T`, `L`, `s`, `dist` | int/float | State at evaluation |
| `state_age_s`, `quote_age_s`, `last_play_age_s` | float | Staleness |
| `ask`, `bid`, `mid` | float | Side's quote |
| `p_m2`, `p_m2_raw`, `cell_n` | float/int | Reference model and cell size |
| `p_leg` | float | Probability used (R2/R3) |
| `gate` | str or null | `STALE_EN`, `OT_OUT_OF_SCOPE`, or null |
| `flags` | list | `EN_NEAR_STRIKE_CAP`, `MODEL_FEED_CHECK`, `BEYOND_REACH_LEAD` |
| `en_window`, `en_hot` | bool | State flags |
| `steam_ml`, `steam_tot`, `gk_conf` | float/bool | Pre-game context, log only |
| `cells_asof` | str | Training cut date of the state cells |
| `outcome`, `en_made`, `x6_made` | int/bool | Filled at post-mortem (R7) |

---

## 6. Impact by leg class

| Leg class | Effect of this brief | Practical rule |
|---|---|---|
| **Protected star floors** (`*PROT` YES points) | Pre-game: none (steam and news null; empty-net and six-on-five points about 5% of 1+ floors). Live: a star with 0 points at 55:00 is rescued **15.4%** when leading by 1 (12.8 of that via empty-net assists), 10.0% trailing by 1, 8.5% tied, 6.1% trailing by 2+, 3.6% leading by 2+ (`res_P1_star_floor_rescue.json`; 256 star-games, small cells) | No haircut. These are post-mortem tags only, because cash-out is locked OFF |
| **Right-tail breakouts** (points 3+, YES) | Empty-net points are a small share, and the pre-game tilt was null (CLA-158) | None |
| **Independent extreme tail-total boosters** (NO Over 9.5 and similar) | Empty-net goals do not decide over-9.5 (CLA-158). Live: from 8 goals at 55:00 the leg fails 12.8% of the time, from 9 it fails 53% | Keep the existing goalie / xG / referee filters; no empty-net filter |
| **Spread boosters** (NO over 1.5 / 2.5) | The empty-net-exposed class (CLA-437). Steam and news are null pre-game. Live: in the last 3 minutes with a 1–2 goal margin, the extension is empty-net-made 90%+ of the time | R2, R5; never 85%+; rung up to over-3.5 or switch game |
| **Dabble 16-leg slips** | Dabble NHL legs are pre-game player props; nothing in this brief changes them. Slips stay exactly 16 legs, and Blaine places them after goalie and injury reports (about 2:30 PM PT) | None |
| **Combo multiplier efficiency** | A late live leg near the strike is priced below 80c by makers (§3.4) and is a coin flip on the empty-net branch: poor multiplier value. Beyond-reach sides are cheap multipliers (2–6c of juice) but almost never miss | No live legs until F622-2 clears the LIVE_LEG_STATUS bar |
| **Pre-bet audit** | Add `en_window`, `en_hot`, `state_age_s` and `quote_age_s` to the immutable pre-bet snapshot of any in-game NHL leg | R1, R7 |
| **Post-mortem** | Tag `en_made` / `x6_made` with state age at placement; separate "feed was stale" from "empty-net branch" | R7 |

---

## 7. Promotion criteria and forward tests

Standing rule: promotion needs a forward t ≥ 3.0 on unseen dates, every tested version counted, one untouched holdout, and Blaine's yes. Live legs also need to beat the Kalshi ask on 30+ games and 150+ first-observation legs (`LIVE_LEG_STATUS.md`).

| ID | Hypothesis | Forward data | Pass bar | Status |
|---|---|---|---|---|
| **F622-1** | R1 lockout: legs evaluated with `en_hot` and state/quote age above 20 s have a worse hit − ask than fresh ones | Live tape + Kalshi quote snapshots from Dec 28 (log only) | 30+ `en_hot` games; stale-minus-fresh residual below 0 at t ≥ 2. Being a veto, it only needs Blaine's yes to turn on | Shadow |
| **F622-2** | Late (50:00+) in-game NO sides with distance ≥ 1 goal (spread) or ≥ 2 goals (total) at 85–98c beat their ask | Kalshi in-game quotes from Dec 28 (the archive is Dec 9–13 only) | 30+ games, 150+ first-observation sides, hit − ask > 0 at game-clustered t ≥ 3.0, and above ask in each of two disjoint date blocks | Lead (one week, 0 misses in 16–17 games) |
| **F622-3** | `p_m2` with the −3 pp band haircut is calibrated within 1.5 pp in its 85–90 and 90–97 bands | Live tape from Dec 28 | Calibration slope 0.9–1.1 and band error ≤ 1.5 pp on 150+ rows and 30+ games. A reference only: it can never override the mid (R3) unless it beats the mid's Brier at t ≥ 3.0 | Shadow |

What would kill each one: F622-1 is killed if stale and fresh residuals are equal on 50+ `en_hot` games. F622-2 is killed if any block is below the ask, or once 3+ misses land in the first 20 games. F622-3 is killed if the band error exceeds 3 pp on 100 rows.

---

## 8. Red team (Maya)

1. **Is the in-game ask test powered?** It covers 28 games in one week. The SE on the 85c+ residual is 1.5 pp, enough to rule out a 4 pp model edge but not a 1–2 pp one. M2 disagreeing with the ask and losing *both ways* is the stronger evidence. Do not cite the late-state +3.6 ± 2.3 as an edge.
2. **Zero-miss cells.** The F622-2 cells have a game-clustered SE that collapses toward 0 when nothing misses (±0.3, ±0.6). With 12–17 games, a one-sided 95% bound on the miss rate is about 18–23% of games having a miss. The cells can show nothing either way yet.
3. **Selection in S2.** The placed-leg NO total "toward favourite" cell (z −1.65) is drawn from reused legs on 20 games. The population check (S3, 317 games) is flat. That is the correct reading. Logging S2 as a lead would be a multiple-testing error.
4. **Steam proxy.** The DraftKings open/close pair from ESPN is one book and has no timestamps. Odds API 5M steam could still carry late-move information that the ESPN "close" misses. Earlier passes (CLA-594 NFL, CLA-607 NBA) found early moves pass through, while late moves near tip were untested or behaved differently. The 5M re-run is a Devon task (§10) and does not reopen a promotion.
5. **The L = 3 row in §3.1 pools leads of 3+.** It is reference only. The walk-forward drops leads of 4+, and the extend target there is not EN-sensitive anyway (EN 1.4–24%).
6. **Mixed sources.** NHL API goals (to Dec 22) and ESPN goals (Dec 23–26, 11 games) are pooled. ESPN has no six-on-five label, so `x6` is null for those 11 games. Only the trailing-scores column uses `x6`-free counts, so nothing changes.
7. **Shrinkage toward a bad prior.** M2 shrinks to M0, and M0 is badly overconfident late. That is the likely source of M2's 3 pp high-band overstatement. A better prior (adjacent-cell pooling) is a cheap fix, but it would be another tested version. It is not run here.
8. **Name-key star join (P1).** 256 star-games matched by letters-only name keys between ESPN plays and the ESPN box. Unmatched stars drop silently, which may bias toward players with simple names. The rates are indicative.

---

## 9. Multiple-testing ledger (this brief)

| Block | Looks | Best |z| | Promoted |
|---|---:|---:|---:|
| L1 state table (descriptive) | 24 cells | — | 0 |
| L2 walk-forward (4 targets × 2 ΔBrier + 6 bands each) | 32 | 6.0 (M2 vs M0, structural) | 0 (it is against M0, not the market) |
| L3 Kalshi live (all, first observation, sensitivity, 4 market-side cells, 3 gap cells, 2 age cells) | 13 | 1.6 | 0 |
| L4 distance cells | 9 | 2.0 (bounded by 0 misses) | 0 (lead F622-2) |
| S1 steam (7 outcomes × 3 fits) | 21 | 1.40 | 0 |
| S2 placed legs (7 families × up to 3 buckets) | 18 | 1.65 | 0 |
| S3 population check | 12 | — | 0 |
| N1 goalie (5 outcomes × 2 flags + 4 cells) | 14 | 1.87 | 0 |
| P1, T1, T2 descriptive | 13 | — | 0 |
| **Total** | **about 156** | | **0** |

---

## 10. Hand-offs

- **Devon:** (a) re-run S1 on the Odds API 5M paths (zstd parquet; the CLA-606-type runner has pyarrow), splitting steam into early (T−24 h to T−6 h) and late (T−6 h to T−5 min) parts; (b) replace M2's shrink prior with adjacent-cell pooling and log it as a new version; (c) wire the `cla622.nhl10.live.v1` shadow writer to the live tape for F622-1 and F622-3 (log only).
- **Maya:** audit F622-2 when the first 10 new games land; check that the "beyond reach" sides are not just the zero-goal tail of blowouts (cluster by game, not by side).
- **Sora (three contrarian hypotheses, for `research/dreamer/CONTRARIAN_BACKLOG.md`):** (1) *Hazard framing*: model the pull decision as a coach-specific survival process (time-to-pull by deficit and coach), because the empty-net hazard depends on who decides; (2) *Mirror*: the trailing team's six-on-five scoring makes the "keep" leg 3–5 pp worse than a clock model late, so a live YES-on-trailer team-total 1.5 leg may be under-priced at 54:00–57:00; (3) *Second-order microstructure*: makers widen or pull near-strike quotes in `en_window` (§3.4: only 4 such sides at 80c+). Quote disappearance itself may be a faster pull signal than the 45 s tape.

---

## 11. Files (`research/claude_architect/reports/CLA-622_scripts/`)

| File | Rows | Content |
|---|---:|---|
| `gl622.jsonl` | 317 | ESPN DraftKings open/close no-vig moneyline and over probabilities, totals, finals |
| `st622.jsonl` | 17,108 | Live state panel: 611 games × checkpoints; score, remaining goals, empty-net and six-on-five parts |
| `wf622.jsonl` | 5,083 | Walk-forward test rows with Y, M0, M2 for 4 targets |
| `kq622.jsonl` | 4,896 | In-game Kalshi NHL quotes (P1–P3) with the M2 probability for the quoted outcome |
| `g622.jsonl` | 317 | Game panel: favourite close/open p, final margin, empty-net goals, pulled seconds, totals |
| `res_L1_state_table.json` … `res_T2_pull_timing.json` | — | Every result table quoted above |
| `cla622_en_live_gate.py` | — | Unexecuted Python prototype (cell builder, gate, shadow writer, `--selftest`) |
| `README.md` | — | Every program, verbatim |

No result in this brief reads a game dated 2026-12-27 or later.
