# CLA-542 scripts: cross-sport transfer of "what can go into a Kalshi combo right now"

Run from `/workspace/master-betting`. Everything here is a read-only pass over JSON/JSONL files. There is no SQLite access, no network access, and no orders.

## Outputs and how each was made

| File | Source | Program (one-line jq; see the report's section numbers) |
|---|---|---|
| `sport_registry_20261226.jsonl` | `research/discovery/gb145_rfq_experiments/series_table.json` | Core-6 filter (plus the 7 blank-label series matched by prefix). Kind order is PROT → team_prop → team_total → total → spread → prop → game. Prop must be tested after TOTAL, because `TOTALPRECISE` contains "REC". Then `yes_ok`/`no_ok` (§3) |
| `band_table.jsonl` | `reports/CLA-171_scripts/plc_cls.jsonl` | `select(a != null, a < 1, a >= 0.85, y != null)`, bands 85–90/90–95/95+, `group_by([sp, cl, b])`, game-clustered SE `sqrt(Σ_g (Σ(y−a))²)/n` |
| `allowed_blocked.jsonl` | same | `allowed = sp ∉ {ncaab, cwbb} and cl != B_STD_YES`. `secure = allowed and (A_PROT_YES ? a ≥ 0.96 : a ≥ 0.90)` |
| `wf_sport_class_offset.jsonl` | same | Per (sp, cl) cell, sort by date. The offset is `Σ_prior(y−a)/(n_prior+100)` from strictly earlier dates. `p1 = clip(a + off, 0.01, 0.995)`. Only legs with `n_prior > 0` are scored |
| `asof_unselected_bands.jsonl` | `reports/CLA-306_scripts/replay_asof_v2.jsonl` | `outcome != null, d < 2026-12-27, quote_status == tight, ask ≥ 0.85`, grouped by sport, class and band. Gap is against `p_leg` |
| `secure_folds.jsonl` | `plc_cls.jsonl` | The secure set (plus NCAAB at 90c+ as a counterfactual), folds: before Dec 1, Dec 1–15, Dec 16–25 |
| `shadow_pool_legs_20261228.jsonl` | `data/prewarm_pool/latest_pool.json` (generated 2026-12-27 23:50:39 PT) | Schema `cla542.sport_leg.v1`. Secure requires a tight book (width ≤ 0.05), `p_anchor ≥ 0.90`, and ask ≥ 0.96 on `*PROT`. Quotes only, no outcomes |
| `combo_transfer_lint.py` | — | Python port (`registry`, `lint`, `backtest`). **Never executed**: running Python needed approval in this session |

## Check values (golden; a port must reproduce them)

- Registry legs per sport (series / YES-only / `*PROT`): NBA 32/4/10, NFL 38/0/8, NHL 12/0/0, NCAAF 13/3/0, NCAAB 7/2/0. Standard prop series: NBA 10, NFL 14, NHL 4.
- `allowed_blocked` secure: NBA n 1,221, hit 0.935, ask 0.932. NFL 202, 0.946, 0.939. NHL 398, 0.932, 0.926. NCAAF 30, 0.833, 0.917.
- `wf_sport_class_offset` (Brier ask / offset): NBA 0.08221/0.08221 (n 3,302). NHL 0.08169/0.08183 (768). NFL 0.07179/0.07269 (294). NCAAB 0.09997/0.10051 (424). NCAAF 0.04461/0.04606 (24).
- `asof_unselected_bands` NHL C_NO_CEIL 90–95: n 537, hit 0.920, p_leg 0.908. NBA: n 1,903, hit 0.923, p_leg 0.911.
- Shadow pool: 86 legs; secure 31 legs in 11 games (NBA 18/4, NCAAF 5/2, NFL 4/1, NHL 4/4). Best per game: product of mids 0.591, product of asks 0.678.

## Runner notes

- An inline `python3 -I script.py` call was refused with "requires approval". `cd … ; jq … > file` compound calls were also refused. Use absolute paths and redirect from a single jq call.
- Per the `mv` rule, plain `mv a b` works but `mv -f` is refused.
