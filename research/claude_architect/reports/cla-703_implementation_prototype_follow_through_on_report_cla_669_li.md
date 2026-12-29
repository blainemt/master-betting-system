# CLA-703: Implementation prototype, follow-through on CLA-669 (live and sharp-market integration of booster-leg counts), pass 2

**Worker:** Claude Architect, worker 5. **Run:** 2026-12-28, from 07:38 PT. **Mode:** research, spec and prototype only. No bets, no RFQs, no production edits, no SQLite database opened, nothing committed. Dec 27+ results stay sealed: every pass uses slates that started before Dec 27, and the real-data shadow replay uses the Dec 26 slate.
**Parent reports:** CLA-669 (`cla-669_live_and_sharp_market_integration_follow_through_on_report_c.md`) and CLA-636 before it.
**Scripts and outputs:** `research/claude_architect/reports/CLA-703_scripts/`. The `README.md` there holds every jq program verbatim.

**Runner note:** `python3 -c` needed approval and was not used. Every number below comes from inline `jq`. The prototype logic was run as jq stages (`stage_f`, `stage_t`, `stage_d`) on fixtures and on the Dec 26 slate. The Python port (`cla703_booster_count_v22.py`) and its unittest file mirror those stages, but neither has been executed (§5).

---

## 0. Verdict

**SHADOW. Nothing is promotable. Pass 2 narrows CLA-669's main finding and replaces its numeric stale haircut with a status flag. Requote-at-submit stays as process hygiene, not as a measured edge on Kalshi-eligible legs.**

1. **CLA-669's "stale count overfills by 0.19–0.27" is a player-NO-ceiling effect.** Those are the legs live Kalshi tickets already block.
   - The CLA-669 "core" budget replay picked almost only NBA and NHL player NO ceilings. Re-run on player NO legs alone, it reproduces CLA-669 to the third decimal: stale realised − predicted clean is **−0.187 (SE 0.116)** at target 0.75 and **−0.264 (SE 0.114)** at 0.60, against −0.188 and −0.265 in CLA-669.
   - On YES player props, which stand in for *PROT YES (CLA-303: the *PROT mid equals the standard mid), the stale count is **calibrated or conservative**: +0.054 (SE 0.085) at 0.75 and +0.054 (SE 0.094) at 0.60, over 17 dates. On the 96c+ *PROT-eligible subset it is +0.080 (SE 0.022, 10 dates, about 2.5 legs per ticket). Refreshing gains nothing there (L − S clean −0.06 and 0.00).
   - On NCAAB lines (Dabble only) the stale count is conservative too: +0.107 (SE 0.070) and +0.165 (SE 0.080).
2. **It also fails the chronological split.**
   - Core stale budget calibration was −0.337 (SE 0.157) in H1 (Dec 3–13, 11 dates) and **+0.047 (SE 0.136) in H2** (Dec 14–26, 7 dates) at target 0.75.
   - The stale-selected player NO shortfall against the first mid was −6.7 pp (SE 2.9) in H1 and **+1.0 pp (SE 2.2) in H2**.
   - CLA-669's memory rule "treat a stale ticket probability as overstated by about 0.2" is therefore withdrawn. It rests on one half and one class that is already blocked.
