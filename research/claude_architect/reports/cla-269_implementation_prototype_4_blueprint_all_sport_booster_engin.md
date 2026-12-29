# CLA-269 — Implementation prototype: all-sport booster engine (GB-145 section 4)

**Date:** 2026-12-27 (session 08:58–09:42 AM PT). **Worker:** Claude Architect, worker 8.
**Reference input:** `research/discovery/all_sport_booster_universe.md`, section 4 ("Blueprint: all-sport booster engine").
**Builds on:** CLA-179 and CLA-210 (walk-forward validation of the same blueprint), CLA-262 (booster-leg counts prototype), CLA-261 (combo eligibility lint), CLA-176 (marginal leg credit), CLA-111 (Dabble engine).
**Status:** shadow prototype. Nothing here places a bet, sends an RFQ, opens a database or edits production code.
**What ran:** every number in this report came from single-line inline `jq` on JSONL extracts. The runner refused `python3` (`python3 -c "print(1)"` at 08:59 AM PT), so the Python port and its tests are saved beside the report and have **not** been executed (section 5.3).

All files named below are under `research/claude_architect/reports/CLA-269_scripts/` unless a longer path is given.

## Executive summary

The blueprint has six items. Two earlier briefs tested them and most of the proposed vetoes failed, so this prototype implements what survived: admit legs by class and price band, price each leg at its own mid, keep tickets to one leg per game, and cap the expected misses per ticket. It adds a ticket assembler, a pre-bet audit and a 16-leg Dabble selector, each with a shadow output file.

1. **Leg admission works as intended.** On 3,779 graded core-tier legs outside NCAAB (19 slates, Dec 3–26; NBA and NHL NO ceilings at a 90–97c ask), the hit rate was 92.9% against an engine probability of 92.3% (+0.65 points, date-clustered SE 0.47). Brier score 0.0655, the same as the ask. Legs at a 98c ask are held out: they hit 94.3% against 96.8% (−2.4 points, SE 1.1, negative in all four folds).
2. **Engine tickets came in at the predicted rate.** With a miss budget of 0.69 expected misses per ticket, one leg per game and each leg on one ticket only, the replay built 136 tickets on 17 slates. 79 were clean (58.1%) against 54.8% predicted (slate-clustered SE 5.9 points). Mean misses were 0.54 against 0.59 expected. At a flat $5 per ticket, $680 staked returned $681.00 at posted prices and about $669.75 at the estimated RFQ multiple.
3. **Copies of a leg across tickets are the main avoidable risk.** Letting a leg sit on 4 tickets left the mean almost unchanged but gave 5 of 17 slates with no clean ticket, against 0 of 17 with a cap of 1. Slate-level variance was 4.1 times the independent level with a cap of 4, 2.1 times with a cap of 2 and 1.8 times with a cap of 1. The prototype's default cap is 1.
4. **Protected floors (`*PROT` YES) need a bigger haircut below 96c than the 3c in CLA-210.** A haircut fitted on earlier dates only (5.3c to 6.4c) beat both the ask and ask − 3c on Brier on the later dates. At 96c and above, 77 of 77 hit, so the engine uses the mid there. One caution: on real tickets the 6c haircut over-predicted misses by about 10%, so it stays a shadow setting until it passes section 9.
5. **Team tails are not validated outside NCAAB.** The only large sample of line legs with real asks is NCAAB, which stays off Kalshi parlays. On that shadow sample, tickets ranked by quote tightness missed 0.64 legs against 0.50 expected (z = 2.1). Ranked by probability the gap was 0.56 against 0.50 (z = 1.0). The team-tail module therefore ships with probability ranking and its own promotion test.
6. **Pre-bet audit, replayed on 277 real tickets (Dec 3–26):** 190 would be blocked (standard YES prop without `*PROT`, or an NCAAB leg) and 87 warned; none passed. Of 232 fully priced tickets, 208 carried more than 3 expected misses; none of those was clean, and $387.96 staked returned $0. Engine expected misses were 1,343.7 against 1,374 actual (2.3% low).
7. **Dabble 16-leg selector:** on 30 slates it built a slip of exactly 16 legs; 331 of 480 legs hit (69.0%) against 67.1% predicted. Where it had more than 16 candidates (15 slates), the selected legs hit 67.5% and the rest 59.3%.
8. **Forward test registered.** Eight shadow tickets for the Dec 27 slate (65 legs, quotes to 8:13 AM PT) are saved ungraded. Predicted: 3.9 clean tickets and 59.6 leg hits.

**Recommendation:** run the engine in shadow from Dec 27. Promote only against the marks in section 9. Nothing here supports raising stakes: a booster leg costs about half its bid-ask spread, so an 8-leg engine ticket has an expected cost near 5% of stake.

## 1. Scope and standing rules

- Six core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Any other series is rejected with `non_core_sport`.
- NCAAB legs are scored for calibration but never go on a Kalshi parlay (`ncaab_on_kalshi`).
- `*PROT` is mandatory on every YES player prop. A standard YES prop is rejected with `yes_prop_needs_prot`.
- Every Kalshi ticket row carries `checks.protected_picks: true`. CLA-207 found that the ledger's "Protected Picks" flag counts `*PROT` legs, while the reference input uses the name for the one-miss collection. The engine therefore reports both P(no miss) and P(at most one miss) for every ticket. Which payout applies is the owner's call.
- Dabble slips are exactly 16 legs. If 16 cannot be found, the selector returns a block, never a shorter or longer slip.
- When a safer ceiling rung has used its exposure cap, the assembler moves to a different player. A tighter rung of the same player is never offered (section 4.3).
- Leg hit probability and calibration come first. Payout is reported, in dollars, but never used to admit a leg.

## 2. From blueprint to modules

| Blueprint item | What earlier briefs found | What the prototype does |
|---|---|---|
| 1. Independent tail totals and alt spreads, with veto filters by sport | Line-relative tables calibrated within 2 points; the sport filters changed Brier by 0.0001 or less (CLA-179) | Module `M1_team_tail`: total NO, total YES floors, alt-spread NO. No sport veto. Priced at the mid |
| 2. Role-locked structural NO ceilings | Role lock rejected: −0.4 points on tight quotes over 18 slates (CLA-210) | Module `M2_no_ceiling`: every prop NO at 90–97c with a quote 5c wide or less. No role input |
| 3. Live cushion scanner | Cushion legs are quoted at 99.8–99.9c and add no payout (CLA-124) | Not built. Version 1 is pre-game only (section 11) |
| 4. RFQ haircut map | Independent legs get full credit below 20x posted; same-game legs get 92–96% (GB-145, CLA-176) | One leg per game per ticket. `mult_est` = posted multiple to the power 0.97. A `maker_dropout_99c` monitor on legs at 99c or more. No RFQ is sent |
| 5. Game-script stacking | Same-game overlay null (CLA-104) | Off |
| 6. Integration | `*PROT` YES below 96c under-hits by 6–7 points (CLA-210, CLA-262) | Module `M6_prot_floor` with a 96c line and a haircut below it; rule checks on every ticket; pre-bet audit; Dabble selector |

