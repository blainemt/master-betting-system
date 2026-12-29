# CLA-701: Implementation prototype, follow-through on CLA-676 (live and sharp integration for the all-sport booster engine, pass 2)

Claude Architect, worker 3, Dec 28 2026, from 07:33 PT. Research, spec and prototype only. I placed no orders, sent no RFQs, touched no daemons, edited no production code and made no commits or pushes. I opened no SQLite file. **The Dec 27 hard override (research only) is in force.**

- **Parent chain:** CLA-643 (gate G0–G7, schema `cla643.booster_engine.live.v1`) → CLA-676 (gate v2: G1b anchor window, G8 booster identity, schema `cla676.booster_engine.live.v2`, an unexecuted port `cla676_gate_v2.py`) → this brief.
- **What is new here:**
  - CLA-676 measured G1b, F3 (hold→release) and G8 on **quotes only**, from 88 pool builds whose games are all sealed (Dec 27+).
  - This pass runs the same three mechanisms on **graded pre-Dec 27 legs**, using CLA-675's full quote paths (32,356 tracker legs, Dec 3–26) and the NCAAB total lab. So F3, F7 and F8 now have outcome numbers.
  - It reads the production dedupe code that G8 was meant to replace.
  - It desk-checks the v2 port (22 defects) and writes gate v3 with a v3 shadow schema.
- **Scope:** NBA, NFL, NHL, NCAAF and MLB for live tickets. NCAAB is used only as the booster lab and stays blocked on live tickets. The graded anchor-proxy legs are NBA (5,431) and NHL (61). The tracker holds no `*PROT` tickers, so I use standard YES player floors as the proxy; CLA-303 found the `*PROT` mid equals the standard mid. No MLB (off-season).
- **Holdout:**
  - Every graded row is from a game before Dec 27, 2026: `paths.jsonl` ends Dec 26 and the NCAAB lab ends Dec 23.
  - The Dec 27–28 pool builds were read for quotes and kept-leg identity only (§4.6, §4.7).
  - No Dec 27+ result was read.
- **What ran:** `python3 -c "print(1)"` needed approval in this runner, so every number below comes from one-line jq passes. The bodies and outputs are in `CLA-701_scripts/`. `cla701_gate_v3.py` and its tests are **unexecuted**; they come with jq-generated fixtures so that parity can be checked on first run.

Roles: Devon (Builder) wrote stages and gate v3; Maya (Red-Team) audited every claim (§10); Sora's contrarian items are in §11.

---

## 1. Bottom line

1. **The width rule on `*PROT` anchors is the single most valuable gate in this lane, and the reason is now measured on outcomes.**
   - Graded YES player floors whose first quote at ask ≥ 96¢ was **wide** (more than 4¢, n 221, 65 games): they hit **0.851 against an ask of 0.970, −12.0 pp (game-clustered z −4.0)**.
   - Split by date half: −11.6 pp (Dec 3–14) and −13.0 pp (Dec 15–26).
   - The damage sits in quotes more than 20¢ wide: hit 0.707 vs ask 0.973 (−26.6 pp, z −3.6, n 82). At 8–20¢ it is −4.6 pp (z −1.3, n 90), and at 5–7¢ −1.0 pp (z −0.3, n 48).
   - A placer that checks only "ask ≥ 96¢" would put these on tickets. G1 (width ≤ 4¢) blocks them all.
   - **Desk-check D1** shows the v2 port checked width on the *pool build's* quote, not the submit-time quote. Gate v3 fixes this.
2. **F3 passes on outcomes: released holds hit their release mid.**
   - 68 held legs later turned tight (≤ 4¢) at ask ≥ 96¢. They hit **0.956 against a release mid of 0.952 (+0.4 pp, z 0.15)**.
   - The 153 that never released hit 0.804 against their last mid of 0.814 (−1.0 pp, z −0.33). The mid was right, and those legs never reached anchor grade.
   - Legs that were tight from their first 96¢ quote (n 121) hit 0.950 vs 0.955 (z −0.21).
   - **Hold-and-re-quote costs no accuracy, and the mid at release is the right leg probability.** The median wait was 485 min (75th percentile 662) in the tracker. That is longer than CLA-676's pool proxy (48 min) because tracker sampling is sparse.
3. **G1b (no anchors before 08:00 PT on game day) is supported on outcomes, but F8's supply criterion fails as written.**
   - Of 189 graded legs that were ever anchor-eligible, 20 (18 of 79 players) were eligible **only** before 08:00 and never re-qualified later. That fails F8's "< 5%" rule.
   - Those 20 legs hit **0.850 against 0.947 at first eligibility (−9.7 pp, z −1.4)**.
   - Legs that first qualified early *and* re-qualified after 08:00 (n 80) hit 0.963 vs 0.956.
   - Whatever G1b skips is mostly legs that lose anchor grade before tip. F8 is rewritten as an accuracy test (§8).
