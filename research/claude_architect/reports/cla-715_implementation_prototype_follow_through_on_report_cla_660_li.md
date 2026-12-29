# CLA-715: Implementation Prototype — Follow-through on CLA-660 (Live and Sharp-Market Integration of "Niche open models / repos"), pass 2

**Run:** 2026-12-28, Claude Architect worker 6, from 08:03 AM PT. **Status:** research, shadow prototype and spec only. **0 promotions.**
**Builds on:** CLA-660 (gate spec, 22 walk-forward arms, S660-1 shadow lead, unexecuted Python port). Pass 2 does not repeat CLA-660's tracker-panel tests. Instead it adds new data and a working engine:
1. **An executable gate (G715).** The CLA-660 logic as a single-line `jq` program with 16 unit fixtures (16/16 pass), plus a matching Python port with a `unittest` suite.
2. **A new panel: real placed ticket-legs, as of the placement second.** For each of 7,358 graded placed ticket-legs (195 tickets, Dec 1–25) I joined the last tracker quote *at or before* placement and the quote 60+ min earlier. This is the first no-look-ahead replay of the CLA-660 gate on what was actually bet. CLA-660 used the last pre-tip quote, which is mostly *after* placement.
3. **Ticket-level decomposition** of excess misses into gate-blocked and rule-clean legs, and a test of the per-ticket model overclaim line.
4. **A Dec 28 forward shadow seed** (975 legs, quotes only, no outcomes).

**Code and outputs:** `research/claude_architect/reports/CLA-715_scripts/`. `README.md` has every program exactly as run.
**Execution note:** `python3` needed approval in this runner and `jq -f` is refused. So the gate ran as inline `jq` (the same text is saved as `g715_gate.jq`), and `cla715_niche_live_gate.py` is an **unexecuted** port.
**Safety:** I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, and made no network call. I sent no order or RFQ, edited no production file, touched no daemon and ran no git command. Graded rows are Dec 1–25 slates; quoted legs are Dec 3–23. The Dec 28 seed reads only quote fields, and 0 of its rows carry an outcome. The Dec 27+ holdout stays sealed.

---

## Executive summary

1. **Verdict: REJECT, again, every niche-repo recipe as a live or sharp boost.** This holds on the new as-of-placement panel. The current Kalshi mid stays the leg probability, and boost = 0. What does earn a place is the **gate itself**, run as a pre-bet process audit. It now exists as an executable engine with a shadow schema (`cla715.niche_live_gate.v2`) that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can all read.
2. **The gate's hard blocks are where placed legs lost.** Unique placed legs, each scored once, against the ask paid:

   | Gate code | Unique legs | Games | Hit | Ask | vs ask | Game z |
   |---|---:|---:|---:|---:|---:|---:|
   | `BLOCK_PROT_YES_UNDER_96C` | 390 | 24 | 0.826 | 0.876 | −5.05 pp | −1.94 |
   | `BLOCK_IN_PLAY_ON_PREGAME_TICKET` | 138 | 29 | 0.855 | 0.906 | −5.07 pp | −2.10 |
   | `BLOCK_LIVE_EXCLUDED_SPORT` (NCAAB) | 634 | 184 | 0.823 | 0.853 | −2.96 pp | −1.50 |
   | `BLOCK_YES_PROP_WITHOUT_PROT` | 1,031 | 237 | 0.828 | 0.837 | −0.87 pp | −0.61 |
   | **Rule-clean (no BLOCK)** | **2,362** | 139 | **0.884** | 0.879 | **+0.44 pp** | 0.56 |

   `*PROT` YES at 96c+ went 39 for 39 (ask 0.975, Dec 21 and 23).
3. **About 91% of excess ticket misses sat in legs the gate blocks.** Across 190 tickets (7,233 ticket-legs) there were 1,047 misses against 916.3 expected at the ask, an excess of 130.7. Of that excess:
   - **118.7 came from blocked legs** (544 misses vs 425.3 expected over 3,167 legs);
   - **12.0 came from rule-clean legs** (503 vs 491.0 over 4,066 legs).

   The gate fixes leg calibration, but it cannot rescue 36-leg tickets. 155 of the 189 tickets with a miss also missed a rule-clean leg.
