# CLA-079 scripts

Support files for `../cla-079_kalshi_combo_multiplier_mechanics_empirical_payout_curve_vs.md`.
Standard library only. Run each as a single command: `python3 -I <script> [section]`.
Inputs are JSONL / JSON / CSV / markdown files only; no database is opened and no API is called.

| File | Purpose |
|---|---|
| `build_tables.py` | Builds `obs.jsonl` (one row per unique Kalshi combo market: fill if filled, else best quote, plus GB-145 RFQs), `ladder.jsonl` (Dec 1 controlled ladder), `outcomes.jsonl` (settlements by ticker). |
| `fit.py` | Sections `desc`, `qvf`, `wf`, `coef`, `lookup`, `makers`, `knee`: descriptive tables, quoted-vs-filled, walk-forward model comparison, coefficients with leave-one-day-out SE. |
| `fit2.py` | Sections `knots`, `scatter`, `tmiss`, `legs`, `pairs`, `mix`: knot search, ticket misses, leg calibration and walk-forward Brier, nested-pair retention, legs needed per rung. |
| `fit3.py` | Rung attainment by posted bucket, legs-per-game curve variant, pair-implied elasticity. |
| `fit4.py` | Quote curve against the production fill-to-fair floors. |
| `fit5.py` | Post-hoc YES/NO side and same-game stacking screen. |
| `predict_multiplier.py` | Prototype predictor: `table`, `selftest`, or `{"asks": [...], "games": [...]}` on stdin. |
| `schema_probe.py`, `probe2.py` … `probe7.py` | Exploratory probes of file layouts and logged asks. |

## `obs.jsonl` fields worth knowing

`A` (product of side asks), `lnA`, the chosen quote price, `maker` (first 8 characters of the creator id), `n_games`, `max_per_game`, `n_prot`, `n_yes`, `band_ln`, `sport_ln`, `prot_ln`, `yes_ln`, `stack_ln`, `stack_yes_ln`, `in_game`, `src` (`fill`, `quote`, GB-145), `day`, `tag`.
380 rows are core-sport with every leg ask known (2026-10-21 → 2026-12-26).

## Traps found while building this

- Leg price precedence is `side_ask`, `live_ask`, the side-specific ask, then `ask`. `ask_at_place` is not a side ask.
- 191 fills in `data/real_kalshi_combos.jsonl` have neither leg asks nor a posted multiple and are not fit data.
- Check `n_yes` before calling a ticket all-NO. A sample of legs from the Dec 10 / Dec 12 high-keep tickets looked all-NO, but `D12_750` has 23 YES legs of 48. Side composition did not survive the walk-forward test.
- No quote or fill for the `KXMVECROSSCATEGORY-1MISS-R` collection exists in the readable files as of 2026-12-26.
- Hinge knots at 20 / 300 / 3,000 and the unit slope below 20x were chosen after seeing the data.
