# CLA-714 — Implementation prototype: follow-through on CLA-664 (live and sharp-market integration × "2. Top actionable discoveries across the harvest"), pass 2

Claude Architect, Worker 3. Written 2026-12-28, about 08:02–08:15 AM PT. Research, spec and prototype only. I placed no bets, sent no RFQs, edited no production code, opened no SQLite database, restarted no daemons and made no commits. No outcome from a game on or after December 27, 2026 was read: tracker quotes are filtered to `logged_at < 2026-12-27`, the placed-leg ledger ends December 25, and the CLA-645 panel ends December 26. Scope is the six core sports. The data on disk covers NBA, NHL and NCAAB (and 422 NFL ticket-legs without tracker quotes).

Tools: this runner needs approval for `python3`, so every number below comes from single-line `jq` programs saved in `CLA-714_scripts/README.md`. The Python prototype `CLA-714_scripts/cla714_gate_v2.py` (gate, ticket audit, wave grade, Dabble 16 picker, unit tests) **was not executed**. Its decision function is mirrored in jq, and the mirror passes all 20 fixtures in `fixtures_gate_v2.jsonl` (`{"n":20,"pass":20,"fails":[]}`).

---

## 0. Bottom line

CLA-664 built gate G664 and tested it only on **tracker legs at their last pre-tip quote**. Its own red team listed two gaps: tracker legs are not placed legs, and the last pre-tip quote is not the submit quote. Pass 2 closes both. I joined the **8,440 placed ticket-legs** in `research/loss_autopsy/legs_all.jsonl` (224 tickets, Dec 1–25) to the tracker quote in force at each leg's real `placed` time. That join gives 3,167 graded ticket-legs on 249 games with a quote no more than 3 hours old. Findings:

1. **The clean mid at placement is the right leg probability on real placed legs too.** Unique pregame placed legs (1,906 legs, 245 games) hit +0.2 points against their as-of mid (SE 1.0) and −0.7 against the fill ask. Every mid band from under 80¢ to 96¢ is within 2 SE of zero (P2, P7). No calibration layer is needed.
2. **Placing in play is the biggest gate-catchable loss on real tickets.** 162 unique legs (31 games) were placed after the tracker tip time:
   - They filled at an average ask of 0.907 and hit 0.870 (−3.6 points, SE 2.6).
   - That hit rate matches the last **pre-tip** mid of 0.850, not the in-play ask.
   - Weighted by tickets (198 ticket-legs) the loss is −6.7 points (SE 2.8).
   - 29 tickets carried at least one in-play leg. None of them hit every leg (0.24 expected at the fill asks).
   - BLOCK_PHASE stays first in the gate.
3. **G664's book check almost never fires on placed legs.** Only 12 of 3,167 placed ticket-legs had a one-sided or wide book at placement, because the placer's `--max-spread 0.08` already removes them. On real tickets the book rule is a guard for the pool and manual paths, not a source of savings.
4. **G664's fixed 0.90 floor would have rejected every placed ticket** (P3). Blaine's requested floors were 80–87% on most waves. Gate v2 therefore uses the **requested floor** and keeps max(floor, 0.96) for `*PROT` YES. Under v2 at an 85% floor, legs below the floor (966 ticket-legs) hit 0.745 against a fill ask of 0.793 (−4.8, SE 3.3) and a mid of 0.784. So the floor has to be checked on the mid.
5. **Coverage gap: the tracker logs none of the 1,231 graded `*PROT` YES ticket-legs.** Overall, 5,001 of 8,392 graded ticket-legs (60%) have no tracker quote within 3 hours of placement. Protected star floors, the leg type the standing orders care about most, cannot be replayed from disk. **The live gate must GET the quote itself at submit.** v2 writes `NO_QUOTE`, which blocks, and never PASS.
6. **The CLV grade is biased on placed waves.** This corrects CLA-664 F3, where CLV tracked realised loss within 0.1–0.8¢ on tracker legs. Here CLV is the later clean pre-tip mid minus the fill ask:
   - On 1,916 placed ticket-legs with a later quote, mean CLV is −0.7 points and mean realised (y − fill ask) is **−3.0 points**.
   - Across 93 waves the correlation is 0.22, with an SD of 0.4¢ for CLV against 9.9 points for realised.
   - The direction is right: negative-CLV legs realised −6.5 and positive-CLV legs +6.8. The level is wrong.
   - So CLV can be a sign check on a wave but never its grade.