4. **Rule-clean legs are calibrated at the ask in every band.** On 2,134 unique legs at 80–99c, the bias is +0.60 pp and Brier is 0.0863. Blocked legs show −2.54 pp and Brier 0.1160 (1,529 legs), worst at 90–95c (−3.5 pp).
5. **No soft live/sharp signal helps at placement.** Against the ask, on rule-clean quoted legs:

   | Signal | Legs | vs ask | z |
   |---|---:|---:|---:|
   | Kalshi steam DOWN | 57 | +1.6 pp | 0.34 |
   | Kalshi steam UP | 59 | +1.9 pp | 0.35 |
   | Tracker quote older than 90 min | 753 | +2.0 pp | 1.26 |
   | Model snapshot 12 h+ old (all quoted legs) | 710 | +2.3 pp | 1.42 |

   CLA-660 found the opposite sign for stale models on tracker legs. Both are null, so `MODEL_STALE` stays informational.
6. **A false lead, explained: copy inflation.** NBA placed ticket-legs where a usable (fresh, pre-news) model sat 2c+ above the as-of mid hit +5.2 pp vs that mid (517 ticket-legs, z 2.93). The same leg sits on many tickets, though. Counted once per leg (325 legs), the edge shrinks:
   - +1.6 pp vs ask (game z 0.87; date z 0.85);
   - +3.7 pp vs mid (date z 1.85).

   Two dates (Dec 10 and Dec 18) carry it, and Dec 16 runs against it. Walk-forward on the ask, ΔBrier is +0.00004 (z 0.65, worse). The as-of mid sat 2.1c below the ask actually paid, so the market had already moved toward the model by placement. **Rule: every leg-level z on placed data must be computed on unique legs.**
7. **S660-1 adverse-steam veto: third look, same direction, still tiny.** 10 unique placed legs qualified at placement: 7 hit vs an ask of 0.884 (−18.4 pp, game z −1.27, 5 dates). It stays a shadow flag. Count it as the third look of the S660-1/S662-1 family.
8. **Combo multiplier efficiency.** On the 131 tickets fully covered by this panel (mean 35.7 legs):
   - 1 ticket won against 5.16 expected from the ask product.
   - The entry-time model claimed tickets were on average 2.17× more likely to win than the ask product (`model_overclaim_x`).
   - The overclaim tercile does not sort winners (1/43, 0/44, 0/44 won), so the line stays an audit print, never a sizing input.
   - Price tickets at the mid/ask product.
   - Add `expected_misses_mid = Σ(1 − p_leg)` to the ticket audit: historical tickets carried about 4.8 expected misses each.

---

## 1. Scope and standing rules

| Rule | How this brief applies it |
|---|---|
| Core 6 only | Panel = placed NBA, NHL and NCAAB legs, the only sports with tracker quote paths. NFL legs (422 ticket-legs) have no quote path and are excluded from the replay. NCAAF and MLB have no placed legs in the ledger window. The gate blocks any non-core sport (`BLOCK_NON_CORE_SPORT`, fixture 03). |
| Protected Picks; `*PROT` on every YES prop | `BLOCK_YES_PROP_WITHOUT_PROT` and `BLOCK_PROT_YES_UNDER_96C`, the latter read on the **submit ask** (`ask_submit`), because the tracker has no `*PROT` quote path (fixtures 04–06). |
| No NCAAB on live tickets | `BLOCK_LIVE_EXCLUDED_SPORT`; NCAAB appears only as research rows. |
| Dabble exactly 16 | `ticket_audit(builder="dabble")` sets `dabble_16_ok = (n_legs == 16)` (Python test `test_ticket_audit_dabble_16`). |
| Capped safer rung: switch player | The gate never changes rung or rank. §5 restates the builder rule. |
| Hit probability and calibration first | Every table is hit vs ask paid (and vs as-of mid), with Brier and calibration bands. EV appears only as the thing being tested. |
| Dollars | The ticket row has `stake_usd`. No Kelly sizing. |
| No look-ahead; chronological | Gate state uses only quotes logged **at or before** the placement second. The one fitted arm (Q3) fits on strictly earlier dates with 4 burn-in dates. |

## 2. New panel: placed legs as of placement

