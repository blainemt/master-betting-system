# CLA-115 — Pre-Bet Snapshot Immutability and Receipt Verification

- **Author:** Claude (Chief Quant & Pre-Live Auditor), Sat Dec 26 2026, 8:57–9:15 PM PT. Research, specification and prototype only.
- **Not touched:** no SQLite database, WAL or SHM file; no production code; no daemon; no order, RFQ or trading API call; no git state. Files written: this report and `research/claude_architect/reports/CLA-115_scripts/` (prototype, replay outputs). The selftest also wrote throwaway files in a system temp directory.
- **Scope:** the six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Stakes are in dollars.
- **Labels:** **[M]** measured in this run · **[V]** read from a repo file in this run · **[C]** arithmetic on [M]/[V] numbers · **[P]** taken from another report, not re-run · **[H]** design choice or hypothesis that must pass §10 before it is trusted.
- **How numbers were produced:** Python ran in this session, so the prototype was executed (30 of 30 selftests pass) and every [M] number comes from the scripts in `CLA-115_scripts/`. Production files were read, never written.

## Executive summary

1. **A pre-bet receipt chain already exists and is intact, but it does not record what the brief requires.** The production log (`research/preflight/receipts/PREBET_RECEIPTS.jsonl`) held 26 entries at 9:09 PM PT; all 26 links, content hashes and read-only modes verify [M]. Across their 819 leg records: quote (bid and ask) 100%, rules checked 100%, Protected Picks wording 100% of 418 YES player props, **model probability 0%, quote timestamp 0%**, and the game-state evidence was a scoreboard file more than 10 minutes old that said "pre" for 633 legs whose games had already started [M].
2. **Nothing records what Blaine asked for, so "did the ticket match the request" cannot be answered today.** Stake, live-game permission, sport mix and payout target live in prose in `BLAINE_STANDING_ORDERS.md`; the fill row hard-codes `protected_picks: True` [V].
3. **Deliverable: `prebet_chain_v1`,** one hash-chained JSONL with four record types (REQUEST → SNAPSHOT → FILL → VERIFY), a locked writer, a head file, outside pins, and a per-leg block holding model probability, quote, timestamps, rules checked and Protected Picks status (§2–§3). Prototype: `CLA-115_scripts/prebet_chain.py`, 30 of 30 selftests including six tamper cases and 100 concurrent appends [M].
4. **Deliverable: a receipt verifier** with 12 checks (stake, leg set, Protected Picks against the exchange, sport mix, live games, today-only, payout target, price drift) returning MATCH, MATCH_WITH_EXCEPTIONS, MISMATCH or UNVERIFIED (§4).
5. **Replay of tonight's five receipt-bound live fills [M]:** stake, leg set, sport mix and Protected Picks pass on all five. Four ladder tickets filled at **9.5x, 9.9x, 18.4x and 55.0x against requested 100x, 250x, 500x and 1000x** with a logged exception; the snapshot already showed the product of asks could not reach the target (20x, 17x, 52x, 285x). The fifth (`D26LATE_BIG_PROT_5`) is a **MISMATCH under a today-only request**: 44 of 45 legs are Dec 27 markets under a Dec 26 slate label. All five were placed on a BLOCK audit verdict.
6. **Ledger audit, 86 fill rows [M]:** on Dec 26, 20 bot tickets placed 9:16 AM–1:56 PM PT carried `protected_picks: false` and 145 YES player props, none on `*PROT`; from then on every bot ticket had all YES props on `*PROT`. All-in stake was inside the $5.00 band on 35 of 40 Dec 26 tickets. No leg on any row is outside the six core sports.
7. **Walk-forward backtest (21,770 test legs, 14 dates) [M]:** the number the snapshot should certify is `p_true = min(model, mid)` from a quote taken at placement. At a 0.90 floor it selects 5,911 legs hitting 94.2% (gap +0.75pp), against 92.8% for the ask (gap −1.61pp). A walk-forward calibrator adds nothing (Brier +0.00001). A stale quote costs 3.4pp on the 11% of legs whose ask fell 2c or more.
8. **Not shown:** in-game mids are untested as probabilities (all five replayed tickets are market-only numbers); no NFL, NCAAF or MLB legs in the scored panel; `*PROT` quotes not scored. §11 lists every gap.

## 1. What exists today

### 1.1 The v1 receipt path [V]

`research/preflight/prebet_audit.py` (1,567 lines, file time 5:47 PM PT) and `research/live_snipe/fast_parlay_placer.py` (1,116 lines, file time 8:45 PM PT):

| Step | Code | What it does |
|---|---|---|
| Ticket assembled | `fast_parlay_placer.py:981-983` | `{"ticket_id", "venue", "slate_date", "protected_picks": True, "stake", "target_multiple", "legs"}`. The Protected Picks flag is a constant |
| Audit and receipt | `:984-985`, `:709-746` | `audit_ticket_prebet(ticket, sharp_mode="offline")`, then `write_prebet_receipt`. Live runs write to `research/preflight/receipts`, dry runs to a temp directory (`:720-721`) |
| Refusal rule | `:988-989`, `:1000-1004` | Only a standing-rules BLOCK refuses a rung. Any other BLOCK refuses only with `--enforce-audit-pass` |
| Placement | `:760-836` | Collection create with conflict resolution (`:767-768`, which can drop legs **after** the receipt was written), RFQ, accept, read fills, read the combo back from the exchange (`api_check`: leg count, PROT count, sides, `:828-831`) |
| Fill row | `:839-874` | Writes `prebet_receipt_path` and `prebet_audit_verdict` (`:862`), `requested_stake`, `stake`, `protected_picks: True` as a constant (`:852`) |
| Receipt writer | `prebet_audit.py:1452-1497` | Content-addressed file, mode 0444, plus one log line `chain_sha256 = sha256(prev + canonical(entry))` |
| Chain verifier | `prebet_audit.py:1513-1534` | Walks the log; checks each link and each snapshot file that exists |

### 1.2 The production chain tonight [M]

