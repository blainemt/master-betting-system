# CLA-743: Failure-mode and post-mortem review, follow-through on the Chief of Staff sweep (Mon Dec 28, 2026, 7:00 AM PT slot), pass 2

**Author:** Claude Architect, Worker 5. Written Dec 28, 2026, about 09:00–09:40 AM PT.
**Personas:** Devon built the counterfactuals and the prototype. Maya ran the red team (§11). Sora wrote the exploration notes (§12).
**Parent:** `llmr-chief_of_staff_sweep-20261228-0700.md` (the "CoS sweep"). It is the first pass on this topic; no other report follows it through, so this pass builds on the sweep directly.
**Mode:** research, spec and shadow prototype only.
- I placed no bets and sent, created or accepted no RFQs.
- I opened no SQLite database, `-wal`/`-shm` file, snapshot store or `:8787`.
- I edited no production code, restarted nothing and made no commit or push. I printed no secrets.

**Holdout.** I read no result for any game dated Dec 27, 2026 or later. Every graded panel here ends on **Dec 26**. I filtered on each leg's ticker date token as well as on `slate_date`. The CoS sweep quotes several Dec 27 results (OKC@HOU, the two 7:23 PM cash-outs, "2 of 29 won"). I did **not** use them as evidence. Each claim is re-tested on its pre-seal analogue. The one Dec 27 field I read is `placed`, a placement timestamp, which is not a result (§8).

**Tools.** Every number comes from inline `jq`. `python3` was refused in this runner, so the prototype `CLA-743_scripts/cla743_reuse_guard.py` is **not executed**. Extracts and definitions are in `CLA-743_scripts/README.md`.

---

## 0. Bottom line

The CoS sweep made five claims that a post-mortem can test: CoS-104/§3a, D2, D4, §2.8 and the Dabble item. Rebuilt on Dec 1–26 settled tickets, they come out as follows.

1. **New lead: a leg that appears on many tickets on the same slate hits less often than its ask says.** This is the CoS-104 "same-side stacking" concern, generalised from a single game-outcome leg to any leg.
   - Data: 5,070 priced unique legs, 302 tickets, 22 slates.
   - Legs on 4 or more tickets in one slate (m ≥ 4) underperform legs of the **same class and ask band** on 1–3 tickets by **−3.6 pp**. The SE is 1.7 with game clustering, so z ≈ −2.1, over 122 games.
   - The effect has a dose-response: m ≥ 2 gives −0.8, m ≥ 4 gives −3.6, m ≥ 10 gives −12.4.
   - It holds in both chronological halves (Dec 1–16: −4.0; Dec 17–26: −2.9) and under leave-one-date-out.
   - The permutation placebo is −0.6.
   - It is **not** a stale-ask artifact: the result is −4.2 pp even against each leg's lowest ask across its copies.
   - It is **not** model adverse selection: the model-minus-ask gap is −0.8 for reused legs and −0.9 for the rest.
   - **Scored after the hand rules** (dropping `*PROT` YES under 96c, NCAAB and unprotected player YES, as CLA-732 requires), the size holds at **−3.4 pp** but the significance falls to **z −1.4** (327 legs, 71 games; halves −3.9 and −3.4).
   - **It does not reach promotion level.** The forward t needs to be ≥ 3.0, and the result fails Bonferroni across the 12 versions in this pass. Status: **SHADOW.**
   - **What is new here.** CLA-732 found that weighting legs by their copies widens the ask gap (−0.80 pp by unique leg, −1.83 by copy), and CLA-489 tied part of the CLA-219 excess to reuse. This pass turns that into a pre-bet per-leg feature and adds the within-cell stratification, the placebo, the mechanism checks, the `*PROT` 96c+ exemption and the spec.
2. **Two-sided ticket counterfactual for a reuse cap of 3 (G-REUSE).**
   - **Missed tickets:** in 6 of the 19 losses that missed by one leg, the single miss was a reused leg. In 49 of 297 losses, every miss was a reused leg.
   - **Winners passed up:** 1 of the 5 Dec winners carried a reused leg.
   - On realised outcomes, swapping every reused leg for a fresh leg at the same ask raises expected wins from **6.18 to 7.45 (+21%)** if the measured effect is real, or to 6.72 (+9%) at half the effect.
   - **Cost:** 1,939 of 11,434 ticket-legs (17%) would need replacing. Under the standing order, a capped leg is replaced by **a different player**, never a tighter rung of the same player. Supply is the binding constraint (CLA-734).
