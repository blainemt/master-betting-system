# CoS-089 — Daily 10/15/20/25 clean-pick ladder (Design C, live Dec 26 auto-placement at $5.00/ticket)

Written by Slate Planner, ~6:15 PM PT Fri Dec 25, 2026. Updated ~1:05 AM PT Sat Dec 26, 2026 for the Dec 26 $5.00/slip stake rule and the CoS-094 low-count NO guardrails. Slate Planner places no bets; Bet Placer executes.

**Status (Dec 26):** Design C is finalized for **live Dec 26 auto-placement at $5.00 per ticket ($20.00 for the 4-ticket ladder)**. The earlier paper-only wording and the approval hold are superseded: the approval-hold wording was removed in `b75eb34f3` (Dec 25 ~6:53 PM PT; "report fills afterward, no approval hold"), and `BLAINE_STANDING_ORDERS.md` commit `85f49c981` (Dec 25 9:11 PM PT) sets every Dec 26 Kalshi slip to **$5.00**. Auto-place under the `CoS-086` guardrails, the `CoS-094` guardrails below, and Pre-Flight logs; report fills afterward.

## Directive
Blaine, Dec 25, 2026, 4:38 PM PT, verbatim (BLAINE_STANDING_ORDERS.md, "Dec 25, 2026 — Daily 10/15/20/25 Clean-Pick Ladder Directive"):

> "Every day we should find the best 25 picks and make a 10 pick 15 pick 20 pick and 25 pick to gaurantee a win. The payout may be small but we’ll win"

Chief of Staff opened `CoS-089` (~4:55 PM PT, OPEN_ITEMS.md): design the daily 4-ticket ladder "while balancing top-10 nesting vs per-leg exposure caps (`CoS-085B`/`CoS-086`) so 1 freak miss doesn't wipe all 4 tickets (paper spec only while Grok Bot confirms auto-place `$1` each vs approval first)." (Historical: that hold was removed in `b75eb34f3`.)

## Exposure-cap rules (from research/chief_of_staff/OPEN_ITEMS.md)
- **`CoS-085B`** (opened ~2:10 PM PT): hold new placements until three guardrails ship: "(a) strict per-leg wave exposure cap, (b) hard block on negative-edge filler legs (`model_p < side_ask` / `p_cal < side_ask`), (c) empirical OOS hit-rate validation gate before calling any leg `85%+`/`90%+`."
- **`CoS-085B` DONE (~2:24 PM PT, `3a41638ee` + `BP-64` `3676d0ebd`):** "(1) wave leg exposure cap (`<=2` tickets/leg incl. locks, strips `PROT`) + same-game cap (`<=2` legs/game/ticket); (2) zero-exception negative-edge block (`model_p < side_ask` or `p_cal < side_ask`); (3) empirical OOS tier gate".
  - Later correction (BP-67, in `preplacement_gate.py`): "NO per-game leg cap by default (Blaine Rule 7, Dec 2 2026 ...)". `HARD_MAX_WAVE_EXPOSURE_PER_LEG = 2`.
- **`CoS-085B` Guardrail 3 upgraded (`ee0e5e7d3`):** gate table hard-denies "`*PROT YES`, `spread>0.04`, `floor<=0.75`, `n_dates<7`". CoS-085C table: "HARD DENY all `*PROT` YES, all NFL, all NHL/NCAAB YES, `ask<0.85`, `floor=0.70/0.75`, `spread>0.04`".
- **`CoS-086` G1+G2 DONE (~5:08 PM PT, `23ea36c20`/`c48405079`):** "Cross-wave `<=2/leg` across all open same-slate tickets + closed `/tmp/` scratch-ledger bypass; zero-model live legs rejected even under `is_live`/`owner_requested`".
- **`CoS-086` FULLY CLOSED (~5:09 PM PT):** Guardrail 3 "checks every leg with `side_ask >= 0.85` on its own tier even when `model_floor < 0.85`".

**Operative cap for this ladder: each leg (PROT stripped) may appear on at most 2 tickets across all open tickets on the same slate, counting grid tickets.**

