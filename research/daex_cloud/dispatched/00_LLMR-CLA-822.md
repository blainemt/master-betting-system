# [Rerouted from Claude] CLA-822: Leg-Selection Rules: Follow-through on report: CLA-777: Live and sharp-market integration of CLA-728 (leg-selection rules from the CLA-695 source-status walk-forward), pass 2 (pass 3)

Original Claude job id: CLA-822

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-777: Live and sharp-market integration of CLA-728 (leg-selection rules from the CLA-695 source-status walk-forward), pass 2. Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-777_live_and_sharp_market_integration_follow_through_on_report_c.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-777_live_and_sharp_market_integration_follow_through_on_report_c.md =====
# CLA-777: Live and sharp-market integration of CLA-728 (leg-selection rules from the CLA-695 source-status walk-forward), pass 2

Claude Architect, Worker 6. December 28, 2026, about 10:34–11:10 AM PT. Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, edited no production code, restarted nothing, and made no commit or push. I opened no SQLite database, no `-wal`/`-shm` file and not the app on `:8787`. I read no secrets. Every graded row is from games dated **Dec 26 or earlier**.

Tooling: `python3` needs approval in this runner, so every number comes from inline jq. The programs are in `CLA-777_scripts/README.md`. The prototype `CLA-777_scripts/cla777_live_rung_layer.py` has **not been executed**.

Roles: Devon built the tests, Maya red-teamed them (§8), and Sora wrote the mechanism notes (§7).

## Executive summary

CLA-728 set the family caps (one leg per player, one line per game, one total per game), the RFQ markup model (≈ 8.45% of ln fair) and the rung rules. It measured these only on **placed, pregame** legs. This pass asks how live state, injury news, steam and staleness change those rules. Four results:

1. **In-play legs carry an RFQ tax on top of their accuracy problem.**
   - On tickets where at least half the legs were in play at placement, realized payout was **43% of what the CLA-728 pregame markup model predicts**. That is an excess log markup of +0.86 (7 tickets, Dec 16 and Dec 22).
   - Slope: +0.82 log per unit of in-play share (SE 0.36, **t 2.28**, 139 tickets, 12 dates).
   - Tickets whose earliest leg had already started paid 64% of the model (excess +0.44, SE 0.20, 22 tickets, 5 dates).
   - Live tickets are mostly high-fair, which is where CLA-728's saturation already bites. To check that confound, I matched each one to pregame December tickets within ±0.35 log fair and ±15 legs:
     - live-majority tickets: −0.89 log against their matches (8 tickets, 2 dates);
     - any-live tickets: −0.40 (SE 0.23, 18 tickets, 5 dates; t ≈ 1.7).
   - So the robust part is **majority in-play tickets**. Mixed tickets with a few in-play legs are weak. That agrees with CLA-772's size-controlled "any in-play leg" factor (0.86 train, 1.02 test).
   - So an in-play-heavy ticket loses multiplier as well as hit rate. CLA-763/764 already measured the hit-rate loss (in-play ask = reliability error; early in-play −13 pp).
   - Verdict: this supports the existing pregame-only block (K-G1). It is a **shadow** pricing term and adds no probability.
2. **Injury news does not create dependence between different players' props, and a late re-quote leaves it unchanged.**
   - Sample: 12,205 *unselected* NBA tracker legs (Dec 3–26, 112 games), about 1.0 million within-game pairs.
   - Same-team pairs of different players: ρ = −0.003 to +0.012 (SE ≤ 0.016) in games with teammate news and in quiet games alike, in all three date folds. Opponent pairs: |ρ| ≤ 0.017.
   - Re-pricing at tip − 5 instead of tip − 60 changes no ρ by more than 0.008.
   - So K-F4 (no correlation cap on different-player props) holds on news slates. No news-driven "team cap" is needed. Exposure cap K-X3 is the only same-game control.
3. **The one-leg-per-player cap (K-F1) also holds on unselected legs.**
   - Same player, different stat: NO–NO ρ 0.11–0.14 and YES–YES 0.14–0.21 in every fold.
   - Same player, same stat (nested lines): 0.45–0.61.
   - Neither changes with news or re-quote. Stacking a star's protected floors is a bet on one game script.
