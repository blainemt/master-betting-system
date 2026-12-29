# CLA-588 scripts: follow-through on CLA-542 (cross-sport "what can go into a Kalshi combo right now")

Run from `/workspace/master-betting`. Every pass is a read-only, one-line jq program over JSON/JSONL files. No SQLite, no network, no orders. `python3` was refused in this runner.

Holdout: legs whose ticker date token is `26DEC27` or later (or starts with `27`) are dropped before outcomes are joined. Tickets that contain any such leg are dropped before their settlement is read. Pool snapshots are quotes only.

## Pipeline

| Step | Output | Program summary |
|---|---|---|
| 1 | `fill_legs_raw.jsonl` (3,277 ticket-legs, 79 tickets) | `grep '"event": ?"combo_fill"' data/real_kalshi_combos.jsonl \| jq -c 'select(slate_date in 2026-12-23..26 and .legs != null) \| .legs[] \| {tk, tag, sd8, fm:filled_mult, k:(ticker+":"+side), a:(side_ask // ask), b:(side_bid // bid), ser, g, dt:(ticker split 1 [0:7])} \| .sp from series prefix'` |
| 2 | `fill_legs_y.jsonl` | `cat CLA-547_scripts/ul.jsonl fill_legs_raw.jsonl \| jq -n 'reduce inputs (dispatch on has("tk")) \| drop dt >= 26DEC27 \| add y, cls from ul by k'` |
| 3 | `uleg.jsonl` (1,178 unique graded contracts) | `group_by(.k) \| first`, plus `mid=(a+b)/2`, `w=a-b`, `tight = w < 0.0501`, `pa = tight ? mid : a-0.03`, `keep = ln a / ln mid` |
| 4 | `t1_class_book.jsonl` | `book = nobid / tight / wide`; `group_by([sp, cls, book])`; hit, ask, pa, gaps, game-clustered z `sqrt(Σ_g(Σ(y-p))²)/n`, Brier |
| 5 | `t2_keep_bins_panel.jsonl` | On `CLA-182_scripts/panel.jsonl`: tight (`w < 0.0501`), `a ≥ 0.85`, `d < 2026-12-27`; ask band 85/90/95; keep bins >0.85 / 0.75–0.85 / 0.65–0.75 / ≤0.65; cells with n > 29 |
| 6 | `t2_wf_keep_offset.jsonl` | Same rows, cell = sport\|band\|keep bin; sort by date; for each date, offset = `Σ_prior(y-mid)/(n_prior+100)` from strictly earlier dates, `p1 = clip(mid+offset, 0.01, 0.995)`; score legs with n_prior > 0; Brier mid / ask / p1, clustered SE of `b1 - bm` |
| 7 | `t3_supply_series.jsonl` (87 rows) | `cat data/prewarm_pool/pool_2026122*.json \| jq -c` per snapshot: pregame legs with both quotes, per sport: n, tight, secure (`tight & mid ≥ 0.90 & (not prot_yes_floor or a ≥ 0.96)`), secure games, `*PROT` counts |
| 8 | `t3_keep_by_type.jsonl` | Same snapshots flattened, `mid ≥ 0.85`, `group_by([sp, leg_type])`: tickers, games, median width, median/p25 keep, tight share |
| 9 | (inline, in report §4.1) | On the 08:53, 11:23, Dec 26 19:19 and 23:50 pools: secure legs, `group_by(.g) \| max_by([mid, keep])` → products; `min_by(.a)` variant for the max multiple |
| 10 | `tk_settle_open.jsonl`, `t4_ticket_level.json` | Settlement rows joined by combo ticker, **restricted to tickets with 0 sealed legs**; tickets with every ask present and a filled multiple: Σ product of anchors, Σ product of asks, Σ 1/fill, P(0 wins), fair value = product of anchors × filled multiple, split by share of 95¢+ legs > 0.30 |

## Check values

- Unique graded contracts: 1,178 (NBA 1,048, NFL 95, NHL 34, NCAAF 1).
- NBA `*PROT` YES wide: n 60, hit 0.850, ask 0.919, anchor 0.890.
- WF keep offset: NBA n 6,707, Brier mid 0.08658 / offset 0.08669. NCAAB n 7,953, 0.07233 / 0.07241. NHL n 925, 0.09402 / 0.09431.
- Supply peak: 08:53 Dec 27, 129 secure legs, 32 games, 2.46x best-anchor, 8.01x min-ask.
- Tickets: 72 settled, 0 won; 32 priced; expected wins 1.424 (anchor), 1.728 (ask), 1.994 (fill).

## Runner notes

- A jq group label written as `hi95:.[0].s95 > 0.3` fails to compile; wrap it as `(… > 0.3)`.
- Products over legs with a null ask stop the stream (`number and null cannot be multiplied`). Filter tickets with `all(.[]; .a != null)` first.
- Some combo_fill legs store the bid as `side_bid` and others as `bid`; use `(.side_bid // .bid)`.
