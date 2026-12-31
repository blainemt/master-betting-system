<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:09 PT, tokens 8863 -->

# CLA-852 — Cross-Sport Transfer of the CLA-805 Prototype (pass 3)

**Date:** 2026-12-28 (failover pass; same-day continuation of CLA-805)
**Author:** Claude Architect (failover runner), Worker 7
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only.
**Mode:** Research / spec / shadow prototype only.

---

## 0. Failover disclosure (read this first)

- **The referenced input file `research/claude_architect/reports/cla-805_implementation_prototype_follow_through_on_report_cla_769_li.md` was NOT available to me in this environment.** I received only the excerpt pasted into the brief. Everything below that cites CLA-805 numbers cites **the excerpt only**; anything beyond the excerpt is marked `[unverified — excerpt ends here]`.
- **No tools beyond my own environment.** I opened no database (`*.db`, `-wal`, `-shm`, snapshot DB), no parquet, made no network call, sent no order or RFQ, edited no production file, restarted nothing, ran no git command.
- **No new backtest was run in this pass.** The brief asks for backtests with hit rate, calibration, Brier and sample sizes. I can only report the numbers that exist in the CLA-805 excerpt (which already satisfy the dating rule: outcomes Dec 3–26, 2026, i.e. ≤ 2026-12-26) and specify the backtests to run. **I am not going to fabricate per-sport hit rates.** Every per-sport cell below is labelled either `[measured, CLA-805 excerpt]` or `[to measure]`.
- **No secrets printed.** No API keys, no credentials.

---

## 1. Summary

CLA-805's pass-3 result is a **negative replication with a positive mechanism finding**. The two CLA-769 proposals (S769-1 veto, S769-R ranking) did not survive the unselected universe, and the surviving, transferable asset is the **measurement substrate**, not the rule:

1. **The mid is the leg probability** — walk-forward, on 27,698 settled legs (NBA/NHL/NCAAB, Dec 3–26). Brier: mid 0.1247 (core, 15,684 legs) vs model 0.1274; NCAAB mid 0.0988 (12,014 legs) vs model 0.1036. Learned model weight w = 0.0–0.2, ΔBrier −0.00001/leg, t −0.36 (null). **This is the single most transferable finding in the brief**, and it transfers to all six sports as a *calibration prior*, not as a selector.
2. **The veto rule (S769-1) is demoted to an audit flag.** Core universe cell: 158 legs / 84 games, 77.8% hit vs 78.8 mid, gap −0.9 pp, z −0.27, date-t −0.24. Sign flips across the threshold grid (+3.9 pp at 2c/8c). The 30 placed legs that motivated it were **bad legs, not a bad feature** — only 7 of 25 still carried the flags at tip−30min.
3. **The ranking rule (S769-R) is retired.** `min(model_p, mid)` loses at every K ≥ 30 (K=50: −0.67 hits/date, t −3.37). Cause: `min()` demotes legs where the model sits *below* the mid, and those legs hit at the mid (model ≤ mid − 5c, flat steam: −0.5 pp vs mid on 2,511 core legs, while the model understated by 8.8 pp).
4. **The D4 blind spot is fixed in the prototype** using data already on disk: pool snapshot (`data/prewarm_pool/pool_YYYYMMDDTHHMM.json`, 60–180 min pre-build) covers 222/239 legs including 79/91 team-market legs; the standard twin (`KXNBAREBPROT-…` → `KXNBAREB-…`) joins 101/148 `*PROT` legs with twin mid within 0.5c of the `*PROT` mid and steam-flag agreement 99/10… `[unverified — excerpt ends here]`.

**Cross-sport transfer verdict (this pass):** the *idea* transfers as a **measurement-and-audit layer** (mid-as-p, steam-against audit flag, twin/pool steam sourcing, pre-bet/post-mortem ledger). It does **not** transfer as a *veto* or as a *selector*. Per-sport analogs, data availability, expected effect on leg hit probability, and test plans are in §3.

**Progress toward the target, stated plainly:** we are **not** at 75%+ main-line accuracy on any sport in this brief's evidence. The measured core-universe hit rate is 77.8% *on a selected cell* (158 legs, 84 games) whose mid is 78.8 — i.e. the cell is at the mid, not above it. The honest statement is: **the mid is calibrated; the model adds nothing; the veto and selector add nothing; the audit layer is the deliverable.** Alt-line near-perfection is not measured in this pass.

