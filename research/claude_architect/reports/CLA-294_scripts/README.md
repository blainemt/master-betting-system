# CLA-294 scripts: linked blogs / Substack / papers / datasets shadow prototype

Research and shadow only. Nothing here places orders, sends or accepts RFQs, loads credentials, opens a database or edits production code. Every shadow row and slip carries `stake_usd: 0`.

**What ran.** Only `jq` ran in this session; every `python3` form was refused. All stage outputs and all fixture expected files are real `jq` outputs. `cla294_linked_claims_shadow.py` and `test_cla294_linked_claims_shadow.py` were desk-checked against the `.jq` files and have **never been executed**.

## Stage order

Run each stage from the repo root as a single-quoted one-line `jq` call. A saved `.jq` file cannot be run with `jq -f` in this runner, so paste its body inline. `S` is this folder and `R` is `research/claude_architect/reports`.

| Stage | Program | Command shape | Inputs | Output (rows) |
|---|---|---|---|---|
| A | `stage_a_labels.jq` | `cat in1 in2 \| jq -c '<prog>'` | `R/CLA-183_scripts/wf.jsonl` (7,228 tracked legs, Dec 8–25) then `R/CLA-286_scripts/s3_trk26.jsonl` (1,265 legs, Dec 26) | `a_labels_bt.jsonl` (8,493) |
| A | same | `jq -c '<prog>' in` | `R/CLA-276_scripts/shadow_legs_2026-12-27.jsonl` | `a_labels_2026-12-27.jsonl` (1,310) |
| B | `stage_b_rank.jq` | `jq -s -c '<prog>' in` | `a_labels_bt.jsonl` / `a_labels_2026-12-27.jsonl` | `b_ranked_bt.jsonl` (8,493) / `b_ranked_2026-12-27.jsonl` (1,310) |
| B2 | `stage_b2_shadow_rows.jq` | `jq -c '<prog>' in` | `b_ranked_2026-12-27.jsonl` | `shadow_legs_2026-12-27.jsonl` (1,310, ungraded) |
| B3 | `stage_b3_slip16.jq` | `jq -s -c '<prog>' in` | `shadow_legs_2026-12-27.jsonl` (one slate per call) | `slip16_2026-12-27.json` (1 object, 16 legs) |
| C | `stage_c_wind_wf.jq` | `jq -s -c '<prog>' in` | `R/CLA-086_scripts/nfl_feat.jsonl` (7,504 games) | `c_wind_wf.jsonl` (30,360 legs, 3,795 games) |
| C1 | `stage_c1_wind_state.jq` | `jq -s -c '<prog>' in` | same | `c_wind_state.jsonl` (2: as-of seasons 2026 and 2027) |
| C2 | `stage_c2_wind_fields.jq` | `cat state legs \| jq -c -n '<prog>'` | `c_wind_state.jsonl`, then NFL total legs | wind fields, one row per leg (fixture: 11) |
| D | `stage_d_market_baseline.jq` | `cat g1 g2 g3 g4 \| jq -s -c '<prog>'` | `R/CLA-113_scripts/games_{mlb,ncaab,ncaaf,nhl}.jsonl` | `d_market_baseline.jsonl` (34) |
| D2 | `stage_d2_claim_audit.jq` | `cat baseline claims \| jq -c -n '<prog>'` | `d_market_baseline.jsonl`, then claims | one verdict row per claim (fixture: 7) |
| G | `stage_g_ticket_audit.jq` | `jq -s -c '<prog>' in` | `research/loss_autopsy/legs_all.jsonl` (8,440 ticket-legs) | `g_ticket_audit_replay.jsonl` (177 tickets) |

Summary and scoring programs, with the numbers each printed, are in `summaries.md`.

Re-run checks made after saving the programs: stages A and G were re-run on their real inputs and the outputs were byte-identical to `a_labels_bt.jsonl` and `g_ticket_audit_replay.jsonl`; stages C2 and D2 were re-run on the fixtures and were byte-identical to `tests/fx_wind_expected.jsonl` and `tests/fx_claims_expected.jsonl`. Stages B, B2, B3, C, C1 and D were not re-run on real inputs after saving; their saved bodies are the text that produced the outputs.

## Fields