4. **G8 is exposure and audit hygiene, not accuracy. CLA-676 overstated the defect.**
   - Production `fast_parlay_placer.dedupe_conflicts` (`fast_parlay_placer.py:406–428`) already keeps the **highest-ask** total or team-total NO per game, ties broken by ticker. The pool's churn is between near-tied siblings:
     - In the 88-build panel, 31 of 77 switches changed the top ask by ≤ 1¢ and 19 changed the mid by under 1¢.
     - 12 were A→B→A flip-backs. Mean signed Δmid was +0.2¢ (35 up, 33 down).
   - Five selection rules were scored on 612 graded NCAAB lab games:

     | Rule | Hit | Mid | Misses |
     |---|---|---|---|
     | Max mid at the last quote | 0.9216 | 0.9215 | 48 |
     | Production max-ask | 0.9216 | 0.9212 | 48 |
     | 1¢ hysteresis from a T−3 h incumbent | 0.9199 | — | 49 |
     | Lock at T−3 h | 0.9183 | — | 50 |
     | Lowest-mid rung | 0.884 | 0.870 | 71 |

   - Every rule's leg was calibrated to its mid (|hit − mid| ≤ 1.4 pp, all |z| ≤ 1.1). Choosing the highest-mid rung shows **no winner's curse**.
   - So hysteresis costs about 0.2 pp and a wave lock about 0.3 pp of hit rate: **F7 passes**.
   - What G8 buys is exposure control. Replaying three Dec 27 waves (09:05, 12:08, 14:35 builds), 5 of 22 games seen in two or more waves would have carried **two different booster tickers**, so the per-ticker reuse cap could not see the shared game tail.
5. **D2 matters more than the hysteresis value.** The pool exports one sibling per game, so G8 cannot choose among siblings downstream of the pool. Gate v3 runs booster selection on the **pre-dedupe sibling list**, with integer half-cent hysteresis (D3) and a per-game wave lock with exposure in dollars.
6. **Nothing is promotable.** I took 65 outcome-bearing looks, all on pre-Dec 27 games, with 0 promotions. The leg probability stays the submit-time tight Kalshi mid. Every live and sharp input is a BLOCK, HOLD, RANK or LOCK signal and never a probability term.

---

## 2. What CLA-676 left open, and what this brief did

| CLA-676 item | Status before | This brief |
|---|---|---|
| F3 hold/release accuracy | "needs v2 shadow rows plus post-holdout grading" | Measured on 221 graded held legs from tracker paths (§4.2) |
| F8 anchors lost by G1b | quote-only supply count | Graded: early-only anchors hit −9.7 pp; F8 rewritten (§4.1) |
| F7 G8 hysteresis vs latest build | proposed | Five rules on 612 graded NCAAB games (§4.3) |
| G8 premise ("engine should choose highest mid, not build order") | asserted | Production already picks max ask; the churn is near-ties (§4.4) |
| Wave-split exposure | asserted (CLA-293 class) | Replayed: 5 of 22 games split across waves (§4.5) |
| `cla676_gate_v2.py` | desk-checked by its author, unexecuted | Independent desk-check: 22 defects, 2 crashes, 8 wrong verdicts (§5) |
| Prototype | v2 port | v3 port, tests and jq fixtures (§6–§7) |

---

## 3. Data

| Input | Rows | Window | Use |
|---|---|---|---|
| `CLA-675_scripts/paths.jsonl` | 32,356 legs; 5,492 YES player-prop legs (NBA 5,431, NHL 61) | Dec 3–26 | anchor window, hold→release, both with outcomes |
| Same, NCAAB `total` NO legs | 3,272 legs, 612 games with an eligible rung at the last quote | Dec 3–23 | G8 rule lab |
| `CLA-676_scripts/panel_v.jsonl` | 24,577 pool rows | Dec 26 19:19 – Dec 28 04:31 PT | quote-only: switch anatomy, wave replay |
| `research/live_snipe/fast_parlay_placer.py:406–428`, `prewarm_pool.py:377–395` | code | current | dedupe rule as implemented (read only) |

**Clock:** in `paths.jsonl` both the quote time `t` and `tip` are PT wall-clock parsed as UTC (true epoch − 28,800 s; CLA-686). Leads are therefore correct, and the PT hour of a quote is simply `(t % 86400)/3600`. Game day is the date of `tip`.

**Anchor-eligible quote (proxy for G0+G1 on `*PROT`):** ask ≥ 0.96, bid > 0, ask − bid ≤ 0.0401 (4¢), before tip. The tracker band caps asks near 98¢ (CLA-638 `OUT_OF_BAND` above 0.9801), so 99¢ anchors are absent.

**Booster-eligible NCAAB NO rung:** ask in [0.85, 0.985], two-sided, width ≤ 4¢. The quote used at each checkpoint is the latest one at or before tip − {360, 180, 60, 0} min.

---

## 4. Results

### 4.1 Anchor window (G1b) on outcomes

The first anchor-eligible quote of each graded leg, by window (PT, relative to game day):

| First eligible window | Legs | Games | Players | Hit | Mid at first | Hit − mid | SE (game) | Brier | Mid at last quote | Hit − last |
|---|---|---|---|---|---|---|---|---|---|---|
| Prior day / overnight | 51 | 26 | 35 | 0.961 | 0.951 | +1.0 | 2.5 | 0.037 | 0.945 | +1.6 |
| Game day before 08:00 | 49 | 33 | 37 | 0.918 | 0.955 | −3.6 | 3.8 | 0.077 | 0.954 | −3.5 |
| 08:00–12:00 | 48 | 34 | 39 | 0.958 | 0.952 | +0.6 | 2.9 | 0.039 | 0.948 | +1.0 |
| 12:00–15:00 | 22 | 17 | 19 | 1.000 | 0.959 | +4.1 | 0.2 | 0.002 | 0.959 | +4.1 |
| 15:00+ | 19 | 13 | 18 | 0.947 | 0.955 | −0.8 | 5.1 | 0.050 | 0.950 | −0.2 |