3. **Same-game concentration (CoS §3a) changes variance, not hit rate.**
   - On every slate the single most-killing game sank 41–100% of the lost tickets (median 79%). Dec 26 MEM@LAC alone sank 33 of 38.
   - On top of the reuse effect, game concentration adds nothing to leg accuracy. This matches CLA-736's within-ticket null.
   - A game cap therefore smooths day-to-day P&L but does not raise expected ticket wins.
4. **The D2 fill/fair ≥ 0.60 gate is neutral on hit rate.** Legs on tickets with fill/fair < 0.60 hit −0.6 pp against the ask, the same −0.6 pp as tickets at ≥ 0.60. The gate belongs in pricing and is not a lever for leg accuracy. Separately, **78 of 83** pre-seal fills (Dec 23–26) carry no `prebet_audit_verdict` field at all, and the 5 that do all say BLOCK.
5. **D4 cash-out versus hold, two-sided (16 pre-seal cash-outs).**
   - 12 cash-outs were on tickets that later settled NO; selling saved **$714.13**.
   - 4 were on tickets that later settled YES; selling left **$74.83**.
   - The cash-out price is calibrated: 4.20 YES settlements expected, 4 observed, Brier 0.066. The realised +$639 is therefore variance, and one Dec 25 leg on three tickets supplied $549.71 of it.
   - Selling costs about 4.7% of gross in fees in expectation ($38.79).
   - **No hold-or-sell rule is supported.** Auto-cash-out stays OFF.
6. **The post-mortem ledgers mislabel exactly the tickets that matter.** This is the most actionable finding.
   - `legs_all.jsonl` flags 6 Dec tickets `ticket_won=true`. Only **2** hit every leg. The other **4 are cash-outs on tickets that settled NO**, which puts 167 legs under won tickets.
   - It also **omits 4 true all-hit tickets**.
   - In the combo ledger, the 5 Dec 25–26 cash-out tickets, and no others, have **no per-leg grade rows**.
   - Placement timestamps (`placed`) went **null from Dec 26**: 41 of 41 Dec 26 tickets and 29 of 29 Dec 27 tickets. That is why the CoS D3 question ("placed after the 12:36 PM override?") cannot be answered.
7. **Dabble.** 97 of 108 graded slips are 16 legs. Every non-16 slip is from Oct 29–Nov 10, apart from one paper 8-leg slip on Dec 17. The last **real** graded slip is **Dec 11**, so tracking from Dec 12 to Dec 26 is empty, which confirms the CoS "stale" flag. The real-slip leg hit rate is 64.7% and the 10 December real slips won 0.

**No live change.** Proposed shadow work: G-REUSE (§10) and four ledger fixes (§8). The ledger fixes are research tooling, but they still need an owner run.

---

## 1. What the CoS sweep claimed, and what a post-mortem can test

| CoS item | Claim | Testable pre-seal? | Where |
|---|---|---|---|
| §3a / CoS-104 | One game-outcome leg repeated across 13 tickets sank them all; a same-side stacking guard is needed | Yes. Generalised to "any leg on many tickets", plus slate-level game concentration | §3, §4, §5 |
| D2 | Pre-bet audit always BLOCKs; fill/fair < 0.60 on 7 of 11 PROT tickets | Yes, on the Dec 23–26 fills | §6 |
| D3 | Placement time is missing, so override compliance cannot be checked | Yes, as a ledger field audit | §8 |
| D4 | Two cash-outs left $1,003.95; study hold versus cash-out "as research only" | Yes, on 16 pre-seal cash-outs | §7 |
| §2.8 | Loss Autopsy stalled; counts cash-outs as wins | Yes | §8 |
| §1b | Dabble tracking stale | Yes | §9 |
| §2.8 | Line Movement "no closed legs" may hide blank `event_id` | **No.** It needs the CLV ledger joined to snapshot data, which I will not open | §13 |

