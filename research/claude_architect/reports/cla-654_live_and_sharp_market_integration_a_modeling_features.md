# CLA-654 — Live and Sharp-Market Integration: A. Modeling & Features

**Worker:** Claude Architect, Worker 5 · **Date:** 2026-12-28, 06:30–06:50 AM PT
**Topic source:** `research/discovery/external_models_gap_audit_2026-12-23.md` §A (lines 23–27): (1) DARKO per-stat decay half-lives, (2) MoneyPuck NHL starting-goalie probability, (3) talent-adjusted xG, (4) Dimers team-total anchoring with usage-surge recalibration.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research, spec and prototype only. No bets, RFQs, SQLite, `-wal`/`-shm` files, production edits, daemon restarts, commits or pushes. No outcome for any game on or after 2026-12-27 was read.
**Personas:** Devon built the joins and the gate; **[Maya]** notes are the red-team audit.
**Scripts and outputs:** `research/claude_architect/reports/CLA-654_scripts/` (see its `README.md`). Every number below comes from inline `jq` runs in this session. `python3` needed approval in this runner, so the Python prototype (`cla654_modeling_live_gate.py`) was **desk-checked, not executed**. The jq stages are the reference implementation.

---

## 0. Bottom line

The brief asks how the four topic-A modelling features combine with live inputs: sharp-book steam, injury news (The Odds API 5-minute feed and ESPN status), and live in-game state. It also asks how that combination should gate or boost legs before placement. Five earlier briefs (CLA-190, 280, 378, 469, 561) already rejected all four features as leg probabilities in pregame tests. This brief checks the one thing they left open: whether a feature that is null on its own becomes useful when timed against steam, news or live state.

It does not. Topic-A features add nothing to the mid at any point in time; the time-based inputs only tell us when to re-quote.

1. **Model dissent × steam (T1, 14,303 NBA/NHL legs, walk-forward).** The production model leads the market. When the model sits 5+ points above the first mid, the mid rises 2c or more 28.8% of the time, against 12.8% when model and mid agree. By the last pre-tip quote the market has caught up: those legs hit 81.3% against a last mid of 79.1% (+2.3 pp, z 1.58). A walk-forward blend `mid + β·(model − mid)` changes Brier by −0.000047 ± 0.000059 overall and +0.00003 ± 0.00006 at mid ≥ 0.85 (15 folds, 9 better). On tight first quotes, model-above legs hit only +0.6 pp over the first ask, and only in the first half of the sample. **Null.** The one cell worth logging is up-steam against the model: model 5+ points below, mid up 2c or more. It hit −3.0 pp under the last mid (z −1.58, n 384), but by half it was −0.6 then −5.0. That makes it shadow lead **S654-1**, not a gate.
2. **Usage-surge news timing (T3, 14,498 NBA legs, 1,878 ESPN events).** A teammate with 20+ prior-10 minutes ruled Out stamps an event. When that news lands between the first and last quotes, the YES mid rises 1.8c, and the last mid is calibrated (YES +1.1 pp, z 0.67; NO +1.2 pp, z 1.0). When it lands after the tracker's last quote (539 legs, 31 games), the stale mid is still about right (YES +2.9 pp, z 1.09; NO −0.2 pp). Every pooled cell is within |z| ≤ 1.1. **The market absorbs the Dimers usage surge.** News is a hold-and-re-quote trigger, not a boost.
3. **The production model is often older than the news (T3b).** On 621 of 4,638 news-affected legs (13.4%, 30 games), the model snapshot predates the latest teammate-out news (median 22 minutes stale). Those legs hit +2.5 pp over the mid whichever way the stale model leaned (model below: +5.3; model above: +7.6). **A stale model carries no information.** Its fields must be display-only (`STALE_DISPLAY_ONLY`).
4. **NHL surprise backup goalies (T2, 2,082 tight NHL points legs, 99 games).** The opponent's No. 1 goalie was forecast to start (p ≥ 0.5) but did not in 372 legs. The mid did not reprice (drift −0.9c against −1.0c when the No. 1 started) and did not need to: NO legs hit 83.6% against 82.1% (+1.5 pp, z 0.76). The result is the same whether the last quote came before or within an hour of puck drop. **No goalie gate for skater points legs.** The CLA-190/280 goalie hold stays scoped to NHL team-goals legs (team totals and tail totals), and Dabble NHL legs keep the standing ~2:30 PM PT finalisation.
5. **Live in-game state.** In the CLA-628 halftime model, first-half points surprise carries only 0.066 (SE 0.025) into the second half. That matches the DARKO two-speed pattern: per-minute rates are slow, roles are fast. In-game legs hit about 85% whatever the ask (CLA-644), and in-play placements run −4.1 pp against the ask (CLA-641). **Topic-A features are pregame-only.** Live legs need a live probability, and the existing in-play block recommendation stands.
6. **A clock trap nearly produced two false leads [Maya].** The tracker extract stores times as PT wall-clock read as UTC, 8 hours behind true epoch; ESPN stamps are true epoch. My first T3 pass compared them raw. It produced "news before first quote, YES +7.7 pp (z 2.69)" and "news between, NO +2.6 pp", and both disappeared on the common clock. The fix is in the README, and both passes are counted in the ledger. Any production news gate must normalise clocks first (§5, `G3`).
7. **Gates, not boosts.** The deliverable is a shadow gate, `cla654.modeling_live.leg.v1` (§5). It fixes `p_leg` = tight last mid and emits process actions only: PASS, HOLD_REQUOTE, HOLD_SETTLE, HOLD_CONFIRM, BLOCK and NOT_EVALUATED, which never counts as a pass. It also logs topic-A fields for audit. There is no boost path.
8. **Multiple-testing ledger: 90 looks this brief, 0 promotions** (§8). The largest valid |z| was 1.65.