| Field | Definition |
|---|---|
| `a`, `b`, `mid`, `width_c` | Ask, bid, `r4((a + b) / 2)`, `round(100 * r4(a − b))`. For tracked files that store ask and mid, `b = r4(2 * mid − a)` |
| `tight` / `tight_quote` | Both sides present and `r4(a − b) ≤ 0.05` |
| `c` / `cal_p` | Production calibrated probability at the same quote |
| `gap` / `gap_model_mid` | `r4(c − mid)`; null without a tight quote or a model |
| `label` / `alert_label` | `NO_TIGHT_QUOTE`; `NO_MODEL`; `MODEL_ALERT` if `c ≥ 0.90` and `mid < 0.85`; `MODEL_HIGH` if `gap ≥ 0.05`; `MODEL_LOW` if `gap ≤ −0.05`; else `AGREE`. Audit label only |
| `p_shadow` | The mid on a tight quote, else null. Never shaded |
| `cls` / `leg_class` | `PROT_YES`, `STD_YES`, `YES_PROP` (YES prop, protection unknown), `NO_PROP`, `LINE_yes`, `LINE_no` |
| `NEEDS_PROT_TWIN` | `cls == STD_YES`: swap for the `*PROT` twin before it goes on any Kalshi ticket |
| `LIVE_EXCLUDED_SPORT` | Sport is not one of nba, nfl, nhl, ncaaf, mlb (NCAAB is research-only) |
| `seq` | Row index in the stage B input; the tie-break for every ranking |
| `rank_mid`, `rank_model`, `rank_edge` | 1-based position among the slate's tight legs by mid, by `c`, and by `r4(c − a)` restricted to `c ≥ 0.90`; null outside the pool |
| `in_top16_*` | Member of the 16-leg slip: greedy in rank order, at most `cap` legs per game, at most one leg per player when the player is known; the cap is the first of 1, 2, 3, 4 that fills exactly 16 |
| `cap1_*` | Same with the cap fixed at 1 (the CLA-204 rule) |
| `slip_cap_*`, `slip_status_mid` | Cap used, or null with `SHORT_SLATE` when no cap fills 16 (no slip is emitted: Dabble slips are always exactly 16 legs) |
| `tail_side`, `tail_K` | `yes_over` with `K = anchor − threshold` for a YES leg, `no_over` with `K = threshold − anchor` for a NO leg |
| `nfl_wind15` | 1 if outdoors or open roof and the forecast is 15 mph or more, 0 if under, null if indoors, no forecast, or the forecast is not stamped before `ts_eval` |
| `p_tail_pooled`, `p_tail_wind` | Share of earlier-season residuals (final total − closing total) below `+K` (NO Over) or above `−K` (YES Over); pooled, and split by `nfl_wind15`. Null under 200 games. `p_tail_wind` is logged, never used to price a leg |
| `wind_flag`, `wind_note` | `WIND_VETO_YES_OVER`, `WIND_PREFER_NO_OVER` (K ≥ 17.5); notes `NOT_TAIL`, `NO_STATE`, `INDOOR`, `NO_FORECAST`, `FORECAST_NOT_BEFORE_EVAL` |
| `fav_win`, `mean_close`, `se` | Closing favourites at probability ≥ `thr`: win rate, mean closing probability, binomial SE |
| `z`, `verdict` | Claimed rate against `fav_win`: `MARKET_EQUIVALENT` (\|z\| < 2), `ABOVE_MARKET_UNVERIFIED`, `BELOW_MARKET`, `NO_SAMPLE_SIZE`, `NO_BASELINE` (no row, or under 200 games) |
| ticket rows | `n_alert`, `n_model_high`, `n_model_low`, `n_no_model` (labels on the entry ask, model = `cal_p // model_p`), `n_std_yes`, `n_prot_yes`, `n_excluded_sport`, `min_ask`, `exp_miss_ask = Σ(1 − ask)`, `p_all_ask = Π ask`, `misses`, `flagged` (any alert or model-high leg). Only tickets whose graded leg count equals `ticket_n_legs` |

## Files

| File | What it is |
|---|---|
| `stage_*.jq` | Stage programs, each exactly as run |
| `summaries.md` | Summary programs and their headline outputs |
| `a_labels_*.jsonl`, `b_ranked_*.jsonl`, `shadow_legs_2026-12-27.jsonl`, `slip16_2026-12-27.json`, `c_wind_wf.jsonl`, `c_wind_state.jsonl`, `d_market_baseline.jsonl`, `g_ticket_audit_replay.jsonl` | Stage outputs |
| `cla294_linked_claims_shadow.py` | Stdlib-only port of every stage. Subcommands: `labels`, `rank`, `shadow-rows`, `slip16`, `wind-wf`, `wind-state`, `wind-fields`, `market-baseline`, `claim-audit`, `ticket-audit` |
| `test_cla294_linked_claims_shadow.py` | unittest: fixture parity with jq, threshold edge cases, an import safety check, golden values on the real files (skipped when a file is missing) |
| `tests/fx_a_in.jsonl` → `fx_a_expected.jsonl` | 24 rows over the three input shapes: width 5c and 6c, null bid, null model, gap +0.05, −0.05 and 0.0499, model 0.90 at mid 0.845, model 0.8999 at mid 0.84, mid exactly 0.85, NCAAB, `PROT` ticker, standard YES prop, line market |
| `tests/fx_b_in.jsonl` → `fx_b_expected.jsonl` | 89 rows, four slates: 18 games with tied mids (cap 1), 5 games × 5 legs (cap 4), 3 games × 3 legs (`SHORT_SLATE`), 9 games × 2 legs with two repeated players (cap 2, player cap skips two legs) |
| `tests/fx_b2_in.jsonl` → `fx_b2_expected.jsonl` | Stage B run on `fx_a_expected.jsonl` (24 rows), then stage B2: time conversion, null ticker and null quote time |
| `tests/fx_b3_in.jsonl` → `fx_b3_expected.json` | Stage B2 rows of the fourth `fx_b` slate (18 rows), then the slip object |
| `tests/fx_c1_in.jsonl` → `fx_c_expected.jsonl`, `fx_c1_expected.jsonl` | 11 NFL games (dome, closed roof, missing wind, missing score, wind exactly 15): 48 walk-forward legs with null table probabilities, and the two state rows |
| `tests/fx_wind_in.jsonl` → `fx_wind_expected.jsonl` | 11 NFL total legs scored against the real `c_wind_state.jsonl` |
| `tests/fx_d_in.jsonl` → `fx_d_expected.jsonl` | 12 games in two sports (null close, null result, close exactly 0.5, away favourites): 16 baseline rows |
| `tests/fx_claims_in.jsonl` → `fx_claims_expected.jsonl` | 7 claims scored against the real `d_market_baseline.jsonl` |
| `tests/fx_g_in.jsonl` → `fx_g_expected.jsonl` | 14 ledger rows: one flagged ticket, one clean all-hit ticket, and three that must be dropped (void and null-ask legs, null combo, null `ticket_n_legs`) |