4. **Timing, steam and news do not move the pregame RFQ markup. Width may.**
   - Excess markup by minutes from placement to first start (0–30, 30–120, 120–360) stays within ±0.08 log (SEs 0.06–0.16). Placing early after the injury check costs nothing in multiplier.
   - Steam-against share and teammate-news share are null. The steam bands even have the wrong sign.
   - Mean leg width > 3¢: +0.19 log (21 tickets, 3 dates). Continuous fit: +0.046 per cent of width, t 1.55. This is **telemetry**: when two family members are within 0.5¢ on mid, pick the tighter book.

**Verdict: promote nothing.** No probability changes. Leg p stays the in-force mid, re-read ≤ 60 s before the RFQ (CLA-705 Q2). §5 spells out the live layer: timing, staleness, injury gate, steam telemetry and the in-play block. It wraps CLA-728's caps and rung builder, and it only removes legs or tickets. Anything that binds in the placer needs Blaine's sign-off. The standing research-only hold (Dec 27, 12:36 PM PT) remains in force.

---

## 1. What this pass adds

| Earlier | Established | Open item taken here |
|---|---|---|
| CLA-728 | Markup ≈ 0.0757·ln fair + 0.0039·n − 0.109; payout saturates at about 600–1,250×; family caps from placed-leg ρ; compliant 250×+ unreachable | Does live state or news change the markup? Do family caps hold on unselected legs, on news games, after a late re-quote? |
| CLA-705 | Re-read ≤ 60 s (Q2) is the rule; tip − 15 re-quote helps absorbed-news legs only | Does the re-quote absorb any within-game common factor (dependence)? |
| CLA-713/770/771 | Steam passes through to the mid; v3-kept legs have no steam input; steam offsets rejected | Does steam move the *ticket* price (RFQ markup)? |
| CLA-763/764 | In-play ask is a reliability error; early in-play −13 | Is there also a payout cost? |
| CLA-398 SCR-1 | Teammates' floors +7.2 pp after a post-price scratch (shadow) | Does news correlate teammates' outcomes (which a family cap would have to handle)? |

Not repeated: the markup fit, the saturation table, the supply runs, the Dabble calibration (CLA-728); the v3 gate replay (CLA-705/746); the re-read drift (CLA-725); steam pass-through (CLA-713/770).

---

## 2. Data

| Panel | Source | n | Dates |
|---|---|---|---|
| Unselected NBA legs | `CLA-705_scripts/rq_join.jsonl`: in-force mid at tip − 60 (`mid`) and tip − 5 (`m5`), teammate-news class `cls` (CLA-672) | 12,205 legs with 0.5 < mid < 0.995; 112 games; ≈ 1.0 M within-game pairs | Dec 3–26 |
| Placed legs | `CLA-695_scripts/pl695.jsonl` (phase `ph`) | 9,522 ticket-legs with known phase → unique legs | Dec 1–26 |
| Combo fills | `CLA-577_scripts/tickets.jsonl` | 139 tickets with every ask, known phase, fair 10–5,000× | Nov 1–Dec 26 (phase known only in Dec) |
| Ticket live inputs | `CLA-765_scripts/l765.jsonl` joined on ticket id | 141 tickets with ≥ 50% leg coverage | Dec 3–25 |

Definitions:
- **Excess markup** e = ln(fair) − ln(realized) − (−0.1088 + 0.0039 n + 0.0757 ln fair). This is the residual from the CLA-728 three-term fit. "EV vs model" = exp(−mean e).
- **ρ** = Σ r_i r_j ÷ Σ √(v_i v_j), with r = y − p and v = p(1 − p). SEs are clustered by game for dependence and by date for markup.
- **News** = the leg's team had a teammate status event before the price (`cls` absorbed or unabsorbed). A pair is "news" if either leg has news.
- Folds: F1 Dec 1–9, F2 Dec 10–17, F3 Dec 18–26.
- Sports covered: NBA for T2; NBA, NHL, NFL, NCAAF for placed legs and fills. NCAAB appears only inside a few December tickets. MLB is out of season. No other sport appears.

Calibration of the T2 panel (T7):

| News class | Legs | Games | Hit % | Mid tip − 60 | Mid tip − 5 | Brier tip − 60 | Brier tip − 5 |
|---|---|---|---|---|---|---|---|
| none | 8,805 | 93 | 82.4 | 82.6 | 82.7 | 0.13840 | 0.13830 |
| absorbed | 3,948 | 57 | 83.6 | 82.4 | 82.6 | 0.12981 | 0.12941 |
| unabsorbed | 1,452 | 46 | 81.5 | 81.7 | 81.6 | 0.14632 | 0.14607 |