---

## 1. Scope, safety and inputs

| Input | Rows | Built by | Role here |
|---|---:|---|---|
| `CLA-645_scripts/e645.jsonl` | 32,356 legs (Dec 3–26) | CLA-645 | First/last pre-tip ask, bid, `cal_p`, `model_p`, model snapshot time, outcome |
| `CLA-114_scripts/ev.jsonl` | 1,878 events | CLA-114 | ESPN NBA status changes with ESPN stamp and prior-10 minutes |
| `CLA-190_scripts/nhl_goalie_start_wf.jsonl` | 3,184 team-games (to Dec 22) | CLA-190 | Walk-forward No.1 start probability and realised starter |
| `CLA-628_scripts/res_d3_player_halftime.json` | 2,347 player-games | CLA-628 | Halftime persistence coefficients (quoted) |
| `research/live_snipe/prewarm_pool.py` (read only) | — | production | Current phase, injury and ranking logic (§6) |

- **Sports actually tested:** NBA (player points, rebounds, assists and threes) and NHL (player points). These are the only player-prop series in the tracker extract with model fields. NCAAB rows in e645 are team markets and stay off live tickets. NFL, NCAAF and MLB have no tracker model snapshots, so for them §5 is a specification without a backtest. No soccer, tennis or UFC rows exist in any input.
- **Leakage controls.** Every feature is taken at or before its quote time. News events are counted only if stamped before tip. The goalie-start probability is the CLA-190 walk-forward forecast, and the realised starter is used only to define the "surprise" class, as an oracle upper bound. The walk-forward blend trains only on dates before the test date.
- **Statistic.** `gap = mean(y − p)`, `z = Σ(y − p)/√Σp(1−p)`, leg-level. Legs cluster by game (the T3 news classes span 25–100 games), so treat |z| < 2.5 as noise. The T1b blend uses a date-clustered SE.
- **Tight quote.** Width ≤ 5c at the last quote, last mid in [0.05, 0.98]. The `p_leg` used everywhere is the two-sided mid (CLA-273/274/378: the mid is the calibrated leg probability).

## 2. The clock trap (read before reusing any join)

`e645` `tip`, `t0` and `t1` come from `forward_tracker/log.jsonl` `logged_at`/`tip`, which are local −08:00 strings that CLA-645 parsed as `Z`. So they are true epoch − 28,800 s, and `mg` was shifted onto the same clock. ESPN `ev.d`/`tseen` are true epoch. For game 401910087, e645 has tip 1796317200 and ev has tip 1796346000, a difference of exactly 28,800 s.

| T3 cell (pooled) | Wrong clock: n, gap vs last mid, z | Correct clock: n, gap, z |
|---|---|---|
| News before first quote, YES | 557, +2.6 pp, z 1.61 (H1 +7.7, z 2.69) | 1,050, −0.8 pp, z −0.69 |
| News between quotes, NO | 639, +2.6 pp, z 1.78 (both halves +) | 920, +1.2 pp, z 1.00 (H2 +0.3) |
| News after last quote | 23 legs | 539 legs |