---

## 2. Data

- **Source.** `data/real_kalshi_combos.jsonl`. For each combo ticker I took the newest per-leg grade row: the rows with no `event` field whose legs carry `outcome` and `side_ask`. That gives 604 tickers.
- **Filters** (giving `CLA-743_scripts/g743_clean.jsonl`):
  - drop any ticket with a leg dated Dec 27 or later;
  - drop any ticket with an unfinalized leg;
  - drop tickets with a `cwbb` leg (outside the core 6 sports);
  - drop void legs.
  - **571 tickets** survive, Sep–Dec 26.
- **December panel (Dec 1–26):**
  - 302 tickets on 22 slates.
  - 11,434 ticket-legs, which are 5,991 unique (slate, leg) pairs. That is a copy factor of 1.91, consistent with CLA-735's 1.9x.
  - 1,495 ticket-legs have no recorded ask, which leaves 5,070 priced unique legs.
  - 5 tickets hit every leg.
- **Coverage gap.** Of the 152 Dec tickets with a fill row and a `slate_date`, 5 have no leg-grade row: FI7VAYTV7, NTDGYIK6W, MZNGRATHN, PSPHSHSCH and E2I2NMAUR. **These are exactly the Dec 25–26 cash-outs.** So FI7VAYTV7, which hit 10 of 10 on Dec 26, is missing from my panel. The true number of all-hit December tickets is **6**, not 5. I left it out rather than rebuild its legs from free-text notes.

---

## 3. Test A: cross-ticket leg reuse and leg accuracy

**Feature (pre-bet, known at build time).** `reuse_count(leg, slate)` is the number of tickets on the slate, across all waves and labels, that contain the same `market_ticker:side`. In the backtest `m` counts every copy on the slate, so it is the final reuse count. A live guard sees only the copies already built (§10).

### 3a. Calibration by reuse bucket (unique legs, Dec 1–26)

Excess = mean(hit − ask) in pp. SE_bin is binomial; SE_cl is clustered by game.

| m (tickets carrying the leg) | Priced legs | Games | Mean ask | Excess pp | SE_bin | SE_cl | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3,075 | 468 | 0.862 | −0.46 | 0.60 | 0.71 | 0.1159 |
| 2–3 | 1,362 | 264 | 0.870 | −0.53 | 0.89 | 1.04 | 0.1107 |
| 4–9 | 573 | 122 | 0.890 | **−3.66** | 1.28 | 1.73 | 0.1232 |
| 10+ | 60 | 23 | 0.864 | **−13.02** | 4.36 | 6.27 | 0.1986 |

### 3b. Stratified effect (m ≥ 4 against m ≤ 3 in the same class × ask band)

D is estimated within 20 cells. "Composition" is the excess the reused legs would show if they behaved like same-cell unique legs.

| Cut | N (reused legs) | D pp | SE | Note |
|---|---:|---:|---:|---|
| All Dec, m ≥ 4 | 627 | **−3.6** | 1.4 bin / **1.7 cl** | raw −4.7; composition −1.1 |
| m ≥ 2 | 1,937 | −0.8 | 1.0 | |
| m ≥ 10 | 58 | −12.4 | 4.5 | |
| **Walk-forward h1, Dec 1–16** | 249 (58 games, 5 dates) | −4.0 | 3.2 cl | |
| **Walk-forward h2, Dec 17–26** | 373 (63 games, 6 dates) | −2.9 | 1.7 cl | the rule (m ≥ 4) was fixed in advance, from CoS-104, not fitted on h1 |
| Drop Dec 26 | 488 | −3.4 | 1.6 | |
| Drop Dec 21 | 516 | −3.7 | 1.5 | |
| Drop Dec 11 | 502 | −2.9 | 1.6 | |
| **Placebo** (reuse flag permuted within date × cell) | 627 | −0.6 | 1.5 cl | |
| **After hand rules** (no `*PROT` YES under 96c, no NCAAB, no unprotected player YES) | 327 (71 games) | **−3.4** | 2.5 cl | z −1.4. h1 −3.9 (4.3, 19 games); h2 −3.4 (2.5, 51 games) |