| Item | Value |
|---|---|
| Log entries (9:09 PM PT) | 26, first 8:00:20 PM, last 9:09:09 PM PT |
| Broken links / content-hash failures / files not read-only | 0 / 0 / 0 |
| Snapshot files missing, or on disk but not in the log | 0 / 0 |
| Verdicts | 26 of 26 BLOCK (standing-rules pillar PASS on the ones inspected) |
| Tickets | `D26LATE_PROT_100X` 7 receipts, `_250X` 5, `_500X` 5, `_1000X` 5, `D26LATE_BIG_PROT_5` 4 |
| Receipts bound to a fill row | 5 of 26. The other 21 are earlier re-audits of the same tickets, with no link saying which one replaced which |

The log grew from 22 to 26 entries while this report was being written; counts below use the 26-entry state unless stated.

### 1.3 Coverage of the five fields the brief requires [M]

819 leg records across the 26 receipts.

| Required field | Present | Note |
|---|---:|---|
| Model probability | **0 of 819** | No `model_p`, `p_cal` or `cal_p` on any leg; the audit's `calibrated_model_p` check is BLOCK on every leg |
| Quote (bid and ask) | 819 of 819 | Spread 5c or more on 261 legs (31.9%) |
| Quote timestamp | **0 of 819** | Only the receipt-level audit time exists |
| Start time | 677 of 819 (82.7%) | Missing on 142 legs |
| Game state at audit | 633 legs carry a scoreboard record | On all 633 it was more than 10 minutes old (47 minutes on the receipt inspected) and said "pre" although the start time had passed. A live flag sits on 3 legs |
| Rules checked | 819 of 819 | Per-leg `checks` map |
| Protected Picks status | 418 of 418 YES player props on `*PROT`, all with "designated as protected" in the market rules text | Ticket-level flag is the constant from §1.1 |

### 1.4 Six gaps, each verified in code or data

| # | Gap | Evidence |
|---|---|---|
| G1 | **No request record.** The verifier has nothing to compare a fill with | `requested_stake` and `target_multiple` on the row are the placer's own arguments (`:973`, `:856`) [V] |
| G2 | **No model probability and no quote time in the snapshot** | §1.3 [M] |
| G3 | **Tail truncation is invisible.** Deleting the last N log lines leaves a valid chain; no head or anchor exists | `verify_receipt_chain` only walks what is there (`:1513-1534`) [V] |
| G4 | **A deleted snapshot file passes verification** | `if sp.exists() and not verify_receipt(sp)["ok"]` (`:1531-1533`): a missing file is skipped, not flagged [V] |
| G5 | **No writer lock.** `_last_chain` reads the tail and `write_receipt` appends with no lock (`:1436-1449`, `:1483-1494`); two processes can write the same `prev` and fork the chain | [V]. Not observed tonight (0 broken links) [M] |
| G6 | **Weak fill binding.** The fill row stores a path, not the hash; legs can change between receipt and order (`:767-768`); the run's arguments (for example the fill-ratio floor) are not recorded | [V]. Tonight's five fills had identical leg sets [M] |

On G6: the placer's default refuses a quote below half the target (`--min-fill-ratio 0.5`, `:805-808`, `:1078`). The four ladder fills came in at 4–10% of target, so the floor was lowered for that run. The value used is on neither the receipt nor the row [V]; I could not verify it.

## 2. Design: `prebet_chain_v1`

One append-only JSONL per venue: `research/preflight/chain/prebet_chain_<venue>.jsonl` [H]. One line is one record.

### 2.1 Envelope

```json
{"schema": "prebet_chain_v1", "seq": 17, "type": "SNAPSHOT",
 "ts_utc": "2026-12-27T04:13:19Z", "slate_date": "2026-12-26", "ticket_id": "D26LATE_PROT_100X",
 "payload_sha256": "…", "prev_hash": "…", "record_hash": "…", "payload": { … }}
```

| Type | Written by | When | Payload |
|---|---|---|---|
| `REQUEST` | Whoever relays the instruction (Chief of Staff or main Grok Bot); the placer writes a default one if none exists | Before any snapshot | §2.4 |
| `SNAPSHOT` | Placer, after the final leg set is known | Before the first write call to the venue | §2.5 |
| `FILL` | Placer, after reading fills back from the exchange | After placement | `snapshot_hash`, `request_hash`, `ledger_line`, the fill row |
| `VERIFY` | Verifier | Right after `FILL`; again at settlement if needed | `fill_hash`, result, checks |
| `ANCHOR` | Timer | Every 50 records or 15 minutes, and at end of slate | Head `seq` and hash, record counts by type |

### 2.2 Hash rules

- `canonical(x)` = JSON with sorted keys, separators `,` and `:`, UTF-8, no ASCII escaping, floats rounded to 6 decimals, NaN and infinity refused, any non-JSON value converted to a string.
- `payload_sha256 = sha256(canonical(payload))`.
- `record_hash = sha256(canonical({schema, seq, type, ts_utc, slate_date, ticket_id, payload_sha256, prev_hash}))`.
- `prev_hash` of record 1 is 64 zeros. `seq` starts at 1 and has no gaps.
- The header binds the payload by hash, so the chain can be verified without parsing payloads, and a payload can later be moved to cold storage without breaking the chain.

### 2.3 Writer rules

1. Open with `O_APPEND`, take an exclusive `flock`, read the last line, build the record, write, `fsync`, then unlock. This closes G5.
2. After each append, replace `<chain>.head` atomically with `{seq, record_hash}`. This closes G3 against accidental or partial truncation.
3. **Pins.** The `SNAPSHOT` record hash and `seq` are copied onto the fill row (`prebet_snapshot_hash`, `prebet_chain_seq`) before the order is sent. The verifier accepts a list of pins; a pin that is absent or at a different `seq` proves rewriting.
4. `ANCHOR` hashes should also leave the box (for example in the nightly results-grading commit message). A full rewrite of the chain and the head file by someone with the code is detectable only through a pin held elsewhere; selftests 11 and 12 show both sides.
5. Nothing is edited. A requote or a leg change writes a new `SNAPSHOT` with `supersedes: <record_hash>`.
6. A `FILL` whose `snapshot_hash` is not an earlier `SNAPSHOT` for the same ticket fails verification.

### 2.4 `REQUEST` payload

