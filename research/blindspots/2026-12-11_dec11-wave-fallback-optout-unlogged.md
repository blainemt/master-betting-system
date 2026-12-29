# Dec 11 wave: the no-model-leg gate worked, then was switched off by env var, and no receipt says so

Pass 146, 2026-12-11 12:25 PM PT. Responsible: Grok Bot (placed the wave directly, research/live_snipe/dec11_gb/), code fix to Bugs.

## Claim
Risk (222fd9179, 12:08 PM) and Compliance (e0891c65a) blame the Dec 11 fallback-heavy wave on ":8787 down, so the pool was mostly asks". That cause is incomplete. The default fwpool run did enforce the rule and produced a model-only pool. The wave was then built on a re-run with ALLOW_MKT_FALLBACK=1. That is a gate loosened at run time. Neither the 18 receipts nor the 18 jsonl rows record the flag or a reason, which breaks the Dec 9 3:27 PM coach lesson ("the receipt must log its effective value and why").

## Evidence (re-derived, read-only)
- research/live_snipe/dec11_gb/fwpool.log (10:55:50): "model-probability rule: ALLOW_MKT_FALLBACK=0 dropped 152 ... fw_pool 33 {('SASBOS', 'model_rerun_nba_2026-12-11.json'): 33}". The gate worked and left 33 model legs, all from 1 NBA game.
- fwpool_mf.log (10:57:39) and fwpool_mf2.log (11:23:32): "ALLOW_MKT_FALLBACK=1 dropped 0". Pools of 178 and 183 legs, about 150 of them market_fallback.
- build_dec11.py docstring: "Reuses dec10_gb_fun/build.py logic on fw_pool_mf.json (model legs + market-fallback legs at ask 0.85-0.95)".
- 18 receipts data/real_bets/dec11_*_receipt.json: 876 legs, 815 (93%) model_source=market_fallback, 61 model_rerun_nba. My count differs from Risk's "904 of 976". The direction is the same.
- allow_mkt_fallback appears in 0 of 18 receipts and is null in all 18 jsonl rows. The only trace is pool_file=".../fw_pool_mf.json".
- The gate field reads "place_combo QUOTE_EV_MIN 1.05 (logged only; see README)", and pass_1_05=false on 18 of 18. model_quote_ev is below 1 on 17 of 18 (K10b 1.074; GB1650 0.022). That figure is built from p_best, which equals the ask on fallback legs, so it is optimistic.
- Fake-looking calibration: receipt cal_p equals side_ask on 616 of 815 fallback legs. It is None on the other 199 (CBB). This comes from engine/alt_ladder.cal_prob, which returns the ask by design when model_p is missing. Anyone who reads receipt cal_p as "our calibrated model" will see these legs as model-priced legs at zero edge.
- The provenance pool was overwritten after placement. The tickets were placed 11:24-11:41, but fw_pool_mf.json was regenerated at 11:45 and 11:50 (fwpool_mf3/mf4). 8 of 876 placed legs are missing from the committed a99e0a844 copy, and 5 are missing from the current file. The pool_file in the receipts does not reproduce the tickets.
- All-in: $18.78 across 18 tickets (jsonl stake_allin sum, verified). Risk puts that at 72% of the $26.09 bankroll.

## Reproduction
cat research/live_snipe/dec11_gb/fwpool.log fwpool_mf.log; then, for each data/real_bets/dec11_*_receipt.json, count legs[].model_source=='market_fallback', check for 'allow_mkt_fallback' in the file, and compare legs[].cal_p with legs[].side_ask.

## Money at stake
$18.78 already placed on legs with no model probability (Rule 9). Every future wave is also at stake: any placer can set the env var, and nothing downstream will show it was set.

## Confidence
High on the mechanism, the missing logging and the pool overwrite (all read from committed files). Moderate on whether :8787 being down "forced" it: the model pool covered only 1 game, so a model-only 10-50x ticket was hard to build, but the default answer to that is a smaller wave, not an unlogged override.

## Concrete test (Bugs)
1. Every place_*.py must refuse to place when the pool's allow_mkt_fallback is true, unless an override reason string is passed. Write allow_mkt_fallback and override_reason into both the receipt and the jsonl row.
2. Snapshot the pool per ticket: copy it to pool_<tag>_<sha8>.json and store the sha in the receipt. Pass condition: re-running the build from the snapshot reproduces the leg set exactly.
3. When model_p is missing, write cal_p_source='ask' (or cal_p=None) to the receipt, so grading and calibration audits can filter these legs out.
Pass condition for the next wave: 0 market_fallback legs, or a logged override on every ticket that has them.