## The nesting problem, in numbers
Blaine's wording builds all four tickets from the best 25 picks, so the 25-pick ticket holds all 25. Leg slots needed: 10 + 15 + 20 + 25 = 70. With each of 25 legs allowed on at most 2 tickets, capacity is 50 slots. **A strict <=2 cap cannot be met if all four tickets are drawn only from the same 25 picks.** Any compliant design must either widen the pool beyond 25 or relax the cap for this ladder.

## Designs compared
Assume a freak miss = one leg that the model rated ~90% loses.

| Design | Construction | Tickets per leg | Freak miss on a top-10 leg | Freak miss on ranks 11–25 | Compliant with <=2? |
|---|---|---|---|---|---|
| A. Top-10 nesting | 10 ⊂ 15 ⊂ 20 ⊂ 25, all from the best 25 | top 10 on **4** tickets; 11–15 on 3; 16–20 on 2; 21–25 on 1 | **all 4 tickets lose** | 11–15: 3 lose; 16–20: 2 lose; 21–25: only the 25 loses | **No** (4 > 2) |
| B. Disjoint / staggered anchors | four non-overlapping tickets | 1 | only the ticket holding it loses | same | Yes, but needs 70 distinct qualifying picks; not "the best 25"; the 20- and 25-pick tickets would be filled with weaker ranks 26–70 |
| C. Capped-overlap hybrid (recommended) | 25-pick = best 25. 10-pick = best 10 (each then on 2 tickets). 15-pick = ranks 11–25 (15 legs, each on 2). 20-pick = ranks 11–25 (15 legs) + ranks 26–30 (5 legs from the next-best qualifying picks) | max **2** | 10-pick and 25-pick lose; **15-pick and 20-pick survive** | 25-pick loses + at most one of 15/20 loses; 10-pick survives | **Yes**, if ranks 26–30 pass the same gates |