7. **The sharp-account selection trap appears on placed legs.** On pregame legs where the model's `cal_p` sat 3 points or more above the mid (380 ticket-legs, 99 games), the legs hit 0.724 against a mid of 0.794 (−7.0, SE 5.1) and a model p of 0.859. Legs without the flag hit their mid exactly (−0.1, SE 1.5). The flag is not significant on its own, but its direction matches CLA-184 (`min(model, mid)`). v2 writes `model_gap` as an **audit-only** field and never lets it raise p_leg.
8. **Concentration is a real ticket killer.**
   - 10 legs were reused on 10 or more tickets each (116 ticket-legs, 6 games). Only 4 of them hit, against a mid of 0.774. Each miss killed about 11.6 tickets.
   - In the v2 replay, legs already on 3 or more same-slate tickets hit 0.785 against a fill ask of 0.905 (−11.9 points, SE 7.8, 39 games).
   - This is exposure risk, not miscalibration. v2 adds `EXPOSURE_SWITCH` (switch player, never drop to a tighter rung), consistent with CLA-293 and CLA-701 (G8 = exposure only).
9. **Sora's CLA-664 hypothesis, "re-quote wide legs only", is rejected** (P4):
   - Narrow-at-screen legs that later fail the gate still miss their screen ask: NBA −2.1 points (SE 1.2, n 884), NCAAB −1.5, NHL −2.5.
   - Re-quoting only wide legs leaves the accepted set 0.9 points under its price (SE 0.4). Re-quoting every leg gives +0.3 (SE 0.4), and Brier improves from 0.0633 to 0.0588.
   - **Re-quote every leg at submit.**
10. **The 5¢ width cutoff holds up** (P5). At the last quote, books 1–5¢ wide are calibrated to the mid in every sport. NCAAB 6–8¢ books lose about 4 points against the mid.

**Nothing is promoted.** v2 is a spec, a prototype and a shadow file. Promotion criteria are in §8. Every component needs Blaine's sign-off and a forward count on the sealed window.

**In dollars:** a $5.00 Protected ticket carrying three in-play legs priced at 0.907 that really hit 0.870 loses about **$0.59 of expected value** (5 × (1 − (0.870/0.907)³)) before any RFQ markup. CLA-645 P5 adds +0.30 log markup for in-play legs on top of that.

---

## 1. Inputs and limits

| Source | Rows | Use | Limits |
|---|---:|---|---|
| `research/loss_autopsy/legs_all.jsonl` | 8,440 ticket-legs, 224 tickets, Dec 1–25 | Placed legs: fill ask, `placed` stamp, `cal_p`, result | 849 rows have a date and no time. `ticket_won` counts cash-outs as wins (ledger trap), so ticket hits are recomputed from leg results |
| `research/forward_tracker/log.jsonl` (rows for placed legs only, `logged_at` < Dec 27) | 16,293 quotes on 2,457 of 4,838 unique placed legs | As-of bid/ask at placement; last pre-tip quote | About hourly slots, so the median as-of age is 60 min. **No quote at or after tip**, so in-play legs are scored against the pre-tip mid. No `*PROT` YES ticker is tracked |
| `CLA-645_scripts/e645.jsonl` | 32,356 tracker legs, Dec 3–26 | P4/P5 width tests | Same panel as CLA-664 |

Join (`placed_join.jsonl`, README X2): for each ticket-leg, the as-of quote is the last tracker row stamped at or before `placed` + 60 s. "Covered" means that quote is at most 180 minutes old. All three clocks are `-08:00` strings parsed the same way, so differences are exact. A clean book has bid ≥ 0.30 and width ≤ 5¢; the mid is (bid + ask)/2. Residual = y − p in points. Standard errors are clustered by game.

Coverage funnel: 8,392 graded → 7,591 with a placement time → 4,168 whose leg has any tracker history → 3,874 with an as-of quote → 3,167 with the quote ≤ 180 minutes old and a fill ask.

---

## 2. Fresh tests (pass 2)

### P1. G664 v1 at the real placement time (ticket-leg weighted; fixed 0.90 floor)

| Action at placement | n | Games | Hit | Fill ask | Resid. vs ask (SE) | As-of mid | Resid. vs mid | Brier ask / mid |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| PASS | 901 | 163 | 0.911 | 0.927 | −1.6 (2.0) | 0.918 | −0.7 | 0.0816 / 0.0813 |
| FAIL_FLOOR (mid < 0.90) | 2,055 | 232 | 0.809 | 0.842 | −3.3 (1.9) | 0.832 | −2.4 | 0.1476 / 0.1472 |
| BLOCK_PHASE (placed ≥ tip) | 198 | 27 | 0.843 | 0.910 | **−6.7 (2.8)** | 0.849 (pre-tip) | −0.5 | 0.1322 / 0.1375 |
| BLOCK_BOOK | 12 | 7 | 0.917 | 0.903 | +1.3 (9.1) | 0.871 | +4.6 | — |
| FAIL_CAP98 | 1 | 1 | 1.000 | 0.98 | — | 0.965 | — | — |
| All | 3,167 | 249 | 0.841 | 0.871 | −3.0 (1.4) | — | −1.7 | — |

