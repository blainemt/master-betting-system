# CLA-340 scripts: NHL penalty and power-play value, leg-selection rules (catalog NHL-07)

Report: `research/claude_architect/reports/cla-340_leg_selection_rules_penalty_and_power_play_value.md`. Run from the repo root with absolute paths. Everything here reads JSON and JSONL and writes only into this folder. No SQLite database, parquet file or network source was opened; no production file was edited. Outcomes are used through 2026-12-26 only; December 27 appears as pre-bet quotes and receipts.

`R` = `research/claude_architect/reports`, `OUT` = `R/CLA-340_scripts`. Type the paths out: shell variables are refused in the research runner.

## What ran and what did not

`python3` (every form) and `jq -f` were refused in this session (2026-12-27, 4:41–5:25 PM PT).

| File | Executed here? | How |
|---|---|---|
| `stage_r_rules.jq` | Yes, as an inline one-line program | The saved file is the executed program re-flowed over lines; same md5 after removing spaces and newlines |
| `stage_x_exposure.jq` | Yes, inline | The saved file is the executed one-line program |
| `pass_*.jq` (17 files) | Yes, inline, earlier in the session | Transcribed from the session. Not re-run from the files |
| `tests/expected_stage_r.jsonl`, `tests/expected_stage_x.jsonl` | Recorded stage outputs on the fixtures | Not an assertion suite |
| Python port | Not written | Section 7.2 of the report is the specification |

To run a saved program, join its lines and paste the body inside single quotes. The files hold no comments and no apostrophes.

## Run order

```
1. grep -h '"kind":"p"' R/CLA-245_scripts/stage_b_asof.jsonl | jq -c '<pass_E1_elig340.jq>' > OUT/elig340.jsonl
   grep -h '"kind":"g"' R/CLA-245_scripts/stage_b_asof.jsonl | jq -c '<pass_E1_g340.jq>'    > OUT/g340.jsonl
2. grep -h '"kind":"p"' R/CLA-245_scripts/stage_b_asof.jsonl | jq -c '<pass_E2_sbp_dec.jq>'  > OUT/sbp_dec.jsonl
3. cat OUT/sbp_dec.jsonl OUT/g340.jsonl R/CLA-155_scripts/kl155.jsonl R/CLA-245_scripts/fwd26_legs.jsonl | jq -c -n '<pass_E3_legs340.jq>' > OUT/legs340.jsonl
4. jq -s -c '<pass_P2 | P6>' OUT/legs340.jsonl                 (real-leg passes)
   jq -s -c '<pass_P3 | P4 | P4b>' OUT/elig340.jsonl           (skater-game passes)
   jq -s -c '<pass_P5>' OUT/g340.jsonl
   jq -s -c '<pass_P9>'  OUT/g340.jsonl OUT/elig340.jsonl
   jq -s -c '<pass_P10>' OUT/g340.jsonl R/CLA-335_scripts/games_tail.jsonl OUT/elig340.jsonl
5. jq -c '<pass_A_shadow_adapter_dec26.jq>' OUT/legs340.jsonl > OUT/shadow_in_2026-12-26.jsonl
6. cat <shadow leg files> <ticket file> | jq -c -n '<stage_r_rules.jq>' > OUT/shadow_cla340_tickets.jsonl
7. jq -s -c '<stage_x_exposure.jq>' OUT/shadow_cla340_tickets.jsonl > OUT/shadow_cla340_exposure.jsonl
```

Step 6 as run: shadow legs `OUT/shadow_in_2026-12-26.jsonl` and `R/CLA-245_scripts/shadow_legs_nhl07_2026-12-27.jsonl`; tickets `R/CLA-335_scripts/tickets335.jsonl`. For a new slate, build the leg feed with CLA-245's steps 1–9 and the ticket extract with the receipt reader in `R/CLA-335_scripts/README.md`.

## Files