**[Maya]** The wrong-clock pass looked like two publishable Dabble "Less" and YES-floor leads, with a significant first-half cell and a both-halves-positive NO cell. Both were artefacts. The production prewarm pool has a related trap: CLA-303 found `start_utc` +3 h. Any news or staleness gate must assert that all timestamps share one base before comparing them. The prototype's docstring makes true epoch the contract.

## 3. Results

### 3.1 T1 — Model dissent × steam (features 1 and 4 as embodied in `model_p`)

`model_p` is the production per-stat projection. It already includes the minutes model, and per CLA-469 the production minutes forecast beats a 2-game half-life. So dissent from it is the most informative topic-A signal available at each quote. D0 = `mp0 − mid0`, buckets ±0.05. S = `mid1 − mid0`, buckets ±2c. Gap is measured against the last mid.

| Dissent at first quote | Steam | n | Hit | Mid first | Mid last | Gap vs last mid | z |
|---|---|---:|---:|---:|---:|---:|---:|
| agree | down | 1,419 | 0.824 | 0.847 | 0.810 | +1.4 | 1.38 |
| agree | flat | 7,961 | 0.861 | 0.852 | 0.853 | +0.8 | 1.98 |
| agree | up | 1,373 | 0.841 | 0.811 | 0.845 | −0.4 | −0.40 |
| model above | down | 338 | 0.689 | 0.704 | 0.667 | +2.3 | 0.90 |
| model above | flat | 1,517 | 0.736 | 0.732 | 0.732 | +0.4 | 0.39 |
| model above | up | 750 | 0.813 | 0.692 | 0.791 | +2.3 | 1.58 |
| model below | down | 581 | 0.788 | 0.834 | 0.795 | −0.7 | −0.42 |
| model below | flat | 2,544 | 0.826 | 0.831 | 0.831 | −0.5 | −0.75 |
| model below | up | 384 | 0.792 | 0.788 | 0.822 | −3.0 | −1.58 |

At last mid ≥ 0.85 (the anchor band), every cell is within |z| ≤ 1.49. The largest cells are agree/flat (n 4,645, +0.6 pp) and model below/up (n 137, −3.8 pp, z −1.44).

Reading:
- **The model predicts the direction of the market's move.** P(mid up 2c+) is 28.8% when the model is above, 10.9% when below and 12.8% when they agree. P(down 2c+) is 13.0%, 16.6% and 13.2%.
- **The market finishes the job.** Model-above legs hit +3.5 pp over the first mid but only +1.2 pp over the last mid (pooled across steam buckets). CLA-645 found the same: there is information in the model, and the move absorbs it.
- **Can we capture it by buying the first quote?** T1c restricts to tight first quotes (width ≤ 5c). Model-above legs then hit 74.0% against a first mid of 72.3% and a first ask of 73.3% (+0.6 pp vs ask, n 1,955). By half that is +2.1 then −0.2, and at mid ≥ 0.85 it is −1.0 pp vs ask (n 177). The catch-up happens on wide first quotes, which cannot be bought at the mid (CLA-643: 86% of first quotes are wider than 5c). **Null.**
- **Walk-forward blend (T1b).** β chosen on earlier dates from {0, 0.1, 0.2, 0.3, 0.5} settles at 0.1–0.2. ΔBrier vs last mid: all legs −0.000047 ± 0.000059 (Brier 0.13342 → 0.13337, n 14,303); mid ≥ 0.85 +0.00003 ± 0.00006 (0.07984 → 0.07987, n 6,548). **Null**, replicating CLA-645 p3b.
- **S654-1 (shadow): up-steam against the model.** Model 5+ points below the first mid and mid up 2c or more. Pooled −3.0 pp (n 384), Dec 3–12 −0.6 (n 174), Dec 16–26 −5.0 (z −1.95, n 210). This matches the late-half-only U-shape in CLA-469. Log it, do not act on it.

### 3.2 T3 — Usage-surge news timing (feature 4 × injury news)

Event: ESPN `new`/`chg` to `Out/OUT` for a teammate with prior-10 minutes ≥ 20, stamped before tip. Classes compare the event time with the leg's first and last tracker quote, on a common clock.

