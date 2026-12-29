# Per-leg grades (`row_type: "leg_grades"`) in `data/real_kalshi_combos.jsonl`

Results & Grading, Dec 8 2026. Built for Strategy Lab and Model Researcher (hit rates by floor tier; gap open since Exp 164).

Script: `scripts/results_grading/append_leg_grades.py` (read-only on Kalshi; public market GETs only).

```
python3 scripts/results_grading/append_leg_grades.py --dry-run     # report what would be appended
python3 scripts/results_grading/append_leg_grades.py               # append
python3 scripts/results_grading/append_leg_grades.py --summary research/results_grading/leg_grades_summary.json
```

The jsonl is append-only. The script never edits existing lines. It is idempotent: a ticket is skipped when its latest
leg_grades row has the same (market_ticker, side, outcome) for every leg. If any leg outcome changes (for example an
unfinalized leg finalizes), a new row is appended with `_v2`, `_v3`, ... and `supersedes_ref_id` pointing at the prior row.
**Use only the latest leg_grades row per ticker.**

## Ticket set
Every ticker that has at least one `event: "settlement"` row (one ticket per ticker; 347 on Dec 8 2026, settled
Sep 24 to Dec 8 2026). Six of them are single-market tickets (KXNFLRECYDS-...); those are graded as a one-leg ticket,
with the side taken from the jsonl rows.

Canonical settlement ref: when a ticker has both an original settlement row and an `api_backfill_20261201__...` row, the
original (non-backfill) ref is used. One settlement ref, `kalshi_p5_early_20261125_15`, is shared by two different
single-market tickers, so those two leg_grades refs add the ticker suffix:
`kalshi_p5_early_20261125_15__26NOV25GBLAR-LARKMUMPFIELD4-15_leg_grades` and `..._GBTKRAFT85-15_leg_grades`.

## Where legs and results come from
- Legs: `market.mve_selected_legs` from `GET /trade-api/v2/markets/<combo>`; if that returns 404 (archived combos, 4
  September tickets), `GET /trade-api/v2/historical/markets/<combo>`.
- Leg results: `GET /trade-api/v2/markets?limit=200&tickers=...` in batches of 40, with the historical list endpoint for
  any legs missing from the live list.
- Outcome rule: `result == side` -> `hit`; `scalar` -> `void` (neither hit nor miss); empty result -> `unfinalized`;
  anything else -> `miss`. Kalshi status `determined` already carries a yes/no result and is graded hit/miss;
  `market_status` is stored on each leg.

## Placement model fields
Placement sources scanned: `research/live_snipe/*/placed*.json`, `data/real_bets/*legs*.json`,
`data/real_bets/*receipt*.json`, and placed rows in the jsonl. Candidate pools, RFQ logs, raw market dumps and shadow
replays are not scanned. A leg list is tied to a ticket by (1) the combo ticker written in its nearest container,
(2) the jsonl `legs_file` link or a ticker suffix in the filename, but only if at least 80% of the API legs appear in the
list, or (3) leg-set overlap of at least 80% when the match is unique.

Each field is taken from the best-priority source that has it: placed file, then jsonl placed row, then
receipt/legs file. `model_fields_from` records `source:original_key` for every field.
- `model_p` only from a key named `model_p`.
- `p_cal` from `p_cal`, else `cal_p` (no placement file uses the literal key `p_cal`).
- `side_ask` from `side_ask`, `ask`, `live_ask`, `price`, `market_ask`, or `yes_ask`. `yes_ask` values above 1 are
  cents and are divided by 100. A yes-side `yes_ask` is never used for a NO leg.
- `placement_p_alt` keeps other probability keys as recorded (`p`, `model`, `hit_prob`, `raw_p`). These are not merged
  into `model_p`, because in some builders `p` is a market-implied fallback.
- Older legs files omit `side` for YES legs. A side-less record is attached only to a YES leg, never to a NO leg.
- Builder floor: `builder_model_floor`, `builder_floor_test`, `builder_floor_rule`, `builder_gate`. `floor_tier` =
  `model_floor`, or `floor_test`/100 when only `floor_test` exists.