### 3c. Mechanism checks

| Check | m ≤ 3 | m ≥ 4 | Reading |
|---|---:|---:|---|
| Excess against the first copy's ask | −0.5 | −4.6 | |
| Excess against the mean ask across copies | −0.5 | −4.7 | |
| Excess against the **lowest** ask across copies | −0.5 | **−4.2** | not a stale-ask or wave-drift artifact |
| Mean ask range across copies | 0.1c | 0.9c | 7.3% of reused legs moved by 3c or more |
| `cal_use` − ask (model gap) | −0.9 | −0.8 | **not** model adverse selection: the builder did not reuse legs because the model liked them more |
| Excess against `cal_use` | +0.7 | −3.3 | the model is fooled as badly as the ask |
| Brier, ask / `cal_use` (n_cu 2,495 / 317) | 0.1183 / 0.1193 | 0.1386 / 0.1378 | |

### 3d. By leg group (D in pp, clustered SE)

| Group | N reused | D | SE_cl |
|---|---:|---:|---:|
| Player NO (ceilings) | 276 | −4.0 | 3.0 |
| `*PROT` YES under 96c | 199 | −2.9 | 2.6 |
| Game line, spread or total | 89 | −3.2 | 4.4 |
| Unprotected player YES | 33 | −9.2 | 7.7 |
| **`*PROT` YES 96c and above** | 30 | **+0.1** | 0.2 |

**Reading.** The penalty is spread across leg groups and is not concentrated in one. It vanishes only on the safe `*PROT` YES 96c+ rung, which almost never misses. That fits the CLA-305 finding that the safest rung gains +14.6 pp, so the guard exempts that rung.

**Hypothesis (unproven) for why reuse hurts.** A leg the builder picks over and over is usually a star player in the featured game. Examples are Ingram AST, Coward PTS and Booker AST in Dec 26 MEM@LAC (16, 15 and 13 tickets), and McDavid PTS NO on Dec 3 (13 tickets). Those markets may carry a popularity premium in the Kalshi ask that the model inherits, because `cal_use` is anchored to the ask. This is the same direction as the favourite–longshot bias, but on the leg level. Sora logs it as a hypothesis (§12).

---

## 4. Test B: two-sided ticket counterfactual for a reuse cap

Dec 1–26: 302 tickets and 5 wins (6 with the missing FI7VAYTV7).

| Side | Count |
|---|---:|
| Tickets with at least one reused (m ≥ 4) leg | 207 (mean share of legs reused: 31.8%) |
| **Missed:** lost tickets with at least one reused-leg miss | 166 of 297 |
| **Missed:** lost tickets where **every** miss was a reused leg | 49 |
| **Missed:** one-leg-short losses whose single miss was reused | **6 of 19** |
| **Passed winners:** winners that carried a reused leg | **1 of 5** (3OGKZC4T5, Dec 16, 1 reused leg out of 9) |

**Realised-outcome counterfactual.** Keep every non-reused leg's actual result and replace each reused leg with a fresh leg at the same ask. There are 52 tickets whose non-reused legs all hit. For each, the counterfactual win probability is Π(ask − h) over its reused legs, summed over the 52:

| Haircut h on the fresh replacement legs | Expected wins |
|---|---:|
| 4.7 pp (what reused legs actually did, i.e. the null) | 6.18 |
| 2.5 pp (half the measured effect) | 6.72 |
| 0.5 pp (what unique legs actually did) | **7.45** |
| Realised | 5 |

The gain is **+1.27 expected wins (+21%)** across the 302 tickets if the effect is real, and +0.54 (+9%) at half strength. The swap costs the one reused-leg winner 0.085 expected wins (0.915 against 1).

**Supply cost.** A cap of 3 copies forces 1,939 replacements out of 11,434 ticket-legs (17%), covering 661 unique legs. The worst case is Ingram 2+ AST `*PROT` YES at 0.89 on Dec 26, carried by 16 tickets, which missed. On a thin slate this pushes the builder toward shorter tickets. CLA-734 says that is the right direction anyway: leg count is the failure.