| Step | Source | Rows |
|---|---|---:|
| Placed ticket-legs (non-NFL, graded hit/miss, timestamped placement) | `research/loss_autopsy/legs_all.jsonl` | 7,358 (195 tickets) |
| Tracker quote rows for those legs | `research/forward_tracker/log.jsonl`, `grep -F` on the 4,572 leg keys | 16,293 |
| Ticket-legs with a quote at or before placement (`q1`) | join | 3,873 (NBA 2,232, NCAAB 956, NHL 685) |
| … and a quote 60+ min before `q1` (steam window) | join | 3,427 |
| Unique legs (each leg counted once) | | 4,218 (3,663 at ask 0.80–0.99) |

Facts about the panel:

- The median tracker-quote age at placement is 61 min, because the tracker logs about hourly. The placer re-quotes live, so in deployment `quote_t` is the live quote time and `REQUOTE_STALE_QUOTE` should rarely fire.
- 232 ticket-legs (138 unique) were placed after tip.
- **Timezone trap:** jq `strptime(...%z)|mktime` ignores the offset. Tracker `logged_at`/`tip` therefore come out as Pacific wall clock read as UTC, while `model_generated` is true UTC. I add 28,800 s to the wall-clock fields before computing model age (README E1).
- Coverage by date ranges from 0% (Dec 1–2, before the tracker started) to 99.7% (Dec 3). Dec 21 and Dec 23 are about 30–37% covered, because the `*PROT` and unprotected YES ladders there have no tracker path.

## 3. The gate engine: G715 (`cla715.niche_live_gate.v2`)

### 3.1 Input schema `cla715.gate_input.v1`

| Field | Type | Definition |
|---|---|---|
| `leg` | str | `TICKER:side` |
| `sport`, `market`, `side` | str | lower-case sport; market; `yes`/`no` |
| `is_prop`, `is_prot` | bool | player prop; ticker is a `*PROT` series |
| `now` | epoch s (UTC) | submission time |
| `tip` | epoch s | scheduled start (recomputed at submit, never the pool `phase`/`is_live`) |
| `ask`, `bid` | num | current Kalshi quote (`bid > 0` needed for a mid) |
| `ask_submit` | num | ask the placer would pay. It drives the `*PROT` floor; defaults to `ask` |
| `quote_t` | epoch s | time of the current quote |
| `mid_prev`, `mid_prev_t` | num, epoch s | mid at least 60 min before `quote_t` |
| `model_p`, `model_t` | num, epoch s | raw repo/production model and its snapshot time |
| `inj_first`, `inj_now`, `inj_change_t` | str, str, epoch s | ESPN label at the first observation, now, and the time of the last change |
| `book_t`, `book_move` | epoch s, bool | Odds API `last_update` for the matched line (never file mtime); book moved against the leg |
| `ctx` | obj | opaque passthrough for post-mortem joins (ticket id, slate, outcome after settlement) |

### 3.2 Checks in order (thresholds unchanged from CLA-660 §5)

| # | Code | Exact rule | Verdict class |
|---|---|---|---|
| 1 | `BLOCK_NON_CORE_SPORT` | `sport ∉ {nba, nfl, nhl, ncaab, ncaaf, mlb}` | BLOCK |
| 2 | `BLOCK_LIVE_EXCLUDED_SPORT` | `sport == ncaab` | BLOCK |
| 3 | `BLOCK_YES_PROP_WITHOUT_PROT` | `is_prop ∧ side == yes ∧ ¬is_prot` | BLOCK |
| 4 | `BLOCK_PROT_YES_UNDER_96C` | `is_prot ∧ side == yes ∧ ask_submit < 0.96` | BLOCK |
| 5 | `BLOCK_IN_PLAY_ON_PREGAME_TICKET` | `now ≥ tip` | BLOCK; `p_leg = min(mid, 0.85)` in shadow |
| 6 | `EXCLUDE_WIDE_QUOTE` | `round(100·(ask − bid)) > 5` | BLOCK (from 85%+ selection) |
| 7 | `HOLD_NO_QUOTE` | no two-sided quote (`bid ≤ 0` or missing) | HOLD_REQUOTE |
| 8 | `REQUOTE_STALE_QUOTE` | `(now − quote_t)/60 > 90` or no `quote_t` | HOLD_REQUOTE |
| 9 | `HOLD_NEWS_20MIN` | `(now − inj_change_t)/60 < 20` | HOLD_REQUOTE |
| 10 | `HOLD_INJURY_NOT_EVALUATED` | `is_prop ∧ inj_now == null` | HOLD_REQUOTE (never PASS on a missing check) |

