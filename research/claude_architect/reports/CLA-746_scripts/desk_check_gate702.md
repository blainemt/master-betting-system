# Desk check: CLA-702 `gate702.py` / `test_gate702.py` against `programs/stage_b_gate_v3.jq`

CLA-746 fork, 2026-12-28. This is a read-only check. python3 is refused in this runner, so the Python was traced by hand and never executed. The jq stage was re-run inline.

## Executed checks

- **Fixture parity.** I re-ran the jq stage on all 39 fixtures, wrapped as in the CLA-702 README (`.fx as $fxid | (BODY) | . + {fx:$fxid}`), and wrote the output to `dc_fx_rerun.jsonl`. `cmp` against `CLA-702_scripts/fixtures/gate_expected.jsonl` says the files are **IDENTICAL**.
- **Edge probes.** I built 11 edge probes from the fixtures (`dc_probe_inputs.jsonl`) and ran the jq verdict logic on them. Results are quoted in the table below. The Python port matches the jq line for line on every probe, so each jq probe result is also the Python result, except that the Python crashes where the jq skips a row.

## Defects

| ID | file:line | Severity | Trigger (probe or fixture) | Fix |
|---|---|---|---|---|
| D1 | gate702.py:114-115, 129-132 (jq: `$vn`, `$ban`) | **fail-open** | `venue:"Kalshi"` (wrong case) or any unknown venue string. Probe P7: an NCAAB `total_no` leg got **KEEP**, because R0n, R11a and R11b only fire on the exact string `kalshi` | Lower-case `venue` and allow only {kalshi, dabble, research}. Anything else gets HOLD/BLOCK. Treat a missing venue as kalshi, as now |
| D2 | gate702.py:90, 105; assembler 224-225 (jq `cls`: `.prot_twin // false`) | **fail-open** | `prot_twin:true` with `venue:"kalshi"`. Probe P4: the standard ticker `KXNBAPTS-…-10:yes` was classed `prot_yes_floor` and got **KEEP** on Kalshi. `assemble_kalshi_ticket` would then put a non-*PROT YES prop on a live ticket | Ignore `prot_twin` unless the venue is research. In the assembler, admit `prot_yes_floor` only when the series (first ticker token) ends with `PROT` |
| D3 | gate702.py:98-99, 103-104 (jq `$ac`, `$bc`, `$s2`, `$p2`) | **crash** (Python) / silent row loss (jq) | `bid_place:null` (a one-sided book). Probe P3: jq printed "null (null) and number (100) cannot be multiplied", skipped the row and carried on, so **no shadow row is written**. Python raises TypeError and the whole batch stops. The same happens for a null `ask_place`, or a null `bid_screen`/`bid_prev` when the matching ask is present | Before any arithmetic: null bid → R1a (HOLD_BOOK, then DROP_BOOK); null ask → HOLD_REQUOTE. Always emit a row |
| D4 | gate702.py:139-143 (jq R6/R7) | **fail-open** (the known CLA-702 D15) | Fresh news (`news_age_min` 10) with no previous quote. Probe P1 got **KEEP**. "Kalshi quiet" is judged only through `p2`, so a missing `ask_prev` turns the hold off. `t_prev` is never read by R6/R7 | When news or a sharp move is fresh and `p2` is null, HOLD (fail closed) |
| D5 | gate702.py:141 | **fail-open** | A signed `sharp_move_pts` of −6. Probe P2 got **KEEP**, because only moves of +4 or more hold | Test the absolute value, or define the field as unsigned in `cla702.gate_input.v1` |
| D6 | gate702.py:115 (jq `($x.include_ncaab // false)\|not`) | **fail-open** | `include_ncaab:0` on Dabble. Probe P7b: an NCAAB leg got **KEEP**, because 0 is truthy in jq and the port copies that semantics | Require `include_ncaab is True` (jq: `== true`) |
| D7 | gate702.py:102 (jq `$fc`) | fail-open (small) | `floor:0.904`. Probe P6: the floor is rounded to 90c, so a 0.900 mid passes a 0.904 floor. A 0.905 floor rounds up to 91c, which is the strict direction | Compare `m2 >= 200*floor` exactly, or use `ceil(floor*100)` |
| D8 | gate702.py:74-85 (jq `cls`) | wrong verdict (fail-closed) | Game-line series with no GAME, TOTAL or SPREAD in the name, when `market` is null or not `moneyline`: `KXNBA1H` (20 placed legs in legs453), `KXNCAAMB1H` (1), `KXNBASTOCK` (9). These fall to "player". A YES then gets DROP_NOT_PROT and a NO gets DROP_PLAYER_NO, so a valid game leg is dropped. Probe P8 shows the same fallback on a hypothetical tail-total series with a null market (DROP_PLAYER_NO) | Use an explicit series→class map built from the series table. An unknown series gets HOLD_CLASS, never a silent "player" |
| D9 | gate702.py:201-206 | **fail-open** (exposure cap) | `entity_key` returns `game|<display name>` when `player` is set, and `game|<ticker stem>|side` when it is not. An exposure ledger keyed any other way (for example the legs453 `unit`/`ladder` keys, `26DEC21CHIMIA|MIAGANTETOKOUNMPO7|REB|yes`) never matches, so `exposure.get(e, 0)` is 0 and **the cap never binds**. The key also changes grain: (game, player) with a name, (game, player, stat family) without one | Build one key from ticker tokens, `game_token|player_token|stat` (the series without PROT). Use the same key in the exposure ledger. An unknown key fails closed |
| D10 | gate702.py:226-230; test_gate702.py:216-217 | wrong verdict (tighter rung) | "Safest rung" is the highest `p_leg` among placeable rows only. If the true safest rung is HOLD_BOOK, DROP_BOOK or DROP_PROT_BAND, the assembler takes a **tighter rung of the same player**. Passing `intended=` then makes the ticket placeable; `test_hold_on_intended_leg_blocks_ticket` asserts exactly that (`t2["placeable"]` True). Ranking by mid rather than by rung threshold can also pick a tighter rung when quotes are noisy | Rank rungs by the threshold parsed from the ticker, within the stat family. If the safest quoted rung is not placeable for a book or news reason, skip the entity (switch player). R12 (>98c) stepping down to the next rung can stay allowed if Blaine agrees |
| D11 | gate702.py:247-248, 264-265 | wrong verdict (over-block) | With the default `intended=None`, a HOLD on **any** rung of a chosen entity, chosen or not, makes the ticket non-placeable. A wide far rung costs one re-quote cycle | Default `intended` to the chosen legs and handle the rung choice through D10 |
| D12 | gate702.py:285-289 | wrong verdict | `dabble_finalize` pass 2 has no entity or leg dedupe. It can add a second rung of a player already on the slip, or a second row for the same leg from another re-quote (`r not in out` compares whole dicts, so two re-quotes of one leg both pass) | Dedupe by `leg`, keeping the latest `now`, then by entity, before filling |
| D13 | gate702.py:270 | hygiene | `n` is a parameter, so a caller can build a 15- or 20-leg Dabble list | Hard-code 16, or `assert n == 16` |
| D14 | gate702.py:222 | hygiene | `stake_usd=True`, NaN or inf passes, because bool is an int and NaN <= 0 is False | Reject bool and require `math.isfinite(stake_usd) and stake_usd > 0` |
| D15 | gate702.py:270-275 | hygiene | `dabble_finalize` never checks `venue`. Rows gated as kalshi lose every player prop to R11, and rows gated as research skip the gate's NCAAB ban (only the function's own flag still filters) | Require `venue == "dabble"` on the input rows |
| D16 | gate702.py:256 | hygiene | `protected_picks: True` is a constant output, not a check on anything | The placer must assert it on the order payload. Keep the field but document that it is declarative |
| D17 | CLA-702 report §9 item 6 | hygiene | The "byte-identical to gate_expected.jsonl" promotion check cannot pass. jq keeps input literals (`"bid_place":0.90`) and prints whole numbers bare (`"pool_age_min":10`). Python `json.dumps` prints `0.9`, `10.0` and `", "` separators | Compare parsed values with a 1e-9 float tolerance, as `test_every_fixture_row` already does. Reword the criterion |
| D18 | test_gate702.py:7 | hygiene (unverified) | The documented `python3 -m unittest /abs/path/test_gate702.py` may fail to import: unittest turns a file path into a dotted module name, and `CLA-702_scripts` contains a hyphen | Run `python3 /abs/path/test_gate702.py`; the file has a `__main__` block |
| D19 | gate702.py:44-46 | hygiene (no impact found) | `floor(x+0.5)` differs from C `round` only when x is within 1 ulp below .5 (for example 0.49999999999999994). Cent prices (ask·100), minute ages and `r4` of k/200 never land there; the test values (0.29·100, 0.57·100, ±2.5) are right | None needed. Note it in the docstring |
| D20 | test_gate702.py (missing) | hygiene | No test covers D1–D12: unknown venue, twin on Kalshi, null bid, null previous quote with fresh news, a negative sharp move, `include_ncaab:0`, a Protas ticker, 1H series, exposure-key mismatch, or Dabble duplicates | Add those cases. Probe rows are in `dc_probe_inputs.jsonl` |

