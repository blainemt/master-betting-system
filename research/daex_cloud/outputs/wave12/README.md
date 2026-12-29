# Wave 12 harvest — Lanes 33–36

Harvested Dec 28, 2026, about 4:49 AM PT. Local copies only. No git push.

| Lane | Chat | Provider | Tests | Commit | Harvest |
|---|---|---|---|---|---|
| 33 GB-145 combo multiplier findings (CLA-580) | d99e40b1-f791-4465-b846-bc9508e2983b | claude / claude-sonnet-5-6 | 18/18 | none (shared worktree) | reconstructed from Write events, heredoc REPORT.md, and the later sed fixes |
| 34 Kalshi combo eligibility (CLA-588) | dc89a570-d563-4857-9eff-054a5e71232a | opencode / deepseek-v4.1-flash | 20/20 | none (shared worktree) | reconstructed from write events; eligibility_examples.json regenerated (155291 bytes, matches cloud listing) |
| 35 Umpire called-strike tendency (CLA-589) | 2c4f44c0-1cd1-4dab-8ede-8869039da866 | grok / grok-4.7 | 23/23 | none (shared worktree) | REPORT.md and test file from file_change diffs; official_tendency.py and transfer_matrix.json from hash-checked base64 chunks |
| 36 Marginal leg across six sports (CLA-581) | 1268827b-c010-4729-b51b-1ba59142005c | opencode / deepseek-v4.1-flash | 18/18 | c251ebfce814849f46936bd05f58c38eff96c838 | reconstructed from write/edit events; sport_comparison.csv regenerated |

Wave 12 tests: 79/79 pass locally.

## SHA-256
- lane35/REPORT.md 75f37092d0fc100d5dda748e2b1a653237503a18138a7403c61da6518a8658cd
- lane35/official_tendency.py 7b56514dcaedad6763c753bef41721db72e3375bac7193bb38a069cd60239576
- lane35/test_official_tendency.py d1b623ec5fd74bc4f92a1933b80e365d14f204ce4b3aa43d6b73a30ded4d273e
- lane35/transfer_matrix.json e1ec188046fb90653262702fe9a7f10a67a8eb3c0f325e81a985887cbe6351e9

## Key findings (synthetic)
- Lane 33: no GB-145 source document was in the bundle, so the audit checks the brief's multiplier logic. With a 7% profit fee, EV is about -fee × (1 − joint probability). At 20 legs quoted .77, a 1-point quote markup drops the gross multiplier from 186.3x to 143.9x and EV per $1 from −.070 to −.281. Gross needed for net 100x / 1000x is 107.45x / 1075.19x. Same-game penalty moves NFL 1000x EV from −.359 to −.718. NBA 500x/1000x and NHL 1000x were unreachable under the assumed slates. Exposure cap switched to a different player's safe line.
- Lane 34: synthetic per-sport eligibility thresholds. Max stake is 25% of top-of-book depth. *PROT is required only on YES player props. Protected Picks must be enabled. Same metrics can pass NHL/NCAAB/NCAAF and fail NBA/NFL/MLB.
- Lane 35: mapped hit-probability shifts stay under the 0.01 filter floor, so the feature stays shadow_diagnostic and does not veto. Walk-forward 2026-12-01 through 2026-12-26 had 0 filter candidates.
- Lane 36: marginal effect of adding one leg is not the same across synthetic sports. Delta multiplier ranges from +2.2521 (MLB) to +5.4797 (NHL). NBA synthetic quote band always adds; NCAAF and MLB always stop.