Flags (shadow only, no selection effect):

- `steam` ∈ {DOWN ≤ −2c, FLAT, UP ≥ +2c, NOT_EVALUATED if the window is under 60 min};
- `MODEL_STALE` (model age ≥ 720 min);
- `MODEL_PRE_NEWS` (label changed since first observation, or `inj_change_t > model_t`);
- `MODEL_USABLE = gap known ∧ ¬stale ∧ ¬pre_news`;
- `REPO_EV_INFO` (gap ≥ 2c) and `REPO_EV_USABLE` (usable ∧ gap ≥ 2c);
- `S660_1_VETO_SHADOW` (NBA ∧ 0.80 ≤ mid < 0.90 ∧ steam DOWN ∧ usable ∧ gap < 2c ∧ width ≤ 5c);
- `BOOK` ∈ {FRESH ≤ 10 min, STALE, NOT_EVALUATED};
- `BOOK_MOVE_AGAINST`.

`verdict` = BLOCK if any BLOCK/EXCLUDE code fires, else HOLD_REQUOTE if any hold fires, else PASS. **`p_leg` = mid** (0.85 cap in play). It is never `model_p` (Python test `test_p_leg_never_model`; fixture 16).

### 3.3 Output row (`cla715.niche_live_gate.v2`)

`schema, leg, sport, market, side, ask, bid, ask_submit, mid, width_c, quote_age_min, steam_c, steam, model_p, model_gap_c, model_age_min, overclaim_log, flags{…}, holds[], verdict, p_leg, selection_effect ("none_shadow_only"), ctx`.

Ticket row (`cla715.niche_live_gate.v2.ticket`, Python `ticket_audit`):

`builder ("kalshi"|"dabble"), n_legs, stake_usd, p_ticket_mid = Π p_leg, model_overclaim_x = exp Σ overclaim_log, expected_misses_mid = Σ(1 − p_leg), blocked_legs[], held_legs[], s660_1_count, max_legs_per_game, dabble_16_ok, ticket_verdict`.

**v2 changes from CLA-660 v1:**

- an explicit `verdict`;
- `MODEL_USABLE` and `REPO_EV_USABLE`;
- the `*PROT` floor read on `ask_submit`;
- the `ctx` passthrough;
- injury hold limited to player props;
- ticket `expected_misses_mid`, `blocked_legs`, `max_legs_per_game` and `ticket_verdict`.

### 3.4 Unit tests (`g715_fixtures.jsonl`, 16 cases, **16/16 pass** in jq)

| Case | Asserts |
|---|---|
| 01 pass clean | PASS, no holds, steam FLAT, `p_leg` 0.905 |
| 02 NCAAB | BLOCK `BLOCK_LIVE_EXCLUDED_SPORT` |
| 03 soccer | BLOCK `BLOCK_NON_CORE_SPORT` |
| 04 YES prop, not `*PROT` | BLOCK `BLOCK_YES_PROP_WITHOUT_PROT` |
| 05 `*PROT` YES at 95c | BLOCK `BLOCK_PROT_YES_UNDER_96C` |
| 06 `*PROT` YES at 97c | PASS, `p_leg` 0.965 |
| 07 in play | BLOCK, `p_leg` 0.85, `IN_PLAY_AT_SUBMIT` |
| 08 10c wide | BLOCK `EXCLUDE_WIDE_QUOTE`, `width_c` 10 |
| 09 one-sided book | HOLD_REQUOTE `HOLD_NO_QUOTE`, `p_leg` null |
| 10 quote 100 min old | HOLD_REQUOTE `REQUOTE_STALE_QUOTE` |
| 11 label changed 10 min ago | HOLD_REQUOTE `HOLD_NEWS_20MIN`, `MODEL_PRE_NEWS`, EV not usable |
| 12 prop, injury not found | HOLD_REQUOTE `HOLD_INJURY_NOT_EVALUATED` |
| 13 NBA 85c, −3c steam, model at mid | PASS with `S660_1_VETO_SHADOW` true |
| 14 same, model 800 min old | `MODEL_STALE`, S660-1 false |
| 15 steam window 30 min | steam NOT_EVALUATED, S660-1 false |
| 16 model 4.5c above mid | PASS, `REPO_EV_USABLE` true, `p_leg` = mid |