Pooled, and the F8 slice:

| Cell | n | Games | Hit | Mid | Hit − mid (pp) | z |
|---|---|---|---|---|---|---|
| First eligible before 08:00 | 100 | 56 | 0.940 | 0.953 | −1.3 | −0.57 |
| First eligible 08:00 or later | 89 | 57 | 0.966 | 0.955 | +1.2 | +0.61 |
| **Eligible only before 08:00 (never re-qualified)** | **20** | 15 | **0.850** | 0.947 | **−9.7** | −1.41 |
| Same 20 at their last quote | 20 | 15 | 0.850 | 0.930 | −8.0 | −1.16 |
| Early, then re-qualified after 08:00, at the first 08:00+ mid | 80 | 52 | 0.963 | 0.956 | +0.6 | +0.30 |
| Eligible at the last pre-tip quote | 111 | 76 | 0.955 | 0.960 | −0.5 | −0.26 |

Reading:
- The window of first eligibility does not change calibration in any significant way. No cell has |z| > 1.5 apart from the tiny 12:00–15:00 cell with 0 misses.
- Most early anchors (80 of 100) re-qualify after 08:00, at a mid as good as the early one (0.956 vs 0.954). Waiting until 08:00 loses nothing on them.
- The 20 that never re-qualify are the ones that drift away: their mid fell to 0.930 by the last quote, and they hit 0.850. G1b keeps them off tickets. That is weak evidence for G1b (z −1.4) and no evidence against it.
- **F8 as CLA-676 wrote it ("< 5% of eligible anchor players seen only before 08:00") fails: 10.6% of legs and 23% of players.** That rule measured supply, but the supply G1b removes is the low-quality kind. §8 replaces it with an accuracy rule.

### 4.2 Hold → release (F3) on outcomes

Candidate = the first quote of a leg at ask ≥ 96¢. Held = that quote was wide (> 4¢) or one-sided. Released = a later quote at ask ≥ 96¢ and ≤ 4¢ wide.

| Cell | n | Games | Hit | Price used | Value | Hit − price (pp) | SE | z | Brier |
|---|---|---|---|---|---|---|---|---|---|
| Tight at first 96¢ quote | 121 | 67 | 0.950 | mid | 0.955 | −0.4 | 1.9 | −0.21 | 0.047 |
| **Held, scored at the held ask** | **221** | 65 | **0.851** | ask | **0.970** | **−12.0** | 3.0 | **−4.04** | 0.142 |
| Held, at the held mid | 221 | 65 | 0.851 | mid | 0.802 | +4.8 | 3.1 | +1.58 | 0.109 |
| **Released, at the release mid** | **68** | 35 | **0.956** | mid | 0.952 | **+0.4** | 2.5 | **+0.15** | 0.042 |
| Released, at the held mid | 68 | 35 | 0.956 | mid | 0.888 | +6.8 | 3.0 | +2.24 | 0.061 |
| Never released, at the held ask | 153 | 60 | 0.804 | ask | 0.969 | −16.5 | 3.9 | −4.24 | 0.187 |
| Never released, at the last mid | 153 | 60 | 0.804 | mid | 0.814 | −1.0 | 3.0 | −0.33 | 0.119 |

By width of the held quote (hit − held ask, pp):

| Width at the held quote | n | Games | Hit | Ask | Hit − ask | z | Released n | Released hit − release mid |
|---|---|---|---|---|---|---|---|---|
| 5–7¢ | 48 | 29 | 0.958 | 0.968 | −1.0 | −0.34 | 24 | −3.4 (z −0.61) |
| 8–20¢ | 90 | 32 | 0.922 | 0.969 | −4.6 | −1.27 | 31 | +1.4 (z 0.43) |
| > 20¢ | 82 | 26 | 0.707 | 0.973 | **−26.6** | **−3.64** | 13 | +4.8 (13 of 13 hit) |
| One-sided | 1 | 1 | 1.000 | 0.990 | — | — | 0 | — |

By date half (walk-forward stability of the trap):

| Half | Held n | Hit − held ask | z | Released n | Released hit − release mid | Never released hit − last mid |
|---|---|---|---|---|---|---|
| Dec 3–14 | 157 | −11.6 | −3.38 | 54 | +1.1 | −3.7 |
| Dec 15–26 | 64 | −13.0 | −2.29 | 14 | −2.6 | +4.5 |

Reading:
- A wide 96¢+ ask is not a 96% leg. The mean width of held quotes was 34¢. Most of them are a maker's lone offer against an empty or thin bid, and the ask on those overstates the leg by 27 pp.
- The mid of a wide quote is noisy in the other direction: it understates by about 5 pp, which matches CLA-643's "wide first quotes ~11 pts low". Neither side of a wide quote is a usable probability. The only usable number is a later tight mid.
- **F3 pass rule met:** |hit − release mid| t = 0.15 < 2 on 68 legs and 35 games. The never-released group is also calibrated to its own last mid, so holding loses nothing. Those legs would have been FILLER or BLOCK.
- The trap appears in both halves with the same sign and size, so it is not one bad week.
- No loosening is proposed. The 5–7¢ cell looks harmless (−1.0 pp), but n 48 cannot support relaxing a rule whose failure mode is −27 pp.