## 3. Data

| Source | Rows | Used for |
|---|---:|---|
| `CLA-262_scripts/legs_panel.jsonl` | 34,514 quoted sides, 22 slates, Dec 3–26 | Leg tiers, pool, ticket replay. Tracker panel (last quote before each leg's tip) for Dec 3–25 plus the graded Dec 26 universe |
| `CLA-262_scripts/legs_d27.jsonl` | 1,295 sides | Dec 27 forward seed (quotes 6:08–8:13 AM PT, ungraded) |
| `CLA-261_scripts/replay_in_prot.jsonl` | 817 rows, 652 unique `*PROT` YES legs asked 80c or more, Dec 21–26 | Protected-floor haircut, walk-forward |
| `CLA-206_scripts/tl2.jsonl` | 10,953 ticket-leg rows on 277 real tickets, Dec 3–26 | Pre-bet audit replay |
| `CLA-111_scripts/wf_legs.jsonl` | 962 graded Dabble legs, Oct 21–Dec 25, each with a probability fitted on earlier dates only | Dabble 16-leg selector |

What the panel does not contain, and what that means:

- No `*PROT` tickers and no NBA or NHL team markets (the tracker does not log them). Outside NCAAB, the ticket replay is therefore a test of NO ceilings. Team-tail evidence is NCAAB (shadow only) plus 23 NFL legs from one day.
- The tracker row is the last quote before each leg's own tip. A real ticket is built at one time, before the earliest tip, so quotes for later games in the replay are somewhat better informed than a real build would see. No outcome information leaks.
- 127 of the 426 Dec 26 core legs come from a quote log whose timestamps were not checked against tip times in this session. Dec 26 results are shown separately (fold F4) and totals are also given without it.
- No MLB, NCAAF or NFL prop legs are in the panel. The classifier handles those series; nothing here validates them.

Folds are chronological blocks: F1 Dec 3–10, F2 Dec 11–18, F3 Dec 19–25, F4 Dec 26.

## 4. Feature definitions and thresholds

### 4.1 Per leg

Input is one quote: ticker, side, ask and bid on that side, displayed size, state. Stage 0 is the CLA-262 `vet` function, unchanged, which derives `sport`, `series`, `cls`, `game`, `unit` and `ladder` from the ticker alone. Stage 1 adds:

| Field | Definition |
|---|---|
| `mod` | `M2_no_ceiling` for a prop NO; `M1_team_tail` for a total NO, a total YES floor or an alt-spread NO; `M6_prot_floor` for a `*PROT` YES; otherwise `none` |
| `ukey` | The thing that can fail once. Props: game and player. Lines: `game|margin` for spread, win-margin and moneyline families together; `game|team_total|TEAM`; `game|game_total`. The joint `margin` key fixes the defect noted in CLA-262 section 7.9 (moneyline and spread residuals correlate +0.34) |
| `w` | ask − bid |
| `p_engine` | See 4.2 |
| `kappa` | ln(ask) ÷ ln(`p_engine`). The share of the leg's survival cost that comes back as payout. 1.0 means the price equals the probability; a 92c ask on a 91.5% leg gives 0.939 |
| `eff` | (1 ÷ ask − 1) ÷ (1 − `p_engine`): marginal payout lift per unit of miss probability, the ratio the blueprint asks for |
| `tier` | `core`, `filler`, `watch` or `out` (4.2) |
| `block` | Reasons the leg is `out` |
| `kalshi_block` | `ncaab_on_kalshi` when the sport is NCAAB |
| `kalshi_ok` | Tier is `core` or `filler` and `kalshi_block` is empty |
| `monitors` | Logged, never blocking: `tail_98c_watch`, `prot_below_96`, `width_not_checked`, `maker_dropout_99c`, `size_not_checked` |

### 4.2 Probability, tiers and thresholds

| Rule | Value | Evidence |
|---|---|---|
| Probability, modules M1 and M2 | Mid of the leg's own bid and ask | CLA-262: hit − mid +0.11 points on 16,267 sides; section 7.1 here |
| Probability, `*PROT` YES at 96c or more | Mid; ask − 1c when no bid is known | Section 7.6: 77 of 77 |
| Probability, `*PROT` YES below 96c | ask − `prot_haircut`. The haircut is the mean of (ask − outcome) over earlier graded `*PROT` YES legs below 96c, at least 30 legs, kept inside 3c to 8c; 3c before that. Value at the Dec 26 close: **6.0c** (575 legs) | Section 7.6 |
| Core tier, M1 and M2 | ask 90c to 97c | Section 7.1 |
| Filler tier, M1 and M2 | ask 80c to 89c. Scored and logged; not used by the assembler | |
| Watch tier, M1 and M2 | ask 98c. Never placed on an engine ticket | Section 7.1: −2.4 points |
| Core tier, M6 | ask 96c or more | Section 7.6; CLA-210 88 of 88; CLA-262 92 of 92 |
| Filler tier, M6 | ask 80c to 95c, counted at the haircut probability | |
| Quote width | 5c or less, else `wide_quote` | CLA-125, CLA-210 |
| Two-sided quote | Required for M1 and M2, else `no_two_sided_quote` | |
| Ask above 98c (M1, M2) or below 80c | `out` | |
| Displayed size below 5, NO side on a YES-only event | `out` (carried from stage 0) | GB-145 section 2 |

The 90–97c band, the 96c line and the 98c hold-out were first seen in CLA-210 and CLA-262 on data that overlaps this panel. They are not out-of-sample here. Only the protected-floor haircut and the Dabble probabilities are fitted on strictly earlier dates.

### 4.3 Pool and ticket assembly

For one slate:

1. Keep core-tier legs with `kalshi_ok` true.
2. Per `ladder` (player, stat and side; or game family, team and side), keep the safest rung: highest `p_engine`, then highest `kappa`, then ticker.
3. Per `ukey`, keep one leg by the same order. A player or a game family appears once in the pool.
4. Rank the pool. Default for NO ceilings: `kappa` descending, then `p_engine`, then ticker. For line legs: `p_engine` descending (section 7.5).
5. Assign legs in rank order. A leg goes to the least-loaded tickets (lowest expected misses so far, then lowest index) that do not already hold a leg from the same game, stay within the miss budget after adding it, and have room. It goes to at most `C` tickets (the copy cap).
6. Emit tickets with at least 4 legs.

Defaults: 8 tickets per slate, miss budget 0.69 (the Poisson mean at which P(no miss) is one half), copy cap 1, at most 16 legs, $5 stake.

Because the pool holds only each player's safest rung, a capped leg is always replaced by a different player. CLA-262 measured that choice: the next tighter rung of the same player hit 81.3%, other players' safest rungs at the same price hit 94.5%.

Per ticket: `exp_miss` = Σ(1 − p). `p_clean` = Πp. `p_le1` = Πp × (1 + Σ(1 − p)/p). `mult_posted` = Π(1/ask). `mult_est` = `mult_posted`^0.97. `payout_if_clean` = $5 × `mult_posted`.

### 4.4 Pre-bet audit of any ticket

Each leg is scored as in 4.1. When only the ask is known (ledger rows), the probability is ask − 1c and width is not checked.

| Result | Condition |
|---|---|
| `BLOCK` | Any standard YES prop without `*PROT`; any NCAAB leg; any leg outside the six sports |
| `WARN` | No block, and any of: expected misses above 0.69; a leg outside the engine tiers; a 98c tail leg; two legs from one game; two rungs of one ladder; a `*PROT` floor below 96c; an unpriced leg |
| `PASS` | Neither |

### 4.5 Dabble 16-leg selector

Input: the slate's candidate legs with a probability (the CLA-111 engine output). Sort by probability descending, then structural unders first (NHL goals or assists "less", NBA double-double or triple-double "less"), then key. Take legs in order subject to one leg per player and at most 4 legs per event. A leg with no event id is keyed by its player, so the event cap does not apply to it; the row counts such legs in `n_event_unknown`. If 16 are found, emit the slip with expected hits, lowest leg probability and P(13 or more hits) from the exact independent distribution. If not, emit `built: false` with `fewer_than_16_candidates`. The cap of 4 per event is proposed, not fitted.

## 5. Prototype

### 5.1 Stages

| Stage | File | Input → output |
|---|---|---|
| 0 | `CLA-262_scripts/stage1_vet.jq` (reused unchanged) | quote → keys and class |
| 1 | `stage1_score.jq` | vetted row → `cla269.booster_engine.leg.v1` |
| 2 | `stage2_build.jq` | slate of leg rows → `cla269.booster_engine.ticket.v1` |
| 3 | `stage3_audit_legs.jq` | real ticket-leg rows (ask only) → scored legs |
| 4 | `stage4_audit.jq` | scored legs of one ticket → `cla269.booster_engine.audit.v1` |
| 5 | `stage5_dabble16.jq` | Dabble candidates → `cla269.booster_engine.dabble16.v1` |

The panel and the Dec 27 file were read as stage-0 output from CLA-262. Stage 3 carries a trimmed copy of the stage-0 key derivation (`vet0`) so that ledger rows, which hold only a ticker, a side and an ask, can be scored directly.

### 5.2 Core logic

```
score(leg):                                   # stage 1
    mod = module_of(leg.cls)
    w   = ask - bid            if both known and bid > 0
    if mod == M6 and ask < 0.96:  p = max(ask - prot_haircut, 0.01)
    elif w is known:              p = (ask + bid) / 2
    elif mod == M6 or ask_only:   p = ask - 0.01
    else:                         p = None

    block = []
    if sport not in six core sports:           block += ["non_core_sport"]
    if cls == STD_PROP_YES:                    block += ["yes_prop_needs_prot"]
    elif mod == none:                          block += ["class_not_listed"]
    if ask is None:                            block += ["no_ask"]
    elif w is None and mod != M6 and not ask_only: block += ["no_two_sided_quote"]
    elif w is not None and w > 0.05:           block += ["wide_quote"]
    if ask < 0.80:                             block += ["ask_below_80c"]
    elif mod != M6 and ask > 0.98:             block += ["ask_above_98c"]
    carry "no_side_on_yes_only_event", "size_under_5" from stage 0

    tier = "out"    if block
         = "core"   if mod == M6 and ask >= 0.96
         = "filler" if mod == M6
         = "watch"  if ask > 0.97
         = "core"   if ask >= 0.90
         = "filler" otherwise
    kalshi_ok = tier in (core, filler) and sport != ncaab

build(slate, cfg):                            # stage 2
    pool = core legs with kalshi_ok
    pool = safest rung per ladder, then one leg per ukey
    pool = sort by (-kappa, -p, ticker)       # or (-p, -kappa, ticker)
    tickets = [empty] * cfg.T
    for leg in pool:
        ok = [t for t in tickets
              if leg.game not in t.games
              and t.exp_miss + (1 - leg.p) <= cfg.B
              and len(t.legs) < cfg.L]
        for t in sorted(ok, key=(t.exp_miss, t.index))[:cfg.C]:
            t.add(leg)
    return [t for t in tickets if len(t.legs) >= 4]
```

### 5.3 What was executed

- **Executed (jq, inline):** stages 1 to 5 and every backtest summary. Outputs are listed in section 12.
- **Saved stage files checked against the runs.** A saved `.jq` file cannot be run from disk in this runner, so each body was pasted inline. After saving, the five stage files were pasted once more and their outputs compared byte for byte with the original outputs (`cmp`): stage 1 on the 18-row fixture, stage 2 on the Dec 26 slate (K1 and K3), stage 3 on all 10,953 ticket-legs, stage 4 on three tickets, stage 5 on all 39 Dabble slates. All identical.
- **Not executed:** `cla269_booster_engine.py` (878 lines, standard library only) and `tests/test_cla269_booster_engine.py`. A helper process wrote them from the executed jq programs. Python was refused twice in this session, so no parity run exists. I read the port's `score`, `pool`, `assemble` and `ticket_row` against the jq and found no difference; that is an inspection, not a test. Run `python3 cla269_booster_engine.py --selftest` and `python3 -m unittest tests/test_cla269_booster_engine.py -v` from the scripts folder before any other use. Test group (g) compares the port with every saved output file.

## 6. Unit-test examples

Stage 1 on the 18 fixture quotes (`tests/fixture_expected_score.jsonl`, executed). Selected rows:

| Quote (ask / bid) | Tier | `p_engine` | `kappa` | Why |
|---|---|---:|---:|---|
| `KXNBAPTS-…-DETATHOMPSON9-20` NO, 92c / 91c | core | 0.915 | 0.9387 | Mid; ln 0.92 ÷ ln 0.915 |
| `KXNBAREB-…-DETATHOMPSON9-10` NO, 98c / 97c | watch | 0.975 | 0.7980 | `tail_98c_watch` |
| `KXNBAPTS-…-CHITJONES30-20` NO, 96c / 90c | out | 0.930 | 0.5625 | `wide_quote` |
| `KXNBAPTS-…-CHINPOWELL24-10` YES, 94c / 93c | out | 0.935 | | `yes_prop_needs_prot` |
| `KXNBAPTSPROT-…-CHINPOWELL24-10` YES, 94c / 92c | filler | 0.880 | 0.4840 | ask − 6c; `prot_below_96` |
| `KXNBAREBPROT-…-DALCFLAGG32-4` YES, 97c / 96c | core | 0.965 | 0.8549 | Mid at 96c or more |
| `KXNHLTOTAL-…-PITCAR-10` NO, 94c / 93c | core | 0.935 | 0.9206 | Team tail |
| `KXNCAAMBSPREAD-…-UNC12` NO, 93c / 92c | core | 0.925 | 0.9309 | `kalshi_ok` false: `ncaab_on_kalshi` |
| `KXEPLTOTAL-…-6` NO, 97c / 96c | out | | | `non_core_sport` |
| `KXNHLPTS-…-PITSCROSBY87-2` NO, 88c / no bid | out | | | `no_two_sided_quote` |

A three-leg ticket (checked with jq): asks 0.92, 0.94, 0.95 at probabilities 0.915, 0.935, 0.945.

- `exp_miss` = 0.085 + 0.065 + 0.055 = 0.205
- `p_clean` = 0.915 × 0.935 × 0.945 = 0.8085
- `p_le1` = 0.8085 × (1 + 0.0929 + 0.0695 + 0.0582) = 0.9868
- `mult_posted` = 1 ÷ (0.92 × 0.94 × 0.95) = 1.2172; `payout_if_clean` on $5 = $6.09

Assembly: with two tickets, budget 0.69 and cap 1, legs ranked A, B, C, D from four different games go A to ticket 0, B to ticket 1, then C to whichever ticket has fewer expected misses. If C shares a game with A, it can only go to ticket 1. A leg that would push a ticket past 0.69 is skipped for that ticket.

Audit: a ticket with one standard YES prop is `BLOCK` with `yes_prop_without_prot` whatever its other legs. Dabble: 20 candidates return exactly 16; 15 candidates return `built: false`.

The test file also holds golden values from the executed replay (panel counts by tier, clean tickets per configuration, audit verdict counts).

## 7. Backtests

Standard errors are clustered by slate date. "Points" are percentage points.

### 7.1 Leg tiers

Graded legs from the three modules, by tier. Kalshi scope means the five non-NCAAB sports; in this panel that is NBA and NHL NO ceilings plus 23 NFL line legs.

| Scope and tier | Legs | Slates | Hit | `p_engine` | Hit − p (SE) | Brier, engine | Brier, ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| Kalshi, core (90–97c) | 3,779 | 19 | 92.93% | 92.29% | +0.65 (0.47) | 0.0655 | 0.0655 |
| Kalshi, filler (80–89c) | 4,271 | 19 | 83.96% | 84.10% | −0.13 (0.58) | 0.1337 | 0.1338 |
| Kalshi, watch (98c) | 265 | 17 | 94.34% | 96.76% | −2.42 (1.15) | 0.0540 | 0.0547 |
| NCAAB shadow, core | 4,182 | 19 | 92.28% | 92.30% | −0.02 (0.37) | 0.0707 | 0.0709 |
| NCAAB shadow, filler | 3,032 | 19 | 84.00% | 84.06% | −0.06 (0.69) | 0.1340 | 0.1341 |
| NCAAB shadow, watch | 675 | 19 | 97.48% | 96.75% | +0.73 (0.60) | 0.0246 | 0.0246 |

Kalshi core tier by fold:

| Fold | Legs | Hit | `p_engine` | Hit − p (SE) | Brier, engine | Brier, ask |
|---|---:|---:|---:|---:|---:|---:|
| F1 Dec 3–10 | 1,274 | 91.84% | 92.09% | −0.25 (0.43) | 0.0749 | 0.0749 |
| F2 Dec 11–18 | 1,267 | 92.90% | 92.30% | +0.60 (0.88) | 0.0654 | 0.0654 |
| F3 Dec 19–25 | 812 | 93.60% | 92.31% | +1.29 (1.26) | 0.0603 | 0.0604 |
| F4 Dec 26 | 426 | 95.07% | 92.82% | +2.25 (one slate) | 0.0475 | 0.0471 |

Core tier by sport and module: NBA NO ceilings 2,992 legs, 93.08% against 92.40% (+0.68, SE 0.51). NHL NO ceilings 764 legs, 92.15% against 91.84% (+0.31, SE 0.83). NFL team tails 23 legs on one day, 23 hits. NCAAB team tails as in the table.

Reading:

- The mid is a calibrated probability in the core and filler tiers. It does not beat the ask on Brier; it is better centred (the ask averages 93.2c in the core tier, 0.3 points above the hit rate).
- The 98c hold-out is specific to prop NO legs. Kalshi-scope legs at 98c were short in every fold (−4.1, −2.6, −2.4, −0.9). NCAAB line legs at 98c were not.
- Tiers sort legs by price, which is what they are for. They do not find mispriced legs, and no claim of edge is made.

### 7.2 The pool: one leg per player or game family

After steps 2 and 3 of 4.3, the Kalshi-scope pool has 2,162 graded legs: 93.39% against 92.95% (+0.43, SE 0.48).

| Split | Legs | Hit − p (SE) |
|---|---:|---:|
| Fold F1 / F2 / F3 / F4 | 793 / 700 / 402 / 267 | −0.65 (0.59) / +1.00 (1.04) / +1.02 (1.49) / +1.29 |
| `kappa` 0.90 or more | 802 | +0.73 (1.04) |
| `kappa` 0.80–0.90 | 788 | +0.45 (0.73) |
| `kappa` below 0.80 | 572 | −0.01 (1.10) |
| Width 1c / 2c / 3–5c | 947 / 789 / 426 | +0.75 (0.82) / +0.46 (0.74) / −0.30 (1.47) |

No split differs from zero. Choosing the safest rung per player does not bias the pool for NO ceilings.

### 7.3 Ticket replay

Each configuration builds up to 8 tickets per slate from graded legs, $5 each. "Clean" means every leg hit. Dispersion is the slate-level variance of (clean − predicted) divided by the variance independent tickets would have; 1.0 means independent.

| Config | Rank | Budget | Cap | Tickets | Legs per ticket | Expected misses | Actual misses (SE) | P(clean) | Clean | SE | Dispersion | Posted multiple |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **K1 (default)** | kappa | 0.69 | 1 | 136 | 7.7 | 0.586 | 0.537 (0.076) | 54.8% | 79 (58.1%) | 5.9 | 1.84 | 1.77x |
| K2 | p | 0.69 | 1 | 135 | 9.4 | 0.551 | 0.533 (0.065) | 57.2% | 87 (64.4%) | 4.5 | 1.10 | 1.63x |
| K6 | kappa | 0.69 | 2 | 136 | 7.2 | 0.615 | 0.515 (0.091) | 52.8% | 80 (58.8%) | 6.3 | 2.10 | 1.84x |
| K3 | kappa | 0.69 | 4 | 136 | 6.8 | 0.632 | 0.735 (0.137) | 51.7% | 64 (47.1%) | 8.9 | 4.06 | 1.88x |
| K5 | kappa | 0.357 | 1 | 134 | 4.3 | 0.343 | 0.313 (0.054) | 69.9% | 96 (71.6%) | 4.7 | 1.31 | 1.40x |
| K4 | kappa | 1.68 | 1 | 136 | 10.8 | 0.826 | 0.816 (0.057) | 44.9% | 63 (46.3%) | 4.6 | 1.20 | 2.27x |

All six ran on the same 17 slates. In K4 the budget never bound: with one leg per game, a ticket runs out of games first.

| Config | Ticket Brier, engine | Ticket Brier, product of asks | P(at most one miss) | At most one miss | Staked | Returned, posted | Returned, estimated RFQ |
|---|---:|---:|---:|---:|---:|---:|---:|
| K1 | 0.234 | 0.232 | 88.6% | 123 (90.4%) | $680 | $681.00 | $669.75 |
| K2 | 0.217 | 0.214 | 89.6% | 116 (85.9%) | $675 | $690.63 | $680.92 |
| K6 | 0.248 | 0.246 | 87.8% | 128 (94.1%) | $680 | $734.30 | $720.94 |
| K3 | 0.243 | 0.246 | 87.3% | 112 (82.4%) | $680 | $589.20 | $578.49 |
| K5 | 0.202 | 0.201 | 96.1% | 130 (97.0%) | $670 | $669.03 | $662.35 |
| K4 | 0.210 | 0.212 | 79.6% | 109 (80.1%) | $680 | $626.69 | $612.99 |

K1 by fold:

| Fold | Slates | Tickets | Expected misses | Actual misses | P(clean) | Clean | Staked | Returned, posted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 Dec 3–10 | 7 | 56 | 0.607 | 0.696 | 53.4% | 24 (42.9%) | $280 | $215.25 |
| F2 Dec 11–18 | 6 | 48 | 0.557 | 0.542 | 56.6% | 29 (60.4%) | $240 | $238.87 |
| F3 Dec 19–25 | 3 | 24 | 0.569 | 0.125 | 56.0% | 21 (87.5%) | $120 | $179.09 |
| F4 Dec 26 | 1 | 8 | 0.671 | 0.625 | 49.7% | 5 (62.5%) | $40 | $47.79 |

Without Dec 26: 128 tickets, 74 clean (57.8%) against 55.1% predicted. Misses per K1 ticket: none on 79, one on 44, two on 10, three on 3. Ticket multiples ranged from 1.31x to 1.95x on 4 to 10 legs.

Reading:

- Predicted and realized clean rates agree within two standard errors for every cap-1 configuration (K1 +0.6 SE, K5 +0.4, K4 +0.3, K2 +1.6). The ticket-level budget (expected misses) is a usable control.
- The engine's ticket probability is no sharper than the product of asks on Brier. Its use is the budget and the build rules, not a better forecast.
- Folds swing widely (43% then 88% clean). Seventeen slates of tickets is a small sample; the forward test in section 9 asks for at least 12 more slates.
- Money: the $1.00 gain on $680 is noise. With calibrated mids the expected return at posted prices is (0.924 ÷ 0.930)^7.7 = 95.2% of stake, an expected cost near $33 on $680. With the estimated RFQ multiple it is about 93.5%.

### 7.4 Copy cap

| Cap | Unique legs | Ticket-legs | Clean | Dispersion (clean) | Dispersion (misses) | Slates with no clean ticket | Clean tickets per slate, sorted by date |
|---:|---:|---:|---:|---:|---:|---:|---|
| 1 (K1) | 1,043 | 1,043 | 79 | 1.84 | 1.39 | 0 of 17 | 1, 3, 4, 5, 4, 3, 4, 6, 1, 6, 5, 8, 3, 7, 6, 8, 5 |
| 2 (K6) | 488 | 976 | 80 | 2.10 | 1.91 | 0 of 17 | |
| 4 (K3) | 230 | 920 | 64 | 4.06 | 4.19 | 5 of 17 | 0, 4, 4, 0, 4, 8, 4, 4, 0, 4, 4, 8, 0, 8, 4, 8, 0 |

With a cap of 4 the eight tickets collapse into two sets of four, and one missed leg takes out four tickets. Dec 26 shows it: 0 of 8 clean, against 5 of 8 with a cap of 1. CLA-210 proposed a cap of 4 as a variance control without fitting it; this replay supports a cap of 1, with 2 as the most that should be considered. Even at a cap of 1, tickets on one slate are not fully independent (dispersion 1.84), because they share games.

### 7.5 Rank order, and line legs on NCAAB (shadow)

Kalshi scope: ranking by `kappa` gives a higher multiple per unit of risk. K1 paid 1.77x for a 54.8% predicted clean rate (ln multiple ÷ −ln P(clean) = 0.94). K2 paid 1.63x for 57.2% (0.87). Both were calibrated.

NCAAB line legs, never placed, used here only to exercise module M1:

| Config | Rank | Tickets | Expected misses | Actual misses (SE) | P(clean) | Clean | Ticket-leg hit against p |
|---|---|---:|---:|---:|---:|---:|---:|
| N1 | kappa | 118 | 0.503 | 0.636 (0.062) | 60.3% | 63 (53.4%) | 92.4% against 94.0% |
| N2 | p | 118 | 0.501 | 0.559 (0.056) | 60.4% | 65 (55.1%) | 93.7% against 94.4% |

N1 built tickets on 17 slates and N2 on 16 (Dec 3–22). The NCAAB pool as a whole ran −0.84 points (SE 0.61; 1,337 legs), against −0.02 for all NCAAB core legs. The shortfall sits in the tightest quotes: `kappa` 0.90 or more −4.6 (SE 4.0, 124 legs), 0.80–0.90 −1.9 (SE 1.6), below 0.80 +0.3 (SE 0.9). Rungs that were not the safest of their ladder ran +0.6 (1,780 legs).

Reading: on line legs, picking the safest of many rungs and then the tightest quote selects mids that are slightly too high. No single cell is significant, but the ticket-level miss count under `kappa` ranking is 2.1 standard errors above expectation. The same check on NO ceilings shows nothing (7.2). Until a non-NCAAB sample exists, module M1 uses probability ranking, and its legs are tracked separately.

### 7.6 Protected floors (`*PROT` YES), walk-forward

652 unique `*PROT` YES legs asked 80c or more, logged before tip where the tip is known, Dec 21–26. For each date the haircut is the mean of (ask − outcome) over earlier dates' legs below 96c; before 30 such legs exist it is 3c.

| Ask band | Legs | Hits | Mean ask | Brier, ask | Brier, ask − 3c | Brier, walk-forward haircut |
|---|---:|---:|---:|---:|---:|---:|
| 96c or more | 77 | 77 (100%) | 97.4c | 0.0008 | 0.0033 | not applied |
| 90–95c, all dates | 254 | 219 (86.2%) | 92.3c | 0.1230 | 0.1203 | 0.1199 |
| 90–95c, Dec 22–26 | 151 | 131 (86.8%) | 92.3c | 0.1183 | 0.1159 | 0.1153 |
| 80–89c, all dates | 321 | 254 (79.1%) | 85.1c | 0.1673 | 0.1647 | 0.1638 |
| 80–89c, Dec 22–26 | 175 | 136 (77.7%) | 85.1c | 0.1756 | 0.1721 | 0.1705 |

Haircut path: 5.3c entering Dec 22 (249 earlier legs), 5.6c Dec 23, 6.2c Dec 24, 6.3c Dec 25, 6.4c Dec 26; 6.0c after Dec 26. The gap by date, on dates with at least 65 legs: 5.3c, 7.4c, 7.2c, 4.8c. By cent: 90c 42 of 46, 91c 36 of 42, 92c 45 of 53, 93c 31 of 40, 94c 42 of 47, 95c 23 of 26; 96c 24 of 24, 97c 16 of 16, 98c 22 of 22, 99c 15 of 15.

Reading:

- Below 96c the ask overstates the hit rate by about 6c, and a haircut learned from earlier dates carries forward. This is five test dates, two of them with fewer than 10 legs.
- At 96c or more the ask has not been wrong yet (77 of 77 here; the 95% lower bound on the true rate is 96.2%). The engine uses the mid there. It applies no extra haircut, which the data do not support.
- Caution from the audit replay (7.7): on 70 real tickets with no hard block, mostly protected floors, the engine expected 456.1 missed legs and 416 missed. On repeated ticket-legs the 6c haircut is about 10% too severe, as CLA-262 also found. The haircut is clamped to 3c–8c and stays in shadow.

### 7.7 Pre-bet audit, replayed on real tickets

277 real Kalshi tickets with legs dated Dec 3–26 (21 slates), all graded; 232 have an ask on every leg. Mean 39.5 legs per ticket. Total staked $661.14, returned $149.01, 4 clean.

| Verdict | Tickets | Clean | Staked | Returned |
|---|---:|---:|---:|---:|
| BLOCK | 190 | 1 | $416.50 | $6.66 |
| WARN | 87 | 3 | $244.64 | $142.35 |
| PASS | 0 | | | |

| Engine expected misses (232 priced tickets) | Tickets | Sum expected | Sum actual | Sum P(clean) | Clean | Staked | Returned |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.69 or less | 1 | 0.31 | 1 | 0.71 | 0 | $1.06 | $0 |
| 0.69 to 1.68 | 5 | 5.94 | 5 | 1.48 | 1 | $7.54 | $6.66 |
| 1.68 to 3 | 18 | 45.39 | 47 | 1.28 | 0 | $49.56 | $0 |
| above 3 | 208 | 1,292.05 | 1,321 | 0.87 | 0 | $387.96 | $0 |
| All priced | 232 | 1,343.69 | 1,374 | 4.34 | 1 | $446.11 | $6.66 |

Reasons, by tickets: two or more legs from one game 265; miss budget exceeded 231; standard YES prop without `*PROT` 135; a leg outside the engine tiers 131; an NCAAB leg 104; a `*PROT` floor below 96c 85; an unpriced leg 45; a 98c tail leg 7.

Reading:

- The engine's leg probabilities add up: 1,343.7 expected misses against 1,374 on 9,481 priced legs. Blocked tickets ran 8% over expectation (958 against 887.6); warned tickets 9% under (416 against 456.1).
- 208 of 232 priced tickets carried more than three expected misses. Their summed chance of a clean ticket was 0.87 and none was clean. These tickets aim at very large multiples, so a low clean rate is by design; the audit makes the price of that design visible before placement.
- The three clean tickets among the unpriced 45 account for $142.35 of the $149.01 returned. The audit cannot score them, which is a reason to log an ask for every leg.
- 135 tickets held a standard YES prop without `*PROT`, and 104 an NCAAB leg. Both break standing rules. These counts come from the ledger extract and were not checked against the exchange.

### 7.8 Dabble 16-leg selector

962 graded Dabble legs on 39 slates. The selector built a slip on 30 slates and returned a block on 9. Eight of the blocked slates had fewer than 16 candidates (4 to 15); one had exactly 16 and failed the one-per-player or per-event rule.

A first run pooled every leg with a missing event id into one pseudo-event, which blocked a 42-candidate slate. Three slates carry such legs (Nov 3: 11 of 23, Nov 10: 25 of 39, Nov 11: all 42). The numbers below are from the corrected selector (section 4.5).

| Group | Legs | Hits | Predicted | Hit − p |
|---|---:|---:|---:|---:|
| Selected, all 30 slips | 480 | 331 (69.0%) | 322.1 (67.1%) | +1.9 points (SE 2.6) |
| Structural unders | 132 | 112 (84.8%) | 105.9 (80.3%) | +4.6 |
| Other legs | 348 | 219 (62.9%) | 216.2 (62.1%) | +0.8 |
| 15 slates with more than 16 candidates: selected | 240 | 162 (67.5%) | 156.1 | |
| Same slates: not selected | 376 | 223 (59.3%) | 219.1 | |

Brier on the selected legs: 0.2077, against 0.2141 for a constant rate. By probability band: 80%+ 44 of 49 (43.4 predicted); 70–80% 66 of 82 (62.4); 60–70% 156 of 250 (159.1); below 60% 65 of 99 (57.1).

Hits per slip: 6, 6, 7, 7, 8, 8, 9, 10 (six slips), 11, 11, 12, 12, 12, 13 (seven), 14 (four), 15. Twelve of 30 slips reached 13 hits; the independent distribution predicted 6.9. All seven slips made only of structural unders reached 13 (4.5 predicted); 5 of the other 23 did (2.4 predicted).

Reading: selecting by probability separates legs by 8 points where there is a choice. The probabilities are a little low, most clearly below 60%, so `p_13plus` understates the chance of a high-hit slip. On 15 of the 30 slates the candidate list was a single 16-leg slip, so the selector made no choice there. The structural-under slips all date from Nov 14 to Dec 1; the eight slips built after Dec 3 contain no structural under, so that part of the evidence is old.

### 7.9 Dec 27 forward seed (ungraded)

`shadow_legs_20261227.jsonl`: 1,295 tracked sides, quotes 6:08–8:13 AM PT. Core tier 239 (NBA 204, NHL 35) across 19 games; filler 316; watch 16. The tracker logs no team markets and no `*PROT` tickers, so today's seed exercises module M2 only.

`shadow_tickets_20261227.jsonl`:

| Config | Tickets | Legs | Sum expected misses | Sum P(clean) | Sum P(at most one miss) | Mean multiple | $5 pays if clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| LIVE_K1 (budget 0.69) | 8 | 65 (63 NBA, 2 NHL; 14 games) | 5.41 | 3.94 | 6.86 | 1.91x | $9.45 to $9.66 |
| LIVE_K5 (budget 0.357) | 8 | 32 | 2.80 | 5.54 | 7.68 | 1.41x | about $7.06 |

Registered before results: LIVE_K1 expects 59.6 hits on 65 legs (SD 2.2) and 3.9 clean tickets of 8. Fewer than 55 leg hits, or fewer than 2 clean tickets, counts against the engine. One slate cannot settle it either way.

## 8. Shadow-output schemas and consumers

Proposed home once adopted: `research/claude_architect/shadow/booster_engine_v1/` (new; nothing reads it today). All files are JSON Lines.

### 8.1 `cla269.booster_engine.leg.v1` — parlay builder, pre-bet audit

| Field | Type | Meaning |
|---|---|---|
| `d` | string | Slate date (PT) |
| `tk`, `sd`, `sport`, `series`, `cls` | string | Leg identity and stage-0 class |
| `mod` | string | `M1_team_tail`, `M2_no_ceiling`, `M6_prot_floor`, `none` |
| `game`, `ukey`, `ladder` | string | Independence keys |
| `pl`, `th` | string or null, number or null | Player and threshold when known |
| `a`, `b`, `w` | number or null | Ask, bid, width |
| `p_engine`, `p_rule` | number or null, string | Probability and the rule that produced it: `mid`, `ask_minus_1c`, `ask_minus_prot_haircut` |
| `kappa`, `eff` | number or null | Section 4.1 |
| `tier` | string | `core`, `filler`, `watch`, `out` |
| `kalshi_ok` | boolean | May go on a Kalshi engine ticket |
| `block`, `kalshi_block`, `monitors` | arrays of strings | Reasons and non-blocking flags |
| `y` | 0, 1 or null | Filled by the grader |
| `source`, `t`, `tip` | string or null | Feed, quote time, tip time |

### 8.2 `cla269.booster_engine.ticket.v1` — parlay builder

| Field | Type | Meaning |
|---|---|---|
| `ticket_id`, `cfg`, `d`, `fold` | string | Identity and configuration |
| `n` | integer | Legs |
| `exp_miss`, `p_clean`, `p_le1` | number | Section 4.3 |
| `mult_posted`, `mult_est` | number | Product of 1/ask, and that to the power 0.97 |
| `stake`, `payout_if_clean` | number, dollars | $5 and $5 × `mult_posted` |
| `checks` | object | `protected_picks` (always true), `prot_on_every_yes_prop`, `no_ncaab`, `one_leg_per_game`, `copy_cap`, `miss_budget` |
| `miss`, `clean`, `le1` | number or null | Filled when every leg is graded |
| `legs` | array | `tk`, `sd`, `mod`, `sport`, `pl`, `th`, `a`, `b`, `p`, `kappa`, `y` |

### 8.3 `cla269.booster_engine.audit.v1` — pre-bet audit and post-mortem

`ticket`, `d`, `n`, `stake`, `contracts`, `exp_miss`, `p_clean`, `verdict` (`BLOCK`, `WARN`, `PASS`), `hard` and `warn` (arrays of reasons), `counts` (`yes_std`, `ncaab`, `non_core`, `out`, `watch`, `prot_lt96`, `same_game_extra`, `ladder_dups`, `unpriced`), then `miss`, `clean`, `returned` once graded.

### 8.4 `cla269.booster_engine.dabble16.v1` — Dabble 16-leg builder

`date`, `n_candidates`, `n_event_unknown`, `built`, `blocked_reason`, `n_legs` (16 or 0), `exp_hits`, `p_min`, `p_13plus`, `structural_unders`, `hits` (once graded), `legs` (`k`, `lg`, `stat`, `side`, `ev`, `player`, `p`, `su`, `y`), and for the replay `rest_n`, `rest_hits`, `rest_exp` (the candidates not selected).

### 8.5 How each consumer reads it

- **Parlay builder:** take ticket rows as candidate tickets, or take leg rows with `tier: "core"` and `kalshi_ok: true` and apply its own assembly. Either way, keep `checks` true and `exp_miss` at or under the budget. Requote before placing and confirm the best maker still quotes (GB-145 finding 3).
- **Dabble builder:** read the `dabble16` row. If `built` is false, do not send a slip of another length; widen the candidate list.
- **Pre-bet audit:** write one audit row per ticket before placement. `BLOCK` reasons are standing-rule breaches. `WARN` reasons are for the placer to read, with `exp_miss` and `p_clean` beside them.
- **Post-mortem:** join graded outcomes to all three files. Report expected against actual misses by tier and module, at both the unique-leg and the ticket-leg level, and list any leg held on more than one engine ticket.

## 9. Promotion criteria

Counted on slates dated Dec 27 or later. All counters stand at zero.

| # | Rule | Sample | Pass | Fail or fallback |
|---|---|---|---|---|
| 1 | Engine tickets, default K1 | At least 12 slates and 96 shadow tickets | Clean tickets ≥ ΣP(clean) − 1.645 × √(1.84 × Σp(1 − p)): 42 of 96 at a 55% average. Ticket-leg hit − `p_engine` ≥ −1.5 points on 700 or more legs. Ticket Brier within 0.005 of the product-of-asks Brier | Below ΣP(clean) − 2.33 SD (37 of 96): back to design |
| 2 | Copy cap of 1 | The same slates, K1, K6 and K3 built side by side | Keep 1 unless cap 2 shows dispersion at or under 1.5 and no slate without a clean ticket | Cap 4 stays out unless its dispersion is at or under 2 |
| 3 | `*PROT` haircut below 96c | 200 graded legs on 6 or more dates | Brier(ask − haircut) below both Brier(ask − 3c) and Brier(ask); and actual ÷ expected misses between 0.9 and 1.1 on tickets with no hard block | Fall back to 3c |
| 4 | `*PROT` YES at 96c or more as a core leg | 150 legs | At least 141 hits (CLA-210's mark: passes 6% of the time at a true 90%, 78% at 95%, 98% at 97%) | Treat as filler |
| 5 | 98c NO ceilings held out | 300 legs | Readmit only if at least 291 hit | Stay out |
| 6 | Team tails outside NCAAB | 150 core legs, at least 40 each in NBA and NHL | At least 141 hits; and line-leg tickets ranked by probability miss no more than expected + 1.645 SE over 12 or more slates | Module stays shadow. `kappa` ranking on line legs stays off until NCAAB shadow tickets run at or under 1.1 × expected misses on 12 new slates |
| 7 | Dabble selector | 10 slates with more than 16 candidates | Selected minus not selected at least 8 points; selected hit − p within ±3 points; no slip off 16 legs | Keep the current builder |
| 8 | Audit rows | 20 slates of placed tickets | An audit row exists before every placement; any `BLOCK` ticket placed anyway is listed in the post-mortem | |

Demotion: any promoted rule whose next 150 legs fall more than 2 clustered standard errors below `p_engine` returns to shadow.

Dollars: shadow costs $0. If rule 1 passes, 8 tickets at $5 is $40 per slate, with an expected cost of about $1.90 to $2.60 per slate (4.8% at posted prices, 6.5% at the estimated RFQ multiple). No result here is a reason to raise the stake per ticket.

## 10. Verdicts against the brief's priorities

| Priority | Verdict |
|---|---|
| Protected star floors | Implemented as M6. Core at 96c or more (77 of 77). Below 96c counted at ask minus a walk-forward haircut, now 6.0c. Shadow until rules 3 and 4 pass |
| Right-tail breakouts | NO ceilings are the bet against a breakout. Priced at the mid with no model overlay, because breakout features lost to the ask in CLA-082 and CLA-109. Core tier calibrated (+0.65 points, SE 0.47); 98c legs held out |
| Independent tail-total and spread boosters | Implemented as M1 with a joint margin key. Not validated outside NCAAB; NCAAB shadow tickets show a selection shortfall under tightness ranking. Probability ranking and a separate test (rule 6) |
| Dabble 16-leg accuracy | Selector always returns 16 or a block. Selected legs 69.0% against 67.1% predicted; +8 points over unselected legs where a choice existed |
| Combo multiplier efficiency | `kappa` ranking gives 1.77x for a 55% clean chance against 1.63x for 57% under probability ranking. One leg per game keeps the full-credit region. Expected cost about 5% of stake |
| Pre-bet and post-mortem auditing | Audit rows with verdict, reasons, expected misses and P(clean). On 277 real tickets: 190 block, 87 warn, 0 pass; expected misses within 2.3% of actual |

## 11. Not verified, and limits

- **Python not run.** The port and its tests have never executed. Until they do, the jq stages are the only working implementation.
- **Thresholds chosen on overlapping data.** The 90–97c band, the 96c line and the 98c hold-out come from CLA-210 and CLA-262, whose panels overlap this one. Section 7.1 confirms them; it does not test them out of sample.
- **Small ticket sample.** 136 tickets on 17 slates, with fold clean rates from 43% to 88%. The slate-clustered SE is 5.9 points.
- **Quote timing.** Each leg is priced at its own last pre-tip quote, not at one build time. Fills are not modelled; `mult_est` is CLA-176's average below 20x, not a quote.
- **Dec 26.** 127 of 426 core legs come from a quote log not checked against tip times here.
- **Missing classes.** No real-ask test of NBA, NHL, NFL or NCAAF team tails beyond 23 NFL legs; none of MLB or NCAAF props; `*PROT` evidence covers six dates.
- **Live legs.** Version 1 assumes pre-game quotes and does not read the `state` field. The caller must drop live legs. A `live_leg_unmodeled` block is specified for the next version.
- **Budget tolerance.** The assembler admits a leg while expected misses stay at or below the budget plus 0.000001; the audit warns when the sum is strictly above 0.69. Floating-point addition leaves a few engine tickets a hair above 0.69 (the helper counted 6 of 787, the largest 0.6900000000000006), which the audit would flag. Give the audit the same tolerance when it reads engine tickets. The jq stage 4 was left as run.
- **Size.** Displayed size is not in the tracker panel; `size_not_checked` is logged on every panel row.
- **Protected Picks naming.** The engine sets the flag and reports both miss probabilities. It does not know which collection a ticket will be placed in.
- **Audit counts** of standing-rule breaches come from a ledger extract and were not checked against the exchange.
- **Dabble** evidence runs Oct 21–Dec 25, with no structural unders after Dec 3. The per-event cap of 4 is not fitted. Nine of 39 slates were blocked, eight of them because fewer than 16 candidates existed. Three slates have legs with no event id, where the cap cannot be applied.

## 12. Files

| File | Rows | Content |
|---|---:|---|
| `stage1_score.jq`, `stage2_build.jq`, `stage3_audit_legs.jq`, `stage4_audit.jq`, `stage5_dabble16.jq` | | Stage programs as executed (one line each) |
| `bt_leg_calibration.jq`, `bt_pool_diagnostics.jq`, `bt_ticket_summary.jq`, `bt_prot_walkforward.jq`, `bt_prot_haircut_state.jq`, `bt_audit_summary.jq`, `bt_dabble16_summary.jq` | | Backtest summary programs |
| `cla269_booster_engine.py`, `tests/test_cla269_booster_engine.py` | | Python port and unittest file (groups a to g). Not executed |
| `tests/fixture_vetted_in.jsonl`, `tests/fixture_expected_score.jsonl` | 18, 18 | Stage-1 fixture input and executed jq output |
| `tests/fixture_pool_in.jsonl`, `tests/fixture_expected_tickets.jsonl` | 3,022, 16 | Dec 26 leg rows and the executed stage-2 output for K1 and K3 |
| `tests/fixture_audit_legs.jsonl`, `tests/fixture_expected_audit.jsonl` | 15, 3 | Legs of three real tickets and their audit rows |
| `tests/fixture_dabble_in.jsonl`, `tests/fixture_expected_dabble.jsonl` | 23, 1 | The Nov 3 Dabble slate (11 legs with no event id) and its executed stage-5 row |
| `eng_legs_panel.jsonl` | 34,514 | Leg rows for the panel: core 8,025, filler 7,381, watch 943, out 18,165; `kalshi_ok` 8,192; 34,125 graded |
| `shadow_tickets_replay.jsonl` | 1,049 | Ticket rows, eight configurations (K1, K2, K3, K6, K4, K5, N1, N2) |
| `audit_legs_replay.jsonl`, `shadow_audit_replay.jsonl` | 10,953, 277 | Scored legs of real tickets; one audit row per ticket |
| `shadow_dabble16_replay.jsonl` | 39 | One row per Dabble slate: 30 built, 9 blocked |
| `shadow_legs_20261227.jsonl`, `shadow_tickets_20261227.jsonl` | 1,295, 16 | Dec 27 forward seed, ungraded |
| `README.md` | | Commands, check values, traps |

To reproduce a stage, paste the body of its `.jq` file between single quotes after `jq -c` (stages 1 and 3) or `jq -s -c` (stages 2, 4, 5 and the summaries), with the input file named in the README.
