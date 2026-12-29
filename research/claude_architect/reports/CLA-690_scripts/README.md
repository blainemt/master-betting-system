# CLA-690 scripts (follow-through on CLA-661, pass 2)

Run every script with `python3 -I <absolute path>`. **`inspect.py` in this folder shadows the standard-library `inspect` module** (my mistake; the runner refused the rename). Without `-I`, any script here that imports `dataclasses` fails. `replay690.py` and the `lead690*.py` scripts import `replay690` by path, and they run fine without `-I` because they never import `dataclasses`.

No SQLite database was opened. No result for a game on or after 2026-12-27 was read. `e645.jsonl` ends on Dec 26, and `replay690.load()` filters `d <= 2026-12-26` again. `extra690.py` drops placed legs dated after Dec 26 and any ticker carrying a 26DEC27 or 26DEC28 token.

## Inputs (read-only, all built by earlier briefs)

| File | Use |
|---|---|
| `../CLA-645_scripts/e645.jsonl` | 32,356 graded Kalshi tracker legs, Dec 3–26: first and last pre-tip quote, tip time, result |
| `../CLA-114_scripts/ev.jsonl` | 1,878 ESPN NBA status transitions with the ESPN item stamp `d` (true UTC) and our archive's capture time `tseen` |
| `../CLA-661_scripts/posts661.jsonl` | 2,038 logged X posts with capture lag |
| `../CLA-661_scripts/cla661_xhandle_gate_proto.py` | CLA-661 prototype. Imported read-only and executed for the first time here |
| `research/loss_autopsy/legs_all.jsonl` | Placed Kalshi ticket legs with placement timestamps |
| `research/freebuff_runs/xres_live_2137144555770396715_work/a37_out/000/output/price_band_ladder_results.json` | The fourth live-list task's verdict |

The e645 clock + 28,800 s = true UTC. This follows the CLA-653 README, which checked it on game 401910087.

## Scripts and outputs

| Script | Output | What |
|---|---|---|
| `replay690.py` | `replay690_out.json` | A: accuracy by news age at the last quote. B: CLA-661 gate replayed with a proxy news-tier channel at lags 0–4,848 min. C: walk-forward choice of the hold window. D: re-quote diff-in-diff. E: Dabble 16 replay. F: non-NBA booster baselines |
| `extra690.py` | `extra690_out.json`, `placed690.json` | Clustered DiD, held-set game lists, own-name match audit, channel capture shares, real placed legs × Out events, price-band verdict |
| `lead690.py`, `lead690b.py`, `lead690c.py` | `lead690*_out.json` | S690-1 / S690-2 teammate-Out-age leads: halves, sides, markets, walk-forward offsets |
| `test_cla661_proto.py` | `proto_probe_results.json` | 14 probes of the CLA-661 prototype: 6 PASS, 8 DEFECT |
| `cla690_xgate_v2.py` + `test_cla690_v2.py` | (stdout) | v2 shadow gate fixing D1–D8; 15 unittest cases, all pass |
| `ledger690.py` | `multiple_testing_ledger.jsonl` | 53 cells, 0 promoted |
| `show.py` | n/a | Prints one section of `replay690_out.json` |
| `inspect.py`, `inspect2.py`, `pb_peek.py` | n/a | Field discovery only |

## Check values

- 90%+ NBA covered clean panel: 2,751 legs, 87 games, 15 dates. Hit 93.42, mid 93.22, Brier 0.06127.
- Gate at lag 0 or 1 min: 58 legs held, in 11 games. Lag ≥ 20 min: 0 held.
- Real placed NBA legs with full timestamps: 4,276, of which 2,529 are in covered games.
- S690-2: 99 legs, 19 games, −11.2 pp, t −2.88.