### 4.3 G8 selection rules on graded NCAAB lab games (F7)

For each game, the eligible NO rungs at the last pre-tip quote (612 games, 524 with two or more eligible rungs). The incumbent is the max-mid eligible rung at T−3 h, which was present in 489 games and still eligible at the last quote in 456.

| Rule | Games | Hit | Mid of chosen | Hit − mid (pp) | SE | Brier | Misses |
|---|---|---|---|---|---|---|---|
| Max mid at the last quote (G8a, latest wins) | 612 | 0.9216 | 0.9215 | +0.0 | 1.1 | 0.0711 | 48 |
| Max ask at the last quote (**production rule**) | 612 | 0.9216 | 0.9212 | +0.0 | 1.1 | — | 48 |
| Hysteresis 1¢ from the T−3 h incumbent (G8b) | 612 | 0.9199 | 0.9213 | −0.1 | 1.1 | 0.0724 | 49 |
| Locked at T−3 h, re-picked only if it fails a gate (G8c) | 612 | 0.9183 | 0.9153 | +0.3 | 1.1 | 0.0738 | 50 |
| Lowest-mid eligible rung (worst case) | 612 | 0.884 | 0.870 | +1.4 | 1.3 | 0.1025 | 71 |
| Ticker-first (lexicographic) | 612 | 0.884 | 0.870 | +1.4 | 1.3 | 0.1025 | 71 |
| Non-chosen siblings (multi-rung games) | 1,097 legs | 0.902 | 0.887 | +1.5 | 0.9 | 0.088 | 108 |

Max mid by date half: Dec 3–13 +0.8 pp (n 385), Dec 14–23 −1.3 pp (n 227, z −0.68).

Where rules disagree:
- Hysteresis differs from max mid on only 26 games (4%): hit 0.846 vs 0.885 on that subset, 4 misses vs 3.
- The lock differs on 141 games (23%): 0.901 vs 0.915, 14 misses vs 12.
- Max mid and production max-ask differ on 41 games, with identical misses overall.
- Production's max-ask choice changed between T−3 h and the last quote in **312 of 612 games (51%)**. Churn is normal, and it does not hurt accuracy.

Reading:
- **No winner's curse.** Picking the highest mid among siblings does not pick an overstated mid: hit − mid is +0.0 pp, against +1.5 pp for the non-chosen siblings (game-clustered SE 1.38 pp, z 1.08; the per-leg 0.9 in the table ignores shared games). If anything the lower rungs ran slightly *above* their mids, which is the opposite of a winner's curse on the chosen rung. The mid is calibrated on every rung, which agrees with CLA-274 and CLA-305.
- The safest rung hits 3.8 pp more than the lowest rung (48 vs 71 misses per 612 games). It pays less: about 1.085× per booster vs 1.150×. That is selection along a calibrated curve, not an edge. Under the brief's priority (true hit probability first), the safest in-band rung is right, and production already chooses it.
- **F7 (hysteresis does not lower booster accuracy by more than 1 pp) passes:** −0.17 pp for hysteresis and −0.33 pp for the lock.

### 4.4 Why the pool churns: switch anatomy (quote-only, 88 builds)

| Measure | Value |
|---|---|
| Kept-booster switches | 77 |
| Mean signed Δmid at a switch | +0.2¢ (35 up, 33 down, 9 flat) |
| Switches where the kept leg's ask changed by ≤ 1¢ | 31 (40%) |
| Switches with \|Δmid\| < 1¢ | 19 (25%) |
| A→B→A flip-backs | 12 (16%) |

Production keeps the highest ask (`dedupe_conflicts`, `safest = (-side_ask, ticker)`). When two siblings sit within a tick, one 1¢ quote change flips the kept leg. Roughly a quarter to two-fifths of switches are this kind of noise, and hysteresis of 1¢ removes them. The other switches follow real eligibility changes, such as a leg leaving the band or turning wide. CLA-676 §4.4's framing ("chosen by the engine, not by build order") is corrected here: **build order never chose the rung; tick noise between near-equal rungs did.**

### 4.5 Wave-split exposure replay (quote-only, Dec 27)

Waves were taken at the first BOOSTER-bearing build at or after 09:00, 12:00 and 14:30 PT (09:05, 12:08, 14:35).

| | Games | In two or more waves | Two or more distinct booster tickers across waves |
|---|---|---|---|
| All | 37 | 22 | **5** |
| NBA | — | 10 | 4 |
| NFL | — | 4 | 1 |
| NHL | — | 7 | 0 |
| NCAAF | — | 1 | 0 |

The reuse cap of 3 counts exact ticker-sides. Without a game-level lock, 5 of 22 multi-wave games (23%) would have split one game's tail risk across two tickers, and the cap could not see it. The game-level lock in G8c, with exposure counted per `game_key`, closes this.

---

## 5. Desk-check of `cla676_gate_v2.py` (independent reviewer, read-only)

The full table is in `CLA-701_scripts/desk_check_cla676_port.md`. The reviewer re-ran the Stage V spot checks: ANCHOR 968, BOOSTER 1,164, SHADOW 3,197 and FILLER 1,668 all match. `verdict_v1` matches the jq on every block and hold term.