| News class | Side | n | Games | Hit | Mid first | Mid last | Gap vs last mid | z | Gap vs first mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| none | yes | 3,377 | 100 | 0.816 | 0.801 | 0.813 | +0.3 | 0.49 | +1.5 |
| none | no | 6,214 | 100 | 0.840 | 0.834 | 0.837 | +0.4 | 0.81 | +0.6 |
| before first quote | yes | 1,050 | 52 | 0.810 | 0.810 | 0.819 | −0.8 | −0.69 | 0.0 |
| before first quote | no | 1,892 | 53 | 0.828 | 0.821 | 0.823 | +0.4 | 0.52 | +0.6 |
| between quotes | yes | 506 | 29 | 0.836 | 0.807 | 0.825 | +1.1 | 0.67 | +2.9 |
| between quotes | no | 920 | 29 | 0.839 | 0.837 | 0.827 | +1.2 | 1.00 | +0.2 |
| after last quote | yes | 201 | 25 | 0.846 | 0.804 | 0.817 | +2.9 | 1.09 | +4.2 |
| after last quote | no | 338 | 31 | 0.814 | 0.818 | 0.816 | −0.2 | −0.11 | −0.4 |

By half, no cell keeps both sign and |z| ≥ 1.3 in both halves. The largest single-half cell is "after last quote", NO, H1: −6.3 pp, z −1.93, n 136, which flips to +3.9 in H2.

Reading:
- **News moves teammates' YES mids up about 1.8c, and that is the right size.** YES legs hit +2.9 pp over the pre-news mid and +1.1 pp over the post-news mid. The Dimers usage surge is real and priced. This agrees with CLA-602 and CLA-609: vacated chances are not inherited by finishers, and the market under-applies them to creators only at walk-forward t 1.5.
- **Stale-after-news is not a large loss on teammates.** YES legs priced before the news hit +2.9 pp over the stale mid, so the error runs in our favour on YES floors and is null on NO. The real stale-news loss is the player's own status: CLA-182…577 found the manual path skips the injury check, and CLA-650 found the prewarm injury gate fails open on `None`. Neither is a topic-A feature.
- **So the news action is HOLD_SETTLE plus re-quote, never boost.** CLA-114 measured that Kalshi lags ESPN by 10–20 minutes. The gate waits 20 minutes after a qualifying stamp, re-quotes, and uses the new mid.

### 3.3 T3b — Is the model fresher than the news?

| Model snapshot vs latest pre-quote teammate-out news | n | Games | Hit | Mid last | Gap | z | Model below: n, gap | Model above: n, gap | Median staleness |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| Model older than news | 621 | 30 | 0.845 | 0.821 | +2.5 | 1.65 | 140, +5.3 | 98, +7.6 | 22 min |
| Model newer than news | 4,017 | 59 | 0.824 | 0.823 | +0.2 | 0.31 | 992, −0.9 | 587, +2.0 | (347 min after) |

Reading: on 13.4% of news-affected legs, the production model had not refreshed since the news. Its dissent then points nowhere: legs beat the mid whether the model was above or below. When the model is fresh, its dissent has the expected sign (−0.9 below, +2.0 above) but stays inside the T1 null. **Rule:** if `model_generated < latest qualifying news`, set every model-derived field to display-only. That covers model_p, half-life projections, the minutes budget k240, and the CLA-280 F3 NB2 probability. Never use these fields for ranking or display "edge". Today `prewarm_pool.leg_rank_p` blends `best_p` 50/50 with the ask for pregame legs, without this check (§6).

### 3.4 T2 — NHL goalie-start surprise × quote timing (feature 2 × confirmation news)

Each tight NHL points leg (Dec 3–21) is joined to its opponent's goalie row. "Surprise backup" means the forecast said p(No.1) ≥ 0.5 and the No. 1 did not start. The median last quote is 1.0 hour before puck drop, and 1,121 of 2,082 legs were last quoted inside 1 hour. 2,041 legs are NO (player points ceilings); 41 are YES.

| Opponent goalie | Side | n | Games | Hit | Mid first | Mid last | Drift | Gap vs last mid | z |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| No.1 started | no | 1,098 | 78 | 0.828 | 0.836 | 0.826 | −1.0c | +0.2 | 0.19 |
| Backup, expected | no | 578 | 44 | 0.825 | 0.822 | 0.815 | −0.7c | +1.0 | 0.66 |
| Backup, surprise | no | 365 | 34 | 0.836 | 0.829 | 0.821 | −0.9c | +1.5 | 0.76 |
| (YES legs, all classes) | yes | 41 | — | — | — | — | — | n too small | — |

By last-quote timing, surprise-backup NO legs were +0.5 pp (z 0.16, n 163) when last quoted more than 1 hour before puck drop and +2.3 pp (z 0.87, n 202) within the hour. For No.1-started legs the figures were −1.3 and +1.3.