```json
{"request_id": "REQ-2026-12-26-07", "requested_by": "owner", "relayed_by": "chief_of_staff",
 "received_ts_utc": "2026-12-27T03:52:00Z", "verbatim": "…exact words if any…",
 "source": ["BLAINE_STANDING_ORDERS.md:490-491"],
 "venue": "kalshi", "slate_date": "2026-12-26",
 "stake_usd": 5.00, "tickets": 4, "target_multiple": 100,
 "live_policy": "pregame_only | live_allowed | live_only", "min_live_games": 0, "max_live_games": null,
 "today_only": true,
 "sports_allowed": ["nba","nfl","nhl","ncaab","ncaaf","mlb"], "sports_required": ["nba","nhl"],
 "protected_picks": true, "leg_floor": 0.85,
 "placer_args": {"min_fill_ratio": 0.5, "max_spread": 0.08, "min_price": 0.80}}
```

Defaults when no explicit instruction exists, each from the standing orders [V]: stake from the dated rule (`:490-491`, $5.00 per ticket on Dec 26; `:436`, $1.00 before that); `live_policy = live_allowed` with today's games only (`:469`, `:473`); `protected_picks = true` (`:517`); sports restricted to the six. `sports_allowed` can never be widened beyond the six by a request: the builder checks the Kalshi series before any label on the leg.

### 2.5 `SNAPSHOT` payload (`prebet_snapshot_v3`): exact per-leg definitions

Ticket level: `venue, ticket_id, slate_date, snapshot_ts_utc, request_hash, supersedes, stake_usd, target_multiple, posted_multiple` (1 / product of asks), `joint_p_true_independent` (product of `p_true`), `protected_picks{enabled, yes_player_props, yes_player_props_prot, prot_legs, prot_text_verified}`, `counts{legs, by_sport, live_legs, live_games, pregame_legs, phase_unknown, yes_legs, no_legs}`, `rules[]`, `verdict`, `thresholds` (the full table from §3, so a later reader knows what was applied).

Per leg:

| Block | Field | Definition |
|---|---|---|
| identity | `ticker`, `side`, `series`, `sport` | Sport comes from the series prefix (`KXNBA`, `KXNFL`, `KXNHL`, `KXNCAAMB`/`KXNCAAB`, `KXNCAAF`, `KXMLB`). Any other Kalshi series is `noncore:<series>` whatever the leg's own label says |
| | `is_player_prop`, `family`, `rung`, `game_key` | Family = player token, base series (PROT stripped), side. Rung = last ticker segment |
| `quote` | `ask`, `bid` | Side prices in dollars per contract from the market GET |
| | `mid`, `spread` | `(ask + bid)/2` (null if the bid is missing or 0); `ask − bid` |
| | `quote_ts_utc`, `quote_source`, `quote_age_s` | Time of the GET that produced the prices. Never a file time |
| `model` | `p_raw`, `p_cal`, `p_cal_field`, `cal_source`, `model_source`, `generated_ts_utc`, `via_twin` | First present of `p_cal`, `model_p_cal`, `cal_p`, `alt_ladder_cal_p`, `cal_use`; raw = `model_p`. A `*PROT` leg with no number may take the base-series twin's, marked `via_twin` |
| `p_true` | `value`, `source`, `tier` | Pregame with a model: `min(model, mid)`, tier B (A once the segment is certified). Pregame, no model: `mid`, tier C. Live with a cleared live rule: `min(live_p, mid)`, tier L1. Live otherwise: `mid`, tier L0. No two-sided quote: null, tier U. The ask is a price and is never used as a probability (§7) |
| `timing` | `tip_ts_utc`, `tip_source`, `phase`, `state`, `state_ts_utc` | Phase is derived: `final` if the state says so; `live` if state is `in`, or the leg is flagged, or `tip ≤ snapshot time`; else `pregame`; `unknown` with no start time |
| `protected` | `prot_series`, `leg_flag`, `rules_text_protected`, `rules_secondary_sha256` | Series ends in `PROT`; the market's `rules_secondary` contains "designated as protected"; hash of that text |
| `rules` | `[{id, status, detail}]` | §3 |
| | `status` | Worst rule status on the leg |

## 3. Rules checked and thresholds

Status values are PASS, FLAG, BLOCK, UNVERIFIED, as in the existing audit. As today, only standing-rule BLOCKs (marked **S**) refuse a ticket; the others are recorded and drive a swap, never a wait [P, CLA-097 §8].

| Rule | Test | Status |
|---|---|---|
| **S** `L01_CORE_SPORT` | Sport in the six | BLOCK otherwise (soccer, tennis, UFC and anything else) |
| **S** `L02_TODAY_ONLY` | Ticker date equals the request's slate date | BLOCK if different; UNVERIFIED if the ticker has no date |
| **S** `L03_YES_PROP_PROT` | A YES player prop is on a `*PROT` series | BLOCK otherwise; repair is the PROT twin, else another player |
| `L04_PROT_TEXT` | A `*PROT` market's rules text says protected | BLOCK if it does not; UNVERIFIED if the text is absent |
| `L05_QUOTE_TWO_SIDED` | Bid and ask both present | BLOCK otherwise |
| `L06_QUOTE_FRESH` | Quote age ≤ 120 s / ≤ 1,800 s | PASS / FLAG / BLOCK; UNVERIFIED with no timestamp |
| `L07_SPREAD` | Spread ≥ 0.03 / ≥ 0.05 | FLAG / BLOCK [P, CLA-097 §4.1] |
| `L08_MODEL_P` | A model probability is present | FLAG if not (the mid is recorded, tier C or L0) |
| `L09_MODEL_OVER_MID` | Model minus mid > 0.02 | FLAG; `p_true` is already the mid |
| `L10_PHASE_KNOWN` | Start time present | UNVERIFIED otherwise |
| `L11_LIVE_STATE_FRESH` | Live leg has a game state ≤ 90 s old | FLAG if older; UNVERIFIED if none |
| `L12_NOT_FINAL` | Game not final | BLOCK |
| `L13_P_TRUE_FLOOR` | `p_true ≥` the request's `leg_floor` | BLOCK below; UNVERIFIED if `p_true` is null |
| **S** `T01_STAKE_USD` | Ticket stake equals the requested dollars | BLOCK otherwise |
| **S** `T02_PROTECTED_PICKS_ON` | Kalshi ticket has Protected Picks enabled | BLOCK otherwise |
| **S** `T03_ALL_YES_PROPS_PROT` | Every YES player prop is `*PROT` | BLOCK otherwise |
| **S** `T04_SPORT_MIX` | No non-core sport; nothing outside `sports_allowed`; every `sports_required` sport present | BLOCK / BLOCK / FLAG |
| **S** `T05_LIVE_POLICY` | `pregame_only`: no live legs. `live_only`: all live. `live_allowed`: live games ≤ `max_live_games` | BLOCK / FLAG / FLAG |
| **S** `T06_DABBLE_16` | A Dabble slip has exactly 16 legs | BLOCK otherwise; repair is replacement from the pool, never a shorter slip |
| `T07_POSTED_REACHES_TARGET` | Product of asks pays at least the requested multiple | FLAG otherwise: the request cannot be met at posted prices |
| `T08_NO_DUPLICATE_MARKET` | No market twice on one ticket | BLOCK |
| **S** `T09_SAFER_RUNG_AT_CAP` | If a safer rung of the same family (lower N for YES N+, higher N for NO) is at its exposure cap, this ticket must not hold a tighter rung | BLOCK; repair is **switch player**, never the tighter rung |
| `T10_LEG_EXPOSURE_CAP` | Leg already on 2 tickets this wave | BLOCK; switch player |