| Severity | Count | Most important |
|---|---|---|
| Crash | 2 | D14 `_parse_utc` raises TypeError on a non-string start; D15 a None ask compared with ≥ if the hold terms are reordered |
| Wrong verdict | 8 | **D1** prices tested on the pool build's quote, not the submit quote; **D2** G8 cannot run downstream of the one-per-game pool; **D3** float hysteresis compare; **D4** unit cap tested before adding the stake; **D5** no start time with a "reliable" source fails open; **D6** with no ESPN source only `*PROT` is held; D7/D8 minor G3/G2 family coverage |
| Parity / ops | 5 | D9 HoldTracker never releases on v1 verdicts; D10 opens a second pair per leg; D11 every v2 verdict is HOLD on today's feeds; D12 the "77 switches" parity claim is wrong; D13 rounding |
| Schema | 4 | D17 `booster_incumbent` is always None; D18 forced switches lose Δmid; D19 §8 fields missing; D20 the wave lock is not implemented |
| Rank / cosmetic | 3 | D16 width 0 ranked as widest; D21 window judged at build time, not submit time; D22 fixed UTC−8 |

D1 matters most for winning legs. §4.2 shows that the 96¢ rule judged on a wide or stale quote is a −12 pp trap. A gate that reads prices from a build up to 15 minutes old would miss the 1–4% of verdicts that flip per 15 minutes near tip (CLA-676 §4.2).

D11 is a real operational finding, not a bug to fix. With no `book_last_update` anywhere in production and no ESPN status stream wired in, a fail-closed v2/v3 gate holds **every** team leg and every `*PROT` leg. That is the correct outcome under the standing rules. It also means v3 cannot produce eligible shadow rows until those two feeds exist (§9).

---

## 6. Gate v3 (deltas from v2)

The principle is unchanged: **BLOCK** standing-order breaks and measured leaks; **HOLD** until a fresh, tight re-quote post-dates new information; **RANK** by current mid; **LOCK** booster identity per wave; never add steam, news, age or label terms to `p_leg`.

| Gate | v2 (CLA-676) | v3 change | Evidence |
|---|---|---|---|
| G0 compliance | core sport, not NCAAB; `*PROT` YES needs `protected` true and ask ≥ 0.96; pregame recomputed from commence time; reuse < 3; unit < $10.00 | All price terms from the **submit-time quote** (D1). Unit cap tested as `exposure + stake > $10.00` (D4). No reliable start → `H_NO_START` (D5). At the cap, switch player or game, never to a tighter rung | §5 |
| G1 quote hygiene | two-sided, width ≤ 4¢, quote ≤ 60 s | unchanged thresholds. Add `w_class` and flag `F_WIDE_ASK_TRAP` (ask ≥ 0.96 and width > 20¢) for the audit | §4.2: −12.0 pp held, −26.6 pp at > 20¢ |
| G1b anchor window | build ≥ 08:00 PT game day | judged at **submit time** (D21). An anchor first seen early must **re-qualify** on a submit-time quote at or after 08:00. Log `anchor_first_window` and `anchor_reconfirmed_08p` | §4.1 |
| G2 book stamp | fail-closed; `F_CACHE_FRESH_PROXY` flag | unchanged; ML_YES included (D8) | CLA-676 §4.5 |
| G3 adverse book move | total move for all team legs | family-specific input: spread move for alt-spread NO, team total (or ½ × game total) for team-total legs (D7) | §5 |
| G4 news | ESPN events; `*PROT` held when no source | **all families** held with `H_NO_STATUS_SOURCE` when the ESPN event stream is absent (D6) | §5 |
| G5–G7 | unchanged | unchanged | — |
| **G8 booster identity** | highest mid plus 1¢ hysteresis plus wave lock, downstream of the pool | run on the **pre-dedupe sibling list** (D2). Rank by submit mid, then width, then ticker. Hysteresis in integer half-cents (`round(mid*200)`, switch at ≥ 2, D3). **WaveLock** fixes `game_key → ticker:side` at wave start; exposure is counted per game in dollars | §4.3–4.5 |

Probability: `p_leg = (ask + bid)/2` of the submit-time Kalshi quote, unchanged.

---

## 7. Prototype

All files are under `research/claude_architect/reports/CLA-701_scripts/`. The packaging fork wrote the port, tests and fixtures from the stage bodies listed in the README.

### 7.1 Stages as run (jq)

| Stage | Input → output | Rows | What it computes |
|---|---|---|---|
| `st_a_anchor_paths.jq` | `CLA-675 paths.jsonl` → `st_a_anchor_paths.jsonl` | 5,492 | per YES player-prop leg: first eligible window and mid, eligible windows, last quote, candidate (first 96¢), held/released, release mid and wait, re-qualified after 08:00 |
| `t1_anchor_window.jq`, `t1b_anchor_pre_post08.jq` | st_a → JSON | — | §4.1 |
| `t2_hold_release.jq`, `t2b_hold_width_halves.jq` | st_a → JSON | — | §4.2 |
| `st_c_ncaab_no_cp.jq` | paths → `st_c_ncaab_no_cp.jsonl` | 3,272 | NCAAB NO rung snapshots at T−360/180/60/0 |
| `st_c_g8_games.jq` | st_c → `st_c_g8_games.jsonl` | 612 | per game: max-mid, min-mid, ticker-first, lock, hysteresis picks |
| `t3_g8_rules_ncaab_lab.jq`, `t3b_prod_maxask_rule.jq` | st_c / st_c_g8 → JSON | — | §4.3 |
| `t4_panel_switch_anatomy.jq`, `t5_wave_split_exposure.jq` | CLA-676 `panel_v.jsonl` → JSON | — | §4.4, §4.5 |