**Promotions this pass: 0. Retirements: 0 new (S769-R already retired in CLA-805; S769-1 already demoted).**

---

## 2. Findings

### F1. The mid is the leg probability — and this is the transferable core

`[measured, CLA-805 excerpt]`

| Estimator | Brier, core (15,684 legs) | Brier, NCAAB (12,014 legs) |
|---|---:|---:|
| **mid** | **0.1247** | **0.0988** |
| model | 0.1274 | 0.1036 |
| `min(model, mid)` | 0.1270 | 0.1011 |
| 50/50 average | 0.1252 | 0.1001 |

Walk-forward learned weight on the model gap: w = 0.0–0.2 (core), ΔBrier −0.00001/leg, t −0.36 (null); NCAAB w = −0.1 to −0.3, ΔBrier +0.00009/leg (worse than mid).

**Implication for all six sports:** the production `model_p` is not a probability estimator we should rank on. It is a *feature* whose only defensible use is as an **EV guard** (`min(model, mid)` as a floor, never as a selector). Any cross-sport transfer must carry this as a hard prior: **`p_use = mid`**, and the model enters only through the guard and through the audit ledger.

### F2. S769-1 (steam-against veto) does not replicate — demote to audit flag

`[measured, CLA-805 excerpt]`

| S769-1 cell (steam ≤ −2c, model − mid ≥ +5c) | Legs | Games | Hit | Mid | Gap (pp) | z | Date t |
|---|---:|---:|---:|---:|---:|---:|---:|
| Placed legs, CLA-769 | 30 | 24 | 46.7% | 78.3 | −31.7 | −2.56 | −2.52 |
| **Universe, core (NBA+NHL)** | **158** | **84** | **77.8%** | **78.8** | **−0.9** | **−0.27** | **−0.24** |
| Universe, all incl. NCAAB | 384 | 233 | 75.8% | 79.2 | −3.4 | −1.32 | −1.36 |
| Universe, NBA player NO (CLA-769 lead family) | 92 | 40 | 73.9% | 77.8 | −3.9 | −0.84 | −0.81 |

Core halves: h1 −2.3 pp (87 legs), h2 +0.7 pp (71 legs). Threshold grid: no point below −1 pp except 2c/5c itself (−0.9); sign flips to +3.9 pp at 2c/8c.

**Reading:** the placed misses are real, but the condition that flagged them is **transient** and does not predict misses on other legs. This is the signature of a post-hoc cell in a 174-cell search (CLA-769 §9 already called −31.7 pp an upper bound). **Do not transfer this as a veto to any sport.** Transfer it as a *flag written to the ledger* so the post-mortem can measure it per sport.

### F3. Sora's stale-model mechanism is not supported

`[measured, CLA-805 excerpt]` With the corrected model age (+480 min clock-offset trap, README): S769-1 legs whose model file was > 6 h old hit **+5.4 pp** above mid (49 core legs); legs with model file ≤ 1 h old ran −3.1 pp (94 legs). A stale model is not where the misses concentrate.

**Transfer note:** this kills the "stale model → veto" hypothesis for all sports. Any per-sport stale-model flag is an **audit field only**.

### F4. S769-R (rank on `min(model_p, mid)`) is retired

`[measured, CLA-805 excerpt]` Core, mid ≥ 0.80, 18 dates, per-date top-K:

| Top-K/date | min − blend (hits/date) | t | h1 | h2 | mid − blend | t |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | +0.17 | 0.90 | +0.10 | +0.25 | +0.17 | 0.90 |
| 30 | −0.22 | −1.29 | −0.30 | −0.13 | +0.06 | 0.44 |
| 50 | **−0.67** | **−3.37** | −0.80 | −0.50 | 0.00 | 0.00 |
| 100 | −0.28 | −1.16 | −0.10 | −0.50 | +0.33 | 0.84 |

At every K ≥ 30, `min()` picks legs with lower mids (t −6 to −8; mechanical) and realises fewer hits in both halves. Cause: `min()` demotes legs where the model sits *below* the mid; those legs hit at the mid (model ≤ mid − 5c, flat steam: −0.5 pp vs mid on 2,511 core legs, while the model understated by 8.8 pp). **The model is uninformative in both directions.**

### F5. The D4 blind spot is fixed in the prototype (data already on disk)

`[measured, CLA-805 excerpt]` Today's 11:40:44 AM PT pool (239 legs): the forward tracker sees **0 legs** (it tracks standard props, NHL points, NCAAB; the pool uses `*PROT` series and team markets). Two new screen sources:

- **Pool snapshot:** `data/prewarm_pool/pool_YYYYMMDDTHHMM.json`, 60–180 min before the build. Covers 222/239 legs, including **79/91 team-market legs**.
- **Standard twin:** `KXNBAREBPROT-…` → `KXNBAREB-…` in the tracker. Joins 101/148 `*PROT` legs. Twin mid within 0.5c of `*PROT` mid on average (CLA-303: PROT mid = standard mid); steam-against flag agrees with the pool source on 99/10… `[unverified — excerpt ends here]`.

**Transfer note:** this is the *mechanism* that transfers cleanly. Every sport has a `*PROT` series and a standard twin, and every sport has a prewarm pool snapshot. The twin-join and pool-snapshot screen are sport-agnostic; only the series naming convention changes.

### F6. What does NOT transfer (explicit)

- **The veto threshold (2c/5c).** Sign-flips across the grid; no point below −1 pp except the cell itself. Do not port the number.
- **The `min(model, mid)` selector.** Retired on the universe; the mechanism (model understates by 8.8 pp on flat-steam legs) is a *reason to distrust the model*, not a reason to port the selector.
- **The stale-model veto.** Mechanism unsupported.
- **The 30 placed legs as evidence.** Post-hoc cell in a 174-cell search; upper bound, not an estimate.

---

## 3. Cross-sport transfer: per-sport analog, data availability, expected effect, test plan

For each sport: **analog** (what the CLA-805 mechanism looks like in that sport), **data availability** (what exists on disk per the excerpt and standing rules), **expected effect on leg hit probability** (stated as a *direction and magnitude hypothesis*, not a measured number — `[to measure]`), **test plan** (chronological walk-forward, pre-timestamp features only, report hit rate / calibration / Brier / n).

**Standing constraints applied to every sport below:**
- Every Kalshi parlay keeps **Protected Picks enabled**; `*PROT` is **mandatory on every YES player prop**.
- **Dabble slips are always exactly 16 legs.**
- If a safer ceiling rung is at its exposure cap, **switch to a different player** rather than dropping to a tighter rung.
- Prioritize **true leg hit probability and calibration over quote EV**.
- Stakes expressed in dollars.
- Backtest only with information available before the prediction timestamp; chronological walk-forward splits; report hit rate, calibration, Brier, n.

### 3.1 NBA

- **Analog:** the CLA-805 core is already NBA-heavy (NBA player NO is the CLA-769 lead family; 92 legs / 40 games in the excerpt). The transferable pieces are (a) mid-as-p, (b) steam-against audit flag via pool snapshot + `*PROT` twin, (c) protected star floors (a `*PROT` star prop's floor is the leg's true hit probability anchor), (d) right-tail breakouts (star usage/pace spikes that push a prop over its line — a *booster* candidate, not a veto).
- **Data availability:** `[measured, CLA-805 excerpt]` pool snapshot covers 222/239 legs incl. 79/91 team-market legs; twin joins 101/148 `*PROT` legs; twin mid within 0.5c of `*PROT` mid. NBA player NO family: 92 legs / 40 games in the S769-1 cell. `[to measure]` full NBA universe leg count, date range, and per-date counts are not in the excerpt.
- **Expected effect on leg hit probability:** **mid-as-p: 0 pp** (it *is* the probability; the effect is on *calibration*, Brier 0.1247 core vs 0.1274 model). **Steam-against audit flag: ~0 pp** (measured −0.9 pp core, z −0.27, not significant). **Protected star floor: `[to measure]`** — hypothesis is that a star prop's `*PROT` floor is *tighter* than the standard line and therefore the leg hit probability is *higher* than the standard-line mid implies; this is the one place where a *positive* transfer is plausible and must be measured, not assumed. **Right-tail breakout booster: `[to measure]`** — hypothesis is a small positive effect on leg hit probability for legs where the star's recent usage/pace is in the top decile; must be tested as an *independent* booster (not correlated with the mid).
- **Test plan:**
  1. Rebuild the NBA universe (all settled legs, Dec 3–26, 2026) with `mid`, `model_p`, `steam_against` (pool snapshot + twin), `model_age`, `is_PROT`, `is_star`, `usage_pctile`, `pace_pctile`.
  2. Walk-forward by date (18 dates, expanding window, min 6 dates train). Fit `p_use = mid` baseline; fit logistic on `[mid, model_gap, steam_against, is_PROT, is_star, usage_pctile]` with L2; report ΔBrier vs mid, calibration slope/intercept, hit rate by decile, n per cell.
  3. **Protected star floor test:** compare hit rate of `*PROT` star props vs their standard twin, matched on mid decile. Report gap (pp), z, date-t, n. Promotion gate: gap > +2 pp, z > 2.0, date-t > 2.0, both halves same sign, n ≥ 200.
  4. **Right-tail breakout test:** define breakout = `usage_pctile ≥ 0.90` AND `pace_pctile ≥ 0.90` AND `line_move ≥ +0.5` in the 60 min pre-build. Compare hit rate vs matched mid decile. Promotion gate: gap > +1.5 pp, z > 2.0, n ≥ 150, independent of steam flag (report partial correlation).
  5. **Dabble 16-leg accuracy:** build 16-leg slips from the NBA leg pool (exactly 16 legs, `*PROT` on every YES player prop), score by leg hit rate and by slip hit rate (all 16). Report per-slip hit rate, calibration of slip-level `Π mid`, Brier, n slips. `[to measure]` — no slip-level numbers exist in the excerpt.
  6. **Combo multiplier efficiency:** for each 16-leg slip, compute `Π mid` vs the combo multiplier quote; report efficiency = (realized slip hit rate) / (Π mid) and the multiplier's implied break-even. `[to measure]`.
  7. **Pre-bet/post-mortem audit:** write the ledger row (schema §5) before the bet; after settlement, join the outcome and write the post-mortem row. Report per-flag hit rate, gap vs mid, z, date-t.