**Count: 1 crash (D3; in jq it is a silent row loss), 7 fail-open (D1, D2, D4, D5, D6, D7, D9), 4 wrong-verdict (D8, D10, D11, D12) and 8 hygiene (D13–D20).**

## Brief items checked

1. **`assemble_kalshi_ticket`**
   - **Protected Picks:** output constant only (D16).
   - **Safest rung per entity:** yes, but by mid among placeable rungs, and the entity grain is inconsistent (D9, D10).
   - **Capped entity skipped, not stepped down:** correct when the key matches (`test_capped_entity_skipped_no_tighter_rung` traces to pass). It fails open on a key mismatch (D9).
   - **Stake in dollars:** required, keyword-only, so omitting it raises TypeError. Bool, NaN and inf get through (D14).
   - **NCAAB:** filtered twice (by sport and by the gate).
   - **Player NO and non-*PROT YES:** excluded only through `leg_class` and `venue == "kalshi"`. That holds unless `prot_twin` is true (D2) or the gate ran with a mis-cased venue (D1 rows carry `venue:"Kalshi"`, so the assembler's `venue == "kalshi"` filter drops them; the hole is in the gate verdict, not the ticket).
2. **`dabble_finalize`** raises unless it reaches exactly n legs, and n defaults to 16 but can be changed (D13). There is no dedupe (D12).
3. **Protas.** No mislabel. Only the series token (the first ticker token) is tested for `PROT`. Probes P5 and P5b, `KXNHLPTS-…-WSHAPROTAS21-1:yes` with market `player_points` and with market null, both gave `player_yes_std` → DROP_NOT_PROT, which is correct. All 55 placed series in legs453 that contain PROT end with PROT, so the jq `test("PROT")` substring test and a suffix test agree today. Use `endswith("PROT")` anyway.
4. **Rounding.** `jround` matches jq on the price domain (D19).
5. **Fail-open paths.**
   - **R6/R7:** fail open on a null previous quote (D4) and on a negative sharp move (D5).
   - **Null `tip_source`:** HOLD_TIP, fail closed.
   - **`now == tip`:** BLOCK_LIVE (the `>=` comparison, in both).
   - **Null bid:** crash or a skipped row (D3).

## Verified as matching (port against jq)

- **Order and conditions:** all 17 rule branches, with identical integer-cent conditions: R0c, R0a, R0, R0n, R11a, R11b, R10, R9, R1a hold/drop, R6, R7, R5, R12, R1b, KEEP and ADD_LATE.
- **Flags:** all 8, with the same thresholds and edge comparisons (≤ −4, ≥ 4 with s2 ≥ 180, the 4,500 s window, [43,200, 86,400), > 10, 5 < wc ≤ 8, ac ≥ fc with m2 < 2fc).
- **jq `//` semantics:** `jalt` and `jtruthy` reproduce them, including false treated as missing and 0 treated as truthy. The `ncaab_calp_cap` test (`is not False`) matches `!= false`.
- **Output:** the key set (38 keys plus `fx`) and their order. `lead_min_place`, `pool_age_min` and `quote_age_min` round the same way.
- **Hand traces that match `gate_expected`:**
  - `syn_width_exact_5c_passes`: KEEP, width 5, drift 0.5, no flags.
  - `syn_hold_news`: HOLD_NEWS, `|m2 − p2|` = 0.
  - `syn_ncaab_cap_on_drop` / `syn_ncaab_cap_off_keep`: q2 is 176 against 180, then 186.
  - `syn_live_now_eq_tip`: BLOCK_LIVE.
  - `syn_prot_095_band_drop`: R5 fires after R1a.
  - `syn_hold_book` and `syn_drop_book`: book_holds 0, then 1.
- **Unit tests that trace to pass:** `TestEdges.test_width_5c…`, `test_bid_floor_30c`, `test_ncaab_cap_switch_default_on`, `test_p_leg_is_mid_never_model`, `test_leg_class`, all 5 `TestKalshiTicket` tests and all 3 `TestDabble` tests. No test should fail as written. The gaps are the missing cases in D20.

Out of scope, noted only: CLA-737 found that placement-time one-sided books (bid 3–19c) hit above their ask. v3's R1a `bc < 30` drops them, so that is a rule-content question, not a port defect.