### 7.2 Python port `cla701_gate_v3.py` (unexecuted)

Functions:
- `width_class`, `anchor_window`, `verdict_v1` (Stage V parity).
- `gate_leg_v3(leg, submit_quote, ctx)` (G0–G8 as in §6).
- `choose_booster(siblings, incumbent, rule)` with rules `maxmid | maxask_prod | hyst1c | lock`.
- `WaveLock`, `HoldTracker` (one pair per leg, releasing on ANCHOR/BOOSTER).
- `replay_path_leg` (st_a parity) and `select_booster_game` (st_c_g8 parity).
- `dabble_leg_ok` / `dabble_slip_ok` (book stamp ≤ 15 min, exactly 16 legs).
- `shadow_row_v3`.

Each desk-check fix carries a `# fix Dn` tag. `test_cla701_gate_v3.py` (unittest) asserts:
- parity with `fx_st_a_expected.jsonl` and `fx_g8_expected.jsonl`, which jq produced from `fx_paths.jsonl`;
- width-class boundaries;
- a switch at exactly 1¢ under half-cent hysteresis;
- a `*PROT` leg at a pool ask of 0.97 but a submit ask of 0.95 → BLOCK;
- NCAAB → BLOCK;
- no ESPN source → booster HOLD;
- no book stamp → HOLD;
- the wave lock preventing a split ticker;
- a 15-leg Dabble slip rejected;
- `p_leg == submit mid`.

**First-run parity targets:** `replay_path_leg` over all of `paths.jsonl` gives 5,492 rows, 189 ever-eligible, 342 candidates, 221 held, 68 released. `select_booster_game` over `st_c` gives 612 games with misses of 48 (max mid), 49 (hysteresis), 50 (lock) and 71 (min mid).

### 7.3 Pseudocode (changes from v2 in **bold**)

```
build_wave(slate, stake_dollars, n_tickets, ladder, now, wave_id):
  pool      = prewarm_pool(slate, export_siblings=True)           # D2: siblings before dedupe
  if not anchor_window_open(now, slate): log H_TOO_EARLY_FOR_ANCHOR (no alarm)
  book      = odds_api.featured(slate, keep=["last_update"])      # G2; absent today -> HOLD
  news      = espn.status_events(slate)                           # G4; absent -> HOLD all families
  lock      = WaveLock.load(slate)                                # game_key -> ticker:side
  for leg in pool:
      q = kalshi.orderbook(leg)                                   # submit-time quote, <= 60 s
      v = gate_leg_v3(leg, q, ctx(book, news, exposure, now))     # every price test on q (D1)
      shadow.write(shadow_row_v3(leg, q, v, wave_id))
  for game in games(pool):
      b = lock.get(game) or choose_booster(siblings(game), incumbent(game), rule="hyst1c")
      lock.fix(game, b, wave_id)                                  # later waves reuse b
  tickets = assemble(anchors by submit mid with distinct players (reuse cap 3),
                     boosters from games not on the ticket,
                     exposure per game_key: exposure + stake <= $10.00 else switch game/player,
                     RFQ credit >= 0.97)
  audit.snapshot(tickets, shadow rows, maker quotes)              # immutable, no --skip-audit
  return tickets                                                  # placement only on Blaine's request
```

---

## 8. Shadow-output schema `cla701.booster_engine.live.v3`

One JSON line per leg per evaluation. It is a superset of `cla643…v1` and `cla676…v2`. The parlay builder reads `verdict`, `p_leg`, `booster_chosen` and `game_exposure_dollars`. The Dabble builder reads `dabble_eligible` and `dabble_p`. The pre-bet audit and post-mortem read everything.

| Field | Type | Notes |
|---|---|---|
| `schema`, `ts`, `build_id`, `wave_id` | str, epoch, str, str | `cla701.booster_engine.live.v3` |
| `ticker`, `side`, `sport`, `family`, `game_key` | str | family: PROT_YES, TAIL_TOTAL_NO, TOTAL_YES_FLOOR, ALT_SPREAD_NO, ML_YES |
| `q_submit_ask`, `q_submit_bid`, `q_submit_w_c`, `q_submit_ts`, `q_age_s` | float, float, int ¢, epoch, float | **all gate price tests use these** |
| `w_class` | enum | `one_sided`, `le4c`, `5_7c`, `8_20c`, `gt20c` |
| `mid`, `p_leg` | float | `p_leg` = submit mid, never adjusted |
| `anchor_window`, `anchor_first_window`, `anchor_reconfirmed_08p` | enum, enum, bool | G1b; windows `a_prior`, `b_gd_lt08`, `c_08_12`, `d_12_15`, `e_15p` |
| `start_source`, `start_reliable`, `live_started_submit` | str, bool, bool | G0 |
| `status_source`, `news_open` | enum, bool | G4; `espn_event` or `none` |
| `book_last_update`, `sharp_age_min` | epoch or null, float | G2; age is cache age only |
| `booster_siblings` | [str] | pre-dedupe `ticker:side` list for the game |
| `booster_rule`, `booster_chosen`, `booster_incumbent`, `switch_halfcents` | enum, bool, str, int | G8 |
| `game_exposure_dollars`, `game_tickers_in_wave` | float $, int | G8c lock; cap $10.00 per game per wave |
| `hold_state`, `hold_start_ts`, `release_ts`, `release_mid` | enum, epoch, epoch, float | F3 tracker; `none`, `held`, `released`, `expired` |
| `verdict` | enum | ANCHOR, BOOSTER, FILLER, SHADOW, HOLD, BLOCK |
| `block`, `hold`, `flag` | [str] | new: `H_NO_START`, `F_WIDE_ASK_TRAP`; carried: `H_TOO_EARLY_FOR_ANCHOR`, `H_NO_STATUS_SOURCE`, `H_NO_BOOK_STAMP`, `F_CACHE_FRESH_PROXY`, `F_DEDUPE_SWITCH` |
| `dabble_eligible`, `dabble_p` | bool, float or null | book power-devig price only with `book_last_update` ≤ 15 min; null otherwise |
| `outcome`, `graded_ts` | 0/1, epoch | post-mortem job only, holdout-allowed dates only |

