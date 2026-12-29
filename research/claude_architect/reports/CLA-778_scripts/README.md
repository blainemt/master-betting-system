# CLA-778 scripts: live/sharp layer for the CLA-726 leg rules

These files support `../cla-778_live_and_sharp_market_integration_follow_through_on_report_c.md`.

- Every number in the report was computed with inline single-line `jq` on JSONL/JSON extracts. No SQLite database was opened, and no result from Dec 27 or later was read.
- `cla778_live_layer.py` **has not been executed**. Run `python3 -I cla778_live_layer.py --selftest` and expect `PASS` (16 checks).
- Pools (`data/prewarm_pool/latest_pool.json` at 10:27 PT, and `../CLA-726_scripts/pool_snapshot.json` at 08:26 PT) were read for quotes, clocks and stamps only.

## Inputs

| Short | Path | Use |
|---|---|---|
| ASOF | `../CLA-715_scripts/placed_asof.jsonl` | 7,358 placed ticket-legs (Dec 1–23), with the last tracker quote at or before placement (`q1`) and a quote 60+ minutes earlier (`q0`) |
| B1 | `../CLA-696_scripts/b1_legs.jsonl` | 32,365 tracker legs with first, T−3h and last pre-tip mid and width |
| J638 | `../CLA-638_scripts/j638.jsonl` | Tracker legs with the first and last injury label (`injF`, `injL`) |
| POOL0826 | `../CLA-726_scripts/pool_snapshot.json` | 08:26 PT pool |
| POOL1027 | `data/prewarm_pool/latest_pool.json` | 10:27 PT pool (generated 2026-12-28T10:27:33-08:00) |

## Outputs

| File | Contents |
|---|---|
| `r778_unique_asof.jsonl` | 2,368 unique placed legs with a two-sided as-of quote. Fields: `m1` as-of mid, `m0` mid 60+ min earlier, `w1` width in cents, `vm` verified minutes (NBA +10), `age` quote age at placement (min), `mv` steam in cents, `sd` = ask paid − as-of ask (cents), `act` = CLA-726 action on the as-of quote |
| `n1_steam_by_action.json` | N1: action × steam class (DN2 ≤ −2c, FLAT, UP2 ≥ +2c, noE) vs as-of mid and vs ask paid |
| `n2_age_submit_drift.json` | N2: quote-age buckets and submit-drift classes |
| `n3_action_churn_E_to_L.json` | N3: CLA-726 action at T−3h vs at the last pre-tip quote (tracker panel) |
| `n4_wf_submit_price.json` | N4: walk-forward from Dec 10. p1 = as-of mid, p2 = ask paid, p3 = ask paid − (as-of ask − as-of mid), p4 = p3 + mean residual on earlier dates |
| `n5_injury_label_change.json` | N5: NBA tight 85–99.5c legs by injury-label path |
| `n6_inplay_floorcross.json` | N6: in-play as-of legs, and legs crossing the 0.90 mid between q0 and q1 |
| `w1_pool_churn_0826_to_1027.json` | Gate-action transitions for the Dec 28 slate, plus ask moves, sharp age, sharp tier, prob source and model stamps |
| `w2_ok_leg_paths.jsonl` | Every leg admitted in either pool, with its old and new action and quote |
| `w3_dec28_1027_ticket_variants.json` | Compliant ticket by placement window (before 10:50, 11:10–14:00, after 14:00) |
| `multiple_testing_ledger.jsonl` | 232 looks, 0 promoted |

## Key programs

The `st(f)` helper is the same in every program. It computes n, games, hit, mean p, gap, a game-clustered z and Brier:

```
def st(f): map(select(.y != null)) | map(. + {p: f}) | map(select(.p != null)) | if length == 0 then {n:0} else length as $n | (map(.y - .p)|add) as $R | (group_by(.g) | map((map(.y - .p)|add) as $s | $s*$s) | add) as $V | {n:$n, g:(map(.g)|unique|length), hit:((map(.y)|add)/$n*1000|round/10), p:((map(.p)|add)/$n*1000|round/10), gap:($R/$n*1000|round/10), z:(if $V > 0 then ($R/($V|sqrt)*100|round/100) else null end), br:((map((.y - .p)*(.y - .p))|add)/$n*10000|round/10000)} end;
```

**Extract** (run `jq -s -c '<prog>' ASOF > r778_unique_asof.jsonl`). Unique leg = earliest placement per `l` (`min_by(.pt)`). The CLA-726 action order is NCAAB, no clock, in-play (vm < 2), one-sided (bid < 0.30), wide (> 4c), unprotected YES, filler (ask ≥ 0.98), core (mid ≥ 0.90), booster (line NO at mid ≥ 0.85), then booster-only. ASOF has no tracker quote for any `*PROT` leg, so anchors never appear in this extract.

**N4 walk-forward.** For each test date t ≥ Dec 10: off = mean(y − p3) over rows with d < t; p4 = clip(p3 + off, 0.5, 0.995). Only rows on date t are scored.

**N3 churn.** The action is computed from (mid, width) at horizon E (last quote ≥ 180 min before tip) and at horizon L (last pre-tip quote). OK means CORE (0.90 ≤ mid < 0.975, width ≤ 4) or BOOST (game NO at 0.85 ≤ mid < 0.90). A YES prop that is not `*PROT` counts as UNPROT.
