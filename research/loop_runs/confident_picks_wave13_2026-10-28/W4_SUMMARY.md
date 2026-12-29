# Wave13 W4 — Paper HC ticket samples

Reproduced W6 with the same 28 frozen NHL numeric points-under legs. Baseline: zero admitted, 28 missing-confirmed-lineup failures. With synthetic fixture confirmations: 28 admitted and searched, no truncation, best paper ticket at each size 2, 3, and 4. Scanner and admission gates are unchanged.

Review artifact: [W4_PAPER_TICKETS.json](W4_PAPER_TICKETS.json). Includes contract identities/sides, events, lines, captured asks, model probabilities, quote timestamps, synthetic evidence rows, independent joint probabilities, quote estimator details, and estimated return/profit on $10.

| Legs | Selections and asks (dollars) | Independent joint p | Est return on $10 | Est profit |
| --- | --- | ---: | ---: | ---: |
| 2 | Connor McDavid U3.5 @ 0.89; Gavin McKenna U1.5 @ 0.87 | 0.9632506851 | $10.9668 | $0.9668 |
| 3 | Connor McDavid U3.5 @ 0.89; Gavin McKenna U1.5 @ 0.87; Auston Matthews U2.5 @ 0.87 | 0.9311200840 | $12.6055 | $2.6055 |
| 4 | Connor McDavid U3.5 @ 0.89; Gavin McKenna U1.5 @ 0.87; Auston Matthews U2.5 @ 0.87; Matvei Gridin U1.5 @ 0.86 | 0.8831684740 | $14.6576 | $4.6576 |

Returns include stake and the shared estimator fee. Profits subtract the $10 stake. The estimator uses the current shared fitted markup, not an executable RFQ. Joint probability assumes independence, including where two legs share a game.

## Reproduce and isolation

```sh
python3 research/paper_hc_tickets.py > /tmp/W4_PAPER_TICKETS.json
```

The helper accepts no database paths. It creates master and recorder databases inside a TemporaryDirectory, inserts 28 synthetic confirmed/starter fixture rows, runs the real rebuild with dry_run=True and pool_limit=30, verifies both DB files remain byte-identical through rebuild, then deletes the temporary directory. Recorder fallback is scoped to the temporary DB and the previous environment value is restored. No production confirmations, orders, or push.

The W6 candidates were moved without changes into tests/fixtures/nhl_numeric_28_w6.json so the original proof and standalone helper use exactly the same input. No live board, roster, or quote retrieval is involved. Confirmations are deliberately backdated one second before each cached quote/start cutoff; these samples establish conditional pipeline behavior, not real participation or roster accuracy. Genuine confirmation followed by a fresh quote is required for a real review.

## Validation

```sh
python3 -m pytest -q tests/test_paper_hc_tickets.py tests/test_nhl_confirm_to_tickets.py tests/test_nhl_confirmed_lineup.py tests/test_confident_picks_rebuild.py tests/test_hc_scanner.py
```

57 passed in 4.81s. New coverage rejects non-fixture SQLite paths and network connections, checks exact artifact reproducibility and environment restoration, preserves captured asks/model probabilities, and independently checks joint probability, return/profit arithmetic, player uniqueness, and game caps. The original W6 exhaustive gate proof still passes.
