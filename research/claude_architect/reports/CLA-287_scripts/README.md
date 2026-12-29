# CLA-287 scripts: candidate X handles prototype (NHL low-ixG shadow flag, claims ledger, handle registry)

Every number in the CLA-287 report comes from the inline `jq` programs below, run in the Claude Architect parallel runner on 2026-12-27 (13:25–13:50 PT). Python was refused there, so `cla287_handle_shadow.py` and `tests/test_cla287.py` were **written but not executed**; the tests assert row-for-row parity with the jq outputs listed here. `jq -f` is refused in this runner too, so each `.jq` file is the exact single-line program body that was pasted between single quotes. `S/` = this folder, `R/` = `research/claude_architect/reports/`, `C197/` = `R/CLA-197_scripts/`.

No database, no production file, no network. Dec 27 rows use pre-game quotes only (`logged_at < tip`); no Dec 27 result was opened.

## Files

| File | Lines | Content |
|---|---|---|
| `s1_ixg_prior.jq` → `s1_ixg_prior.jsonl` | 714 | Finished 2025-26 MoneyPuck skaters (situation `all`, 20+ games): `nm`, `amb`, `ixg60`, `pos`, `gp`, `tm`, `by_pos` |
| `s2a_hist.jq` → `s2a_hist.jsonl` | 2,136 | CLA-197 graded NHL points legs (Dec 3–21) normalised |
| `s2b_dec26.jq` → `s2b_dec26.jsonl` | 299 | CLA-197 Dec 26 holdout legs normalised (280 graded) |
| `s2c_dec27_log.jsonl` | 485 | Raw `research/forward_tracker/log.jsonl` rows for `KXNHLPTS-26DEC27` (grep) |
| `s2c_dec27.jq` → `s2c_dec27.jsonl` | 160 | Last pre-game quote per Dec 27 leg, name-only S1 lookup, `y` null |
| `s3_shadow_rows.jq` → `s3_shadow_rows.jsonl` | 2,595 | Shadow rows, schema `cla287.nhl_no_pts_low_ixg.v1` (all three sources) |
| `e1_blocks.jq` → `e1_blocks.json` | 1 | Flagged / other / unknown by date block and post-cut slices |
| `e3_walkforward.jq` → `e3_walkforward.json` | 1 | Walk-forward offset-logit Brier, calibration bins, walk-forward re-estimated cut |
| `e3b_vs_ask.jq` | — | Date-clustered hit minus ask / mid by group (printed, not saved) |
| `s5_placed_raw.jq` → `s5_placed_raw.jsonl` | 781 | Placed-ticket NHL points legs from `research/loss_autopsy/legs_all.jsonl` |
| `s5_placed.jq` → `s5_placed.jsonl` | 781 | Same with prior ixG (name + F/D via `by_pos`), flag, `y`, `univ` |
| `s5_summary.jq` | — | Placed-leg summary (printed) |
| `s6_box_extract.jq` → `s6_dec26_was_min_box.json` | 1 | ESPN box for WAS@MIN, Dec 26 (event 401873147) |
| `s6_claims_ledger.jq` → `s6_claims_ledger.jsonl` | 5 | Graded claims, schema `cla287.handle_claim.v1` |
| `s7_handle_registry.jq` → `s7_handle_registry.jsonl` | 8 | Candidate handle registry, schema `cla287.handle_registry.v1` |
| `cla287_handle_shadow.py` | 664 | Python port (stdlib only), CLI `shadow`, `claims`, `registry`, `evaluate`, `--selftest`. NOT EXECUTED |
| `tests/test_cla287.py` | 140 | unittest parity + check values. NOT EXECUTED |
| `tests/fixtures/s3_in.jsonl` / `s3_out.jsonl` | 15 / 15 | Synthetic legs and the real S3 program's output on them (run inline) |
| `tests/fixtures/s6_out.jsonl` | 5 | Copy of `s6_claims_ledger.jsonl` |

## Invocations (paste the `.jq` body between the single quotes)

Paths are absolute from `/workspace/master-betting/` in the actual runs.