## Row schema (one row per ticket)
| field | meaning |
|---|---|
| row_type | `"leg_grades"` |
| is_correction | false |
| ref_id | `<settlement ref_id>_leg_grades` (later versions: `..._leg_grades_v2`) |
| corrects_ref_id, settlement_ref_id | the settlement row's ref_id |
| tag, order_id, ticker | ticket identifiers (tag null when only a generic `real:kalshi*` tag exists) |
| ticket_type | `combo` or `single_market` |
| ticket_result | Kalshi result of the ticket market |
| n_legs, n_hit, n_miss, n_void, n_unfinalized | leg counts |
| graded_complete | true when n_unfinalized == 0 |
| n_legs_with_model_fields | legs with any of model_p / p_adj / cal_use / p_cal |
| builder_model_floor, builder_floor_test, builder_floor_rule, builder_gate, floor_tier | builder settings |
| placement_sources | list of {name, method, leg_overlap} |
| legs_from | `kalshi_public_live` or `kalshi_public_historical` |
| legs | list, see below |
| stake, pnl | always null (not money rows; never sum) |
| source | `results_grading_leg_grades_20261208` |
| graded_at | PT ISO timestamp |

Each item in `legs`: `market_ticker`, `side`, `series`, `sport_from_series`, `result`, `outcome`,
`expiration_value`, `market_status`, `model_p`, `p_adj`, `cal_use`, `p_cal`, `side_ask`, `sport`,
`model_source`, `leg_floor_rule`, `model_fields_from`, `placement_p_alt` (only when present).

## Hit rate by floor tier
Legs repeat across tickets, so compute both views:
1. **Ticket-leg view** (every leg on every ticket counts): explode `legs` from the latest leg_grades row per ticker.
2. **Distinct-leg view** (each (market_ticker, side) once): dedupe across tickets. When the same leg carries different
   cal_use values on different tickets, report it as "mixed" rather than picking one.

```python
import json, collections
latest = {}
for line in open('data/real_kalshi_combos.jsonl'):
    r = json.loads(line)
    if r.get('row_type') == 'leg_grades':
        latest[r['ticker']] = r          # file order: last row wins

def band(v):
    if v is None: return 'no value'
    for lo, hi in [(0.95,1.0),(0.90,0.95),(0.85,0.90),(0.80,0.85),(0.75,0.80),(0.70,0.75),(0.60,0.70),(0.50,0.60)]:
        if v >= lo: return f'{lo:.2f}-{hi:.2f}'
    return '<0.50'

tab = collections.defaultdict(collections.Counter)
for r in latest.values():
    for l in r['legs']:
        tab[band(l.get('cal_use'))][l['outcome']] += 1     # swap in p_adj for p_adj bands
for b in sorted(tab):
    c = tab[b]; dec = c['hit'] + c['miss']
    print(b, dict(c), 'hit rate (hit/(hit+miss)) =', round(c['hit']/dec, 4) if dec else None)
```

Builder floor tier (ticket level): group tickets by `floor_tier` and sum leg outcomes. Exclude `void` and
`unfinalized` from the denominator. 47 tickets carry a builder floor (0.50: 1, 0.70: 11, 0.75: 25, 0.80: 4, 0.85: 6); the rest have
none recorded.

## Reader warnings (added Dec 9 2026)
- **leg_grades rows are not settlements.** They carry `graded_at` but no ticket `result`/`won`, and `stake`/`pnl` are null. Any script that takes "the newest graded row per ticket" as its settlement must skip `row_type == "leg_grades"` (and `is_correction` regrade rows for money). Strategy Lab's exp157 v2 misread 37 of 46 settled tickets as unsettled before filtering them out.
- **Probability source per leg:** `model_source` copies the placement leg's `p_source` (e.g. `model`, `market_fallback`, `live_ingame`). Legs with `market_fallback`/`live_ingame` have no real model p; their `placement_p_alt` may just be the ask. Filter on `model_source` when scoring model calibration. This tagging is on all rows from Dec 8 onward wherever the placed file records `p_source`.
- **Voids:** Kalshi `scalar` results are `outcome: "void"` and are excluded from hit-rate denominators, same as `unfinalized`.

- **Void is not a refund (Bugs BUG-019, Blindspots pass 98, Dec 9 2026 9:05 AM PT):** Kalshi `scalar` = a DNP prop settled at a *fair price* (`settlement_value_dollars`, e.g. 0.92), not 0, 1 or the price paid. `void` is fine for leg hit counting, but no EV, Kelly or ticket simulator may model a DNP leg as removed from the parlay or refunded: the fair value multiplies through the combo payout (a 17-leg combo with 1 DNP leg paid 0.898x of max). Ticket P&L must come from fills. The Forward Tracker now stores the value (`settlement_value`, sidecar research/forward_tracker/results_scalar_sv.jsonl for older rows) and reports scalar-leg P&L separately.
