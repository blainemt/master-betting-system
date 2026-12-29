# Placer gate audit — 2026-12-01

**95 scripts: 78 direct builders or writers and 17 launchers; 94 do not directly import the gate.** Confidence: high for the enumerated direct write/build sites; moderate for completeness because dynamic dispatch and external callers cannot be proven by text search. This is a static audit, not an execution or certification of any placer.

Scope: Python scripts under `scripts/` and `research/live_snipe/` that directly construct selected markets, create an RFQ or order, accept a quote, or provide the shared combo placement entry point. RFQ-only quote builders and identified subprocess launchers are included; candidate-only scanners and read-only portfolio queries are excluded. Line numbers identify the relevant build/write sites and may include multiple sites. `gate` means a direct import of `scripts.placer_gate`, not merely a similarly named file. `no` under refusal means no demonstrated exact per-leg calibrated-p enforcement in that script; it does not imply no other risk checks. `unknown` means enforcement cannot be guaranteed for all inputs. Historic scripts are included without assuming they are active. All searches were limited to the requested trees with `--glob '!*.db*'`.

The checker exited **1**: checked 2 dated `place*.py` scripts since 2026-11-30, grandfathered `nov30_tonight/place.py`, and flagged `dec01_today/place.py`. It tests imports, not calls or runtime enforcement; it does not enumerate RFQ scripts, other names, older scripts, or `scripts/`.

| Script (build/write lines) | Gate | kq / fee source | Refuses p < ask + exact fee |
|---|---|---|---|
| `research/live_snipe/b29/place.py:30,35,50` | no | /tmp/kq.py | no |
| `research/live_snipe/b29/quote.py:9,12` | no | /tmp/kq.py | no |
| `research/live_snipe/b29/quote2.py:6,7` | no | /tmp/kq.py | no |
| `research/live_snipe/b7_accept.py:8` | no | /tmp/kq.py | no |
| `research/live_snipe/b7_build2.py:29,32` | no | /tmp/kq.py | no |
| `research/live_snipe/b8_accept.py:26` | no | /tmp/kq.py | no |
| `research/live_snipe/b8_build.py:30,33` | no | /tmp/kq.py | no |
| `research/live_snipe/b8_build3.py:13,16` | no | /tmp/kq.py | no |
| `research/live_snipe/c1/place.py:27,32,47` | no | /tmp/kq.py | no |
| `research/live_snipe/c1/quote.py:9,12` | no | /tmp/kq.py | no |
| `research/live_snipe/c2/fetch_probe.py:15` | no | /tmp/kq.py | no |
| `research/live_snipe/c3/place.py:25,30,45` | no | /tmp/kq.py | no |
| `research/live_snipe/c4/place.py:25,30,45` | no | /tmp/kq.py | no |
| `research/live_snipe/c5/place.py:25,30,45` | no | /tmp/kq.py | no |
| `research/live_snipe/dec01_today/place.py:70` | no | committed kq; shared fee helper | no |
| `research/live_snipe/dec01_today/rfq.py:41,43` | no | committed kq | no |
| `research/live_snipe/nov1/day2/place_ab.py:58,65,86` | no | /tmp/kq.py | no |
| `research/live_snipe/nov1/nfl/place_ab.py:49,56,77` | no | /tmp/kq.py | no |
| `research/live_snipe/nov10_more/place_one.py:127,128,148,181` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov13_oneoff/place13.py:88,89,92,110` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov14_oneoff/place13.py:98,99,102,120` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov15_big_X1000/place13.py:98,99,102,120` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov15_big_X250/place13.py:98,99,102,120` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov15_big_X500/place13.py:98,99,102,120` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov15_oneoff/place13.py:98,99,102,120` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov15_oneoff/place_gl3.py:98,99,102,117,147` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov2/k3/place_ab.py:58,65,86` | no | /tmp/kq.py | no |
| `research/live_snipe/nov2/k3/place_live.py:58,65,86` | no | /tmp/kq.py | no |
| `research/live_snipe/nov20_50x/place20.py:98,99,102,120` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov21_500x/place21.py:163,165,172,255` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov21_50x/place21.py:163,165,172,255` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov21_t9/place21.py:164,166,173,256` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov21_win/place21.py:164,166,173,256` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov22_big/place22.py:164,166,173,256` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov22_big/place_big.py:165,167,174,259` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov22_nfl/place22.py:164,166,173,256` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov23_lotto/place_lotto.py:167,169,176,261` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov23_mnf_p5/place_no.py:118` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov25_altparlay/place_combo.py:167,169,176,261` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov25_early_p5/place_no.py:118` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov26_thanks/place_combo.py:166,168,175,260` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov27_altparlay/place_combo.py:171,173,180,265` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_altgames/place_combo.py:171,173,180,263` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_altparlay/place_combo.py:171,173,180,263` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_big/place_combo.py:171,173,180,263` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_eve/place_combo.py:171,173,180,263` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_eve/tonight/place_combo.py:171,173,180,263` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_glonly/place_combo.py:171,173,180,263` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_scan/nfl1000x/place.py:53,54,55,68` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_scan/nfl1000x/rfq.py:29,30,32` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov28_scan/sun_2210/rfq_place.py:32,33,35,63` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov29_750x/place.py:38` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov29_750x/rfq.py:21,23` | no | /tmp/kq.py | no |
| `research/live_snipe/nov29_live40plus/place.py:31` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov29_live40plus/rfq.py:17,19` | no | /tmp/kq.py | no |
| `research/live_snipe/nov29_live500x/place.py:31` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov29_live500x/rfq.py:17,19` | no | /tmp/kq.py | no |
| `research/live_snipe/nov29_today250x_two/place.py:63` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov29_today250x_two/rerfq.py:8` | no | /tmp/kq.py | no |
| `research/live_snipe/nov29_today250x_two/rfq.py:23,25` | no | /tmp/kq.py | no |
| `research/live_snipe/nov29_today500_250/place.py:52` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov29_today500_250/rfq.py:23,25` | no | /tmp/kq.py | no |
| `research/live_snipe/nov30_tonight/place.py:53` | no | /tmp/kq.py; local fee math | no |
| `research/live_snipe/nov30_tonight/rerfq.py:8` | no | /tmp/kq.py | no |
| `research/live_snipe/nov30_tonight/rfq.py:21,23` | no | /tmp/kq.py | no |
| `research/live_snipe/oct30/big/place.py:25,30,45` | no | /tmp/kq.py | no |
| `research/live_snipe/oct30/big200/place.py:25,30,45` | no | /tmp/kq.py | no |
| `research/live_snipe/oct30/big200/quote_only.py:11,14` | no | /tmp/kq.py | no |
| `research/live_snipe/oct30/big500/place_500.py:17,21,35` | no | /tmp/kq.py | no |
| `research/live_snipe/oct30/big500/place_500_attempt3.py:17,21,35` | no | /tmp/kq.py | no |
| `research/live_snipe/oct30/big500/quote_only.py:11,14` | no | /tmp/kq.py | no |
| `research/live_snipe/oct30/big500/retry_loop.py:55,64,80` | no | /tmp/kq.py | no |
| `research/live_snipe/oct30/k250/place.py:41,48,62` | no | /tmp/kq.py | no |
| `research/live_snipe/oct31/k12/place.py:47,54,67` | no | /tmp/kq.py | no |
| `research/live_snipe/oct31/k12/place_ab.py:49,56,77` | no | /tmp/kq.py | no |
| `research/live_snipe/oct31/k12/place_k70.py:49,56,69` | no | /tmp/kq.py | no |
| `research/live_snipe/oct31/k12/place_k85.py:49,56,69` | no | /tmp/kq.py | no |
| `scripts/place_combo.py:401,498,610` | yes | committed kq; shared fee helper | unknown |