The Python port runs the same fixtures, plus `test_p_leg_never_model` and `test_ticket_audit_dabble_16`, via `python3 -m unittest research/claude_architect/reports/CLA-715_scripts/cla715_niche_live_gate.py`. It needs approval to run here, so it has not been run.

## 4. Results on the placed panel

### 4.1 Gate verdicts (7,358 ticket-legs)

| Verdict | Ticket-legs |
|---|---:|
| BLOCK | 3,179 |
| HOLD_REQUOTE | 3,259 |
| PASS | 920 |

| Hold code | Ticket-legs |
|---|---:|
| `REQUOTE_STALE_QUOTE` (tracker cadence; see §2) | 5,017 |
| `HOLD_INJURY_NOT_EVALUATED` | 4,341 |
| `HOLD_NO_QUOTE` | 3,485 |
| `BLOCK_YES_PROP_WITHOUT_PROT` | 1,428 |
| `BLOCK_LIVE_EXCLUDED_SPORT` | 1,173 |
| `BLOCK_PROT_YES_UNDER_96C` | 888 |
| `BLOCK_IN_PLAY_ON_PREGAME_TICKET` | 232 |
| `EXCLUDE_WIDE_QUOTE` | 20 |

`HOLD_INJURY_NOT_EVALUATED` is mostly NHL props (no tracker label) and unquoted legs. `HOLD_NO_QUOTE` covers the unquoted `*PROT` and early-December legs. Most holds here are artefacts of tracker cadence and coverage. At live submission, the placer supplies a live quote and the injury check, so only the BLOCK codes carry over unchanged.

### 4.2 Hard blocks (unique legs; `q1u_rules_unique.json`)

See the executive summary table. Reading:

- Each block code's legs ran below the ask they were bought at.
- The legs the gate would have left ran at the ask (+0.44 pp, 2,362 legs, 13 dates).
- These rules are already standing orders. This replay measures how much they were worth on real placements and confirms that the engine encodes them correctly.
- `BLOCK_YES_PROP_WITHOUT_PROT` is the weakest (−0.9 pp). It exists to buy protection, not because those legs hit less.

### 4.3 Calibration bands (unique legs, ask 0.80–0.99; `q5_calibration.json`)

| Band | Rule-clean n | Hit | Ask | Gap | Blocked n | Hit | Ask | Gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 80–84c | 278 | 0.813 | 0.825 | −1.2 | 243 | 0.803 | 0.823 | −2.0 |
| 85–89c | 758 | 0.888 | 0.873 | +1.5 | 502 | 0.859 | 0.873 | −1.4 |
| 90–95c | 929 | 0.926 | 0.922 | +0.3 | 753 | 0.887 | 0.922 | **−3.5** |
| 96–99c | 169 | 0.982 | 0.975 | +0.7 | 31 | 0.936 | 0.965 | −2.9 |
| **All** | 2,134 | Brier 0.0863 | | **+0.60** | 1,529 | Brier 0.1160 | | **−2.54** |

On the 1,330 rule-clean legs with an as-of quote, the mid averaged 0.8635 against an ask paid of 0.8724 and a hit rate of 0.8774. The ask paid is the better-calibrated anchor at placement (+0.5 pp), and the older tracker mid is about 1.4 pp low. That matches the CLA-660 rule: rank and price by the **freshest** quote.

### 4.4 Soft signals at placement (`q2_soft.json`, `q3_nba_evu.json`)

All residuals vs ask paid, game-clustered:

| Signal (quoted legs, 80–99c) | Ticket-legs | vs ask | z | Reading |
|---|---:|---:|---:|---|
| Steam DOWN, rule-clean | 57 | +1.6 pp | 0.34 | null |
| Steam UP, rule-clean | 59 | +1.9 pp | 0.35 | null |
| Steam DOWN, NBA (all) | 56 | −4.3 pp | −0.71 | direction of S660-1, n tiny |
| Steam DOWN, NCAAB | 28 | −12.1 pp | −0.95 | blocked anyway |
| Quote age ≤ 30 min, clean | 484 | −1.2 pp | −0.48 | null |
| Quote age > 90 min, clean | 753 | +2.0 pp | 1.26 | null; the live re-quote absorbs it |
| Model age < 60 min | 598 | −2.1 pp | −1.02 | null |
| Model age ≥ 720 min | 710 | +2.3 pp | 1.42 | null (CLA-660 had the opposite sign) |
| NBA `REPO_EV_USABLE` (ticket-legs) | 517 | +2.9 pp | 1.61 | copy-inflated |
| NBA `REPO_EV_USABLE` (**unique**) | 325 | +1.6 pp | 0.87 (date z 0.85) | null |
| NBA `REPO_EV_USABLE`, H1 / H2 (unique) | 75 / 250 | +3.5 / +1.1 pp | 0.77 / 0.53 | null |
| NCAAB `REPO_EV_USABLE` | 307 | −5.7 pp | −1.08 | blocked anyway |
| NHL `REPO_EV_USABLE` | 76 | −0.4 pp | −0.05 | null |
| Walk-forward offset `ask + b·gap` (NBA usable EV, 7 test dates, 1,049 legs) | | ΔBrier +0.00004 | 0.65 | **worse than the ask**; b shrinks 0.275 → 0.131 |
| S660-1 at placement (unique) | 10 | −18.4 pp | −1.27 | family look #3; shadow |

**Copy-inflation trap (new).** A placed leg sits on 1.7 tickets on average and on up to 13; 222 legs sit on 5 or more. NBA `REPO_EV_USABLE` went from z 2.93 vs mid on ticket-legs to date z 1.85 on unique legs. Its per-date residual sums are:

| Date | Dec 10 | Dec 18 | Dec 16 | Dec 23 | Other 7 dates |
|---|---:|---:|---:|---:|---:|
| Sum | +4.02 | +3.71 | −2.73 | +1.41 | between −1.14 and +0.50 |

Game-level clustering does not fix this, because copies share a game. De-duplicate to one row per leg first. Money-weighted (ticket-level) effects belong in §4.5, not in leg z-scores.

### 4.5 Tickets: where the excess misses are (`q6_ticket_misses.json`, `q4_tickets.json`)

| | Ticket-legs | Misses | Expected at ask | Excess |
|---|---:|---:|---:|---:|
| Blocked legs | 3,167 | 544 | 425.3 | **+118.7** |
| Rule-clean legs | 4,066 | 503 | 491.0 | +12.0 |
| All (190 tickets) | 7,233 | 1,047 | 916.3 | +130.7 |

- 189 of 190 tickets missed at least one leg. In 34 of them every miss was a blocked leg; 155 also missed a clean leg.
- Fully covered tickets (131, mean 35.7 legs): 1 won against 5.16 expected from the ask product.
  - 0 blocked legs: 10 tickets, 0 won, 0.30 expected.
  - 2+ blocked legs: 120 tickets, 1 won, 4.64 expected.
- Overclaim tercile (`model_overclaim_x` from entry-time `model_p` / ask):

  | Tercile | `model_overclaim_x` | Won | Expected at ask |
  |---|---|---:|---:|
  | Low | 0.17–1.00 | 1 / 43 | 2.11 |
  | Mid | 1.00–2.02 | 0 / 44 | 2.79 |
  | High | 2.03–11.4 | 0 / 44 | 0.26 |

  The mean is 2.17× over the ask product. Overclaim does not sort ticket outcomes in this sample. The line stays a print.

What this means for combo efficiency: the gate removes about 91% of the excess leg misses. A 36-leg ticket still carries about 4.8 expected misses even at fair prices, so ticket length dominates. The audit should print `expected_misses_mid` next to `p_ticket_mid`. This is a print, not a new rule: Blaine sets the ladder rungs.

### 4.6 Dec 28 forward shadow seed (`shadow_cla715_dec28.jsonl`)

975 legs (NBA 450, NCAAB 388, NHL 137), as of each leg's last tracker quote by 07:20 PT:

| Field | Count |
|---|---:|
| BLOCK | 564 |
| HOLD_REQUOTE | 121 |
| PASS | 290 |
| PASS in the 85–99c band | 127 |
| `EXCLUDE_WIDE_QUOTE` | 162 |
| `BLOCK_YES_PROP_WITHOUT_PROT` | 166 |
| `REPO_EV_USABLE` | 447 |
| S660-1 | 0 |

Steam is NOT_EVALUATED on all 975 rows, because the tracker had about 1.3 quotes per leg by morning. Re-run F1 after the afternoon slots to fill steam. No outcomes are read. Post-mortem joins `y` after settlement, once the Backtest 05 rules allow it.

## 5. How each consumer reads the shadow row

| Consumer | Reads | Never reads |
|---|---|---|
| **Kalshi parlay builder** | Drop `verdict == BLOCK`. On `HOLD_REQUOTE`: re-fetch the Kalshi quote (and ESPN after 20 min), then re-run `evaluate`. Rank by `p_leg` with the CLA-356..391 entity and game caps. If the safer rung of a player is at its exposure cap, **switch to a different player**, never a tighter rung on the same player | `model_p`, `model_gap_c`, `REPO_EV_*`, `steam`, `S660_1_VETO_SHADOW` (shadow only) |
| **Protected star floors** | `BLOCK_PROT_YES_UNDER_96C` on `ask_submit`; 96c+ `*PROT` YES 39/39 on this panel and 90/90 in CLA-660 | `*PROT` steam (no tracker path, so NOT_EVALUATED) |
| **Tail-total / spread boosters** | Same BLOCK set (no NCAAB, no in-play legs on pregame tickets, width ≤ 5c); booster price = `p_leg` | Repo or model uplift (boost = 0) |
| **Right-tail breakouts** (< 80c) | BLOCK codes only. The panel band starts at 80c, so there is no calibration evidence for the tail here | any repo calibration (CLA-196: isotonic tails worse) |
| **Dabble 16-leg builder** | `BLOCK_NON_CORE_SPORT`, `BLOCK_IN_PLAY_ON_PREGAME_TICKET`, `HOLD_NEWS_20MIN`, `HOLD_INJURY_NOT_EVALUATED`; NCAAB stays excluded unless Blaine changes it; `ticket_audit(builder="dabble")` must return `dabble_16_ok = true` (exactly 16 legs). Rank by Dabble engine p (CLA-567), re-quoted first | The Kalshi-only codes (`*PROT`, YES-without-`*PROT`, width, no-quote) do not apply to Dabble legs; model EV never re-ranks (CLA-660 −3 pp) |
| **Pre-bet audit** | Write each leg row and the ticket row into the immutable pre-bet snapshot: `ticket_verdict`, `blocked_legs`, `held_legs`, `p_ticket_mid`, `expected_misses_mid`, `model_overclaim_x`, `s660_1_count`, `max_legs_per_game`, `stake_usd` | `--skip-audit` is never used |
| **Post-mortem** | Join `y` on `leg` + `ctx`. Report residual vs ask by `verdict` and by each code, **on unique legs**; excess-miss split blocked vs clean (§4.5); S660-1 family count | ticket-leg z-scores (copy inflation) |

Pseudocode (Python port: `evaluate`, `ticket_audit`):

```
for leg in pool:
    row = evaluate(gate_input(leg, now=submit_time, live_quote, espn_label, odds_last_update))
    if row.verdict == "BLOCK": drop
    elif row.verdict == "HOLD_REQUOTE": requote (wait 20 min on news); row = evaluate(...); if not PASS: drop
rank PASS legs by p_leg (Kalshi) / engine p (Dabble); caps; capped safer rung -> switch player
ticket = ticket_audit(rows, stake_usd, builder)
assert ticket.ticket_verdict == "PASS" and (builder != "dabble" or ticket.dabble_16_ok)
write rows + ticket to pre-bet snapshot before placement
```

## 6. Promotion criteria (none met; nothing here changes live behaviour)

1. **Engine fidelity (prerequisite for any gate use):**
   - the Python port passes all 16 fixtures plus its two extra tests once `python3` is approved;
   - the jq and Python outputs are identical on `placed_gate_input.jsonl` (7,358 rows).