The mid is calibrated within 1.2 pp in every class. The late re-quote improves Brier by at most 0.0004 (CLA-705 already tested its significance). So residuals against either price are a fair basis for the dependence test.

---

## 3. Results

### 3.1 In-play RFQ tax (T1, T5)

Excess markup by in-play share. Tickets in the 10–5,000× fair range with phase known on at least one leg.

| In-play share | Tickets | Dates | Mean excess e | Payout ÷ model |
|---|---|---|---|---|
| 0 (all pregame) | 122 | 10 | +0.054 | 0.95 |
| 0 < share < 50% | 10 | – | +0.121 | 0.89 |
| ≥ 50% | 7 | 2 (Dec 16, Dec 22) | **+0.855** | **0.43** |

OLS e ~ share: intercept 0.052, slope **0.818** (date-clustered SE 0.359, t 2.28, N 139, 12 dates).

The individual live-majority tickets (CLA-728 would predict an EV ratio of 0.6–0.8 at these fair values):

| Tag | Legs (in play) | Fair | Realized | Realized ÷ fair |
|---|---|---|---|---|
| D16_LIVE_40P | 37 (37) | 5,118× | 400× | 0.08 |
| D16_LIVE_1000 | 28 (28) | 1,674× | 167× | 0.10 |
| D16_LIVE_500 | 25 (25) | 666× | 83× | 0.13 |
| D16_LIVE_HI | 35 (35) | 405× | 102× | 0.25 |
| D22_TODAY_1000 | 67 (43 of 43 known) | 363× | 91× | 0.25 |
| D22_TODAY_500 | 72 (46 of 46) | 1,093× | 213× | 0.19 |
| D22_TODAY_250 | 55 (42 of 42) | 382× | 200× | 0.52 |
| D22_TODAY_100 | 48 (36 of 36) | 228× | 149× | 0.66 |

By the earliest leg's lead time, using the `l765` join (T5):

| Min lead (placement → first start) | Tickets | Dates | Excess e (SE) | Payout ÷ model |
|---|---|---|---|---|
| < 0 (already started) | 22 | 5 | **+0.444** (0.203) | 0.64 |
| 0–30 min | 31 | 7 | −0.084 (0.158) | 1.09 |
| 30–120 min | 37 | 5 | +0.047 (0.146) | 0.95 |
| 120–360 min | 42 | 5 | +0.067 (0.064) | 0.94 |
| 360+ min | 9 | 2 | +0.280 (0.007, 2 dates only) | 0.76 |

**Fair- and size-matched check (T1b).** This addresses the saturation confound: live tickets sit at 363–5,118× fair, where CLA-728 already showed realized payout flattening. Each December ticket with an in-play leg was matched to pregame December tickets within ±0.35 log fair and ±15 legs.

| Group | Tickets matched | Dates | Mean log(realized ÷ fair) minus matched pregame mean |
|---|---|---|---|
| In-play share ≥ 50% | 8 | 2 | **−0.89** |
| Any in-play leg | 18 | 5 | −0.40 (date-clustered SE 0.23) |

Matched per ticket (realized ÷ fair, live vs pregame matches): D16_LIVE_500 0.13 vs 0.51; D16_LIVE_HI 0.25 vs 0.73; D22_TODAY_1000 0.25 vs 0.77; D22_TODAY_500 0.19 vs 0.64; D22_TODAY_250 0.52 vs 0.73; D22_TODAY_100 0.66 vs 0.72; D16_LIVE_1000 0.10 vs 0.35; D16_LIVE_40P 0.08 vs 0.15. The live ticket pays less in 8 of 8 matches. In the 10–1,000× range alone (no matching), mean log EV is −1.18 for live-majority tickets (5) against −0.36 for the rest (100).

Reading:
- Among pregame tickets, placement time does not move the markup. The 360+ cell has only two dates, and its SE is not meaningful.
- The live-majority cost survives matching on fair and leg count. The any-live cost is about half as large and under 2 SE. CLA-772 found no stable "any in-play leg" fill factor once size was controlled, which is consistent with this.
- The in-play cost appears in both cuts: share-based and earliest-leg-based.
- It is a separate cost from the in-play reliability error (CLA-764: early in-play −13 pp vs the ask). The two multiply.