## Indirect placement launchers

These launch a listed placer as a subprocess. They are counted separately from the 78 direct build/write scripts above; their refusal result reflects the delegated path.

| Script (launch line) | Gate | kq / fee source | Refuses p < ask + exact fee |
|---|---|---|---|
| `research/live_snipe/nov2/k3/runner_nov2.py:64` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/nov15_oneoff/auto13.py:49` | no | no kq detected; delegates to ungated placer | no |
| `research/live_snipe/nov2/k3/runner_big.py:65` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/nov2/k3/runner_safe.py:65` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/nov14_oneoff/auto13.py:49` | no | no kq detected; delegates to ungated placer | no |
| `research/live_snipe/nov15_big_X250/auto13.py:49` | no | no kq detected; delegates to ungated placer | no |
| `research/live_snipe/nov15_big_X1000/auto13.py:49` | no | no kq detected; delegates to ungated placer | no |
| `research/live_snipe/oct31/k12/runner_d.py:50` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/oct31/k12/loop_k70.py:37` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/oct31/k12/runner_c.py:49` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/oct31/k12/runner_ab.py:37` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/oct31/k12/loop_multi.py:55` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/nov1/day2/runner_day2.py:69` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/nov1/nfl/runner2.py:73` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/nov1/nfl/runner.py:51` | no | /tmp/kq.py; delegates to ungated placer | no |
| `research/live_snipe/nov13_oneoff/auto13.py:49` | no | no kq detected; delegates to ungated placer | no |
| `research/live_snipe/nov15_big_X500/auto13.py:49` | no | no kq detected; delegates to ungated placer | no |

## Exact changes for Bet Placer

- `research/live_snipe/dec01_today/rfq.py:9-12,37-43`: retain selected-side calibrated probability (use the intended `cal_use` explicitly) and the fresh selected-side ask; run `assert_placeable` on every leg with the exact computed fee before collection creation and RFQ. The pool has a `passes` flag, but this code does not require it and refreshes the ask without rechecking it.
- `research/live_snipe/dec01_today/place.py:46-54,68-70`: refresh the selected-side asks and calibrated probabilities for every leg and fail closed through the gate again immediately before accepting; current code checks injury and ticket-level quote EV, not each leg. Line 8 sets `EVMIN=0.95`; use 1.0 for the normal ticket EV bar, and only apply an explicit forced-attempt exception when authorized.
- Every ungated direct script in the table: add a gate call before its listed first build/RFQ/order or acceptance line; route each launcher to a corrected gate-enforcing placer; accepting an existing RFQ requires recovering and verifying its actual legs and refreshed asks, otherwise refuse. Replace `/tmp/kq.py` imports and copied fee arithmetic at the corresponding import or fee lines with the committed helper and exact shared fee function. The table provides individual intervention sites; do not infer that import alone enforces the gate.
- `scripts/placer_gate.py:63-69,245-278` and `research/live_snipe/preplacement_check.py:64-68`: reject or recompute untrusted `fee` values, including negative or non-finite values; ensure probability fields are actually calibrated rather than accepting generic `model_p`/`p` as proof. The current extra $0.01 per contract is stricter than the requested threshold. `scripts/place_combo.py:459-469,600-610` gates earlier using supplied leg asks; refresh and re-gate before acceptance if these asks may change. A per-leg check does not prove ticket-level EV at the fill.

The exact fee is `ceil_to_centicent(C*P + 0.07*C*P*(1-P)) - C*P` in dollars; divide by C to compare to a per-contract ask. The shared gate defaults to one contract. Its supplied `fee` override can understate that exact fee, and `model_p`/`p` are accepted even if uncalibrated. No market or network calls were made for this audit.