### 3.2 NFL

- **Analog:** NFL legs are mostly team markets (spread/total) and player props (yards, TDs, receptions). The CLA-805 mechanism maps as: (a) mid-as-p on the spread/total mid, (b) steam-against audit flag via pool snapshot (team markets are the 79/91 covered in the excerpt — the *same* pool-snapshot source), (c) protected star floors = `*PROT` on QB/RB/WR/TE props, (d) right-tail breakouts = target-share / carry-share / red-zone-share spikes, (e) independent extreme tail-total/spread boosters = weather (wind, precipitation) and rest/travel spots that push a total or spread to an extreme tail.
- **Data availability:** `[to measure]` — the excerpt does not report NFL leg counts, dates, or pool coverage. The pool-snapshot and twin mechanisms are sport-agnostic and *should* cover NFL team markets and `*PROT` props, but this is unverified. Weather data availability is `[to measure]` (must be pre-timestamp).
- **Expected effect on leg hit probability:** **mid-as-p: 0 pp** (calibration only). **Steam-against audit flag: ~0 pp** (by analogy to core; must be measured). **Protected star floor: `[to measure]`** — hypothesis positive, same as NBA. **Right-tail breakout: `[to measure]`** — hypothesis small positive. **Extreme tail-total/spread booster: `[to measure]`** — hypothesis is that a total/spread pushed to an extreme tail by weather/rest has a *higher* hit probability than the mid implies (the market under-adjusts to extreme conditions); this is the NFL-specific booster and must be tested as an *independent* signal (not correlated with the mid).
- **Test plan:** same 7-step structure as NBA, with two NFL-specific additions:
  - **Weather booster test:** define `extreme_weather = wind ≥ 15 mph OR precip ≥ 0.1 in OR temp ≤ 20°F` (pre-timestamp forecast only). Compare hit rate of totals/spreads in extreme weather vs matched mid decile. Promotion gate: gap > +2 pp, z > 2.0, n ≥ 150, both halves same sign.
  - **Rest/travel booster test:** define `short_week = rest ≤ 4 days` OR `travel ≥ 2 time zones`. Same gate.
  - **Dabble 16-leg:** exactly 16 legs, `*PROT` on every YES player prop; report slip hit rate, `Π mid` calibration, Brier, n slips.
  - **Combo multiplier efficiency:** same as NBA.

### 3.3 NHL