`T09` and `T10` read a wave exposure index (`ctx["family_rungs"]`, `ctx["exposure"]`) that the wave builder must supply; the fast placer's shared-leg cap (`--shared-leg-cap`, `fast_parlay_placer.py:1073-1076`) is the existing source [V].

## 4. Receipt verifier

Input: the `REQUEST` payload, the bound `SNAPSHOT` payload, the fill row. Output: `{result, checks[]}`.

| Check | Test | Outcome |
|---|---|---|
| `R01_SNAPSHOT_BOUND` | A snapshot is bound; it predates the fill; gap ≤ 120 s | FAIL if none or later than the fill; FLAG if older than 120 s |
| `R02_LEGS_MATCH` | (ticker, side) set of the fill equals the snapshot's; the exchange's combo leg count equals it | FAIL otherwise |
| `R03_STAKE_USD` | All-in dollars, summed over every fill of the ticket, inside −10% / +4% of the request ($4.50–$5.20 on $5.00) | FAIL above the band (the Dec 10 double-fill case, standing orders `:343`, and the $5.20 cap at `:369` [V]); FLAG below |
| `R04_PROTECTED_PICKS` | Ticket flag true; every YES player prop on `*PROT`; the exchange's PROT leg count equals the row's | FAIL on any; UNVERIFIED with no exchange read-back |
| `R05_SPORT_MIX` | As `T04`, on the placed legs | FAIL / FLAG |
| `R06_LIVE_GAMES` | Snapshot phase counts against `live_policy`, `min_live_games` | FAIL, FLAG, or UNVERIFIED when any phase is unknown |
| `R06b_TODAY_ONLY` | Every ticker date equals the slate date | FAIL otherwise |
| `R07_PAYOUT_TARGET` | Filled multiple ≥ requested | PASS; EXCEPTION if short and the row carries an explicit under-target reason; FAIL if short and silent (standing orders `:501`, `:517` [V]) |
| `R07b_FILL_TO_FAIR` | Row's fill/fair ≥ 0.60 | FLAG below |
| `R08_PRICE_DRIFT` | Any leg's ask moved ≥ 0.02 between snapshot and fill row | FLAG |
| `R09_PLACED_ON_VERDICT` | Snapshot verdict was PASS | FLAG otherwise |
| `R10_DABBLE_16` | Dabble: exactly 16 placed legs | FAIL otherwise |

`result` = MISMATCH if any FAIL; else MATCH_WITH_EXCEPTIONS if any FLAG or EXCEPTION; else UNVERIFIED if any UNVERIFIED; else MATCH. A MISMATCH never undoes or delays anything (the bet is placed). It is written to the chain, put at the top of the placement report, and named to Blaine with the failed check, which is what "never silently skip a requested directive" (`:506`) asks for [V].

## 5. Prototype and tests [M]

`CLA-115_scripts/prebet_chain.py` (standard library only): `append`, `verify_chain`, `build_leg`, `build_snapshot`, `verify_fill`, `--selftest`, `--verify-chain`.

```
python3 research/claude_architect/reports/CLA-115_scripts/prebet_chain.py --selftest      # 30 of 30 passed
```

| Tests | What they show |
|---|---|
| 01–05 | A clean REQUEST → SNAPSHOT → FILL → VERIFY chain verifies; `p_true = min(model, mid)`; an unmodelled leg records the mid as tier C |
| 06 | An edited quote inside a payload: `PAYLOAD_HASH_MISMATCH` |
| 07 | A forged record with its own hashes recomputed: the next record's `PREV_HASH_MISMATCH` |
| 08, 10 | A deleted middle record (`SEQ_GAP`); swapped records |
| 09 | A truncated tail: `HEAD_MISMATCH` |
| 11, 12 | Tail and head file both rewritten: passes with no pin (stated limit), caught with a pin |
| 13 | A fill bound to a snapshot that is not in the chain |
| 14–20 | Non-PROT YES prop; soccer leg labelled "nba"; next-day game; live leg on a pregame-only request; 6c spread; $10 against a $5.00 request; Protected Picks off |
| 21, 22 | NO 14+ behind a capped NO 16+ is blocked (switch player); the reverse is allowed |
| 23 | Dabble slip with 15 legs blocked |
| 24–29 | Verifier: double fill ($9.94 on $5.00); a leg dropped after the snapshot; under-target with and without a logged exception; exchange PROT count different from the row; fill with no snapshot |
| 30 | 100 appends from 4 processes at once leave one valid 100-record chain |

## 6. Real-data replay [M]

### 6.1 The five receipt-bound fills of Dec 26