| File | Rows | Content |
|---|---:|---|
| `elig340.jsonl` | 14,215 | Eligible skater-games, Sep 29 – Dec 26 2026: `r` (shrunk points per game), `a` (power-play points rate), `pp1` (chance of a power-play point), `orel`, `open`, `opkc`, `tppc`, `xppg`, `ptr`, `pdr`, `sh`, realised `pts`, `ppp`, `g`, `pt` |
| `g340.jsonl` | 611 | Games: `f` (expected penalties, power-play seconds and goals), `R` (realised), `tot`, `nh`, `na` |
| `sbp_dec.jsonl` | 6,335 | December skater rows used for the leg join |
| `legs340.jsonl` | 2,427 | Graded real `KXNHLPTS` legs on 15 dates with features `f`, `w`, `ypts`, `yppp`, game `tot`, `gppg`, `gpen` |
| `shadow_in_2026-12-26.jsonl` | 292 | Dec 26 leg features in the `cla245.nhl07.leg.v1` layout |
| `res_P2_walkforward_vetoes.json` | | Report 4.1, 4.2 |
| `res_P3_yes_floor_classes.json` | | Report 4.3 |
| `res_P4_pair_dependence.json`, `res_P4b_dependence_attribution.json` | | Report 4.4 |
| `res_P5_tail_totals.json` | | Report 4.7 |
| `res_P6_loss_attribution.json` | | Report 4.1, 4.6 |
| `res_P9_leg_vs_total.json` | | Report 4.5 |
| `res_P10_margin_by_pp_gap.json` | | Report 4.8 |
| `shadow_cla340_tickets.jsonl` | 64 | Stage R on the Dec 26–27 receipts, schema `cla340.rules.v1` |
| `shadow_cla340_exposure.jsonl` | 30 | Stage X, schema `cla340.exposure.v1` |
| `tests/fixture_tickets.jsonl`, `tests/fixture_shadow_legs.jsonl` | 28, 26 | One ticket per case; 25 leg rows and one non-leg row |
| `tests/expected_stage_r.jsonl`, `tests/expected_stage_x.jsonl` | 27, 32 | Stage outputs on the fixtures (the ticket with no date is dropped) |

Pass 7 (Dec 26 placed-ticket post-mortem) and the Dec 27 pool pass print to the terminal and have no result file. Two terminal one-liners (the ticket listing and the repeated-leg count) were not saved.

## Row shapes

- Shadow leg input: `{schema: "cla245.nhl07.leg.v1", kind: "leg", ticker, side, eligible, p_pp_point}`; other fields are ignored.
- Ticket input: `{tag, d, stake, tgt, n, pp, legs: [{t, ser, side, sa, sb, prot}]}`.
- Stage R and stage X outputs: report section 8.

## Stage behaviour to know

- Verdict: BLOCK for Protected Picks off or any BLOCK leg; REVIEW for any other flag; else PASS. Everything is `log_only`.
- A player leg with no feature row, or an ineligible one, counts as exposed.
- Opposite-side pairs in one unit get a negative term in `unit_p_dep`; `stack` counts same-side legs only.
- Stage X groups by the leg's game date, so a ticket dated one day that holds legs from the next day is counted on the next day's games.
- Open behaviours (dropped undated rows, missing bid, same player on two rungs, far-apart opposed pairs, goal and assist legs, malformed tickers) are listed in report section 11.

## Traps met

- `0.85 − 0.80` is under 0.05 in floating point; the stage rounds the width to four places before comparing.
- `pp_unit_key` here is `date token | game | team`; CLA-245 uses `event_id | team` under the same name.
- Expanding-window cut points on expected penalties give lopsided thirds (59 / 108 / 213) because league penalties fell through the season.
- One fixture exposure row prints a stake of `10`, not `10.00`: JSON numbers carry no trailing zeros.
- A subagent could not write `.md` files in this runner; program bodies were saved as `.jq` files instead.