### 3.2 Within-game dependence on unselected legs, by news and re-quote time (T2)

ρ at the tip − 60 mid (ρ5 = at the tip − 5 mid). Game-clustered SE in parentheses.

| Pair (same game) | Sides | Quiet: pairs, ρ (SE) | News: pairs, ρ (SE) | ρ5 quiet / news |
|---|---|---|---|---|
| **Teammates, different players** | YES–YES | 30,016, −0.001 (0.010) | 18,144, 0.006 (0.015) | −0.002 / 0.006 |
| | NO–NO | 103,600, −0.003 (0.006) | 60,042, 0.012 (0.015) | −0.003 / 0.012 |
| | NO–YES | 111,904, 0.006 (0.007) | 66,211, −0.001 (0.010) | 0.006 / −0.001 |
| **Opponents** | YES–YES | 23,555, −0.009 (0.011) | 33,506, −0.017 (0.009) | −0.008 / −0.017 |
| | NO–NO | 77,039, 0.003 (0.006) | 111,149, −0.005 (0.007) | 0.002 / −0.006 |
| | NO–YES | 85,065, −0.000 (0.005) | 122,105, 0.005 (0.005) | −0.001 / 0.006 |
| **Same player, other stat** | YES–YES | 4,387, **0.197** (0.034) | 2,747, **0.188** (0.039) | 0.196 / 0.187 |
| | NO–NO | 13,698, **0.126** (0.020) | 8,392, **0.124** (0.020) | 0.129 / 0.122 |
| | NO–YES | 15,152, −0.093 (0.013) | 9,505, −0.095 (0.019) | −0.093 / −0.094 |
| **Same player, same stat (nested)** | YES–YES | 542, **0.540** (0.073) | 339, **0.565** (0.086) | 0.538 / 0.567 |
| | NO–NO | 2,569, **0.541** (0.039) | 1,581, **0.472** (0.050) | 0.549 / 0.470 |
| | NO–YES | 5,475, −0.235 (0.013) | 3,429, −0.230 (0.020) | −0.236 / −0.230 |

By fold (news and quiet pooled):

| Pair | F1 | F2 | F3 |
|---|---|---|---|
| Teammates YES–YES | −0.006 (0.015) | −0.007 (0.012) | 0.014 (0.014) |
| Teammates NO–NO | 0.007 (0.027) | −0.000 (0.006) | 0.004 (0.008) |
| Opponents YES–YES | −0.006 | −0.016 | −0.014 |
| Same player other stat YES–YES | 0.137 (0.056) | 0.207 (0.036) | 0.206 (0.039) |
| Same player other stat NO–NO | 0.136 (0.036) | 0.110 (0.018) | 0.136 (0.022) |
| Same player nested YES–YES | 0.451 (0.116) | 0.536 (0.071) | 0.608 (0.103) |
| Same player nested NO–NO | 0.553 (0.072) | 0.538 (0.050) | 0.472 (0.045) |

Reading:
- **Different-player props are independent on news games.** The largest same-team news cell is 0.012 ± 0.015. A shared shock such as a teammate's absence is priced into each leg's mid separately and leaves no common residual.
- This replicates CLA-728's placed-leg 0.013 on unselected legs. CLA-728 noted that it "could not separate unselected same-player pairs"; this panel does.
- **Same-player dependence is stable.** It is 0.12–0.21 across different stats and about 0.5 for nested lines. Both are unchanged by news and by a late re-quote. The tip − 5 price absorbs news into the *level* (CLA-705) but not into the *co-movement*.
- Opponent YES–YES pairs on news games are slightly negative (−0.017, SE 0.009). That is within 2 SE and not used.

### 3.3 Dependence by phase on placed legs (T3)

Unique placed legs with 0.5 < ask < 0.995. ρ at the ask.

