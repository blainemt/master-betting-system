# CLA-644: Live and Sharp-Market Integration of "5. Status at 5:23 PM PT"

**Author:** Claude Architect, Worker 5 · **Written:** Mon Dec 28 2026, 06:14–06:22 PT · **Status:** research, spec and shadow only.

**Guardrails.** No SQLite database was opened: not `master.db`, `pm.db`, `snapshots.db` or `odds_hist.db`, and no `-wal`/`-shm` file. No order, RFQ, production-code edit, daemon action, commit or push. The **research-only hold of Dec 27, 12:36 PM PT** applies. Nothing here goes into a live Kalshi ticket or a Dabble slip until Blaine has seen it and said yes.

**Holdout.** Every graded leg used is from a game dated Dec 26, 2026 or earlier. No result for a Dec 27+ game was opened.

**Runner.** `python3` needs approval in this runner, so it was not used. Every number comes from one-line `jq` programs over JSONL extracts already on disk. `CLA-644_scripts/cla644_status_live_gate.py` is an **unexecuted** prototype. The programs, inputs and outputs are listed in `CLA-644_scripts/README.md`.

**Evidence tags.** **[M]** measured in this run · **[R]** taken from a named repo report · **[S]** spec or proposal.

---

## 0. Bottom line

1. **What the topic is.** §5 of `research/discovery/all_sport_booster_universe.md` (GB-145) is two lines of queue status. At 5:23 PM PT on Dec 26, CLA-072 to CLA-078 had been picked up and FBQ-821 was still waiting for a slot. The section makes no betting claim. Five earlier briefs on this heading turned it into **evidence status at placement time**: the walk-forward (CLA-180), the prototype (CLA-270), leg rules (CLA-365), the post-mortem (CLA-459) and cross-sport transfer (CLA-551). This brief asks the live and sharp question: **does a leg's evidence status change what steam, quote age, book shape, injury news or live game state tell us about whether it hits?** If so, the gate would need to depend on status.
2. **Steam × status: null.** On 1,735 placed 80–99¢ legs joined to the tracker's first, 60-minute and last pre-tip quotes (NBA, NHL, NCAAB), the slope of hit residual on Kalshi steam is null in established classes (E30: b −0.11, z −0.74 within date × sport × class). In thin classes (T1) it is +0.43 (z 2.15), but all of that comes from **NCAAB game lines** (z 2.89), which are banned from live tickets. NBA T1 has the opposite sign (z −0.96) [M]. A **walk-forward** steam offset fit per tier makes Brier *worse* (+0.00015, z 1.19 on 906 legs). The pooled version is null (z 1.10, or −0.37 without NCAAB) [M]. This agrees with CLA-635: the current mid absorbs steam [R]. **Status does not unlock a steam boost.**
3. **Quote age, horizon and book shape × status: null after class controls.** Within date × sport × class, every pregame horizon × tier cell has |z| < 1.6 [M]. In the placed set, one-sided books do not occur (the placer's `--max-spread 0.08` removes them), and wide books occur 44 times. This matches CLA-637: quote-age losses live in one-sided books [R].
4. **The one live signal that matters does not depend on status: in-game legs.** Placed NBA in-game legs hit about **85% whatever their ask** [M]:
   - At 90¢+: **0.842 against 0.931** (95 legs). At under 90¢: **0.850 against 0.857** (60 legs).
   - By band: 90–96¢ **0.840 against 0.925, −8.6 pp, z −2.98** (81 legs, 15 games). 96–99¢: 12 of 14 against 0.964.
   - Pregame legs in the same files are calibrated: 90–96¢ 0.913 against 0.920 (z −0.61, 869 legs). 96–99¢: 33 of 34 against 0.971.
   - **Established-class status does not protect live legs.** Live E30 legs ran −8.0 pp (z −2.80, 108 legs) and live T1 legs −0.4 pp (47 legs). So a class verdict earned pregame **does not carry over to the same class placed in-game.**
5. **The live price is informative but overshoots.** On 101 live legs that also have a last pregame mid, the live ask beats the pregame mid on Brier (0.1035 against 0.1174, Δ −0.0138, z −5.1): game state matters. But the ask still overstates the hit rate by 2.7 pp [M]. A walk-forward haircut (`p = ask − h`, with h shrunk from earlier dates) improves Brier by 0.0013 (z −0.74) on 151 legs over 4 test dates [M]. **That is the right direction, but the sample is far too small to promote.**
6. **A process gap this exposes [S].** `prewarm_pool.py:1164–1172` labels an in-play game `phase = "live"` and then ranks it by `rank_p` = the live Kalshi price. `fast_parlay_placer.py:342–383` (`standing_rule_problems`) has **no phase check**, so an in-game leg can be ranked at its live ask and placed on a pregame ticket. CLA-459 found that 42% of the Dec 26 post-5:23 PM placements were in-game legs [R]. The fix is the GB-145 §4.3 live-cushion scanner's own status: it has no verdict, and the in-game data measured here run against it.
7. **Injury news × status is untestable on placed legs.** Only 16 placed in-band legs had an ESPN label change between the first and last quote [M]. Use CLA-114's 10–20 minute Kalshi lag [R] as a hold timer, not as a boost.
8. **Recommendation [S], 0 promotions.**
   - Make the GB-145 status binding at the moment of placement. A status read older than 30 minutes is re-read, and an untested class carries no stake (CLA-459 K-rules) [S].
   - Add a **phase gate**: no in-game leg on a pregame ticket. On any in-game-only ticket, use the shadow probability `min(ask − 0.05, 0.85)` for in-game legs (§5, L1).
   - Keep steam, quote age and sharp disagreement as **hold and re-quote** gates that do not depend on status. None of them is a booster.
   - About 120 looks were logged, so the Bonferroni line is |z| ≈ 3.5. No accuracy claim clears it except the live-versus-pregame-mid Brier comparison (z −5.1), and that one says only that game state is priced, not that there is an edge.

---

## 1. Scope, data and definitions

- **Sports.** Core six only. NBA, NHL and NCAAB have tracker quote paths. NFL and NCAAF placed legs have no tracker join, so they appear only in the horizon tables (NFL) or not at all. MLB has 0 placed legs in the offseason. Soccer, darts and cricket rows in GB-145 are out of scope.
- **Placed legs and status.** `CLA-551_scripts/rows551.jsonl`: 7,272 unique placed Kalshi legs, Nov 8–Dec 26. `n_own` counts placed legs with the same `sport|series|side|band` on **strictly earlier** game dates. The tiers are U0 (0), T1 (1–29) and E30 (30+). The bands are 80/85/90/96, so the count uses only information available before placement [R, CLA-551 §1].
- **Quote paths.** `CLA-635_scripts/st635.jsonl`: 29,674 graded tracker legs. Each has mids at the first quote (F), the last quote at least 60 minutes before tip (H) and the last pre-tip quote (L), plus widths, hours to tip and ESPN injury labels at F/H/L [R].
- **Placement timing.** `CLA-182_scripts/placed_status.jsonl`: 4,334 unique placed legs with a placement epoch. `hz_m` is minutes to tip, and negative means the leg was placed after tip. `qage_m` is the age of the latest tracker quote at or before placement [R].
- **Join.** Key `ticker:side`. The output is `CLA-644_scripts/j644.jsonl` (7,272 rows). Coverage [M]:

| Sport | Placed | With quote path | With placement stamp | In-game placed |
|---|---|---|---|---|
| NBA | 4,498 | 1,617 | 2,820 | 156 |
| NCAAB | 654 | 476 | 634 | 18 |
| NHL | 1,293 | 349 | 764 | 0 |
| NFL | 784 | 0 | 116 | 0 |
| NCAAF | 43 | 0 | 0 | 0 |

- **Factors (exact).**
  - `steamFH = hm − fm`, side mid H minus side mid F. Used only when `fh − hh ≥ 2` hours; otherwise `short`. Buckets: ≤ −0.02 against, ≥ +0.02 with, else flat.
  - `finalHL = lm − hm`, with the same ±0.02 buckets.
  - `book` at L: `onesided` if `lm − lw/2 < 0.30` (the bid), `wide` if `lw > 0.05`, else `tight`.
  - `injlab`: `changed` if the ESPN label at F differs from L, `listed` if L is not "Not listed", else `none`.
  - `horizon` from `hz_m`: `live` (< 0), `0-180`, `180+`, or `na` (no tip stamp).
  - `qage`: ≤ 30, 30–120 or > 120 minutes.
- **Statistics.** Residual `r = y − a`, where `a` is the placement ask, or `y − lm` against the last pre-tip mid. z uses game-clustered SEs. "Within d×s×c" demeans r within date × sport × class (CLA-551's strongest control). Brier is reported against the named anchor. All cells use 0.80 ≤ a ≤ 0.99.

## 2. Status ledger for the GB-145 queue (what "5:23 PM" became)

| Item at 5:23 PM | Outcome | Live/sharp relevance |
|---|---|---|
| CLA-072 multiplier reverse-engineering | Complete. Independent legs credited ~100%, same-game legs pay a 5–7% surcharge [R, CLA-551 §4] | Re-quote after every addition. Credit is a quote property, not a leg-accuracy property |
| CLA-073 tail totals | Calibrated but priced. These are payout levers, not an edge [R] | Tail NO legs need a pregame phase check and a goalie/QB news hold, not a steam boost |
| CLA-074 role-locked NO ceilings | Real but priced [R] | Live NO ceilings at 96¢+ went 8 of 10 [M]. Keep them pregame |
| CLA-075 live cushion scanner | Shadow only [R] | **Measured against here (§3.4)** |
| CLA-076/078 RFQ and same-game haircut | Same-game 92–96% credit [R] | The ticket-level multiplier check stays at placement time |
| CLA-077 game-script stacking | Shadow only [R] | No live boost |
| FBQ-821 combo multiplier for near-certain legs | Launched later (`queue/launched/00_FBQ-821_…`). Follow-up SLQ-084 is on disk [R, file names only] | Posted-product inflation is a quote check |

Nothing from the GB-145 queue was promoted. That is why the status note should be read as a **timestamped evidence state**, which is the thing this brief integrates with live data.

## 3. Results

### 3.1 Factor × status tier, raw against the placement ask [M]

Only the cells with n ≥ 30 are shown. The full table is `p1_factor_tier.jsonl`.

| Factor | Level | Tier | n | Games | Hit | Ask | Hit − ask (pp) | z |
|---|---|---|---|---|---|---|---|---|
| steamFH | against | E30 | 192 | 74 | 0.891 | 0.876 | +1.5 | 0.59 |
| steamFH | against | T1 | 51 | 34 | 0.725 | 0.843 | −11.8 | −2.12 |
| steamFH | flat | E30 | 918 | 165 | 0.901 | 0.895 | +0.6 | 0.56 |
| steamFH | flat | T1 | 196 | 101 | 0.827 | 0.869 | −4.2 | −1.68 |
| steamFH | with | E30 | 225 | 87 | 0.924 | 0.902 | +2.2 | 1.32 |
| steamFH | with | T1 | 132 | 81 | 0.811 | 0.871 | −6.0 | −1.79 |
| finalHL | flat | E30 | 1,638 | 220 | 0.904 | 0.894 | +1.0 | 1.28 |
| finalHL | flat | T1 | 400 | 161 | 0.813 | 0.867 | −5.4 | −2.77 |
| finalHL | rise | E30 | 66 | 32 | 0.894 | 0.888 | +0.6 | 0.15 |
| book | tight | E30 | 1,703 | 223 | 0.903 | 0.894 | +0.9 | 1.28 |
| book | tight | T1 | 410 | 161 | 0.812 | 0.866 | −5.4 | −2.74 |
| book | wide | E30 | 35 | 17 | 0.886 | 0.889 | −0.3 | −0.05 |
| qage | ≤ 30 | E30 | 456 | 120 | 0.873 | 0.894 | −2.2 | −1.12 |
| qage | 30–120 | E30 | 818 | 153 | 0.913 | 0.896 | +1.7 | 1.63 |
| qage | 30–120 | T1 | 261 | 99 | 0.801 | 0.872 | −7.1 | −2.69 |
| qage | > 120 | E30 | 431 | 127 | 0.910 | 0.896 | +1.3 | 1.02 |
| qage | > 120 | T1 | 148 | 85 | 0.845 | 0.871 | −2.7 | −0.94 |
| horizon | live | E30 | 111 | 18 | 0.829 | 0.905 | −7.6 | −2.70 |
| horizon | live | T1 | 54 | 19 | 0.907 | 0.900 | +0.8 | 0.15 |
| horizon | 0–180 | E30 | 1,152 | 171 | 0.911 | 0.898 | +1.3 | 1.36 |
| horizon | 0–180 | T1 | 271 | 109 | 0.815 | 0.873 | −5.8 | −2.36 |
| horizon | 180+ | U0 | 161 | 20 | 0.845 | 0.896 | −5.1 | −1.46 |
| horizon | na | U0 | 219 | 79 | 0.831 | 0.897 | −6.6 | −2.32 |
| injlab | none | E30 | 1,314 | 81 | 0.907 | 0.896 | +1.1 | 1.30 |
| injlab | none | T1 | 220 | 56 | 0.795 | 0.856 | −6.1 | −2.33 |

How to read it:

- **T1 runs about 5 pp under the ask in every live/sharp bucket**, including flat steam, flat final hour, tight book and no injury change. A shortfall that appears in every bucket is a **level** effect, not an interaction. CLA-551 showed the level is mostly class mix and bad slates [R]. Inside the tracked subset, T1 is 49% game lines and 33% NO ceilings, while E30 is 71% NO ceilings (`p2…clsT1/clsE30`) [M].
- **U0 barely reaches the tracker.** Only 21 in-band U0 legs have a quote path [M], because the tracker logs only legs with a model probability ≥ 0.70 (CLA-637) [R]. So steam × U0 cannot be tested. U0 is dominated by early `*PROT` floors: NBA `prot_floor_yes` placed 180+ minutes before tip hit 0.853 against 0.901 (150 legs, 10 games) [M]. That is the known under-96¢ `*PROT` drag [R, CLA-296/452].
- The one cell that looks like an interaction, **steam against × T1 (−11.8 pp, n 51)**, does not survive a continuous slope test (§3.2).

### 3.2 Steam slope by tier, and the walk-forward test [M]

Slope of the residual on `s = hm − fm` with game-clustered SE. Legs are restricted to F and H at least 2 hours apart (1,735 legs).

| Tier | n | vs ask b (z) | vs last mid b (z) | within d×s×c b (z) |
|---|---|---|---|---|
| E30 | 1,335 | −0.146 (−1.05) | −0.174 (−1.24) | −0.108 (−0.74) |
| T1 | 379 | +0.334 (1.62) | +0.329 (1.60) | +0.433 (2.15) |
| U0 | 21 | +5.05 (1.66) | +5.11 (1.67) | +4.83 (1.61) |

| Sport × tier (n ≥ 30) | n | vs last mid b (z) | within d×s×c b (z) |
|---|---|---|---|
| NBA E30 | 1,005 | −0.088 (−0.65) | −0.084 (−0.57) |
| NBA T1 | 193 | −0.91 (−0.86) | −0.95 (−0.96) |
| NCAAB E30 | 128 | −0.85 (−0.83) | −0.84 (−0.82) |
| **NCAAB T1** | 185 | +0.48 (2.52) | **+0.54 (2.89)** |
| NHL E30 | 202 | −0.19 (−0.12) | −0.24 (−0.17) |

The positive T1 slope is **all NCAAB game lines**. NCAAB is excluded from live tickets, and CLA-551 treated it as the placebo arm [R]. In the sports we bet, the steam slope is null or negative in every tier.

**Walk-forward** (`p5_wf_steam_tier.json`). The model is `p = clip(lm + b·s)`. b is fit by ridge (λ 0.5, matching CLA-635) on strictly earlier dates only, either pooled or one b per tier, and the first 5 dates are burn-in. ΔBrier is relative to the last mid `lm`; negative is better.

| Arm | n test | Games | Brier (lm) | Pooled ΔBrier (z) | Per-tier ΔBrier (z) |
|---|---|---|---|---|---|
| All | 906 | 108 | 0.1049 | +0.00004 (1.10) | +0.00015 (1.19) |
| Without NCAAB | 816 | 58 | 0.1021 | −0.00003 (−0.37) | +0.00007 (0.91) |
| NCAAB only | 57 | 39 | 0.0905 | −0.00006 (−0.12) | +0.00006 (0.11) |
| T1 only, without NCAAB | 44 | 22 | 0.1494 | −0.00002 (−0.03) | −0.00002 (−0.03) |

**Verdict: closed.** Status-conditioned steam adds nothing over the current mid, in any sport.

### 3.3 Placement horizon × tier after class controls [M]

Residual against the ask, demeaned within date × sport × class (`p3_horizon_tier_fe.json`).

| Horizon | E30 | T1 | U0 |
|---|---|---|---|
| live | **−4.8 (z −1.85, n 111)** | +3.1 (0.62, 54) | n 7 (degenerate) |
| 0–180 min | +1.3 (1.38, 1,152) | −3.9 (−1.59, 271) | +2.0 (0.33, 17) |
| 180+ min | +0.3 (0.20, 454) | +0.1 (0.03, 239) | −1.1 (−0.32, 161) |
| no tip stamp | −0.1 (−0.06, 396) | +0.4 (0.35, 658) | −1.8 (−0.83, 219) |

Pregame, every cell is null once class and slate are controlled. Early placement is safe, which agrees with CLA-182/398 [R]. Only the live E30 cell stays negative.

### 3.4 In-game legs: calibration by ask band [M]

Placed legs with a placement stamp, excluding NCAAB (`p6_live_pre_calibration.json`). Every in-game leg here is NBA.

| Phase | Ask band | n | Games | Hit | Ask | Hit − ask (pp) | z | Brier (ask) |
|---|---|---|---|---|---|---|---|---|
| live | 80–85 | 19 | 8 | 0.895 | 0.824 | +7.1 | 1.44 | 0.0966 |
| live | 85–90 | 41 | 15 | 0.829 | 0.872 | −4.3 | −0.67 | 0.1457 |
| live | **90–96** | **81** | 15 | **0.840** | **0.925** | **−8.6** | **−2.98** | 0.1392 |
| live | 96–99 | 14 | 8 | 0.857 | 0.964 | −10.6 | −1.06 | 0.1356 |
| pre | 80–85 | 287 | 84 | 0.812 | 0.824 | −1.2 | −0.51 | 0.1524 |
| pre | 85–90 | 749 | 105 | 0.884 | 0.873 | +1.1 | 1.06 | 0.1025 |
| pre | 90–96 | 869 | 89 | 0.913 | 0.920 | −0.7 | −0.61 | 0.0798 |
| pre | 96–99 | 34 | 15 | 0.971 | 0.971 | 0.0 | −0.01 | 0.0280 |

| Phase × tier | n | Hit | Ask | pp | z | Brier |
|---|---|---|---|---|---|---|
| live E30 | 108 | 0.824 | 0.904 | −8.0 | −2.80 | 0.1501 |
| live T1 | 47 | 0.894 | 0.897 | −0.4 | −0.06 | 0.1015 |
| pre E30 | 1,457 | 0.908 | 0.893 | +1.5 | 1.68 | 0.0837 |
| pre T1 | 320 | 0.813 | 0.858 | −4.5 | −2.23 | 0.1508 |
| pre U0 | 162 | 0.852 | 0.902 | −5.0 | −1.41 | 0.1275 |

| In-game class | n | Hit | Ask | pp |
|---|---|---|---|---|
| NO ceiling < 96¢ | 70 | 0.843 | 0.902 | −5.9 (z −1.50) |
| NO ceiling 96¢+ | 10 | 0.800 | 0.965 | −16.5 |
| `*PROT` floor YES < 96¢ | 39 | 0.872 | 0.892 | −2.0 |
| Unprotected YES prop < 96¢ | 32 | 0.813 | 0.890 | −7.7 (z −1.60) |

**Live price against pregame mid** (`p4_live_vs_pregame_mid.json`, 101 legs, 25 games, 5 dates). In-game legs hit 0.881. Their live ask averaged 0.908 and their last pregame mid 0.837. Brier was 0.1035 at the live ask and 0.1174 at the pregame mid (Δ −0.0138, z −5.1). Median placement was **52 minutes after tip**. The live price carries real game-state information, but it still overshoots the hit rate.

**Walk-forward haircut** (`p7_wf_live_haircut.json`). The rule is `p = ask − h`, where h is the mean of (ask − y) over earlier dates, shrunk with 20 pseudo-legs. h ran 0.017, 0.015, 0.076 and 0.050 on the four test dates. Brier improved from 0.1341 to 0.1328 (Δ −0.0013, z −0.74, 151 legs, 15 games). This is **directional only**.

**Reconciling with CLA-640 [R].** CLA-640, written on the same morning from ticket-legs (with repeats), found that live NBA placements hit at about the pregame mid, −3.6 pp against the live ask, and proposed a shadow 4¢ haircut. On unique legs here, the hit (0.881) sits between the pregame mid (0.837) and the live ask (0.908), closer to the ask. The two briefs agree on the haircut size (4–5¢) and on the conclusion that the live ask overstates. They disagree on whether the pregame mid is a better anchor, and that question is not settled at 15 to 25 games.

The **GB-145 §4.3 live-cushion premise ("real probability 97%+ that still adds payout") does not hold at the ask.** Live legs priced at 96¢+ hit 12 of 14, and NO ceilings at 96¢+ hit 8 of 10.

### 3.5 Sharp-book steam and injury news [R, M]

- **Sharp books.** The placed-leg panel carries no book quote stamped at placement. The pool's `sharp_age_min` is the cache-file age, not `book_last_update` (CLA-635, `prewarm_pool.py:765`), so placed legs cannot be split by sharp freshness [R]. From prior briefs, DraftKings steam passes through one for one (CLA-113), the close absorbs pace, whistle and PP signals (CLA-612/620/626), and early NFL line moves pass through while late ones do not (CLA-594) [R]. None of these depends on evidence status.
- **Injury news.** 16 placed in-band legs had an ESPN label change between F and L (14 in E30 hit 13). That is untestable [M]. CLA-114: Kalshi lags ESPN by 10–20 minutes [R]. CLA-635: label transitions are priced by the last quote [R].

## 4. How the status topic combines with live/sharp state, by leg family [S]

The integration rule is a single idea. **Status, steam, injury news and game state are all timestamped states. Each is read fresh at the moment of placement. None of them acts as a probability booster. They hold, block or re-quote, and only the current quote prices the leg.** Applied to each leg family:

| Leg family | Timing | Staleness check | Gate (block / hold) | Boost |
|---|---|---|---|---|
| **Protected star floors (`*PROT` YES)** | Pregame, after the injury report. NBA ≥ 30 min before tip; NFL after the inactives list (~90 min before kickoff) | Status read ≤ 30 min old. Last quote ≤ 90 min old. ESPN label stable for 20 min (Kalshi lag) | Block under 96¢ (CLA-296/452/459). Block if in-game. Block a one-sided book (bid < 0.30) as a news veto. Hold if U0 with no verdict | None. Steam and status × steam are null (§3.2) |
| **Right-tail breakouts** (player YES above the median rung) | Pregame only | Same as above | Must be `*PROT`. Unprotected YES props in-game ran −7.7 pp. Hold if the player's teammate status changed in the last 20 min | None. The CLA-609 creator-inheritance lead stays shadow |
| **Independent extreme tail-total / spread boosters** (NHL NO Over 9.5, NBA/NFL/NCAAF NO extreme totals and spreads) | Pregame. NHL after the goalie confirmation (~2:30 PM PT on most slates) | Odds API commence time must be in the future (`phase == "pregame"`). Kalshi quote ≤ 90 min old. Pool `start_utc` is +3 h unreliable (CLA-303), so use the sharp commence time | Block in-game. One leg per game. Off games already on the ticket (GB-145 §3). Block if the confirmed starter is the backup goalie and the leg was priced before confirmation (hold and re-quote) | None. They are payout levers at about 100% credit |
| **Dabble 16-leg slips** | Finalise after the NHL goalie and injury reports. Blaine places them | Status read at finalisation. Every leg pregame | A held or blocked leg is replaced by the next pregame leg from a **different player** (switch players; never a tighter rung), so the slip stays at exactly 16 | None. Dabble untested cells were null (CLA-551 §0.6) |
| **Combo multiplier efficiency** | Re-quote after each addition | Best-maker presence re-checked on every quote (GB-145 §3.3) | An in-game leg on a pregame ticket is blocked. Each in-game 90¢+ leg multiplies expected return by about 0.842 / 0.931 = **0.90** | A pregame independent 90–96¢ leg multiplies it by 0.913 / 0.920 ≈ 0.99, so it is close to free payout |
| **Pre-bet audit** | Immutable snapshot at placement | Record every timestamp: status read, quote, sharp book stamp, ESPN label, commence time | Audit fails if any leg is `phase == "live"` on a pregame ticket, or if `status_age_min > 30` | — |
| **Post-mortem** | Next morning | Grade by phase × tier × band | Track live-leg shortfall against `p_shadow` (L1). Track U0 share per ticket | — |

**Dollar framing [M→S].** On a $5 ticket whose other legs are fairly priced, adding one in-game leg at a 93¢ ask that really hits about 84% lowers expected return by about $0.48 (5 × (1 − 0.904)). Adding one pregame independent 92¢ leg costs about $0.04 (5 × (1 − 0.992)). Three in-game 90¢+ legs on a $5 ticket cut expected return by about $1.31 (5 × (1 − 0.904³)).

## 5. Exact rules, features and thresholds [S]

| ID | Rule | Feature | Threshold | Evidence |
|---|---|---|---|---|
| **L0 phase gate** | No in-game leg on a pregame ticket | `phase` from Odds API `commence` (`prewarm_pool.py:1164`), else block as unknown | `commence ≤ now` means live | §3.4 z −2.98; CLA-635 −5.5 pp [R]; CLA-459 42% in-game [R] |
| **L1 live shadow probability** | On any in-game-only ticket, price in-game legs at `p = min(ask − 0.05, 0.85)` | live ask | h 0.05 (last walk-forward value); cap 0.85 (in-game hit at every band) | §3.4 walk-forward z −0.74: **shadow** |
| **S0 status freshness** | Re-read the evidence ledger if it is older than 30 min at placement | `status_age_min` | 30 | Process control (CLA-459 K-rules) |
| **S1 untested class** | U0 with no verdict: shadow, no stake | `n_own == 0 and verdict == none` | — | CLA-459/551: process control, not an edge |
| **Q1 re-quote** | Hold if the last Kalshi quote is > 90 min old pregame | `quote_age_min` | 90 | CLA-629/607 [R]; null once the book is tight (§3.1) |
| **Q2 one-sided book** | Block if the side bid is < 0.30 | `side_bid` | 0.30 | CLA-637 [R] |
| **Q3 width** | Hold if width > 5¢ (the placer already drops > 8¢) | `spread` | 0.05 | CLA-125/637 [R] |
| **N1 injury lag hold** | Hold for 20 min after any ESPN label change on the player or a top-3 teammate | `injury_changed_min` | 20 | CLA-114 [R] |
| **X1 sharp veto** | Block if the stamped sharp probability is ≥ 4¢ below the ask **and** the book stamp is ≤ 30 min old. Ignore an unstamped sharp value | `sharp_p`, `sharp_book_last_update` | 0.04, 30 min | CLA-635 stamp defect [R]; a veto only |
| **K1 steam × status** | **Closed.** No steam term, pooled or per tier | `hm − fm` | — | §3.2 walk-forward null |

The pseudocode below matches `CLA-644_scripts/cla644_status_live_gate.py`, which was not executed.

```
for leg in pool:
    key   = sport|series|side|band(ask)
    tier  = U0 / T1 / E30 from status_table[key].n_own (strictly earlier dates)
    phase = live if odds_api_commence <= now else pregame
    p     = mid if (bid known and width <= 0.05) else ask
    block if sport not core, NCAAB, YES prop without PROT, PROT YES < 0.96, bid < 0.30
    hold  if width > 0.05, status_age > 30 min, (U0 and no verdict),
             quote_age > 90 min pregame, injury change < 20 min ago
    if phase == live:
        p = min(p - 0.05, 0.85); block if the ticket is pregame
    if sharp stamped <= 30 min and sharp_p < ask - 0.04: block
    record steam bucket (no effect on p or action)
    emit shadow row
```

## 6. Shadow-output schema (`cla644.status_live_gate.v1`) [S]

One JSONL row per pool leg per run:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla644.status_live_gate.v1` |
| `ts` | ISO UTC | Gate run time |
| `ticker`, `side`, `sport`, `series`, `cls` | str | Leg identity. `cls` is `prot_floor_yes`, `std_prop_yes`, `prop_no_ceiling` or `game_line` |
| `own_key`, `n_own`, `tier` | str, int, str | CLA-551 status key and as-of tier |
| `status_verdict`, `status_age_min` | str, float | Ledger verdict and how old the read was |
| `phase`, `mins_to_start` | str, float | From the Odds API commence time |
| `ask`, `bid`, `width`, `quote_age_min` | float | Kalshi side quote at the gate |
| `sharp_p`, `sharp_age_min_real`, `sharp_age_min_pool` | float | Stamped book age, against the pool's cache age (which is kept only to expose the defect) |
| `kalshi_steam_2h` | float | `mid_now − mid_2h_ago` (recorded only) |
| `p_shadow` | float | Gate probability: mid if tight, else ask; L1 applied if live |
| `action` | str | `pass`, `hold` or `block` |
| `flags` | list[str] | Every rule that fired |

Grading join for the post-mortem: `ticker:side` → `y`. Report hit, `p_shadow` and Brier by phase × tier × band.

## 7. Promotion criteria [S]

Nothing goes live without Blaine's sign-off. Every rule below also counts in the multiple-testing ledger (about 120 looks in this brief), and the Dec 27+ holdout stays sealed.

| Rule | Promote when (forward only, on dates after the sealed holdout is released by Blaine) |
|---|---|
| L0 phase gate | Already a process rule by CLA-635/459. It needs Blaine's yes, not a t-stat. Forward check: in-game 90¢+ legs keep hitting below the ask with z ≤ −3.0 on ≥ 150 new legs over ≥ 8 dates |
| L1 live shadow probability | Walk-forward ΔBrier < 0 with t ≥ 3.0 (game-clustered) on ≥ 300 in-game legs over ≥ 10 dates, and calibration within 2 pp in each of the bands 85–90, 90–96 and 96–99 |
| S0/S1 status | Process controls. Report only. CLA-551 showed no hit-rate edge |
| Q1–Q3, N1, X1 | Already backed by cited reports as holds and vetoes. Shadow-log the hold rate and the realised hit of held legs against passed legs. Do not promote as boosters |
| K1 steam × status | Closed. Reopen only if a new sport-tier slope survives walk-forward with t ≥ 3.0 outside NCAAB |

## 8. Limitations

- In-game evidence is NBA only: 155 legs, 15 to 25 games and 4 or 5 dates, depending on the join. Game clustering makes it small. NHL had no in-game placements, and NFL/NCAAF in-game legs have no stamps.
- U0 legs are rarely tracked, so status × steam is really T1 against E30.
- Placement asks for backfilled tickets may be fill-price proxies (CLA-577) [R].
- The placed set has already passed the placer's spread filter, so the book-shape effects found on tracker legs (CLA-637) are mostly absent here by construction.
- Line references in §0.6 and §5 refer to `prewarm_pool.py` (1,290 lines) and `fast_parlay_placer.py` (1,116 lines) as read at 06:18 PT on Dec 28.

## 9. Looks ledger

`p1` 51 cells, `p2` 11 slopes, `p3` 30 cells, `p4` 1, `p5` 8, `p6` 17, `p7` 1: about **120 looks**. The two-sided Bonferroni line at α 0.05 is |z| ≈ 3.5. The largest accuracy |z| on a betting signal was 2.98 (live 90–96¢). The z of −5.1 compares the live ask with the pregame mid; it says game state is priced, and it is not a betting edge.