Each production receipt's ticket snapshot was rebuilt as a v3 `SNAPSHOT` at the receipt's audit time, with a `REQUEST` reconstructed from the standing orders ($5.00, live allowed, today only, Protected Picks on, six sports) and the fill row as `FILL`. The time-ordered replay chain (`out/prebet_chain_2026-12-26_replay.jsonl`, 20 records) verifies.

| Ticket | Legs (mix) | Live legs / games | Snapshot → fill | Stake (all-in) | YES props on PROT (exchange) | Requested | Product of asks | Filled | Result |
|---|---|---|---:|---:|---|---:|---:|---:|---|
| `D26LATE_PROT_100X` | 16 (NBA 8, NHL 8) | 16 / 4 | 107 s | $5.00 | 8 of 8 (8) | 100x | 20.0x | 9.50x | MATCH_WITH_EXCEPTIONS |
| `D26LATE_PROT_250X` | 15 (NBA 8, NHL 7) | 15 / 4 | 35 s | $5.00 | 8 of 8 (8) | 250x | 17.5x | 9.90x | MATCH_WITH_EXCEPTIONS |
| `D26LATE_PROT_500X` | 21 (NBA 12, NHL 9) | 21 / 4 | 33 s | $5.00 | 12 of 12 (12) | 500x | 52.3x | 18.39x | MATCH_WITH_EXCEPTIONS |
| `D26LATE_PROT_1000X` | 25 (NBA 17, NHL 8) | 25 / 4 | 32 s | $4.99 | 15 of 15 (15) | 1000x | 285.5x | 55.04x | MATCH_WITH_EXCEPTIONS |
| `D26LATE_BIG_PROT_5` | 45 (NFL 29, NBA 9, NHL 7) | 1 / 1; 33 unknown | 55 s | $4.98 | 29 of 29 (29) | 100x | 151.8x | 115.44x | **MISMATCH** |

What the verifier adds to what the row already says:

- **Passes on all five:** stake inside the $4.50–$5.20 band; leg set identical between snapshot, fill row and exchange; all YES player props on `*PROT` with the exchange confirming the count; only core sports.
- **Payout request missed on four, and knowable before the RFQ.** `T07` shows the product of asks at snapshot time was 5.0, 14.3, 9.6 and 3.5 times short of the request on the 100x, 250x, 500x and 1000x tickets. The fills came in at 3.7–9.5% of the requested multiple. The rows carry an explicit under-target reason, so the result is EXCEPTION, not FAIL. Row fill/fair was 0.38, 0.57, 0.34, 0.18, all under the 0.60 floor.
- **Every leg on the four ladder tickets was in play** (start time before the audit) with no model probability (tier L0) and no fresh game state. The receipts' own scoreboard evidence said "pre".
- **Joint hit probability [C].** With the mid as the leg probability and legs treated as independent: 3.7%, 4.8%, 1.4% and 0.22% for the 100x, 250x, 500x and 1000x tickets. Same-game legs are correlated and in-game mids are untested as probabilities, so these are orientation figures, not estimates to trade on.
- **Spread.** 16 of the 77 ladder legs had a spread of 5c or more and 13 more had 3–4c. On `D26LATE_BIG_PROT_5` it was 28 and 8 of 45, with a mean ask of 0.895 against a mean mid of 0.817.
- **Quotes moved between snapshot and fill row** by 2c or more on 1 leg of the 250x ticket, 2 of the 500x, 3 of the 1000x and 10 of the 100x (the ticket with the 107 s gap; one leg went from 0.76 to 0.61).
- **`D26LATE_BIG_PROT_5` fails `R06b_TODAY_ONLY`:** 44 of 45 legs are on Dec 27 markets while the row's slate date is Dec 26. Either the slate label is wrong (a next-day ticket placed the night before, which Blaine asked for on Dec 25, `:490`) or the ticket breaks "never next day's games" (`:469`, `:473`). Neither the row nor the receipt says which. That is gap G1.
- **All five were placed on a BLOCK verdict.** The cause on every leg is the missing model probability and, on the ladders, the started game.

### 6.2 All 86 `combo_fill` rows in `data/real_kalshi_combos.jsonl`

| | Dec 23 | Dec 25 | Dec 26 |
|---|---:|---:|---:|
| Fill rows (with legs) | 17 (17) | 26 (22) | 40 (40) |
| Legs | 939 | 665 | 1,673 |
| Legs outside the six core sports | 0 | 0 | 0 |
| Bound to a pre-bet receipt | 0 | 0 | 5 |
| `requested_stake` on the row | 0 | 7 | 36 |
| Exchange read-back (`api_check`) on the row | 0 | 0 | 9 |
| YES player props on `*PROT` | 266 of 341 (78.0%) | 152 of 286 (53.1%) | 942 of 1,096 (85.9%) |
| Tickets with one or more non-PROT YES player props | 8 | 10 | 21 |
| Legs with a model probability | 904 | 634 | 1,331 (79.6%) |
| Legs with a bid | 904 | 665 | 741 (44.3%) |
| Legs with a quote timestamp | 0 | 0 | 625 (37.4%) |
| Legs with a start time | 904 | 597 | 1,307 (78.1%) |
| Legs whose start time precedes the fill | 257 (124 flagged live) | 0 of 597 comparable | 0 of 579 comparable; 1,049 of the first 1,628 legs not comparable |
| Legs dated another day than the slate | 0 | 0 | 74 |
| Rows marked under target | 0 | 12 | 24 |

(Three further rows have no slate date. The file also holds 75 `accept_fill` and 47 `accept_fill_reconstructed` rows from earlier formats, not audited here.)