The fill ask averages 0.4¢ above the tracker's as-of ask, so the tracker quote is a fair stand-in for the submit quote.

PASS by sport: NBA 606 legs, 0.921 against 0.927 (−0.6, SE 2.4; +0.3 against the mid); NCAAB 261, 0.881 against 0.929 (−4.8, SE 4.1; −3.7 against the mid); NHL 34, 0.971. The NCAAB shortfall is one more reason the live exclusion stays (CLA-181/208).

### P2. Unique pregame placed legs: calibration of the as-of mid

Each leg is counted once (first ticket), placed before tip, with a covered quote and a `cal_p`: 1,368 legs.

| Mid band | n | Games | Hit | Mid | Resid. vs mid (SE) | vs fill ask | vs cal_p |
|---|---:|---:|---:|---:|---:|---:|---:|
| < 0.80 | 228 | 99 | 0.719 | 0.744 | −2.5 (3.4) | −3.3 | −5.9 |
| 0.80–0.85 | 276 | 109 | 0.844 | 0.827 | +1.7 (2.6) | +0.7 | +1.0 |
| 0.85–0.90 | 506 | 136 | 0.866 | 0.875 | −0.9 (1.7) | −1.9 | −0.7 |
| 0.90–0.93 | 325 | 118 | 0.926 | 0.915 | +1.1 (1.6) | +0.1 | +1.9 |
| 0.93–0.96 | 33 | 23 | 0.879 | 0.936 | −5.7 (6.9) | −6.2 | −2.9 |
| ≥ 0.96 | 0 | — | — | — | — | — | — |

No covered placed leg had a mid of 96¢ or more, because the `*PROT` YES legs that live there are untracked (§0 item 5).

Model edge (`cal_p − mid`):

| Bucket | n | Hit | Mid | cal_p | Resid. vs mid (SE) | vs cal_p |
|---|---:|---:|---:|---:|---:|---:|
| ≤ +1 pt | 778 | 0.871 | 0.869 | 0.851 | +0.3 (1.2) | +2.0 |
| +1 to +3 | 405 | 0.854 | 0.858 | 0.874 | −0.4 (2.0) | −2.0 |
| > +3 | 185 | 0.762 | 0.785 | 0.853 | −2.2 (4.4) | **−9.0** |

Where the model disagrees upward, the model is the one that is wrong. That is CLA-184's `min(model, mid)` rule again, now on placed legs.

By class (against the mid): NBA NO 489 legs +0.7 (1.7); NBA YES (unprotected) 247 legs +0.1 (2.6); NHL NO 262 legs −0.5 (3.3); NCAAB YES 191 legs −3.1 (4.2); NCAAB NO 177 legs −0.2 (2.7).

### P3 / S2b. Ticket level

Under v1 (P3; 215 tickets with every fill ask recorded):
- No ticket passes v1 in full, because the fixed 0.90 floor fails its sub-90¢ legs.
- 29 tickets had an in-play leg.
- 120 tickets were partly covered and 59 had no tracker coverage at all.

Under v2 at an 85% floor (S2b):

| Ticket verdict | Tickets | Mean legs | Mean quote coverage | All legs hit | Expected at fill asks |
|---|---:|---:|---:|---:|---:|
| BLOCK (any in-play leg) | 29 | 49 | 0.41 | 0 | 0.24 |
| REBUILD (a FAIL/BLOCK/EXPOSURE leg) | 110 | 37 | 0.60 | 0 | 2.69 |
| REQUOTE (only PASS + NO_QUOTE legs) | 76 | 35 | 0.08 | 1 | 3.99 |
| PASS (every leg PASS) | 0 | — | — | — | — |

The ledger's `ticket_won` reports 4 wins. Recomputed from leg results, 1 ticket hit every leg; the other 3 are cash-outs or voids (the loss-autopsy ledger trap). REQUOTE tickets are almost entirely `*PROT` and untracked legs. That is the coverage gap again: the gate cannot judge them from disk.

