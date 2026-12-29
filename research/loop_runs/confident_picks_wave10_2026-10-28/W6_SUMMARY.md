# W6 — Fixture-only NHL confirmation → paper tickets

Result: **28/28 cached numeric NHL points-under legs fully admit** after synthetic confirmation. The unchanged scanner returns one best paper ticket at each size **2, 3, and 4**. The normal 24-leg pool also produces all three ticket sizes.

## Evidence and isolation

The test embeds a copy of the 28 numeric-admissible candidates from `research/cal89/confident_board_2026-10-28.json`, generated at `2026-10-28T19:12:51.413283+00:00`. These represent 28 distinct players across four events. Original model probabilities, captured asks, lines, contract tickers, quote times, and event/team identities are retained. The baseline admits zero, with exactly 28 confirmed-lineup failures.

`tests/test_nhl_confirm_to_tickets.py` creates temporary master and recorder databases. The master holds the copied candidates as a frozen supported list input. The recorder holds exactly 28 synthetic `lineup_snapshot` rows (`status=confirmed`, `starter=1`), with the team decoded from each captured contract ticker and the timestamp one second before both quote cutoff and puck drop. This backdated evidence is deliberately counterfactual, not a real confirmation claim.

The real `confident_picks_rebuild.rebuild()`, `placeable.select()`, `freeze_lineup()`, `admit()`, and `hc_scanner.scan()` run without replacement or relaxed gates. The real cached builder runs against empty temporary event/quote inputs so it cannot add unrelated candidates or rescore the frozen copy. The rebuild uses dry-run mode. Assertions verify both temporary DB files remain byte-identical during rebuild and candidate input dictionaries remain unchanged. Recorder fallback is redirected to the temporary database; network socket connections fail the test. No production database is opened or modified by the fixture, and no orders or push occur.

## Exhaustive unchanged ticket gates

The proof uses pool_limit=30 to cover all 28 admitted legs without truncation. Scanner output contains the best ticket per size; the valid column counts every passing combination.

| Legs | Combinations | Valid | Correlation failures | EV failures | Joint-floor failures after correlation gates |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 | 378 | 364 | 0 | 14 | 0 |
| 3 | 3,276 | 3,012 | 264 | 0 | 0 |
| 4 | 20,475 | 15,453 | 5,022 | 0 | 0 |

Exact blockers: `EV below zero floor`; `At most two legs per game`. No player uniqueness failures occur. As implemented, combo_reasons short-circuits on correlation failures, so joint/EV counts apply to correlation-compatible combinations.

## Returned paper tickets

All selections are points unders. These are cached, synthetic-evidence paper examples, not executable quotes or independently verified participation.

| Size | Legs (player, line, event_id) | Independent joint p | Estimated payout multiple including displayed fee |
| --- | --- | ---: | ---: |
| 2 | Connor McDavid U3.5 (401892597); Gavin McKenna U1.5 (401892599) | 0.9632506851 | 1.0966794246 |
| 3 | Above + Auston Matthews U2.5 (401892599) | 0.9311200840 | 1.2605510628 |
| 4 | Above + Matvei Gridin U1.5 (401892597) | 0.8831684740 | 1.4657570498 |

Player/team identity is copied from cached contracts; this task establishes pipeline readiness conditional on that cache and genuine timely confirmation, not roster accuracy. Confirmation arriving after a cached quote cannot validate that earlier quote under the unchanged as-of rules; real operation needs a quote captured after confirmation.

## Validation

`python3 -m pytest -q tests/test_nhl_confirm_to_tickets.py tests/test_nhl_confirmed_lineup.py tests/test_confident_picks_rebuild.py tests/test_hc_scanner.py`

**55 passed in 3.37s.** For detailed ticket/count output, run the new test with `-s`.