---

## 5. Test C: same-game concentration (CoS §3a) moves variance, not hit rate

For each slate with 5 or more tickets: the game whose misses sank the most lost tickets ("killer share"), and the game on the most tickets ("coverage").

| Slate | Tickets | Lost | Killer game | Killer share | Top-coverage share |
|---|---:|---:|---|---:|---:|
| 12-03 | 30 | 30 | CHI@NSH | 60% | 90% |
| 12-11 | 18 | 18 | NYR@DET | 94% | 100% |
| 12-16 | 19 | 18 | LAL@MIN | 78% | 89% |
| 12-21 | 36 | 36 | DEN@LAC | 75% | 86% |
| 12-23 | 21 | 21 | GSW@LAC | 81% | 95% |
| 12-25 | 34 | 34 | OKC@MIN | 41% | 79% |
| 12-26 | 38 | 38 | MEM@LAC | 87% | 100% |
| All 17 slates | | | | 41–100%, **median 79%** | 71–100% |

Each slate is in effect one bet on one or two games. Expected ticket wins are linear in leg probabilities, so a game cap that swaps legs at equal true probability leaves expected wins unchanged, and only the reuse effect in §3 changes the mean. CLA-736 found within-ticket same-game coupling near zero: the covariance of 85c+ pairs of different players in the same game was within ±0.4 pp in all 14 cells. So **a game-exposure cap is a variance tool, and G-REUSE is the hit-rate tool.** Both point the same way, and G-REUSE is the one with measured lift.

---

## 6. Test D: the fill/fair gate and pre-bet audit (CoS D2)

There are 83 `combo_fill` rows dated Dec 23–26 (earlier fills have no `slate_date`). 66 carry `fill_to_fair` and 25 of those are below 0.60. Median fill/fair by date: Dec 23 0.62, Dec 25 0.53, Dec 26 0.86.

| Bucket | Tickets joined to grades | Mean legs | Priced legs | Mean ask | Leg excess pp (SE) | Wins |
|---|---:|---:|---:|---:|---:|---:|
| fill/fair ≥ 0.60 | 37 | 35 | 1,258 | 0.896 | −0.6 (0.8) | 0 |
| fill/fair < 0.60 | 22 | 37 | 820 | 0.857 | −0.6 (1.2) | 0 |

- **Fill/fair carries no information about leg accuracy.** It measures payout efficiency, which the CoS sweep's standing rule (keep ≥ 0.60 as a hard check) correctly treats as a price gate. It will not raise hit rates and should not be sold as if it does.
- **`prebet_audit_verdict` appears on 5 of 83 pre-seal fills**, all Dec 26, all `BLOCK`. On Dec 23–25 the field is absent, not PASS. So the sweep's "28 of 28 BLOCK" is a Dec 27-only observation (sealed), and the earlier history cannot test whether the audit separates winners. Fix F4 in §8 makes the field mandatory.

---

## 7. Test E: cash-out versus hold (CoS D4, the inverse study on pre-seal data)

All 16 `close` events before Dec 27 were joined to the later formal settlement (`settlement` or `missed_legs_final_regrade` rows).

| | Count | Dollars |
|---|---:|---:|
| Cash-outs, market later settled **NO** (selling saved) | 12 | **<redacted>** proceeds that holding would have lost |
| Cash-outs, market later settled **YES** (selling left money) | 4 | **<redacted>** (max payout <redacted> against proceeds <redacted>) |
| Net realised advantage of cashing out | | **+$639.30** |
| Stake | | $103.04 |
| Gross proceeds (= fair hold value at the sale price) | | $831.68 |
| Fees | | $38.79 (4.7% of gross) |
| YES settlements expected from sale prices | 4.195 | |
| YES settlements observed | 4 | Brier 0.0659 |