- **Protected Picks on Dec 26.** The 154 non-PROT YES player props sit on 21 tickets: 20 bot tickets placed 9:16 AM–1:56 PM PT, each with `protected_picks: false` and none of its YES props on `*PROT` (145 legs: rebounds 79, threes 56, assists 10), and one manual ticket (9 NFL props). Every bot ticket after 1:56 PM has all YES props on `*PROT`. The coaching note asking for explicit Protected Picks reconciliation on every wave is timed 9:33 AM PT (`:517`) [V]. PROT is read from the ticker series on the row; the row-level flag agrees on all 20.
- **Stake on Dec 26.** 35 of 40 rows are inside the $5.00 band. The five outside: `BOWL20_ML` $0.86 and `BOWL20_SPREAD80` $1.00 (each requested $1.00), `D26_ELYH3Y` $6.26 (requested $6.50), one manual ticket $14.88, one untracked ticket $8.95. Against each row's own `requested_stake`, 35 of 36 are in band; `BOWL20_ML` under-filled by 14%.
- **Stake on Dec 23 and Dec 25.** 15 of 17 and 23 of 26 rows have an all-in above $1.04 ($1.11–$1.50 on 31 of those 38, up to $24.99 on manual tickets) against the $1.00 rule then in force (`:436`). No request is recorded on 36 of those 43 rows, so whether an override applied cannot be checked. I report these as UNVERIFIED, not as violations.
- **Other-date legs.** 30 legs on the two bowl tickets (games Dec 28–Jan 1) and 44 on `D26LATE_BIG_PROT_5` (Dec 27).
- **Live games.** On Dec 26 a start time could be compared with the fill time on only 579 of the first 1,628 legs (36%; the rest have no start field or one that does not parse as a timestamp), and no leg has a live flag, although the four late ladders were entirely in play. Live policy cannot be verified from the Dec 26 rows alone.

### 6.3 Dabble slips: exactly 16

118 JSON files in `research/dabble_tracking/slips/`; 117 hold a leg list; **106 have exactly 16 legs**. The 11 others are ten October–November files (several are candidate lists by name: `initial_top20`, `1q_candidates`, `delivered8`, `delivered12_alt`) and one December file, `2026-12-17_dabble_nbaalt_1419.json` with 8 legs, the same exception CLA-097 found [P]. Legs with a quote timestamp: 97 of 1,833 (5.3%). Legs with a model or blend probability: 1,431 (78.1%). Sports: NBA 830, NHL 800, NFL 115, college football 8, unlabelled 80; none outside the six.

## 7. Walk-forward backtest: which probability the snapshot should certify [M]

**Question.** The snapshot must hold one number per leg that is meant as the true hit probability. Which source should it be, and how fresh must the quote be?

**Data.** `CLA-097_scripts/ft_micro.jsonl` (last quote before the start time for each forward-tracker leg, with bid, ask and production `cal_p`) joined to `research/forward_tracker/results.jsonl`. 31,103 graded legs, 21 dates (Dec 3–25). Every input is from before the start time.

**Split.** Chronological. Dates 1–7 are training only. Each of the 14 test dates (Dec 10–25) is scored with quantities fitted on strictly earlier dates. Test set: 21,770 legs (NBA 11,570 in 89 games; NCAAB 9,143 in 452; NHL 1,057 in 48). No NFL, NCAAF or MLB legs exist in this panel.

**Candidates.** `ask`; `mid`; production `cal_p`; `min(mid, cal_p)` (the `p_true` rule, no fitted parameter); `wf_cell` = mid plus a shrunk correction per sport and 5-point band, `n/(n+200) × mean(hit − mid)` on earlier dates; `wf_select` = per sport, whichever of the four had the lowest Brier score on earlier dates.

Overall, test window. Gap = hit rate minus mean probability; SE game-clustered; Brier difference date-clustered.

| Source | Mean p | Hit | Gap (SE) | Brier | Brier − mid (SE) |
|---|---:|---:|---:|---:|---:|
| Ask | 0.8413 | 0.8317 | −0.96pp (0.36) | 0.12909 | +0.00139 (0.00064) |
| Mid | 0.8263 | 0.8317 | +0.54pp (0.36) | 0.12770 | – |
| Production `cal_p` | 0.8433 | 0.8317 | −1.16pp (0.37) | 0.13301 | +0.00531 (0.00080) |
| `min(mid, cal_p)` | 0.8150 | 0.8317 | +1.67pp (0.36) | 0.12884 | +0.00114 (0.00032) |
| `wf_cell` | 0.8291 | 0.8317 | +0.26pp (0.36) | 0.12771 | +0.00001 (0.00005) |
| `wf_select` | 0.8292 | 0.8317 | +0.25pp (0.36) | 0.12778 | +0.00008 (0.00011) |

What each number admits at a floor (legs, hit rate, gap to the selecting number with SE):

| Floor, sport | Ask | Mid | `cal_p` | `min(mid, cal_p)` | `wf_cell` |
|---|---|---|---|---|---|
| 0.85 all | 12,136 · 90.72% · −1.46 (0.34) | 11,038 · 91.85% · +0.38 (0.33) | 10,701 · 90.51% · −1.63 (0.41) | 9,571 · **92.07%** · +0.88 (0.34) | 11,146 · 91.77% · +0.03 (0.34) |
| 0.90 all | 8,399 · 92.84% · −1.61 (0.37) | 6,950 · 94.07% · +0.23 (0.35) | 7,252 · 92.26% · −2.02 (0.47) | 5,911 · **94.23%** · +0.75 (0.36) | 7,311 · 93.74% · 0.00 (0.34) |
| 0.90 NBA | 3,544 · 91.99% · −1.52 (0.55) | 2,856 · 93.28% · +0.08 (0.52) | 3,057 · 92.93% · −0.59 (0.51) | 2,808 · 93.30% · +0.11 (0.52) | 3,379 · 92.54% · −0.23 (0.50) |
| 0.90 NHL | 321 · 89.72% · −3.33 (1.82) | 229 · 95.20% · +2.96 (1.66) | 315 · 92.70% · +0.10 (1.68) | 229 · 95.20% · +2.97 (1.66) | 187 · 94.65% · +2.68 (1.95) |
| 0.90 NCAAB | 4,534 · 93.74% · −1.55 (0.51) | 3,865 · 94.59% · +0.19 (0.49) | 3,880 · 91.70% · −3.31 (0.76) | 2,874 · 95.06% · +1.21 (0.52) | 3,745 · 94.77% · +0.07 (0.49) |

Three chronological blocks of the test window, floor 0.90 (hit rate, gap): Dec 10–13 ask 92.44% −1.96, mid 94.18% +0.36, min 94.34% +0.94; Dec 14–18 ask 92.83% −1.41, mid 93.87% +0.19, min 94.29% +0.86; Dec 19–25 ask 93.21% −1.43, mid 94.11% +0.16, min 94.10% +0.52. The order is the same in each block except the last, where mid and min tie.