3. **A numeric morning haircut is rejected.** A walk-forward haircut (the mean of y − first mid over earlier dates' top-8 stale picks, about −6 pp per leg) overcorrects.
   - On the core budget ticket it turned −0.140 into **+0.110** (target 0.75) and was badly wrong on NBA (+0.182).
   - A half haircut fixed core at 0.75 (−0.002) but not at 0.60 (−0.102), nor on NHL.
   - A drift-only haircut (mean last − first mid) is too small to matter: −0.4c per leg.
   - **Spec change:** a ticket whose legs are not all freshly requoted shows `prob_status = STALE_NOT_EVALUATED` and no headline probability. It does not show a haircut number.
4. **A morning move-hazard veto is rejected. Hazard is kept only to order requotes.** A walk-forward per-cell hazard (the earlier-date rate of falling 2c or more, 41 cells) does predict drift: 5.1% against 10.4% realised between the lowest and middle buckets. It does not predict misses. High-hazard legs hit +1.4 pp over their first mid (SE 1.3, 534 legs), and in core +2.2 (SE 1.2). As a veto it changed no top-of-pool ticket in 9 of 10 cells.
5. **Re-ranking on a walk-forward calibration offset is rejected.** Ranking by first mid plus the cell's earlier-date offset added misses in every fixed-K cell (from +0.08 to +0.22 per ticket), and core budget calibration fell to −0.209 (SE 0.131).
6. **Requote every leg, not just the "stale-sensitive" ones.**
   - On Dabble-length slates (all three sports, one leg per game), full requote cut misses at K = 16 from 0.615 to 0.308 (SE 0.308, 13 dates). At K = 8 it cut them from 0.235 to 0.000 (SE 0.106, 17 dates; both halves negative).
   - Requoting only player NO legs recovered half or less of that: −0.118 at K = 8 and −0.077 at K = 16.
   - This is a Dabble process rule. The ticket-level gain is not significant anywhere.
7. **Quotes that never moved are not overpriced.** Legs whose first, T−3h and last mids are identical hit at or above their mid in every sport, for example NBA +1.7 pp (SE 1.4, 408 legs). No `static quote` veto.
8. **NCAAB top-of-pool lines are under-priced at both quote times and in both halves** (Dabble only). Stale picks hit +2.1 pp over the first mid (SE 0.9, 138 legs): H1 +1.9, H2 +2.4. Fresh picks hit +2.5 over the last mid (155 legs; its SE of 0.6 understates the noise near a 100% hit rate). This keeps CLA-669's "never cap a two-sided mid" and adds a shadow tag, `NCAAB_TOP_TAIL`, with no boost.
9. **Prototype v2.2** (§5) replaces CLA-669's unexecuted v2.1 with three small, testable stages that read pool rows from disk:
   - leg features and venue gates;
   - the ticket count, with the fresh/stale probability status;
   - the Dabble 16-leg fill, which never emits a slip that is not exactly 16 legs.

   All three ran as jq on fixtures and on the real Dec 26 slate.

**Dollars (illustrative, not a forecast).** On the Kalshi-eligible proxy legs, a $2.50 ticket built from stale mids has the same expected payout as one built from fresh mids, within noise: refreshing moved the clean rate by −0.06 to 0.00. So requoting buys an honest number, not dollars. The dollar effect CLA-669 reported (about $0.52 per $2.50 ticket) came from player NO ceilings in H1, and those legs are blocked on Kalshi.

---

## 1. What CLA-669 left open, and what pass 2 tests

| Open item from CLA-669 | Where in CLA-669 | Test here | Section |
|---|---|---|---|
| Core replay used NBA/NHL player props, only partly booster-eligible | Maya 1 | Same replay split by standing-rule class: *PROT YES proxy, YES props, player NO, NCAAB lines | §3.1 |
| Few dates; consistency is the evidence | Maya 2 | Chronological halves for the budget rule and for the selected-leg shortfall | §3.2 |
| Sora 1: show an honest morning probability before the requote | §9.1 | Walk-forward selection haircut (outcome-based and drift-only), as a display correction and as a sizing rule | §3.3, §3.4 |
| Which legs to requote first, and can a morning flag avoid some requotes? | §3.3 ("the few legs that move") | Walk-forward per-cell move hazard as a veto and as an ordering | §3.5 |
| Could a calibration offset re-rank the morning pool? | new | Walk-forward offset ranking (M2) | §3.6 |
| "Requote every leg" or only the risky ones (Dabble)? | §3.3, §4.4 | Dabble-length replay: full, targeted (player NO only) and exclusion policies | §3.7 |
| Stale untraded quotes as a hidden trap | Maya 5 | Static-quote calibration | §3.8 |
| Sora 2: tick-cap rents at the top of NCAAB ladders | §9.2 | Top-of-pool NCAAB legs at the first and last mid, by half | §3.9 |
| Unexecuted v2.1 prototype | §4.5 | New jq-executed v2.2 stages, fixtures, real Dec 26 replay, Python port | §5 |

Not repeated: the CLA-669 G3 lag test (DROP removed), the NCAAB DN2 tests, the news tests and the G0–G5 gate list. Those stand as written in CLA-669.

---

## 2. Data, timing and leakage controls

| Input | Rows | Window | Use |
|---|---|---|---|
| CLA-669 `q669.jsonl` | 27,844 graded tracker legs (NBA 11,603, NCAAB 14,090, NHL 2,151) | starts Dec 3–26 | First (F), T−3h (E) and last pre-tip (L) mid, width and lead; outcome `y` |
| `CLA-703_scripts/c703.jsonl` | Same rows, plus walk-forward cell features for the 5,535 legs in the band (0.85–0.97) and tight (≤ 5c) at F | Dec 3–26 | Stage C: `hz` (earlier-date DN2 rate, at least 30 earlier legs), `cy` (shrunk earlier-date mean of y − pF), `cm` (shrunk mean drift) |
| `CLA-703_scripts/t703.jsonl` | Tickets per group × date × K under S, L, M1 and M2 | same | Stage A |

- **Cells** for stage C are sport × line/prop × side × F-price band (85–90, 90–95, 95–97) × F lead (under 600, 600–1,500, over 1,500 min). That gives 41 cells; 4,069 of the 5,535 legs had at least 30 earlier legs.
- **Walk-forward.** Every feature for date d uses only legs whose slate date is earlier than d. The haircut tests also need at least 3 (budget) or 4 (fixed K) earlier dates. The outcome is used only as a label and in earlier-date estimates.
- **Policies.**
  - S: pick on the first mid.
  - L: pick on the last pre-tip mid.
  - M1: S minus legs with `hz` ≥ 0.10.
  - M2: rank by pF + `cy`.
  - H (Dabble): requote player NO legs only.
  - X (Dabble): drop player NO legs.
- **Ticket construction** is unchanged from CLA-669: one leg per game, the safest leg in the policy band, the top K games or the budget rule (add while ∏p ≥ target). Standard errors are clustered by date for tickets and by game or date for legs, as labelled.
- **Class definitions** (stage-F rules applied to the panel):
  - "Player NO" is any NBA or NHL prop NO leg (KXNBAREB, KXNBA3PT, KXNBAAST, KXNBAPTS, KXNHLPTS).
  - "YES prop" is an NBA prop YES leg. The panel has no NHL YES props in the band, and no `*PROT` series.
  - "*PROT proxy" is a YES prop at 0.96–0.99.
  - NCAAB lines are KXNCAAMB spread, total and game legs.
- **Sports.** As in CLA-669, only NBA, NHL and NCAAB have tracker quote paths in December. Nothing here covers NFL, NCAAF or MLB. No other sport is used.

---

## 3. Results

### 3.1 Where the stale overfill lives: the replay split by standing-rule class (`e703_eligible.tsv`)

**Budget rule** (add the safest leg from a new game while ∏p ≥ target). "Cal" is the mean realised clean minus predicted clean per ticket.

| Class (venue status) | Target | Dates | Legs S / L | Stale cal (SE) | Fresh cal (SE) | L − S clean (SE) |
|---|---|---|---|---|---|---|
| *PROT YES proxy, 0.96–0.99 (Kalshi-eligible) | 0.75 | 10 | 2.5 / 3.1 | +0.080 (0.022) | +0.098 (0.024) | 0.000 |
| same | 0.60 | 10 | 2.5 / 3.3 | +0.080 (0.022) | +0.104 (0.028) | 0.000 |
| YES props, 0.85–0.97 (proxy, ignores the 96c floor) | 0.75 | 17 | 3.59 / 3.94 | +0.054 (0.085) | −0.019 (0.098) | −0.059 (0.059) |
| same | 0.60 | 17 | 4.71 / 4.94 | +0.054 (0.094) | +0.022 (0.105) | 0.000 (0.086) |
| NCAAB lines (Dabble only) | 0.75 | 20 | 6.4 / 8.5 | +0.107 (0.070) | +0.187 (0.050) | +0.050 (0.088) |
| same | 0.60 | 20 | 9.55 / 14.0 | +0.165 (0.080) | +0.119 (0.098) | −0.100 (0.143) |
| **Player NO ceilings** (blocked on Kalshi; Dabble "less") | 0.75 | 18 | 5.83 / 5.78 | **−0.187 (0.116)** | −0.019 (0.101) | +0.167 (0.146) |
| same | 0.60 | 18 | 8.11 / 8.28 | **−0.264 (0.114)** | −0.091 (0.118) | +0.167 (0.090) |

**Fixed K** (misses per ticket, predicted in brackets):

| Class | K | Dates | S miss (pred) | L miss (pred) | ΔL − S (SE) |
|---|---|---|---|---|---|
| YES props | 3 | 11 | .182 (.139) | .091 (.115) | −0.091 (0.091) |
| YES props | 5 | 7 | .286 (.253) | .143 (.209) | −0.143 (0.143) |
| YES props | 8 | 5 | .000 (.377) | .000 (.340) | 0 |
| NCAAB lines | 5 | 16 | .125 (.168) | .000 (.151) | −0.125 (0.085) |
| NCAAB lines | 8 | 15 | .200 (.334) | .000 (.240) | −0.200 (0.107) |
| Player NO | 3 | 16 | .250 (.108) | .188 (.107) | −0.063 (0.111) |
| Player NO | 5 | 13 | .231 (.180) | .077 (.182) | −0.154 (0.154) |
| Player NO | 8 | 11 | .545 (.315) | .364 (.316) | −0.182 (0.226) |

Reading:
- The player NO rows reproduce CLA-669's "core" rows almost exactly. The core budget build was effectively a player NO build: on the budget rule, the `core` and `core_pno` runs in §3.2 agree to the third decimal in every cell.
- Every Kalshi-eligible proxy row has a stale calibration of zero or above. Refreshing does not add clean tickets there (−0.06, 0.00 and 0.00).
- The fixed-K direction (L below S) survives on YES props and NCAAB lines at small K. No cell reaches |t| of 2, and the YES cells have 5 to 11 dates.
- **Consequence for the spec:** the CLA-669 claim that a stale count overstates the ticket probability by 0.19–0.27 must not be applied to *PROT YES anchors or team-level boosters. It applies at most to Dabble "less" picks on player props (§3.7).

### 3.2 Chronological halves

**Budget calibration by half** (H1 = Dec 3–13, H2 = Dec 14–26). Each cell gives the realised − predicted clean (SE).

| Class | Target | H1 dates | H1 stale | H1 fresh | H2 dates | H2 stale | H2 fresh |
|---|---|---|---|---|---|---|---|
| core (NBA+NHL, all classes) | 0.75 | 11 | **−0.337 (0.157)** | −0.065 (0.144) | 7 | **+0.047 (0.136)** | +0.050 (0.138) |
| core | 0.60 | 11 | **−0.421 (0.141)** | −0.236 (0.163) | 7 | −0.019 (0.160) | +0.134 (0.135) |
| player NO only | 0.75 | 11 | −0.337 (0.157) | −0.064 (0.144) | 7 | +0.048 (0.136) | +0.053 (0.138) |
| player NO only | 0.60 | 11 | −0.421 (0.141) | −0.235 (0.163) | 7 | −0.017 (0.160) | +0.134 (0.132) |
| YES props | 0.75 | 10 | +0.185 (0.020) | +0.044 (0.105) | 7 | −0.133 (0.190) | −0.110 (0.189) |
| YES props | 0.60 | 10 | +0.125 (0.089) | +0.085 (0.114) | 7 | −0.047 (0.194) | −0.066 (0.203) |

**Selected-leg shortfall by half.** These are the top 8 picks per date in each class, one per game. The value is the hit rate minus the policy mid in pp (SE clustered by date).

| Class | Stale picks: y − pF, all | H1 | H2 | Fresh picks: y − pL, all | H1 | H2 |
|---|---|---|---|---|---|---|
| Player NO | −3.8 (2.1), 113 legs | **−6.7 (2.9)**, 71 | **+1.0 (2.2)**, 42 | −1.1 (1.7), 113 | −2.5 (2.4) | +1.2 (2.2) |
| YES props | +1.8 (1.9), 76 | +4.1 (1.9) | −0.9 (3.5) | +0.8 (2.2), 77 | +2.5 (2.5) | −1.3 (3.8) |
| NCAAB lines | **+2.1 (0.9)**, 138 | +1.9 (1.3) | +2.4 (1.1) | +2.5 (0.6)*, 155 | +1.9 (1.1) | +3.3 (0.2)* |

\* Near a 100% hit rate the date-clustered SE collapses (almost every leg hits), so these SEs understate the noise.

- The stale overfill is an H1 phenomenon. In H2 the stale and fresh counts are both calibrated, within one SE.
- So, of the CLA-669 conclusions, only the *direction* of "fresh beats stale" survives on core legs, and it is weak (§3.1). The *size* (0.19–0.27) does not.

### 3.3 Decomposing the stale shortfall: drift or residual?

Top-8 stale picks per date (budget pool, one leg per game):

| Group | Legs | y − pF | pL − pF (drift) | y − pL (residual) | SE (date) |
|---|---|---|---|---|---|
| core | 113 | −3.81 | −0.40 | −3.41 | 2.12 |
| NBA | 76 | −2.01 | −0.20 | −1.80 | 2.45 |
| NHL | 80 | −4.93 | −0.62 | −4.30 | 3.50 |
| NCAAB | 138 | +2.09 | +0.31 | +1.78 | 0.88 |

By series inside the core top-8 stale picks:

| Series × side | Legs | pF | y − pF |
|---|---|---|---|
| KXNHLPTS NO | 39 | .941 | −6.9 |
| KXNBAREB NO | 34 | .968 | −5.6 |
| KXNBA3PT NO | 11 | .967 | −5.8 |
| KXNBAAST NO | 18 | .968 | +3.2 |
| KXNBAPTS NO | 7 | .968 | +3.2 |
| YES props (all series) | 4 | .967 | +3.2 |

- **Price drift explains only 0.4c of the 3.8 pp shortfall.** The stale picks also hit 3.4 pp under their *own last mid*, while the fresh picks sit at −1.1 against theirs.
- So the gap is a **selection** effect (which leg the morning rank chooses), not a pricing effect. The same 113 stale-picked legs have Brier .0742 at pF and .0735 at pL. The fresh-picked set has Brier **.0503** (table below).
- This is why a morning *haircut* cannot fix it (§3.4): the problem is which legs are chosen, not the number shown for them.

**Hit rate and Brier of the selected legs** (top 8 per date):

| Class | Stale picks n | Hit | Mean pF | Brier at pF | Brier at pL (same legs) | Fresh picks n | Hit | Mean pL | Brier at pL |
|---|---|---|---|---|---|---|---|---|---|
| Player NO | 113 | .920 | .958 | .0742 | .0735 | 113 | .947 | .958 | **.0503** |
| YES props | 76 | .961 | .943 | .0380 | .0384 | 77 | .961 | .953 | .0366 |
| NCAAB lines | 138 | .978 | .957 | .0205 | .0206 | 155 | .994 | .969 | .0070 |

### 3.4 Walk-forward haircut: display correction and sizing rule (Sora 1)

There are two estimates, each computed per date from earlier dates' top-8 stale picks in the same group (at least 3 earlier dates) and capped at 0:
- `h` = mean(y − pF), outcome-based;
- `hm` = mean(pL − pF), drift only and outcome-free.

The mean `h` was −0.064 for core, −0.054 for NBA and −0.067 for NHL. For NCAAB, `h` is positive, so the cap made it 0.

**As a display correction on the same stale budget ticket** (`DISP`). Each cell is the realised − predicted clean (SE), with the ticket Brier in brackets.

| Group | Target | Dates | Raw ∏pF | ∏(pF + h) | ∏(pF + h/2) | ∏(pF + hm) |
|---|---|---|---|---|---|---|
| core | 0.75 | 15 | −0.140 (0.124) [.235] | +0.110 (0.129) [.246] | **−0.002 (0.127) [.225]** | −0.117 (0.124) [.229] |
| core | 0.60 | 15 | −0.255 (0.123) [.278] | **+0.009 (0.126) [.222]** | −0.102 (0.125) [.229] | −0.228 (0.123) [.265] |
| NBA | 0.75 | 14 | **+0.006 (0.096) [.121]** | +0.182 (0.123) [.229] | +0.109 (0.112) [.175] | +0.016 (0.097) [.122] |
| NBA | 0.60 | 14 | **−0.034 (0.109) [.156]** | +0.148 (0.136) [.262] | +0.074 (0.126) [.211] | −0.023 (0.110) [.158] |
| NHL | 0.75 | 11 | −0.249 (0.151) [.291] | **−0.059 (0.164) [.274]** | −0.147 (0.158) [.272] | −0.228 (0.151) [.281] |
| NHL | 0.60 | 11 | −0.177 (0.151) [.258] | +0.029 (0.166) [.278] | −0.063 (0.160) [.259] | −0.153 (0.151) [.251] |

- No single haircut wins across groups and targets. The full `h` wrecks NBA, where the raw stale number was already calibrated. The half haircut fixes core at 0.75 only.
- The drift-only haircut is close to the raw number everywhere, because drift is small (§3.3).
- Because the shortfall is concentrated in H1 (§3.2), any haircut fitted on H1 overcorrects H2.

**As a sizing rule** (build the budget on pF + h). For core at 0.75, the count fell from 5.87 to 2.33 legs, the clean rate rose from .667 to .933, and calibration became over-conservative at +0.137 (SE 0.072). The clean rate rises only because the ticket has fewer legs, and so a smaller payout. That is not a like-for-like gain.

**Decision:** no numeric haircut in v2.2. A ticket that is not fully requoted carries `prob_status = STALE_NOT_EVALUATED`. The stale product is still logged, as `predicted_clean_stale`, for the audit only. The only number shown to Blaine as the ticket probability is ∏`p_fresh` from the submit requote.

### 3.5 Morning move hazard (walk-forward), as a veto and as an ordering

`hz` is the earlier-date share of legs in the same cell whose mid fell 2c or more between F and L (§2). Legs are pooled over the in-band tight-at-F set with at least 30 earlier legs in the cell. SE clustered by game.

| `hz` bucket | Legs | Mean `hz` | Realised DN2 | y − pF (SE) | y − pL (SE) |
|---|---|---|---|---|---|
| under 0.07 | 1,617 | .043 | **.051** | +0.3 (0.6) | +0.3 (0.6) |
| 0.07–0.15 | 1,918 | .110 | **.104** | −0.1 (0.8) | −0.2 (0.8) |
| 0.15 or more | 534 | .168 | .096 | +1.4 (1.3) | +1.4 (1.2) |
| core only, 0.15 or more | 502 | | .094 | +2.2 (1.2) | |

- The hazard sorts *which legs will move* (5.1% against about 10%). It does not sort *which legs will miss*. High-hazard legs hit slightly over both mids.
- **As a veto (M1)** it changed the top-of-pool ticket in 1 of 10 fixed-K cells (NCAAB K = 16: −0.2 misses, SE 0.2, 5 dates). It is rejected as a veto.
- **Kept as `requote_priority`:** under time pressure (for example the NHL 2:30 PM window), requote legs in descending `hz` order. Legs in the 0.07+ buckets move about twice as often as those under 0.07 (§3.5 table), so this order should reach movers sooner. That is not measured as a queue replay; §7 item 5 sets a forward check. There is no claim of edge. It only orders work the spec already requires.

### 3.6 Walk-forward calibration-offset ranking (M2): rejected

Ranking by pF + `cy`, where `cy` is the shrunk earlier-date mean of y − pF in the leg's cell (prior n + 50), added misses in **every** fixed-K cell with at least 5 walk-forward dates:
- core K = 3: +0.083 (SE 0.083); K = 5: +0.222 (SE 0.147);
- NBA K = 3: +0.143 (SE 0.143);
- NCAAB K = 5, 8, 12 and 16: +0.083, +0.091, +0.167 and +0.200.

On the core budget rule at 0.75, the clean rate fell from .667 to .600 and calibration to −0.209 (SE 0.131). At leg level, the positive-offset cells hit +1.4 pp over pF against −0.4 for the negative ones (1,338 and 895 legs), but that small sort does not survive ticket selection. Rejected; it is not in v2.2.

### 3.7 Dabble-length replay: full requote, targeted requote, or exclusion (`d703_dabble.tsv`)

All three sports, one leg per game, top K games. The policies are:
- S: first mid;
- L: requote every leg;
- H: requote only player NO legs;
- X: drop player NO legs and keep the first mids.

| K | Dates | Miss S | Miss L | Miss H | Miss X | Pred S / L / H / X | ΔL − S (SE) | ΔH − S (SE) | ΔX − S (SE) | H1 / H2 ΔL − S |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 | 17 | .235 | **.000** | .118 | .118 | .276 / .241 / .279 / .298 | **−0.235 (0.106)** | −0.118 (0.081) | −0.118 (0.118) | −0.222 / −0.250 |
| 12 | 14 | .214 | .286 | .214 | .214 | .398 / .363 / .401 / .448 | +0.071 (0.165) | 0.000 (0.105) | 0.000 (0.148) | 0.000 / +0.167 |
| 16 | 13 | .615 | **.308** | .538 | .385 | .597 / .486 / .597 / .706 | −0.308 (0.308) | −0.077 (0.137) | −0.231 (0.122) | −0.500 / 0.000 |

- Full requote is the best or tied policy at K = 8 and 16. Requoting only player NO legs leaves at least half of that gain behind, so the spec keeps **requote every leg**, as in CLA-669. On Dabble, Blaine places 16 legs by hand, so a full requote costs only a minute.
- Dropping player NO picks (X) is conservative: its predicted misses (.706 at K = 16) exceed its realised misses (.385), because the remaining legs are mostly under-priced NCAAB lines (§3.9).
- K = 8 is the only cell with |t| above 2 (2.2), and both its halves are negative. With about 120 looks this is not significant (§7).

### 3.8 Static quotes are not a trap

Legs in the band and tight at L. "Static" means pF = pE = pL. Each cell gives hit − pL in pp (SE by game).

| Sport | Moved: legs, hit − pL | Static: legs, hit − pL | Static H1 / H2 |
|---|---|---|---|
| NBA | 4,665, +0.4 (0.4) | 408, **+1.7 (1.4)** | +2.3 / +1.2 |
| NCAAB | 6,302, 0.0 (0.5) | 264, +1.6 (1.7) | +4.8 / +0.4 |
| NHL | 895, +0.6 (1.3) | 82, +3.1 (2.2) | +5.6 / −1.8 |
| NBA, 93c+ | 1,209, −0.3 (0.7) | 141, 0.0 (1.7) | |

An untraded quote is, if anything, slightly conservative. No veto is proposed.

### 3.9 NCAAB top-of-pool tails (Sora 2 from CLA-669, Dabble only)

The NCAAB rows of §3.2 and §3.3 are the cleanest signal in this brief:
- Top-8 stale picks hit +2.1 pp over pF (SE 0.9), positive in both halves (+1.9 and +2.4).
- Top-8 fresh picks hit 99.4% against a 96.9 mean mid (155 legs).
- Their Brier is .0070, against .0205 for the stale picks.

This agrees with CLA-669 §3.1b (95–97c NCAAB mids +1.3 pp, z 3.3). Kalshi tickets exclude NCAAB, so this is Dabble-only evidence. v2.2 tags such legs `NCAAB_TOP_TAIL` (NCAAB line or total with `p_fresh` ≥ 0.95) for a single-contract paper test. It does **not** raise their probability.

---

## 4. Specification changes: Booster Count v2.2 (against CLA-669 v2.1)

CLA-669 §4.1–§4.4 stand except where listed.

| Item | v2.1 | v2.2 | Evidence |
|---|---|---|---|
| Ticket probability shown | ∏`p_fresh`; stale logged | ∏`p_fresh` **only when every candidate leg is FRESH**; otherwise `prob_status = STALE_NOT_EVALUATED` and no headline number | §3.4: no haircut is stable |
| Stale-overfill claim | "stale overstates by about 0.2" | Withdrawn for Kalshi-eligible legs; "player NO, H1 only" | §3.1, §3.2 |
| `leg_class` | implicit | `prot_yes`, `unprot_yes_prop`, `player_no`, `team_line`, `tail_total`, `unknown` from series and side; `unknown` blocks on both venues | §3.1; standing rules |
| Kalshi block reasons | G0 list | Ordered array: `SPORT`, `NCAAB`, `CLASS_UNKNOWN`, `UNPROT_YES_PROP`, `PLAYER_NO_CEILING`, `EVENT_MISSING`, `PROT_FLOOR_96` | standing rules; CLA-276/296 |
| Dabble block reasons | none | `SPORT`, `EVENT_MISSING`, `CLASS_UNKNOWN` | core 6 only |
| `requote_status` | REQUOTE gate | `FRESH` (age ≤ 60 s and width ≤ 5c) / `STALE` / `MISSING`; any non-FRESH → `REQUOTE`, never counted | CLA-669 §3.1 |
| `requote_priority` | none | Walk-forward cell `hz`, default 0.0865 (the pooled DN2 rate); orders the requote queue only | §3.5 |
| `STALE_SENSITIVE` tag | none | Every `player_no` leg (Dabble "less" picks) | §3.1, §3.3 |
| `NCAAB_TOP_TAIL` tag | none | NCAAB line or total, `p_fresh` ≥ 0.95; shadow, no boost | §3.9 |
| `FIRST_QUOTE_WIDE` tag | implicit | `k_width_first` > 5c; that leg's first mid is never used for ranking or for `predicted_clean_stale` comparisons | CLA-669 §3.1 robustness |
| Hazard veto, offset re-rank, numeric haircut | not in v2.1 | Tested and rejected | §3.4–§3.6 |
| Dabble fill | refill to 16 | Exactly 16 distinct events, or `status = SHORT` and **no slip** | standing rule |

### 4.1 Per-leg decision (stage F)

```
core6     = sport in {nba, nfl, nhl, ncaab, cbb, ncaam, ncaamb, ncaaf, mlb}
is_ncaab  = sport in {ncaab, cbb, ncaam, ncaamb} or ticker startswith "KXNCAAMB"
leg_class = series~TOTAL -> tail_total; series~SPREAD|GAME -> team_line;
            side yes -> (series endswith PROT or is_prot) ? prot_yes : unprot_yes_prop;
            side no -> player_no; no series -> unknown
requote   = MISSING if k_mid_now null; STALE if age null or > 60 s or width null or > 5c; else FRESH
p_fresh   = k_mid_now if FRESH else null            (never capped: two-sided mid)
floor_eff = max(requested floor or 0, 0.85)
band_ok   = boosters: floor_eff <= p_fresh <= 0.97; prot_yes: max(floor_eff, 0.96) <= p_fresh <= 0.99
decision  = BLOCK if the venue's block list is non-empty
          ; REQUOTE if requote != FRESH
          ; DROP_SHADOW_DN2 if venue dabble and NCAAB_DN2
          ; DROP_BAND if not band_ok
          ; KEEP
```

### 4.2 Ticket count (stage T) and Dabble fill (stage D)

```
stage T: raise PROTECTED_PICKS_REQUIRED unless ticket_meta.protected_picks is true
         KEEP legs sorted by (p_fresh desc, ticker); first leg per event only
         add while running product * p_fresh >= target (target default 0.75)
         predicted_clean_fresh = product(p_fresh); predicted_clean_stale = product(k_mid_first) (null if any missing)
         prob_status = FRESH if no non-BLOCK leg is waiting on a requote, else STALE_NOT_EVALUATED
         requote_order = REQUOTE legs sorted by requote_priority desc
stage D: KEEP legs, best p_fresh per event, sorted desc, take 16
         status OK only if exactly 16; else SHORT with legs = [] (never a 15- or 17-leg slip)
```

### 4.3 Timing (Pacific time)

The CLA-669 §4.4 timing stands, with one change: the morning build records `k_mid_first` and `requote_priority` but shows **no ticket probability**. The first number Blaine sees is ∏`p_fresh` at the injury-window requote (NHL about 2:30 PM, NBA T−90 to T−30 min).

---

## 5. Prototype v2.2

There are three stage programs, saved as `.jq` files and run inline. A stdlib Python port mirrors them.

| File | Lines | Executed here? | What it does |
|---|---|---|---|
| `stage_f_leg_features.jq` | 1 | yes, on fixtures and on the Dec 26 slate | §4.1 per-leg features, block lists, tags, decision |
| `stage_t_ticket_count.jq` | 3 | yes, on 4 ticket fixtures | §4.2 Protected Picks check, one leg per event, budget count, fresh/stale status, requote order |
| `stage_d_dabble16.jq` | 3 | yes, on 2 fixtures and the Dec 26 slate | §4.2 exactly 16 legs or SHORT |
| `cla703_booster_count_v22.py` | 334 | **no** (python3 needs approval) | Port of F, T, D; CLI `--legs FILE --venue`, `--ticket FILE`, `--dabble FILE`; `shadow_rows()` writer |
| `test_cla703_v22.py` | 153 | **no** | unittest: loads the fixtures and asserts each field equals the jq output (floats to 1e-9) |

### 5.1 Unit-test examples (fixtures run through jq; the expected files are the oracle for the Python tests)

**32 leg fixtures** (`fixtures_legs.jsonl` → `expected_leg_features.jsonl`). Every one gave the intended decision. Selected cases:

| Fixture | Venue | Class | Decision | Reason or tag |
|---|---|---|---|---|
| KXNCAAMBSPREAD … DUKE7 | kalshi | team_line | BLOCK | `NCAAB` |
| KXNCAAMBGAME with an odd sport label | kalshi | team_line | BLOCK | `SPORT`, `NCAAB` (ticker prefix catches it) |
| KXNBAPTS YES, no *PROT | kalshi | unprot_yes_prop | BLOCK | `UNPROT_YES_PROP` |
| KXNBAPTSPROT YES at 0.95 | kalshi | prot_yes | BLOCK | `PROT_FLOOR_96` |
| KXNBAPTSPROT YES at exactly 0.96 | kalshi | prot_yes | KEEP | |
| KXNBAREB NO (rebound ceiling) | kalshi | player_no | BLOCK | `PLAYER_NO_CEILING` |
| same leg | dabble | player_no | KEEP | `STALE_SENSITIVE` |
| KXNHLTOTAL NO Over 9.5, fresh | kalshi | tail_total | KEEP | |
| KXNHLTOTAL, requote 120 s old / width 6c / no current mid | kalshi | tail_total | REQUOTE (×3) | |
| KXNHLTOTAL, no event code | kalshi | tail_total | BLOCK | `EVENT_MISSING` |
| KXEPLTOTAL (soccer) | kalshi and dabble | tail_total | BLOCK | `SPORT` on both venues |
| NCAAB spread, mid down exactly 2c | dabble | team_line | DROP_SHADOW_DN2 | `NCAAB_DN2` |
| NCAAB total at 0.95+ | dabble | tail_total | KEEP | `NCAAB_TOP_TAIL` |
| NHL total, floor override 0.90, mid 0.89 | kalshi | tail_total | DROP_BAND | |
| NBA spread, wide first quote | kalshi | team_line | KEEP | `FIRST_QUOTE_WIDE` |
| KXUNKNOWN series | kalshi | unknown | BLOCK | `CLASS_UNKNOWN` |
| NCAAB total, venue missing | (null) | tail_total | BLOCK | a missing venue is treated as Kalshi |

**4 ticket fixtures** (`expected_tickets.jsonl`):
- `protected_picks: false` raises `PROTECTED_PICKS_REQUIRED`.
- A fresh four-leg ticket gives fresh 0.7713 against stale 0.7717, with status `FRESH`.
- A ticket with two pending legs gives `STALE_NOT_EVALUATED`, with `requote_order` sorted by hazard.
- A duplicate event keeps only the higher leg. A missing first mid makes `predicted_clean_stale` null.

**2 Dabble fixtures:** 18 events available gives `OK` with exactly 16 legs; 15 available gives `SHORT` and an empty slip.

### 5.2 Real-data shadow replay: the Dec 26 slate (Dabble venue, last pre-tip mid as "now")

- **Input:** 1,206 tracker legs on 19 events, mapped to stage-F input with `requote_age_s = 0` and `replay: true`. Dec 26 has no NCAAB games on the tracker.
- **Decisions:**
  - Player NO: 423 KEEP, 438 DROP_BAND, 12 REQUOTE (last width over 5c).
  - YES props: 133 KEEP, 195 DROP_BAND, 5 REQUOTE.
  - 204 legs are tagged `FIRST_QUOTE_WIDE`.
- **Slip:** `OK`, 16 legs from 19 available events (14 player NO, 2 YES props). Predicted clean 0.548 and expected misses 0.59. Realised misses 0. That is one slate, not evidence.
- **Kalshi venue:** the same rows keep **nothing**, because every panel leg is an unprotected YES prop or a player NO. This is the §3.1 point seen from the gate: the tracker panel contains no Kalshi-eligible core legs.

### 5.3 Stage defects and open items found while packaging (for v2.3)

1. **Fixed in the stage:** Dabble YES props had no band in my draft spec, so they would always drop. They now use the 0.85–0.97 booster band.
2. **Deliberate:** `NCAAB_DN2` fires only when the first quote was tight, following CLA-669's definition of `k_mid_first`.
3. **Floating point:** an exact 2c drop computes as −0.01999…, so `d_kal_day` is rounded to 1e-6. Mids are not rounded, so the 0.96 and 0.97 edges can flip by one ulp. Round mids to 1e-6 upstream.
4. **jq `//` treats false as missing.** `is_prot` is compared with `== true`. A missing venue is treated as Kalshi (the stricter venue). A missing side gives `unknown`, which BLOCKs.
5. **Series matching by substring** (`TOTAL`, `SPREAD|GAME`) could misclassify a player series whose name contains those words. Replace it with an explicit series allow-list.
6. A `KXNCAAMB` ticker with a non-core sport label BLOCKs on Dabble as `SPORT`. That is fail-closed, but the label should be fixed upstream.
7. **Stage T has no ask input,** so CLA-669's drag skip (e < −0.14) and BOOST tie-break are not applied. Add `ask_now` to the leg row.
8. **Anchors and boosters share one budget and one-leg-per-event.** A lower-priced *PROT anchor can be crowded out, and a same-game *PROT anchor plus a booster is impossible. v2.3 should count anchors first, then apply one booster per event, distinct from the anchor's player.
9. Venue mismatches are counted (`n_venue_mismatch`), not raised. Raising would be safer.
10. `predicted_clean_stale` uses first mids even when the first quote was wide. The audit should skip `FIRST_QUOTE_WIDE` legs there.
11. `5 >= null` is true in jq, so every comparison is guarded against nulls.
12. The port sorts a null ticker as "" where jq sorts it first. KEEP legs always carry tickers, so outputs agree.
13. **Mine:** under `STALE_NOT_EVALUATED`, stage T still returns a numeric `predicted_clean_fresh` over the KEEP legs. Consumers must display it only when `prob_status == "FRESH"`. v2.3 should null it otherwise.

**To run the port** on a box that allows Python:
```
python3 -m unittest research/claude_architect/reports/CLA-703_scripts/test_cla703_v22.py
python3 research/claude_architect/reports/CLA-703_scripts/cla703_booster_count_v22.py --legs research/claude_architect/reports/CLA-703_scripts/fixtures_legs.jsonl
```

The port supersedes CLA-669's `cla669_booster_count_v21.py` for the leg, ticket and Dabble stages. The v2.1 G2 (news freeze) and G4 (live) gates are not re-implemented in v2.2. Keep them from v2.1 once v2.1 has run.

---

## 6. Shadow output schemas

Three line types, one file per placement attempt, proposed under `research/claude_architect/reports/CLA-703_scripts/shadow/`. Nothing is wired. The parlay builder reads `ticket_count`. The Dabble 16-leg builder reads `dabble16`. The pre-bet audit reads all three and checks that `prob_status == "FRESH"` before a ticket probability is quoted.

**`cla703.leg_features.v22`** (one per candidate leg):

```json
{
  "schema": "cla703.leg_features.v22",
  "ticker": "KXNHLTOTAL-26DEC29AAABBB-10", "sport": "nhl", "series": "KXNHLTOTAL", "side": "no",
  "event": "26DEC29AAABBB", "venue": "kalshi", "is_prot": null,
  "k_mid_first": 0.915, "k_width_first": 2, "k_mid_now": 0.905, "k_width_now": 2, "requote_age_s": 35,
  "floor": null, "move_hazard": 0.06,
  "core6": true, "is_ncaab": false, "leg_class": "tail_total",
  "requote_status": "FRESH", "p_fresh": 0.905, "d_kal_day": -0.01, "first_tight": true,
  "floor_eff": 0.85, "band_ok": true,
  "kalshi_block": [], "dabble_block": [],
  "tags": [], "decision": "KEEP", "requote_priority": 0.06
}
```

**`cla703.ticket_count.v22`** (one per ticket attempt):

```json
{
  "schema": "cla703.ticket_count.v22", "slate_date": "2026-12-29", "wave": "D29a", "venue": "kalshi",
  "protected_picks": true, "target": 0.75,
  "n_legs": 3, "legs": ["...", "...", "..."],
  "predicted_clean_fresh": 0.771, "predicted_clean_stale": 0.79, "expected_misses_fresh": 0.25,
  "prob_status": "FRESH", "n_requote_pending": 0, "requote_order": []
}
```

**`cla703.dabble16.v22`** (one per Dabble build):

```json
{
  "schema": "cla703.dabble16.v22", "slate_date": "2026-12-29", "status": "OK",
  "legs": ["16 tickers"], "n_available": 18, "predicted_clean": 0.41, "expected_misses": 0.86
}
```

**Post-settlement fields** (appended by the post-mortem; CLA-669 §6 tags unchanged): `outcome`, `k_mid_last_pregame`, and `post.tag` (`STEAM_IGNORED`, `NCAAB_DN2`, `STEAM_AFTER`, `NEWS`, `LIVE_STATE` or `VARIANCE`). New post-mortem fields:
- `stale_vs_fresh_pick`: whether the leg would also have been chosen on the first mid;
- `was_stale_sensitive`.

---

## 7. Promotion criteria and multiple testing

Promotion needs Blaine's explicit approval after he has seen the forward results. CLA-669 §7 stands, with these changes:

1. **Class-specific forward tests.** The fresh-versus-stale test must be reported separately for *PROT YES anchors, team-level tail-total and spread boosters (core sports), and Dabble player "less" picks. A pooled result does not count. Pass 2 shows that pooling hid a single-class effect.
2. **Both forward halves.** The sign must agree in both halves of the forward window, *and* the effect in the later half alone must be at least half its full-window size. The CLA-669 effect fails this in-sample (H2 +0.047 against −0.337).
3. **`prob_status`.** On 30 or more forward slates, every ticket probability shown to Blaine must come from a FRESH requote, and |realised − ∏`p_fresh`| ≤ 0.05 per ticket at target 0.60–0.75, per class.
4. **`NCAAB_TOP_TAIL`.** Run a single-contract paper test first: at least 300 forward legs on Dabble-eligible slates, with hit − mid ≥ +1.0 pp and t ≥ 3.0. It may never raise a Kalshi leg's probability, because NCAAB is excluded there.
5. **`requote_priority`.** No promotion is needed, because it only orders requotes. Forward-log the share of 2c+ movers found in the first half of the queue. Target ≥ 60%; random order gives 50%.
6. **Rejected items stay rejected** unless a new hypothesis is logged: the numeric haircut, the hazard veto, offset re-ranking, the static-quote veto and the targeted requote.

**Ledger** (`CLA-703_scripts/ledger_entry_cla703.json`): about 120 looks across 11 programs; none is promoted. The largest |z| values:

| Cell | z | Why it does not qualify |
|---|---|---|
| NCAAB fresh top-8 picks, y − pL | about 4 | SE collapses near a 100% hit rate; NCAAB; descriptive |
| *PROT proxy stale budget calibration +0.080 | 3.6 | 10 dates, about 2.5 legs; ceiling-compressed SE; descriptive |
| Core H1 stale budget calibration at 0.60, −0.421 | 3.0 | H1 only; H2 −0.019 |
| NCAAB stale top-8 picks, y − pF +2.1 | 2.4 | Below 3 |
| Dabble K = 8, ΔL − S −0.235 | 2.2 | Below 3 |

A Bonferroni bar for 120 looks is about |z| ≥ 3.5. The two cells above it are calibration descriptions with compressed SEs, not rules.

---

## 8. Maya (red-team) review

1. **The *PROT proxy is a proxy.** The tracker panel has no `*PROT` series. CLA-303 found *PROT mids equal standard mids, but *PROT legs settle differently (protection on a void or scratch). Their realised hit rate may differ from the unprotected YES prop's. The +0.08 stale calibration therefore needs real *PROT forward rows before it means anything for anchors.
2. **The player NO split is post hoc.** I looked at the series breakdown (§3.3) before defining the class split (§3.1), so the class split is a hypothesis generated in-sample. The chronological split (§3.2) is the honest test, and it says the effect faded in H2. Both readings point the same way: do not carry a 0.2 haircut.
3. **The H2 sample is small.** Seven core dates in H2 cannot rule out an effect of −0.1. "Withdrawn" means "not supported", not "proved zero".
4. **Walk-forward with three or four earlier dates is noisy.** The `h` estimates are dominated by H1. A longer history might give a stable haircut, but this panel cannot show it.
5. **The selection effect is real but not exploitable here.** Fresh-picked player NO legs have Brier .050 against .074 for stale picks (§3.3). That is a leg-choice gain that requoting captures automatically. It is not a new feature to build.
6. **NCAAB is the only class with a both-halves signal, and it is off Kalshi.** Every Kalshi-relevant conclusion in this report is a null or a withdrawal.
7. **The Python port is unexecuted.** The jq stages are the executed reference. Until the port passes its unittest on a box that allows Python, the port is a spec, not a monitor.

---

## 9. Sora (open exploration): three contrarian hypotheses

These are for `research/dreamer/CONTRARIAN_BACKLOG.md`. This worker writes only its report.

1. **Regime switch in the player NO market around Dec 13.** The stale-selection shortfall went from −6.7 pp to +1.0 pp between halves. Either the market makers repriced the top rungs of rebound, threes and NHL points ladders mid-month, or H1 had a run of high-variance slates. Test: per-date top-rung (95c+) calibration for KXNBAREB/KXNBA3PT/KXNHLPTS NO, with a CUSUM change-point on y − pL. If a change-point exists, look for a matching change in quote width or depth. That would be a market-maker adaptation (the EE² axis 4).
2. **Top-of-ladder selection as an order statistic.** Picking the maximum pF among about 30 rungs per game selects the most over-quoted rung (§3.3). The size of the curse should scale with the number of rungs in the game's pool and with the within-game dispersion of quotes. Test: regress y − pF of the selected leg on log(number of in-band legs in that game), walk-forward. If it fits, a "pool-depth penalty" belongs in morning Dabble ranking. Unlike the haircut, it would change the choice, not just the display.
3. **The NCAAB tick cap as a free option for Dabble.** NCAAB top-of-pool mids are under-priced in both halves. Dabble pays a fixed multiplier per leg regardless of the true probability, so the most mispriced-safe legs are the best Dabble fillers. Test (Dabble only): fill slips first with `NCAAB_TOP_TAIL` legs on distinct games, then core legs, and compare realised 16-leg miss counts against the fresh ranking on the same slates.

---

## 10. Devon: build list (proposals for Blaine; nothing is wired)

| # | Item | File (proposal) | Size |
|---|---|---|---|
| D1 | Show no ticket probability until every leg has a FRESH requote; log `predicted_clean_stale` for audit only | placer summary, pre-bet audit | small |
| D2 | Emit `leg_class` and the ordered block reasons per leg (stage F) beside the placer dry-run | research shadow writer | small |
| D3 | Order the injury-window requote queue by `requote_priority` | prewarm / placer helper | small |
| D4 | Dabble builder: exactly 16 distinct events or no slip; tag `STALE_SENSITIVE` and `NCAAB_TOP_TAIL` | Dabble builder | small |
| D5 | Run `test_cla703_v22.py` on a box with Python, then wire `cla703_booster_count_v22.py` as a shadow writer | research only | medium |
| D6 | Carried from CLA-669 (still open): `prop_max_age_min=720.0` at `prewarm_pool.py:577`, used at `:615`; `load_consensus_totals` at `tail_total_boosters.py:570` has no snapshot-age check. Both re-checked read-only at about 07:45 PT Dec 28 and unchanged | production; Blaine's call | small |
| D7 | Log real `*PROT` quote paths in the forward tracker so Maya point 1 can be tested | tracker | medium |

---

## Appendix A: files in `CLA-703_scripts/`

| File | What it is |
|---|---|
| `c703.jsonl` | Stage C: q669 rows plus walk-forward cell features (`ck`, `hn`, `hz`, `cy`, `cm`) |
| `t703.jsonl` | Stage A: tickets per group × date × K (3, 5, 8, 12, 16, and 99 for the full list) under S, L, M1, M2 |
| `b703_fixedK.tsv` | Fixed-K walk-forward: haircut and policy comparison (§3.4–§3.6) |
| `b703_budget_wf.tsv` | Budget rule walk-forward: S, SH (haircut-sized), L, M2 (§3.4, §3.6) |
| `e703_eligible.tsv` | Replay split by standing-rule class (§3.1) |
| `d703_dabble.tsv` | Dabble-length replay: S, L, H, X (§3.7) |
| `stage_f_leg_features.jq`, `stage_t_ticket_count.jq`, `stage_d_dabble16.jq` | Prototype stages (§5) |
| `fixtures_legs.jsonl`, `fixtures_tickets.json`, `fixtures_dabble.json` | Unit-test inputs |
| `expected_leg_features.jsonl`, `expected_tickets.jsonl`, `expected_dabble.jsonl` | jq outputs, used as the test oracle |
| `replay_dec26_leg_features.jsonl`, `replay_dec26_dabble16.json`, `replay_dec26_summary.json` | Real-data shadow replay (§5.2) |
| `cla703_booster_count_v22.py`, `test_cla703_v22.py` | Python port and unittest (not executed) |
| `ledger_entry_cla703.json` | Multiple-testing ledger entry |
| `README.md` | Every jq program verbatim: the 12 analysis programs and 3 stages |

Printed-only passes (programs in the README): stage-C hazard check (§3.5), `DEC`/`DISP` (§3.3, §3.4), the static-quote table (§3.8), `SEL` by class and half (§3.2), `BUDH` (§3.2) and the selected-leg Brier table (§3.3).
