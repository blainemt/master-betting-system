# CLA-301 scripts: RFQ multiplier shadow feed v2 (follow-through on CLA-265)

Report: `../cla-301_implementation_prototype_follow_through_on_report_cla_265_im.md`

Built 2026-12-27, 2:17–2:45 PM PT. Everything here was executed with `python3 -B -I` (standard library only).
Reads JSON / JSONL files and receipts; opens no database, calls no API, sends no RFQ, places no order.
Nothing in `CLA-265_scripts/` was edited; its files are loaded by path.

## Run order (from any directory; paths are absolute in practice)

```
S=research/claude_architect/reports/CLA-301_scripts
python3 -B -I $S/run_cla265_port_asis.py                      # CLA-265 port, unmodified: selftest + 23 tests
python3 -B -I $S/rfq_shadow_v2.py selftest                    # v2 against the 13 v1 leg goldens
python3 -B -I $S/test_rfq_shadow_v2.py                        # 18 tests
python3 -B -I $S/extract_receipts.py <repo> $S/receipts_placement.jsonl 2026-12-25 2026-12-26 2026-12-27
grep -h -F '"slot":"2026-12-27T12:00-08:00"' research/forward_tracker/log.jsonl | jq -c '{sport, market, thr: .threshold, player, team, g: .game_id, teams, tip, event, tk: .ticker, side, model_p, cal_p, ask, bid, leg, logged_at, slot}' > $S/pool_2026-12-27_1200.jsonl
python3 -B -I $S/run_followthrough.py <repo> parity_a         # stage A on the real RFQ files against the jq output
python3 -B -I $S/run_followthrough.py <repo> parity_b         # stage B walk-forward against the jq output
python3 -B -I $S/run_followthrough.py <repo> forward          # frozen price rules on the 2026-12-27 fills
python3 -B -I $S/run_followthrough.py <repo> hist_side        # side-composition walk-forward on fills <= 2026-12-26
python3 -B -I $S/run_followthrough.py <repo> shadow           # v2 leg and ticket rows + sealed forecast
python3 -B -I $S/run_followthrough.py <repo> d26_legs         # ask against mid on 2026-12-26 placed legs
python3 -B -I $S/leg_reliability.py research/claude_architect/reports $S/res_leg_reliability.json
python3 -B -I $S/summary_tables.py
```

## Files

| File | Content |
|---|---|
| `rfq_shadow_v2.py` | The prototype. Stages A–D, pool/receipt adapter, twin lookup, three price rules, floor credit |
| `test_rfq_shadow_v2.py` | 18 unit tests (v1 golden parity, time handling, twins, units, pricing, three data goldens) |
| `run_cla265_port_asis.py` | Runs the CLA-265 port and its tests without changing them |
| `extract_receipts.py` | Whitelisted placement-time fields from `data/real_bets/<slate>_*.json` |
| `run_followthrough.py` | Parity checks, forward test, history check, shadow files, sealed forecast, Dec 26 leg check |
| `leg_reliability.py` | Leg-probability reliability and walk-forward Brier (reproduces CLA-265 section 4.4) |
| `summary_tables.py`, `d27_composition.py` | Derived tables; exploratory per-ticket composition print |
| `verify_report_facts.py` | Prints the placement-time facts quoted in the report (timing, side mix, sports, collection, price grid) |
| `receipts_placement.jsonl` | 59 placed tickets, Dec 25–27, placement fields only |
| `pool_2026-12-27_1200.jsonl` | 641 tracker legs, 12:00 PM PT slot (standard-series quotes for the twin lookup) |
| `obs_fills_slim.jsonl` | 246 historical fills from `CLA-079_scripts/obs.jsonl` with side counts |
| `shadow_rfq_legs_2026-12-27_placed.jsonl` | 450 unique placed legs, schema `cla301.rfq_leg.v2` (41 keys) |
| `shadow_rfq_tickets_2026-12-27_placed.jsonl` | 23 placed tickets, schema `cla301.rfq_ticket.v2` (40 keys + `actual`) |
| `sealed_forecast_2026-12-27.json` | Sealed leg and ticket forecast; sha256 `385afeca02a3cde662ee6143d1af92dabc510396e5dafb06fe08d9b06c588718` |
| `res_*.json` | Results behind each report table |
| `multiple_testing_ledger.jsonl` | 12 rows, every variant tested here |

## Golden values

| Check | Value |
|---|---|
| CLA-265 port as written: selftest / unit tests | 16 checked, 0 mismatches / 23 run, 0 failures |
| Stage A, Python against jq: rows / field mismatches | 40 / 0 |
| Stage B, Python against jq: summary, 16 daily fits, final fits | 0 mismatches; 0.547 / 0.286 / 0.279 / 0.219 / 0.220 |
| Leg reliability: rows / selected NBA+NHL n, mid, hit | 32,365 / 3,969, 0.9286, 0.9312 |
| Walk-forward Brier at ask 90c+: ask / mid / min / mid + offset | 0.0652 / 0.0635 / 0.0656 / 0.0635 (n 9,796) |
| Dec 27 forward, 23 fills: product / curve / floor / curve + anchor / floor + anchor | 1.166 / 0.305 / 0.250 / 0.263 / 0.242 |
| Dec 27 price minus product, median: PROT / YES90 / NO90 | $0.00187 / $0.00120 / −$0.00017 |
| History walk-forward (162 fills, 14 days): product / pooled floor / floor by side | 0.698 / 0.321 / 0.362 |
| Dec 27 placed legs: unique / PROT YES floors / matched twins / mean premium | 450 / 251 / 58 / +0.0023 |
| Dec 27 tickets: expected wins at ask / mid / p_hit | 0.0908 / 0.0438 / 0.0246 of 23 |
| v2 verdicts on the 23 placed tickets: PASS / REVIEW / FAIL | 7 / 4 / 12 |

## Traps

- Receipts hold `start_utc` (+00:00) and `ts_pt` (−08:00). Compare instants, never strings.
- `data/real_bets` Dec 26 daytime receipts have bids but no `start_utc`; eight Dec 26 receipts have no bids.
- A receipt's `fill_to_fair` uses the all-in multiple (fee included); `A / fill_price` here is before the fee.
- `python3 -I` does not put the script folder on `sys.path`; the scripts insert it themselves.
- `cp` with a glob and `cd dir && jq … glob` are refused in this runner; read other folders by path instead of copying.
- The sealed forecast was written from placement-time fields after some Dec 27 games had started. No result file was read.