Reliability of `min(mid, cal_p)` on NBA test legs (band, n, mean p, hit, gap with SE): 0.80–0.85, 1,995, 0.824, 81.1%, −1.39 (0.93); 0.85–0.90, 2,308, 0.874, 88.7%, +1.22 (0.66); 0.90–0.93, 1,497, 0.915, 92.5%, +0.98 (0.73); 0.93–0.96, 873, 0.944, 93.1%, −1.26 (0.90); 0.96 and over, 438, 0.967, 96.6%, −0.12 (0.81). No band is more than 1.5 SE from calibrated.

**Quote staleness.** 19,057 test legs have two pre-start quotes (median 65 minutes apart).

| Set | Legs | Hit | vs previous ask | vs last ask | vs last mid |
|---|---:|---:|---:|---:|---:|
| All | 19,057 | 83.53% | −0.68pp (0.39) | −0.55pp (0.39) | – |
| Ask fell 2c or more | 2,053 | 78.47% | **−3.36pp (1.16)** | −0.15pp (1.16) | +1.31pp (1.15) |
| Ask rose 2c or more | 1,585 | 81.77% | +2.32pp (1.23) | −0.82pp (1.22) | +1.08pp (1.21) |

19.1% of legs moved 2c or more between the two quotes. Brier of the previous ask minus the last ask: +0.00039 (SE 0.00019).

**Conclusions.**

1. Record `p_true = min(model, mid)`. It never overstates in any block, and it admits the highest-hitting set at both floors. In NBA and NHL nearly all of the gain over the ask comes from the mid.
2. Do not add a fitted calibrator to the snapshot. `wf_cell` removes the mid's small under-statement but does not improve Brier and admits a slightly lower-hitting set.
3. Production `cal_p` loses to the mid in every sport on Brier and should not be the certified number.
4. Take the quote at placement. An hour-old quote is wrong by 3.4pp on the 11% of legs whose price fell. The 120 s snapshot-to-fill cap (`R01`, `L06`) follows from that and from the 2c-plus moves seen inside 107 s in §6.1.
5. This is the same panel CLA-097 used, re-run in Python on a strict test window. It confirms that report; it is not independent evidence. The NHL rows rest on 48 games.

## 8. Shadow output schema

Two files, written beside the chain while the system runs in shadow [H].

`research/preflight/shadow/prebet_chain_legs_<slate_date>.jsonl`, one row per leg per snapshot:

```
{snapshot_hash, chain_seq, snapshot_ts_utc, venue, ticket_id, request_hash, leg_index, ticker, side, sport,
 series, is_player_prop, family, rung, phase, tip_ts_utc, tip_source, state_ts_utc,
 ask, bid, mid, spread, quote_ts_utc, quote_source, quote_age_s,
 p_raw, p_cal, cal_source, model_source, model_generated_ts_utc, via_twin,
 p_true, p_true_source, p_true_tier,
 prot_series, rules_text_protected, ticket_protected_picks,
 rule_status{L01..L13}, leg_status, ticket_verdict, v1_verdict,
 placed (bool), fill_hash, outcome (null until graded), void (bool)}
```

`research/preflight/shadow/receipt_verify_<slate_date>.jsonl`, one row per fill:

```
{fill_hash, snapshot_hash, request_hash, ticket_id, fill_ts_utc, snapshot_to_fill_s,
 requested_stake_usd, all_in_usd, ticket_total_usd, requested_multiple, posted_multiple, filled_multiple,
 legs_snapshot, legs_fill, legs_exchange, legs_added, legs_removed,
 yes_player_props, yes_player_props_prot, prot_legs_row, prot_legs_exchange,
 sport_mix{}, live_legs, live_games, phase_unknown, other_date_legs,
 legs_moved_2c, joint_p_true_independent, checks{R01..R10}, result, v1_verdict, chain_ok}
```

A nightly job joins settlement and writes, per sport and tier: hit rate, `hit − p_true`, `hit − ask`, Brier of `p_true`, mid, ask and model, with game-clustered errors. Voided Protected legs are counted separately and left out of hit rates.

## 9. Integration plan (proposed; nothing was changed)

```
on request (relay or default):
    req = build_request(...)                                   # §2.4
    r   = chain.append("REQUEST", req)

placer, per rung:
    legs    = refresh(legs); stamp quote_ts_utc on each leg     # today no leg has one (§1.3)
    legs    = resolve_collection_conflicts(legs)                # move before the snapshot, or re-snapshot
    snap    = build_snapshot(ticket, r.hash, req, now, ctx)     # ctx: tips, states, twin model, exposure index
    s       = chain.append("SNAPSHOT", snap)
    if any standing-rule BLOCK in snap: repair (PROT twin / switch player / replace to 16), new snapshot
    place(); row.prebet_snapshot_hash = s.hash; row.prebet_chain_seq = s.seq
    f       = chain.append("FILL", {snapshot_hash: s.hash, request_hash: r.hash, fill: row})
    v       = verify_fill(req, snap, row, prior_all_in=sum of earlier fills of this ticket)
    chain.append("VERIFY", {fill_hash: f.hash, verification: v})
    report v.result first; on MISMATCH name the failed checks
timer: chain.append("ANCHOR", head); copy the head hash off the box
```

Changes, in order of value:

1. Add `research/preflight/prebet_chain.py` from the prototype. Keep the v1 receipt files; store each one's `content_sha256` inside the v3 snapshot so both trails agree.
2. Write `REQUEST` records. Until a relay does it, the placer writes the default request from §2.4 and marks `requested_by: "default_from_standing_orders"`.
3. In `fast_parlay_placer.py`: stamp the fetch time on every leg in `refresh_leg`; pass start times and the state-tape tail to the snapshot; take the snapshot after conflict resolution; put the hash and `seq` on the fill row (`log_fill`, `:850-864`); replace the constant `protected_picks: True` at `:852` with the exchange read-back from `api_check`.
4. Record the run's arguments (`min_fill_ratio`, `max_spread`, `min_price`, ladder) in the request's `placer_args`.
5. Fix `verify_receipt_chain` so a missing snapshot file is a failure (`prebet_audit.py:1531-1533`).
6. Carry a model probability onto `*PROT` and live candidate legs through the twin lookup (CLA-099 ticket K1 and CLA-097 §5 [P]); without it every snapshot is tier C or L0 and every v1 verdict is BLOCK, as tonight.