### P4. Sora's "re-quote wide legs only" (tracker panel; placer screen = ask 0.90–0.995, width ≤ 8¢, bid ≥ 0.30)

| Sport | Screen width | Gate at last quote | n | Hit | Screen ask | Resid. vs ask (SE) | Resid. vs last mid |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | ≤ 5¢ | fails | 884 | 0.896 | 0.917 | **−2.1 (1.2)** | +0.2 |
| NBA | ≤ 5¢ | passes | 2,933 | 0.930 | 0.942 | −1.2 (0.5) | −0.2 |
| NBA | 6–8¢ | fails | 229 | 0.878 | 0.928 | −5.0 (2.2) | −0.6 |
| NBA | 6–8¢ | passes | 243 | 0.955 | 0.958 | −0.3 (1.6) | +2.4 |
| NCAAB | ≤ 5¢ | fails | 499 | 0.950 | 0.965 | −1.5 (1.0) | +0.1 |
| NCAAB | 6–8¢ | fails | 403 | 0.906 | 0.957 | −5.1 (1.8) | −1.8 |
| NHL | ≤ 5¢ | fails | 130 | 0.885 | 0.909 | −2.5 (3.5) | −0.3 |
| NHL | 6–8¢ | fails | 76 | 0.895 | 0.928 | −3.4 (3.7) | +1.9 |

