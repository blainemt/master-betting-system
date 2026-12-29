# Wave 13 harvest — Lanes 37–40

Harvested Dec 28, 2026, about 6:40 AM PT. Local copies only. No git push.

| Lane | Chat | Provider | Tests | Commit | Harvest |
|---|---|---|---|---|---|
| 37 Audit Lane 33 multiplier findings | d99e40b1-f791-4465-b846-bc9508e2983b | claude / claude-sonnet-5-6 | 16/16 | none (shared worktree) | base64 chunks printed by the chat; SHA-256 matched the cloud listing |
| 38 Audit Lane 34 eligibility gates | dc89a570-d563-4857-9eff-054a5e71232a | opencode / deepseek-v4.1-flash | 22/22 | none (shared worktree) | reconstructed from write/edit events; audit_results.json regenerated (122967 bytes, matches cloud listing) |
| 39 Audit Lane 35 official tendency | 2c4f44c0-1cd1-4dab-8ede-8869039da866 | grok / grok-4.7 | 16/16 | none (shared worktree) | REPORT.md and test file from file-change diffs plus trailing newline; audit_lane35.py and audit_results.json from hash-checked base64 chunks |
| 40 Audit Lane 36 marginal leg | 1268827b-c010-4729-b51b-1ba59142005c | opencode / deepseek-v4.1-flash | 19/19 | 6f378b669bc005880130cf61e4cc81cc8c49ad38 | reconstructed from write/edit events; audit_results.json regenerated |

Wave 13 tests: 73/73 pass locally when the Wave 12 subject folders (lane33–lane36) are available beside these folders. The tests read those subject files.

## SHA-256
- lane37/REPORT.md acfb0b849d246c7ac1690d6c9cfd07cb8b902ae0e6698b4231095712ccead0a7
- lane37/audit_lane33.py 8d35c25b70c7c60b20f020b92ccfb6b5bfd2b949ae67b3738f4f6a5668d7650f
- lane37/audit_results.json 1b7f3d8b48f800a876972dbfdf4ce811b819a38938034d2f9c802849e4cd8b1a
- lane37/test_audit_lane33.py 070578fce0f01a7e26031ff2a45a91d3236e8b407d66fb5f894ed8e212ba8261
- lane38/REPORT.md c76a877c903738665d09c90b34ae3d3ac01ab356cf3db1ec036829b2c958e1be
- lane38/audit_lane34.py 8f8e9176d402f1475bf33bddc70f7f5c7742e9160f5ff0ed210721dc20736dc2
- lane38/audit_results.json b42f4f5feec2a6a72138fb46842f718f6376b81af8367e30f40fdfc08588d332
- lane38/test_audit_lane34.py dc3e2ed528d2b10511f4a5529c56d9e4b18fe265276dc8eda2a2b4c79bceb633
- lane39/REPORT.md a1098b710f31f918ce5ec0d82c01e37dfe149d9c01c261ca4a6350ff8625d63c
- lane39/audit_lane35.py 4e9dc4a3ac4794dc350289ad2a1c06e2e2a0de8decba3d7b762963d663a9e9e0
- lane39/audit_results.json e7b22557fea23cad9402c7a91d0fd25f160ccbc81eaab0ab35a55cfde1a957f1
- lane39/test_audit_lane35.py 73e5c124fce2f5d07a5907d3202f106735a0bd11607f22fc957ca3bf77116745
- lane40/REPORT.md 60158ab350df7c411a690c6188b4f96a7f035741cc15b5e1b48e253c0eced194
- lane40/audit_lane36.py bc4fe9c5842d4d7411bce50a5a1717cf085fba024e2adbe979d2f2bf8c74649a
- lane40/audit_results.json 6eed341bb3ef0a8f1811c2949c5b81119d9c45767a0276ed731b5498881d9012
- lane40/test_audit_lane36.py 17d3e00a4f0c36475a7bb501273bf927f3a8b4e5f522ac42f4540174ee1ea2db

## Key findings (synthetic)
- Lane 37: Lane 33 arithmetic reproduces (399 saved values). NBA 500x and NHL 1000x are reachable with lower-probability safe legs (about 586x NBA, 1009x NHL), but penalized fill/fair is about .33–.35, below the .60 floor. NBA 1000x remains unreachable. A NaN stake disables the exposure cap, and a YES prop with side "yes" or no side is accepted without *PROT.
- Lane 38: ALL_REPRODUCED. 51/51 leg examples, 9/9 combo examples, and 126/126 probes match. Thresholds remain hypothesized synthetic policy values.
- Lane 39: 70 checks reproduced, 0 disputed. Feature stays shadow_diagnostic and does not veto. Walk-forward 2026-12-01 through 2026-12-26 matched 26/26 days.
- Lane 40: reproduced, 342/342 CSV fields matched, max absolute diff 4.9878e-07. Local commit 6f378b669bc005880130cf61e4cc81cc8c49ad38.