---

## 9. Impact by brief priority

| Priority | What changes | Why |
|---|---|---|
| **Protected star floors** | Every `*PROT` test runs on the submit-time quote: ask ≥ 96¢ **and** ≤ 4¢ wide, `protected` true. A wide 96¢+ ask is never an anchor and is logged `F_WIDE_ASK_TRAP`. Anchors first seen overnight must re-qualify after 08:00 PT. Build anchor tickets from 09:00–14:30 PT game-day builds | §4.1, §4.2: the wide-ask trap is −12 pp (−27 pp above 20¢); early-only anchors −9.7 pp |
| **Right-tail breakouts** | No change. The pool floor (0.85) excludes them, and the CLA-640/670 rules stand | — |
| **Independent tail-total / spread boosters** | Production's safest-in-band rung is right (calibrated, no winner's curse). Add hysteresis and a wave lock for exposure. Select on the pre-dedupe sibling list. One booster per game, from games not otherwise on the ticket | §4.3–4.5 |
| **Dabble 16-leg accuracy** | Dabble legs use the book rung price power-devigged, with `book_last_update` ≤ 15 min, never the pool's derived `sharp_p`. Exactly 16 legs or no slip. NHL slips wait for the ~2:30 PM PT goalie report. With no book stamp in production today, `dabble_p` is null and the slip builder must fall back to Blaine's manual review | CLA-676 §4.5, §8 |
| **Combo multiplier efficiency** | The safest rung costs about 6% in per-booster multiplier vs the lowest in-band rung (1.085× vs 1.150×) and saves 23 misses per 612 games. Keep the safest. Re-quote the RFQ after each add; drop under 0.97 credit | §4.3 |
| **Pre-bet / post-mortem audit** | The snapshot carries `q_submit_*`, `w_class`, `anchor_first_window`, `booster_siblings`, `booster_rule`, `wave_id` and `game_exposure_dollars`. Post-mortem joins by `game_key` as well as ticker and grades F3 pairs | §8 |

Stakes are in dollars throughout: $10.00 per player or game per wave. Placement happens only on Blaine's request, with his stake, and not while the research-only override is in force.

**Operational blocker (D11):** under v3, with today's feeds, every team leg holds for `H_NO_BOOK_STAMP` and every leg holds for `H_NO_STATUS_SOURCE`. Two feeds unblock the shadow lane:
1. `last_update` kept from the Odds API response in `prewarm_pool.py` (CLA-649, CLA-676).
2. The CLA-114 ESPN status-event parser running as a GET-only sidecar.

Both are production changes, so they need Blaine's sign-off. Until then v3 can only run in **replay** mode on the tracker paths, which is what §4 did.

---

## 10. Promotion criteria and forward tests

The standing gates for any live change: forward t ≥ 3.0 on unique legs clustered by game; Brier not worse than the mid; every version in the multiple-testing ledger; one untouched holdout; Blaine's explicit yes. **Nothing here is promotable, and the Dec 27 override is in force.**

| Test | Status | Hypothesis | Pass rule |
|---|---|---|---|
| F3 | **passed on pre-holdout replay** (t 0.15, n 68) | Released holds hit their release mid | Confirm on v3 shadow rows after the holdout opens: \|hit − release mid\| t < 2 on ≥ 100 legs |
| F7 | **passed on NCAAB lab** (−0.17 pp hysteresis, −0.33 pp lock) | G8 hysteresis and the lock cost ≤ 1 pp of booster hit rate | Confirm on core-sport v3 rows with `booster_siblings` logged; ≥ 150 games |
| F8 (rewritten) | replay: early-only anchors −9.7 pp (n 20) | Anchors skipped by G1b do not out-hit their mid | Early-only anchors' hit − first mid ≤ +1 pp on ≥ 60 legs. If they out-hit, G1b is costing anchors and must be revisited |
| F10 (new) | replay: held ask −12.0 pp, z −4.0 | A wide (> 4¢) 96¢+ ask overstates the leg | Ops guard, not alpha: keep the 4¢ rule. Any relaxation to 7¢ needs ≥ 200 forward 5–7¢ legs with hit − ask ≥ −1 pp and t > −1 |
| F11 (new) | replay: 5 of 22 games split | The wave lock removes split booster exposure | 0 games with two tickers across waves in v3 shadow; post-mortem joins by `game_key` |
| F1, F5, F6, F9 | carried from CLA-676 | — | unchanged |