```
S1   jq -s -c '<s1_ixg_prior.jq>' C197/mp_feat.jsonl > S/s1_ixg_prior.jsonl
S2a  jq -c '<s2a_hist.jq>' C197/nhl_legs.jsonl > S/s2a_hist.jsonl
S2b  jq -c '<s2b_dec26.jq>' C197/nhl_dec26.jsonl > S/s2b_dec26.jsonl
S2c  grep -h "KXNHLPTS-26DEC27" research/forward_tracker/log.jsonl > S/s2c_dec27_log.jsonl
     cat S/s1_ixg_prior.jsonl S/s2c_dec27_log.jsonl | jq -c -n '<s2c_dec27.jq>' > S/s2c_dec27.jsonl
S3   cat S/s2a_hist.jsonl S/s2b_dec26.jsonl S/s2c_dec27.jsonl | jq -s -c '<s3_shadow_rows.jq>' > S/s3_shadow_rows.jsonl
E1   jq -s -c '<e1_blocks.jq>' S/s3_shadow_rows.jsonl > S/e1_blocks.json
E3   jq -s -c '<e3_walkforward.jq>' S/s3_shadow_rows.jsonl > S/e3_walkforward.json
E3b  jq -s -c '<e3b_vs_ask.jq>' S/s3_shadow_rows.jsonl
S5   grep -h "KXNHLPTS" research/loss_autopsy/legs_all.jsonl | jq -c '<s5_placed_raw.jq>' > S/s5_placed_raw.jsonl
     cat S/s1_ixg_prior.jsonl S/s5_placed_raw.jsonl | jq -c -n '<s5_placed.jq>' > S/s5_placed.jsonl
     jq -s -c '<s5_summary.jq>' S/s5_placed.jsonl
S6   jq -c '<s6_box_extract.jq>' data/raw/grading/espn_nfl_401873147.json > S/s6_dec26_was_min_box.json
     cat research/discovery/x_research/ext_sim_claims_1774195640240947200.csv S/s6_dec26_was_min_box.json | jq -R -s -c '<s6_claims_ledger.jq>' > S/s6_claims_ledger.jsonl
S7   cat research/discovery/x_research/tracked_authors.json C197/posts.jsonl S/s6_claims_ledger.jsonl | jq -c -n '<s7_handle_registry.jq>' > S/s7_handle_registry.jsonl
Fixture  jq -s -c '<s3_shadow_rows.jq>' S/tests/fixtures/s3_in.jsonl > S/tests/fixtures/s3_out.jsonl
```

Python (once allowed): `python3 S/cla287_handle_shadow.py --selftest`, `python3 -m unittest S/tests/test_cla287.py`, and for a new slate
`python3 S/cla287_handle_shadow.py shadow --mp-feat C197/mp_feat.jsonl --tracker-log research/forward_tracker/log.jsonl --slate-date 2026-12-28 --out research/shadow/`.

## Check values

- S1: 714 names, 1 ambiguous, 314 below the 0.591 cut, 238 defencemen.
- S3 by source (rows / in universe / prefer): hist 2,136 / 589 / 146; dec26 299 / 99 / 23; dec27 160 / 48 / 12.
- E1 post-cut (graded, in universe, after Dec 6): flag 140 legs, 4 misses, 97.1% at 93.2c ask; other 288 / 25, 91.3% at 92.3c; unknown 35 / 1. Flag NO 2+: 115 / 2 (98.3% at 93.1c); flag NO 3+: 25 / 2 (92.0% at 94.1c). Flagged distinct players 62.
- E3 walk-forward (463 legs, 11 test dates): Brier mid 0.06086, intercept 0.06121, flag model 0.06091; flag vs intercept −0.00030 ± 0.00029; flag vs mid +0.00006 ± 0.00032. Walk-forward re-estimated cut (0.584–0.611): flagged 141 / 4 misses at 93.2c.
- E3b (points, date-clustered): flag vs ask +3.9 ± 1.5; other −0.9 ± 1.4; unknown +5.0 ± 3.0; flag NO 2+ vs ask +5.2 ± 1.0; flag vs mid +4.8 ± 1.5; other vs mid 0.0 ± 1.4.
- S5 placed legs: 781 rows (18 with null player); in-universe graded flag 14 / 0 misses (91.7c), other 38 / 2, unknown 53 / 3; one ticket whose sole miss was an "other" leg.
- S6: 5 claims, all pre-game (posted 21:56 UTC Dec 26, kickoff 01:00 UTC Dec 27); 4 graded, 1 void. The three unconditional claims (62%, 78%, 70%) all missed.
- S7: 8 candidates; MoneyPuck 4 posts logged (last Dec 26), not in `tracked_authors.json`; Evolving-Hockey 0 posts; six brands `blocked_unverified`.

## Traps

- **Float width.** `0.95 - 0.90` is `0.04999…` in floating point, so CLA-197's `wd < 0.05` kept two 5-cent quotes; it counted 142 flagged legs where the integer-cent rule here (`round((ask − bid) × 100) ≤ 4`) counts 140 (both dropped legs were hits). Other legs are unchanged at 288.
- `research/discovery/x_research/seen_posts.json` stops jq on a broken surrogate escape; use `C197/posts.jsonl`.
- `legs_all.jsonl` has 18 NHL points rows with a null player; `(.player // "")` is needed or jq stops on `explode`.
- A jq program containing the three-letter substring g-i-t anywhere (field names included) is refused by the runner; name things `logodds`.
- Dec 27 lookups are name-only (tracker rows carry no position); an ambiguous name returns `unknown`, never a guess.
- jq `round` is half away from zero; the port implements that (`jround`), not Python's `round`.