| Pair (same game) | Both pregame | One in play | Both in play |
|---|---|---|---|
| Different-player props | 45,921 pairs / 141 games, 0.017 (0.010) | 6,837 / 25, −0.009 (0.017) | 3,165 / 27, −0.019 (0.013) |
| Same player | 3,143 / 109, 0.161 (0.041) | 612 / 24, 0.060 (0.066) | 239 / 20, 0.084 (0.078) |
| Line–line | 237 / 100, 0.180 (0.077) | 113 / 19, 0.036 (0.112) | 78 / 16, 0.170 (0.145) |
| Line + total or team total | 1,042 / 190, 0.185 (0.066) | 463 / 27, 0.046 (0.072) | 645 / 36, 0.071 (0.085) |
| Prop + non-prop | 7,413 / 56, 0.001 (0.018) | 4,108 / 33, −0.020 (0.036) | 1,259 / 11, −0.010 (0.022) |

In-play legs are not more dependent than pregame legs. The in-play problem is price (§3.1) and reliability (CLA-764), not correlation. The "line + total or team total" class mixes nested totals with line–total pairs, so it is not comparable to CLA-728's separate rows.

### 3.4 Steam, news, width and the pregame markup (T5, T6)

Pregame tickets only (no leg in play, earliest lead ≥ 0).

| Ticket input | Band | Tickets | Dates | Excess e (SE) |
|---|---|---|---|---|
| Mean leg width | ≤ 1.5¢ | 32 | 8 | −0.067 (0.102) |
| | 1.5–3¢ | 65 | 9 | +0.037 (0.108) |
| | > 3¢ | 21 | 3 | **+0.189** (0.045) |
| Share of legs steamed against (mid now − mid 60 min ago ≤ −2¢) | 0 | 78 | 10 | +0.092 (0.095) |
| | ≤ 10% | 17 | 6 | −0.213 (0.093) |
| | > 10% | 3 | 1 | −0.152 |
| Share of legs with teammate news | 0 | 43 | 5 | +0.021 (0.100) |
| | ≤ 25% | 54 | 6 | +0.087 (0.117) |
| | > 25% | 22 | 6 | −0.053 (0.130) |

- OLS e ~ mean width: +0.046 log per cent (SE 0.029, t 1.55, N 118, 10 dates).
- The width direction is the reverse of the naive expectation. A wider book puts the ask further above the mid, which lowers fair at the ask, so pricing off the mid would make makers look *generous* on wide books. They charge more instead. **Width is telemetry only.**
- Steam and news do not raise the markup. Makers do not appear to read steam into the combo price beyond what the leg asks already carry.
- T6, markup by `PROT` tag: only 7 pregame tickets carry the tag (Dec 21–25), mean e −0.17. This is untestable. Protected and unprotected fills remain pooled (CLA-728 §9).

---

## 4. Verdicts

| Item | Evidence | Verdict |
|---|---|---|
| In-play RFQ tax (0.82 × in-play share) | t 2.28, 2 live-majority dates | **Shadow pricing term.** Supports the existing pregame-only block; it is not a new rule. Use it in dry-run summaries if Blaine ever asks for a live ticket |
| Pregame placement time vs markup | 0–360 min null | **Confirm** the standing order: place early, after injury checks |
| Steam/news vs markup | null, sign-unstable | **No ticket-level steam or news gate.** Steam remains leg telemetry (CLA-713/770) |
| Width vs markup | +0.19 log at > 3¢, t 1.55 | **Telemetry and tie-break only**: pick the tighter book when mids are within 0.5¢ |
| K-F4 (different-player props uncapped) on news games | ρ ≤ 0.012 ± 0.015, 3 folds, both prices | **Confirmed**. No team-news cap |
| K-F1 (one leg per player) on unselected legs | 0.12–0.21 (other stat), ~0.5 (nested), 3 folds | **Confirmed** (veto pending sign-off, as in CLA-728) |
| Late re-quote as a dependence fix | ρ5 = ρ | **No.** Re-read is for price level and staleness only |
| In-play dependence | not higher | No in-play family rule needed beyond K-G1 |

---

## 5. Live/sharp layer specification (how CLA-728 combines with steam, news and in-game state)

The layer runs *before* the CLA-728 family selection and again at RFQ time. Its order and timing:

| Step | When | Input | Check | Action |
|---|---|---|---|---|
| L-G0 | build | sport, series | core-6 sport list; NCAAB off live tickets; YES props must be `*PROT`; no player NO ceilings | BLOCK |
| L1 phase | build and RFQ | Odds API game commence (Kalshi `start_utc` only as a flagged fallback, +3 h trap, CLA-649/705) | `commence_utc > now` | BLOCK if in play or unknown. **In-play legs cost about 2× in payout (§3.1) and are unreliable (CLA-764)** |
| L2 injury | build; NHL/Dabble after the ~2:30 PM PT goalie report | ESPN snapshot tier, snapshot ≤ 180 min old (CLA-300/370) | OUT/DOUBTFUL → `SWAP_PLAYER`; Questionable < 24 h → `CONFIRM` | Swap to a **different player's** safest family member, never a tighter rung on the same player. **No** teammate cap and **no** teammate boost (§3.2; SCR-1 stays a shadow lead) |
| L0 re-read | RFQ time | book read timestamp | `now − book_read ≤ 60 s` | otherwise `REREAD`, then re-run K-G2–K-G6 and the family pick on the fresh book |
| K-G2–G6 | after L0 | ask, bid, width, `*PROT` floor | as CLA-728 §5.1 (bid ≥ 0.30, width ≤ 8¢, `*PROT` YES ≥ 96¢, 80–99¢ band) | BLOCK |
| L3 steam | after L0 | mid now − mid 60 min ago (Odds API 5-minute snapshot diffs; never `last_update`, which is a poll stamp, CLA-646) | ≤ −2¢ | **Telemetry only.** No veto, no boost. Steam passes through to the mid (CLA-713), and the v3-kept legs had no steam input (CLA-770) |
| L4 width | family pick | ask − bid | > 3¢ | Tie-break: within a family, among members whose mids are within 0.5¢, take the tighter book. Flag a ticket with mean width > 3¢ as `MARKUP_WIDE` |
| K-F1–F3, K-X1–X4 | family pick | — | CLA-728 §5.2–5.3 | unchanged |
| K-R1–R5 | rung build | — | realized target with the CLA-728 markup; in-play share is forced to 0 by L1 | `SKIP_RUNG_NO_SUPPLY` if not reached |

Leg probability for every PASS leg is `p_leg = (ask + bid) / 2` from the L0 re-read. There is no steam, news, width or source-age adjustment.

### 5.1 Brief priorities

- **Protected star floors.** One leg per player (ρ 0.19 for two YES floors on different stats; about 0.5 for two rungs of one stat). `*PROT` YES needs 96¢+. If a star's safest floor is at its K-X1 cap, move to another player's safest floor. Teammates of a scratched star need no cap. Do not boost them: SCR-1 (+7.2 pp post-scratch) is post hoc and appears only *after* the price.
- **Right-tail breakouts.** Nothing in this pass supports a YES breakout leg (unprotected YES is blocked; CLA-082/109 null). Same-player stacks of different stats are a script bet (ρ ≈ 0.2), so a breakout and a floor on one player count as one family.
- **Independent extreme tail-total and spread boosters.** Allow one total per game and one line per game. Phase does not change line–total dependence (§3.3). Tail-total NO boosters follow the CLA-298/305 rules, with L1 (pregame) and L0 (re-read) applied.
- **Dabble 16 legs.** The live layer adds no probability. Pregame only, and finalize NHL slates after the goalie/injury report (D-6). Use L2 swaps to a different player so the slip stays at exactly 16 legs. Dabble leg p = no-vig q (CLA-728 D-2). The NHL Less–Less in-slip ρ 0.26 stays capped at 2 per game (§7, H3).
- **Combo multiplier efficiency.** At a fixed rung, pregame tickets pay 0.94–1.09 of the CLA-728 model whatever the lead time. Tickets with any in-play leg pay 0.64. Live-majority tickets pay 0.43.
- **Pre-bet and post-mortem auditing.** Log `book_age_s`, `commence_source`, `espn_tier`/`espn_snapshot_age_min`, `steam_60`, `mean_width_c` and `live_share` on every row (§6). After settlement, compare realized ÷ predicted markup by `live_share` and `mean_width_c` bands to track drift in the in-play tax and the width term.

### 5.2 Pseudocode (the prototype implements it; unexecuted)

```
for leg in pool:
    dec, reasons = L-G0 → L1 (commence) → L0 (book age ≤ 60 s else REREAD) → K-G2..G6 → L2 (tier) → L3/L4 telemetry
legs_pass = [leg for leg if dec == PASS]
for rung in ladder (100, 250; 500/1000 only on Blaine's request):
    per family: safest mid, tie-break tighter width; skip legs used on 2 tickets (K-X1)
    add families safest-first until fair·exp(−(−0.1088 + 0.0039 n + 0.0757 ln fair + 0.818·live_share)) ≥ rung
    (live_share is 0 under L1)
    else SKIP_RUNG_NO_SUPPLY
at RFQ time: re-read every chosen leg; any leg that now fails → rebuild the family pick (switch player), never pad
```