2. **Gate as a pre-bet audit (process, not edge):**
   - forward on Dec 28+ slates, rule-clean placed legs stay within ±2 pp of the ask on unique legs (≥ 500 legs, 10+ dates);
   - blocked-code legs placed anyway (if any) run below the ask.

   Blaine reviews before the audit is wired into any live tool.
3. **Any soft signal** (steam, `REPO_EV_USABLE`, model age, quote age, book), with all three required:
   - unique-leg walk-forward ΔBrier vs ask < 0 at t ≥ 3.0 on single-contract paper tests;
   - logged in the multiple-testing ledger;
   - no single date carrying more than 25% of the residual.
4. **S660-1/S662-1 family:** CLA-660 §8 unchanged (≥ 300 flagged NBA legs, 15+ dates, ≤ −3 pp vs mid at date t ≤ −3.0, no reversal at 90c+). Looks so far: CLA-660 tracker, CLA-662 tracker, CLA-715 placed (10 legs).
5. **Blaine says yes** before any change to live tickets, Dabble slips or model code.

## 7. Multiple-testing ledger (this brief; `multiple_testing_ledger.jsonl`)

| Family | Count | Best | Verdict |
|---|---:|---|---|
| Q1 hard-rule blocks | 5 | `*PROT` < 96c −5.05 pp (390 unique) | re-confirms standing rules |
| Q2 soft signals | 38 | NBA usable EV z 2.93 (ticket-legs) | null after de-duplication |
| Q3 NBA usable-EV stress + walk-forward | 9 | ΔBrier +0.00004 | null |
| Q4 ticket tables | 8 | 1/131 won vs 5.16 expected | descriptive |
| Q5 calibration bands | 8 | clean +0.6, blocked −2.5 pp | descriptive |
| Q6 excess-miss split | 1 | 118.7 of 130.7 in blocked legs | descriptive |
| S660-1 family look #3 | 1 | 10 legs −18.4 pp | shadow |

Running total for the niche-repo × live/sharp topic: CLA-660's 22 walk-forward arms, 12 ranking arms and about 125 descriptive cells, plus 70 here.

## 8. Limitations

- **Placed-leg overlap:** placed legs are a subset of the tracker legs CLA-660 analysed, over the same dates. This is a deployment-fidelity test (state as of placement, real ask paid, real tickets), not independent confirmation of CLA-660.
- **Coverage:** 53% of graded ticket-legs have an as-of quote. `*PROT` legs and most Dec 21–23 YES ladders have none, so their soft flags are NOT_EVALUATED; the hard rules still apply.
- **Tracker cadence:** about hourly, so the steam window and quote age are coarse. At live submit, the placer's quote replaces `q1`.
- **No book stamps** in this panel, so `BOOK` is NOT_EVALUATED everywhere (CLA-649: the pool has no book stamp).
- **Injury labels:** the tracker has NBA labels only. NHL props are always `HOLD_INJURY_NOT_EVALUATED` in replay, and injury-change times are not logged (`inj_change_t` null), so `HOLD_NEWS_20MIN` cannot fire in replay.
- **Selection:** placed legs were chosen by the production builders. Signals are measured inside that selection.
- **Ticket sample:** 131 fully covered tickets with 1 win. Ticket-level tests have almost no power.
- **Python port unexecuted.** Every number comes from inline `jq`.

## 9. Files (`research/claude_architect/reports/CLA-715_scripts/`)

- `README.md`: every program as run.
- Gate: `g715_gate.jq`, `cla715_niche_live_gate.py`, `g715_fixtures.jsonl`, `g715_fixture_out.jsonl`.
- Panel: `placed_leg_patterns.txt`, `placed_paths.jsonl`, `placed_asof.jsonl`, `placed_gate_input.jsonl`, `placed_gate_out.jsonl`.
- Result tables: `q1_rules.json`, `q1u_rules_unique.json`, `q2_soft.json`, `q3_nba_evu.json`, `q4_tickets.json`, `tickets715.json`, `q5_calibration.json`, `q6_ticket_misses.json`.
- Forward seed: `dec28_paths.jsonl`, `shadow_cla715_dec28.jsonl`.
- `multiple_testing_ledger.jsonl`.