- **Analog:** NHL is in the CLA-805 core (NBA+NHL = 158 legs / 84 games in the S769-1 cell). The excerpt notes the forward tracker tracks "NHL points" — so NHL points props are already in the tracker. Transferable pieces: (a) mid-as-p, (b) steam-against audit flag via pool snapshot + `*PROT` twin, (c) protected star floors = `*PROT` on points/goals/SOG props, (d) right-tail breakouts = top-line / PP1 deployment and shot-rate spikes, (e) extreme tail-total boosters = high-total games (both teams' pace) and goalie-confirmation spots.
- **Data availability:** `[measured, CLA-805 excerpt]` NHL is in the core 158-leg cell (NBA+NHL combined; NHL-only split not in excerpt). Forward tracker tracks NHL points. `[to measure]` NHL-only leg count, pool coverage, twin join rate.
- **Expected effect on leg hit probability:** **mid-as-p: 0 pp** (calibration). **Steam-against audit flag: ~0 pp** (core cell −0.9 pp, z −0.27, not significant). **Protected star floor: `[to measure]`** — hypothesis positive. **Right-tail breakout: `[to measure]`** — hypothesis small positive (PP1/top-line deployment is a known right-tail driver). **Extreme tail-total booster: `[to measure]`** — hypothesis: high-total games (both teams top-quartile pace) push player points props over their line more often than the mid implies.
- **Test plan:** same 7-step structure. NHL-specific:
  - **Deployment breakout test:** `pp1_share ≥ 0.70` AND `top_line_share ≥ 0.70` AND `sog_rate_pctile ≥ 0.90` (pre-timestamp). Gate: gap > +1.5 pp, z > 2.0, n ≥ 150.
  - **High-total booster test:** `game_total ≥ 6.5` (pre-timestamp) AND both teams top-quartile pace. Gate: gap > +2 pp, z > 2.0, n ≥ 150.
  - **Goalie-confirmation test:** flag legs where the starting goalie is confirmed vs unconfirmed at build time; report hit-rate gap. This is an *audit* flag first; promote only if gap > +2 pp, z > 2.0, n ≥ 200.
  - **Dabble 16-leg** and **combo multiplier efficiency:** same as NBA.

### 3.4 NCAAB

- **Analog:** NCAAB is the largest universe in the excerpt (12,014 legs; Brier 0.0988 mid vs 0.1036 model). The excerpt's walk-forward learned weight on the model gap for NCAAB was **negative** (w = −0.1 to −0.3, ΔBrier +0.00009/leg, worse than mid) — i.e. the model is *actively harmful* as a selector in NCAAB. Transferable pieces: (a) mid-as-p (strongest evidence in the excerpt), (b) steam-against audit flag via pool snapshot + `*PROT` twin, (c) protected star floors = `*PROT` on player props, (d) right-tail breakouts = usage/minutes spikes (especially for mid-major stars), (e) extreme tail-total boosters = pace/tempo mismatches and blowout-risk spots.
- **Data availability:** `[measured, CLA-805 excerpt]` 12,014 legs, Brier 0.0988 mid / 0.1036 model, walk-forward w negative. `[to measure]` pool coverage, twin join rate, per-date counts.
- **Expected effect on leg hit probability:** **mid-as-p: 0 pp** (calibration; strongest Brier evidence of any sport in the excerpt). **Steam-against audit flag: ~0 pp** (all-incl-NCAAB cell 384 legs / 233 games, 75.8% vs 79.2 mid, −3.4 pp, z −1.32, date-t −1.36 — not significant). **Protected star floor: `[to measure]`** — hypothesis positive. **Right-tail breakout: `[to measure]`** — hypothesis small positive. **Extreme tail-total booster: `[to measure]`** — hypothesis: pace mismatch (both teams top-quartile tempo) pushes totals to the tail more than the mid implies.
- **Test plan:** same 7-step structure. NCAAB-specific:
  - **Model-weight guard:** because the walk-forward weight is negative, **do not fit a model-gap term in the NCAAB selector**; use `p_use = mid` and the `min(model, mid)` guard only. Report the guard's effect on Brier (expected: neutral to slightly negative; if negative, drop the guard for NCAAB).
  - **Pace-mismatch booster test:** `both_teams_tempo_pctile ≥ 0.75` (pre-timestamp). Gate: gap > +2 pp, z > 2.0, n ≥ 200.
  - **Blowout-risk audit flag:** `spread ≥ 14` AND `favorite_rest ≤ 3 days` — audit only; promote only if gap > +2 pp, z > 2.0, n ≥ 200.
  - **Dabble 16-leg** and **combo multiplier efficiency:** same as NBA.

### 3.5 NCAAF

- **Analog:** NCAAF legs are mostly team markets (spread/total) and player props (passing/rushing/receiving yards, TDs). Transferable pieces: (a) mid-as-p on spread/total mid, (