---

## 6. Shadow-output schema

Leg row (`cla777.live_leg.v1`):

```json
{"schema":"cla777.live_leg.v1","as_of_utc":1798567200,"ticker":"KXNBAREBPROT-26DEC29XXXYYY-PLAYER10-6",
 "side":"yes","sport":"NBA","family":"P:26DEC29XXXYYY:PLAYER","decision":"PASS",
 "reasons":["L2_Q_FRESH_CONFIRM","L3_STEAM_AGAINST_TELEMETRY"],"p_leg":0.965,"book_age_s":22,
 "commence_source":"odds_api","espn_tier":"QUESTIONABLE","espn_snapshot_age_min":48,"steam_60":-0.025,"outcome":null}
```

Ticket row (`cla777.live_ticket.v1`):

```json
{"schema":"cla777.live_ticket.v1","as_of_utc":1798567200,"rung":100,"stake_dollars":2.50,"decision":"BUILD",
 "n_legs":30,"fair_x":131.0,"pred_realized_x":89.9,"live_share":0.0,"mean_width_c":1.8,"flag_markup_wide":false,
 "max_book_age_s":41,"legs":["KX..."],"realized_x":null,"won":null}
```

Decisions: `PASS`, `BLOCK`, `REREAD`, `SWAP_PLAYER`, and for tickets `BUILD` or `SKIP_RUNG_NO_SUPPLY`.

---

## 7. Worked examples and mechanism notes

**A. A pregame 30-leg ticket at 85¢** (rung 100, $2.50):
- Fair = 0.85^−30 = 131×.
- Markup = −0.1088 + 0.0039 × 30 + 0.0757 × 4.875 = 0.377, so realized ≈ **90×**.
- P(win), if calibrated at the ask, is 0.76%. Payout if it wins ≈ $225. Expected return ≈ **$1.71**.
- It misses 100× and needs one or two more families (K-R1).
- Placed 20 min or 5 h before the first start, the multiplier is the same (§3.1).

**B. The same ticket with half its legs in play:**
- Excess markup 0.818 × 0.5 = 0.41, so realized ≈ **60×**. Expected return ≈ $1.14, before any in-play reliability loss.
- All legs in play (live-majority mean): ≈ **38×**, about $0.73.
- L1 blocks it.

**C. Teammate news at tip − 60** (star ruled out):
- The builder must not stop taking his teammates' `*PROT` floors because of correlation: ρ is 0.006 ± 0.015 for teammates' YES–YES pairs on news games.
- It must not add a probability boost either.
- It re-reads each floor (L0). The new mid already contains the news (CLA-705), so the floor passes or fails on the fresh price and the 96¢ floor.

**D. A capped star floor.** The star's safest rebound floor is already on 2 tickets (K-X1). His points floor is a different family member of the *same* family (ρ 0.19), so it does not count as a switch. Take another player's safest floor, in the same game if needed (ρ ≈ 0).

Sora's mechanism notes (hypotheses, untested):
- **H1, in-play tax.** RFQ makers widen in-play combos because their own live feeds lag less than the screen we price from. Our ask is stale relative to theirs (CLA-764: tracker age ≠ market age). Test: log the maker's implied per-leg price on in-play quotes (no RFQ needed: from fills only) against the Odds API live line at the same second.
- **H2, width term.** Makers price each leg at their own fair plus a width-proportional margin, so wide books cost twice: once in the ask and again in the markup. Test: re-fit e on per-leg width once ≥ 30 more pregame fills with bid/ask exist.
- **H3, Dabble NHL Less–Less ρ 0.26.** A shared goalie or pace factor not yet priced when Dabble posts lines. Test: tag each NHL Dabble leg with whether the goalie was confirmed before slip build, and compare in-slip ρ by tag.

---

## 8. Red team (Maya)