Reading: a surprise backup does not move skater points mids differentially (−0.9c vs −1.0c) and does not hurt NO legs. This replicates CLA-469 on placed legs (skater NO facing a backup hit 86.6% vs 82.8%). The CLA-280 team-level result still stands: a likely-backup start raises 5+ goals allowed from 13.7% to 18.0% (n 700). So the goalie hold belongs only on NHL team-goals legs, i.e. team totals and the tail-total NO boosters. Even there CLA-190 found NO Over 9.5 unaffected (Brier +0.0001 ± 0.0001 with the oracle starter). Its purpose is to avoid buying before confirmation, not to change the leg probability.

### 3.5 Live in-game state (features 1 and 4 in-play)

Not re-run; quoted with sources:
- **Rate persistence at halftime is small.** In CLA-628 `res_d3` (2,347 NBA player-games), H2 points − ½·ppg loads 0.066 (SE 0.025) on H1 points surprise. That is +0.049 before Dec 1 and +0.081 in December. This is the in-game face of DARKO's slow per-minute rate: one half of scoring moves the second-half forecast by about 7%.
- **Role/minutes is the fast channel.** CLA-602's halftime rebound re-price that scales λ by 0.8 when the player has 3+ first-half fouls is the only in-game role feature with support. CLA-611 found first-half whistle does not persist at team level.
- **Placement in-play is the loss, not the features.** In-game NBA legs hit about 85% whatever the ask (90–96c, z −2.98; CLA-644). Placements after start run −4.1 pp against the ask, −10 in the first 20 minutes (CLA-641). Fill asks for in-play legs run +5.6c over pregame.
- **Gate:** `G1_phase = BLOCK_INPLAY` for every topic-A consumer. Kalshi in-play legs remain a pending recommendation (CLA-641/644) awaiting Blaine. Prewarm already marks `prob_stale_pregame` and ranks live legs by ask (`prewarm_pool.py:1046`, `:1167-1173`). That is correct but is a ranking change, not a block.

## 4. Impact on each objective

| Objective | What topic A × live/sharp changes | Evidence |
|---|---|---|
| Protected star floors (`*PROT` YES, 96c+) | Nothing in probability. Re-quote after teammate news (YES mids move about +1.8c, priced). Model fields are display-only when stale. | T3, T3b; CLA-296/359/360 floor rule unchanged |
| Right-tail breakouts | No topic-A boost. Usage-surge news is priced on YES. The rung ladder mid is calibrated (CLA-378 §2.2). | T3; CLA-378 |
| Independent tail-total/spread boosters | NHL goalie hold only on team-goals legs before confirmation (`G5`). No change to BP-88 thresholds. Book move is absorbed (CLA-643). | T2; CLA-190/280/643 |
| Dabble 16 legs | Exactly 16. Rank by two-sided no-vig probability. NHL legs finalised after ~2:30 PM PT goalie reports. No goalie or news "Less" boost (S654-2 died on the corrected clock). | T2, T3, §2 |
| Combo multiplier efficiency | None. HOLD/re-quote adds latency but no markup (CLA-645: in-play legs widen RFQ markup +0.30 log, so G1 helps). | CLA-639/645 |
| Pre-bet audit | Log `news_class`, `model_fresh`, `steam_dir`, `model_dissent`, opponent goalie class. Report NOT_EVALUATED separately from PASS. | §5 |
| Post-mortem | Attribute misses to stale quote / news after quote / in-play / model stale. Expect almost none from topic-A fields. | §5.4 |

Dollar framing: none of these gates changes a leg's expected hit rate against the mid at placement, so they do not change ticket EV in calibrated-leg arithmetic. CLA-378's example still holds: a $2.50 ticket at a posted 250x from 92c legs is worth about −$1.74 in expectation. The gates' value is avoiding priced-in losses already measured elsewhere. CLA-645 measured screened 90c legs that then steam against at −5.4 pp vs the screening ask, and CLA-641 measured in-play placements at −4.1 pp. On a 70-leg ticket, one avoidable 5 pp leg costs about 5% of the ticket's win probability.

## 5. Specification

### 5.1 Timing