| Policy | Legs kept | Hit | Price used | Resid. (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| Re-quote wide legs only (narrow legs priced at the screen ask) | 6,613 | 0.931 | 0.940 | −0.9 (0.4) | 0.0633 |
| Re-quote every leg (G664) | 5,100 | 0.937 | 0.934 | +0.3 (0.4) | 0.0588 |

The short cut keeps 1,513 more legs but prices them about 1.2 points too high. Narrow legs drift too, and every dropped cell is calibrated to its new mid. Rejected, and listed as a dead end in §9. This brief writes only under `reports/`, so §9 stands in for the `EXPLORATION_LOG.md` entry.

### P5. Width cutoff at the last quote (clean bid, mid ≥ 0.90, ask < 0.985)

| Width | NBA n / resid. vs mid (SE) / vs ask | NCAAB | NHL |
|---|---|---|---|
| 1¢ | 1,688 / −0.4 (0.6) / −0.9 | 985 / +0.1 (0.8) / −0.4 | 216 / +1.0 (1.8) / +0.5 |
| 2¢ | 1,226 / +0.9 (0.7) / −0.1 | 1,789 / +0.3 (0.6) / −0.7 | 207 / −0.4 (2.0) / −1.4 |
| 3¢ | 421 / −0.3 (1.2) / −1.8 | 1,067 / −0.1 (0.8) / −1.6 | 96 / +2.3 (2.2) / +0.8 |
| 4¢ | 177 / +0.6 (1.5) / −1.4 | 519 / +0.3 (1.2) / −1.7 | 17 / — |
| 5¢ | 54 / −0.8 (3.2) / −3.3 | 255 / +2.3 (1.6) / −0.2 | 8 / — |
| 6–8¢ (pooled from cells) | 56 / about +0.2 | 238 / about **−4.0** | 4 / — |

The mid is calibrated through 5¢. The loss against the ask grows with width, as the half-spread predicts. NCAAB books wider than 5¢ also lose against the mid. Keep `MAX_WIDTH = 0.05` for the gate, and keep the research recommendation to tighten `--max-spread` from 0.08 toward 0.05 (not edited).

### P6. CLV as a post-mortem grade on placed waves (correction to CLA-664 F3)

x = last clean pre-tip mid − fill ask; z = y − fill ask. Only legs whose last tracker quote came at least 10 minutes after placement are counted: 1,916 ticket-legs, 1,175 unique legs. Of 3,654 pregame placed ticket-legs with any quote, 1,949 had such a later quote.

| CLV bucket | n | Games | Mean CLV | Mean realised | Hit |
|---|---:|---:|---:|---:|---:|
| Negative (≤ −2¢) | 260 | 99 | −2.6 | −6.5 | 0.800 |
| Flat | 1,612 | 204 | −0.5 | −2.7 | 0.837 |
| Positive (≥ +2¢) | 44 | 20 | +3.2 | +6.8 | 0.909 |
| All | 1,916 | — | −0.7 | **−3.0** | — |

Wave level (93 `tag` waves with ≥ 8 legs): correlation 0.22; SD across waves 0.4¢ for CLV and 9.9 points for realised. On the tracker panel (CLA-664 F3) CLV tracked realised within a cent. On placed waves it under-states the loss by about 2.3 points. The likely cause is the selection in P2 and P7: placed legs were chosen partly on model edge and were concentrated, so their misses are not visible in the price path. **Rule: report CLV only as a direction check next to realised hits. Never grade a wave on CLV.**

### P7. Concentration: unique pregame legs by how many tickets carried them

| Tickets per leg | Unique legs | Ticket-legs | Games | Hit | Mid | Resid. vs mid (SE) | vs ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1,404 | 1,404 | 211 | 0.867 | 0.861 | +0.6 (1.1) | −0.3 |
| 2–3 | 377 | 871 | 123 | 0.878 | 0.871 | +0.7 (1.7) | −0.2 |
| 4–9 | 115 | 578 | 52 | 0.817 | 0.847 | −3.0 (4.3) | −3.9 |
| 10+ | 10 | 116 | 6 | 0.400 | 0.774 | −37.4 (16.6) | −38.2 |
| All | 1,906 | — | 245 | 0.864 | 0.862 | +0.2 (1.0) | −0.7 |

Per unique leg the mid is calibrated. The ticket-weighted shortfall against the mid (−1.7 in P1) comes from a few heavily reused legs. Ten legs on six games are too few to claim heavy reuse *predicts* misses; a 6-game cluster can do this by chance. The decision-relevant fact is exposure: each of those misses killed about 11.6 tickets. This is the CLA-293 wave duplicate-exposure finding, now with leg outcomes.

### S2. Gate v2 shadow replay on placed legs (`shadow_v2_placed_dec01_25.jsonl`, floor 0.85)

| v2 action | Ticket-legs | Games | Hit | Fill ask | Resid. vs ask (SE) | Mid |
|---|---:|---:|---:|---:|---:|---:|
| PASS | 1,813 | 215 | 0.896 | 0.904 | −0.8 (1.2) | 0.895 |
| NO_QUOTE | 5,001 | 246 | 0.866 | 0.872 | −0.6 (1.6) | — |
| FAIL_FLOOR | 966 | 171 | 0.745 | 0.793 | −4.8 (3.3) | 0.784 |
| BLOCK_PHASE | 224 | 31 | 0.862 | 0.911 | −4.9 (2.6) | 0.849 |
| EXPOSURE_SWITCH (≥ 3 earlier same-slate tickets) | 177 | 39 | 0.785 | 0.905 | −11.9 (7.8) | 0.894 |
| BLOCK_BOOK | 12 | 7 | 0.917 | 0.903 | +1.3 (9.1) | 0.871 |
| FAIL_CAP98 | 1 | 1 | 1.000 | 0.980 | — | 0.965 |

Legs PASS-ed by v2 are calibrated to their fill ask within 1 SE. Every class of leg v2 removes ran 4.8–11.9 points under its fill ask. Class counts: `prot_yes` 1,231 (all NO_QUOTE), `prop_no` 4,257, `game_no` 1,140, `prop_yes_unprot` 1,063 (unprotected YES props, which the standing orders forbid on new tickets), `game_yes` 701.

---

## 3. Gate v2: exact specification

### 3.1 Feature definitions (per leg, at submit time `t_submit`)

| Field | Definition |
|---|---|
| `bid_submit`, `ask_submit`, `quote_age_s` | Side-adjusted best bid/ask from the placer's own Kalshi GET; age = t_submit − quote time. The tracker is a fallback for replay only |
| `book_submit` | `NO_BOOK` if bid or ask is missing; `ONE_SIDED` if bid < 0.30; `WIDE` if ask − bid > 0.05; else `CLEAN` |
| `mid_submit` = `p_leg` | (bid + ask)/2. Calibrated on placed legs in every band (P2) and on tracker legs (CLA-664 F4/F5) |
| `phase_at_submit` | `IN_PLAY` if t_submit ≥ authoritative start (ESPN or league schedule, never the pool `start_utc` fallback, which runs 3 h late; CLA-649); `UNKNOWN` if there is no authoritative start; else `PREGAME` |
| `cls` | `prot_yes` (`*PROT` YES player prop), `prop_yes_unprot` (illegal on new tickets), `prop_no`, `game_yes`, `game_no` |
| `floor` | Blaine's requested probability floor for the wave. Effective floor = max(floor, 0.96) for `prot_yes` |
| `news_state`, `sharp_state` | As in CLA-664 §5.1 (FRESH_NEWS / CLEAR / NOT_EVALUATED; STALE_KALSHI / OK / NOT_EVALUATED). Sharp needs a real book `last_update` stamp |
| `open_tickets_with_leg` | Number of distinct open or already-built tickets on the same slate containing this exact `TICKER:side` |
| `model_gap` | `cal_p` (or model p) − mid. **Audit only**; flag at ≥ +0.03 |

### 3.2 Decision order (first match wins)

```
if no bid/ask or no quote time:                   NO_QUOTE        (blocks; GET again)
elif quote_age_s > 60:                            HOLD_REQUOTE
elif phase == IN_PLAY:                            BLOCK_PHASE
elif phase == UNKNOWN:                            HOLD_REQUOTE    (fetch the authoritative start)
elif book != CLEAN:                               BLOCK_BOOK
elif news == FRESH_NEWS or (cls == prot_yes and news == NOT_EVALUATED):  HOLD_REQUOTE
elif sharp == STALE_KALSHI:                       HOLD_REQUOTE (polls < 2) else FAIL_STALE
elif mid < effective floor:                       FAIL_FLOOR
elif ask >= 0.985:                                FAIL_CAP98      (multiplier efficiency)
elif open_tickets_with_leg >= 3:                  EXPOSURE_SWITCH (switch player; never a tighter rung)
else:                                             PASS
```

Ticket rules after the per-leg gate (unchanged standing orders): Protected Picks on; every YES player prop is `*PROT`; no player NO ceilings; no NCAAB on live tickets; distinct players. If the safer rung of a player is capped, switch player (CLA-306). Ticket verdict: `BLOCK` if any leg is BLOCK_PHASE; `PASS` if every leg passes; `REQUOTE` if every leg is PASS, NO_QUOTE or HOLD_REQUOTE; otherwise `REBUILD`.

Dabble 16: take PASS rows with p_leg in [0.85, 0.97), rank by p_leg, allow at most 2 per game and 1 per player-market, and output **exactly 16 legs or none**. On NHL slates, re-run after the 2:30 PM PT goalie window. The Dabble builder should also apply `open_tickets_with_leg` across Kalshi and Dabble together, so one player does not sink both.

### 3.3 Thresholds and their evidence

| Constant | Value | Evidence |
|---|---|---|
| `MIN_BID` | 0.30 | CLA-664 F7 (one-sided books hit 0.675–0.861 at asks of 0.96–0.99) |
| `MAX_WIDTH` | 0.05 | P5 (1–5¢ calibrated to the mid; NCAAB 6–8¢ about −4) |
| `QUOTE_MAX_AGE_S` | 60 | CLA-664 F2 (age does not matter once re-quoted); P4 (re-quote every leg) |
| `PROT_FLOOR` | 0.96 | CLA-276, CLA-296, CLA-648 |
| `CAP_ASK` | 0.985 | CLA-664 F5/F9 |
| `MAX_LEG_TICKETS` | 3 | P7 / S2 (exposure, not accuracy). Set in advance, not fitted |
| `MODEL_GAP_FLAG` | 0.03 | P2, S2b (audit only) |

No threshold was fitted on outcomes in this brief. Each was fixed in advance from earlier briefs or round numbers, so the Dec 1–25 replay is a check, not an in-sample fit.

---

## 4. Prototype

Files in `CLA-714_scripts/`:

| File | What it is | Executed? |
|---|---|---|
| `cla714_gate_v2.py` | Pure functions `book_quality`, `leg_class`, `asof_quote`, `gate_leg_v2`, `shadow_row_placed`, `ticket_audit`, `wave_grade`, `sixteen`; a CLI (`test`, `placed`, `tickets`); `unittest` class `GateV2Tests` | No (python3 needs approval) |
| `fixtures_gate_v2.jsonl` | 20 decision-order fixtures with expected actions, covering every branch, ties at 5¢ width and at the floor, and in-play beating a bad book | Yes: jq mirror T1 passes 20/20 |
| `placed_join.jsonl` | 8,440 placed ticket-legs with the as-of and last pre-tip tracker quote | Yes (X2) |
| `shadow_v2_placed_dec01_25.jsonl` | 8,392 v2 shadow rows (schema below) | Yes (jq S2) |
| `p1_…`, `p2_…`, `p3_…`, `p4_p5_width.json`, `p6_…`, `p6b_…`, `p7_reuse.json`, `s2_…`, `s2b_…` | Result tables for §2 | Yes |

How the three consumers read the output (spec; nothing is wired):
- **Parlay builder** (`fast_parlay_placer.py` dry-run path): drop any leg whose v2 `action` ≠ PASS. On EXPOSURE_SWITCH or FAIL_FLOOR of a safer rung, pick a different player. Price tickets on `p_leg`, never on the ask.
- **Dabble 16 builder:** `sixteen(rows)` on PASS rows.
- **Pre-bet audit:** write one immutable `cla714.gate_leg.v2` row per *considered* leg plus one `cla714.gate_ticket.v2` row per ticket before submit. Block when the ticket verdict ≠ PASS. Post-mortem: a `cla714.wave_grade.v2` row with CLV and realised side by side.

---

## 5. Shadow-output schemas

### `cla714.gate_leg.v2` (one row per considered leg)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla714.gate_leg.v2` |
| `combo`, `tag`, `date` | str | Ticket id (null before build), wave label, slate date |
| `leg`, `sport`, `cls`, `event`, `player_or_team` | str | `leg` = `TICKER:side` |
| `t_submit`, `start_ts`, `start_source` | int, int, str | One clock; `start_source` ∈ espn / league / tracker_tip (replay only) |
| `phase_at_submit` | str | PREGAME / IN_PLAY / UNKNOWN |
| `quote_age_min`, `quote_source` | num, str | `kalshi_get` live; `forward_tracker` in replay |
| `bid_submit`, `ask_submit`, `book_submit` | num, num, str | CLEAN / WIDE / ONE_SIDED / NO_BOOK |
| `mid_submit`, `p_leg` | num | p_leg = mid_submit |
| `fill_ask` | num or null | Filled after placement |
| `model_p`, `model_gap`, `model_gap_flag` | num, num, bool | Audit only |
| `news_state`, `sharp_state` | str | As in CLA-664 v1 |
| `open_tickets_with_leg` | int | Same slate, distinct tickets, excluding this one |
| `floor` | num | Requested floor (replay: 0.85) |
| `kalshi_eligible` | bool | False for NCAAB |
| `action` | str | PASS / NO_QUOTE / HOLD_REQUOTE / BLOCK_PHASE / BLOCK_BOOK / FAIL_STALE / FAIL_FLOOR / FAIL_CAP98 / EXPOSURE_SWITCH |
| `y` | int or null | Graded outcome; null until settled |

### `cla714.gate_ticket.v2` (one row per ticket)
`schema`, `combo`, `date`, `tag`, `n_legs`, `actions` (map action → count), `p_ticket_ask` (product of fill asks), `p_ticket_mid` (product of p_leg, falling back to the ask when there is no quote), `prot_yes_legs`, `unprot_yes_prop_legs` (must be 0), `ncaab_legs` (must be 0 on live tickets), `verdict` (PASS / REQUOTE / REBUILD / BLOCK).

### `cla714.wave_grade.v2` (one row per wave, post-mortem)
`schema`, `n`, `mean_clv`, `mean_realised`, `clv_bias_note`, `use` ("direction only; grade on realised hits"). Cash-outs are excluded from wins.

---

## 6. Impact by target

- **Protected star floors (`*PROT` YES).** The 0.96 mid floor stands (CLA-276/296/648). The new finding is operational: **no `*PROT` YES leg is in the tracker**, so neither G664 nor v2 can be replayed on them, and the placer must GET and gate them itself. `require_news` makes an unchecked injury status a HOLD for every `prot_yes` leg.
- **Right-tail breakouts.** Not parlay legs under the gate (they fail any 80%+ floor). Nothing new here.
- **Independent extreme tail-total/spread boosters (team NO).** `game_no` placed legs follow the same mid calibration (NHL NO −0.5, SE 3.3; NBA NO +0.7, SE 1.7, mixing props and game lines). Phase and exposure apply unchanged. CLA-643 found the book move is absorbed by the tail-total mid.
- **Dabble 16-leg accuracy.** Rank by clean mid (CLA-664 F6: +1.05 hits per slip with NCAAB, +0.38 without). Add the cross-product exposure check. Needs real Dabble boards (`data/dabble_board` ends Nov 14).
- **Combo multiplier efficiency.** Pricing on the mid removes the believed-probability inflation. In-play legs cost both accuracy (−3.6 to −6.7 points) and RFQ markup (+0.30 log, CLA-645 P5). The 98.5¢ cap stays.
- **Pre-bet and post-mortem auditing.** One leg row per considered leg and one ticket row per ticket. The post-mortem reports realised hits first; CLV is shown only as a sign check (P6). `ticket_won` must be recomputed from leg results (cash-out trap).

---

## 7. Red team (Maya)

1. **The tracker is hourly.** The as-of quote is up to 3 hours old (median 60 minutes), not the 60-second submit GET the spec requires. The fill ask sits only 0.4¢ above it, so the quote is roughly right, but drift inside the hour is not seen.
2. **In-play legs are scored against the pre-tip mid** because the tracker stops at tip. The finding that they hit the pre-tip mid rather than the in-play ask is measured on 31 games (SE 2.6). It agrees with CLA-641 and CLA-644, which used other data.
3. **60% of placed ticket-legs are uncovered, including every `*PROT` YES leg.** The PASS group is therefore mostly unprotected NBA and NHL props and game lines. Results may not transfer to Protected legs.
4. **Concentration (P7) rests on 10 legs in 6 games.** It justifies an exposure cap, not an accuracy claim. The −11.9 for EXPOSURE_SWITCH has t ≈ −1.5.
5. **Model-gap legs at −7.0 (SE 5.1)** are not significant on their own. The flag is audit-only for that reason.
6. **The CLV bias (P6) could partly be survivorship in the later-quote filter**, because legs with a later quote were placed earlier. Whatever the cause, CLV did not grade placed waves well, which is the operational point.
7. **Ticket-leg weighting double counts reused legs.** Every calibration claim is also given on unique legs (P2, P7).
8. **The Python port is unexecuted.** The jq mirror covers the decision order and the S2 stage. The Python shadow and ticket CLIs need a parity run (`jq -S -c .` diff) before any use.
9. **Leakage:** every input predates its game. Outcomes come from Dec 1–26 settled legs only.

---

## 8. Promotion criteria (Blaine decides; nothing is promoted)

| Component | Forward test (sealed window, once Blaine opens it) | Pass bar |
|---|---|---|
| v2-P: phase BLOCK at submit with authoritative start | Every considered leg | Zero in-play legs on pregame tickets. Already t > 3 across CLA-641/644; this brief adds −6.7 (SE 2.8) on placed legs |
| v2-F: requested floor on the clean mid (not the ask) | ≥ 600 placeable legs, ≥ 10 slates | Legs that are ask-pass but mid-fail run ≥ 2 points under their ask with **t ≥ 3.0**; PASS legs \|hit − p_leg\| < 1.5 points; Brier(p_leg) < Brier(ask) |
| v2-Q: submit GET for every leg (NO_QUOTE blocks) | All tickets incl. `*PROT` | 100% of placed legs carry a quote ≤ 60 s old in the pre-bet row |
| v2-E: exposure switch at 3 tickets per leg | ≥ 20 multi-wave slates | Report: share of tickets killed by a single leg's miss, with and without the cap. Exposure metric, not a t-test |
| Wave CLV | 2 weeks of post-mortems | CLV and realised side by side; any wave whose CLV sign disagrees with realised is flagged, never re-graded |
| Dabble 16 by clean mid | ≥ 20 forward NBA + NHL slates on real Dabble legs | Paired hits per slip t ≥ 3.0 |

- **Multiple-testing ledger:** this brief tested **13 versions**: P1, P2 bands, P2 edge, P2 class, P3, P4 split, P4 policy, P5, P6, P6b, P7, S2, S2b. Together with CLA-664's 13, the family has 26.
- **Holdout:** every third forward slate date stays out of every tuning step.
- Backtest 05 stays first. Dec 27+ results stay sealed until Blaine says otherwise.

---

## 9. Exploration note (Sora, 15% slot)

- Dead end: re-quoting wide legs only (P4). Narrow legs drift just as much against their screen ask.
- Hypothesis for Maya: placed-wave CLV under-states the loss because selection on model edge hides misses the price path never shows (P2 + P6). Test: on the forward window, split the wave CLV bias by `model_gap_flag`. If the bias sits in flagged legs, the CLV grade is fine for unflagged legs.
- Hypothesis: the cross-product exposure cap (Kalshi + Dabble) matters more than any per-leg feature on multi-wave days. On disk only Kalshi waves can be measured. Dabble slips need their legs logged with `TICKER`-equivalent ids.
- Data gap to fix first (spec, not code): add `*PROT` tickers to the forward tracker's log so Protected floors can be replayed.

---

## 10. Reproduction

All programs are single-line jq, in `CLA-714_scripts/README.md` (X1, X2, P1–P7, S2, T1) with check values. Inputs: `research/loss_autopsy/legs_all.jsonl`, `research/forward_tracker/log.jsonl` (filtered to placed legs and `logged_at` < 2026-12-27) and `CLA-645_scripts/e645.jsonl`. Production reference: `research/live_snipe/fast_parlay_placer.py` at 1,116 lines, unchanged in length since CLA-664 read it (`--max-spread` default 0.08; phase only counted, not gated). It was not edited.