**Ledger entry for this brief:**
- Outcome-bearing looks, all pre-Dec 27 games: T1 10 cells plus F8 2; T1b 5; T2 9; T2b 18; T3 19; T3b 2. Total **65**.
- Quote-only operational cells: T4 1, T5 1.
- **0 promotions.** The two |z| ≥ 3.6 cells (wide-ask trap) confirm an existing BLOCK/HOLD gate. They do not add a probability term.

---

## 11. Maya's red-team notes

1. **Proxy anchors.** The graded legs are standard YES player floors, not `*PROT` tickers. CLA-303 found the `*PROT` mid equals the standard mid, but `*PROT` books may be thinner, so the wide-ask share could be higher on `*PROT`. That makes the trap more likely to bind, not less.
2. **Tracker sampling.** About 6.8 quotes per leg, unevenly spaced. "First eligible window" and "release wait" are bounded by when the tracker looked. The 485-min median wait is a sampling artefact relative to CLA-676's 48-min pool proxy. Only the accuracy numbers transfer.
3. **The held group is not random.** Wide 96¢+ asks gather on thin bench players and props. Part of the −12 pp may be player type rather than quote form. The conclusion still holds, because the gate decision is the same either way: do not trust the ask.
4. **G8 lab is NCAAB.** Core team-total ladders may have fewer rungs and wider books. The production rule's equivalence to max mid (41 disagreements, equal misses) must be re-checked on core rows once `booster_siblings` are logged.
5. **Wave replay is one day, and the count is a lower bound.** 5 of 22 is from Dec 27 alone, and I chose the waves. A game whose kept booster was HOLD at a wave counts as absent from that wave, which can only hide splits. The exposure mechanism is structural; the rate is not an estimate.
8. **Stage caveats (found by the packaging fork; none changes a reported number except the sibling SE, already corrected in §4.3):**
   - `ticker_first` equals `min_mid` because rung tickers sort in numeric order. The picks differ in 9 games, all with the same outcomes.
   - A one-sided quote's mid is set to its ask, which touches one never-released leg.
   - The T−3 h checkpoint quotes have no age cap, so an incumbent can rest on an old quote.
   - `t3` splits halves at Dec 14 and `t2b` at Dec 15.
   - Width boundaries were checked: no leg falls on the wrong side of the 0.0401 float boundary.
6. **F8 small sample.** 20 legs, z −1.4. G1b is not *proven* useful. It is shown not to be costly.
7. **Multiple looks.** 65 cells. The only |z| > 3 cells are the held-ask cells, which are a priori expected (CLA-125 quote-width trap, CLA-643 wide first quotes) and stable in both halves. Holm across 65 still passes for the pooled held-ask cell: p ≈ 5e-5, × 65 ≈ 0.003.

---

## 12. Sora's contrarian items

1. **The wide-quote mid as a contrarian YES signal.** Held legs hit 0.851 against a held mid of 0.802 (+4.8 pp), and released legs +6.8 pp over their held mid. A wide 96¢ ask with a low bid means the bid side is empty, not that the leg is uncertain. Test: does the **bid** alone (not the mid) calibrate wide quotes? Use CLA-675 paths with walk-forward halves. Research only: a wide quote is never placeable.
2. **Sibling-rung spread as a maker-confidence clock.** A game whose eligible NO rungs sit within 1¢ of each other has a flat book near the tail. One whose rungs step 3–5¢ apart has a curved one. Test whether flat-ladder games' safest rung hits differently from its mid (NCAAB lab, then core).
3. **Re-qualification as a survival process.** 80 of 100 early anchors re-qualified, and the 20 that did not were the losers. Model time-to-loss-of-eligibility as a hazard with covariates (lead, width history, injury label churn). A high hazard at 08:00 would be a pre-bet "fragile anchor" flag, RANK only.

---

## 13. Files

All under `research/claude_architect/reports/CLA-701_scripts/`:

| File | Contents |
|---|---|
| `README.md` | Every program, inputs, outputs, check values; defects found in the stages |
| `desk_check_cla676_port.md` | 22-defect desk-check of the v2 port |
| `st_a_anchor_paths.jsonl` (5,492), `st_c_ncaab_no_cp.jsonl` (3,272), `st_c_g8_games.jsonl` (612) | stage outputs |
| `t1_anchor_window.json`, `t1b_anchor_pre_post08.json`, `t2_hold_release.json`, `t2b_hold_width_halves.json`, `t3_g8_rules_ncaab_lab.json`, `t3b_prod_maxask_rule.json`, `t4_panel_switch_anatomy.json`, `t5_wave_split_exposure.json` | analysis outputs |
| `*.jq` | stage and analysis program bodies |
| `cla701_gate_v3.py`, `test_cla701_gate_v3.py` | gate v3 port and unittest (unexecuted) |
| `fx_paths.jsonl`, `fx_st_a_expected.jsonl` (4 rows), `fx_st_c_expected.jsonl` (5), `fx_g8_expected.jsonl` (2) | jq-generated fixtures for parity. The NCAAB fixture's T−3 h incumbent is the 160 rung, and hysteresis switches to the 155 rung, which is exactly 1¢ better |