| Step | When | Inputs | Action |
|---|---|---|---|
| T-24h…T-6h screen | Pool build (`prewarm_pool --loop --interval-min 15`) | Kalshi quotes, model snapshot, Odds API consensus | Compute topic-A shadow fields. Never filter on them. |
| News watch | Continuous, at the 5-minute Odds API / ESPN cadence | ESPN status rows (true epoch), Odds API `last_update` per book | On a qualifying event (own player any status change; teammate b10 ≥ 20 to Out/GTD), mark affected legs `HOLD_SETTLE` for 20 minutes |
| NHL goalie window | Until confirmation, typically by about 2:30 PM PT (Dabble rule) | Confirmation feed (`tb.load_nhl_goalie_confirmations`) | Team-goals legs with opp p(No.1) ≤ 0.25 and unconfirmed → `HOLD_CONFIRM` |
| Placement check | Within 10 minutes before the order | Fresh quote (width ≤ 5c), latest news, model_generated | G0–G6 (§5.2); `p_leg` = tight mid |
| Tip | `now ≥ tip` | Odds API commence or Kalshi start (normalise clocks) | `BLOCK_INPLAY` for every topic-A consumer |

### 5.2 Gates (evaluated in order; any HOLD or BLOCK stops placement of that leg)

| Gate | Rule | Value | Source |
|---|---|---|---|
| G0 standing | YES player prop must be `*PROT`, ask ≥ 96c; player NO ceilings blocked on Kalshi (allowed on Dabble); NCAAB blocked on live tickets; ask ≥ 98c vetoed; one leg per player, ≤ 3 per game, ≤ 1 booster per game; switch player rather than tighten a capped rung | BLOCK | Standing orders; CLA-296/359/360/378 |
| G1 phase | `now ≥ tip` (true epoch) | BLOCK_INPLAY | CLA-641/644; T3.5 |
| G2 quote | width > 5c → HOLD_WIDE; quote age > 600 s → HOLD_REQUOTE; missing → NOT_EVALUATED | HOLD | CLA-607/637/645 |
| G3 news | qualifying event after the placement quote → HOLD_REQUOTE; event < 1,200 s ago → HOLD_SETTLE; no news source for the sport → NOT_EVALUATED | HOLD | T3; CLA-114 lag 10–20 min |
| G4 model fresh | `model_generated < latest qualifying news` → STALE_DISPLAY_ONLY (model fields not shown as edge, not used in rank) | label | T3b |
| G5 NHL goalie | team-goals legs only: unconfirmed and opp p(No.1) ≤ 0.25 → HOLD_CONFIRM; skater props: no gate | HOLD | T2; CLA-190/280 |
| G6 steam | adverse mid move ≥ 4c since screen and quote not freshly re-read → HOLD_REQUOTE | HOLD | CLA-640/645 |

There is no boost gate. No topic-A field may raise `p_leg`, rank a leg above a higher-κ leg, or justify a lower ask floor.

### 5.3 Feature definitions (logged, shadow only)

| Field | Definition |
|---|---|
| `mid_first`, `mid_last` | (ask + bid)/2 at the first quote inside T-24h and at the placement quote |
| `p_leg` | `mid_last` if width ≤ 0.05, else null (leg not placeable) |
| `model_dissent` | `model_p − mid_last` (side-specific model probability) |
| `steam_c`, `steam_dir` | 100·(`mid_last − mid_first`); down ≤ −2c, up ≥ +2c |
| `news_class` | none / before_first / between / after_last, for teammate Out events (b10 ≥ 20) relative to first and last quote, true epoch |
| `model_fresh` | `model_generated ≥ latest pre-quote qualifying news` |
| `opp_p_n1_start`, `opp_goalie_confirmed`, `opp_goalie_class` | CLA-190 logistic prior; confirmation flag; n1 / backup_expected / backup_surprise (graded after the game) |
| `k240` (NBA) | (240 / team projected minutes)^0.25 (CLA-190 minutes budget); display only |
| `S654-1` | `model_dissent ≤ −0.05` at first quote and `steam_dir = up` |

### 5.4 Shadow output schema `cla654.modeling_live.leg.v1`

```json
{"schema":"cla654.modeling_live.leg.v1","leg_id":"KXNBA3PT-26DEC03CLECHI-CHIBHIELD8-1:yes",
 "sport":"nba","market":"player_threes","side":"yes","slate":"2026-12-03",
 "tip_utc":"2026-12-04T01:00:00Z","t_first_quote_utc":"2026-12-03T14:12:20Z","t_last_quote_utc":"2026-12-03T23:09:56Z",
 "mid_first":0.905,"mid_last":0.905,"ask_last":0.91,"p_leg":0.905,"p_leg_source":"tight_mid_last",
 "model_p":0.9116,"model_generated_utc":"2026-12-03T22:47:14Z","model_dissent":0.0066,
 "steam_c":0,"steam_dir":"flat","news_class":"none","news_last_out_utc":null,
 "gates":{"G1_phase":"PASS","G3_news_requote":"PASS","G4_model_fresh":"PASS"},
 "shadow_flags":[],"action":"log_only","y":1}
```