## How to run

```bash
# jq stages: paste each .jq body inline (see the table above).
# When Python is allowed:
python3 -I -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-294_scripts/test_cla294_linked_claims_shadow.py
P=/workspace/master-betting/research/claude_architect/reports
python3 -I $P/CLA-294_scripts/cla294_linked_claims_shadow.py labels $P/CLA-183_scripts/wf.jsonl $P/CLA-286_scripts/s3_trk26.jsonl > /tmp/a.jsonl
python3 -I $P/CLA-294_scripts/cla294_linked_claims_shadow.py rank /tmp/a.jsonl > /tmp/b.jsonl
python3 -I $P/CLA-294_scripts/cla294_linked_claims_shadow.py wind-fields $P/CLA-294_scripts/c_wind_state.jsonl $P/CLA-294_scripts/tests/fx_wind_in.jsonl
python3 -I $P/CLA-294_scripts/cla294_linked_claims_shadow.py claim-audit $P/CLA-294_scripts/d_market_baseline.jsonl $P/CLA-294_scripts/tests/fx_claims_in.jsonl
```

The first run of the unittest file is the first execution of the port. Treat any failure as a port defect, not a data change: the jq outputs are the reference.

## jq-semantics points the port mirrors

- **Rounding.** jq `round` is half away from zero; the port uses `jq_round` and never the built-in `round`. `0.95 − 0.90` is 0.04999999999999993 and rounds to 0.05, so a 5-point gap is `MODEL_HIGH`; `0.90 − 0.85` rounds to a width of exactly 0.05, which is tight.
- **`//`.** Null and false count as missing; 0 is kept (`alt`).
- **Null ordering.** null sorts below every number, so a null season is "earlier" than any season and a null baseline count is under 200 (`lt_num`). A ticket whose `ticket_n_legs` is null is dropped.
- **Sorting and ties.** Every ranking sorts on `(−key, seq)`. `group_by` sorts groups in jq order and keeps input order inside a group; float sums fold left to right in that order.
- **Strings.** `null + "x"` is `"x"`, so a null ticker gives the leg id `":no"` (`sadd`).
- **Errors.** Where jq raises (null ticker in the Dec 26 shape, null market on a YES prop in the ledger, a non-string game key, a slip built from an empty selection) the port raises too.
- **Stream order.** C2 and D2 read state or baseline rows and leg or claim rows from one stream; a leg or claim that arrives before its state or baseline row gets `NO_STATE` or `NO_BASELINE` in both.

## Known differences between the port and the jq

- **Threshold keys in D2 (fixed after the desk-check).** This jq keeps a number's literal text in `tostring` (`0.70` stays `"0.70"`), so the first version of D2 returned `NO_BASELINE` for a claim written with `thr: 0.70`. The saved stage and the port now both key on `round(thr * 1000)` as text (`"na"` when the threshold is missing). Fixture claim FX3 is written with `0.70` to exercise this; the fixed stage was re-run on the fixture and `tests/fx_claims_expected.jsonl` is its output. The literal-text behaviour still applies to a season written as `2026.0` in C2: write seasons as integers.
- **Game-key check in B.** The port checks that `g` is a string on every pool row; jq only evaluates `.g[$r.g]` until the slip is full, so a malformed row late in the order errors in the port and not in jq.
- **Number formatting.** The port prints `1.0` where jq prints `1`. The tests compare parsed values with a tolerance of 1e-9.
- **`log(0)`.** An ask or mid of exactly 0 gives a product of 0 in jq and a `ValueError` in the port. No such row exists in the inputs.