**Reading.**
- The sale price was calibrated. Holding at a fair price has the same expected value as selling minus fees, so **in expectation, cashing out cost $38.79**.
- The realised +$639 is variance. $549.71 of it came from three Dec 25 tickets that all died on **one** leg (Derrick Jones Jr. 3+ steals NO, which finished on 3 steals). The effective sample is about 10 independent decisions.
- This argues for leaving auto-cash-out **locked OFF** and treating each cash-out as a manual decision.
- **A testable edge for later:** placed legs underperform their asks by 0.5–4.7 pp (§3). So the market's cash-out bid for a ticket with k open legs may overstate the true hold value by roughly (1 − ε)^k. If that is right, selling late tickets with many open legs is +EV. The 16 events here cannot detect it (4.20 expected against 4 observed). It is logged for Maya (§12, H2).

---

## 8. Test F: post-mortem ledger label audit (CoS §2.8 and D3)

| # | Defect | Evidence (Dec 1–26 unless stated) | Effect on post-mortems | Fix (owner: Results & Grading / Loss Autopsy) |
|---|---|---|---|---|
| F1 | **Cash-outs labelled wins** in `legs_all.jsonl` (CLA-732 found this first; it is confirmed here and still unfixed) | 6 tickets `ticket_won=true`. 2 are true all-hit tickets (7GL3BFDWF, FI7VAYTV7). **4 are cash-outs on NO-settled markets**: MZNGRATHN, PSPHSHSCH, E2I2NMAUR (one miss each) and NTDGYIK6W (4 misses, `ticket_n_missed` null). That is 167 legs. | Any filter trained on `ticket_won` learns from a positive label that is wrong 67% of the time | Add `ticket_outcome ∈ {won_settled, lost_settled, cashout_then_yes, cashout_then_no}`; set `ticket_won` to market settlement only |
| F2 | **True wins missing** from `legs_all.jsonl` | D16_LIVE_HI2 (3OGKZC4T5, 9 of 9) and the three Dec 15 untracked tickets that settled YES (352PKOKQD, EF3OT736F, W2OOXWOEE) are absent | Winners are under-counted while losers are complete, which biases every two-sided counterfactual toward "veto more" | Backfill every combo ticker that has a `settlement` row |
| F3 | **No leg-grade rows for cash-out tickets** in `real_kalshi_combos.jsonl` | Exactly the 5 Dec 25–26 cash-outs lack them (5 of 152 Dec tickets) | Legs on the best-performing tickets drop out of leg calibration | Write the per-leg grade row at final regrade, whether or not the position was sold |
| F4 | **`placed` timestamp null from Dec 26**, and `prebet_audit_verdict` mostly absent | `placed` null on 2 of 30 (Dec 25), **41 of 41 (Dec 26)** and **29 of 29 (Dec 27)**; set on every earlier date. Verdict present on 5 of 83 fills. | The CoS D3 compliance question cannot be answered. Lead-time and stale-quote studies lose Dec 26 onward | Restore `placed` (UUIDv7 `order_id` decodes to milliseconds) and make `prebet_audit_verdict` mandatory on every fill row |

**Status update on the CoS sweep.** `legs_all.jsonl` was rewritten at 08:21 today and now holds rows through Dec 27 (counted, not read). So the sweep's "Loss Autopsy STALLED" item is resolved, but F1 to F4 remain.

`ledger_label_lint()` in the prototype implements the F1 and F4 checks.

---

## 9. Dabble 16-leg accuracy (CoS §1b)

Source: `research/loss_autopsy/dabble_audit.json`, which holds 118 slips: 108 graded, 9 pending, 1 with no legs. I used the graded slips dated before Dec 27.

- **16-leg compliance.** 97 of 108 graded slips are 16 legs. The 11 that are not were all delivered Oct 29–Nov 10, except one **paper** 8-leg slip on Dec 17. Every real slip since Nov 10 is 16 legs, so the standing order holds.
- **Accuracy.** Real slips hit 64.7% of legs (14 real slips). The 10 December real slips (Dec 8–11) missed 3 to 9 legs each and won 0.
- Miss distribution across all 97 16-leg slips: 0 misses 1, 1 miss 5, 2 misses 7, 3 misses 12, 4 misses 12, 5 or more 60.
- **Tracking gap.** No real Dabble slip is graded from Dec 12 to Dec 26. Either none were placed or none were recorded. Only Blaine can say which, so this is a question, not a finding.
- **G-REUSE carries over to Dabble.** Dabble 16s built from the same day's Kalshi pool share legs with the Kalshi tickets. The cap should count Dabble copies into `reuse_count`, so that a Dabble leg is not the 4th copy of a Kalshi leg. I have not measured this on Dabble; the sample is too small.