This is row 1 of `CLA-654_scripts/shadow_cla654_nba_dec03_26.jsonl`, which holds 14,498 historical rows (graded; research only). Counts in that file: G3 HOLD 539, G4 STALE_DISPLAY_ONLY 621, S654-1 761. NHL rows add `opp_p_n1_start`, `opp_goalie_confirmed` and `opp_goalie_class`. Live rows written by a future logger must carry `y: null` and `graded_at: null` until settlement. Every gate value is one of PASS, HOLD_WIDE, HOLD_REQUOTE, HOLD_SETTLE, HOLD_CONFIRM, BLOCK, BLOCK_INPLAY, BLOCK_KALSHI_ALLOW_DABBLE, NOT_EVALUATED or STALE_DISPLAY_ONLY. The validator rejects any other value, any sport outside the core six, and any `action` other than `log_only`.

### 5.5 Prototype

`CLA-654_scripts/cla654_modeling_live_gate.py` (standard library only; **not executed**). `evaluate(leg)` implements G0–G6 and returns a schema record, `validate(rec)` checks it, and `selfcheck()` mirrors the shadow row above. Pseudocode:

```
for leg in candidate_pool:                       # pregame legs only
    q = fresh_quote(leg)                         # GET-only, true epoch
    rec = evaluate({..., quote: q, first_quote: leg.first_quote,
                    news_events: espn_events(team, since=leg.first_quote.ts),
                    model_p: leg.model_p, model_generated_ts: leg.model_generated,
                    goalie: nhl_goalie(leg) if nhl and team-goals market})
    shadow_log.append(rec)                       # always
    if any(v.startswith(("HOLD","BLOCK")) for v in rec.gates.values()):
        defer_or_drop(leg)                       # existing builder decides; no re-ranking
    p_leg = rec.p_leg                            # tight mid; topic-A fields never enter
```

## 6. Production observations (read only, no edits)

- `prewarm_pool.py:1040-1050` `leg_rank_p` ranks pregame legs by `0.5·best_p + 0.5·ask`. Topic-A and CLA-273/378 evidence says ranking should use the mid (or κ = ln(ask)/ln(mid)). The model half adds nothing, and on 13.4% of news-affected NBA legs the model is stale (T3b). Proposal for Blaine: rank by κ, and keep `best_p` for display only.
- `prewarm_pool.py:1161-1173` sets `phase` from Odds API `commence_time` when present and otherwise from the Kalshi occurrence time, which is labelled unreliable. Live legs keep model fields with `prob_stale_pregame`. That is correct, but phase must use true epoch, and a NOT_EVALUATED phase should not default to pregame (CLA-650).
- `prewarm_pool.py:537/556` drops a leg only if the player's own `injury_status` reads Out. Teammate news and status timing are not represented, and `None` passes (CLA-650). G3 needs an event timestamp per leg, not a status string.
- `tail_total_boosters.py:43`: `NHL_BACKUP_GP_SHARE = 0.50` while the comment says 40% (CLA-190 already noted this; still present).

## 7. Shadow leads and forward tests

| ID | Hypothesis | Current evidence | Forward test |
|---|---|---|---|
| S654-1 | Up-steam against a dissenting model (model ≤ −5 pts, mid +2c) over-states the last mid | −3.0 pp pooled (n 384), −0.6 / −5.0 by half | Log from today. Test on the first 300 flagged pregame legs after Dec 27, hit vs placement mid, game-clustered |
| F654-A | G3 HOLD_SETTLE + re-quote: legs re-quoted after news hit at the new mid | T3 between: +1.1 / +1.2 pp vs post-news mid | Forward log of legs placed within 20 min of an event vs after, by mid |
| F654-B | G5 goalie hold on NHL team-goals legs: pre-confirmation buys under-hit post-confirmation mids | Not testable on disk: the tracker logs no NHL team-market quotes (CLA-643) | Requires tracker logging of NHL team totals with quote time vs confirmation time |

**Dead (do not re-test without new data):** topic-A boosts at any timing; model-blend at last quote; goalie gate on skater props; usage-surge news as an edge; S654-2 (wrong-clock artefact).

## 8. Promotion criteria and multiple-testing ledger