Cost: a snapshot is a pure function with no I/O. The replay built and chained 5 tickets (122 legs, 20 records, 409 KB) inside a script that finished in a few seconds including reading the 25 MB ledger; the snapshot build was not timed on its own, so the 150 ms target in §10 is still to be measured.

## 10. Promotion and kill criteria

| Stage | Entry test | Evidence needed |
|---|---|---|
| S0 shadow (now) | Selftest 30 of 30; replay chain verifies | Done in this run |
| S0 → S1 chain live beside v1 | Integrity and coverage | 5 slate dates and 100 snapshots. `verify_chain` clean every night with head and fill-row pins; 0 forks under concurrent placers. Per-leg coverage: quote timestamp ≥ 99%, start time ≥ 99%, phase known ≥ 99%, model probability or an explicit tier C/L0 label 100%. Snapshot build p95 ≤ 150 ms per ticket; no placement delayed |
| S1 → S2 verifier reports first | Agreement | 50 fills. Zero false MISMATCH on hand review; every under-target fill carries an exception; a `REQUEST` record precedes 100% of snapshots; 100% of fills carry the snapshot hash |
| S2 → S3 standing-rule BLOCKs enforced from v3 | Same refusals as v1 plus the new ones | 3 slate dates with `T05`, `T09`, `T10`, `L02` as FLAG to confirm the request and exposure inputs are complete; then BLOCK. `T01–T04`, `T06`, `L01`, `L03` enforce from day one, as they already do in v1 |
| S2 → S3 `p_true` as the certified probability and floor | Calibration per sport, fresh dates | 14 fresh dates and a game-clustered SE ≤ 0.75pp at `p_true ≥ 0.85` (about 1,550 NBA, 2,650 NCAAB or 2,700 NHL legs [P, CLA-097 §11]). Pass if the 90% lower bound of `hit − p_true` is above −1.0pp, Brier of `p_true` is not worse than the ask's by more than one date-clustered SE, and the `p_true`-selected set hits at least as often as the ask-selected set. NFL, NCAAF and MLB each need their own pass; until then their legs are labelled tier B or C and never tier A |
| Live tier L0 | Not promotable from this report | Needs a graded panel of in-game mids (CLA-100 [P]); until then live legs are recorded as market-only numbers |
| Kill | Rolling 14 dates | `hit − p_true` below −2.0pp on five consecutive slate dates in a sport: that sport's floor reverts to shadow. Any unexplained chain failure: stop trusting the chain for that slate, fall back to v1 receipts, investigate before the next wave |

## 11. Not verified, limits, and defaults chosen

**Not verified**

- The value of `--min-fill-ratio` used for the four ladder fills, and the exact instruction behind the five late tickets. The requests in §6.1 are reconstructed from the standing orders.
- Whether the Dec 23 and Dec 25 stakes above $1.04, the two bowl tickets, and the Dec 27 legs on `D26LATE_BIG_PROT_5` were explicitly requested.
- In-game mids as probabilities (tier L0). The joint probabilities in §6.1 depend on them and on independence.
- No `*PROT` quote, no NFL, NCAAF or MLB leg, and no placed ticket is in the backtest panel.
- The prototype's prop detection is by ticker shape. It agreed with the exchange's PROT count on all five replayed tickets; it has not been checked on MLB or NCAA props.
- The 75 `accept_fill` and 47 `accept_fill_reconstructed` rows, and tickets placed outside the fill ledger, were not audited.
- The replay stamps each snapshot at the v1 receipt's audit time; the true quote times are unknown, which is itself finding G2.

**Limits of the design**

- A hash chain proves order and non-modification relative to a pin. Someone who can rewrite the chain, the head file and every pin can still rewrite history. Fill rows and off-box anchors make that require touching several systems.
- The verifier checks the ticket against the recorded request. If the request record is wrong, the verification is wrong in the same way.

**Defaults chosen (no question for the owner)**

1. Stake band −10% / +4% around the requested dollars, taken from the recorded $5.20 cap on a $5.00 slip.
2. `live_policy = live_allowed`, today's games only, when no instruction says otherwise.
3. An under-target fill with a logged reason is an EXCEPTION, reported first, not a MISMATCH.
4. The safer-rung rule is enforced as "switch player" and is written into the snapshot rules (`T09`); it is in this brief but I did not find it in `BLAINE_STANDING_ORDERS.md` [V].

## Appendix: reproduction and file states

```
python3 research/claude_architect/reports/CLA-115_scripts/prebet_chain.py --selftest
python3 research/claude_architect/reports/CLA-115_scripts/run_real.py       # v1 chain check, coverage, ledger audit, Dabble 16 -> out/run_real_summary.json
python3 research/claude_architect/reports/CLA-115_scripts/run_detail.py     # stake and PROT detail; time-ordered replay chain -> out/prebet_chain_2026-12-26_replay.jsonl
python3 research/claude_architect/reports/CLA-115_scripts/backtest.py       # walk-forward -> out/backtest_summary.json
python3 research/claude_architect/reports/CLA-115_scripts/prebet_chain.py --verify-chain research/claude_architect/reports/CLA-115_scripts/out/prebet_chain_2026-12-26_replay.jsonl
```

`explore1.py` and `explore2.py` are the first read-only looks at the receipts and the ledger. Production file states when read: `fast_parlay_placer.py` 1,116 lines (8:45:09 PM PT), `prebet_audit.py` 1,567 lines (5:47:27 PM PT), `preplacement_gate.py` 4,060 lines, `scripts/place_combo.py` 2,745 lines; `PREBET_RECEIPTS.jsonl` 26 lines and `data/real_kalshi_combos.jsonl` 86 `combo_fill` rows at 9:09 PM PT. Other agents were placing during the run, so later states will differ.