---

## 10. Specification: G-REUSE shadow guard

**Feature definitions**
- `leg_key = market_ticker + ":" + side`
- `reuse_count_before(leg_key, slate_date)` = number of distinct combo tickers in `data/real_kalshi_combos.jsonl` (`combo_fill`, `combo_placed`, `accept_fill`), in the current placer dry-run output, and in Dabble slips for `slate_date` that contain `leg_key`. The candidate's own copy is not counted.
- `prot96 = series contains "PROT" AND side == "yes" AND ask >= 0.96`

**Rule (shadow, never blocking)**
```
for leg in candidate.legs:
    rc = reuse_count_before(leg_key, slate)
    if rc >= 3 and not prot96:
        action = SWITCH_PLAYER          # same class and ask band, different player or market
                                        # never a tighter rung on the same player (standing order)
        p_shadow = ask - 0.036
    else:
        action = KEEP
        p_shadow = ask - 0.005
```
In the backtest the threshold is `m >= 4` copies in total, which is the same as a live `rc >= 3` when the candidate would be the 4th. Prototype: `CLA-743_scripts/cla743_reuse_guard.py` (not executed).

**Shadow output schema** (`cla743_reuse_shadow_v1`, JSONL, one row per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla743_reuse_shadow_v1` |
| `written_at_utc` | ISO-8601 | write time; must precede the leg's tip |
| `slate_date` | date | |
| `candidate_id` | str | placer label or rung id |
| `leg_key` | str | `ticker:side` |
| `ask` | float | ask at build time |
| `reuse_count_before` | int | copies already on the slate |
| `slate_tickets_seen` | int | tickets counted |
| `prot_yes_96_exempt` | bool | |
| `action` | enum | `KEEP` or `SWITCH_PLAYER` |
| `p_shadow` | float | ask minus haircut |
| `outcome` | 0/1/null | filled by the grading join |
| `graded_at` | ISO-8601/null | |

**Promotion criteria**, all of which must hold before Blaine sees a promotion request:
1. At least 400 newly flagged unique legs, graded after Dec 28 and **outside the sealed Dec 27+ research holdout**, which stays untouched. Forward data accrues only as new slates settle and is read only by the shadow grader.
2. Forward stratified D ≤ −2.0 pp with **forward t ≥ 3.0** (game-clustered), measured **after the hand rules** (on legs that pass the `*PROT` 96c, NCAAB and unprotected-YES rules), with the same sign in each forward half.
3. Placebo |D| < 1 pp on the same forward window.
4. On realised outcomes, the counterfactual expected wins of capped tickets beat the actual tickets, and the 95% CI of the paired difference excludes zero.
5. Replacement supply: on at least 80% of slates, every capped leg can be replaced by a leg of the same class and band at no worse fill/fair (the D2 hard check stays at 0.60).
6. Every tested version is logged in the multiple-testing ledger (§13).

---

## 11. Maya red team

| Attack | Result |
|---|---|
| "Reuse is a proxy for big slates and bad days." | The effect is stratified within class × ask band. It holds when Dec 26, Dec 21 or Dec 11 is dropped. The permutation within date × cell gives −0.6, so the date mix does not create it. |
| "Reused legs sit in a few games, so the SE is fake." | The game-clustered SE is 1.7 against a binomial 1.4, and z stays about −2.1. Fair point, though: 122 games and 11 dates is thin. **That is why the status is SHADOW.** |
| "Copy inflation." | Each unique (slate, leg) is counted once. `m` is the copy count, not the sample weight. |
| "Stale asks on later waves." | Against each leg's lowest ask across copies the result is still −4.2. |
| "The model chose them because it saw edge (winner's curse)." | The model gap is the same for reused and other legs (−0.8 against −0.9), so the builder's choice was not driven by model edge. |
| "Multiple testing." | 12 versions in this pass, so Bonferroni needs z ≥ 2.87 and −2.1 fails. Not promotable. |
| "It just re-learns the hand rules" (the CLA-732 trap). | Partly. After the hand rules the effect is the same size (−3.4) but the sample halves, so z is −1.4. The effect is not a re-labelled `*PROT` under 96c (within-cell D for that group is −2.9), but on the legs that survive the rules it is not yet distinguishable from zero. |
| "Already known" (CLA-732, CLA-489). | Partly. Those passes showed copy weighting widens the ask gap. This pass makes reuse a pre-bet per-leg feature and shows it survives class × band stratification and a placebo. Its incremental value after the rules is unproven. |
| "The counterfactual assumes replacement legs exist and are calibrated." | Yes. The +21% uses unique-leg calibration (−0.5 pp). The half-effect case is +9%. CLA-734 says supply binds, so promotion criterion 5 tests it. |
| "The 5-win panel is biased by F2 and F3." | Yes. FI7VAYTV7 (an all-hit ticket, 10 legs) is missing. Adding it does not change §3, because its legs have no grade rows. In §4 it would sit on the "base ok" side either way. |
| "Cash-out +$639 proves cashing out works." | Rejected. The sale price was calibrated, the effective sample is about 10, and one leg drove $549.71 (§7). |

---

## 12. Sora: exploration notes (also appended to the contrarian backlog by the owner, not by me)

- **H1, leg popularity premium.** Kalshi asks on star-player legs in featured games are bid up by retail, which is why our most-reused legs miss by 4–13 pp. Test: rebuild the reuse result with an outside popularity proxy, such as Kalshi open interest or volume at build time from pool files, in place of our own reuse count. If OI-high legs underperform the ask without our tickets, the edge is structural and the fix is a selection penalty, not just a cap. → Maya.
- **H2, cash-out bid overstates hold value when many legs are open.** Because placed legs run below their asks, the combo bid with k open legs may sit above true fair by about (1 − ε)^k. Test on pre-seal `close` and `settlement` pairs plus paper "would-have-sold" quotes. It needs 100 or more events; today there are 16. → Maya.
- **H3, portfolio entropy as a ticket-builder objective.** Treat the slate as one portfolio: maximise P(at least one win) subject to expected wins, using the per-leg reuse penalty as a coupling cost. This is the inverse view of CoS-104, where the objective is diversity rather than a cap. It needs a simulator (Agent37 lane).
- **Dead end:** fill/fair as a hit-rate signal. It is purely a price measure (§6).

---

## 13. Multiple-testing ledger (this pass) and what I did not check

**Versions tested (12):**
1–3. Reuse thresholds m ≥ 2, ≥ 4, ≥ 10.
4–8. Five leg-group splits.
9. Fill/fair < 0.60 against ≥ 0.60.
10. Cash-out price calibration.
11. Model-gap mechanism.
12. Reuse scored after the hand rules.

Robustness runs, not new hypotheses: the two halves, three leave-one-date-out runs, three ask definitions, and the placebo.

**Not checked:**
- **Line Movement blank `event_id`** (CoS §2.8). It needs the CLV ledger joined to snapshot data, and I will not open `snapshots.db`.
- **Dabble leg reuse.** The sample is too small.
- **Stake-weighted dollars for G-REUSE.** Stakes are not in the leg-grade rows. Expected wins are reported instead.
- Anything dated Dec 27 or later, apart from the `placed` field count in F4.

---

## 14. Actions (owner-side; none executed)

1. **Results & Grading / Loss Autopsy:** fix F1 to F4. F1 and F4 are first, because every post-mortem filter and the D3 compliance question depend on them.
2. **Claude Architect / Devon:** run `cla743_reuse_guard.py` in shadow on each dry run from Dec 29, outside the sealed holdout, and grade it forward.
3. **Bet Placer (CoS-104 owner, back Dec 29):** treat G-REUSE as the hit-rate half of CoS-104 and the game cap as the variance half. The `*PROT` YES 96c+ exemption keeps the safe rung usable.
4. **Blaine:** no decision needed from this pass. D4 stays manual, and auto-cash-out stays OFF.