A shadow item may be proposed to Blaine only when **all** of these hold:
1. Pre-registered rule, frozen before the forward window. The forward window starts after Dec 27, and the Dec 27+ holdout stays sealed for research. Forward data must be newly logged and graded after the rule is frozen.
2. At least 300 flagged legs from at least 40 games, on legs that pass G0 (ticket-eligible) or are Dabble-eligible.
3. Forward t ≥ 3.0 on hit − placement mid, game-clustered, same sign in both halves of the forward window.
4. Walk-forward Brier improvement over the tight mid with date-clustered SE, on single contracts first (paper).
5. Ticket-level replay showing a rescue count above the random-drop expectation (CLA-469 method).
6. Blaine has seen it and said yes. Until then, `action = log_only`.

Process gates (G1–G4) are not probability changes. They also need Blaine's sign-off before any production use, because they change placement timing.

**Ledger (this brief): 90 looks, 0 promotions.**

| Test | Looks | Max \|z\| | Result |
|---|---:|---:|---|
| T1 dissent × steam cells (2 bands × 9) | 18 | 1.98 (agree/flat, all band, +0.8 pp: overall calibration) | null |
| T1 S654-1 split-half | 2 | 1.95 | shadow |
| T1b walk-forward blend (all, hi) | 2 | ~0.8 | null |
| T1c model-above at tight first quote (2 bands + 2 halves) | 4 | 2.09 (H1 only) | null |
| T2 goalie class × side | 6 | 1.69 (YES, n 8) | null |
| T2 timing split | 6 | 1.00 | null |
| T3 wrong clock (8 pooled + 8 half + 4 market) | 20 | 2.69 | artefact, void |
| T3b wrong clock | 6 | — | artefact, void |
| T3 corrected (8 pooled + 12 half) | 20 | 1.93 (single half) | null |
| T3b corrected (2 + 4 sub-cells) | 6 | 1.65 | null (stale model display-only) |

With 90 looks, about 4.5 cells would reach |z| ≥ 2 by chance. We saw one valid cell at 2.09, in a single half, and one at 1.98 that reflects pooled calibration. That is consistent with no effect. Running topic-A totals: CLA-190 about 25, CLA-280 31, CLA-378 22, CLA-561 27, CLA-654 90, with 0 promotions across all of them.

## 9. Limitations and audit notes [Maya]

- **Clustering.** Most z's are leg-level. News classes span 25–100 games, so clustered z's would be smaller still; this strengthens the nulls and weakens S654-1.
- **Coverage.** The tracker logs quotes at irregular times, so "first" and "last" are tracker quotes, not the market's. "After last quote" means the tracker did not re-quote after the news, not that Kalshi did not. 539 legs is enough to show the stale cost on teammates is small, but not enough to rule out a 3 pp effect.
- **Goalie surprise uses the realised starter** as an oracle class. That favours finding an effect, and none appeared.
- **NFL, NCAAF, MLB** have no tracker model snapshots or ESPN event extracts on disk, so §5 is a spec there. For NFL, CLA-594 found Odds API early moves pass through and ESPN NFL injuries look-ahead, so G3 must use the ESPN stamp, not the snapshot time.
- **Books.** The pool has no per-leg book `last_update` (CLA-643: 171/171 legs lacked one) and `sharp_age_min` is cache-file age (CLA-635). A true Odds API staleness check (the Unabated "recency of move" idea, gap B6) needs `book_last_update` per leg first. G6 here uses Kalshi mid movement only.
- **Python prototype not executed.** jq is the reference implementation. The prototype's thresholds match the jq programs.

## 10. Files

| Path | Content |
|---|---|
| `CLA-654_scripts/README.md` | Inputs, clock trap, programs |
| `CLA-654_scripts/t1_dissent_x_steam.json`, `t1b_wf_dissent_blend.json`, `t1c_model_above_first_quote.json` | T1 outputs |
| `CLA-654_scripts/j654_nba_news.jsonl`, `t3_news_timing.json`, `t3b_model_fresh_vs_news.json` | T3 join and outputs (corrected clock) |
| `CLA-654_scripts/j654_nhl_goalie.jsonl`, `t2_nhl_goalie_cells.json`, `t2_nhl_goalie_timing.json` | T2 join and outputs |
| `CLA-654_scripts/shadow_cla654_nba_dec03_26.jsonl` | 14,498 historical shadow rows |
| `CLA-654_scripts/cla654_modeling_live_gate.py` | Prototype gate (not executed) |