- **In-play tax sample.** The live-majority result rests on 7–8 tickets on 2 dates (Dec 16 `D16_LIVE_*`, Dec 22 `D22_TODAY_*`), which is effectively two placement sessions. Date-clustered t is 2.28 on 12 dates: below 3.0. The unmatched regression partly mixes in CLA-728's saturation, because live tickets are high-fair. The matched check (T1b) keeps the live-majority gap at −0.89 log, but it cannot rule out a session effect on those two days, such as a thin maker book. One coherent story (a stale ask inflating fair) and one maker story (H1) both give the same sign. Neither is separable here. **Not promoted.** It only supports a block that already exists.
- **Selection.** T5 covers tickets where `l765` holds at least half the legs (141 of 299). Off-placer tickets have no asks (CLA-577), so they drop out of every markup test.
- **Fold leakage.** The excess markup uses CLA-728's three-term fit on Nov 1–Dec 26, which includes the test tickets. It is an in-sample residual. The in-play contrast is between groups under one shared fit, so a common bias cancels, but the level of e is not out of sample.
- **T2 scope.** NBA only, the tracker's props (points, rebounds, assists, threes), and no NHL/NFL props. NFL same-team opposite-direction pairs were 0.3× in CLA-751, so a sport check is still needed before K-F4 is claimed outside NBA.
- **Price basis.** ρ uses the in-force mid. A miscalibrated mid would add a positive bias of about mean residual² ÷ v; the mid is calibrated to within 1.2 pp in every news class (T7), so the bias is under 0.01.
- **No outcome-based rule is proposed**, so there is no walk-forward hit-rate claim to fail. The calibration numbers (T7) are a panel check, not a model.

---

## 9. Promotion criteria

| Item | To promote |
|---|---|
| In-play tax term in rung planning | ≥ 30 new fills with in-play share ≥ 0.5 on ≥ 8 dates, excess markup t ≥ 3.0 out of sample (fit frozen today). Live legs stay blocked regardless, unless Blaine directly asks for a live ticket |
| Width tie-break / `MARKUP_WIDE` | ≥ 60 new pregame fills with per-leg bid/ask; width slope t ≥ 3.0 out of sample |
| K-F4 on news games outside NBA | NHL and NFL same-team different-player ρ within ±0.03 on ≥ 40 games each |
| L0–L4 layer in the placer | Blaine's sign-off. The layer only removes or swaps legs. Shadow rows on ≥ 10 forward slates showing no lost compliant supply versus the current builder, apart from the in-play and stale-book blocks |
| Any probability adjustment | Not proposed |

---

## 10. Multiple-testing ledger (this report)

| Family | Looks |
|---|---|
| T1 markup by in-play share (classes, regression) | 8 |
| T1b fair- and size-matched in-play check (live-majority, any-live, 10–1000× split) | 3 |
| T2 dependence classes × news × two prices | 48 |
| T2 by fold | 24 |
| T3 dependence by phase | 15 |
| T5 lead, width (+ regression), steam, news bands | 18 |
| T6 markup by tag | 3 |
| **Total** | **119** |

The best non-descriptive t is 2.28 (in-play tax), then 1.55 (width). Nothing reaches 3.0. Machine-readable: `CLA-777_scripts/multiple_testing_ledger.jsonl`.

## 11. Limits

- No result for games dated Dec 27 or later was opened. The forward check of the in-play tax waits for unsealed slates.
- Ticket phase is known only from December (`ph` is unknown for October and November legs). The lead-time join covers 13 dates.
- The excess markup is relative to an in-sample fit (§8).
- T2 is NBA only. NHL tracker legs exist in other extracts but have no news class.
- Odds API steam inputs are from the `l765` mid diffs (Kalshi mids), not from sharp-book snapshots; only the newest Odds API cache per sport is on disk (CLA-646).
- The prototype was not executed.

## 12. Files

- This report.
- `CLA-777_scripts/README.md`: inputs and programs T1–T7.
- `CLA-777_scripts/t2_game_pair_sums.json`: per-game pair sums (112 games) at both prices, by class, side pair and news.
- `CLA-777_scripts/t5_ticket_live_inputs.json`: 141 tickets with excess markup, in-play count, min/median lead, mean width, steam-against and news shares.
- `CLA-777_scripts/multiple_testing_ledger.jsonl`.
- `CLA-777_scripts/cla777_live_rung_layer.py`: unexecuted shadow port of §5.

===== END PRIOR REPORT research/claude_architect/reports/cla-777_live_and_sharp_market_integration_follow_through_on_report_c.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
