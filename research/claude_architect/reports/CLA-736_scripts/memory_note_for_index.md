---
name: cla736-bum-followthrough-port-literal-trap-receipt-injury-gap
description: "CLA-736 — CLA-710 port failed parity (jq 1.7 keeps input number literals, -8.0); patched copy passes; placed receipts lack injury-check fields Dec 9–26; ticket 2/205 shortfall is not coupling; filter placebo: only PROT YES <96c survives"
metadata:
  type: project
---

Written 2026-12-28 (CLA-736, frontier Chief Quant runner, python3 worked). Folder `research/claude_architect/reports/CLA-736_scripts/`. Builds on [[cla710-bum-pass2-ump-block-v2-tiebreak-null-same-game-coupling]].

- jq 1.7 prints a number copied unchanged from input using its original text (`-8.0`); computed numbers print canonically (`-8`). Any Python port of a jq stage that echoes input numbers into strings breaks parity. CLA-710's port failed 12 of 13 fixture audit lines; the fix is `cla736_ump_block_fixed.py` (5/5 tests OK, 20,650 fields equal).
- No placed Kalshi or Dabble leg has ever been MLB strikeouts, so BUM post-mortems are empty by construction.
- `injury_at_entry` is empty on every placed player leg Dec 9–26 (3,179 unique legs). The Dec 26 receipt has no injury/news/goalie field (`pm_kalshi.py:398` copies it from receipts). Hit rate is unaffected, but the audit trail is missing.
- Held tickets Dec 1–26: 2 won of 205 vs 7.5 expected under independence (p 0.025), but same-game double misses are at their independence level (114 vs 109), between-game same-date r is 0.002, and different-player same-game covariance is within ±0.4 pp. The cause is short tickets plus noise, not coupling. NHL teammates r 0.10 is the only coupling.
- Random-subset placebo on the post-mortem filters (unique legs Dec 8–26): only PROT YES <96c clears it (z 4.0, date z 5.6, efficiency 1.071). The 85–90c band is null before the seal. "Tickets saved" is a misleading veto metric; use ask/hit.
- CLA-710's "CLA-449 one leg per game rule" is only a simulator setting, not a live rule.

**How to apply:** de-duplicate legs, compare pair cells with their own marginals rather than the cell product, and give every filter ranking a placebo z.