Concrete freak-miss example (leg #3, cal_p 0.93, loses):
- A: 10, 15, 20, 25 all lose. 0 of 4 win.
- B: only the ticket containing #3 loses. 3 of 4 win.
- C: 10 and 25 lose; 15 and 20 win. 2 of 4 win.

Freak miss on leg #22: A: only 25 loses (22 is in 20 and 25). C: 25 loses, and 15 or 20 loses if it holds #22 (both hold ranks 11–25, so both lose): 1 of 4 win. This is the cost of C: ranks 11–25 sit on three tickets' worth of slots but are capped at 2, so they are shared by 15 and 20.
Freak miss on leg #28 (only in the 20-pick): only the 20-pick loses.

Variant C2 if fewer than 5 qualifying ranks 26–30 exist: build the 20-pick as ranks 11–25 plus the 5 lowest-ranked of the top 10 only if that keeps each of those top-10 legs at <=2 (top-10 legs are already on the 10-pick and 25-pick, so **not allowed**). Otherwise drop the 20-pick for that day and log the reason. Do not exceed the cap.

Note on "guarantee": no parlay is guaranteed. With independent legs at 90%, a 10-pick hits ~34.9%, a 15-pick ~20.6%, a 20-pick ~12.2%, a 25-pick ~7.2%. Same-game correlation lowers these further. The ladder raises the chance that *some* ticket wins, not that all win. Report expected hit rates honestly.

## Leg-selection gates (every leg, all four tickets)
1. Built only after the relevant official injury report / T-75m `nba_injury_scheduler.py` refresh, and placed before the earliest leg tip minus 15 min.
2. 0 players listed Questionable / Out / Doubtful / Day-To-Day on official, forecast or ESPN reports.
3. 0 uncalibrated NCAAB legs (CoS-037); NFL props excluded while CoS-028 is open; BUG-051 NHL name-collision guard on. Low-count NO props follow the CoS-094 section below (it replaces the older "NHL points NO max 1 per ticket" line: CoS-094 caps NHL points NO at 2 per ticket with min_ask >= 0.90, spread <= 0.04 and 0 cross-ticket repeats).
4. Calibrated model p >= 0.85 preferred (floor >= 0.80 minimum, standing rule); every leg must pass the CoS-085B/CoS-086 empirical OOS tier gate.
5. No negative edge: `model_p >= side_ask` and `p_cal >= side_ask`. No zero-model or market-price legs. No `*PROT` YES legs.
6. Tight spreads: side spread <= 4c (gate hard-denies > 4c); prefer <= 3c.
7. Correlation: rank by calibrated p, then spread legs across games and players; at most 1 leg per player; avoid stacking same-game legs whose outcomes move together.
8. Exposure: each leg on <= 2 open same-slate tickets, counting the 5x4 grid tickets already placed that day.
9. Run `scripts/leg_provenance_check.py` and the `preplacement_gate.py` checks on all four tickets as one wave before any placement.

## CoS-094 low-count Poisson NO guardrails (anchor pools, tickets with >= 8 legs, side = NO)
Sources: `research/model_researcher/cos094_lowcount_no_audit_2026-12-25/lowcount_no_thresholds.json` (`d56dc726f`) and Bet Placer wiring BP-76 (`a1127e76e`; the same code is on HEAD as `31251795a`, which also logs OPEN_ITEMS) in `research/live_snipe/preplacement_gate.py` (`validate_cos094_lowcount_no`, `filter_cos094_anchor_pool`) and `scripts/place_combo.py`. The JSON still carries its original `status: PAPER_SPEC_NOT_WIRED` / `live_wiring: 0` label; the wiring commit is what makes it live.

| Class | Series (NO side) | Rule in 8+-leg anchor pools |
|---|---|---|
| `QUARANTINE` | NBA steals `KXNBASTL`, blocks `KXNBABLK`, steals+blocks `KXNBASTOCK`; NFL TD `KXNFLTD`, receptions `KXNFLREC`, passing TDs `KXNFLPASSTDS`, interceptions `KXNFLPASSINT`; NHL assists `KXNHLAST`, goals `KXNHLGOAL` | **Banned** from every ladder ticket (and every 8+-leg grid/long ticket). The gate refuses unless an explicit owner override with a written reason is passed; Slate Planner never plans on that override. |
| `QUARANTINE` (unlisted) | Any low-count NO series not listed in the spec, including absent series `KXNHLSOG`, `KXNFLANYTD`, `KXNFL2TD`, `KXNHLATGS` | Fail-closed: treated as `QUARANTINE`. A missing or malformed spec file also fails closed on low-count NO legs. |
| `CAPPED` | NBA 3PM NO `KXNBA3PT`, NHL points NO `KXNHLPTS` | Allowed only if **side ask >= 0.90**, **spread <= 0.04** when bid/mid is known, and **<= 2 per series per ticket**; and **0 cross-ticket repeats**. |

Global rules:
- At most **2 low-count NO legs per ticket** in total (`max_low_count_no_per_ticket: 2`).
- **0 repeats across tickets on a slate:** the same low-count NO contract (`market_ticker`, side) is never on more than one ticket on the same slate. This applies at any ticket size, and `*PROT` and non-`PROT` versions count as the same contract.
- **Missing ask:** deny if the side ask is missing.
- **Unmodeled:** a leg with `has_model=false`, or whose `model_p` equals the side ask with no model source, is market-priced only. Treat it as unmodeled; it cannot count as a calibrated >= 80% leg.

### Design C interaction with CoS-094
- **Non-volatile anchor legs** (not low-count NO): `<= 2` tickets per leg across all open same-slate tickets, counting grid, long and ladder tickets (`CoS-085B`/`CoS-086`).
- **Any `CAPPED` low-count NO leg (NBA 3PM NO, NHL points NO):** `<= 1` ticket across the entire slate (**0 cross-ticket repeats**), never 2. In Design C this means:
  - a capped NO in ranks 1–10 may go on the 10-pick **or** the 25-pick, not both;
  - a capped NO in ranks 11–25 may go on only one of the tickets that would otherwise share it;
  - once a capped NO is used on any grid or long ticket, it is unavailable to every ladder ticket.
  - When a capped NO is removed from a second ticket, fill that slot with the next-best qualifying non-low-count leg that keeps every cap; if none exists, log the dropped ticket or the substitution rather than silently shortening.
- **`QUARANTINE` props are banned from all 4 ladder tickets.**
- Count capped NO legs toward the 2-per-ticket low-count total together with any other low-count NO leg.

## Design C exposure audit (found Dec 26 ~1:05 AM PT)
As written, Design C puts **ranks 11–25 on three tickets**: the 25-pick (ranks 1–25), the 15-pick (ranks 11–25) and the 20-pick (ranks 11–25 + 26–30). The spec's own freak-miss note says a miss on leg #22 makes "25 loses, and 15 or 20 loses ... both hold ranks 11–25", i.e. 3 tickets. That breaks the `<= 2` tickets/leg cap (`CoS-085B`/`CoS-086`), and the preplacement gate would refuse the third ticket that repeats those legs.

**Live Dec 26 construction (cap-compliant repair, keeps Design C's split of the top 10):**
- 10-pick = ranks 1–10
- 25-pick = ranks 1–25
- 15-pick = ranks 11–25
- 20-pick = ranks 26–45 (the next 20 qualifying picks), so ranks 11–25 stay on exactly 2 tickets (25-pick and 15-pick) and ranks 26–45 sit on 1.
- Exposure: ranks 1–10 on 2 tickets, ranks 11–25 on 2, ranks 26–45 on 1. A freak miss on a top-10 leg loses the 10-pick and 25-pick; the 15-pick and 20-pick survive. A miss in ranks 11–25 loses the 25-pick and 15-pick.
- Cost: the 20-pick no longer uses the best 25; it uses ranks 26–45, which must pass every gate. If fewer than 20 qualifying ranks 26–45 exist, drop the 20-pick for the day and log the reason. Do not exceed the cap.
- If grid tickets already use a leg, that leg's remaining ladder capacity shrinks accordingly.
- The written Design C (20-pick = ranks 11–25 + 26–30) is kept above for the record only; it is not the live construction unless the `<= 2` cap is explicitly relaxed for this ladder.

## Pre-Flight and provenance requirements (before any ladder placement)
1. Build the ranked list only after the relevant T-75m injury refresh; rerun after each later refresh for tickets using later games.
2. Run `python3 scripts/leg_provenance_check.py --date 2026-12-26 --wave <wave> --candidates <pool files>`; drop every leg on its exclude list (`UNMODELED` / `UNCALIBRATED` / `STALE`).
3. Apply `filter_cos094_anchor_pool` (or the same rules by hand) to the anchor pool, then run the `preplacement_gate.py` checks on all four ladder tickets as one wave, with prior same-slate tickets (grid, long, owner bowl tickets) included so cross-ticket exposure and CoS-094 repeats are counted.
4. Write a Pre-Flight log for the wave (legs, side, cal_p, model_p, side ask, spread, injury status, provenance result, CoS-094 class, exposure count per leg, stake $5.00 per ticket) before placement.
5. Place before the earliest leg tip minus 15 min (Dec 26: 9:45 AM PT for POR @ WSH). After placement, reconcile fills through the API and report afterward.

## Daily build / deadline schedule (PT)
- ~9:30 AM: slate and tip-time list.
- After the first T-75m injury refresh (Dec 26: 8:45 AM): build the ranked clean-pick list (best 25 + next 20, ranks 26-45, for the cap-compliant 20-pick), apply gates, form the four tickets under the live Design C construction above.
- Place the ladder before the first tip minus 15 min (Dec 26: 9:45 AM for POR @ WSH), together with or after the grid, with exposure counted across both.
- If the early window is missed, rebuild from games whose T-75m refresh has run and whose tip is more than 15 min away.

## Live default for Dec 26
- **Design C (capped-overlap hybrid), using the cap-compliant repair above**, **$5.00 per ticket**, 4 tickets = **$20.00** for Dec 26 (`BLAINE_STANDING_ORDERS.md` `85f49c981`; Blaine, Dec 25 9:10 PM PT: "Ok so let’s lock in for tmrw and $5 on every slip").
- Live auto-placement by Bet Placer under `CoS-086` + `CoS-094` guardrails and Pre-Flight logs; no approval hold (`b75eb34f3`); report fills afterward.
- Status for Dec 26 right now: **WAITING** on the 8:45 AM PT first NBA T-75m refresh and morning forecasts / NHL goalie confirmations; hard deadline **9:45 AM PT** (POR @ WSH 10:00 AM PT).
- Grid interaction: ladder legs count toward the <= 2 per-leg slate exposure (and the 1-ticket limit for capped low-count NO legs), so grid tickets and ladder tickets must be planned together.
