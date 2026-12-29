# Desk check: `CLA-675_scripts/gate675.py` (v2) against `programs/stage_b_gate_v3.jq` (v3)

Neither Python file was executed (python3 is refused in this runner). The v3 jq stage did run, on
8,924 replay rows (`shadow_research_rebuilt.jsonl`) and on 39 fixture rows (`fixtures/`).

## A. Defects in gate675.py (v2)

| # | Defect | Effect | v3 fix |
|---|---|---|---|
| D1 | `HOLD_BOOK` is terminal; nothing turns it into `DROP_BOOK` | A wide book holds the whole ticket indefinitely, or the operator drops the leg by hand with no record | `book_holds` counter: first look `HOLD_BOOK`, then `DROP_BOOK` (R1a) |
| D2 | `leg_class` is supplied by the caller | A mislabelled `*PROT` YES floor escapes the 96c band (R5); a standard YES prop can be called `prot_yes_floor` | `derive_leg_class()` from the ticker series (`PROT` in series) plus market and side |
| D3 | No `*PROT`-mandatory rule | A standard (non-protected) player YES prop passes on a Kalshi ticket, against the standing order | R11a `DROP_NOT_PROT` on venue kalshi |
| D4 | No player-NO ban on Kalshi | Player NO ceilings ("ceiling traps") pass on Kalshi tickets | R11b `DROP_PLAYER_NO` on venue kalshi (allowed on Dabble) |
| D5 | No 98c upper veto | 99c legs enter tickets (CLA-675 used asks to 0.99; the leg-rules index vetoes 98c+) | R12 `DROP_ASK_GT98` (`ac > 98`) |
| D6 | Float price tests (`width > 0.05 + 1e-9`, `qual < floor`, `cal_p - m > 0.05`) | Latent. jq/IEEE doubles give `(0.94+0.86)/2 = 0.8999999999999999` and `0.95-0.90 = 0.04999999999999993`. With 5c books at a 0.90 floor the tested pairs come out exact, but the floor test can still drop a leg whose mid is exactly the floor at other price pairs | Integer cents: `ac = round(ask*100)`, `m2 = ac + bc`, test `q2 < 2*fc` |
| D7 | Non-core sport raises `ValueError` | One bad row stops the whole batch, and no shadow row is written for the audit | `BLOCK_SPORT_NONCORE` (R0c) row, first rule |
| D8 | NCAAB blocked only through `live_kalshi=True`; `dabble_finalize` has no sport filter | NCAAB (and any non-core row) can land on a Dabble list | `venue` field; NCAAB blocked on kalshi and on dabble unless `include_ncaab`; `dabble_finalize(include_ncaab=False)` filters again |
| D9 | `ADD_LATE` legs still need `t_screen`, `ask_screen`, `bid_screen` (required dataclass fields) | The caller must invent a screen quote for a leg that was not in the screen, and `drift`/`STEAM_AGAINST` are computed on invented numbers | Screen fields nullable; drift and steam flags skip a null screen; `S702_MOVED_IN` marks legs seen but failing at the screen |
| D10 | R9 uses the leg's own `t_screen` | Screen age and pool age are conflated; a leg re-quoted inside an old pool looks fresh | Separate `pool_t` (pool build time) for R9 and `t_screen` for drift |
| D11 | NCAAB `min(cal_p, m)` cap always on | T7b: NCAAB legs dropped only by the cap hit 93.3% (train, 566) and 92.8% (test, 321), calibrated to the mid (matches CLA-691) | Row switch `ncaab_calp_cap` (null/absent = on, so outputs are unchanged; recommended value false) |
| D12 | `gate_ticket` has no per-entity rung logic, no exposure cap, no Protected Picks flag, no stake validation, no NCAAB filter | Cannot enforce "switch player rather than step to a tighter rung" | `assemble_kalshi_ticket()`: safest rung per (game, player); capped entity skipped, tighter rung never taken; `protected_picks: True`; `stake_usd` required and positive; NCAAB filtered |
| D13 | `round()` in shadow fields is Python banker's rounding | Shadow fields can differ by one unit in the last place from a jq logger on .5 ties | `jround()` (half away from zero) everywhere jq rounds |
| D14 | `rfq_pred_log_markup` constants are fixed | The docstring says refit daily on earlier fills; nothing does | Out of scope for v3 (no RFQ logic in this brief); flagged |
| D15 | `HOLD_NEWS` / `HOLD_SHARP` need `m_prev`; with no earlier re-quote `quiet` is False | Fail-open: news or sharp holds never fire on the first placement re-quote | **Not fixed in v3** (same condition `p2 != null`). A logger must take two re-quotes before placement, or treat a null previous quote as quiet. Left as is so v3 outputs match the replay |

## B. Port check: `gate702.py` against `stage_b_gate_v3.jq`, line by line

| Item | jq | Port | Status |
|---|---|---|---|
| Rule order | R0c, R0a, R0, R0n, R11a, R11b, R10, R9, R1a, R6, R7, R5, R12, R1b, KEEP/ADD_LATE | same | match |
| `//` defaults (`floor`, `venue`, `prot_twin`, `include_ncaab`, `book_holds`, `seen_at_screen`, `market`, side) | null **and false** fall back | `jalt()` reproduces null-and-false | match |
| `ncaab_calp_cap` | `!= false` (null keeps the cap on) | `is not False` | match. Note: the form `(.ncaab_calp_cap // true)` would be wrong in jq, because `false // true` is `true`, so the switch could never be turned off |
| Truthiness of `screened` | only null/false are false | `jtruthy()` | match |
| Cent rounding | `round` half away from zero | `jround()` | match |
| `min` of `[cal_p*200, m2]` | numeric min | `min()` | match |
| Leg class | `test("PROT")`, `test("TOTAL")` etc. on the series | substring `in` | match (patterns are plain literals) |
| Flags | 8 flags, same order | same order | match |
| Output keys | 38 keys (the 39 fixture rows carry an extra `fx`, 39 in all) | same 38 keys | match (`test_full_key_set_matches`) |
| Null `ask_place`/`bid_place`/`now`/`pool_t` | jq errors on the row | Python raises `TypeError` | same failure mode; callers must not pass rows without a two-sided placement quote |
| Ticket assembly, Dabble finalize | not in jq | Python only | **No jq reference**; covered only by unit tests (`TestKalshiTicket`, `TestDabble`) |

## C. Data note found while building fixtures

Two real `BLOCK_LIVE` rows (`KXNCAAMBGAME-26DEC10LBSUILST-ILST:yes`, `KXNCAAMBGAME-26DEC16MEMTEX-TEX:yes`) have their last
tracker quote after the leg's `tip`. CLA-675's E0 filter kept quotes with `t < tip` per log row, but the path takes
`tip` from the first row of each leg, so a leg whose tip changed between log rows can carry quotes past its recorded tip.
v3 blocks them (R0), which is the intended behaviour; 29 replay rows are affected.
