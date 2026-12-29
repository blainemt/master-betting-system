# Wave18 W2 — SYNTHETIC NHL confirmation fixture

This is a path verification, not observed participation or live ticket readiness.
Temporary SQLite backups only; production connections opened mode=ro. Synthetic starter=1/status=confirmed evidence was appended only to the temporary recorder copy, one microsecond before each cached quote/start cutoff. Model probabilities, asks and candidate identities were retained from cached production inputs. No probability or price overrides, no NBA rule changes, no orders, no API calls.

Run: `python3 scripts/nhl_confirm_fixture.py`

Generated: 2026-10-28T21:25:38.063960+00:00. Baseline admitted legs: 0; baseline tickets: 0. After 43 synthetic confirmations across 4 NHL events: 27 admitted legs and 3 HC tickets (2, 3, 4 legs). Full diagnostics and admitted legs: `W2_fixture_receipt.json`.

Current Wave16/17 production path: `confident_picks_rebuild.rebuild(dry_run=True)` → frozen evidence + `placeable.build/select` → unchanged shared admission → HC scan. Dry-run writes no snapshots, handoff, shadow ledger or production report. Temporary copies are deleted on exit. Historical cached asks require live revalidation. Joint model products assume independence.

Validation: 36 targeted tests passed (`test_nhl_confirm_to_tickets`, `test_nhl_confirmed_lineup`, `test_confident_picks_rebuild`, `test_wave16_model_purity`, `test_wave17_game_model_coverage`). The fixture additionally asserts unchanged shared combo rules and every leg’s numeric admission.

Odds API usage: zero; remaining quota was not queried. Existing near-tip collector PID 140391 was observed running and left untouched. PHI@WSH tip remains 4:30 PM PT.

# Paper HC tickets

Slate: 2026-10-28 | Rebuilt: 2026-10-28T21:25:38.063960+00:00

Paper only. No orders. Cached asks require live revalidation.
Model % is OUR model probability. Ask only: >0–90¢; model ≥89%; model − ask ≤15pp.
Joint model product assumes independent legs.

Status: READY | Paper tickets: 3
Ready for human review requires every ask captured within 5 minutes; missing, invalid or future capture times block READY.
Freshness evaluated: 2026-10-28T21:27:14.478655+00:00

## Ticket 1 — 2 legs

| Player | Game | Market | Selection | Line | model_p | Ask | Gap | Quote age |
|---|---|---|---|---|---:|---:|---:|---|
| Gavin McKenna | 401892599 | PROP:player_points | under | 1.5 | 96.8037% | 85.00¢ | 11.8037pp | 2.78 min (fresh) |
| Auston Matthews | 401892599 | PROP:player_points | under | 2.5 | 96.6644% | 87.00¢ | 9.6644pp | 2.78 min (fresh) |

Joint model product: 0.96803665 × 0.96664357 = 0.93574640 (93.5746%)

## Ticket 2 — 3 legs

| Player | Game | Market | Selection | Line | model_p | Ask | Gap | Quote age |
|---|---|---|---|---|---:|---:|---:|---|
| Gavin McKenna | 401892599 | PROP:player_points | under | 1.5 | 96.8037% | 85.00¢ | 11.8037pp | 2.78 min (fresh) |
| Auston Matthews | 401892599 | PROP:player_points | under | 2.5 | 96.6644% | 87.00¢ | 9.6644pp | 2.78 min (fresh) |
| Evan Bouchard | 401892597 | PROP:player_points | under | 2.5 | 95.7471% | 88.00¢ | 7.7471pp | 2.78 min (fresh) |

Joint model product: 0.96803665 × 0.96664357 × 0.95747077 = 0.89594983 (89.5950%)

## Ticket 3 — 4 legs

| Player | Game | Market | Selection | Line | model_p | Ask | Gap | Quote age |
|---|---|---|---|---|---:|---:|---:|---|
| Gavin McKenna | 401892599 | PROP:player_points | under | 1.5 | 96.8037% | 85.00¢ | 11.8037pp | 2.78 min (fresh) |
| Auston Matthews | 401892599 | PROP:player_points | under | 2.5 | 96.6644% | 87.00¢ | 9.6644pp | 2.78 min (fresh) |
| Evan Bouchard | 401892597 | PROP:player_points | under | 2.5 | 95.7471% | 88.00¢ | 7.7471pp | 2.78 min (fresh) |
| Matvei Gridin | 401892597 | PROP:player_points | under | 1.5 | 94.8501% | 86.00¢ | 8.8501pp | 2.78 min (fresh) |

Joint model product: 0.96803665 × 0.96664357 × 0.95747077 × 0.94850115 = 0.84980945 (84.9809%)
